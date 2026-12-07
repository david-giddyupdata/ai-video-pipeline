"""At most a few ML workers of one kind at once, machine-wide (2026-11-07: six line checks' OCR workers at once held
about 13 GB, free RAM fell to 0.2 GB of 31.5, and Tableau's "Your system is low on memory" dialog broke a rehearsal
mid-drop). pipeline.ml.paths.run takes a slot for the workers in LIMITS before it starts one, and waits for one (a
line printed once) while all are taken. A slot is a folder in TEMP/aidv_ml_slots holding its owner's pid; a slot
whose owner has exited is freed by the next one to look. Workers not in LIMITS start at once, as before."""
import os
import shutil
import time
from contextlib import contextmanager
from pathlib import Path

LIMITS = {"ocr_worker": 2, "align_worker": 2}
POLL_S = 3.0
MAX_WAIT_S = 2 * 3600          # past this a worker starts anyway, said so (a wedged slot never stops a build)


def root():
    return Path(os.environ.get("TEMP") or os.environ.get("TMP") or ".") / "aidv_ml_slots"


def created(pid):
    """The process's creation time (Windows FILETIME, 100 ns units), or None when it can't be read. A slot records it
    beside the pid, so a pid Windows has handed to a new process doesn't keep a dead owner's slot (Fable's S5.2)."""
    if os.name != "nt" or pid <= 0:
        return None
    import ctypes
    from ctypes import wintypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x1000, False, pid)              # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        t = [wintypes.FILETIME() for _ in range(4)]
        if not k.GetProcessTimes(h, *[ctypes.byref(x) for x in t]):
            return None
        return (t[0].dwHighDateTime << 32) | t[0].dwLowDateTime
    finally:
        k.CloseHandle(h)


def alive(pid, born=None):
    """Whether the process `pid` still runs and, given `born` (its creation time when the slot was taken), is still
    that process (Windows: OpenProcess and its exit code; os.kill(pid, 0) would end it). Same user, no elevation here:
    an OpenProcess refused for rights would read as gone (Fable's N5.6)."""
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k = ctypes.windll.kernel32
        h = k.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code))
        k.CloseHandle(h)
        if not (bool(ok) and code.value == 259):       # STILL_ACTIVE
            return False
        return born is None or created(pid) in (None, born)
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def _owner(d):
    """(pid, creation time or None) from a slot's pid file; (-1, None) when unreadable."""
    try:
        parts = (d / "pid").read_text(encoding="utf-8").split()
        return int(parts[0]), (int(parts[1]) if len(parts) > 2 else None)
    except (OSError, ValueError, IndexError):
        return -1, None


def _try(d):
    try:
        d.mkdir(parents=True)
    except FileExistsError:
        pid, born = _owner(d)
        if pid < 0:
            try:
                if time.time() - d.stat().st_mtime < 10:   # being written by its owner just now
                    return False
            except OSError:
                return False
        if alive(pid, born):
            return False
        gone = d.with_name(f"{d.name}.stale_{os.getpid()}_{time.time_ns()}")
        try:                                            # Fable's S5.1: one renamer wins the dead owner's slot; a
            os.replace(d, gone)                         # loser's rename fails and it waits, so two never share it
        except OSError:
            return False
        shutil.rmtree(gone, ignore_errors=True)
        try:
            d.mkdir(parents=True)
        except FileExistsError:
            return False
    me = os.getpid()
    born = created(me)
    stamp = time.strftime("%H:%M:%S")
    line = f"{me} {born} {stamp}" if born is not None else f"{me} {stamp}"
    (d / "pid").write_text(line + "\n", encoding="utf-8")
    return True


@contextmanager
def slot(worker, limit=None, poll_s=POLL_S, max_wait_s=MAX_WAIT_S):
    n = limit if limit is not None else LIMITS.get(worker)
    if not n:
        yield None
        return
    start, said, got = time.time(), False, None
    while got is None:
        for i in range(n):
            d = root() / f"{worker}_{i}"
            if _try(d):
                got = d
                break
        if got is None:
            if time.time() - start > max_wait_s:
                print(f"  slots: no {worker} slot free in {max_wait_s / 60:.0f} min: starting anyway", flush=True)
                break
            if not said:
                print(f"  slots: {n} {worker} jobs already running on this PC: waiting for one to end", flush=True)
                said = True
            time.sleep(poll_s)
    try:
        yield got
    finally:
        if got is not None:
            shutil.rmtree(got, ignore_errors=True)
