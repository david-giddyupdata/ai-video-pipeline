"""R625's proposal C10 (accepted by David 2026-11-18; "a held shot is the camera's still framing", his question
answered in research/reviews/tj2_david_20261118/REVIEW.md): a held shot's edges carry no cut text or stray border
(VIDEO_RULES K18). Run by the line check with the other measured checks (pipeline.edit.checks.run_edit, group C625),
and on its own with

    python -m pipeline.edit.checks runs/<run_id> --only=edge_cut

  edge_cut  C10, R625  at each held shot (the camera's view still for HOLD_MIN_S or more), on the recording's frame
                       at the hold's middle (and its quarters, on a hold over QUARTERS_FROM_S), the view's inner edges
                       (an edge the view shares with the recording is the screen's own, not judged):
                       (a) a sliver of text: a word (OCR, named_area's cache) an edge runs through with only a fragment
                       of it on screen: at most SLIVER_CHARS letters' width across a side edge, at most SLIVER_HEIGHT
                       of its height across the top or bottom (04-B r3: the last "n" of "New Table Extension" at the
                       left edge);
                       (b) a fragment: ink the OCR has no word for, on the edge's last visible column (row) and
                       running on past it, no deeper than SLIVER_DEPTH_PX (side) or SLIVER_TOPBOT_PX (top, bottom)
                       and FRAG_MIN_PX to FRAG_MAX_PX along the edge (04-B r5 and r7 01:52 to 02:30: 2 px of the
                       canvas prompt's blue icon at the Union shot's right edge, 8 recording px along it);
                       (c) margin debris: ink between a window's side (a line SIDE_MIN_PX long, within MARGIN_PX of a
                       side edge) and the edge, cut by the window rather than the edge (04-B r4: half an "e" of the
                       prompt between the Union window's side at 1178 and the edge at 1188.3);
                       (d) listed only: a word cut with more than a fragment on screen (a title or a row running on
                       past the frame) and a line along an edge in its outer EDGE_STRIP_PX that the band inside
                       doesn't carry and that isn't a framed whole's own side (R125's own-size framing ends there).
                       A finding names the px the shot's box would move to clear it.
                       Stops only with AIDV_C10_STOP=1 (C10_STOP_ENV) and AIDV_M07_CHECKS=1, on a side edge's sliver,
                       fragment or margin debris in a shot held STOP_HOLD_S or more, in a video David has not passed,
                       unless a step playing during the hold has `"lint": {"C10": "<why>"}` ("C10 waived"). Else it is
                       "C10 listed": the top and bottom edges (a list's or table's shot ends on a row wherever it
                       ends), cut words, lines. Why listed by default: on modules 04 and 05's seven videos the stop
                       would fire 66 times, 11 of them on 05-B, which David passed having seen them, and none of the
                       other 55 was in his 2026-11-18 notes except 04-B's tick (the switch is his call). Margin debris
                       adds none on the seven. R108 review B3 (Fable, 18:51) read the 55: 2 are OCR noise (no ink in
                       the visible columns), about 8 a hex map's own cell borders, about 10 a pill shelf running on, and
                       a box N px narrower moves nothing on a view pinned to the screen's edge: X05 had turned the stop
                       on by default at 18:30 and put it back behind the switch at 19:00.

Listed findings carry " listed" (or " waived") in their rule: the line check makes no marker of them (checks/report.md
shows them). A check that raises gives "<rule> not run", which the line check stops on.
Calibration and the counts on module 04 and 05's seven videos: research/tj2_04_fix/X05/CAPTIONS.md (item 3).
"""
import math
import os
from pathlib import Path

import numpy as np

from pipeline.edit.checks import finding, passed_video, tc

NAMES = ("edge_cut",)

HOLD_MIN_S = 1.0            # a held shot: the camera's view still this long (a viewer reads its edges; a move's
                            # in-between frames are not a framing)
QUARTERS_FROM_S = 6.0       # a hold this long is read at its quarters too (the screen changes under a long hold:
                            # 04-B's Union shot held 38 s while the window filled)
EDGE_OWN_PX = 1.0           # a view edge within this of the recording's own edge (recording px) is the screen's edge
CUT_IN_PX = 3.0             # cut text: at least this much of the word on screen (output px) ...
CUT_OUT_PX = 2.0            # ... and this much of it past the edge (output px; OCR boxes hug the glyphs, so 2 px off
                            # is a letter's edge cut: 04-B r3's "n" showed 18 px of the word's 130)
