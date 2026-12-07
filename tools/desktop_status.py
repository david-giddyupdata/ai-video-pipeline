"""Who has the desktop: hands-off work (a desktop take, a rehearsal, a mapping session drive the real mouse) against
David's own use and against each other, so he can ask from his phone whether he may touch the machine and get an
answer at once, and two builds never drive the mouse together (R484). Before any stretch, a minute's warning with a
countdown on the main monitor (R485, tools/desktop_countdown.py).

    python tools/desktop_status.py show                                   # FREE, WARNING, HANDS OFF, HELD
    python tools/desktop_status.py wait-free [--owner=X] [--max-minutes=N]   # wait until no hold and no one else's
                                                                          # warning or hands-off work (exit 1 at the cap)
    python tools/desktop_status.py warn "<what>" --minutes=N [--owner=X] [--lead=S]   # R485: the minute's warning
                                                                          # (lead >= 60 s): the countdown starts on the
                                                                          # main monitor; prints the phone ping to send
    python tools/desktop_status.py busy "<what>" --minutes=N [--owner=X] [--no-wait]   # take the desktop: waits out
                                                                          # the warning (warns first if none), then goes
                                                                          # busy; refused (exit 1) while David holds it,
                                                                          # if he takes it during the warning, or while
                                                                          # another owner has it; --no-wait refuses
                                                                          # instead of waiting
    python tools/desktop_status.py free [--owner=X]                       # give it back (refused if another owner's)
    python tools/desktop_status.py hold ["<note>"]                        # David is using it: no hands-off work starts,
                                                                          # and a warning running now is cancelled
    python tools/desktop_status.py release                                # he's done

A driver's loop: wait-free, warn (and send David the phone ping it prints, R485: at the warning, not the start), then
busy, which returns once the minute is up; if busy is refused (David held it, or another build took it first), wait-free
again, then warn again: a warning David interrupted is cancelled, so the retry gets a fresh full minute and a fresh ping.
busy alone still works: it warns, waits the minute out and goes busy, but then nobody has sent the ping. A stretch that
runs long should renew with busy again (no wait) before it is STALE_MIN past its estimate. Always pass --owner (an owner
left out is "default"). Someone else's hands-off work counts as stale (and the desktop as free) once it is STALE_MIN past
its own estimate, and a warning once WARN_STALE_MIN past its start without going busy, so a build that died doesn't
block the rest. David's hold is the hold file's existence (an empty or damaged one still holds). The files are
runs/_desktop/status.json, hold.json and lock (around each check-then-write; AIDV_DESKTOP_DIR moves them, for tests;
the countdown starts only for the real folder unless AIDV_DESKTOP_OVERLAY=1, and never with AIDV_DESKTOP_NO_OVERLAY=1).
A take also holds pipeline.s1.TakeLock (renders wait); the desktop driver stops on input it didn't send (R467), so
touching mid-run costs a retake, never damage.
"""
import json
import math
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

DEFAULT_DIR = Path(__file__).resolve().parents[1] / "runs" / "_desktop"
DIR = Path(os.environ.get("AIDV_DESKTOP_DIR") or DEFAULT_DIR)   # tests
STATUS, HOLD = DIR / "status.json", DIR / "hold.json"
RESERVE = DIR / "reserve.json"   # the next stretch is promised to one owner (2026-11-06 night: the HeyGen submits lost
                                 # every free moment to four build agents' 2 s loops); live until its "until"
STALE_MIN = 30
LEAD_S = 60                 # R485: at least a minute's warning before any hands-off stretch
WARN_STALE_MIN = 10         # a warning whose start passed this long ago without going busy is dead
REARM_S = 5                 # warn re-arms its own warning once its start is this far past (it was interrupted)
LOCK_TRIES, LOCK_STEP_S, LOCK_STALE_S = 250, 0.02, 30
IO_TRIES, IO_STEP_S = 50, 0.01
LOG_MAX = 256 * 1024


def _now():
    return datetime.now().astimezone()


def _iso(t):
    return t.isoformat(timespec="seconds")


def _ts(s):
    return datetime.fromisoformat(s)


def _read(p):
    """The file's JSON, or None (missing or not JSON). Retries while another process replaces it (Windows opens
    without FILE_SHARE_DELETE, so a reader and a replace can collide)."""
    for i in range(IO_TRIES):
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except PermissionError:
            if i == IO_TRIES - 1:
                raise
            time.sleep(IO_STEP_S)
        except (OSError, ValueError):
            return None


