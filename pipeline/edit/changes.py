"""What changes on the recording under a caption while it is up (R477: C2's read-ahead).

A caption is placed for everything that appears under it during its cue: a menu, a submenu, a dialog or a tooltip that
opens while it is up counts from its first frame. Round 1 of Tableau's Map and Dashboard missed it: Tableau opens a
submenu on hover, before the click the run log records, so the step's result (appear.appeared from the click) found
nothing, and the planner tested each spot only against what it knew of at the cue's start.

This reads the recording itself: a grey copy (SIZE px, RATE frames a second, cached as changes.npz in the run folder),
and for a cue from t0 to t1 compares each later frame the viewer sees with the cue's first frame. The pointer and the
marks are drawn in the edit (R17), so the recording changes only when the screen does. A change over NEW_PAGE of the
whole frame is a new page (a cut or a navigation), which no caption spot avoids, and doesn't count.

The planner keeps captions off the regions that change (`regions`, plan.keep_clear's `changes`); the line check
measures each placed cue's box (`under_box`, checks.check_caption_read_ahead).
"""
import json
import subprocess
from collections import deque
from pathlib import Path

import numpy as np

from pipeline.config import tool
from pipeline.edit import camera as cam

SIZE = (384, 216)           # the grey copy: a cell is 5 px of a 1920 x 1080 recording
RATE = 5.0                  # frames a second read (a menu opening is up for many of them)
LEVEL = 16                  # grey levels a pixel must change by (compression noise stays under it)
NEW_PAGE = 0.4              # a change over this share of the frame is a new page (plan.RESULT_MAX_AREA)
MIN_REGION = 0.0015         # a changed region under this share of the frame is a hover tint, a caret, a cursor
STEP_S = 0.25               # cue samples
PERSIST = 2                 # samples a change under a caption must hold (a flash isn't something that opened)
UNDER_SHARE = 0.08          # the line check: this share of a caption's box changing under it fails C2
TAIL_S = 0.6                # a change that begins this close to the cue's end is named as late in the finding


def load(run_dir, video="raw.mp4"):
    """The recording's grey copy, [n, h, w] uint8, frame i at source time i / RATE; None without the video."""
    run_dir = Path(run_dir)
    src, cache, meta = run_dir / video, run_dir / "changes.npz", run_dir / "changes.json"
    if not src.exists():
        return None
    stamp = {"video": video, "size": src.stat().st_size, "mtime": src.stat().st_mtime, "scale": list(SIZE),
             "rate": RATE}
    if cache.exists() and meta.exists() and json.loads(meta.read_text(encoding="utf-8")) == stamp:
        with np.load(cache) as z:
            return z["frames"]
    w, h = SIZE
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(src), "-vf", f"fps={RATE},scale={w}:{h},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, h, w)
    np.savez_compressed(cache, frames=frames)            # a screen recording packs about 5:1 (35 MB to 7 for 84 s)
    meta.write_text(json.dumps(stamp), encoding="utf-8")
    return frames


def src_at(segs, t):
    """The source time the viewer sees at edit time t (a freeze: its frame), or None (a card, past the end)."""
    seg = None
    for s in segs:
        if s["t"] <= t + 1e-6:
            seg = s
    if seg is None or t > seg["t"] + seg.get("dur", 1e9) + 1e-3:
        return None
    if seg["type"] == "hold":
        return seg["src_t"]
    if "src_in" in seg:
        return seg["src_in"] + (t - seg["t"]) * seg.get("speed", 1.0)
    return None


def frame_at(frames, s):
    i = int(round(s * RATE))
    return frames[min(max(i, 0), len(frames) - 1)]


def from_screen(keys, t, p, W, H):
    """Output px at edit time t -> recording px (camera.to_screen's inverse)."""
    k, x, y = cam.cam_at(keys, t, W, H)
    return (p[0] - W / 2) / k + x, (p[1] - H / 2) / k + y


def _cells(box, W, H):
    """A recording-px box as grey-copy cell bounds (x0, y0, x1, y1), clipped; None when empty."""
    w, h = SIZE
    x0, y0 = max(0, int(box[0] * w / W)), max(0, int(box[1] * h / H))
    x1, y1 = min(w, int(np.ceil(box[2] * w / W))), min(h, int(np.ceil(box[3] * h / H)))
    return (x0, y0, x1, y1) if x1 > x0 and y1 > y0 else None


def samples(segs, t0, t1, step=STEP_S):
    """[(edit t, source t)] through the cue after its first frame; a card's moments skipped."""
    out, t = [], t0 + step
    while t <= t1 - 0.05:
        s = src_at(segs, t)
        if s is not None:
            out.append((round(t, 3), s))
        t += step
    return out


def changed(frames, s0, s):
    """Pixels of the frame at s that differ from the frame at s0 (bool [h, w])."""
    return np.abs(frame_at(frames, s).astype(np.int16) - frame_at(frames, s0).astype(np.int16)) > LEVEL