CUT_MIN_CHARS = 2           # a word of fewer letters and digits is an icon or a rule misread by the OCR
SLIVER_CHARS = 1.5          # a sliver across a side edge: at most this many letters' width on screen (the word's
                            # width over its length; 04-B r3's "n" of "Extension": 1.4)
SLIVER_HEIGHT = 0.5         # a sliver across the top or bottom: at most this share of the word's height on screen
                            # (the tops or feet of a row's letters; more than half a line reads, cut or not)
EDGE_STRIP_PX = 4.0         # a stray border: in the outer this many output px of an edge (04-B r5's tick: 2 px) ...
BORDER_REF_PX = (6.0, 18.0)  # ... and not in the band this far inside the edge (output px), where the page is read
BORDER_INK = 60             # a pixel differing from the band's page by this much (0-255, any channel) is ink: a blue
                            # border on white differs by 140, Tableau's grey pane lines by 10 to 45
BORDER_MIN_PX = 40.0        # a line: ink along the edge for at least this long (output px); a cut letter is 15 to
                            # 30 px tall at the zooms used, a grid line crossing the edge 1 to 3 px
BORDER_SHARE = 0.85         # and ink in this share of the run's positions (a dashed or anti-aliased line holds)
OWN_SIDE_PX = 1.0           # a line this close inside a framed whole's side (recording px) is the subject's own border
FRAG_INK = 80               # a fragment's ink: this far from the page (0-255, any channel); a dialog's drop shadow
                            # reaches 63 on white (04-B's Union window), text 130 or more, the blue icon 220
FRAG_PAGE_PX = 24.0         # the page at each position: the median of this much inside the edge (output px)
FRAG_OUT_PX = 4.0           # a fragment runs on past the edge within this (output px): it is cut, not just near
FRAG_GAP_PX = 5.0           # ink this close (output px) is one thing: a word's letters (2 to 3 px apart at 2x)
FRAG_MIN_PX = 4.0           # along the edge at least this long (output px): less is a crossing line or a speck
FRAG_MAX_PX = 48.0          # and at most this long (output px): a letter is 15 to 30 px tall at the zooms used and
                            # 04-B's tick 16; longer is a pane or a map's fill running on (05-A 06:38: 104 px)
SLIVER_DEPTH_PX = 24.0      # a fragment at a side edge reaches no further in than this (output px): a letter or two
                            # (04-B r3's "n": 20 px at 1.95x; r4's half "e": 12 px; r5's icon: 2 px)
SLIVER_TOPBOT_PX = 10.0     # at the top or bottom: the tops or feet of a row's letters (04-B's "p" row: 7 px)
MARGIN_PX = 30.0            # margin debris: in the outer this many output px of a side edge (04-B r4: the Union
                            # window's side 10 recording px, 20 output px, inside the shot's right edge) ...
SIDE_INK = 20               # ... past a window's side: a line this far from the page (its grey border: 30 to 80 on
                            # white, 04-B r4) ...
SIDE_MIN_PX = 200.0         # ... running along the edge at least this long (output px): a window's side, not a stroke
STOP_HOLD_S = 2.0           # a side edge's sliver or fragment stops on a hold this long or more (the eye reaches a
                            # shot's edge once its subject is read; on the seven, 11 of 77 were on 1.0 to 1.9 s holds)
LINT_KEY = "C10"            # a step's `lint` key (schemas/steps.schema.json, R453) that waives C10 for its holds
PINNED = ("; if the view is pinned to the screen's edge a narrower box doesn't move it: widen the shot or lint it "
          "(R108 review B3)")   # the view is the house level round the box's centre, clamped to the recording
C10_STOP_ENV = "AIDV_C10_STOP"   # "1" (with AIDV_M07_CHECKS=1) makes C10's slivers and fragments stop (X05, 2026-11-18:
                                 # listed by default, see the docstring)


def holds(plan, min_s=HOLD_MIN_S):
    """The held shots, [(t0, t1, view)]: each stretch of the edit the camera's view stays still for min_s or more
    (between pipeline.edit.checks_r52x.camera_moves), view (x0, y0, x1, y1) in recording px."""
    from pipeline.edit.checks_r52x import _view, camera_moves
    keys = plan.get("camera") or []
    if not keys:
        return []
    W, H = plan["width"], plan["height"]
    end = float(plan.get("duration_s") or max(k["t"] for k in keys))
    moves = camera_moves(keys)
    out, t = [], 0.0
    for m in moves + [{"t0": end, "t1": end}]:
        if m["t0"] - t >= min_s:
            mid = (t + m["t0"]) / 2
            out.append((t, m["t0"], _view(keys, mid, W, H)))
        t = max(t, m["t1"])
    return out


