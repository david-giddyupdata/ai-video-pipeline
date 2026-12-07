"""Remotion's temp folders, each removed by the process that made it (R625, proposal F; 04-C, 2026-11-17).

Every Remotion script (remotion/scripts/stills.mjs, stage.mjs, ctas.mjs, final.mjs, reel.mjs and
remotion/review/render.mjs) makes an aidv-render-* folder in its TEMP and removes it when it ends. When the renderer's
Chrome still holds its profile at that moment the removal fails and the folder stays: on 2026-11-17 there were 1,297
of them on C: (since 30 October), C: had 259 MB free, and 04-C's span render stopped after 27 s on ENOSPC (GOTCHAS
2026-11-17).

own(tag) is a with-block that gives one node child a temp root of its own, made here, and removes it afterwards, pass
or fail. The child gets the root as TEMP, TMP and TMPDIR (env(root)), which node's os.tmpdir() reads, so its
aidv-render-* folder, Remotion's bundle and Chrome's profile all land inside it. Only a root this process made is
ever removed: another process's folder beside it is never touched. When a held file keeps the root, the processes
whose command line names it (the renderer's Chrome, left behind when node ended) are stopped and the removal is tried
again.

A root's name starts aidv-render- (so research/tj2_04/sweep_temp.py and final_remotion.remove_tmp still match one a
killed process left behind) and carries a scope: the AIDV_RENDER_SCOPE environment variable when it is set, else
"own". tools/video_round.py gives each step a scope of its own and sweeps that scope's roots after the step, so a step
killed at its timeout (where no `finally` runs) leaves nothing either. tools/rebuild/chain_remotion.sh, run by hand,
sets a scope of its own and sweeps it when it ends. The scope "own" (no scope set) is shared by every process and is
never swept.

Only the node child's environment changes, never the Python process's own TEMP: pipeline/ml/slots.py,
pipeline/ml/gpu.py and pipeline/s1.py find each other's slots, GPU hold and take lock through TEMP, and a process given
a private TEMP would no longer see them.

    python -X utf8 -m pipeline.edit.render_tmp sweep --scope=<scope> [--dry]   # a scope's roots in TEMP, removed
    python -X utf8 -m pipeline.edit.render_tmp list                            # every aidv-render-* in TEMP, sizes
"""
import argparse
import itertools
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

PREFIX = "aidv-render-"          # every Remotion script's own folder (fs.mkdtempSync(..., 'aidv-render-')); the manual
                                 # sweep (research/tj2_04/sweep_temp.py) and final_remotion.remove_tmp match it too
SCOPE_ENV = "AIDV_RENDER_SCOPE"  # whose roots these are: set per step by tools/video_round.py, by the chain when run
                                 # by hand; unset, a root's scope is DEFAULT_SCOPE
DEFAULT_SCOPE = "own"            # shared by every process with no scope: never swept (it would reach other processes')
SCOPE_RE = re.compile(r"^[A-Za-z0-9]{3,24}$")   # a scope is short and plain, so its pattern can never match broadly
TRIES = 5                        # removal tries after the holders are stopped, WAIT_S apart. 04-C's leftovers were
WAIT_S = 1.0                     # Chrome profiles still held as node ended (GOTCHAS 2026-11-17); a stopped Chrome lets
                                 # go within a second or two
MINE = set()                     # the roots this process made (make, own); remove() touches no other folder
_N = itertools.count(1)


def temp_dir():
    """Where roots are made: this process's TEMP (C:'s here: video_round's steps and the chain set it so)."""
    return Path(os.environ.get("TEMP") or os.environ.get("TMP") or tempfile.gettempdir())


def scope():
    s = os.environ.get(SCOPE_ENV, "")
    return s if SCOPE_RE.match(s) else DEFAULT_SCOPE


def _key(p):
    return os.path.normcase(os.path.abspath(str(p)))


def make(tag="node", parent=None):
    """A new, empty root made by this process: <TEMP>/aidv-render-<scope>-<tag>-<pid>-<n>."""
    parent = Path(parent) if parent else temp_dir()
    tag = re.sub(r"[^A-Za-z0-9]", "", str(tag))[:12] or "node"
    while True:
        root = parent / f"{PREFIX}{scope()}-{tag}-{os.getpid()}-{next(_N)}"
        try:
            root.mkdir()
        except FileExistsError:                  # a dead process with this pid left one: never reuse it
            continue
        MINE.add(_key(root))
        return root


def env(root, base=None):
    """The node child's environment: base (default this process's), with TEMP, TMP and TMPDIR at root."""
    e = dict(os.environ if base is None else base)
    e.update(TEMP=str(root), TMP=str(root), TMPDIR=str(root))
    return e


def holders(root):
    """The pids of processes whose command line names a path inside root (the renderer's Chrome, its
    --user-data-dir under root). This process is never one."""
    try:
        import psutil
    except ImportError:
        return []
    r = str(Path(root)).lower()
    keys = (r + "\\", r.replace("\\", "/") + "/")    # a separator after the name: root ...-1 never matches ...-12
    found = []
    for p in psutil.process_iter(["pid", "cmdline"]):
        try:
            line = " ".join(p.info.get("cmdline") or []).lower()
        except Exception:                            # a process gone or closed to us mid-listing
            continue
        if p.info.get("pid") != os.getpid() and any(k in line for k in keys):
            found.append(p.info["pid"])
    return found