def _boxes(mask, min_cells):
    """Bounding boxes (cell units) of mask's 8-connected regions of at least min_cells cells."""
    h, w = mask.shape
    seen = np.zeros_like(mask)
    out = []
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        q, n, bx = deque([(y0, x0)]), 0, [x0, y0, x0, y0]
        seen[y0, x0] = True
        while q:
            y, x = q.popleft()
            n += 1
            bx = [min(bx[0], x), min(bx[1], y), max(bx[2], x), max(bx[3], y)]
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not seen[yy, xx]:
                        seen[yy, xx] = True
                        q.append((yy, xx))
        if n >= min_cells:
            out.append((bx[0], bx[1], bx[2] + 1, bx[3] + 1, n))
    return out


def regions(frames, segs, t0, t1, W, H, step=STEP_S):
    """What changes on the recording from a cue's first frame (t0) to its end (t1): [(edit t it first changed,
    (x0, y0, x1, y1) recording px, share of the frame)], each region as it is at its largest. A moment where more than
    NEW_PAGE of the frame changed (a new page) doesn't count. A change must hold PERSIST samples."""
    s0 = src_at(segs, t0)
    if frames is None or s0 is None:
        return []
    w, h = SIZE
    first, count, union = None, None, None
    for t, s in samples(segs, t0, t1, step):
        m = changed(frames, s0, s)
        if m.mean() > NEW_PAGE:
            continue
        if count is None:
            count, first, union = np.zeros(m.shape, np.int16), np.full(m.shape, np.inf), np.zeros(m.shape, bool)
        count += m
        first = np.where(m & np.isinf(first), t, first)
        union |= m
    if count is None:
        return []
    held = union & (count >= PERSIST)
    out = []
    for x0, y0, x1, y1, n in _boxes(held, max(1, int(MIN_REGION * w * h))):
        t_first = float(np.min(first[y0:y1, x0:x1][held[y0:y1, x0:x1]]))
        out.append((round(t_first, 3), (x0 * W / w, y0 * H / h, x1 * W / w, y1 * H / h), round(n / (w * h), 4)))
    return out


def under_box(frames, segs, keys, box, t0, t1, W, H, step=STEP_S):
    """A caption box (output px) shown from t0 to t1: the most of it the recording under it changes from its first
    frame, as (share, edit t the change began to hold, the changed part's box in output px), counted where the change
    held PERSIST samples in a row; (0.0, None, None) when nothing does. A new page's moments don't count."""
    s0 = src_at(segs, t0)
    if frames is None or s0 is None:
        return 0.0, None, None
    run, onset, best = 0, None, (0.0, None, None)
    for t, s in samples(segs, t0, t1, step):
        m = changed(frames, s0, s)
        if m.mean() > NEW_PAGE:
            run = 0
            continue
        a, b = from_screen(keys, t, (box[0], box[1]), W, H), from_screen(keys, t, (box[2], box[3]), W, H)
        c = _cells((a[0], a[1], b[0], b[1]), W, H)
        if c is None:
            continue
        sub = m[c[1]:c[3], c[0]:c[2]]
        share = float(sub.mean())
        run = run + 1 if share >= UNDER_SHARE else 0
        onset = t if run == 1 else onset
        if run >= PERSIST and share > best[0]:
            ys, xs = np.nonzero(sub)
            w, h = SIZE
            p0 = cam.to_screen(keys, t, ((c[0] + xs.min()) * W / w, (c[1] + ys.min()) * H / h), W, H)
            p1 = cam.to_screen(keys, t, ((c[0] + xs.max() + 1) * W / w, (c[1] + ys.max() + 1) * H / h), W, H)
            best = (round(share, 3), onset, tuple(round(v) for v in (*p0, *p1)))
    return best


# ------------------------------------------------------------------------- loop build 5a: C2's read-ahead, carried
PRESENT_FRAC = 0.5          # a region is still up while this share of its peak change holds in its box
TRANSIENT_MAX_S = 10.0      # and is something that opened (carried to later cues) only where it closes again, its box
                            # back under CLOSED_FRAC of its peak, within this long of opening (a menu, a dialog, a
                            # tooltip); a lasting change (a chart redrawn, a pill placed) never returns to the old
                            # frame, so it counts only in its own cue, as `regions` gives it (03-B r5: bars redrawn
                            # 40 s before were carried into every later cue and blocked every caption spot). 10 s, not
                            # 30: on the 25 review cases it catches two more (03-B r5's menu, a lasting panel no longer
                            # blocking every free spot) and on the passed Quick Sight videos it stops 106 cues, not 116
CLOSED_FRAC = 0.25
HARD_SHARE = 0.15           # a region changing at most this share of the frame is something that opened (a menu, a
                            # dialog, a drop-down, a tooltip: plan.RESULT_SOFT_AREA's hard side); over it, a result


def _frac(frames, base_s, s, box, W, H):
    """The share of box's cells (recording px) changed at source time s from base_s; None on a new page."""
    m = changed(frames, base_s, s)
    if m.mean() > NEW_PAGE:
        return None
    c = _cells(box, W, H)
    return float(m[c[1]:c[3], c[0]:c[2]].mean()) if c else 0.0


SPLIT_GAP_S = 0.5           # cells that first changed this far apart in time are two things (a tooltip, then the
                            # window its Edit opened: 05-D r5, one box from x 660 to 1595 blocked every caption spot)


