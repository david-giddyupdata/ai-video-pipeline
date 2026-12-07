"""Whether ML work (the aligner, OCR, Whisper) may start on the GPU now.

A take records with OBS on the GPU. On 2026-11-07 the batch's ML work on the GPU (each narration build's aligner and
clip-words Whisper, the line checks' OCR) beside Blender hung the GPU once (D3D11 "Device Removed" 887A0006: OBS's
"Source Cleanup Error ... will now exit", 03-B's take stopped before recording) and cost 03-B's next take 992 of its
1,157 OBS render frames. So while a take holds pipeline.s1.TakeLock's file (aidv_take.lock), while the desktop has a
countdown or hands-off stretch (tools/desktop_status.py's status.json: the minute before every take), or a take about to start
holds aidv_gpu_hold.lock (written by whoever is waiting for a quiet GPU before a take: `python -m pipeline.ml.gpu
hold|release`), a NEW ML job runs on the CPU instead and says so. A job already running keeps its device. A lock file
older than STALE_S is ignored (a take that crashed without its finally).

    python -m pipeline.ml.gpu show | hold | release
"""
import os
import sys
import time
from datetime import datetime
from pathlib import Path

NAMES = ("aidv_take.lock", "aidv_gpu_hold.lock")
HOLD = "aidv_gpu_hold.lock"
STALE_S = 3 * 3600


def _dirs():
    out = []
    for d in (os.environ.get("TEMP"), os.environ.get("TMP"),
              os.path.join(os.environ.get("LOCALAPPDATA", ""), "Temp") if os.environ.get("LOCALAPPDATA") else None):
        if d and Path(d) not in out:
            out.append(Path(d))
    return out


DESKTOP_STALE_S = 30 * 60      # tools/desktop_status.py's STALE_MIN: a stretch this far past its "until" is over
WARN_STALE_S = 10 * 60         # its WARN_STALE_MIN: a warning this far past its "start_at" without going busy is dead


def _desktop_status():
    """tools/desktop_status.py's status file (AIDV_DESKTOP_DIR in tests)."""
    d = os.environ.get("AIDV_DESKTOP_DIR") or str(Path(__file__).resolve().parents[2] / "runs" / "_desktop")
    return Path(d) / "status.json"


def _desktop_live(now):
    """The desktop's countdown or hands-off stretch (R485), if one is live: the minute's warning before every take is
    when a new GPU job must stop starting (Fable's S5.3: a job begun a second before the take kept the GPU through
    it). Mappings and HeyGen stretches count too; the ML work only runs slower on the CPU meanwhile."""
    import json
    p = _desktop_status()
    try:
        s = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(s, dict) or s.get("state") not in ("warning", "busy"):
        return None
    try:                                           # tools/desktop_status.py's own _live(): a busy stretch until 30 min
        if s["state"] == "busy":                   # past its "until", a warning until 10 min past its "start_at"
            end = datetime.fromisoformat(s["until"]).timestamp() + DESKTOP_STALE_S
        else:                                      # (Fable's part 2, S1.6: a driver killed between warn and busy)
            end = datetime.fromisoformat(s["start_at"]).timestamp() + WARN_STALE_S
    except (KeyError, TypeError, ValueError):
        return None
    return p if now <= end else None


def held(now=None):
    """The held lock (a take recording or about to: the take's lock, the GPU hold, or the desktop's countdown or
    hands-off stretch), else None."""
    now = time.time() if now is None else now
    for d in _dirs():
        for n in NAMES:
            p = d / n
            try:
                if now - p.stat().st_mtime < STALE_S:
                    return p
            except OSError:
                continue
    return _desktop_live(now)


def device(want, quiet=False):
    """want ("cuda", "cpu", "auto", ...) unchanged, except a GPU request while a take holds its lock: "cpu"."""
    if str(want).lower() in ("cpu",):
        return want
    h = held()
    if h is None:
        return want
    if not quiet:
        what = "the desktop's countdown or hands-off stretch" if h.name == "status.json" else f"{h.name} is held"
        print(f"  gpu: {what} (a take records or is about to): the CPU instead", flush=True)
    return "cpu"


def _hold_path():
    return _dirs()[0] / HOLD


def main(argv):
    cmd = argv[0] if argv else "show"
    if cmd == "hold":
        _hold_path().write_text(f"{datetime.now().isoformat(timespec='seconds')} pipeline.ml.gpu hold\n",
                                encoding="utf-8")
        print(f"held: {_hold_path()}")
    elif cmd == "release":
        _hold_path().unlink(missing_ok=True)
        print("released")
    elif cmd == "show":
        h = held()
        print(f"HELD: {h}" if h else "free: ML work may use the GPU")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
