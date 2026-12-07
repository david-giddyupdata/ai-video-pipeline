"""A privacy finding's span settled on the recording, frame by frame (R56, R116): from a frame where the private thing
is seen, the span reaches back and on for as long as its box looks the same, plus a few frames for a fade, so the
blur covers every frame the viewer could read it on. Spans only ever widen.

    python -m pipeline.privacy.settle runs/<run_id> [--write]   # settle privacy_report.json's findings (each from
                                                                # seen_frames, or a manual finding's seen_at)

Why: the report reads one frame a second of the edit, so a finding's first sighting can come up to a second after the
text appears, and a hand-added finding's span is a guess. S3's final_r4 (2026-10-27) showed David's folder names for
4 frames: the Windows Open dialog stayed on screen 1 frame past the hand-entered end and faded out over 3 more. A
browser status-bar link with the account name faded in 6 to 11 frames before its blur in both Section B videos (off
screen only because the camera was zoomed in).

A finding is settled from the frames it was seen on: "seen_frames" [first, last] (the report writes them; for a
manual finding, the first and last frames it is fully on screen, measured), or a manual finding's "seen_at" (one such
frame). One with neither is left as it is. A span it already has is the floor.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

from pipeline.config import tool

PAD_PX = 6               # the box grown as pipeline.edit.premiere grows a blur's (MASK_PAD_PX)
SAME = 6.0               # mean absolute difference (0-255 luma) under which the box shows the same thing
STILL = 0.5              # ... between two frames, under which nothing is moving (OBS's noise: 0.0 to 0.35)
FADE_MAX = 15            # past the last frame like the seen one, frames still changing are a fade, up to this many
MARGIN = 2               # frames more either side
REACH_S = 60.0           # how far a span may reach past what was seen, each way
CHUNK = 90               # frames decoded at a time while walking


LEAD = 10                # frames decoded before the first one wanted, then dropped (below)


def _region(video, box, first, count, fps):
    """count frames of video's luma inside box from frame first, as an array [k, h, w]. The decode starts LEAD frames
    early: OBS's timestamps jitter by over half a frame, so a decode that starts on the frame itself can return the
    next one first and then repeat it (S3's raw.mp4 at frame 3361), while a few frames in, every frame is where a
    decode from further back puts it."""
    x0, y0, x1, y1 = box
    lead = min(first, LEAD)
    out = subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin",
                          "-ss", f"{max(0.0, (first - lead - 0.5) / fps):.6f}", "-i", str(video),
                          "-frames:v", str(count + lead), "-an", "-vf",            # gray first: 4:2:0 crops even
                          f"format=gray,crop={x1 - x0}:{y1 - y0}:{x0}:{y0}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, np.uint8).reshape(-1, y1 - y0, x1 - x0)[lead:].astype(np.int16)


def padded(box, W, H, pad=PAD_PX):
    return [max(0, int(np.floor(box[0])) - pad), max(0, int(np.floor(box[1])) - pad),
            min(W, int(np.ceil(box[2])) + pad), min(H, int(np.ceil(box[3])) + pad)]


def _walk(video, bx, start, step, fps, same, reach):
    """From frame start, the farthest frame in direction step (-1 or +1), within reach frames, whose box matches
    start's, and whether the walk reached the recording's end (going on)."""
    ref = _region(video, bx, start, 1, fps)
    if not len(ref):
        return start, True
    ref, k = ref[0], start
    while abs(k - start) < reach:
        if step < 0:
            if k == 0:
                return 0, False
            lo = max(0, k - CHUNK, start - reach)
            fr = _region(video, bx, lo, k - lo, fps)              # lo .. k - 1
            for j in range(len(fr) - 1, -1, -1):
                if float(np.abs(fr[j] - ref).mean()) >= same:
                    return lo + j + 1, False
            k = lo
        else:
            n = min(CHUNK, start + reach - k)
            fr = _region(video, bx, k + 1, n, fps)                # k + 1 .. k + n
            for j in range(len(fr)):
                if float(np.abs(fr[j] - ref).mean()) >= same:
                    return k + j, False
            k += len(fr)
            if len(fr) < n:
                return k, True
    return k, False


def _fade(video, bx, edge, step, fps):
    """From edge (the last frame like the seen one), on in direction step while consecutive frames still differ (a
    fade in or out), up to FADE_MAX frames: the fade's outermost frame, or edge when nothing moves past it. Fades
    measured on S3's take: the Open dialog in over 7 frames and out over 4, a browser status-bar link in over 5."""
    # the walk ends on the first frame of the still state past the fade (it differs from the fade's last frame and
    # not from its own outer neighbour), so one step back is the fade's outermost frame; a walk cut short by
    # FADE_MAX or the recording's start or end keeps where it stopped
    if step < 0:
        lo = max(0, edge - FADE_MAX - 1)
        fr = _region(video, bx, lo, edge - lo + 1, fps)               # lo .. edge
        k = edge
        while k - 1 >= lo and float(np.abs(fr[k - 1 - lo] - fr[k - lo]).mean()) >= STILL:
            k -= 1
        return k + 1 if k < edge and k - 1 >= lo else k
    fr = _region(video, bx, edge, FADE_MAX + 2, fps)                  # edge .. edge + FADE_MAX + 1
    k = edge
    while k + 1 - edge < len(fr) and float(np.abs(fr[k + 1 - edge] - fr[k - edge]).mean()) >= STILL:
        k += 1
    return k - 1 if k > edge and k + 1 - edge < len(fr) else k


def frame_count(video):
    """The recording's frames by its header (None when it doesn't say)."""
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames",
                          "-of", "csv=p=0", str(video)], capture_output=True, text=True).stdout.strip()
    return int(out) if out.isdigit() else None


