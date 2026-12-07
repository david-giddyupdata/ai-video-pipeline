"""Map a desktop exercise's screens off camera (CREATE_A_VIDEO stage 2 for Tableau): one Tableau process of its own,
kept open between commands, driven with the take's own input and UI Automation.

    python -m pipeline.desktop.explore open <workbook> [--scale=1.25]   # launch, place on the capture monitor
    python -m pipeline.desktop.explore shot <name>                       # the capture monitor -> <state dir>/<name>.png
    python -m pipeline.desktop.explore find "uia=..."                    # every match: type, name, box
    python -m pipeline.desktop.explore dump [text]                       # every element (or those whose name has text)
    python -m pipeline.desktop.explore click "uia=..." [x,y]             # a real click at the point (fractions of the box)
    python -m pipeline.desktop.explore drag "uia=..." "uia=..."          # a real drag, eased
    python -m pipeline.desktop.explore type "text" | press Control+S     # real keys into the app in front
    python -m pipeline.desktop.explore close                             # end the process this tool opened, only it

The state (pid, window) is in runs/_explore_desktop/state.json. Nothing records; R467's guard is off (David may use
the machine while mapping, so don't map while he works). Clicks and keys go only to the explored app (ensure_ours).
"""
import json
import math
import sys
import time
from pathlib import Path

from pipeline.config import CAPTURE_MONITOR_X, RUNS
from pipeline.desktop import inputs, tableau, uia
from pipeline.desktop.runner import ensure_ours, grab

STATE_DIR = RUNS / "_explore_desktop"
STATE = STATE_DIR / "state.json"


def state():
    s = json.loads(STATE.read_text(encoding="utf-8"))
    ident = tuple(s["ident"]) if s.get("ident") else None
    if ident is None or tableau._ident(s["pid"]) != ident:     # closed by hand, its pid reused (Fable r2, 5)
        raise SystemExit("the explored Tableau is gone (or its pid now names another process): run open again")
    tableau._OWN[s["pid"]] = ident
    return s


def ease(x1, y1, dur=0.6):
    x0, y0 = inputs.pos()
    t0 = time.perf_counter()
    while True:
        u = min(1.0, (time.perf_counter() - t0) / dur)
        e = 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2
        inputs.move(x0 + (x1 - x0) * e, y0 + (y1 - y0) * e)
        if u >= 1:
            return
        time.sleep(1 / 60)


def point(f, frac=(0.5, 0.5)):
    return f.box[0] + (f.box[2] - f.box[0]) * frac[0], f.box[1] + (f.box[3] - f.box[1]) * frac[1]


def need(pid, spec):
    f = uia.find(pid, spec)
    if f is None:
        raise SystemExit(f"not found: {spec}")
    return f


def main(argv):
    cmd, args = argv[0], argv[1:]
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    if cmd == "open":
        scale = float(next((a.split("=", 1)[1] for a in args if a.startswith("--scale=")), tableau.SCALE))
        ready = next((a.split("=", 1)[1] for a in args if a.startswith("--ready=")),
                     "uia=aid:SheetTabsWidget.SheetListWidget")   # the sheet tabs show on a worksheet and a dashboard
        wb = next((a for a in args if not a.startswith("--")), None)   # the flags may come first (Fable r2, 5)
        if wb is None:
            raise SystemExit("open needs a workbook")
        wb = Path(wb)
        pid, hwnd = tableau.launch(wb, scale, ready=ready)
        tableau.place(hwnd)
        hwnd = tableau.main_window(pid, wb.stem)
        tableau.front(hwnd, pid)
        STATE.write_text(json.dumps({"pid": pid, "hwnd": hwnd, "stem": wb.stem, "ident": tableau._OWN.get(pid)}),
                         encoding="utf-8")
        print(f"opened pid {pid}")
        return
    s = state()
    pid = s["pid"]
    if cmd == "shot":
        out = STATE_DIR / f"{args[0]}.png"
        grab().save(out)
        print(out)
    elif cmd in ("find", "dump"):
        rows = uia.find_all(pid, args[0]) if cmd == "find" else [
            f for f in uia.everything(pid) if f.visible() and (not args or args[0].lower() in f.name.lower())]
        for f in rows:
            b = f.box
            print(f"{f.type:<10} {f.name[:50]!r:<52} cls={f.cls[:24]:<24} aid=..{f.aid[-44:]:<44} "
                  f"monitor ({b[0] - CAPTURE_MONITOR_X}, {b[1]}, {b[2] - CAPTURE_MONITOR_X}, {b[3]})")
    elif cmd == "click":
        f = need(pid, args[0])
        frac = tuple(float(v) for v in args[1].split(",")) if len(args) > 1 else (0.5, 0.5)
        x, y = point(f, frac)
        ease(x, y)
        ensure_ours(pid, (x, y))
        inputs.click()
        print(f"clicked {f} at monitor ({x - CAPTURE_MONITOR_X:.0f}, {y:.0f})")
    elif cmd == "drag":
        a, b = need(pid, args[0]), need(pid, args[1])
        (x0, y0), (x1, y1) = point(a, (0.25, 0.5)), point(b, (0.1, 0.5))
        ease(x0, y0)
        ensure_ours(pid, (x0, y0))
        inputs.down()
        try:
            ease(x1, y1, min(1.6, max(0.8, 0.5 + math.dist((x0, y0), (x1, y1)) / 900)))
            time.sleep(0.15)
        finally:
            inputs.up()                                # never left held down (Fable r2, 1)
        print("dragged")
    elif cmd in ("type", "press"):
        ensure_ours(pid)
        (inputs.type_text if cmd == "type" else inputs.press)(args[0])
        print("sent")
    elif cmd == "close":
        print("closed", tableau.close(pid))
        STATE.unlink(missing_ok=True)
    else:
        raise SystemExit(f"unknown command {cmd}")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    main(sys.argv[1:])
