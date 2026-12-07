"""R325: a finished video's run keeps only what can't be rebuilt. A dry run lists what would go; --delete removes it.

    python tools/prune_run.py <run name or path> --keep-final=<final_* folder> [--out=<dir>] [--keep-small]
           [--also-keep=<folder relative to the run> ...]
        # the dry run: deletes nothing; writes prune_plan_<run>_<date>[_keepsmall][_N].json (the exact list; an
        # existing plan is never overwritten) and its .md (by folder, with sizes and file counts, totals, the
        # "kept, unsure" files) in --out (default: the run folder)
    python tools/prune_run.py <run name or path> --keep-final=<final_* folder> [--keep-small] [--also-keep=...]
           --delete --plan=<.json>
        # deletes exactly that plan's list: the plan is recomputed first and anything changed since refuses, and each
        # file is checked against the plan again just before it goes; every path is logged in <run>/PRUNED_<date>.md
        # (kept, its summary written even when stopped), and the folders the deletion emptied are removed
    python tools/prune_run.py --combine <plan.json> [<plan.json> ...] --out=<report.md>
        # several dry runs in one report, totals at the top

Kept, wherever it is: raw/ (the take: Quick Sight's screens change, it can't be recorded again), audio/ (voice clips,
paid), avatar/ (HeyGen renders, paid), any corrections/ folder (its plates), anything under a folder named upload
(HeyGen uploads), every data, plan, log and review file (.json .jsonl .md .xml .srt .txt .csv .log .py .yaml .yml),
Premiere's files (.prproj, its .prin sidecar, .mogrt), any path the motion library catalogue lists under this run
(paid; CATALOG.md is also the HeyGen ledger), the kept final's own MP4s, raw.mp4 at the run's top (the take as every
plan reads it), links (never followed, never deleted), and every file under 1 MB that isn't media in a round folder.
Deleted: media (.mov .png .jpg .jpeg .wav .mp4 .mkv .webm .mxf .aac .m4a .flac) in the round and work folders
(layers*, premiere*, final_*, stage_*, *review* but its upload/, stills*, frames*, checks, linecheck, privacy, appear,
graphics), whatever its size: R325's "rendered layers, finals, stills, frames and stems" (each Remotion final's
public/f/ frame sequences are thousands of PNGs under 1 MB, 5 to 7 GB a Section B run). The kept final's stems,
clips, public and stills go too. --keep-small keeps that media when under 1 MB. --also-keep (repeatable) keeps a whole
folder that something still reads, such as S3's final_r7/mix_check, whose WAVs tests read as real audio. Both are
recorded in the plan and must be given again to the --delete. Any other file of 1 MB or more stays and is listed
"kept, unsure" with why.

Refused: a path that isn't a run folder directly in runs/ or G:\\aidv_archive\\runs; a run whose runs/<run>.MOVED.md
says it moved (pass the archive path itself); a run that is a link; a --keep-final that isn't a final_* folder
directly in the run; an --also-keep that isn't a real folder inside the run, given relative to it (one that doesn't
exist would otherwise protect nothing without a word); a Premiere project of the run open (a .prlock in it, or one the
AIDV bridge reports open; with --delete, also a running Premiere whose bridge doesn't answer); a render or Premiere job
in progress (aidv_render.lock or aidv_premiere.lock in TEMP, or an aidv-render-* or remotion-* folder in TEMP or
G:\\aidv_scratch\\remotion_tmp with anything up to four folders down changed in the last 10 minutes). Since a long
render can write nothing there for longer, the real guard is the plan's: a render writes into the run, and a new or
changed file refuses the delete.

Hard links: a file frees its size only when every link to it is on the list. The kept final's public/raw.mp4 is
raw.mp4 itself, so deleting it frees nothing; "frees" counts each file once. Sizes are decimal GB (10^9 bytes), as
R325's figures are; "1 MB" here is 1,048,576 bytes.
"""
import argparse
import fnmatch
import json
import os
import re
import stat
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path, PureWindowsPath

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(1, str(ROOT))
from pipeline.config import ARCHIVE_RUNS, ROUND_PREFIXES, RUNS  # noqa: E402

ROOTS = [RUNS, ARCHIVE_RUNS]                      # the only places a run may be pruned
CATALOG = Path(r"D:\Videos\Global Assets\motion-library\CATALOG.md")   # paid assets, and the HeyGen ledger's rows
TEMP_DIRS = [p for p in dict.fromkeys([os.environ.get("TEMP"), os.environ.get("TMP"),
                                       r"G:\aidv_scratch\remotion_tmp"]) if p]
RENDER_PREFIXES = ("aidv-render-", "remotion-")
RENDER_DEPTH = 4                                  # folders down a render temp folder that are looked at
RENDER_WINDOW_S = 600
JOB_LOCKS = ("aidv_render.lock", "aidv_premiere.lock")   # a render's (when it drops one) and the main session's
MIN_BYTES = 1 << 20                                      # Premiere jobs (final_remotion.LOCKS)
PLAN_VERSION = 2                                  # 2: small media in round folders goes by default (R325)

KEEP_TOP = {"raw": "the take (raw/)", "audio": "voice clips (audio/, paid)", "avatar": "avatar renders (avatar/, paid)"}
KEEP_EXT = {**{e: "a data, plan, log or review file" for e in
               (".json", ".jsonl", ".md", ".xml", ".srt", ".txt", ".csv", ".log", ".py", ".yaml", ".yml")},
            **{e: "a Premiere project or its sidecar" for e in (".prproj", ".prin", ".mogrt")}}
