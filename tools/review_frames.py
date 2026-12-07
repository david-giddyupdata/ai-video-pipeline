"""David's spoken review of a final, as frames (R297's review step): each place he stopped the player and each stretch he
talked over it playing, the exact frame of the final he was on, his own screen there with what he drew or pointed at
outlined, and his words. From a screen recording of the player showing the final, its window maximized (his Epic Pen
drawings and his pointer over the picture). The player is mpv by default (R564, the house mpv.conf: its OSD time and
frame in the top left, read there, and left out of the comparisons); --player=vlc reads VLC's time in the lower left
(reviews before 2026-11-11). Any screen size: the OSD box scales with the recording's width.

    python tools/review_frames.py <review.mp4> <final.mp4> <out dir> [--area=x0,y0,x1,y1] [--player=mpv|vlc]
                                  [--from=<s> --to=<s>] [--words=<transcript.json>]

One video of a long recording (a review of many videos in one Zoom recording) is read in place, without cutting it out:
--from and --to are its span in seconds on the recording, and --words the whole recording's transcript ([{t0, t1, w}]
on the recording, e.g. the GPU Whisper run's), from which the span's words are taken and shifted onto it. Every time
in the output is on the span (as a cut of it would give), and each entry carries its time on the recording too
("recording"). The pattern for a review of many videos (2026-11-07's run_frames.py cut each span out first):

    python tools/review_frames.py <zoom.mp4> <final.mp4> <out dir> --from=2588 --to=3100 --words=<transcript.json>

The player's picture is found on the recording itself unless --area gives it: VLC's black bars either side of it, in a
few frames across the span (it says what it found; when the frames disagree it warns and takes VLC maximized's).

Writes <out dir>/:
  words.json         his words, each with its time on the recording (on the span with --from; faster-whisper
                     large-v3-turbo, offline, only the span; kept, so a second run doesn't transcribe again; with
                     --words taken from that transcript each run)
  player.json        the player's time read every half second (Windows OCR of its time box) and where it stopped, the
                     area read and how it was found, the span
  REVIEW_FRAMES.md   one entry per stop or spoken stretch: the final's time (the frame matched within a second of the
                     player's), the recording's, his words, the boxes where his screen differs from the final
  frames/NN_MMSS.png his screen at that moment, the player's picture scaled back to 1920x1080 (the final's own pixels,
                     so a box he drew reads in the plan's coordinates), what differs from the final outlined in red

The player's time box gives the second (VLC's tooltip over it, as his pointer rests on Play, is filled in from the
readings either side; a misread that agrees with neither is dropped, and one repeated over a still screen's recorded
frames is put right first when one of its digit swaps fits both sides); the final's frames most like his screen
within two seconds of it give the span he was on (a still screen is many identical frames: the span, not one of them, is
what he saw; and VLC's second can lag the picture by one). Pictures are compared at a quarter of their size, where
the player's scaling no longer shows and his pen's strokes and his pointer still do (his camera's corner left out).
"""
import argparse
import functools
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.config import tool  # noqa: E402

W, H = 1920, 1080
AREA = (85, 44, 1834, 1028)        # VLC maximized at 1920x1080: the picture, between its menu bar and its controls
TIME_BOX = (0, 0, 64, 20)          # the elapsed time, lower left: this box just under the picture
MPV_OSD = (0, 15, 620, 105)        # R564: mpv's OSD (house mpv.conf, osd-level=3, font 30), top left of its picture
                                   # at 1920 wide: x from the screen's edge, y from the picture's top (scaled to the
                                   # recording's width). Read with RapidOCR (pipeline.ml.ocr): Windows OCR reads its
                                   # "frame N" but skips the outlined time over the picture (2026-11-12, 11-11's review)
SAME_STRIP = 1.0                   # mpv: a time strip within this mean grey of the last one read takes its reading
PLAYER = {"name": "mpv", "size": (W, H)}   # the player (--player) and the recording's size, as main reads them
CAMERA = (1690, 0, 1920, 130)      # David's own camera, top right, over the picture's corner
STEP_S = 0.5                       # the player's time read every half second
STOP_S = 2.5                       # the same second shown this long is a stop (playing, each shows 1 s)
PLAY_SPLIT_S = 15.0                # talk over the playing video: a new entry at the first sentence end past this
SMALL = (480, 270)                 # pictures compared at a quarter of their size (each px the mean of 16)
WINDOW_S = 2                       # the final searched this far either side of the player's second
SAME = 0.3                         # frames within this mean grey of the best are the same picture (a still screen)
NO_MATCH = 25.0                    # mean grey difference past which no frame of the final is his screen
CELL = 5                           # what differs is found in cells of this many SMALL px (20 of the final's)
DIFF_GREY = 40                     # a SMALL px differs by this much grey
DIFF_SHARE = 0.12                  # and a cell when this share of its px do (a pen stroke 1 SMALL px wide: 0.2)
INK_EVERY_S = 2.0                  # his screen sampled this often through a stop, for the fullest drawing
INK_MAX_SHARE = 0.08               # a sample differing over this share of its px has the player covered
FPS_OF = {}                        # each final's frame rate, as main reads it
SPAN_OF = {}                       # each review's (from, to) on its recording, s (to None: its end), as main reads it:
                                   # times in the code are on the span, as if it had been cut out
