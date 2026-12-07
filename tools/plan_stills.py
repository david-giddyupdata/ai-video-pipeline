"""A plan's edit as stills, before any render (R625, proposal F): the pre-render checklist pass's look at a plan-try's
plan or a round's. One tool in place of the copies passed from video to video (research/tj2/02c/plan_stills.py and
research/tj2_04/04b, 04c, 04d, 04e, 05a and 05b's scratch/plan_stills.py, 2026-11-15 to 18).

    python -X utf8 tools/plan_stills.py <edit_plan.json> <run dir> <out dir> [--steps=p2.03,p2.04] [--ex=<exercise>]
                                        [--per=3] [--t0=<s> --t1=<s>]
    python -X utf8 tools/plan_stills.py check <run dir> [--samples=20]

Each line gets stills at the moments the render shows its content, as the line check's own stills are chosen
(pipeline.edit.linecheck.sheets): the line's start (+0.3 s), each mark the plan draws during the line once it is
drawn (its draw1 + 0.2 s), then the line's middle and end (-0.2 s) (--per: how many of start, middle and end).
The old copies took start + 0.6 s, middle and end only: a mark drawn and released between them was never seen, and a
line's first still came before its mark was drawn, which read as "about a second early" (DONE_V04D.md). Their picture
was on time: measured against the render (`check`, below), the same mapping lands on the render's frame. Every
time is moved onto a frame of the render (round(t * fps)) and drawn with the line check's own picture: the
recording's time through linecheck.src_at and the camera through camera.cam_at (the render's cameraAt, clamped),
the marks through camera.to_screen, the caption's box from checks.cue_box (the planner's own measure, Lucida Console
at the plan's size: the copies drew it narrower than the render, GOTCHAS 05-B), and title-safe faintly.

The cards (blue, their place only: they are drawn over their whole line, not timed to their word; a card with no box,
as a chapter card, is named in the still's label) come from the exercise's own overlays_review.json: the exercise
named by --ex, else the one whose video.json names the plan's run. A manifest whose lines belong to another run is
never drawn (05-B's copy fell back to 04-E's and drew its cards), and with no exercise found no card is drawn, said
in the index. Not drawn at all: the cursor, the oval, the cards' timing and looks, the overlays' art. Nothing here
is the render: it is the plan drawn roughly, at half size.

Out: sheet_NN.png (3 x 3 stills, 1920 wide) and INDEX.md (each still's sheet, cell, line, time, frame and why).

`check` measures the picture against the render: the line check's EditPass stills of the run's own plan
(runs/<run>/linecheck/sheets/s<i>_<frame>.png, Remotion's render at a known frame) against this tool's picture of the
same plan at that time and at times up to 1.5 s either side. Where the picture changes inside that window, the best
match should be at 0; a median offset over CHECK_LIMIT_S is a fault (exit 1). On 04-D's plan, 2026-11-18: 7 of 20
samples change, offsets -0.2 to +0.1 s, median 0.0 (79 s). The recording's frames go in a temp folder, removed after
(--out=<dir> keeps them).
"""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from pipeline.edit import camera  # noqa: E402

SCALE = 0.5                      # stills at half the frame (960 x 540), nine to a sheet, as the copies made them
SAFE = 0.05                      # title-safe's inset on each side: 96 of 1920 and 54 of 1080 px (R123)
START_S = 0.3                    # a line's first still: its start + this (linecheck.sheets' "starts")
MARK_AFTER_S = 0.2               # a mark's still: once drawn, its draw1 + this (linecheck.sheets)
END_S = 0.2                      # a line's last still: its end - this (the copies')
MIN_GAP_S = 0.3                  # two stills of a line closer than this: the later one is dropped
LEAD_S = 0.05                    # a mark drawn this little before a line starts is that line's (the planner's rounding)
MIN_SPLIT_S = 3.0                # a line of this or less: its start, marks and middle, no end (the copies: middle only)
ORANGE, BLUE, YELLOW = (241, 111, 5, 255), (40, 120, 255, 255), (255, 255, 0, 255)
CHECK_STEP_S = 0.1               # check: the offsets tried, this far apart ...
CHECK_HALF_S = 1.5               # ... up to this either side of the render's frame
CHECK_MOVING = 3.0               # check: a sample counts once its picture changes this much in the window (mean grey
                                 # level; 04-D's still screens measured 0.0 to 1.6, its moving ones 7 to 20)