def _write(p, d):
    DIR.mkdir(parents=True, exist_ok=True)
    for old in DIR.glob("*.tmp"):                    # left by an earlier failed replace
        try:
            if time.time() - old.stat().st_mtime > 60:
                old.unlink()
        except OSError:
            pass
    tmp = p.with_suffix(f".{time.time_ns()}.tmp")
    tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
    for i in range(IO_TRIES):
        try:
            tmp.replace(p)
            return
        except PermissionError:                      # a reader (the countdown polls 4 times a second) has it open
            if i == IO_TRIES - 1:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(IO_STEP_S)


def _unlink(p):
    """Remove p, retried as _write retries: a reader with the file open makes Windows refuse (WinError 32)."""
    for i in range(IO_TRIES):
        try:
            p.unlink(missing_ok=True)
            return
        except PermissionError:
            if i == IO_TRIES - 1:
                raise
            time.sleep(IO_STEP_S)


def _held():
    """David's hold: the file's existence, whatever is in it (fail safe)."""
    return HOLD.exists()


_depth = 0


@contextmanager
def _locked():
    """One check-then-write at a time across processes (a lock file made with O_EXCL; a stale one is taken over)."""
    global _depth
    if _depth:
        _depth += 1
        try:
            yield
        finally:
            _depth -= 1
        return
    DIR.mkdir(parents=True, exist_ok=True)
    lock = DIR / "lock"
    for _ in range(LOCK_TRIES):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > LOCK_STALE_S:
                    lock.unlink()
                    continue
            except OSError:
                pass
            time.sleep(LOCK_STEP_S)
    else:
        raise SystemExit(f"desktop_status: the lock {lock} stayed taken; another driver is stuck in it")
    os.write(fd, f"{os.getpid()}".encode())
    _depth = 1
    try:
        yield
    finally:
        _depth = 0
        os.close(fd)
        try:
            lock.unlink()
        except OSError:
            pass


def _live():
    """The live warning or hands-off record, or None (none, free, or stale)."""
    s = _read(STATUS)
    if not s:
        return None
    try:
        if s.get("state") == "busy":
            return None if _now() > _ts(s["until"]) + timedelta(minutes=STALE_MIN) else s
        if s.get("state") == "warning":
            return None if _now() > _ts(s["start_at"]) + timedelta(minutes=WARN_STALE_MIN) else s
    except (KeyError, TypeError, ValueError):
        return None
    return None


def _busy():
    """The live hands-off record, or None (none, a warning, or stale)."""
    s = _live()
    return s if s and s["state"] == "busy" else None


def _other(owner):
    s = _live()
    return s if s and s.get("owner", "default") != owner else None


def _mine(owner):
    s = _live()
    return s if s and s.get("owner", "default") == owner else None


def _reserved(owner=None):
    """The live reservation (the next stretch promised to one owner), or None; with owner, only another owner's."""
    r = _read(RESERVE)
    try:
        if r and _now() <= _ts(r["until"]) and (owner is None or r.get("owner", "default") != owner):
            return r
    except (KeyError, TypeError, ValueError):
        return None
    return None


def reserve(what, minutes, owner="default"):
    """Promise the next stretch to owner for up to minutes: no other owner may warn meanwhile (a stretch already
    running or counting down goes on). Owner's own busy consumes it. Refused while another owner's is live."""
    with _locked():
        other = _reserved(owner)
        if other:
            print(f"refused: reserved for {other.get('owner')} until {other['until'][11:16]}")
            return None
        now = _now()
        rec = {"owner": owner, "what": what, "since": _iso(now), "until": _iso(now + timedelta(minutes=_minutes(minutes)))}
        _write(RESERVE, rec)
    print(show())
    return rec


def unreserve(owner="default"):
    with _locked():
        r = _read(RESERVE)
        if r and r.get("owner", "default") == owner:
            _unlink(RESERVE)
    print(show())