MEDIA_EXT = {".mov", ".png", ".jpg", ".jpeg", ".wav", ".mp4", ".mkv", ".webm", ".mxf", ".aac", ".m4a", ".flac"}
ROUND_DIRS = (*(f"{p}*" for p in ROUND_PREFIXES),     # layers*, premiere* (R327)
              "final_*", "stage_*", "*review*", "stills*", "frames*", "checks", "linecheck", "privacy", "appear",
              "graphics")
FINAL_PATTERN = "final_*"
REPARSE = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
READONLY = getattr(stat, "FILE_ATTRIBUTE_READONLY", 0x1)
OPEN_PROJECTS_JS = ("(function () { var o = []; for (var k = 0; k < app.projects.numProjects; k++) "
                    "{ o.push(app.projects[k].path); } return o; })()")
SMALL = "under 1 MB"
SMALL_KEPT = "media under 1 MB in a round or work folder, kept by --keep-small"
ALSO_KEPT = "in a folder kept by --also-keep"


def human(b):
    if b >= 1e9:
        return f"{b / 1e9:.2f} GB"
    if b >= 1e6:
        return f"{b / 1e6:.1f} MB"
    return f"{b / 1e3:.0f} KB"


def _n(k, word="file"):
    return f"{k:,} {word}{'' if k == 1 else 's'}"


def _norm(p):
    return os.path.normcase(os.path.abspath(str(p)))


def _under(p, run):
    """p is inside the run folder (not the folder itself), by its normalised path."""
    return _norm(p).startswith(_norm(run) + os.sep)


def _is_link(path, st=None):
    """A symlink, a junction or any other reparse point: never followed, never deleted."""
    try:
        st = st or os.lstat(path)
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & REPARSE)


# ---- refusals ------------------------------------------------------------------------------------------------------

def resolve_run(arg):
    """The run folder for a name or a path; SystemExit when it isn't one this tool may prune."""
    p = Path(arg)
    if len(p.parts) == 1 and not p.is_absolute():
        p = Path(RUNS) / arg
    elif not p.is_absolute():
        p = Path.cwd() / p if (Path.cwd() / p).exists() else ROOT / p
    name = p.name
    pointer = Path(RUNS) / f"{name}.MOVED.md"
    in_runs = _norm(p.parent) == _norm(RUNS)
    if pointer.exists() and in_runs:
        raise SystemExit(f"refused: {pointer} says {name} lives elsewhere (a move may have left part of it here); to "
                         f"prune the archived copy pass its path explicitly, e.g. {Path(ARCHIVE_RUNS) / name}")
    if not p.is_dir():
        raise SystemExit(f"no run folder at {p}")
    if _is_link(p):
        raise SystemExit(f"refused: {p} is a link or junction, not a run folder")
    rp = p.resolve()
    if not any(_norm(rp.parent) == _norm(Path(r).resolve()) for r in ROOTS):
        raise SystemExit(f"refused: {rp} isn't a run folder directly in " + " or ".join(str(r) for r in ROOTS))
    return rp


def check_keep_final(run, keep_final):
    """The kept final: a final_* folder directly in the run, not a link, with an MP4 at its top. The run records no
    published final, so this argument is the only guard on the published MP4 (Fable's M1: '.' passed before).
    Returns its MP4s' names."""
    kf = Path(run) / (keep_final or "")
    if (not keep_final or keep_final in (".", "..") or any(c in keep_final for c in "/\\:")
            or not fnmatch.fnmatch(keep_final.lower(), FINAL_PATTERN)):
        raise SystemExit(f"refused: --keep-final={keep_final!r} isn't a {FINAL_PATTERN} folder name")
    if (not kf.is_dir() or _is_link(kf) or _norm(kf.resolve().parent) != _norm(Path(run).resolve())
            or kf.resolve().name.lower() != keep_final.lower()):  # Windows drops a trailing dot or space: 'final_r5.' IS
        raise SystemExit(f"no final folder {keep_final!r} directly in {run}")   # final_r5, and its MP4s would go (M-A)
    mp4s = sorted(p.name for p in kf.iterdir() if p.is_file() and p.suffix.lower() == ".mp4")
    if not mp4s:
        raise SystemExit(f"{kf} has no MP4: is it the passed final?")
    return mp4s


def check_also_keep(run, folders):
    """--also-keep: each a real folder inside the run, given relative to it, with no link on the way. Returns them
    '/'-separated, without repeats. A folder that doesn't exist refuses: a typo would protect nothing without a word."""
    out = []
    for raw in folders or []:
        pure = PureWindowsPath(raw or "")
        if not raw or pure.anchor or not pure.parts or any(p in (".", "..") for p in pure.parts):
            raise SystemExit(f"refused: --also-keep={raw!r} isn't a folder relative to the run, inside it")
        q = Path(run)
        for part in pure.parts:
            q = q / part
            if not q.is_dir() or _is_link(q) or q.resolve().name.lower() != part.lower():   # (a trailing dot: M-A)
                raise SystemExit(f"refused: --also-keep={raw!r}: {q} isn't a real folder in the run")
        if not _under(q.resolve(), Path(run).resolve()):
            raise SystemExit(f"refused: --also-keep={raw!r} leaves the run")
        rel = "/".join(pure.parts)
        if rel.lower() not in {a.lower() for a in out}:
            out.append(rel)
    return out