def _inner(v, Wr, Hr):
    """The edges of view v (recording px) that lie inside the recording: [(name, coordinate)]."""
    out = []
    if v[0] > EDGE_OWN_PX:
        out.append(("left", v[0]))
    if v[2] < Wr - EDGE_OWN_PX:
        out.append(("right", v[2]))
    if v[1] > EDGE_OWN_PX:
        out.append(("top", v[1]))
    if v[3] < Hr - EDGE_OWN_PX:
        out.append(("bottom", v[3]))
    return out


def cut_words(words, v, s, Wr, Hr):
    """The words an inner edge of view v cuts: [(edge, text, box, on screen px, inside, outside, sliver)].
    words: [(text, x, y, w, h)] in recording px; s: the camera's zoom (output px per recording px). A word is cut
    where the edge runs through it with CUT_IN_PX of it inside and CUT_OUT_PX outside (output px) and its other axis
    inside the view; inside and outside are in recording px (the box that much narrower, or that much wider, on that
    side clears it); sliver: only a fragment of it is on screen (SLIVER_CHARS, SLIVER_HEIGHT)."""
    out = []
    for text, x, y, w, h in words:
        n = sum(c.isalnum() for c in str(text))
        if n < CUT_MIN_CHARS:
            continue
        x0, y0, x1, y1 = float(x), float(y), float(x) + float(w), float(y) + float(h)
        for edge, e in _inner(v, Wr, Hr):
            if edge in ("left", "right"):
                if not (x0 < e < x1) or y1 <= v[1] or y0 >= v[3]:
                    continue
                inside, outside = (x1 - e, e - x0) if edge == "left" else (e - x0, x1 - e)
                sliver = inside <= SLIVER_CHARS * (x1 - x0) / max(1, len(str(text)))
            else:
                if not (y0 < e < y1) or x1 <= v[0] or x0 >= v[2]:
                    continue
                inside, outside = (y1 - e, e - y0) if edge == "top" else (e - y0, y1 - e)
                sliver = inside <= SLIVER_HEIGHT * (y1 - y0)
            if inside * s >= CUT_IN_PX and outside * s >= CUT_OUT_PX:
                out.append((edge, str(text), (x0, y0, x1, y1), round(inside * s), inside, outside, sliver))
    return out


def stray_borders(img, v, s, words=()):
    """The lines along the inner edges of view v on the recording's frame img (an RGB or grey array, full size):
    [(edge, (from, to) along the edge, at (the line's place across the edge), its length on screen px, the strip's
    depth on screen px)], recording px. A line is a run of ink in the edge's outer EDGE_STRIP_PX (output px) at least
    BORDER_MIN_PX long, the page read in the band BORDER_REF_PX inside (its median across the band, each position
    along the edge), with that band clear of ink at the same positions (else it is a pane or a picture running on past
    the edge, not a line along it). Positions a word's OCR box crosses (words: [(text, x, y, w, h)], recording px)
    are text, not a border: left out."""
    a = np.asarray(img, dtype=np.float32)
    if a.ndim == 2:
        a = a[:, :, None]
    Hr, Wr = a.shape[:2]
    strip = max(1, int(math.ceil(EDGE_STRIP_PX / s)))
    r0, r1 = max(strip + 1, int(round(BORDER_REF_PX[0] / s))), max(strip + 2, int(round(BORDER_REF_PX[1] / s)))
    out = []
    for edge, e in _inner(v, Wr, Hr):
        if edge in ("left", "right"):
            lo, hi = int(max(0, math.ceil(v[1]))), int(min(Hr, math.floor(v[3])))
            if edge == "right":
                c1 = int(math.ceil(e))                         # a column partly on screen counts
                c0 = max(0, c1 - strip)
                band, ref = a[lo:hi, c0:c1], a[lo:hi, max(0, c1 - r1):max(0, c1 - r0)]
            else:
                c0 = int(math.floor(e))
                band, ref = a[lo:hi, c0:c0 + strip], a[lo:hi, c0 + r0:c0 + r1]
            axis = 1
        else:
            lo, hi = int(max(0, math.ceil(v[0]))), int(min(Wr, math.floor(v[2])))
            if edge == "bottom":
                r_ = int(math.ceil(e))
                c0 = max(0, r_ - strip)
                band, ref = a[c0:r_, lo:hi], a[max(0, r_ - r1):max(0, r_ - r0), lo:hi]
            else:
                c0 = int(math.floor(e))
                band, ref = a[c0:c0 + strip, lo:hi], a[c0 + r0:c0 + r1, lo:hi]
            axis = 0
        if band.size == 0 or ref.size == 0 or hi - lo < 2:
            continue
        page = np.median(ref, axis=axis, keepdims=True)                      # the page at each position
        inked = np.abs(band - page).max(axis=2) > BORDER_INK                  # (positions, strip) or (strip, positions)
        if axis == 0:
            inked = inked.T                                                   # (positions, strip) both ways
        ref_ink = (np.abs(ref - page).max(axis=2) > BORDER_INK).mean(axis=axis) > 0.5   # the band inside, mostly ink
        text = np.zeros(len(ref_ink), bool)
        for _, x, y, w, h in words:                                           # text at the edge is cut_words' job
            a0, a1, b0, b1 = (float(x), float(x) + float(w), float(y), float(y) + float(h))
            if axis == 1 and a0 < e + strip and a1 > e - strip:
                text[max(0, int(b0) - lo):max(0, int(math.ceil(b1)) - lo)] = True
            elif axis == 0 and b0 < e + strip and b1 > e - strip:
                text[max(0, int(a0) - lo):max(0, int(math.ceil(a1)) - lo)] = True
        for k in range(inked.shape[1]):                                       # each column (row) of the strip: two
            best = _run(inked[:, k] & ~ref_ink & ~text, s)                    # lines a px apart are two lines
            if best:
                out.append((edge, (lo + best[0], lo + best[1]), c0 + k, round((best[1] - best[0]) * s),
                            round(strip * s)))
    return out


