"""Speed build (a), 2026-11-14: a final's stage clips reused when nothing they are drawn from has changed.

stage.render draws every stage clip again on every final (07-B's r7: 4.7 of its 10.4 minutes, the intro and outro the
same since r5). render() here is stage.render's stand-in: each clip job gets a key, a hash of everything its frames
are drawn from, and a clip an earlier render made from the same key is linked in (a hard link, same disk; else a
copy) instead of drawn again. Only the jobs left over go to stage.render.

The key (job_key) is a sha256 of:
  * the job as stage.mjs gets it (its composition id, props, frame range, still frames; not its output paths, which
    differ per final), with every file the props name (a name inside the public dir, or an absolute path to a file)
    replaced by a hash of its bytes (a folder: of every file in it, by relative name);
  * the renderer, per composition (renderer_hash): its <Composition> element and Root's sized() in Root.tsx, the
    import closure of its component's module (fonts, tokens and JSON included), src/index.ts, scripts/stage.mjs,
    package.json and package-lock.json. Other compositions' files (overlays added for one video) are left out;
  * REUSE_VERSION (raised whenever this key's recipe changes).
A job whose props name nothing on disk is keyed on its text alone, which is all its frames are drawn from.
Not in the key (Fable N2): node_modules as installed, Remotion's Chrome, the Windows fonts, tsconfig.json, ffmpeg.
After an npm install, a Remotion upgrade or a font change, raise REUSE_VERSION or empty runs/_stage_reuse/.
A clip is recorded only if its key, taken again after the draw, is the same (nothing changed while it drew).

The index is a folder of small JSON files, one per key (INDEX, runs/_stage_reuse/<key>.json): where that key's clip
and stills are, with each file's size and mtime. A hit needs every file to be there with the same size and mtime (a
file overwritten or moved since is a miss, drawn again). Two jobs writing at once each write their own file.

Safety: before stage.render draws a job, its output files are removed, so a render never writes into a file another
final shares by a hard link (ffmpeg's -y and Remotion overwrite in place).

AIDV_STAGE_REUSE=0 turns it off (every clip drawn, as before; the index still learns the new renders).
"""
import hashlib
import json
import os
import re
import shutil
import time
from pathlib import Path

from pipeline.config import ROOT, RUNS
from pipeline.edit import stage

REUSE_VERSION = 2               # 2: no props key left out (Fable S3), names kept inside the public dir (S4)
INDEX = RUNS / "_stage_reuse"
REMOTION = ROOT / "remotion"
_file_hashes = {}                # (path, size, mtime_ns) -> sha256, for one process


def _sha_file(p):
    st = p.stat()
    k = (str(p), st.st_size, st.st_mtime_ns)
    if k not in _file_hashes:
        h = hashlib.sha256()
        with open(p, "rb") as f:
            for b in iter(lambda: f.read(1 << 20), b""):
                h.update(b)
        _file_hashes[k] = h.hexdigest()
    return _file_hashes[k]


def _sha_tree(d):
    h = hashlib.sha256()
    for p in sorted(x for x in Path(d).rglob("*") if x.is_file()):
        h.update(p.relative_to(d).as_posix().encode() + b"\0" + _sha_file(p).encode() + b"\n")
    return h.hexdigest()


IMPORT = re.compile(r"""(?:import|export)\s[^;]*?from\s*['"](\.[^'"]+)['"]|import\s*['"](\.[^'"]+)['"]"""
                    r"""|import\(\s*['"](\.[^'"]+)['"]\s*\)""", re.S)
EXTS = ("", ".tsx", ".ts", ".jsx", ".js", ".mjs", ".json", ".css")


def _module(base, spec):
    p = (base.parent / spec)
    for e in EXTS:
        q = Path(str(p) + e)
        if q.is_file():
            return q
    for e in EXTS[1:]:
        q = p / f"index{e}"
        if q.is_file():
            return q
    return None


def imports_closure(start):
    """start and every file it imports by a relative path, transitively."""
    seen, todo = set(), [Path(start).resolve()]
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        if f.suffix in (".tsx", ".ts", ".jsx", ".js", ".mjs"):
            for m in IMPORT.finditer(f.read_text(encoding="utf-8", errors="replace")):
                q = _module(f, next(g for g in m.groups() if g))
                if q is not None:
                    todo.append(q.resolve())
    return sorted(seen)