CHECK_LIMIT_S = 0.2              # check: a median offset beyond this is a fault in the picture's timing (two of the
                                 # check's 0.1 s steps; the fault reported in DONE_V04D.md was about a second)


# ------------------------------------------------------------------------------------------------ the plan
def exercise_for(plan, ex=None, root=ROOT):
    """(exercise folder or None, why). --ex wins; else the exercise whose video.json names the plan's run."""
    if ex:
        p = Path(ex)
        for c in ([p] if p.is_absolute() else [root / "exercises" / p, root / p]):
            if c.is_dir():
                return c.resolve(), f"--ex={ex}"
        return None, f"--ex={ex}: no such exercise folder"
    run = plan.get("run_id")
    hits = []
    for vj in sorted((root / "exercises").glob("*/video.json")):
        try:
            if json.loads(vj.read_text(encoding="utf-8")).get("run") == run:
                hits.append(vj.parent)
        except (OSError, ValueError):
            continue
    if len(hits) == 1:
        return hits[0].resolve(), f"its video.json names {run}"
    if hits:
        return None, f"{len(hits)} exercises name {run} ({', '.join(h.name for h in hits)}): pass --ex"
    return None, f"no exercise's video.json names {run}: pass --ex to draw its cards"


def cards_of(plan, ex_dir):
    """{step: [(id, layout, box or None)]} from the exercise's own overlays_review.json, and a note. Refused (none
    drawn) when the manifest's lines belong to another run than the plan's (their prefix, as tj205b in tj205b.p2.01)."""
    if ex_dir is None:
        return {}, "no exercise: no cards drawn"
    f = Path(ex_dir) / "overlays_review.json"
    if not f.exists():
        return {}, f"{f.name} not in {Path(ex_dir).name}: no cards drawn"
    doc = json.loads(f.read_text(encoding="utf-8"))
    want = (plan.get("run_id") or "").split("_")[0]
    out, other = {}, set()
    for o in doc.get("overlays") or []:
        pre, _, step = (o.get("line") or "").partition(".")
        if want and pre != want:
            other.add(pre)
            continue
        if step:
            out.setdefault(step, []).append((o["id"], o.get("layout", "card"),
                                             o.get("box") or (o.get("props") or {}).get("box")))
    if other:
        return {}, (f"{Path(ex_dir).name}/{f.name} holds lines of {', '.join(sorted(other))}, not {want}: another "
                    "video's cards, none drawn")
    return out, f"cards from {Path(ex_dir).name}/{f.name}"


def wanted(n, steps):
    return not steps or n["step"] in steps or n.get("line_id") in steps


def samples(plan, steps=None, per=3, t0=0.0, t1=1e9):
    """[(t, step, why)]: each line's moments, on the render's frames (round(t * fps) / fps)."""
    fps = plan["fps"]
    nar = sorted(plan["narration"], key=lambda n: n["start"])
    marks = plan["marks"]["layers"]
    out = []
    for i, n in enumerate(nar):
        if not wanted(n, steps):
            continue
        a, ln = n["start"], n["length"]
        lo = a - LEAD_S if i else 0.0                     # the line's own stretch: from just before its start to just
        hi = nar[i + 1]["start"] - LEAD_S if i + 1 < len(nar) else plan.get("duration_s", a + ln + 5)   # before the next
        line = [(a + START_S, "start")] if per >= 1 else []
        for m in marks:                                   # every mark drawn in the line's stretch, once drawn
            if lo <= m.get("draw1", -1) < hi:
                line.append((m["draw1"] + MARK_AFTER_S, f"{m['step']} {m['kind']} mark drawn"))
        more = [(a + ln / 2, "middle"), (a + ln - END_S, "end")] if ln > MIN_SPLIT_S else [(a + ln / 2, "middle")]
        line += more[:max(0, per - 1)]
        kept = []
        for t, why in sorted(line):
            t = round(t * fps) / fps
            if t0 <= t <= t1 and (not kept or t - kept[-1][0] >= MIN_GAP_S - 1e-6):
                kept.append((t, why))
        out += [(t, n["step"], why) for t, why in kept]
    return out