PANEL_DARK = 24                    # VLC's bars: a px within this much grey of the frame's darkest
BAR_MIN = 8                        # a row's dark run from an edge this long is a bar
FIND_SAMPLES = 8                   # frames of the recording the picture is looked for in (some show another
                                   # window or a dark frame of the final, where none is found: 01-D's span, 3 of 6)
FIND_ASPECT = 0.02                 # the picture found has the final's aspect within this share
FIND_CENTRE = 4                    # and sits centred within this many px (VLC centres it)
FIND_AGREE = 3                     # samples agree when each coordinate is within this many px
ENTRY_WORKERS = 4                  # entries worked on side by side (their ffmpeg seeks)
PREFETCHED = {}                    # (review, t on the span, area): a .npy of his screen there, from prefetch
PREFETCH_CHUNK = 250               # times selected in one pass (the command line's length)
FILL_S = 6.0                       # an unread stretch of the time box up to this long is filled from either side


def mmss(t):
    m, s = divmod(int(t), 60)
    return f"{m:02d}:{s:02d}"


def hms(t):
    """A time on a long recording: H:MM:SS past the hour, else MM:SS."""
    return f"{int(t) // 3600}:{mmss(t % 3600)}" if t >= 3600 else mmss(t)


def timecode(frame, fps):
    s, f = divmod(frame, fps)
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}:{f:02d}"


def clock(text, player=None):
    """The player's time from its time box's OCR (MM:SS or H:MM:SS; mpv's OSD "HH:MM:SS.mmm / <duration> frame N",
    R564), in seconds; None when it isn't one. player "mpv": only mpv's form (VLC's would read "00:06" out of the
    duration when the position is unread)."""
    t = text.translate(str.maketrans("OoIl|", "00111")).replace(" ", "")
    m = (re.search(r"(\d{1,2}):(\d{2}):(\d{2})(?:[.,:]\d{1,3})?/", t)     # mpv: the position, before "/ duration"
         or re.search(r"(\d{1,2}):(\d{2}):(\d{2})[.,:]\d{3}\D{0,3}\d{1,2}:\d{2}:\d{2}", t))   # slash unread: the
    # first of two (a lone one may be the duration, the position unread: 06:02 read for 00:07, 11-11's 05-A at 01:25)
    if m and int(m[2]) <= 59 and int(m[3]) <= 59:
        return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
    if player == "mpv":
        return None
    m = re.search(r"(?:(\d):)?(\d{2})[:.](\d{2})", t)
    if not m or int(m[3]) > 59:
        return None
    return int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3])


def unswap(times):
    """The readings with a repeated misread put right: a run of one reading (unread half seconds inside it skipped)
    that agrees with neither readable side within FILL_S, when one of its digit swaps (misreads) agrees with both. A
    still screen's frame is recorded again and again, so OCR's misread of it repeats and, two readings alike, clean's
    drop keeps it (02-D's review, 2026-11-07, at 2:40 of its span: 17, then 13 for 2 s, then 18; the cut's re-encode
    read the same box 18 at 2:41, the original 13; in that day's eight videos all 149 it puts right are an x8 read x3)."""
    t = list(times)
    idx = [i for i, (_, v) in enumerate(t) if v is not None]
    agree = lambda q, n, s_: abs((q - n[1]) - (s_ - n[0])) <= 2 + abs(s_ - n[0])     # as clean's: n a (s, v) reading
    k = 0
    while k < len(idx):
        m = k
        while m + 1 < len(idx) and t[idx[m + 1]][1] == t[idx[k]][1]:
            m += 1
        if k > 0 and m + 1 < len(idx):
            a, b = t[idx[k - 1]], t[idx[m + 1]]
            (s0, v), s1 = t[idx[k]], t[idx[m]][0]
            if (s0 - a[0] <= FILL_S and b[0] - s1 <= FILL_S and not agree(v, a, s0) and not agree(v, b, s1)):
                q = next((q for q in misreads(v) if agree(q, a, s0) and agree(q, b, s1)), None)
                if q is not None:
                    for i in idx[k:m + 1]:
                        t[i] = (t[i][0], q)
        k = m + 1
    return t


def clean(times):
    """The readings with a misread dropped (one that neither readable neighbour within FILL_S agrees with: a 3 read for
    an 8; a run of one put right first, unswap) and an unread stretch up to FILL_S filled in (VLC's tooltip over the
    box): the same second where both sides show it (stopped), the left side's plus the time passed where the two sides
    differ by the time between them (playing). A seek inside the gap leaves it unread."""
    t = unswap(times)
    near = lambda i, d: next((t[j] for j in range(i + d, -1 if d < 0 else len(t), d) if t[j][1] is not None
                              and abs(t[j][0] - t[i][0]) <= FILL_S), None)
    for i, (s_, v) in enumerate(t):
        if v is None:
            continue
        a, b = near(i, -1), near(i, 1)
        ok = lambda n: n is not None and abs((v - n[1]) - (s_ - n[0])) <= 2 + abs(s_ - n[0])
        if (a or b) and not ok(a) and not ok(b):
            t[i] = (s_, None)
    out = list(t)
    for i, (s_, v) in enumerate(t):
        if v is not None:
            continue
        a, b = near(i, -1), near(i, 1)
        if a is None or b is None:
            continue
        if a[1] == b[1]:
            out[i] = (s_, a[1])
        elif abs((b[1] - a[1]) - (b[0] - a[0])) <= 1.5:
            out[i] = (s_, a[1] + int(s_ - a[0]))
    return out


CONFUSED = {"3": "8", "8": "3", "5": "6", "6": "5", "0": "8", "1": "7", "7": "1"}   # Windows OCR's swaps at this size