def _fresh(path, now, depth):
    """Something at `path` or up to `depth` folders under it changed within RENDER_WINDOW_S (stops at the first)."""
    try:
        if now - os.stat(path, follow_symlinks=False).st_mtime < RENDER_WINDOW_S:
            return True
        if depth <= 0:
            return False
        with os.scandir(path) as it:
            for c in it:
                st = c.stat(follow_symlinks=False)
                if now - st.st_mtime < RENDER_WINDOW_S:
                    return True
                if stat.S_ISDIR(st.st_mode) and not _is_link(c.path, st) and _fresh(c.path, now, depth - 1):
                    return True
    except OSError:
        pass
    return False


def renders_running(now=None):
    """What says a render or Premiere job is under way: a JOB_LOCKS file in a temp folder, or a render temp folder
    with anything up to RENDER_DEPTH folders down changed in the last RENDER_WINDOW_S. [(path, why)]."""
    now = time.time() if now is None else now
    hits = []
    for d in TEMP_DIRS:
        for name in JOB_LOCKS:
            if (Path(d) / name).exists():
                hits.append((str(Path(d) / name), "a job's lock file"))
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        for e in entries:
            try:
                if (e.name.startswith(RENDER_PREFIXES) and e.is_dir(follow_symlinks=False)
                        and _fresh(e.path, now, RENDER_DEPTH)):
                    hits.append((e.path, f"changed in the last {RENDER_WINDOW_S // 60} minutes"))
            except OSError:
                continue
    return hits


def premiere_running():
    """Whether Premiere Pro is running (bridge.premiere_running's test, without importing the bridge)."""
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Adobe Premiere Pro.exe", "/NH"], capture_output=True,
                             text=True, timeout=30).stdout
    except (OSError, subprocess.SubprocessError):
        return True                                 # can't tell: as if it runs, so the bridge is asked
    return "Adobe Premiere Pro.exe" in out


def premiere_projects():
    """The projects open in Premiere: [] when it isn't running, None when it runs and the AIDV bridge can't say."""
    if not premiere_running():
        return []
    try:
        from pipeline.edit.ppro import bridge
        return list(bridge.call(OPEN_PROJECTS_JS, timeout=15) or [])
    except Exception:  # noqa: BLE001
        return None


def refuse_if_rendering():
    busy = renders_running()
    if busy:
        raise SystemExit("refused: a render or Premiere job is in progress (" + "; ".join(f"{p}: {why}"
                         for p, why in busy) + "); run again once it has finished")


def refuse_if_premiere(run, prlocks, deleting):
    """A Premiere lock file in the run, or one of its projects open in Premiere. Returns warnings for a dry run."""
    if prlocks:
        raise SystemExit("refused: Premiere lock files in the run (a project is open): " + ", ".join(prlocks[:5]))
    projects = premiere_projects()
    if projects is None:
        msg = ("Premiere is running and the AIDV bridge doesn't answer, so whether a project of this run is open is "
               "unknown")
        if deleting:
            raise SystemExit(f"refused: {msg}; close Premiere (or let the bridge start) and run again")
        return [msg + " (a --delete will refuse until it can tell)"]
    inside = [p for p in projects if p and _under(p, run)]
    if inside:
        raise SystemExit("refused: open in Premiere: " + ", ".join(inside))
    return []


# ---- what is paid ----------------------------------------------------------------------------------------------------