# ------------------------------------------------------------------------------------------------ the picture
def raw_frame(run_dir, plan, src_t, cache):
    """The recording's frame at src_t (cached); a time past its last frame gets the last one ffmpeg finds (up to
    a second earlier), else a black frame."""
    f = Path(cache) / f"{src_t:010.4f}.png"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        for back in (0.0, 0.2, 0.5, 1.0):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{max(0.0, src_t - back):.4f}", "-i",
                            str(Path(run_dir) / plan["video"]), "-frames:v", "1", str(f)], check=True)
            if f.exists():
                break
        else:
            return Image.new("RGB", (plan["width"], plan["height"]))
    return Image.open(f).convert("RGB")


def view(run_dir, plan, t, cache):
    """What the render shows of the recording at edit time t, at SCALE: the line check's own src_at and camera."""
    from pipeline.edit.linecheck import src_at
    W, H = plan["width"], plan["height"]
    s, _ = src_at(plan, t)
    k, cx, cy = camera.cam_at(plan["camera"], t, W, H)
    box = (cx - W / 2 / k, cy - H / 2 / k, cx + W / 2 / k, cy + H / 2 / k)
    im = raw_frame(run_dir, plan, s, cache).crop(tuple(round(v) for v in box))
    return im.resize((round(W * SCALE), round(H * SCALE)), Image.LANCZOS)


def _font(name, px):
    try:
        return ImageFont.truetype(name, max(8, round(px)))
    except OSError:
        return ImageFont.load_default()


def mark_boxes(m):
    """The boxes a mark draws: its own and each of its `extra` boxes (a highlight's and_boxes: a row's label lit with
    its value; job L5, K4's proposal 6), as {"from", "to"} in recording px."""
    return [m] + [x for x in m.get("extra") or [] if "from" in x and "to" in x]


def draw(im, plan, t, step, why, cards):
    """The plan's layers at t over the view: marks (orange), the caption cue, the line's cards (blue), title-safe,
    and the label."""
    from pipeline.edit.checks import cue_box
    W, H, keys = plan["width"], plan["height"], plan["camera"]
    d = ImageDraw.Draw(im, "RGBA")
    sx, sy = W * SAFE * SCALE, H * SAFE * SCALE           # title-safe (R123), faint
    d.rectangle([sx, sy, im.width - sx, im.height - sy], outline=(60, 160, 255, 90), width=1)
    for m in plan["marks"]["layers"]:
        if not m.get("draw0", 1e9) <= t <= m.get("fade1", m.get("fade0", -1)):
            continue
        if m["kind"] == "arrow":
            p0 = [v * SCALE for v in camera.to_screen(keys, t, (m["from"]["x"], m["from"]["y"]), W, H)]
            p1 = [v * SCALE for v in camera.to_screen(keys, t, (m["to"]["x"], m["to"]["y"]), W, H)]
            d.line([tuple(p0), tuple(p1)], fill=ORANGE, width=4)
            d.ellipse([p1[0] - 6, p1[1] - 6, p1[0] + 6, p1[1] + 6], fill=ORANGE)
            continue
        for b in mark_boxes(m):                           # a box, or a highlight's lit hole and its `extra` holes
            p0 = [v * SCALE for v in camera.to_screen(keys, t, (b["from"]["x"], b["from"]["y"]), W, H)]
            p1 = [v * SCALE for v in camera.to_screen(keys, t, (b["to"]["x"], b["to"]["y"]), W, H)]
            d.rectangle([min(p0[0], p1[0]), min(p0[1], p1[1]), max(p0[0], p1[0]), max(p0[1], p1[1])], outline=ORANGE,
                        width=3)
    style = dict(plan["settings"]["captions"], **(plan["captions"].get("style") or {}))
    cap_font = _font((style.get("stills") or {}).get("font_file") or "lucon.ttf", style["size_px"] * SCALE)
    for c in plan["captions"]["cues"]:
        if c["start"] <= t <= c["end"]:
            x0, y0, x1, y1 = (v * SCALE for v in cue_box(c, style))
            d.rectangle([x0, y0, x1, y1], fill=(87, 87, 87, 235))
            lh = style["size_px"] * style.get("line_height", 1.25) * SCALE
            for i, line in enumerate(c["text"].split("\n")):
                d.text((x0 + style.get("pad_x_px", 18) * SCALE, y0 + style.get("pad_y_px", 8) * SCALE + i * lh), line,
                       font=cap_font, fill=(255, 255, 255, 255))
    small = _font("arial.ttf", 18)
    unboxed = []
    for cid, layout, b in cards.get(step, []):
        if not b:                                         # a chapter card fills the frame: named in the label only
            unboxed.append(f"{cid} {layout}")
            continue
        d.rectangle([b["x"] * SCALE, b["y"] * SCALE, (b["x"] + b["w"]) * SCALE, (b["y"] + b["h"]) * SCALE],
                    outline=BLUE, width=3)
        d.text((b["x"] * SCALE + 6, b["y"] * SCALE + 6), cid, font=small, fill=BLUE)
    k = camera.cam_at(keys, t, W, H)[0]
    label = f"{step}  {int(t // 60)}:{t % 60:04.1f}  f{round(t * plan['fps'])}  {k:.2f}x  {why}"
    if unboxed:
        label += f"  [card: {', '.join(unboxed)}]"
    d.rectangle([0, 0, min(im.width, 12 + 9.6 * len(label)), 26], fill=(0, 0, 0, 200))
    d.text((6, 3), label, font=small, fill=YELLOW)
    return im