def misreads(r):
    """The seconds r would be with one of its digits read as the one OCR takes it for (08:08 read as 03:08)."""
    m, s_ = divmod(r, 60)
    t, out = f"{m:02d}{s_:02d}", []
    for i, ch in enumerate(t):
        if ch in CONFUSED:
            u = t[:i] + CONFUSED[ch] + t[i + 1:]
            if int(u[2:]) < 60:
                out.append(int(u[:2]) * 60 + int(u[2:]))
    return out


def stops(times):
    """[(t0, t1, the player's second)] on the recording: the same second shown STOP_S or longer. A single misread (or
    unread) half second inside one doesn't break it."""
    out, i = [], 0
    while i < len(times):
        v, j = times[i][1], i
        while j + 1 < len(times) and (times[j + 1][1] == v or
                                      (j + 2 < len(times) and times[j + 2][1] == v and times[j + 1][1] != v)):
            j += 1
        if v is not None and times[j][0] - times[i][0] + STEP_S >= STOP_S:
            out.append((times[i][0], round(times[j][0] + STEP_S, 2), v))
        i = j + 1
    return out


def entries(ws, st):
    """His words in runs by what the player was doing as he said them: stopped at one place (each stop its own), or
    playing between two stops (split at a sentence's end every PLAY_SPLIT_S). A playing run of under four words (an
    "Okay.") goes with the entry after it. [{"stop": index or None, "words": [...]}]"""
    out = []
    for w in ws:
        mid = (w["t0"] + w["t1"]) / 2
        k = next((i for i, s in enumerate(st) if s[0] <= mid < s[1]), None)
        key = ("stop", k) if k is not None else ("play", sum(1 for s in st if s[1] <= mid))
        cur = out[-1] if out else None
        if cur and cur["key"] == key and not (k is None and w["t0"] - cur["words"][0]["t0"] > PLAY_SPLIT_S
                                              and re.search(r"[.?!]$", cur["words"][-1]["w"])):
            cur["words"].append(w)
        else:
            out.append({"key": key, "stop": k, "words": [w]})
    merged, carry = [], []
    for e in out:
        if e["stop"] is None and len(e["words"]) < 4:
            carry += e["words"]
            continue
        merged.append({"stop": e["stop"], "words": carry + e["words"]})
        carry = []
    if carry and merged:
        merged[-1]["words"] += carry
    return merged


def anchor(e, st):
    """The moment of an entry to show: at a stop, as his last word there ends (what he drew is all there), inside the
    stop; playing, as he starts."""
    if e["stop"] is None:
        return e["words"][0]["t0"]
    s0, s1, _ = st[e["stop"]]
    return min(s1 - 0.3, max(s0 + 0.2, e["words"][-1]["t1"]))


def reading(times, t):
    """The player's second at recording time t (the nearest readable half second within one second), else None."""
    i = min(len(times) - 1, max(0, round(t / STEP_S)))
    for d in (0, -1, 1, -2, 2):
        if 0 <= i + d < len(times) and times[i + d][1] is not None:
            return times[i + d][1]
    return None


def to_final(box, area):
    """A box on the recording as the final's px (the picture scaled back to W x H), clipped to the frame."""
    x0, y0, x1, y1 = area
    sx, sy = W / (x1 - x0), H / (y1 - y0)
    return (max(0, round((box[0] - x0) * sx)), max(0, round((box[1] - y0) * sy)),
            min(W, round((box[2] - x0) * sx)), min(H, round((box[3] - y0) * sy)))


def small(a):
    """A picture at SMALL, grey, each px the mean of the ones it covers."""
    return np.asarray(Image.fromarray(a).convert("L").resize(SMALL, Image.BOX), np.int16)


def ink(view, frame):
    """How far each SMALL px of his view lies outside what the final's frame shows there: per colour, his levels fitted
    to the final's (the player draws them a little flatter), then the distance past the range of the final's 3 x 3
    neighbourhood (so an edge a px off doesn't count), the largest of the three colours. His pen and his pointer stand
    out; the player's scaling and levels don't."""
    from numpy.lib.stride_tricks import sliding_window_view
    v, f = (np.asarray(Image.fromarray(x).resize(SMALL, Image.BOX), np.float32) for x in (view, frame))
    out = np.zeros(v.shape[:2], np.float32)
    for c in range(3):
        a, b = np.polyfit(f[..., c].ravel(), v[..., c].ravel(), 1) if f[..., c].std() > 1 else (1.0, 0.0)
        w = sliding_window_view(np.pad(f[..., c], 1, mode="edge"), (3, 3))
        v2 = (v[..., c] - b) / a
        out = np.maximum(out, np.maximum(np.maximum(w.min(axis=(2, 3)) - v2, v2 - w.max(axis=(2, 3))), 0))
    return out