def stop(pids):
    """Each pid and its children stopped (taskkill /T /F on Windows)."""
    for pid in pids:
        try:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=60)
            else:
                os.kill(int(pid), 9)
        except (OSError, subprocess.SubprocessError):
            pass


def _rmtree(p):
    def again(fn, path, _exc):                       # a read-only file: made writable, tried once more
        try:
            os.chmod(path, stat.S_IWRITE)
            fn(path)
        except OSError:
            pass
    try:
        shutil.rmtree(p, onexc=again)
    except OSError:
        pass


def _say(text):
    try:
        print(text, flush=True)
    except (OSError, ValueError):                    # a closed or narrow console never fails a cleanup
        pass


def clear(root, tries=TRIES, wait_s=WAIT_S, find=holders, kill=stop, sleep=time.sleep):
    """Remove root (no check of whose it is: remove() and sweep() check). True once it is gone."""
    root = Path(root)
    _rmtree(root)
    if not root.exists():
        return True
    pids = find(root)
    if pids:
        kill(pids)
    for _ in range(tries):
        sleep(wait_s)
        _rmtree(root)
        if not root.exists():
            return True
    return False


def remove(root, say=_say, **kw):
    """Remove a root this process made (make, own); any other folder is refused (ValueError). True once it is gone;
    a root still held after the retries is left, said, and taken by the step's sweep or sweep_temp.py."""
    k = _key(root)
    if k not in MINE:
        raise ValueError(f"not a temp root this process made: {root}")
    if clear(root, **kw):
        MINE.discard(k)
        return True
    say(f"could not remove {root} (a file in it is still held): the step's sweep or research/tj2_04/sweep_temp.py "
        "will take it")
    return False


@contextmanager
def own(tag="node", parent=None, say=_say, **kw):
    """with own("linecheck") as root: subprocess.run([...node...], env=env(root)). The root goes afterwards, pass or
    fail; a failure to remove it is said, never raised (it never fails a render that worked, nor hides its error)."""
    root = make(tag, parent)
    try:
        yield root
    finally:
        try:
            remove(root, say=say, **kw)
        except Exception as e:                       # noqa: BLE001 (the cleanup never decides the outcome)
            say(f"could not remove {root}: {e}")


def scoped(scope_, parent=None):
    """The roots of one scope directly in parent (default TEMP): aidv-render-<scope>-*. The default scope and any
    scope not of SCOPE_RE's shape are refused (ValueError)."""
    if not SCOPE_RE.match(scope_ or "") or scope_ == DEFAULT_SCOPE:
        raise ValueError(f"not a scope that may be swept: {scope_!r}")
    parent = Path(parent) if parent else temp_dir()
    return sorted(p for p in parent.glob(f"{PREFIX}{scope_}-*") if p.is_dir())


def sweep(scope_, parent=None, dry=False, say=_say, **kw):
    """Every root of scope_ in parent removed (its holders stopped first, as remove() does). Returns (removed, left).
    Run by tools/video_round.py after each step with the step's own scope, and by chain_remotion.sh at its end."""
    gone, left = [], []
    for p in scoped(scope_, parent):
        if dry:
            left.append(p)
            continue
        (gone if clear(p, **kw) else left).append(p)
        MINE.discard(_key(p))
    for p in ([] if dry else left):
        say(f"could not remove {p} (a file in it is still held): research/tj2_04/sweep_temp.py will take it")
    return gone, left


def _size(p):
    n = 0
    for root, _, files in os.walk(p):
        for f in files:
            try:
                n += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pipeline.edit.render_tmp")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sweep", help="a scope's roots in TEMP, removed")
    s.add_argument("--scope", required=True)
    s.add_argument("--dry", action="store_true")
    sub.add_parser("list", help="every aidv-render-* folder in TEMP, with its size")
    a = ap.parse_args(argv)
    if a.cmd == "sweep":
        try:
            gone, left = sweep(a.scope, dry=a.dry)
        except ValueError as e:
            print(e)
            return 2
        print(f"{'would remove' if a.dry else 'removed'} {len(left) if a.dry else len(gone)}"
              + ("" if a.dry else f", left {len(left)}") + f" (scope {a.scope}, {temp_dir()})")
        return 0
    rows = sorted(temp_dir().glob(PREFIX + "*"))
    total = 0
    for p in rows:
        try:
            when = time.strftime('%Y-%m-%d %H:%M', time.localtime(p.stat().st_mtime))
        except OSError:                              # gone while listed
            continue
        n = _size(p)
        total += n
        print(f"{n / 1e9:7.2f} GB  {when}  {p.name}")
    print(f"{len(rows)} folder(s), {total / 1e9:.1f} GB; {temp_dir().anchor} has "
          f"{shutil.disk_usage(temp_dir()).free / 2**30:.1f} GB free")
    return 0


if __name__ == "__main__":
    sys.exit(main())