def composition_source(cid):
    """What of remotion/src draws composition cid: its <Composition> element in Root.tsx, Root's sized() helper, and
    the closure of the module its component comes from. Raises when it can't be found (then nothing is reused)."""
    root = REMOTION / "src" / "Root.tsx"
    text = root.read_text(encoding="utf-8")
    el = re.search(r'<Composition\s+id="' + re.escape(cid) + r'".*?/>', text, re.S)
    comp = el and re.search(r"component=\{(\w+)\}", el.group(0))
    imp = comp and re.search(r"import\s*\{[^}]*\b" + comp.group(1) + r"\b[^}]*\}\s*from\s*'(\.[^']+)'", text)
    mod = imp and _module(root, imp.group(1))
    sized = re.search(r"const sized\b.*?\n\n", text, re.S)
    if not (el and mod and sized):
        raise LookupError(f"composition {cid}: its element, component or module not found in Root.tsx")
    return el.group(0) + "\n" + sized.group(0), imports_closure(mod)


def renderer_hash(cid="AvatarStage"):
    """Everything of remotion/ composition cid's frames are drawn by: its Root.tsx entry, its component's import
    closure, the entry point, stage.mjs and the packages. Other compositions' files (overlays added for a video) are
    left out: they draw nothing in the stage's clips."""
    h = hashlib.sha256()
    el, files = composition_source(cid)
    h.update(el.encode())
    files = list(files) + [REMOTION / "src" / "index.ts", REMOTION / "scripts" / "stage.mjs",
                           REMOTION / "package.json", REMOTION / "package-lock.json"]
    for p in files:
        if Path(p).exists():
            q = Path(p).resolve()                  # (a file outside remotion/ by its absolute path: Fable S5)
            name = q.relative_to(REMOTION.resolve()).as_posix() if q.is_relative_to(REMOTION.resolve()) else str(q)
            h.update(name.encode() + b"\0" + _sha_file(q).encode() + b"\n")
    return h.hexdigest()


def _resolve(s, pub):
    """A props string as the file or folder it names, else None: a relative name inside the public dir (never the
    dir itself, nothing outside it: Fable S4, a caption of "/" or ".." must not hash a drive), or an absolute path to
    a file (not a folder)."""
    if not s or len(s) > 400 or "\n" in s or not s.strip(". /\\:"):
        return None
    try:
        if os.path.isabs(s) or re.match(r"^[A-Za-z]:", s) or s[0] in "/\\":
            p = Path(s)
            return p if re.match(r"^[A-Za-z]:[/\\]", s) and p.is_file() else None
        root = Path(pub).resolve()
        p = (root / s).resolve()
        if p != root and p.is_relative_to(root) and p.exists():
            return p
    except (OSError, ValueError):
        pass
    return None


def _canon(x, pub):
    """The props with every named file replaced by its content hash (output paths are not in the props: job_key
    describes a job by its props, frame range and still frames only)."""
    if isinstance(x, dict):
        return {k: _canon(v, pub) for k, v in sorted(x.items())}
    if isinstance(x, list):
        return [_canon(v, pub) for v in x]
    if isinstance(x, str):
        p = _resolve(x, pub)
        if p is not None:
            return {"file": x, "sha": _sha_tree(p) if p.is_dir() else _sha_file(p)}
    return x


def whole_jobs(split, parts):
    """stage.render_jobs' list grouped back into clips: {clip key: [its jobs (one, or its parts in order)]}."""
    owner = {p["key"]: k for k, ps in parts.items() for p in ps}
    out = {}
    for j in split:
        out.setdefault(owner.get(j["key"], j["key"]), []).append(j)
    return out


def job_key(jobs, pub, rhash):
    """rhash: {composition id: renderer_hash(id)} for the ids these jobs use."""
    desc = [{"id": j.get("id"), "props": _canon(j["props"], pub),
             "clip": None if not j.get("clip") else {"a": j["clip"]["a"], "b": j["clip"]["b"]},
             "stills": [s["frame"] for s in j.get("stills") or []]} for j in jobs]
    ids = sorted({j.get("id") or "AvatarStage" for j in jobs})
    blob = json.dumps({"v": REUSE_VERSION, "renderer": {i: rhash[i] for i in ids}, "jobs": desc}, sort_keys=True,
                      default=str)
    return hashlib.sha256(blob.encode()).hexdigest()


def outputs(key, jobs, out):
    """The files a clip's render leaves: its clip (the joined one for parts) and its stills, in a fixed order."""
    files = []
    if any(j.get("clip") for j in jobs):
        files.append(Path(out) / "clips" / f"{key}.mov" if len(jobs) > 1 or "#" in jobs[0]["key"]
                     else Path(jobs[0]["clip"]["out"]))
    files += [Path(s["out"]) for j in jobs for s in j.get("stills") or []]
    return files


def _stamp(p):
    st = Path(p).stat()
    return {"path": str(p), "size": st.st_size, "mtime_ns": st.st_mtime_ns}


def lookup(h, index=INDEX):
    """The index's files for key h, if every one is still there unchanged; else None."""
    f = Path(index) / f"{h}.json"
    try:
        rec = json.loads(f.read_text(encoding="utf-8"))
        for s in rec["files"]:
            st = Path(s["path"]).stat()
            if st.st_size != s["size"] or st.st_mtime_ns != s["mtime_ns"]:
                return None
        return rec
    except (OSError, ValueError, KeyError):
        return None