def make(plan_path, run_dir, out, steps=None, ex=None, per=3, t0=0.0, t1=1e9, root=ROOT):
    """The stills and sheets in out; returns the INDEX.md rows. The sheets an earlier run left in out are removed
    first, so every sheet there is in this INDEX.md; the recording's frames are cached in a temp folder of this run's
    own, removed after (R108 review B2b, SHOULD 5: out/_frames may be an older tool's cache)."""
    plan = json.loads(Path(plan_path).read_text(encoding="utf-8"))
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    idx = out / "INDEX.md"                                # old sheets are removed only in this tool's own folder: the
    if list(out.glob("sheet_[0-9][0-9].png")) and not (   # line check and final_quick write the same names (R108
            idx.is_file() and idx.read_text(encoding="utf-8").startswith("# Plan stills:")):   # review B4, NIT 3.2)
        raise SystemExit(f"{out} holds sheets this tool didn't write (no plan stills INDEX.md): give another out folder")
    ex_dir, ex_why = exercise_for(plan, ex, root)
    cards, card_note = cards_of(plan, ex_dir)
    todo = samples(plan, steps, per, t0, t1)
    rows, stills = [], []
    with tempfile.TemporaryDirectory(prefix="aidv-plan-stills-", ignore_cleanup_errors=True) as tmp:
        for t, step, why in todo:
            im = draw(view(run_dir, plan, t, Path(tmp)), plan, t, step, why, cards)
            stills.append(im)
            rows.append((t, step, why))
    for old in out.glob("sheet_[0-9][0-9].png"):          # an earlier run's sheets (this tool's names only)
        old.unlink()
    for i in range(0, len(stills), 9):
        sheet = Image.new("RGB", (960 * 3 + 8, 540 * 3 + 8), (40, 40, 40))
        for j, im in enumerate(stills[i:i + 9]):
            sheet.paste(im.resize((960, 540)), (4 + (j % 3) * 960, 4 + (j // 3) * 540))
        sheet.resize((1920, 1083), Image.LANCZOS).save(out / f"sheet_{i // 9 + 1:02d}.png")
    lines = [f"# Plan stills: {plan.get('run_id')} ({Path(plan_path)})", "",
             f"Exercise: {ex_dir.name if ex_dir else 'none'} ({ex_why}); {card_note}.",
             f"Steps: {', '.join(steps) if steps else 'all'}. Each time is on a frame of the render (f = frame).",
             "Drawn roughly at half size: marks orange, the caption's box, the line's cards blue (place only), "
             "title-safe faint. Not drawn: the cursor, the oval, the cards' timing and art.", "",
             "| Sheet | Cell | Line | Time | Frame | Why |", "|---|---|---|---|---|---|"]
    for i, (t, step, why) in enumerate(rows):
        lines.append(f"| {i // 9 + 1:02d} | {i % 9 + 1} | {step} | {int(t // 60)}:{t % 60:05.2f} | "
                     f"{round(t * plan['fps'])} | {why} |")
    (out / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(rows)} stills, {(len(rows) + 8) // 9} sheets in {out}; exercise {ex_dir.name if ex_dir else 'none'} "
          f"({card_note})")
    return rows


# ------------------------------------------------------------------------------------------------ the check
def grey(im, size=(320, 180)):
    import numpy as np
    return np.asarray(im.convert("L").resize(size, Image.BILINEAR), dtype=np.float32)


def check(run_dir, plan, shots, cache, half=CHECK_HALF_S, step=CHECK_STEP_S):
    """Each render still (frame, png) against this tool's view at its time and up to `half` either side: [(frame,
    best offset s, change within the window)]. The upper band (cards) and the lower third (captions) are left out."""
    import numpy as np
    fps = plan["fps"]
    offs = [round(-half + step * i, 3) for i in range(int(round(2 * half / step)) + 1)]
    rows = []
    for frame, png in shots:
        ref = grey(Image.open(png))
        mask = np.zeros(ref.shape, bool)
        mask[int(ref.shape[0] * 0.08):int(ref.shape[0] * 0.70), :] = True
        t = frame / fps
        diffs = []
        for o in offs:
            tt = min(max(0.0, t + o), plan["durationInFrames"] / fps - 1 / fps)
            diffs.append(float(np.abs(grey(view(run_dir, plan, tt, cache)) - ref)[mask].mean()))
        i = int(np.argmin(diffs))
        best = [offs[j] for j, x in enumerate(diffs) if x <= diffs[i] + 1e-6]
        rows.append((frame, min(best, key=abs), max(diffs) - min(diffs)))
    return rows


def cmd_check(a):
    import numpy as np
    run = Path(a.run)
    plan = json.loads((run / "edit_plan.json").read_text(encoding="utf-8"))
    lc = run / "linecheck"
    found = sorted(p for p in (lc / "sheets").glob("s*_*.png") if re.fullmatch(r"s\d+_\d+", p.stem))
    if not found:
        print(f"no line check stills in {lc / 'sheets'}: run the line check on this plan first")
        return 2
    if max(p.stat().st_mtime for p in found) < (run / "edit_plan.json").stat().st_mtime:
        print("note: the plan is newer than the line check's stills: they may be of another plan")
    n = min(a.samples, len(found))
    pick = [found[round(i * (len(found) - 1) / max(1, n - 1))] for i in range(n)]
    shots = [(int(p.stem.split("_")[1]), p) for p in pick]
    if a.out:                                             # the frames kept where asked
        rows = check(run, plan, shots, Path(a.out))
    else:                                                 # else a folder of its own (about 170 MB for 20 samples),
        with tempfile.TemporaryDirectory(prefix="aidv-plan-stills-", ignore_cleanup_errors=True) as tmp:
            rows = check(run, plan, shots, Path(tmp))     # removed after: nothing written under runs/
    moving = [r for r in rows if r[2] >= CHECK_MOVING]
    for f, o, ch in rows:
        note = "" if ch >= CHECK_MOVING else "  (still: not counted)"
        print(f"frame {f:6d}  best offset {o:+.1f} s  change {ch:5.1f}{note}")
    med = float(np.median([r[1] for r in moving])) if moving else 0.0
    ok = abs(med) <= CHECK_LIMIT_S
    print(f"{len(moving)} of {len(rows)} samples change; median offset {med:+.2f} s: "
          f"{'the stills land on the render' if ok else 'the stills are off the render'}")
    return 0 if ok else 1


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "check":
        ap = argparse.ArgumentParser(prog="tools/plan_stills.py check")
        ap.add_argument("run", help="the run folder (its edit_plan.json and linecheck/sheets)")
        ap.add_argument("--samples", type=int, default=20)
        ap.add_argument("--out", default=None, help="keep the recording's frames there (default: a temp folder, "
                                                    "removed after)")
        return cmd_check(ap.parse_args(argv[1:]))
    ap = argparse.ArgumentParser(prog="tools/plan_stills.py")
    ap.add_argument("plan")
    ap.add_argument("run")
    ap.add_argument("out")
    ap.add_argument("--steps", default=None, help="comma-separated step or line ids (p2.03 or tj205b.p2.03)")
    ap.add_argument("--ex", default=None, help="the exercise whose overlays_review.json gives the cards")
    ap.add_argument("--per", type=int, default=3, help="of start, middle and end: how many (marks are always drawn)")
    ap.add_argument("--t0", type=float, default=0.0)
    ap.add_argument("--t1", type=float, default=1e9)
    a = ap.parse_args(argv)
    steps = [s.strip() for s in a.steps.split(",") if s.strip()] if a.steps else None
    make(a.plan, a.run, a.out, steps, a.ex, a.per, a.t0, a.t1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