def unmask(mask, hide):
    """mask (SMALL px) with each box of hide (final px; one box or a list of them) set False."""
    k = W // SMALL[0]
    for b in ([hide] if hide and isinstance(hide[0], (int, np.integer)) else hide or []):
        mask[b[1] // k:-(-b[3] // k), b[0] // k:-(-b[2] // k)] = False
    return mask


def differs(view, frame, hide):
    """Boxes [x0, y0, x1, y1] (final px) where his view differs from the final's frame (ink): his pen, his pointer, the
    player's own text. In cells of CELL SMALL px joined when they touch, a lone cell left out, the frame's outer cells
    too (the player's picture edge). hide: boxes to leave out (his camera; mpv's OSD over the picture)."""
    k = W // SMALL[0]
    on = unmask(ink(view, frame) > DIFF_GREY, hide)
    gh, gw = SMALL[1] // CELL, SMALL[0] // CELL
    g = on[:gh * CELL, :gw * CELL].reshape(gh, CELL, gw, CELL).mean(axis=(1, 3)) > DIFF_SHARE
    g[0, :] = g[-1, :] = g[:, 0] = g[:, -1] = False
    seen, boxes = np.zeros_like(g), []
    for y, x in zip(*np.nonzero(g)):
        if seen[y, x]:
            continue
        seen[y, x], stack, cells = True, [(y, x)], []
        while stack:
            cy, cx = stack.pop()
            cells.append((cy, cx))
            for ny in range(max(0, cy - 1), min(gh, cy + 2)):
                for nx in range(max(0, cx - 1), min(gw, cx + 2)):
                    if g[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
        if len(cells) >= 2:
            ys, xs = [c[0] for c in cells], [c[1] for c in cells]
            c = CELL * k
            boxes.append([int(min(xs)) * c, int(min(ys)) * c, (int(max(xs)) + 1) * c, (int(max(ys)) + 1) * c])
    return sorted(boxes, key=lambda b: (b[1], b[0]))


def raw(video, t, n, vf, gray=False, size=(W, H)):
    """n frames of a video from time t through the filter vf, as uint8 arrays."""
    out = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{max(0.0, t):.3f}", "-i", str(video),
                          "-frames:v", str(n), "-vf", vf, "-pix_fmt", "gray" if gray else "rgb24", "-f", "rawvideo",
                          "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(out, np.uint8)
    return a.reshape(-1, size[1], size[0]) if gray else a.reshape(-1, size[1], size[0], 3)


def on_recording(review, t):
    """A time on the span as the recording's own (the span's start added; 0 when the whole recording is read)."""
    return SPAN_OF.get(review, (0.0, None))[0] + t


def span_args(review):
    """ffmpeg's input options that read only the span: -ss its start, -t its length (none for the whole recording)."""
    a, b = SPAN_OF.get(review, (0.0, None))
    return (["-ss", f"{a:.3f}"] if a else []) + (["-t", f"{b - a:.3f}"] if b is not None else [])


def on_span(ws, span):
    """The words of a whole recording's transcript said inside span (from, to; to None: its end), their times shifted
    onto it (a word is the span's when it starts there, as 2026-11-07's cuts took them)."""
    a, b = span
    return [dict(w, t0=round(w["t0"] - a, 2), t1=round(w["t1"] - a, 2)) for w in ws
            if a <= w["t0"] and (b is None or w["t0"] < b)]


def picture_in(g, aspect=W / H):
    """The player's picture (x0, y0, x1, y1) in one grey frame of the recording, or None. VLC maximized on a 16:9
    screen draws it in a panel wider than it, with black bars left and right: the rows with a dark run from either edge
    (the longest stretch of them: the bars' height and the picture's), the runs' median length each side (a dark edge
    of the picture in some rows doesn't move it). It must have the final's aspect within FIND_ASPECT and sit centred
    within FIND_CENTRE px, else None (a black frame of the final, the window moved or covered, VLC full screen)."""
    h, w = g.shape
    dark = g <= int(g.min()) + PANEL_DARK
    full = dark.all(axis=1)
    left = np.where(full, w, np.argmin(dark, axis=1))
    right = np.where(full, w, np.argmin(dark[:, ::-1], axis=1))
    bar = ((left >= BAR_MIN) | (right >= BAR_MIN)) & ~full
    best, y = (0, 0), 0
    while y < h:
        if not bar[y]:
            y += 1
            continue
        z = y
        while z < h and bar[z]:
            z += 1
        if z - y > best[1] - best[0]:
            best = (y, z)
        y = z
    y0, y1 = best
    if y1 - y0 < h // 3:
        return None
    lw, rw = left[y0:y1], right[y0:y1]
    lw, rw = lw[lw >= BAR_MIN], rw[rw >= BAR_MIN]
    if len(lw) < (y1 - y0) // 2 or len(rw) < (y1 - y0) // 2:
        return None
    x0, x1 = int(np.median(lw)), w - int(np.median(rw))
    if (x1 - x0 < w // 3 or abs((x1 - x0) / (y1 - y0) - aspect) > FIND_ASPECT * aspect
            or abs(x0 - (w - x1)) > FIND_CENTRE):
        return None
    return x0, y0, x1, y1


def agreed(found, need=2):
    """(area, n): the area most of the samples found (each coordinate the median of those within FIND_AGREE px of
    it) and how many found it; area None when fewer than need agree, or they aren't more than half of the samples that
    found one at all (a sample finding none, another window or a dark frame, doesn't count against it)."""
    got = [f for f in found if f is not None]
    groups = [[g for g in got if all(abs(a - b) <= FIND_AGREE for a, b in zip(f, g))] for f in got]
    top = max(groups, key=len, default=[])
    if len(top) < need or 2 * len(top) <= len(got):
        return None, len(top)
    return tuple(int(np.median([g[i] for g in top])) for i in range(4)), len(top)


def find_area(review, samples=FIND_SAMPLES):
    """(area, how): the player's picture on the recording, from frames spread across the span (picture_in on each);
    unless two or more agree and are most of those that found one (agreed), AREA, said in a warning."""
    from concurrent.futures import ThreadPoolExecutor
    a, b = SPAN_OF.get(review, (0.0, None))
    if b is None:
        b = float(subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of",
                                  "csv=p=0", str(review)], capture_output=True, text=True, check=True).stdout.strip())
    w, h = (int(v) for v in subprocess.run(
        [tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of",
         "csv=p=0", str(review)], capture_output=True, text=True, check=True).stdout.strip().split(",")[:2])
    ts = [a + (k + 0.5) * (b - a) / samples for k in range(samples)]
    with ThreadPoolExecutor(min(samples, 4)) as ex:
        found = list(ex.map(lambda t: picture_in(raw(review, t, 1, "null", gray=True, size=(w, h))[0]), ts))
    area, n = agreed(found)
    if area is None:
        print(f"WARNING: the player's picture wasn't found for sure ({n} of {samples} frames agree: "
              f"{[f for f in found if f]}); using VLC maximized's {','.join(map(str, AREA))}. Pass --area=x0,y0,x1,y1 "
              "if the stills are off.", flush=True)
        return AREA, f"default ({n} of {samples} frames agreed)"
    print(f"the player's picture found at --area={','.join(map(str, area))} ({n} of {samples} frames agree)",
          flush=True)
    return area, f"found ({n} of {samples} frames)"