def _run(line, s):
    """The longest run of `line` (a bool array along an edge) BORDER_MIN_PX long on screen at zoom s, gaps of 2 output
    px bridged, inked at BORDER_SHARE of its positions: (from, to) indexes, or None."""
    best, i, n = None, 0, len(line)
    while i < n:
        if not line[i]:
            i += 1
            continue
        j, hits, gap = i, 0, 0
        while j < n and gap <= max(1, int(2 / s)):
            if line[j]:
                hits, gap = hits + 1, 0
            else:
                gap += 1
            j += 1
        j -= gap
        if (j - i) * s >= BORDER_MIN_PX and hits >= BORDER_SHARE * (j - i) and (best is None
                                                                               or j - i > best[1] - best[0]):
            best = (i, j)
        i = j + 1
    return best


def _edge_strip(a, edge, e, lo, hi, n_in, n_out):
    """The frame a's pixels at an edge as (positions along the edge, distance from it): columns (rows) 0 .. n_in - 1
    inside the view, from the last one at least half on screen inward, and n_out outside it, from the first one at
    most half on screen outward (each None past the recording). Returns (inside, outside) float arrays (n, d, C)."""
    Hr, Wr = a.shape[:2]
    if edge == "right":
        last = int(math.floor(e - 0.5))
        ins = [a[lo:hi, x] if 0 <= x < Wr else None for x in range(last, last - n_in, -1)]
        out = [a[lo:hi, x] if 0 <= x < Wr else None for x in range(last + 1, last + 1 + n_out)]
    elif edge == "left":
        first = int(math.floor(e + 0.5))
        ins = [a[lo:hi, x] if 0 <= x < Wr else None for x in range(first, first + n_in)]
        out = [a[lo:hi, x] if 0 <= x < Wr else None for x in range(first - 1, first - 1 - n_out, -1)]
    elif edge == "bottom":
        last = int(math.floor(e - 0.5))
        ins = [a[y, lo:hi] if 0 <= y < Hr else None for y in range(last, last - n_in, -1)]
        out = [a[y, lo:hi] if 0 <= y < Hr else None for y in range(last + 1, last + 1 + n_out)]
    else:
        first = int(math.floor(e + 0.5))
        ins = [a[y, lo:hi] if 0 <= y < Hr else None for y in range(first, first + n_in)]
        out = [a[y, lo:hi] if 0 <= y < Hr else None for y in range(first - 1, first - 1 - n_out, -1)]
    if any(x is None for x in ins) or not out or any(x is None for x in out):
        return None, None
    return np.stack(ins, axis=1), np.stack(out, axis=1)


