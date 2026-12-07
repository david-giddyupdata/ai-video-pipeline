"""Build 4a, item 7: a take's corners at a few times against its first clean frame.

05-A's take01 (2026-11-11) recorded another session's always-on-top pill over the Data pane for 168 s and nothing said
so. The preflight now names such windows before a take; this looks afterwards, because a window can arrive mid-take.
Each corner (CORNER_W x CORNER_H of the recording) at SAMPLES times between the start and end flashes is compared
with the same corner just after the start flash; a corner that differs (over CHANGED_FRAC of its pixels by more than
PIXEL_DIFF grey levels) is listed with its times, and corners.png shows the reference and each sample side by side.

It lists, it doesn't stop: the app's own corners change too (a Data pane gains fields, a sheet tab is added), so a
listed corner is a look at corners.png, not a fault. A corner that differs from the start and then comes back to it,
or that differs from the very first sample on, is the pattern a passing window leaves.

    python -m pipeline.post.corners runs/<run_id> [--out=<dir>]    # after s1_report (needs calibration.json)
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from pipeline.config import FRAME, tool

CORNER_W, CORNER_H = 360, 180   # the pill sat at 129-329, 921-1021: inside the bottom-left corner
SAMPLES = 8
PIXEL_DIFF = 24                 # grey levels: above H.264's noise on a still screen
CHANGED_FRAC = 0.02             # of a corner's pixels
SETTLE_S = 0.5                  # after the start flash's last frame (the flash's fade)
CORNERS = ("top-left", "top-right", "bottom-left", "bottom-right")


def crop(frame, corner):
    h, w = frame.shape[:2]
    y = slice(0, CORNER_H) if corner.startswith("top") else slice(h - CORNER_H, h)
    x = slice(0, CORNER_W) if corner.endswith("left") else slice(w - CORNER_W, w)
    return frame[y, x]


def _grey(a):
    a = np.asarray(a, dtype=np.int16)
    return a.mean(axis=2) if a.ndim == 3 else a


def changed(ref, frame, corner):
    """The fraction of the corner's pixels that differ from the reference by more than PIXEL_DIFF."""
    return float((np.abs(_grey(crop(frame, corner)) - _grey(crop(ref, corner))) > PIXEL_DIFF).mean())


def compare(ref, samples):
    """samples: [(t, frame)]. Returns {"corners": [{corner, times, fracs, came_back, from_start}], "ok"}."""
    found = []
    for c in CORNERS:
        fr = [(t, changed(ref, f, c)) for t, f in samples]
        hit = [t for t, x in fr if x > CHANGED_FRAC]
        if hit:
            found.append({"corner": c, "times": [round(t, 2) for t in hit],
                          "fracs": [round(x, 3) for _, x in fr], "from_start": bool(fr) and fr[0][1] > CHANGED_FRAC,
                          "came_back": bool(fr) and fr[-1][1] <= CHANGED_FRAC})
    return {"ok": not found, "corners": found}


def times_of(cal, n=SAMPLES):
    """The reference time (just after the start flash) and n sample times up to the end flash (or the video's end)."""
    fps = cal["fps"]
    f0 = cal["flashes"][0]
    t0 = f0["t_start"] + f0["frames"] / fps + SETTLE_S
    t1 = cal["flashes"][-1]["t_start"] - SETTLE_S if len(cal["flashes"]) > 1 else cal.get("duration_s", t0 + 60)
    return t0, [t0 + (t1 - t0) * (i + 1) / n for i in range(n)]


def grab(video, t, size=FRAME):
    w, h = size
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                          "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(h, w, 3) if len(raw) == w * h * 3 else None


def sheet(ref, samples, out_png):
    """One row per corner: the reference, then each sample (half size)."""
    import cv2
    rows = []
    for c in CORNERS:
        tiles = [crop(ref, c)] + [crop(f, c) for _, f in samples]
        row = np.concatenate([cv2.resize(x, (CORNER_W // 2, CORNER_H // 2)) for x in tiles], axis=1)
        rows.append(np.pad(row, ((0, 4), (0, 0), (0, 0)), constant_values=255))
    cv2.imwrite(str(out_png), cv2.cvtColor(np.concatenate(rows, axis=0), cv2.COLOR_RGB2BGR))


def check_run(run_dir, out=None, video=None, cal=None):
    """Writes corners.json and corners.png to out (default: the run folder). Returns the result."""
    run_dir = Path(run_dir)
    out = Path(out or run_dir)
    cal = cal or json.loads((run_dir / "calibration.json").read_text(encoding="utf-8"))
    video = Path(video or (run_dir / "raw.mp4" if (run_dir / "raw.mp4").exists() else run_dir / cal["video"]))
    t0, ts = times_of(cal)
    ref = grab(video, t0)
    samples = [(t, f) for t in ts if (f := grab(video, t)) is not None]
    got = compare(ref, samples) if ref is not None else {"ok": False, "corners": [], "error": "no reference frame"}
    got.update({"video": video.name, "reference_s": round(t0, 2), "samples_s": [round(t, 2) for t, _ in samples],
                "about": "listed, not a stop: look at corners.png (build 4a; 05-A take01's pill)"})
    out.mkdir(parents=True, exist_ok=True)
    (out / "corners.json").write_text(json.dumps(got, indent=2), encoding="utf-8")
    if ref is not None and samples:
        sheet(ref, samples, out / "corners.png")
    for c in got["corners"]:
        print(f"LOOK corners: {c['corner']} differs from the start at {c['times']} s"
              f"{' (from the start)' if c['from_start'] else ''}{' (then back)' if c['came_back'] else ''}: corners.png")
    return got


if __name__ == "__main__":
    o = next((a.split("=", 1)[1] for a in sys.argv[2:] if a.startswith("--out=")), None)
    r = check_run(sys.argv[1], o)
    print("corners:", "unchanged" if r["ok"] else f"{len(r['corners'])} to look at")