def moving(video, box, n, fps, W, H):
    """Whether frame n is mid-change in the box (it differs from both neighbours): a fade's frame, not a still one."""
    fr = _region(video, padded(box, W, H), max(0, n - 1), 3, fps)
    if n == 0 or len(fr) < 3:
        return False
    return all(float(np.abs(fr[i + 1] - fr[i]).mean()) >= STILL for i in (0, 1))


def settle(video, box, seen_first, seen_last, fps, W, H, same=SAME, reach_s=REACH_S):
    """(first, last): the recording frames the box shows what it showed at seen_first (going back) and at seen_last
    (going on), with any fade at either end and MARGIN frames more, within reach_s of what was seen and inside the
    recording. The seen frames should be still ones, the thing fully on screen: from a fade's frame the walk stops at
    once on the side where it grows (settle_finding refuses a manual finding's)."""
    bx = padded(box, W, H)
    reach = int(round(reach_s * fps))
    a, _ = _walk(video, bx, seen_first, -1, fps, same, reach)
    b, at_end = _walk(video, bx, seen_last, +1, fps, same, reach)
    a = _fade(video, bx, a, -1, fps)
    if not at_end:
        b = _fade(video, bx, b, +1, fps) + MARGIN
    n = frame_count(video)                            # ffmpeg repeats the last frame at the end of an OBS recording
    if n:
        b = min(b, n - 1)
    return max(0, a - MARGIN), b


def seen_of(f):
    """A finding's seen frames [first, last]: its seen_frames, or [seen_at, seen_at], or None."""
    return f.get("seen_frames") or ([f["seen_at"], f["seen_at"]] if "seen_at" in f else None)


def settle_finding(f, video, fps, W, H):
    """The finding with src_t0 and src_t1 widened to its settled span (never narrowed: a span it already has, a hand
    span included, is the floor), and "settled" saying what moved; unchanged when it has neither seen_frames nor
    seen_at. A manual finding's seen frames must be still ones (ValueError otherwise): one seen mid-fade would stop
    the walk where the thing is still growing. Prefer seen_frames [first, last] spanning the frames it is fully on
    screen over one seen_at: a change inside the box (a hover, a click's highlight) ends a walk early."""
    seen = seen_of(f)
    if not seen:
        return f
    if f.get("manual") or "seen_at" in f:
        bad = [n for n in sorted(set(seen)) if moving(video, f["box"], int(n), fps, W, H)]
        if bad:
            raise ValueError(f"{f.get('id')}: seen frame(s) {bad} are mid-change in the box; pick frames where it is "
                             "fully on screen")
    a, b = settle(video, f["box"], int(seen[0]), int(seen[1]), fps, W, H)
    # to the millisecond, outward: the planner takes ceil(t0 * fps), so a start rounded up would lose a frame
    t0, t1 = math.floor(a / fps * 1000) / 1000, math.ceil((b + 1) / fps * 1000) / 1000   # t1: the last frame's end
    was = (f.get("src_t0"), f.get("src_t1"))
    f["src_t0"] = t0 if was[0] is None else min(was[0], t0)
    f["src_t1"] = t1 if was[1] is None else max(was[1], t1)
    if (f["src_t0"], f["src_t1"]) != was:
        f["settled"] = {"from": list(was), "frames": [a, b], "seen": list(seen)}
    return f


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    run = Path(args[0]).resolve()
    rep_p = run / "privacy_report.json"
    plan = json.loads((run / "edit_plan.json").read_text(encoding="utf-8"))
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    doc = json.loads(rep_p.read_text(encoding="utf-8"))
    from pipeline.privacy.report import SAMPLE_S
    for f in doc["findings"]:
        was = (f.get("src_t0"), f.get("src_t1"))
        manual = f.get("manual") or f.get("masked") == "(manual)"
        if not (f.get("seen_frames") or "seen_at" in f or manual) and was[0] is not None:
            # a report from before seen_frames: OCR's first sighting at src_t0, its last SAMPLE_S before src_t1
            n0 = int(round(was[0] * fps))
            f["seen_frames"] = [n0, max(n0, int(round((was[1] - SAMPLE_S) * fps)))]
        try:
            settle_finding(f, run / plan["video"], fps, W, H)
        except ValueError as e:
            print(f"  {e}")
            continue
        how = ("no seen_frames or seen_at: left" if not (f.get("seen_frames") or "seen_at" in f)
               else f"{was[0]}-{was[1]} -> {f['src_t0']}-{f['src_t1']}" if f.get("settled") else "already covers it")
        print(f"  {f['id']} ({f['pattern']}, {f.get('where')}): {how}")
    if "--write" in argv:
        rep_p.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        print(f"wrote {rep_p}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