def show():
    s = _live()
    if _held():
        h = _read(HOLD) or {}
        since = str(h.get("since", ""))[11:16] or "?"
        return f"HELD by David since {since}" + (f" ({h['note']})" if h.get("note") else "")
    if s and s["state"] == "warning":
        secs = math.ceil((_ts(s["start_at"]) - _now()).total_seconds())
        when = f"in {secs} s" if secs > 0 else f"due {-secs} s ago"
        return (f"WARNING: hands-off work starts at {s['start_at'][11:19]} ({when}): {s['what']} "
                f"({s.get('owner', 'default')}), until about {s['until'][11:16]}")
    if s:
        left = round((_ts(s["until"]) - _now()).total_seconds() / 60)
        return (f"HANDS OFF: {s['what']} ({s.get('owner', 'default')}), since {s['since'][11:16]}, until about "
                f"{s['until'][11:16]}" + (f" ({left} min left)" if left >= 0 else f" (running {-left} min past its "
                                                                                  "estimate)"))
    r = _reserved()
    if r:
        return f"RESERVED for {r.get('owner', 'default')} until about {r['until'][11:16]}: {r.get('what', '')}"
    st = _read(STATUS)
    if st and st.get("state") == "free":
        return f"FREE since {str(st.get('since', ''))[11:16]}" + (f" ({st['note']})" if st.get("note") else "")
    return "FREE"


def _launch_overlay():
    """Start tools/desktop_countdown.py, detached and without a console (it keeps one copy running itself). Only for
    the real status folder, so tests never put a window on the screen."""
    if os.environ.get("AIDV_DESKTOP_NO_OVERLAY"):
        return None
    if DIR.resolve() != DEFAULT_DIR.resolve() and not os.environ.get("AIDV_DESKTOP_OVERLAY"):
        return None
    script = Path(__file__).with_name("desktop_countdown.py")
    exe = Path(sys.executable)
    if exe.with_name("pythonw.exe").exists():
        exe = exe.with_name("pythonw.exe")
    DIR.mkdir(parents=True, exist_ok=True)
    logp = DIR / "countdown.log"
    try:
        if logp.stat().st_size > LOG_MAX:
            logp.unlink()
    except OSError:
        pass
    log = open(logp, "ab")
    flags = 0x00000008 | 0x00000200 | 0x08000000   # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
    try:
        for extra in (0x01000000, 0):                # CREATE_BREAKAWAY_FROM_JOB first, so the caller's shell can end
            try:
                return subprocess.Popen([str(exe), "-X", "utf8", str(script), f"--dir={DIR}"], stdin=subprocess.DEVNULL,
                                        stdout=log, stderr=log, creationflags=flags | extra, close_fds=True)
            except OSError:
                continue
    finally:
        log.close()
    return None


def _ping_text(rec):
    mins = round((_ts(rec["until"]) - _ts(rec["start_at"])).total_seconds() / 60)
    return (f"Hands off the desktop from {rec['start_at'][11:16]} for about {mins} min: {rec['what']}. "
            "Say 'hold' to stop it.")


def _minutes(m):
    """A stretch is at least a minute: a 0 or negative estimate would ping "about 0 min" and close the plate at once."""
    m = float(m)
    if m < 1:
        print(f"(--minutes={m:g} raised to 1)")
    return max(1.0, m)


def warn(what, minutes, owner="default", lead=LEAD_S):
    """R485: the minute's warning. Returns the warning record (or the stretch already running), None if refused.
    An own warning still counting down is kept (its clock runs on); one whose start passed without going busy was
    interrupted, so it is replaced by a fresh full minute and a fresh ping."""
    with _locked():
        if _held() or _other(owner) or (_reserved(owner) and not _mine(owner)):
            print(f"refused: {show()}")
            return None
        cur = _mine(owner)
        if cur and (cur["state"] == "busy" or _now() <= _ts(cur["start_at"]) + timedelta(seconds=REARM_S)):
            print(show())
            return cur
        now = _now()
        start = now + timedelta(seconds=max(LEAD_S, float(lead)))
        rec = {"state": "warning", "what": what, "owner": owner, "since": _iso(now), "warn_at": _iso(now),
               "start_at": _iso(start), "until": _iso(start + timedelta(minutes=_minutes(minutes)))}
        rec["ping"] = _ping_text(rec)
        _write(STATUS, rec)
        if (_read(STATUS) or {}).get("owner") != owner:   # belt and braces: the lock should make this impossible
            print(f"refused (another driver wrote first): {show()}")
            return None
    _launch_overlay()
    print(show())
    print(f"PING DAVID NOW (phone notice, R485): {rec['ping']}")
    return rec


def _cancel(owner, why):
    """End owner's warning (owner None: anyone's), so it can't be reused: the next stretch warns afresh."""
    with _locked():
        s = _read(STATUS)
        if s and s.get("state") == "warning" and (owner is None or s.get("owner", "default") == owner):
            _write(STATUS, {"state": "free", "since": _iso(_now()), "note": f"cancelled: {why}"})