def fragments(img, v, s, words=()):
    """The fragments the inner edges of view v cut on the recording's frame img (an RGB or grey array, full size):
    [(edge, (from, to) along the edge, recording px, its depth on screen px, its length along the edge on screen px)].
    A fragment is ink (FRAG_INK from the page: at each position, the median of the band FRAG_PAGE_PX inside the edge
    over FRAG_PAGE_PX along it) on the edge's last visible column (row) that runs on past it (in the FRAG_OUT_PX
    beyond), and reaches no further in than SLIVER_DEPTH_PX (side edges) or SLIVER_TOPBOT_PX (top, bottom) on screen,
    ink a FRAG_GAP_PX gap apart counted as one thing (a word's letters), FRAG_MIN_PX to FRAG_MAX_PX long along the
    edge (04-B r5 and r7: 2 px of the canvas prompt's blue icon at the Union shot's right edge). Positions an OCR word
    crosses the edge at are left to cut_words (words: [(text, x, y, w, h)], recording px)."""
    a = np.asarray(img, dtype=np.float32)
    if a.ndim == 2:
        a = a[:, :, None]
    Hr, Wr = a.shape[:2]
    gap = max(1, int(round(FRAG_GAP_PX / s)))
    n_out = max(1, int(math.ceil(FRAG_OUT_PX / s)))
    out = []
    for edge, e in _inner(v, Wr, Hr):
        side = edge in ("left", "right")
        lim = (SLIVER_DEPTH_PX if side else SLIVER_TOPBOT_PX) / s           # the deepest a fragment reaches (rec px)
        n_in = int(math.ceil(max(FRAG_PAGE_PX / s, lim + gap + 2)))
        lo, hi = ((int(max(0, math.ceil(v[1]))), int(min(Hr, math.floor(v[3])))) if side else
                  (int(max(0, math.ceil(v[0]))), int(min(Wr, math.floor(v[2])))))
        if hi - lo < 2:
            continue
        ins, outs = _edge_strip(a, edge, e, lo, hi, n_in, n_out)
        if ins is None:
            continue
        page = _page(ins, s)
        ink_in = np.abs(ins - page).max(axis=2) > FRAG_INK                    # (positions, depth)
        ink_out = (np.abs(outs - page).max(axis=2) > FRAG_INK).any(axis=1)
        cut = ink_in[:, 0] & ink_out
        for _, x, y, w, h in words:                                           # an OCR word at the edge: cut_words'
            a0, a1, b0, b1 = float(x), float(x) + float(w), float(y), float(y) + float(h)
            if side and a0 < e < a1:
                cut[max(0, int(b0) - lo):max(0, int(math.ceil(b1)) - lo)] = False
            elif not side and b0 < e < b1:
                cut[max(0, int(a0) - lo):max(0, int(math.ceil(a1)) - lo)] = False
        if not cut.any():
            continue
        depth = np.zeros(len(cut), int)                                     # how far in each cut position's ink
        for p in np.flatnonzero(cut):                                         # runs, gaps of `gap` bridged
            d, miss, row = 0, 0, ink_in[p]
            for k in range(len(row)):
                if row[k]:
                    d, miss = k + 1, 0
                else:
                    miss += 1
                    if miss > gap:
                        break
            depth[p] = d
        i, n = 0, len(cut)
        while i < n:                                                          # runs along the edge, 1 px bridged
            if not cut[i]:
                i += 1
                continue
            j = i
            while j + 1 < n and (cut[j + 1] or (j + 2 < n and cut[j + 2])):
                j += 1 if cut[j + 1] else 2
            d = int(depth[i:j + 1].max())
            if FRAG_MIN_PX <= (j + 1 - i) * s <= FRAG_MAX_PX and d <= lim:
                out.append((edge, (lo + i, lo + j + 1), round(d * s), round((j + 1 - i) * s)))
            i = j + 1
    return out


def _page(ins, s):
    """The page at each position along an edge (ins: the band inside it, (positions, depth, C)): the median of the
    band over FRAG_PAGE_PX of neighbouring positions too (a line across the edge, 04-B r5's title rule, or a block
    filling most of one position's band is not the page). Returns (positions, 1, C)."""
    k = max(1, int(round(FRAG_PAGE_PX / s / 2)))
    C = ins.shape[2]
    return np.stack([np.median(ins[max(0, p - k):p + k + 1].reshape(-1, C), axis=0)
                     for p in range(ins.shape[0])])[:, None, :]


