"""R299: a contact sheet of the avatar's oval at the end of every stay, for Claude's frame check (and David's): the
last second before the oval fades out, then the fade, for each stay that hides, with the last word's end marked.
Its job is the case a still can't measure: the avatar looking about to speak again in silence.

    python tools/stay_ends.py <final folder> <pip folder> [--before=1.0] [--fps=10]

Reads the final's final_report.json (where the main body starts: layout nest_at) and the pip folder's pip_spans.json
(the stays, quiet_tails' last words); writes <final folder>/stay_ends/STAY_ENDS.png (one row a stay) and
stay_ends.json. Times on the sheet are the full video's.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pipeline.edit import pip  # noqa: E402

CELL_W = 200                    # each still's width on the sheet (the 288 x 375 oval scaled)


def tc(t):
    m, s = divmod(t, 60)
    return f"{int(m):02d}:{s:05.2f}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("final_dir")
    ap.add_argument("pip_dir")
    ap.add_argument("--before", type=float, default=1.0, help="seconds before the fade out starts")
    ap.add_argument("--fps", type=float, default=10.0, help="stills a second")
    a = ap.parse_args(argv)
    fin, pd = Path(a.final_dir), Path(a.pip_dir)
    rep = json.loads((fin / "final_report.json").read_text(encoding="utf-8"))
    doc = json.loads((pd / "pip_spans.json").read_text(encoding="utf-8"))
    fps, at = rep["fps"], rep["layout"]["nest_at"]
    video = next(fin.glob("*_final_remotion.mp4"), None) or next(fin.glob("*.mp4"))
    fade = pip.FADE_S
    rows, out = [], []
    spans = doc["spans"]
    for s, nxt in zip(spans, spans[1:]):
        if s["spot"] == "hidden" or nxt["spot"] != "hidden":
            continue
        end = (at + s["f1"]) / fps                           # the first frame after the fade out, full-video seconds
        t0 = end - fade - a.before
        last = (s.get("quiet_tail") or {}).get("last_word_f")
        cx, cy = pip.corners(rep.get("width", 1920), rep.get("height", 1080))[s["spot"]]
        x, y = cx - pip.OVAL_W // 2, cy - pip.OVAL_H // 2
        n = int(round((end - t0) * a.fps)) + 1
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t0:.3f}", "-i", str(video), "-frames:v", str(n),
                              "-vf", f"fps={a.fps},crop={pip.OVAL_W}:{pip.OVAL_H - 1}:{x}:{y}", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        frames = np.frombuffer(raw, np.uint8).reshape(-1, pip.OVAL_H - 1, pip.OVAL_W, 3)
        rows.append((s, t0, frames, None if last is None else (at + last) / fps))
        out.append({"spot": s["spot"], "stay": [s["start_tc"], s["end_tc"]], "fade_out_s": [round(end - fade, 3),
                    round(end, 3)], "last_word_end_s": None if last is None else round((at + last) / fps, 3),
                    "trimmed": bool(s.get("quiet_tail"))})
    if not rows:
        raise SystemExit("no stay hides before the main body's end")
    ch = int(CELL_W * (pip.OVAL_H - 1) / pip.OVAL_W)
    cols = max(len(r[2]) for r in rows)
    sheet = Image.new("RGB", (220 + cols * CELL_W, len(rows) * (ch + 26)), "white")
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 15)
    for i, (s, t0, frames, last) in enumerate(rows):
        y = i * (ch + 26)
        end = t0 + a.before + fade
        d.text((6, y + 30), f"{s['spot']} stay to {tc(end)}", fill="black", font=font)
        d.text((6, y + 52), "last word " + (tc(last) if last else "(speaking)"), fill="black", font=font)
        d.text((6, y + 74), "trimmed (R299)" if s.get("quiet_tail") else "", fill="black", font=font)
        for j, f in enumerate(frames):
            t = t0 + j / a.fps
            cell = Image.fromarray(f).resize((CELL_W, ch))
            sheet.paste(cell, (220 + j * CELL_W, y + 22))
            label = tc(t) + (" fade" if t >= end - fade - 1e-6 else "") + (" *" if last and abs(t - last) < 0.5 / a.fps else "")
            d.text((222 + j * CELL_W, y + 3), label, fill="black", font=font)
    dst = fin / "stay_ends"
    dst.mkdir(exist_ok=True)
    sheet.save(dst / "STAY_ENDS.png")
    (dst / "stay_ends.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(dst / "STAY_ENDS.png", len(rows), "stays")
    return 0


if __name__ == "__main__":
    sys.exit(main())