def busy(what, minutes=None, owner="default", wait=True):
    """Take the desktop after the warning (R485). True when busy; False when refused."""
    with _locked():
        if _held():
            _cancel(owner, "David holds the desktop")
            print(f"refused: {show()}")
            return False
        if _other(owner):
            print(f"refused: {show()}")
            return False
        cur = _mine(owner)
    if not (cur and cur["state"] == "busy"):
        if not cur:
            if not wait:
                print("refused: no warning yet (R485). Run: python tools/desktop_status.py warn \"<what>\" "
                      f"--minutes=N --owner={owner}, send the ping, then busy")
                return False
            cur = warn(what or "hands-off work", minutes if minutes is not None else 30, owner)
            if not cur:
                return False
        ready = max(_ts(cur["start_at"]), _ts(cur["warn_at"]) + timedelta(seconds=LEAD_S))
        while _now() < ready:
            if not wait:
                print(f"refused: too early, the warning runs {math.ceil((ready - _now()).total_seconds())} s more")
                return False
            if _held() or _other(owner) or not _mine(owner):
                why = "David took the desktop" if _held() else "the warning is gone"
                _cancel(owner, why)
                print(f"refused ({why} during the warning): {show()}")
                return False
            time.sleep(min(1.0, max(0.05, (ready - _now()).total_seconds())))
        if minutes is None:
            minutes = (_ts(cur["until"]) - _ts(cur["start_at"])).total_seconds() / 60
    elif minutes is None:
        minutes = 30
    with _locked():
        if _held() or _other(owner) or not _mine(owner):
            why = "David took the desktop" if _held() else "the warning is gone"
            _cancel(owner, why)
            print(f"refused ({why} during the warning): {show()}")
            return False
        now = _now()
        rec = {"state": "busy", "what": what or cur.get("what", "hands-off work"), "owner": owner,
               "since": _iso(now), "until": _iso(now + timedelta(minutes=_minutes(minutes)))}
        if cur.get("warn_at"):
            rec["warn_at"] = cur["warn_at"]
        _write(STATUS, rec)
        r = _read(RESERVE)
        if r and r.get("owner", "default") == owner:      # the promise is kept: consumed
            _unlink(RESERVE)
    _launch_overlay()                                # one copy only: it shows "Working" if the warning's was closed
    print(show())
    return True


def free(owner="default"):
    with _locked():
        if _other(owner):
            print(f"refused (not yours): {show()}")
            return False
        _write(STATUS, {"state": "free", "since": _iso(_now())})
    print(show())
    return True


def hold(note=""):
    """David claims the desktop: no new stretch starts, and a warning counting down now is cancelled (any owner's),
    so a driver's retry after his release starts a fresh minute with a fresh ping. A running stretch is left to its
    driver (R467's guard stops it on his first touch)."""
    with _locked():
        _write(HOLD, {"since": _iso(_now()), "note": note})
        _cancel(None, "David holds the desktop")
    print(show())


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        raise SystemExit(__doc__)
    cmd, rest = argv[0], argv[1:]
    opts = dict(a[2:].split("=", 1) for a in rest if a.startswith("--") and "=" in a)
    flags = {a[2:] for a in rest if a.startswith("--") and "=" not in a}
    args = [a for a in rest if not a.startswith("--")]
    owner = opts.get("owner", "default")
    if cmd == "show":
        print(show())
    elif cmd == "warn":
        if not warn(args[0] if args else "hands-off work", float(opts.get("minutes", 30)), owner,
                    float(opts.get("lead", LEAD_S))):
            raise SystemExit(1)
    elif cmd == "busy":
        mins = float(opts["minutes"]) if "minutes" in opts else None
        if not busy(args[0] if args else None, mins, owner, wait="no-wait" not in flags):
            raise SystemExit(1)
    elif cmd == "free":
        if not free(owner):
            raise SystemExit(1)
    elif cmd == "reserve":
        if not reserve(args[0] if args else "the next stretch", float(opts.get("minutes", 30)), owner):
            raise SystemExit(1)
    elif cmd == "unreserve":
        unreserve(owner)
    elif cmd == "hold":
        hold(args[0] if args else "")
    elif cmd == "release":
        HOLD.unlink(missing_ok=True)
        print(show())
    elif cmd == "wait-free":
        end = time.time() + 60 * float(opts.get("max-minutes", 120))
        while _held() or _other(owner) or _reserved(owner):
            if time.time() > end:
                print(f"still not free: {show()}")
                raise SystemExit(1)
            time.sleep(15)
        print(show())
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