def _runs(on, bridge):
    """The runs of True in `on` (a bool array along an edge), gaps of up to `bridge` positions joined: [(i, j)], j
    exclusive."""
    out, i, n = [], 0, len(on)
    while i < n:
        if not on[i]:
            i += 1
            continue
        j, miss = i, 0
        while j + 1 < n and miss <= bridge:
            j += 1
            miss = 0 if on[j] else miss + 1
        j -= miss                                     # back to the last True
        out.append((i, j + 1))
        i = j + 1
    return out


def margin_debris(img, v, s, words=()):
    """Debris in a side edge's margin (C10, R625): ink between a framed window's side and the shot's side edge, cut by
    the window rather than the edge (04-B r4 01:52: half an "e" of the canvas's prompt, recording px 1180 to 1183,
    between the Union window's right side at 1178 and the edge at 1188.3). A window's side is a line (SIDE_INK from
    the page) running SIDE_MIN_PX along the edge, 2 or more columns and under MARGIN_PX (output px) inside it, the
    nearest to the edge; debris is ink (FRAG_INK) between it and the edge, FRAG_MIN_PX to FRAG_MAX_PX along it, that
    doesn't run on past the edge (that is a fragment's). Returns [(edge, (from, to) along it, the side's column, its
    length on screen px)], recording px."""
    a = np.asarray(img, dtype=np.float32)
    if a.ndim == 2:
        a = a[:, :, None]
    Hr, Wr = a.shape[:2]
    gap = max(1, int(round(FRAG_GAP_PX / s)))
    n_m = int(math.ceil(MARGIN_PX / s))
    n_out = max(1, int(math.ceil(FRAG_OUT_PX / s)))
    out = []
    for edge, e in _inner(v, Wr, Hr):
        if edge not in ("left", "right"):
            continue
        lo, hi = int(max(0, math.ceil(v[1]))), int(min(Hr, math.floor(v[3])))
        if hi - lo < 2:
            continue
        ins, outs = _edge_strip(a, edge, e, lo, hi, int(math.ceil(max(FRAG_PAGE_PX / s, n_m + 2))), n_out)
        if ins is None:
            continue
        page = _page(ins, s)
        diff = np.abs(ins - page).max(axis=2)                                   # (positions, depth)
        def line(d):                                                          # column d's longest line along the
            long_ = [r for r in _runs(diff[:, d] > SIDE_INK, gap) if (r[1] - r[0]) * s >= SIDE_MIN_PX]   # edge
            return max(long_, key=lambda r: r[1] - r[0]) if long_ else None
        top = min(n_m, diff.shape[1])
        d = next((d for d in range(2, top) if line(d)), None)                 # the line nearest the edge, then on
        if d is None:                                                         # in through its drop shadow to the
            continue                                                          # window's own side (04-B r4: the
        while d + 1 < top and (line(d + 1) or (d + 2 < top and line(d + 2))):   # shadow 1180 to 1183, the side
            d += 1 if line(d + 1) else 2                                      # 1178, a column apart)
        r0, r1 = line(d)
        ink = diff[r0:r1, :d] > FRAG_INK                                      # between the side and the edge
        past = (np.abs(outs[r0:r1] - page[r0:r1]).max(axis=2) > FRAG_INK).any(axis=1)
        rows = ink.any(axis=1) & ~(ink[:, 0] & past)                          # what the edge cuts: fragments'
        for _, x, y, w, h in words:                                           # a word the edge cuts: cut_words'
            if float(x) < e < float(x) + float(w):
                rows[max(0, int(y) - lo - r0):max(0, int(math.ceil(float(y) + float(h))) - lo - r0)] = False
        col = (int(math.floor(e - 0.5)) - d) if edge == "right" else (int(math.floor(e + 0.5)) + d)
        for i, j in _runs(rows, 1):
            if FRAG_MIN_PX <= (j - i) * s <= FRAG_MAX_PX:
                out.append((edge, (lo + r0 + i, lo + r0 + j), col, round((j - i) * s)))
    return out


def _edge_at(v, edge):
    return v[0] if edge == "left" else v[2] if edge == "right" else v[1] if edge == "top" else v[3]


def own_side(edge, at, span, boxes):
    """True when the line at `at` (recording px across the edge), spanning `span` along it, is the side of a framed
    box (boxes: [[x0, y0, x1, y1]], the steps' wholes during the hold): within OWN_SIDE_PX inside that side, the box
    reaching along the line. A dialog framed to its own size has its border on the frame's edge (04-B r3, R125)."""
    for b in boxes:
        if edge in ("left", "right"):
            side = b[0] if edge == "left" else b[2]
            along = min(span[1], b[3]) - max(span[0], b[1]) > 0
        else:
            side = b[1] if edge == "top" else b[3]
            along = min(span[1], b[2]) - max(span[0], b[0]) > 0
        inside = (at - side) if edge in ("left", "top") else (side - at)
        if along and -0.5 <= inside <= OWN_SIDE_PX + 1:
            return True
    return False