def paid_paths(run_name, catalog=None):
    """(paid, rows_without_path): the run-relative paths (lower case, '/'-separated; '' is the whole run) CATALOG.md's
    rows list under this run, each with its row's first cell; and the rows that name the run but give no
    runs/<run>/ path (not treated as paid: the report lists them to check by hand). A missing catalogue raises
    SystemExit: paid files couldn't be told apart."""
    catalog = Path(catalog or CATALOG)
    if not catalog.exists():
        raise SystemExit(f"refused: {catalog} (the paid assets and the HeyGen ledger) isn't there")
    name = re.compile(r"(?<![\w-])" + re.escape(run_name) + r"(?![\w-])", re.I)
    # the run's name not running on into a longer one (or into "<run>.MOVED.md"), then any path under it
    pat = re.compile(r"runs[/\\]" + re.escape(run_name) + r"(?![\w-]|\.\w)(?:[/\\]([^`|\s]*))?", re.I)
    out, loose = {}, []
    for line in catalog.read_text(encoding="utf-8").splitlines():
        if not name.search(line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        found = False
        for m in pat.finditer(line):
            rel = (m.group(1) or "").replace("\\", "/").rstrip("/.,;:)").strip("/").lower()
            out.setdefault(rel, cells[0] if cells else "")
            found = True
        if not found:
            loose.append(line.strip()[:240])
    return out, loose


def _is_paid(rel_low, paid):
    return any(p == "" or rel_low == p or rel_low.startswith(p + "/") for p in paid)


# ---- the classification --------------------------------------------------------------------------------------------

def is_round_dir(name):
    return any(fnmatch.fnmatch(name.lower(), pat) for pat in ROUND_DIRS)


def classify(parts, size, keep_final, paid, keep_small=False, also_keep=()):
    """("keep" | "delete" | "unsure", why) for a file at run-relative `parts`. Media in a round or work folder goes
    whatever its size (R325), unless keep_small and it is under 1 MB; any other file under 1 MB stays. Anything under
    an also_keep folder (lower case, '/'-separated) stays."""
    low = [p.lower() for p in parts]
    ext = os.path.splitext(low[-1])[1]
    if any("/".join(low).startswith(a + "/") for a in also_keep):
        return "keep", ALSO_KEPT
    if len(parts) > 1 and low[0] in KEEP_TOP:
        return "keep", KEEP_TOP[low[0]]
    if _is_paid("/".join(low), paid):
        return "keep", "listed in CATALOG.md under this run (paid)"
    if "corrections" in low[:-1]:
        return "keep", "in a corrections/ folder (plates)"
    if {"upload", "uploads"} & set(low[:-1]):
        return "keep", "in an upload/ folder (HeyGen uploads)"
    if ext in KEEP_EXT:
        return "keep", KEEP_EXT[ext]
    action, why = _by_place(parts, low, ext, keep_final)
    if size < MIN_BYTES and (action != "delete" or keep_small):
        return "keep", SMALL_KEPT if action == "delete" else SMALL
    return action, why


def _by_place(parts, low, ext, keep_final):
    if len(parts) == 1:
        if low[0] == "raw.mp4":
            return "keep", "raw.mp4, the take as every plan reads it"
        return "unsure", "a file at the run's top level, outside the round and work folders"
    if low[0] == keep_final.lower() and len(parts) == 2 and ext == ".mp4":
        return "keep", "the kept final's MP4"
    if not is_round_dir(parts[0]):
        return "unsure", f"{parts[0]}/ isn't one of the round or work folders"
    if ext not in MEDIA_EXT:
        return "unsure", f"{ext or 'no extension'} isn't a media type on the delete list"
    return "delete", "rebuildable media in a round or work folder"


def scan(run):
    """Every file under the run, links not followed: (files, links, prlocks, warnings); files are dicts with path
    (run-relative, '/'), parts, size, mtime_ns."""
    files, links, prlocks, warnings = [], [], [], []
    stack = [Path(run)]
    while stack:
        d = stack.pop()
        try:
            entries = list(os.scandir(d))
        except OSError as e:
            warnings.append(f"couldn't read {d}: {e}")
            continue
        for e in entries:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError as ex:
                warnings.append(f"couldn't stat {e.path}: {ex}")
                continue
            rel = Path(e.path).relative_to(run)
            if e.is_symlink() or e.is_junction() or getattr(st, "st_file_attributes", 0) & REPARSE:
                links.append(rel.as_posix())
                continue
            if stat.S_ISDIR(st.st_mode):
                stack.append(Path(e.path))
                continue
            if e.name.lower().endswith(".prlock"):
                prlocks.append(rel.as_posix())
            files.append({"path": rel.as_posix(), "parts": rel.parts, "size": st.st_size, "mtime_ns": st.st_mtime_ns})
    return files, sorted(links), prlocks, warnings


def folder_key(parts, keep_final):
    if len(parts) == 1:
        return "(run top level)"
    if parts[0].lower() == keep_final.lower():
        return f"{parts[0]}/{parts[1]}" if len(parts) > 2 else f"{parts[0]} (its own files)"
    return parts[0]


def small_key(parts):
    """Where a small media file sits, to three folders deep: final_remotion_r5/public/f, checks/frames."""
    return "/".join(parts[:-1][:3]) or "(run top level)"


def build_plan(run, keep_final, catalog=None, keep_small=False, also_keep=None):
    """The dry run's plan for `run` (a resolved run folder): the delete list, the kept-unsure list, totals and the
    folder table. Deletes nothing."""
    run = Path(run)
    mp4s = check_keep_final(run, keep_final)
    also = check_also_keep(run, also_keep)
    also_low = [a.lower() for a in also]
    paid, loose = paid_paths(run.name, catalog)
    files, links, prlocks, warnings = scan(run)
    if loose:
        warnings.append(f"{_n(len(loose), 'CATALOG.md row')} name this run without a runs/{run.name}/ path, so "
                        "nothing in them is treated as paid: check them by hand")
    for f in files:
        f["action"], f["why"] = classify(f["parts"], f["size"], keep_final, paid, keep_small, also_low)
    # hard links: a file frees its size only when every link to it is on the list; each file counted once
    groups, on_disk_seen, on_disk = {}, set(), 0
    for f in files:
        if f["size"] >= MIN_BYTES or f["action"] == "delete":
            try:
                st = os.lstat(run / f["path"])
                f["ino"], f["nlink"] = (st.st_dev, st.st_ino), st.st_nlink
            except OSError:
                f["ino"], f["nlink"] = None, 1
        ino = f.get("ino") if f.get("ino") and f["ino"][1] else None
        if ino is None or ino not in on_disk_seen:
            on_disk += f["size"]
            if ino is not None:
                on_disk_seen.add(ino)
        if f["action"] == "delete" and ino is not None:
            groups.setdefault(ino, []).append(f)
    for f in files:
        f["free"] = 0
        if f["action"] != "delete":
            continue
        ino = f.get("ino") if f.get("ino") and f["ino"][1] else None
        if ino is None:
            f["free"] = f["size"]
        else:
            g = groups[ino]
            f["free"] = f["size"] if len(g) >= f["nlink"] and g[0] is f else 0
    folders = {}
    for f in files:
        k = folder_key(f["parts"], keep_final)
        r = folders.setdefault(k, {"folder": k, "files": 0, "bytes": 0, "delete_files": 0, "delete_bytes": 0,
                                   "free_bytes": 0, "keep_files": 0, "keep_bytes": 0, "unsure_files": 0,
                                   "unsure_bytes": 0})
        r["files"] += 1
        r["bytes"] += f["size"]
        if f["action"] == "delete":
            r["delete_files"] += 1
            r["delete_bytes"] += f["size"]
            r["free_bytes"] += f["free"]
        else:
            r["keep_files"] += 1
            r["keep_bytes"] += f["size"]
            if f["action"] == "unsure":
                r["unsure_files"] += 1
                r["unsure_bytes"] += f["size"]
    totals = {k: sum(r[k] for r in folders.values()) for k in
              ("files", "bytes", "delete_files", "delete_bytes", "free_bytes", "keep_files", "keep_bytes",
               "unsure_files", "unsure_bytes")}
    totals["on_disk_bytes"] = on_disk
    totals["on_disk_after_bytes"] = on_disk - totals["free_bytes"]
    totals["premiere_projects_kept"] = sum(1 for f in files if f["path"].lower().endswith(".prproj"))
    reasons, small = {}, {}
    for f in files:
        if f["action"] != "delete":
            r = reasons.setdefault(f["why"], {"why": f["why"], "files": 0, "bytes": 0})
            r["files"] += 1
            r["bytes"] += f["size"]
        if f["size"] < MIN_BYTES and (f["action"] == "delete" or f["why"] == SMALL_KEPT):
            s = small.setdefault(small_key(f["parts"]), {"folder": small_key(f["parts"]), "files": 0, "bytes": 0})
            s["files"] += 1
            s["bytes"] += f["size"]
    totals["small_media_files"] = sum(s["files"] for s in small.values())
    totals["small_media_bytes"] = sum(s["bytes"] for s in small.values())
    return {
        "tool": "prune_run", "version": PLAN_VERSION, "rule": "R325",
        "made": datetime.now().isoformat(timespec="seconds"),
        "run": str(run), "run_name": run.name, "keep_final": keep_final, "keep_final_mp4s": mp4s,
        "min_bytes": MIN_BYTES, "keep_small": keep_small, "also_keep": also, "catalog": str(catalog or CATALOG),
        "paid_paths": [{"path": p or "(the whole run)", "row": row} for p, row in sorted(paid.items())],
        "catalog_rows_without_path": loose,
        "totals": totals,
        "folders": sorted(folders.values(), key=lambda r: (-r["bytes"], r["folder"])),
        "kept_by_reason": sorted(reasons.values(), key=lambda r: -r["bytes"]),
        "small_media": sorted(small.values(), key=lambda s: -s["bytes"])[:15],
        "unsure": [{"path": f["path"], "size": f["size"], "why": f["why"]} for f in sorted(files, key=lambda f:
                   f["path"]) if f["action"] == "unsure"],
        "links": links, "prlocks": prlocks, "warnings": warnings,
        "delete": [{"path": f["path"], "size": f["size"], "mtime_ns": f["mtime_ns"], "free": f["free"]}
                   for f in sorted(files, key=lambda f: f["path"]) if f["action"] == "delete"],
    }


# ---- reports ---------------------------------------------------------------------------------------------------------

def dump_plan(plan):
    """The plan as JSON, its lists one entry a line (tens of thousands of paths stay greppable)."""
    head = {k: v for k, v in plan.items() if k not in ("unsure", "delete")}
    s = json.dumps(head, indent=1)[:-2]                    # without the closing "\n}"
    for key in ("unsure", "delete"):
        rows = ",\n  ".join(json.dumps(d, separators=(",", ":")) for d in plan[key])
        s += f',\n "{key}": [\n  {rows}\n ]' if rows else f',\n "{key}": []'
    return s + "\n}\n"


def plan_paths(out_dir, run_name, keep_small, day=None):
    """A plan's .json and .md names that no earlier plan has: prune_plan_<run>_<date>[_keepsmall][_N] (Fable's M2:
    a second dry run the same day replaced the first, the one David may have approved)."""
    stem = f"prune_plan_{run_name}_{day or datetime.now():%Y%m%d}" + ("_keepsmall" if keep_small else "")
    k = 1
    while True:
        s = stem if k == 1 else f"{stem}_{k}"
        jp, mp = Path(out_dir) / f"{s}.json", Path(out_dir) / f"{s}.md"
        if not jp.exists() and not mp.exists():
            return jp, mp
        k += 1


def _unsure_groups(plan):
    groups = {}
    for u in plan["unsure"]:
        parts = u["path"].split("/")
        k = (parts[0] if len(parts) > 1 else "(run top level)", u["why"])
        g = groups.setdefault(k, {"files": 0, "bytes": 0, "examples": []})
        g["files"] += 1
        g["bytes"] += u["size"]
        g["examples"].append(u)
    return sorted(groups.items(), key=lambda kv: -kv[1]["bytes"])


def markdown(plan, level=1, plan_path=None):
    h = "#" * level
    t = plan["totals"]
    out = [f"{h} {plan['run_name']}: prune plan (R325), a dry run", ""]
    out += [f"Run `{plan['run']}`; kept final `{plan['keep_final']}` (its MP4s: "
            + ", ".join(f"`{m}`" for m in plan["keep_final_mp4s"]) + f"). Planned {plan['made']}; nothing deleted."]
    if plan_path:
        plan_path = Path(plan_path).resolve().as_posix()
        also = "".join(f" --also-keep={a}" for a in plan.get("also_keep", []))
        out += [f"The exact list is `{plan_path}`: `python tools/prune_run.py {Path(plan['run']).as_posix()} "
                f"--keep-final={plan['keep_final']}{' --keep-small' if plan.get('keep_small') else ''}{also} --delete "
                f"--plan={plan_path}` deletes it and nothing else."]
    out += ["", "| | Files | Size |", "|---|---:|---:|",
            f"| The run now | {t['files']:,} | {human(t['bytes'])} (on disk {human(t['on_disk_bytes'])}: hard links "
            "once) |",
            f"| **Would delete** | {t['delete_files']:,} | {human(t['delete_bytes'])}, **frees "
            f"{human(t['free_bytes'])}** |",
            f"| **Would keep** | {t['keep_files']:,} | {human(t['keep_bytes'])} (on disk after: "
            f"{human(t['on_disk_after_bytes'])}) |",
            f"| of which kept, unsure | {t['unsure_files']:,} | {human(t['unsure_bytes'])} |"]
    if t["delete_bytes"] - t["free_bytes"] > 0:
        out += ["", f"{human(t['delete_bytes'] - t['free_bytes'])} of the list is hard links to files that stay (each "
                "Remotion final's `public/raw.mp4` is `raw.mp4` itself), so deleting it frees nothing."]
    if t.get("small_media_files"):
        if plan.get("keep_small"):
            out += ["", f"{h}# Kept only because each file is under 1 MB (`--keep-small`; "
                    f"{_n(t['small_media_files'])}, {human(t['small_media_bytes'])})", "",
                    "Media in the round and work folders that R325 says goes (its frames), kept by `--keep-small`.", ""]
        else:
            out += ["", f"{h}# Of the list: media under 1 MB ({_n(t['small_media_files'])}, "
                    f"{human(t['small_media_bytes'])})", "",
                    "Frame sequences and stills in the round and work folders, each under 1 MB: R325's \"frames\", "
                    "on the list whatever their size. `--keep-small` keeps them (a separate dry run).", ""]
        out += ["| Folder | Files | Size |", "|---|---:|---:|"]
        out += [f"| `{s['folder']}` | {s['files']:,} | {human(s['bytes'])} |" for s in plan["small_media"]]
    out += ["", f"{h}# Kept, unsure ({_n(t['unsure_files'])}, {human(t['unsure_bytes'])})", ""]
    if not plan["unsure"]:
        out += ["None."]
    else:
        out += ["Files of 1 MB or more that no rule keeps or deletes. They stay; David decides.", "",
                "| Folder | Why it's unsure | Files | Size | Examples |", "|---|---|---:|---:|---|"]
        for (folder, why), g in _unsure_groups(plan):
            ex = sorted(g["examples"], key=lambda u: -u["size"])[:3]
            out.append(f"| `{folder}` | {why} | {g['files']:,} | {human(g['bytes'])} | "
                       + "; ".join(f"`{u['path']}` ({human(u['size'])})" for u in ex)
                       + (" ..." if g["files"] > 3 else "") + " |")
    out += ["", f"{h}# By folder", "",
            "| Folder | Files | Size | Delete: files | Delete: size | Frees | Keep: files | Keep: size |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for r in plan["folders"]:
        out.append(f"| `{r['folder']}` | {r['files']:,} | {human(r['bytes'])} | {r['delete_files']:,} | "
                   f"{human(r['delete_bytes'])} | {human(r['free_bytes'])} | {r['keep_files']:,} | "
                   f"{human(r['keep_bytes'])} |")
    out += ["", f"{h}# What stays, by reason", "", "| Why kept | Files | Size |", "|---|---:|---:|"]
    for r in plan["kept_by_reason"]:
        out.append(f"| {r['why']} | {r['files']:,} | {human(r['bytes'])} |")
    if plan.get("also_keep"):
        out += ["", "Kept whole by `--also-keep`: " + ", ".join(f"`{a}/`" for a in plan["also_keep"]) + "."]
    out += ["", "Paid paths CATALOG.md lists under this run: "
            + ("; ".join(f"`{p['path']}` ({p['row']})" for p in plan["paid_paths"]) or "none") + "."]
    if plan.get("catalog_rows_without_path"):
        out += ["", "CATALOG.md rows that name this run without a `runs/<run>/` path (nothing in them is treated as "
                "paid; check by hand):", ""] + [f"- {r}" for r in plan["catalog_rows_without_path"]]
    if plan["links"]:
        out += ["", "Links not followed (kept): " + ", ".join(f"`{p}`" for p in plan["links"][:20])
                + (" ..." if len(plan["links"]) > 20 else "")]
    if plan["warnings"]:
        out += ["", "Warnings:", ""] + [f"- {w}" for w in plan["warnings"]]
    return "\n".join(out) + "\n"


def combine(plan_paths_, out):
    plans = [(Path(p), json.loads(Path(p).read_text(encoding="utf-8"))) for p in plan_paths_]
    tot = {k: sum(pl["totals"][k] for _, pl in plans) for k in
           ("files", "bytes", "delete_files", "delete_bytes", "free_bytes", "keep_bytes", "unsure_files",
            "unsure_bytes", "on_disk_bytes", "on_disk_after_bytes", "small_media_bytes")}
    lines = [f"# Prune dry runs (R325), {datetime.now():%Y-%m-%d}", "",
             "Dry runs only: nothing has been deleted. Each run keeps its take, voice clips, avatar renders, "
             "corrections' plates, uploads, data, plan, log and review files, Premiere projects, anything CATALOG.md "
             "lists as paid, and its passed final's MP4s; the rebuildable media in its round and work folders would "
             "go, whatever its size (R325's rendered layers, finals, stills, frames and stems). Sizes are decimal GB.",
             "",
             "| Run | Kept final | On disk now | Would free | Would keep (on disk after) | Kept, unsure "
             "| Media under 1 MB in round folders |",
             "|---|---|---:|---:|---:|---:|---:|"]

    def small_cell(t, keep_small):
        return f"{human(t.get('small_media_bytes', 0))} ({'kept: `--keep-small`' if keep_small else 'on the list'})"

    for _, pl in plans:
        t = pl["totals"]
        lines.append(f"| `{pl['run_name']}` | `{pl['keep_final']}` | {human(t['on_disk_bytes'])} | "
                     f"**{human(t['free_bytes'])}** | {human(t['on_disk_after_bytes'])} | {_n(t['unsure_files'])}, "
                     f"{human(t['unsure_bytes'])} | {small_cell(t, pl.get('keep_small'))} |")
    lines.append(f"| **All** | | {human(tot['on_disk_bytes'])} | **{human(tot['free_bytes'])}** | "
                 f"{human(tot['on_disk_after_bytes'])} | {_n(tot['unsure_files'])}, {human(tot['unsure_bytes'])} | "
                 f"{human(tot['small_media_bytes'])} |")
    lines += ["", "To delete a run's list once David agrees, use the exact command in its section (it recomputes the "
              "list and refuses if anything changed).", "",
              "## Kept, unsure: every run's (they stay until David decides)", ""]
    unsure = [(pl["run_name"], u) for _, pl in plans for u in pl["unsure"]]
    if unsure:
        lines += ["| Run | File | Size | Why it's unsure |", "|---|---|---:|---|"]
        lines += [f"| `{r}` | `{u['path']}` | {human(u['size'])} | {u['why']} |"
                  for r, u in sorted(unsure, key=lambda x: -x[1]["size"])[:60]]
        if len(unsure) > 60:
            lines.append(f"| | ... {len(unsure) - 60:,} more in the runs' sections | | |")
    else:
        lines.append("None.")
    lines.append("")
    for p, pl in plans:
        lines.append(markdown(pl, level=2, plan_path=str(p)))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text("\n".join(lines), encoding="utf-8")
    return out


# ---- the deletion ----------------------------------------------------------------------------------------------------

def _key(d):
    return (d["path"], d["size"], d["mtime_ns"])


def stale(old, new):
    """What differs between two plans' delete lists, as text lines; [] when they match."""
    a, b = {_key(d) for d in old["delete"]}, {_key(d) for d in new["delete"]}
    pa, pb = {d["path"] for d in old["delete"]}, {d["path"] for d in new["delete"]}
    changed = sorted(k[0] for k in (a - b) if k[0] in pb)
    added, gone = sorted(pb - pa), sorted(pa - pb)
    out = []
    for label, items in (("new on the list", added), ("no longer on it", gone), ("changed size or time", changed)):
        if items:
            out.append(f"{len(items)} {label}: " + ", ".join(items[:10]) + (" ..." if len(items) > 10 else ""))
    return out


def _log_notes(run, plan):
    """What the prune leaves behind that R325 accepts (Fable's N12), one line each."""
    notes = []
    if plan["totals"].get("premiere_projects_kept"):
        notes.append("The Premiere projects kept here open with their deleted layers offline; the published MP4 is "
                     "the master (R325).")
    if (Path(run) / "avatar" / "avatar.json").exists() and any(d["path"].lower().startswith("graphics/")
                                                               for d in plan["delete"]):
        notes.append("`avatar/avatar.json`'s graphics entries point at deleted `graphics/` transcodes until the avatar "
                     "step runs again (`pipeline.edit.avatar` remakes a missing one from the kept `avatar/` files).")
    return "".join(f"{n}\n" for n in notes) + ("\n" if notes else "")


def delete(run, plan, plan_path):
    """Delete the plan's list in `run` (already recomputed and matched): each file checked against its plan entry
    just before it goes and kept inside the run, each path logged in PRUNED_<date>.md, then the folders the deletion
    emptied removed. The log's summary is written however the loop ends (Ctrl-C included). Returns (files deleted,
    bytes, [(path, error)], [folders removed], the log's path)."""
    run = Path(run)
    log_path = run / f"PRUNED_{datetime.now():%Y%m%d}.md"
    first = not log_path.exists()
    ok_dirs = {_norm(run): True}

    def safe_dir(d):
        """d and every folder between it and the run are real folders inside it (no link swapped in since)."""
        k = _norm(d)
        if k not in ok_dirs:
            ok_dirs[k] = _under(d, run) and d.is_dir() and not _is_link(d) and safe_dir(d.parent)
        return ok_dirs[k]

    deleted, nbytes, failed, parents, removed, stopped = 0, 0, [], set(), [], True
    t = plan["totals"]
    with open(log_path, "a", encoding="utf-8", newline="\n") as log:
        log.write(("" if first else "\n---\n\n") + f"# Pruned {run.name} (R325), {datetime.now():%Y-%m-%d %H:%M}\n\n"
                  f"Kept final `{plan['keep_final']}`; plan `{plan_path}` ({t['delete_files']:,} files, "
                  f"{human(t['delete_bytes'])}, frees {human(t['free_bytes'])}).\n\n" + _log_notes(run, plan)
                  + "## Deleted\n\n")
        try:
            for i, d in enumerate(plan["delete"]):
                p = run / d["path"]
                try:
                    if not _under(p, run):
                        raise OSError("outside the run")
                    if not safe_dir(p.parent) or _is_link(p) or not p.is_file():
                        raise OSError("not a plain file in the run any more")
                    st = os.lstat(p)
                    if st.st_size != d["size"] or st.st_mtime_ns != d["mtime_ns"]:
                        raise OSError("changed since the plan")
                    try:
                        os.remove(p)
                    except PermissionError:
                        if not getattr(st, "st_file_attributes", 0) & READONLY:
                            raise
                        os.chmod(p, stat.S_IWRITE)
                        os.remove(p)
                except OSError as e:
                    failed.append((d["path"], str(e)))
                    log.write(f"- NOT DELETED `{d['path']}`: {e}\n")
                    continue
                deleted += 1
                nbytes += d["size"]
                log.write(f"- `{d['path']}` ({human(d['size'])})\n")
                q = p.parent
                while _under(q, run):
                    parents.add(q)
                    q = q.parent
                if i % 500 == 0:
                    log.flush()
            for q in sorted(parents, key=lambda q: -len(q.parts)):
                try:
                    if safe_dir(q) and not any(os.scandir(q)):
                        os.rmdir(q)
                        removed.append(q.relative_to(run).as_posix())
                except OSError:
                    pass
            stopped = False
        finally:
            log.write("\n## Empty folders removed\n\n" + ("".join(f"- `{r}/`\n" for r in removed) or "None.\n"))
            log.write(("\nSTOPPED EARLY: the rest of the list is still there.\n" if stopped else "")
                      + f"\n{deleted:,} files deleted ({human(nbytes)}); {len(failed)} not deleted; {len(removed)} "
                      "empty folders removed.\n")
    return deleted, nbytes, failed, removed, log_path


# ---- the command -----------------------------------------------------------------------------------------------------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run", nargs="?", help="a run's name (in runs/) or its folder")
    ap.add_argument("--keep-final", help="the passed final's folder, e.g. final_remotion_r5")
    ap.add_argument("--delete", action="store_true", help="delete the --plan's list (default: a dry run)")
    ap.add_argument("--plan", help="the dry run's .json that --delete carries out")
    ap.add_argument("--out", help="dry run: the folder for the plan (default: the run folder); --combine: the .md")
    ap.add_argument("--keep-small", action="store_true", help="keep media under 1 MB in the round and work folders "
                    "(R325 deletes it: frame sequences, GBs in each Remotion final's public/f/)")
    ap.add_argument("--also-keep", action="append", default=[], metavar="FOLDER", help="keep this folder (relative "
                    "to the run) whole, because something still reads it; repeatable")
    ap.add_argument("--combine", nargs="+", metavar="PLAN", help="several plans' .json into one report (--out)")
    a = ap.parse_args(argv)
    if a.combine:
        if not a.out:
            raise SystemExit("--combine needs --out=<report.md>")
        print(combine(a.combine, a.out))
        return 0
    if not a.run or not a.keep_final:
        raise SystemExit("give a run and --keep-final=<the passed final's folder>")
    if a.delete and not a.plan:
        raise SystemExit("refused: --delete carries out a dry run's plan; run without --delete first, then pass "
                         "--plan=<its .json>")
    run = resolve_run(a.run)
    refuse_if_rendering()
    plan = build_plan(run, a.keep_final, keep_small=a.keep_small, also_keep=a.also_keep)
    plan["warnings"] += refuse_if_premiere(run, plan["prlocks"], a.delete)
    t = plan["totals"]
    if not a.delete:
        out_dir = Path(a.out) if a.out else run
        out_dir.mkdir(parents=True, exist_ok=True)
        jp, mp = plan_paths(out_dir, run.name, a.keep_small)
        jp.write_text(dump_plan(plan), encoding="utf-8")
        mp.write_text(markdown(plan, plan_path=str(jp)), encoding="utf-8")
        print(f"{run.name}: would delete {t['delete_files']:,} files ({human(t['delete_bytes'])}, frees "
              f"{human(t['free_bytes'])}); keeps {t['keep_files']:,} ({human(t['keep_bytes'])}), "
              f"{t['unsure_files']:,} of them unsure ({human(t['unsure_bytes'])}). Nothing deleted.\n  {mp}\n  {jp}")
        for w in plan["warnings"]:
            print(f"  warning: {w}")
        return 0
    old = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    if old.get("tool") != "prune_run" or old.get("version") != PLAN_VERSION:
        raise SystemExit(f"refused: {a.plan} isn't a prune_run plan of version {PLAN_VERSION}; make a new dry run")
    if _norm(old.get("run", "")) != _norm(run) or old.get("keep_final", "").lower() != a.keep_final.lower():
        raise SystemExit(f"refused: {a.plan} is for {old.get('run')} keeping {old.get('keep_final')}, not {run} "
                         f"keeping {a.keep_final}")
    if bool(old.get("keep_small")) != a.keep_small:
        raise SystemExit(f"refused: {a.plan} was made {'with' if old.get('keep_small') else 'without'} --keep-small; "
                         "give the same choice")
    if sorted(x.lower() for x in old.get("also_keep", [])) != sorted(x.lower() for x in plan["also_keep"]):
        raise SystemExit(f"refused: {a.plan} was made with --also-keep={old.get('also_keep', [])}, not "
                         f"{plan['also_keep']}; give the same folders")
    diff = stale(old, plan)
    if diff:
        raise SystemExit("refused: the run changed since the dry run; nothing deleted. Run the dry run again.\n  "
                         + "\n  ".join(diff))
    n, b, failed, removed, log_path = delete(run, plan, a.plan)
    print(f"{run.name}: deleted {n:,} files ({human(b)}); {len(removed)} empty folders removed; log {log_path}")
    if failed:
        print(f"  {len(failed)} not deleted (see the log): " + ", ".join(p for p, _ in failed[:10]))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