def his_view(review, t, area, n=1, every=None):
    """His screen at t, the player's picture scaled back to W x H; with n and every, n of them every that many s
    (prefetched ones from the pass over the span, when all are)."""
    ks = [(review, round(t + k * (every or 0), 3), tuple(area)) for k in range(n)]
    if all(k in PREFETCHED for k in ks):
        got = np.stack([np.load(PREFETCHED[k]) for k in ks])
        return got if every else got[0]
    if n == 1 and not every:
        return one_view(review, t, tuple(area))
    x0, y0, x1, y1 = area
    vf = (f"fps={1 / every:g}," if every else "") + f"crop={x1 - x0}:{y1 - y0}:{x0}:{y0},scale={W}:{H}:flags=bicubic"
    got = raw(review, on_recording(review, t), n, vf)
    return got if every else got[0]


def wanted(es, st, times):
    """The times on the span his screen will be looked at: each entry's moment (anchor) where the player was read, and
    through a stop's entry the samples most_ink takes."""
    ts = []
    for e in es:
        t = anchor(e, st)
        if reading(times, t) is None:
            continue
        ts.append(t)
        if e["stop"] is not None:
            t0 = max(st[e["stop"]][0] + 0.2, e["words"][0]["t0"])
            ts += [t0 + k * INK_EVERY_S for k in range(int((t - t0) // INK_EVERY_S))]
    return sorted({round(t, 3) for t in ts})


def prefetch(review, ts, area, tmp):
    """His screen at each of ts (on the span) from one pass over the span instead of a seek each (a seek in a long
    recording decodes up to its keyframe, 30 s apart in a Zoom recording: 02-D's span, 18 frames in 16 s this way
    against 4.4 s a seek). Each is the first frame at or after its time, as a seek gives it (select, its times from
    showinfo), kept in tmp as .npy and listed in PREFETCHED. Up to PREFETCH_CHUNK times a pass."""
    import threading
    x0, y0, x1, y1 = area
    for c in range(0, len(ts), PREFETCH_CHUNK):
        part = ts[c:c + PREFETCH_CHUNK]
        sel = "+".join(f"gte(t,{T - 0.0005:.4f})*(lt(prev_t,{T - 0.0005:.4f})+eq(n,0))" for T in part)
        p = subprocess.Popen([tool("ffmpeg"), "-v", "info", "-nostats", *span_args(review), "-i", str(review), "-vf",
                              f"select='{sel}',showinfo,crop={x1 - x0}:{y1 - y0}:{x0}:{y0},scale={W}:{H}:flags=bicubic",
                              "-fps_mode", "passthrough", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
        log = []
        th = threading.Thread(target=lambda: log.extend(p.stderr.read().decode("utf-8", "replace").splitlines()))
        th.start()
        got, size = [], W * H * 3
        while True:
            b = p.stdout.read(size)
            if len(b) < size:
                break
            f = Path(tmp) / f"v_{c + len(got):05d}.npy"
            np.save(f, np.frombuffer(b, np.uint8).reshape(H, W, 3))
            got.append(f)
        p.wait()
        th.join()
        shown = [float(m[1]) for m in (re.search(r"pts_time:\s*(-?[\d.]+)", ln) for ln in log
                                       if "Parsed_showinfo" in ln) if m]
        if p.returncode or len(shown) != len(got):
            print(f"prefetch: {len(got)} frames, {len(shown)} times (ffmpeg {p.returncode}): seeking instead",
                  flush=True)
            continue
        for T in part:                                # each time's frame: the first shown at or after it
            k = next((i for i, x in enumerate(shown) if x >= T - 0.0005), None)
            if k is not None:
                PREFETCHED[(review, T, tuple(area))] = got[k]


@functools.lru_cache(maxsize=16)
def one_view(review, t, area):
    """his_view's one frame, decoded once: the entry and most_ink ask for the same one (a seek in a long recording
    decodes up to its keyframe interval, 30 s in a Zoom recording). Read only."""
    x0, y0, x1, y1 = area
    v = raw(review, on_recording(review, t), 1, f"crop={x1 - x0}:{y1 - y0}:{x0}:{y0},scale={W}:{H}:flags=bicubic")[0]
    v.flags.writeable = False
    return v


def most_ink(review, final, e, st, t, frame, area, hide):
    """(t, view): of his screen every INK_EVERY_S through a stop's entry (from its first word, inside the stop, to t),
    the one that differs most from the final's frame (his drawing at its fullest: he may wipe it before he stops
    talking); t's own when the entry isn't a stop."""
    view = his_view(review, t, area)
    if e["stop"] is None:
        return t, view
    t0 = max(st[e["stop"]][0] + 0.2, e["words"][0]["t0"])
    n = int((t - t0) // INK_EVERY_S)
    if n < 1:
        return t, view
    fr = raw(final, (frame - 0.5) / FPS_OF[final], 1, "null")[0]
    most = INK_MAX_SHARE * SMALL[0] * SMALL[1]
    best = (int((ink(view, fr) > DIFF_GREY).sum()), t, view)
    for k, v in enumerate(his_view(review, t0, area, n, INK_EVERY_S)):
        amount = int((ink(v, fr) > DIFF_GREY).sum())
        if best[0] < amount <= most:              # past it, something covers the player (his Start menu, at 00:51)
            best = (amount, round(t0 + k * INK_EVERY_S, 2), v)
    return best[1], best[2]


def match(final, view, r, fps, hide):
    """(frame, first, last, score): the final's frames most like his view within WINDOW_S of the player's second r (his
    camera's corner left out). A still screen is many frames alike: first to last is the run of them (within SAME of the
    best) round the best, and frame the middle one (at the run's ends a caption may be fading: 05:08's)."""
    f0 = max(0, (r - WINDOW_S) * fps)
    cand = raw(final, (f0 - 0.5) / fps, (2 * WINDOW_S + 1) * fps,     # full range, as small()'s PIL grey is (the
               f"scale={SMALL[0]}:{SMALL[1]}:flags=area:in_range=tv:out_range=pc", gray=True,   # Y plane: 16-235)
               size=SMALL).astype(np.int16)
    keep = unmask(np.ones((SMALL[1], SMALL[0]), bool), hide)
    if not len(cand):                                     # past the final's end (a misread's swap)
        return f0, f0, f0, float("inf")
    score = np.abs(cand - small(view))[:, keep].mean(axis=1)
    b = int(score.argmin())
    same = score <= score[b] + SAME
    a, z = b, b
    while a > 0 and same[a - 1]:
        a -= 1
    while z + 1 < len(score) and same[z + 1]:
        z += 1
    return f0 + (a + z) // 2, f0 + a, f0 + z, round(float(score[b]), 1)


def time_box(area):
    """The player's elapsed time on the recording. mpv (R564): its OSD, MPV_OSD at the picture's top left, scaled to the
    recording's width, from the recording's top (so the title bar is read too: clock picks the OSD's time out). VLC:
    TIME_BOX just under the picture (VLC maximized: y 1028; with the taskbar showing, the picture ends at 980, Row
    Level's review of 2026-11-02)."""
    if PLAYER["name"] == "mpv":
        s = PLAYER["size"][0] / W
        return (0, area[1] + round(MPV_OSD[1] * s), min(PLAYER["size"][0], round(MPV_OSD[2] * s)),
                min(PLAYER["size"][1], area[1] + round(MPV_OSD[3] * s)))
    return TIME_BOX[0], area[3] + TIME_BOX[1], TIME_BOX[2], area[3] + TIME_BOX[3]


def hidden(area):
    """The boxes (final px) left out of every comparison: his camera, and with mpv its OSD over the picture."""
    out = [to_final(CAMERA, area)]
    if PLAYER["name"] == "mpv":
        out.append(to_final(time_box(area), area))
    return [b for b in out if b[2] > b[0] and b[3] > b[1]]


def player(review, tmp, area):
    """[(recording s, the player's second or None)], every STEP_S: its time box cropped and read (VLC's scaled up 4x,
    Windows OCR; mpv's as recorded, RapidOCR, on the GPU unless a take holds it)."""
    d = tmp / "time"
    d.mkdir()
    x0, y0, x1, y1 = time_box(area)
    up = 4 if PLAYER["name"] == "vlc" else 1
    subprocess.run([tool("ffmpeg"), "-v", "error", *span_args(review), "-i", str(review), "-vf",
                    f"fps={1 / STEP_S:g},crop={x1 - x0}:{y1 - y0}:{x0}:{y0},scale={up * (x1 - x0)}:{up * (y1 - y0)}"
                    ":flags=lanczos", str(d / "t_%05d.png")], check=True)
    if PLAYER["name"] == "vlc":
        from pipeline.edit.linecheck import ocr
        read = ocr(d)
    else:
        # RapidOCR costs ~0.5 s a strip on the GPU and several on a busy CPU: a strip like the last one read (a paused
        # player: most of a review) takes that one's reading instead of a read of its own
        from pipeline.ml.ocr import ocr
        same_as, last, last_name = {}, None, None
        all_names = [f.name for f in sorted(d.glob("t_*.png"))]
        for f in sorted(d.glob("t_*.png")):
            g = np.asarray(Image.open(f).convert("L"), np.int16)
            if last is not None and g.shape == last.shape and np.abs(g - last).mean() < SAME_STRIP:
                same_as[f.name] = last_name
                f.unlink()
            else:
                last, last_name = g, f.name
        read = ocr(d, device="cuda")
        read.update({n: read.get(src, []) for n, src in same_as.items()})
        print(f"mpv's time read on {len(read) - len(same_as)} strips, {len(same_as)} the same as the one before",
              flush=True)
    names = all_names if PLAYER["name"] == "mpv" else [f.name for f in sorted(d.glob("t_*.png"))]
    return [(round(i * STEP_S, 2), clock(" ".join(w[0] for w in read.get(n, [])), PLAYER["name"]))
            for i, n in enumerate(names)]


def words(review, out):
    """[{t0, t1, w}] on the recording (on the span with --from: only the span heard), cached in words.json."""
    p = out / "words.json"
    if p.exists() and words_fit(review, out):          # Fable's S4.1: only words heard on this recording and span
        return json.loads(p.read_text(encoding="utf-8"))
    os.environ["HF_HUB_OFFLINE"] = "1"         # the model is cached; this PC's IPv6 route to the Hub resets (GOTCHAS)
    from pipeline.ml.whisper import Listener
    wav = out / "_audio.wav"
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", *span_args(review), "-i", str(review), "-ac", "1", "-ar",
                    "16000", str(wav)], check=True)

    def hear(model):                           # the segments are a generator: the decoding runs in the join
        segs, _ = model.transcribe(str(wav), language="en", vad_filter=True, word_timestamps=True, beam_size=5)
        return [{"t0": round(w.start, 2), "t1": round(w.end, 2), "w": w.word.strip()} for s in segs for w in s.words]
    # the GPU when it works there; a GPU error mid-run (VRAM taken) hears it all again on the CPU, said in one line
    # (Fable's R108 S2); any other error leaves _audio.wav for a rerun
    ws = Listener("mobiuslabsgmbh/faster-whisper-large-v3-turbo").run(hear)
    wav.unlink()
    p.write_text(json.dumps(ws, indent=0), encoding="utf-8")
    mark_words(review, out)
    return ws


def _span_key(review):
    a, b = SPAN_OF.get(review, (0.0, None))
    return {"review": str(Path(review).resolve()), "span": [round(a, 3), None if b is None else round(b, 3)]}


def mark_words(review, out):
    """words_span.json beside words.json: the recording and span its words are on."""
    (out / "words_span.json").write_text(json.dumps(_span_key(review)), encoding="utf-8")


def words_fit(review, out):
    """Whether the cached words.json is this recording's and span's. An older one with no words_span.json counts
    only for a whole recording (no --from/--to), as it was made before spans existed."""
    m = out / "words_span.json"
    if not m.exists():
        return review not in SPAN_OF or SPAN_OF[review] == (0.0, None)
    try:
        return json.loads(m.read_text(encoding="utf-8")) == _span_key(review)
    except ValueError:
        return False


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("review")
    ap.add_argument("final")
    ap.add_argument("out_dir")
    ap.add_argument("--area", help="the player's picture on the recording, x0,y0,x1,y1 (default: found on the "
                                   "recording, VLC's black bars either side of it; unsure, VLC maximized's "
                                   f"{','.join(map(str, AREA))}; with the taskbar showing it was 128,44,1792,980)")
    ap.add_argument("--from", dest="t_from", type=float, default=0.0,
                    help="read the recording from this second (one video of a long review, without cutting it out)")
    ap.add_argument("--to", dest="t_to", type=float, default=None, help="and up to this second (default: its end)")
    ap.add_argument("--words", help="the whole recording's transcript ([{t0, t1, w}] on the recording): the span's "
                                    "words taken from it and shifted onto the span (nothing transcribed)")
    ap.add_argument("--player", choices=("mpv", "vlc"), default="mpv",
                    help="the player on the recording (default mpv, R564: its OSD time top left; vlc: lower left)")
    a = ap.parse_args(argv)
    review, final, out = Path(a.review).resolve(), Path(a.final).resolve(), Path(a.out_dir).resolve()
    PLAYER["name"] = a.player
    try:
        PLAYER["size"] = tuple(int(v) for v in subprocess.run(
            [tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of",
             "csv=p=0", str(review)], capture_output=True, text=True, check=True).stdout.strip().split(",")[:2])
    except (subprocess.CalledProcessError, ValueError):
        PLAYER["size"] = (W, H)                            # unreadable here: find_area says so if it matters
    if a.t_to is not None and a.t_to <= a.t_from:
        ap.error("--to must be after --from")
    span = (a.t_from, a.t_to)
    SPAN_OF[review] = span
    (out / "frames").mkdir(parents=True, exist_ok=True)
    clock0 = time.time()
    lap = {}
    if a.area:
        area, how = tuple(int(v) for v in a.area.split(",")), "--area"
    else:
        area, how = find_area(review)
    if a.words:
        (out / "words.json").write_text(json.dumps(on_span(json.loads(Path(a.words).read_text(encoding="utf-8")),
                                                           span), indent=0), encoding="utf-8")
        mark_words(review, out)
    fps = round(eval(subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                                     "stream=r_frame_rate", "-of", "csv=p=0", str(final)],
                                    capture_output=True, text=True, check=True).stdout.strip()))
    FPS_OF[final] = fps
    lap["area_s"] = round(time.time() - clock0, 1)
    ws = words(review, out)
    pj = out / "player.json"
    old = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else None
    if (old and old.get("area", list(AREA)) == list(area)   # read again for another area (Fable, R108)
            and old.get("span", [0.0, None]) == list(span)      # or span
            and old.get("player", "vlc") == a.player):          # or player
        read = [tuple(x) for x in old["read"]]
    else:
        with tempfile.TemporaryDirectory(prefix="review_frames_") as tmp:
            t_ = time.time()
            read = player(review, Path(tmp), area)
            lap["player_s"] = round(time.time() - t_, 1)
    times = clean(read)
    st = stops(times)
    pj.write_text(json.dumps({"step_s": STEP_S, "player": a.player, "area": list(area), "area_how": how,
                              "span": list(span), "stops": st,
                              "read": read, "times": times}), encoding="utf-8")
    hide = hidden(area)
    es = entries(ws, st)
    def one(i, e):
        t = anchor(e, st)
        r = reading(times, t)
        text = " ".join(w["w"] for w in e["words"])
        row = {"n": i, "review": [e["words"][0]["t0"], e["words"][-1]["t1"]], "at": round(t, 2),
               "state": "stopped" if e["stop"] is not None else "playing", "player": r, "text": text}
        if span != (0.0, None):
            row["recording"] = [round(span[0] + e["words"][0]["t0"], 2), round(span[0] + e["words"][-1]["t1"], 2)]
        if r is not None:
            view = his_view(review, t, area)
            f, fa, fz, score = match(final, view, r, fps, hide)
            if score > NO_MATCH:                          # a misread the readings either side shared: a digit swap
                alt = min((match(final, view, q, fps, hide) + (q,) for q in misreads(r)), key=lambda m: m[3],
                          default=None)
                if alt and alt[3] <= NO_MATCH:
                    f, fa, fz, score, r = alt
                    row.update(player=r, misread=True)
            row.update(frame=f, final=round(f / fps, 3), span=[fa, fz], score=score)
            if score <= NO_MATCH:
                t, view = most_ink(review, final, e, st, t, f, area, hide)
                row["at"] = t
                fr = raw(final, (f - 0.5) / fps, 1, "null")[0]
                row["differs"] = differs(view, fr, hide)
            img = Image.fromarray(view)
            dr = ImageDraw.Draw(img)
            for b in row.get("differs", []):
                dr.rectangle(b, outline=(230, 20, 20), width=4)
            name = f"{i:02d}_{mmss(row['final']).replace(':', '')}.png"
            img.save(out / "frames" / name)
            row["still"] = f"frames/{name}"
        return row
    rows = []
    from concurrent.futures import ThreadPoolExecutor
    with tempfile.TemporaryDirectory(prefix="review_frames_v_") as vtmp:
        if span != (0.0, None):                       # a long recording: his screens from one pass, not a seek each
            t_ = time.time()
            want = wanted(es, st, times)
            prefetch(review, want, area, vtmp)
            lap["prefetch_s"], lap["prefetched"] = round(time.time() - t_, 1), len(want)
        t_ = time.time()
        with ThreadPoolExecutor(ENTRY_WORKERS) as ex:      # each entry's seeks are its own ffmpeg runs: side by side
            for row in ex.map(lambda ie: one(*ie), enumerate(es, 1)):
                rows.append(row)
                r = row["player"]
                print(f"{row['n']:3d} {row['state']:8s} player {mmss(r) if r is not None else '--:--'} "
                      f"final {timecode(row['frame'], fps) if 'frame' in row else '-':12s} {row['text'][:70]}",
                      flush=True)
    (out / "review_frames.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
    def fin(r):
        if "frame" not in r:
            return "player not read"
        a, z = r["span"]
        if z - a < 2:
            return f"{mmss(r['final'])} ({timecode(r['frame'], fps)})"
        return f"{mmss(a / fps)} ({timecode(a, fps)} to {timecode(z, fps)}, a still screen)"
    rec = lambda r, i: hms(r["recording"][i]) if "recording" in r else mmss(r["review"][i])   # where he said it
    md = [f"# David's review, frame by frame\n",
          f"Recording: `{review}`" + (f", read from {hms(span[0])} to {hms(span[1]) if span[1] else 'its end'}"
                                       if span != (0.0, None) else "") + f"  \nFinal: `{final}`  \n"
          f"Player's picture: {','.join(map(str, area))} ({how})\n",
          "Final times are on the full video: the frames of the final most like his screen, within two seconds of "
          "the player's time (MM:SS, then HH:MM:SS:FF; a still screen is a span of identical frames). Recording "
          "times are where he says it. Red boxes: where his screen differs from the final (his pen, his pointer, the "
          "player's own text), in the final's px.\n",
          "| # | Final | | Recording | His first words |", "|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['n']} | {fin(r)} | {r['state']} | {rec(r, 0)} | {r['text'][:60]} |")
    for r in rows:
        md += ["", f"## {r['n']}. Final {fin(r)}, {r['state']}; recording {rec(r, 0)} to {rec(r, 1)}", ""]
        if r.get("still"):
            md += [f"![{r['n']}]({r['still']})", ""]
        md.append(f"> {r['text']}")
        if "score" in r and r["score"] > NO_MATCH:
            md += ["", f"No frame of the final matched his screen (difference {r['score']}): the player moved or "
                       "was covered."]
        elif r.get("differs"):
            md += ["", "Differs from the final: " + ", ".join(str(b) for b in r["differs"])]
    (out / "REVIEW_FRAMES.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    lap["entries_s"] = round(time.time() - t_, 1)
    lap["total_s"] = round(time.time() - clock0, 1)
    (out / "run_timing.json").write_text(json.dumps(lap), encoding="utf-8")
    print(f"{out / 'REVIEW_FRAMES.md'}: {len(rows)} entries, {len(st)} stops; {lap}")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    main()