def check_edge_cut(run_dir, plan, by_id=None, out_dir=None, words_at=None, frame_at=None, approved=None,
                   switch=None):
    """C10 (R625): every held shot's inner edges, for slivers of cut text, other cut words (listed) and stray borders
    (see the module's docstring). One finding a hold, edge and kind, at the first sample that shows it.
    words_at(src s) -> [(text, x, y, w, h)] and frame_at(src s) -> the recording's frame (tests; else named_area's
    OCR cache and the recording through ffmpeg, frames cached in out_dir/edge_frames)."""
    from pipeline.edit import named_area as na
    hs, segs = holds(plan), plan.get("segments") or []
    if not hs or not segs:
        return []                                         # no camera, no shot to judge
    W, H = plan["width"], plan["height"]
    samples = []
    for t0, t1, v in hs:
        if not _inner(v, W, H):
            continue                                      # the whole screen: no edge of the view is inside it
        ts = [(t0 + t1) / 2] + ([t0 + (t1 - t0) / 4, t0 + 3 * (t1 - t0) / 4] if t1 - t0 > QUARTERS_FROM_S else [])
        samples.append((t0, t1, v, [(t, na.src_at(segs, t)) for t in ts]))
    if not samples:
        return []
    src = sorted({s for *_, ss in samples for _, s in ss})
    if (words_at is None or frame_at is None) and (run_dir is None or not (Path(run_dir) / "raw.mp4").exists()):
        return [finding("edge_cut", "C10 listed", None, "edge_cut not run: no recording to read (raw.mp4)")]
    if words_at is None:
        cache = na.OcrCache(run_dir, na.cache_dir(run_dir))
        got = cache.words(src)
        words_at = lambda s: got.get(cache.key(s), [])   # noqa: E731
    if frame_at is None:
        from pipeline.edit.checks_r52x import _src_frame
        fdir = Path(out_dir or Path(run_dir) / "checks") / "edge_frames"
        frame_at = lambda s: _src_frame(run_dir, s, plan.get("fps", 30), fdir)   # noqa: E731
    if approved is None:
        approved = passed_video(plan)
    if switch is None:
        from pipeline.edit import m07
        switch = m07.on() and os.environ.get(C10_STOP_ENV, "") == "1"
    lines = [(n["start"], n["start"] + n.get("length", 0), n["step"]) for n in plan.get("narration") or []]
    wholes = plan.get("wholes") or []
    out = []
    for t0, t1, v, ss in samples:
        s_cam = W / max(1e-6, v[2] - v[0])
        boxes = [w["box"] for w in wholes if w.get("box") and w.get("t0", 0) < t1 and t0 < w.get("t1", 1e9)]
        seen = {}
        for t, s in ss:
            ws = words_at(s) or []
            for edge, text, box, on, inside, outside, sliver in cut_words(ws, v, s_cam, W, H):
                kind = "sliver" if sliver else "cut"
                if (edge, "sliver") in seen and kind == "cut":
                    continue
                seen.setdefault((edge, kind), (t, s, f"{'a sliver of' if sliver else 'the word'} \"{text}\" cut by "
                                                     f"the {edge} edge ({on} px of it on screen; the shot's box "
                                                     f"{math.ceil(inside)} px narrower or {math.ceil(outside)} px "
                                                     f"wider on that side clears it, recording px{PINNED})", text, box,
                                                     {"on_px": on}))
            img = frame_at(s)
            if img is None:
                continue
            for edge, span, depth, length in fragments(img, v, s_cam, ws):
                d = depth / s_cam
                e = _edge_at(v, edge)
                box = ((e - d, span[0], e, span[1]) if edge == "right" else (e, span[0], e + d, span[1])
                       if edge == "left" else (span[0], e - d, span[1], e) if edge == "bottom"
                       else (span[0], e, span[1], e + d))
                seen.setdefault((edge, "fragment"), (t, s, f"a fragment cut by the {edge} edge (recording px "
                                                           f"{span[0]} to {span[1]} along it, {depth} px of it on "
                                                           f"screen): the shot's box {math.ceil(d) + 1} px narrower "
                                                           f"on that side clears it, or wider to show it whole{PINNED}",
                                                     None, box, {"on_px": depth}))
            for edge, span, col, length in margin_debris(img, v, s_cam, ws):
                e = _edge_at(v, edge)
                box = (col + 1, span[0], e, span[1]) if edge == "right" else (e, span[0], col, span[1])
                seen.setdefault((edge, "margin"), (t, s, f"debris between a window's side (recording px {col}) and "
                                                         f"the {edge} edge ({span[0]} to {span[1]} along it, {length}"
                                                         f" px long on screen): the shot's box "
                                                         f"{math.ceil(e - col - 1 if edge == 'right' else col - e)} px"
                                                         f" narrower on that side ends it at the window's side{PINNED}",
                                                   None, box, {"on_px": length}))
            for edge, span, at, length, depth in stray_borders(img, v, s_cam, ws):
                if own_side(edge, at, span, boxes):
                    continue
                gap = abs(at - _edge_at(v, edge))
                box = (at, span[0], at + 1, span[1]) if edge in ("left", "right") else (span[0], at, span[1], at + 1)
                seen.setdefault((edge, "border"), (t, s, f"a line along the {edge} edge at recording px {at} "
                                                         f"({span[0]} to {span[1]} along it, {length} px long on "
                                                         f"screen): a border the shot's box cuts; the box "
                                                         f"{math.ceil(gap) + 1} px narrower on that side clears it",
                                                   None, box, {"on_px": length}))
        if not seen:
            continue
        steps = [st for a, b, st in lines if a < t1 and t0 < b]
        lint = lambda st: (((by_id or {}).get(st) or {}).get("lint") or {}).get(LINT_KEY)   # noqa: E731
        waived = next(((st, lint(st)) for st in steps if lint(st)), None)
        for (edge, kind), (t, s, what, text, box, extra) in sorted(seen.items(), key=lambda kv: kv[1][0]):
            head = (f"the shot held {tc(t0)} to {tc(t1)} ({t1 - t0:.1f} s, {s_cam:.2f}x, view "
                    f"{', '.join(str(round(x)) for x in v)}): {what} (C10, R625)")
            if kind == "cut":
                rule, head = "C10 listed", head + " (more than a fragment on screen: listed for the reviewer)"
            elif kind == "border":
                rule, head = "C10 listed", head + " (a line along the edge: listed for the reviewer)"
            elif edge in ("top", "bottom"):
                rule, head = "C10 listed", head + (" (a row cut at the top or bottom: listed for the reviewer; a "
                                                   "list's or table's shot ends on a row wherever it ends)")
            elif t1 - t0 < STOP_HOLD_S:
                rule, head = "C10 listed", head + f" (held under {STOP_HOLD_S:.0f} s: listed for the reviewer)"
            elif waived:
                rule, head = "C10 waived", head + f" (waived by {waived[0]}'s lint: {waived[1]})"
            elif approved:
                rule, head = "C10 listed", head + " (a video David passed: listed)"
            elif not switch:
                rule, head = "C10 listed", head + (f" (listed: C10 stops only with {C10_STOP_ENV}=1 and "
                                                   "AIDV_M07_CHECKS=1)")
            else:
                rule = "C10"
                head += (f", or give {' or '.join(steps[:2]) or 'its step'} `\"lint\": {{\"{LINT_KEY}\": "
                         "\"<why the edge stays>\"}`")
            out.append(finding("edge_cut", rule, t, head, edge=edge, kind=kind, hold=[round(t0, 3), round(t1, 3)],
                               view=[round(x, 1) for x in v], text=text, steps=steps, src_t=round(s, 3),
                               box=[round(float(x), 1) for x in box], hold_s=round(t1 - t0, 2), zoom=round(s_cam, 3),
                               **extra))
    return out


def run(run_dir, plan, by_id, out_dir, want):
    """The checks that `want` (a set of check names) asks for; one that can't run says so in its own section and
    leaves the others to run."""
    jobs = [("edge_cut", "C10", lambda: check_edge_cut(run_dir, plan, by_id, out_dir))]
    found = []
    for name, rule, job in jobs:
        if name not in want:
            continue
        try:
            found += job()
        except Exception as e:                        # noqa: BLE001 (said in the report, the rest still run)
            # "not run", not "listed": the line check stops on it, so a crashed check can't pass
            found.append(finding(name, f"{rule} not run", None, f"{name} not run: {type(e).__name__}: "
                                 f"{str(e)[-200:]}"))
    return found