def record(h, files, index=INDEX):
    Path(index).mkdir(parents=True, exist_ok=True)
    tmp = Path(index) / f"{h}.{os.getpid()}.tmp"
    tmp.write_text(json.dumps({"files": [_stamp(p) for p in files], "made": time.strftime("%Y-%m-%d %H:%M:%S")},
                              indent=1), encoding="utf-8")
    os.replace(tmp, Path(index) / f"{h}.json")


def _place(src, dst):
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() or dst.is_symlink():
        if dst.resolve() == Path(src).resolve():
            return "same"
        dst.unlink()
    try:
        os.link(src, dst)
        return "link"
    except OSError:
        shutil.copy2(src, dst)
        return "copy"


def unlink_outputs(groups, out, which=None):
    """Remove the files the given clips' render will write, so no render writes through a hard link into another
    final's clip (Remotion's overwrite and ffmpeg's -y rewrite a file in place). Every drawing path calls it (Fable
    S1)."""
    for k, js in groups.items():
        if which is None or k in which:
            for p in outputs(k, js, out):
                Path(p).unlink(missing_ok=True)
            for j in js:                            # a part's own file too (joined into the clip after)
                if j.get("clip"):
                    Path(j["clip"]["out"]).unlink(missing_ok=True)


def _hashes(split, groups, pub):
    rhash = {i: renderer_hash(i) for i in sorted({j.get("id") or "AvatarStage" for j in split})}
    return rhash, {k: job_key(js, pub, rhash) for k, js in groups.items()}


def render(sp, pub, out, only=None, stills_only=False, layered=False, png=True, index=INDEX, draw=None):
    """stage.render with reuse: the same (res, bad) back, each reused clip's result {"key", "ok": True, "reused":
    <the earlier clip>}. draw stands in for stage.render (tests). stage_jobs.json is written whole, as stage.render
    writes it, whatever was drawn."""
    draw = draw or stage.render
    out = Path(out)
    if only or stills_only:                         # a partial render is a preview's: drawn as asked, nothing reused
        split, parts = stage.render_jobs(sp, out, only, stills_only, layered, png)
        unlink_outputs(whole_jobs(split, parts), out)
        return draw(sp, pub, out, only=only, stills_only=stills_only, layered=layered, png=png)
    split, parts = stage.render_jobs(sp, out, None, False, layered, png)
    groups = whole_jobs(split, parts)
    use = os.environ.get("AIDV_STAGE_REUSE", "1") != "0"
    try:
        rhash, keys = _hashes(split, groups, pub)
    except (LookupError, OSError, ValueError) as err:   # the source not traced: draw everything, learn nothing
        print(f"stage reuse off for this render ({err})")
        unlink_outputs(groups, out)
        return draw(sp, pub, out, layered=layered, png=png)
    hits, res = {}, []
    for k, js in groups.items():
        rec = lookup(keys[k], index) if use else None
        if not rec:
            continue
        mine = outputs(k, js, out)
        if len(rec["files"]) != len(mine):
            continue
        how = [_place(s["path"], d) for s, d in zip(rec["files"], mine)]
        hits[k] = rec
        res.append({"key": k, "ok": True, "reused": rec["files"][0]["path"], "how": sorted(set(how))})
    todo = [k for k in groups if k not in hits]
    (out / "stage_jobs.json").write_text(json.dumps({"jobs": split}, indent=1), encoding="utf-8")
    bad, unsure = [], []
    if todo:
        unlink_outputs(groups, out, set(todo))
        got, bad = draw(sp, pub, out, only=set(todo), layered=layered, png=png)
        (out / "stage_jobs.json").write_text(json.dumps({"jobs": split}, indent=1), encoding="utf-8")
        okk = {x["key"] for x in got if x.get("ok")}
        try:                                        # the key again after the draw (Fable S2): a file or the source
            _, after = _hashes(split, groups, pub)  # changed while it drew, and the clip may hold either: not kept
        except (LookupError, OSError, ValueError):
            after = {}
        for k in todo:
            files = outputs(k, groups[k], out)
            if k in okk and all(Path(p).exists() for p in files):
                if after.get(k) == keys[k]:
                    record(keys[k], files, index)
                else:
                    unsure.append(k)
        if unsure:
            print(f"stage reuse: not recorded (an input changed while they drew): {unsure}")
        res += got
    (out / "stage_reuse.json").write_text(json.dumps(
        {"reused": sorted(hits), "drawn": todo, "not_recorded": unsure, "keys": keys, "renderer": rhash,
         "off": not use}, indent=1), encoding="utf-8")
    print(f"stage clips: {len(hits)} reused, {len(todo)} drawn (stage_reuse.json)")
    return res, bad