def regions_split(frames, segs, t0, t1, W, H, step=STEP_S):
    """`regions`, with each region split by when its cells first changed: cells whose first change times lie within
    SPLIT_GAP_S of each other (chained) are one thing; each group's connected parts are a region of their own, as
    [(edit t it first changed, recording box, share of the frame)]. `regions` joins everything that changed over the
    cue into one box where two things touch, though they were up at different times."""
    s0 = src_at(segs, t0)
    if frames is None or s0 is None:
        return []
    w, h = SIZE
    first, count, union = None, None, None
    for t, s in samples(segs, t0, t1, step):
        m = changed(frames, s0, s)
        if m.mean() > NEW_PAGE:
            continue
        if count is None:
            count, first, union = np.zeros(m.shape, np.int16), np.full(m.shape, np.inf), np.zeros(m.shape, bool)
        count += m
        first = np.where(m & np.isinf(first), t, first)
        union |= m
    if count is None:
        return []
    held = union & (count >= PERSIST)
    times = sorted(set(first[held].tolist()))
    groups, cur = [], []
    for t in times:
        if cur and t - cur[-1] > SPLIT_GAP_S + 1e-6:
            groups.append(cur)
            cur = []
        cur.append(t)
    groups += [cur] if cur else []
    out = []
    for g in groups:
        part = held & (first >= g[0] - 1e-6) & (first <= g[-1] + 1e-6)
        for x0, y0, x1, y1, n in _boxes(part, max(1, int(MIN_REGION * w * h))):
            out.append((round(g[0], 3), (x0 * W / w, y0 * H / h, x1 * W / w, y1 * H / h), round(n / (w * h), 4)))
    return out


def closes(frames, base_s, s_from, box, peak, W, H, horizon=TRANSIENT_MAX_S):
    """The source time a region (opened on base_s, peak change `peak`) closes again, its box back under CLOSED_FRAC
    of its peak, reading the grey copy forward from s_from for `horizon` s; None where it stays (a lasting change)."""
    i0, i1 = int(round(s_from * RATE)), min(len(frames), int(round((s_from + horizon) * RATE)) + 1)
    c = _cells(box, W, H)
    if c is None or peak <= 0:
        return None
    b = frame_at(frames, base_s).astype(np.int16)[c[1]:c[3], c[0]:c[2]]
    for i in range(max(0, i0), i1):
        x = float((np.abs(frames[i].astype(np.int16)[c[1]:c[3], c[0]:c[2]] - b) > LEVEL).mean())
        if x < CLOSED_FRAC * peak:
            return i / RATE
    return None


def regions_carried(frames, segs, cues, W, H, step=STEP_S):
    """Loop build 5a (AIDV_M07_CHECKS; C2's read-ahead "for the whole line", 03-B r5 02:32: the Analysis menu opened
    under the cue before and was still open under the next one, whose own first frame already showed it, so `regions`
    found nothing to keep clear): for each cue, {(start, end): [(edit t, recording box, share, base source s, peak)]},
    its own regions (`regions`, from its first frame) and every region of the cue before (own or carried) still up at
    its first frame (PRESENT_FRAC of the region's peak change in its box, against the frame it opened on), carried
    with this cue's start as its time: what is open as a caption starts counts from its first frame. Only a region
    that closes again within TRANSIENT_MAX_S carries (something that opened); a lasting change stays in its own cue. A
    new page ends a carry. Cues in time order; a cue the recording doesn't show (a card) has none and carries none."""
    out, prev, shut = {}, [], {}
    for c in sorted(cues, key=lambda c: c["start"]):
        t0, t1 = c["start"], c["end"]
        s0 = src_at(segs, t0)
        mine = []
        if frames is not None and s0 is not None:
            for tf, box, share in regions_split(frames, segs, t0, t1, W, H, step):
                fr = [x for x in (_frac(frames, s0, s, box, W, H) for t, s in samples(segs, t0, t1, step) if t >= tf)
                      if x is not None]
                mine.append((tf, box, share, s0, max(fr, default=0.0)))
            for tf, box, share, base, peak in prev:
                if (base, box) not in shut:
                    shut[(base, box)] = closes(frames, base, src_at(segs, tf) or base, box, peak, W, H)
                if shut[(base, box)] is None:
                    continue                              # a lasting change: its own cue only
                x = _frac(frames, base, s0, box, W, H)
                if x is not None and peak > 0 and x >= PRESENT_FRAC * peak and not any(
                        b == box for _, b, *_ in mine):
                    mine.append((round(t0, 3), box, share, base, peak))
        out[(round(t0, 3), round(t1, 3))] = mine
        prev = mine
    return out


def up_at(frames, segs, reg, t, W, H):
    """A carried region (regions_carried's) is still up at edit time t: PRESENT_FRAC of its peak change in its box."""
    tf, box, share, base, peak = reg
    s = src_at(segs, t)
    if s is None or frames is None:
        return False
    x = _frac(frames, base, s, box, W, H)
    return x is not None and peak > 0 and x >= PRESENT_FRAC * peak
