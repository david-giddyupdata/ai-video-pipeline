"""Attention marks (SPEC §7.4; STYLE_PROFILE §4 and §8).

draw: drawn in the flow by the cursor, as David draws them live with Epic Pen. The cursor travels to the start point,
      then a rectangle is dragged corner to corner, or an arrow grows from tail to head with the cursor at its tip.
      Starts on the naming word, no fade-in. Like Epic Pen, where he keeps the button down until he has finished
      talking about that area, it holds until the sentence that names it ends (at least hold_s), then fades out.
fade: an edit layer for overview moments; fades in on the naming word, holds, fades out. No cursor gesture.

Boxes come from the run log (text_box events, measured by the runner in the page), or, for browser chrome such as the
address bar and for marks the log lacks, from Windows OCR on the source frame.
"""
import json
import re
import subprocess

from pipeline.config import ROOT, tool
from pipeline.edit.camera import dist

WINOCR = ROOT / "pipeline" / "privacy" / "winocr.ps1"
CLICK_RING_S = 0.65                 # R291: a click's circle shows this long (grows 0.35 s, fades 0.3 s: T8)
DOUBLE_RING_GAP_S = 0.22            # R548: a double-click's second ring starts this much after the first (remotion
                                    # constants.ts RING_DOUBLE_GAP_S)


def ring_s(click):
    """How long a click's drawing shows: one ring, or R548's two for a double-click (click["n"] 2)."""
    return CLICK_RING_S + (DOUBLE_RING_GAP_S if click.get("n") == 2 else 0.0)
R291_SEEN_S = 0.25                  # R291: a mark finished this close before a click's circle reads as drawn with
                                    # it (Redshift round 1, 11:22: 0.08 s apart)


def option_cap(ms, mk, d1, release, base):
    """R630 (Fable F06A M2): an option's longer hold never keeps its mark past the click that closes the list: the
    0.5 s more comes from the timeline holding the click later, or not at all (then the release is the click's, the
    house minimum `base` still kept, and check_mark_timing says it's short)."""
    if not (ms.get("option_hold_min_s") and mk.get("option") and mk.get("t_release") is not None):
        return release
    return max(d1 + base, min(release, mk["t_release"] + ms["release_after_s"]))


def click_hold(ms, mk, base):
    """P6 (R128) and R630: how long a click target's mark is whole before its click. base is the caller's own floor
    (marks.click_hold_min_s, or its default there); a mark on a menu or list option (mk["option"], plan.option_mark)
    holds at least the exercise's marks.option_hold_min_s (1.1 s, 06-A and each new exercise; absent: base, so the
    plans of videos David passed don't change)."""
    opt = ms.get("option_hold_min_s")
    return max(base, float(opt)) if opt and (mk or {}).get("option") else base


def release_time(meta, phrase, occurrence=1, until=None):
    """End (s, from the line's start) of the discussion of the named area: the end of `until` if given, else the end
    of the sentence containing `phrase`."""
    text, pos = meta["display_text"], -1
    for _ in range(occurrence):
        pos = text.find(phrase, pos + 1)
        if pos < 0:
            return None
    if until:
        u = text.find(until, pos)
        return next((w["end"] for w in meta["words"] if u >= 0 and w["char"][0] <= u < w["char"][1]), None)
    words = [w for w in meta["words"] if w["char"][1] > pos]
    for w in words:
        if text[w["char"][1]:w["char"][1] + 1] in ".?!":
            return w["end"]
    return words[-1]["end"] if words else None


def word_time(meta, phrase, occurrence=1):
    """Start (s, from the line's start) of the display word where `phrase` begins, or None."""
    text, pos = meta["display_text"], -1
    for _ in range(occurrence):
        pos = text.find(phrase, pos + 1)
        if pos < 0:
            return None
    return next((w["start"] for w in meta["words"] if w["char"][0] <= pos < w["char"][1]), None)


def ocr_box(run_dir, src_t, match, fps, band=None, whole_line=False, xband=None):
    """Find `match` in the source frame at src_t with Windows OCR; frame px (x0, y0, x1, y1), or None.
    band: (y0, y1) to search within, e.g. the browser chrome above the page. whole_line: the box of the whole text
    line the match is in (R84: a statement framed whole, not cut at a neighbouring word). xband: (x0, x1) the match's
    centre must fall in (more of a thing already found: near it, not elsewhere on the screen)."""
    d = run_dir / "marks_ocr" / f"{int(round(src_t * fps)):06d}"
    d.mkdir(parents=True, exist_ok=True)
    png = d / "frame.png"
    if not png.exists():
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{src_t:.3f}", "-i", str(run_dir / "raw.mp4"),
                        "-frames:v", "1", str(png)], check=True)
    out = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(WINOCR), str(d)],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    want = re.sub(r"\s+", "", match).lower()
    for rec in (json.loads(l) for l in out.splitlines() if l.strip().startswith("{")):
        for line in _rows(rec["lines"]):
            ws = line["words"]
            for i in range(len(ws)):                     # the run of words whose text starts the match in word i
                acc = ""
                for j in range(i, len(ws)):
                    acc += ws[j]["t"].lower()
                    k = acc.find(want)
                    if 0 <= k < len(ws[i]["t"]):
                        sel = ws if whole_line else ws[i:j + 1]
                        box = (min(w["x"] for w in sel), min(w["y"] for w in sel),
                               max(w["x"] + w["w"] for w in sel), max(w["y"] + w["h"] for w in sel))
                        in_y = band is None or band[0] <= box[1] < band[1]
                        in_x = xband is None or xband[0] <= (box[0] + box[2]) / 2 <= xband[1]
                        if in_y and in_x:
                            return box
                        break
                    if len(acc) > len(ws[i]["t"]) + len(want):
                        break
    return None


def whole_tabs(png, boxes, pad):
    """R84: the browser tabs that hold the OCR boxes, whole (icon to close button), as a frame-px box that lay_out's
    rect_pad_px (`pad`) grows back onto the tabs' edges. Read from the frame: the strip's grey, the toolbar below it,
    and the active tab, which shares the toolbar's colour; every tab slot is as wide as the active tab (equal widths
    while the strip isn't full). None when no active tab is found (GOTCHAS: Edge's tab strip)."""
    tab = active_tab(png)
    if tab is None:
        return None
    L, w, y0, yb = tab["left"], tab["width"], tab["top"], tab["bottom"]
    ks = [int((b[0] + b[2]) / 2 - L) // w for b in boxes]
    return (L + min(ks) * w + pad, y0 + pad, L + (max(ks) + 1) * w - 1 - pad, yb - 1 - pad)


def active_tab(image):
    """The active tab in Edge's strip (a frame's PNG path or a PIL image): {left, width, top, bottom} in frame px;
    every tab slot is as wide (equal widths while the strip isn't full), so slot k is left + k * width. None when the
    strip or the tab isn't found (GOTCHAS: Edge's tab strip)."""
    import numpy as np
    from PIL import Image
    im = image if isinstance(image, Image.Image) else Image.open(image)
    a = np.asarray(im.convert("L")).astype(int)
    H, W = a.shape
    strip = float(np.median(a[2]))
    yb = next((y for y in range(8, H // 10) if abs(np.median(a[y]) - strip) > 12 and a[y].std() < 6), None)
    if yb is None:
        return None
    bar, probe = float(np.median(a[yb])), a[max(2, yb // 5)]
    runs, x = [], 0
    while x < W:                                          # the active tab: a run of the toolbar's colour in the strip
        if abs(probe[x] - bar) <= 3:
            x1 = x
            while x1 + 1 < W and abs(probe[x1 + 1] - bar) <= 3:
                x1 += 1
            if x1 - x >= 60:
                runs.append((x, x1))
            x = x1 + 1
        else:
            x += 1
    if not runs:
        return None
    L, R = max(runs, key=lambda r: r[1] - r[0])
    w, cx = R - L + 1, (L + R) // 2
    top = max((y for y in range(0, yb // 5 + 1) if abs(a[y, cx] - bar) > 3), default=None)
    if top is None:                                       # no edge above the tab: not the strip we know
        return None
    return {"left": int(L), "width": int(w), "top": int(top + 1), "bottom": int(yb)}


def _rows(lines):
    """OCR lines, then each row of lines that sit on one text line (a tool row 'Read' + 'CLAUDE.md' comes back as two
    lines), merged left to right, so a match can run across them."""
    out, rows = list(lines), []
    for line in sorted(lines, key=lambda l: (l["words"][0]["y"], l["words"][0]["x"])):
        y, h = line["words"][0]["y"], line["words"][0]["h"]
        row = next((r for r in rows if abs(r["y"] - y) <= max(4, 0.6 * max(h, r["h"]))), None)
        if row:
            row["lines"].append(line)
        else:
            rows.append({"y": y, "h": h, "lines": [line]})
    for r in rows:
        if len(r["lines"]) > 1:
            out.append({"words": [w for l in sorted(r["lines"], key=lambda l: l["words"][0]["x"]) for w in l["words"]]})
    return out


def overlay_box(edge, W, H):
    """Where an overlay card (R77) sits in output px: half the frame less the margins, on its edge, from 40 px down
    to 260 px above the bottom (remotion/src/Overlays.tsx: Card top mode), so the bottom caption row stays free,
    three narrow lines included."""
    w = W / 2 - 60
    x0 = 40 if edge == "left" else W - 40 - w
    return (x0, 40, x0 + w, H - 260)


def _edge(box, dx, dy):
    """How far from the box's centre its edge is along the unit direction (dx, dy)."""
    hw, hh = (box[2] - box[0]) / 2, (box[3] - box[1]) / 2
    return min(hw / abs(dx) if abs(dx) > 1e-6 else 1e9, hh / abs(dy) if abs(dy) > 1e-6 else 1e9)


def arrow_points(box, W, H, ms, frm=None, length=None, direction=None):
    """Head just outside the box on the side facing the frame centre; tail further toward the centre (length: the
    mark's own arrow_len_px, else the house one). frm (R258, an arrow between two things: a field to its well): the
    head faces the frm box instead and the tail sits just outside frm, facing the head; None when the two boxes are
    too close for an arrow to run between them (the tail would not be behind the head). direction (dx, dy): the side
    the arrow comes from instead of the centre's (P3, round 2: the clear side, plan.arrow_side)."""
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    fx, fy = ((frm[0] + frm[2]) / 2, (frm[1] + frm[3]) / 2) if frm else (W / 2, H / 2)
    dx, dy = (fx - cx, fy - cy) if direction is None or frm else direction
    n = max(1e-6, (dx * dx + dy * dy) ** 0.5)
    dx, dy = dx / n, dy / n
    gap = ms["arrow_gap_px"]
    edge = _edge(box, dx, dy)
    head = (cx + dx * (edge + gap), cy + dy * (edge + gap))
    if frm:
        back = _edge(frm, dx, dy) + gap
        tail = (fx - dx * back, fy - dy * back)
        if (tail[0] - head[0]) * dx + (tail[1] - head[1]) * dy < ms.get("head_px", 22):
            return None
        return tail, head
    ln = length or ms["arrow_len_px"]
    tail = (head[0] + dx * ln, head[1] + dy * ln)
    return tail, head


CURVE_BEND = 0.22                   # a drag's curved arrow (DAVID_NOTES 2026-11-07 s5, 03-C 01:51): how far its middle
                                    # bows off the straight line, a share of the tail-to-head length
CURVE_DRAW_S = 0.7                  # its drawing, tail to tip along the curve
CURVE_MIN_DRAW_S = 0.35             # squeezed to this, at least, when the mark before it is still up
CURVE_LEAD_S = R291_SEEN_S + 0.05   # whole this long before the press (drawn just before the drag starts), so
                                    # it doesn't read as drawn with the press's click circle (R291)
DRAG_ARROW_HOLD_S = 0.2             # a drag's arrow (curved or at the drop) whole at least this long before it fades,
                                    # even past the drop: the house's value since DAVID_NOTES 2026-11-07 s5. B9 (R625):
                                    # an exercise's marks.drag_arrow_hold_s sets its own (0.6 meets P6's click target
                                    # minimum; checks_b625's drag_arrow measures it)


def curve_ctrl(tail, head, bend=CURVE_BEND):
    """A curved arrow's quadratic control point: the straight line's middle moved square to it by twice `bend` of its
    length (so the curve's own middle bows out by `bend`). Positive bows up the frame (toward smaller y; a vertical
    line, toward smaller x), negative down: a drag's arc reads as thrown over, not dragged under."""
    dx, dy = head[0] - tail[0], head[1] - tail[1]
    n = max(1e-6, (dx * dx + dy * dy) ** 0.5)
    px, py = -dy / n, dx / n                              # square to the line
    if py > 1e-9 or (abs(py) <= 1e-9 and px > 0):         # point it up the frame (then left) for a positive bend
        px, py = -px, -py
    k = 2 * bend * n
    return ((tail[0] + head[0]) / 2 + px * k, (tail[1] + head[1]) / 2 + py * k)


def curve_points(tail, ctrl, head, n=16):
    """Points along the quadratic, tail to head: its drawn extent (a caption's keep-out, a check's box)."""
    out = []
    for i in range(n + 1):
        u = i / n
        a, b, c = (1 - u) ** 2, 2 * u * (1 - u), u * u
        out.append((a * tail[0] + b * ctrl[0] + c * head[0], a * tail[1] + b * ctrl[1] + c * head[1]))
    return out


def drag_curve_times(press, drop, prev_fade0, ms):
    """A drag's curved arrow (on_drag): drawn by itself (no pointer gesture: the pointer is on its way to the press)
    so it is whole CURVE_LEAD_S before the press, held through the carry, and gone as the drop lands (its fade ends
    on the drop, or drag_arrow_hold_s after it is whole if that is later: with 0.6 s a short carry's arrow fades after
    the drop, R108 review B2b; plan.cut_drag_arrows ends it at a cut). One mark at a time (R51): it starts no earlier
    than the mark before it fades, its drawing squeezed to CURVE_MIN_DRAW_S at least. Returns (draw0, draw1, fade0, fade1, warning or None)."""
    d1 = press - CURVE_LEAD_S
    d0 = d1 - ms.get("curve_draw_s", CURVE_DRAW_S)
    warn = None
    if prev_fade0 is not None and d0 < prev_fade0:
        d0 = prev_fade0
        if d1 - d0 < CURVE_MIN_DRAW_S:
            d1 = d0 + CURVE_MIN_DRAW_S
            warn = (f"the drag's curved arrow is whole {d1 - press:.2f}s after the press (the mark before it holds to "
                    f"{prev_fade0:.2f}s): release that one earlier")
    fade_s = ms["fade_s"]
    f0 = max(d1 + ms.get("drag_arrow_hold_s", DRAG_ARROW_HOLD_S), drop - fade_s)
    return d0, d1, f0, f0 + fade_s, warn


def drop_arrow_times(press, drop, release, prev_fade0, ms):
    """R607 (David 2026-11-16, 07-A frame 8547; job FC): a drag arrow `at_drop`: an arrow at a drop target is drawn as
    the pointer reaches the target, not after. Drawn by itself (no pointer gesture: the pointer is carrying) during the
    carry, so it is whole as the carry ends (drop), held while the button is held over the target (the dwell, a held
    frame) and gone as the drop lands (its fade ends on the release, or drag_arrow_hold_s after it is whole if that
    is later; plan.cut_drag_arrows ends it at a cut). One mark at a time (R51), as drag_curve_times.
    Returns (draw0, draw1, fade0, fade1, warning or None)."""
    d1 = drop
    d0 = max(press, d1 - ms.get("curve_draw_s", CURVE_DRAW_S))
    warn = None
    if prev_fade0 is not None and d0 < prev_fade0:
        d0 = prev_fade0
        if d1 - d0 < CURVE_MIN_DRAW_S:
            d1 = d0 + CURVE_MIN_DRAW_S
            warn = (f"the drop target's arrow is whole {d1 - drop:.2f}s after the pointer arrives (the mark before it "
                    f"holds to {prev_fade0:.2f}s): release that one earlier")
    fade_s = ms["fade_s"]
    f0 = max(d1 + ms.get("drag_arrow_hold_s", DRAG_ARROW_HOLD_S), release - fade_s)
    return d0, d1, f0, f0 + fade_s, warn


def overview_path(mk, ms, W, H):
    """An overview arrow's travel (R48, R63): it grows in on its first stop, then moves to each next stop so it arrives
    as that stop is named, and rests there. It rests only on stops named while it is up: a stop named after the arrow's
    release is where it heads as it fades, still moving when it is gone (David's edit of the test arrow).
    mk: {t_name, t_release, box, stops: [{t_name, box}]}. Returns (keys [{t, from, to}], draw0, draw1, fade0)."""
    pt = lambda p: {"x": round(p[0], 1), "y": round(p[1], 1)}
    tail, head = arrow_points(mk["box"], W, H, ms)
    d0 = mk["t_name"] + ms["after_name_s"]
    d1 = d0 + ms["fade_in_s"]
    named = [s for s in mk.get("stops", [])]
    last_named = max([d1] + [s["t_name"] for s in named])
    release = max(d1 + ms["hold_s"], (mk.get("t_release") or 0) + ms["release_after_s"])
    keys = [{"t": round(d0, 4), "from": pt(tail), "to": pt(head)}]
    for s in named:
        a, b = arrow_points(s["box"], W, H, ms)
        here = keys[-1]
        if s["t_name"] >= release:                      # named too late to rest on: leave toward it through the fade,
            go = max(here["t"] + ms["min_hold_s"], release - ms["overview_exit_s"])   # after resting where it is
            release = max(release, go + ms["fade_s"])
            keys += [{**here, "t": round(go, 4)}, {"t": round(release + ms["fade_s"], 4), "from": pt(a), "to": pt(b)}]
            return keys, d0, d1, release
        go = max(here["t"], s["t_name"] - ms["travel_s"])
        keys += [{**here, "t": round(go, 4)}, {"t": round(max(go, s["t_name"]), 4), "from": pt(a), "to": pt(b)}]
    release = max(release, last_named + ms["hold_s"])
    return keys, d0, d1, release


def approach_s(a, b):
    """Same move length rule as the runner (pipeline/driver/runner.py)."""
    return min(1.0, max(0.4, 0.35 + dist(a, b) / 1800))


DEFER_GAP_S = 0.25                  # a take move put after an added mark's drawing sets off this long after it (as
DEFER_TIGHT_S = 0.05                # plan.py's lead-in pass does), or this where its click leaves no more room
DEFER_MIN_S = 0.25                  # and takes this long at least (2000 px/s for a far one), to arrive by its click


def is_carry(move, clicks):
    """A drag's carry: a logged move that sets off at its own drag step's press (clicks flagged drag)."""
    return any(c.get("drag") and c["step"] == move["step"] and -0.05 <= move["t0"] - c["t"] < 0.5 for c in clicks)


def defer_overlapping(path, t0, gs, gestures, clicks, rest=None):
    """P14, P5 (David 2026-11-09 on 04-B 01:33: "the rectangle should always be drawn in conjunction with where the
    cursor is"; the 2026-11-09 batch's 03-D 02:16): a logged take move running while an added mark's approach or drawing
    plays (it set off before them and was still going, or sets off during them) is put after the drawing. lay_out timed
    the approach from the last move that ENDS before the drawing, so a move still running was invisible to it: the
    approach played under it, the drawn pointer jumped to the move's end, and the shape was drawn from there (04-B
    p1.08: from (855, 620), the box's middle, not its corner (712, 598)). Now the pointer reaches the mark's first
    corner, draws it, and then heads where the take went: the move keeps its length where it can, shortened (to
    DEFER_MIN_S, or 2000 px/s for a far one) to arrive by the click it travels to (clicks: [{step, t[, drag]}] in edit
    time) and before the next logged move; where the drawing leaves no room, an arrow's retreat is dropped, and failing
    that the move stays as the take has it (a warning). A drag's carry (a move that sets off at its own step's press: a
    click flagged drag) is never moved; a plain click's move on after it is (04-C round 2's p1.02). t0: the approach's
    start; gs: this mark's gestures (approach, shape[, retreat]), the retreat removed from gs and gestures when dropped.
    Returns ([moved], [warnings]); path's entries are replaced by moved copies.
    Fable's R108 review (2026-11-09): every move under the drawing goes after it, in order, or none does (#3: the first
    of two had been bounded by the second, still under the drawing); each is bounded by its click and by every later
    move of the path that stays, the take's live mark legs included (#1: a deferred move had been put over them)."""
    warns = []
    shape = next(g for g in gs if g["gesture"] in ("rect", "arrow"))
    g_end = gs[-1]["t1"]
    under = []
    for L in sorted([m for m in path if not m.get("gesture") and m is not rest], key=lambda m: m["t0"]):
        if not (L["t0"] < g_end - 1e-3 and L["t1"] > t0 + 1e-3):
            continue
        if is_carry(L, clicks):                           # (lay_out waits for its drop first: kept for safety)
            warns.append(f"{L['step']}: its drag's carry ({L['t0']:.2f} to {L['t1']:.2f}s) plays while {shape['step']}'s "
                         f"added {shape['gesture']} is drawn: left as the take has it (P14: name the mark earlier)")
            continue
        under.append(L)
    if not under:
        return [], warns

    def due_of(L):                                        # by its click, and before every later move that stays
        d = min((c["t"] for c in clicks if c["t"] >= L["t1"] - 0.05), default=float("inf")) - DEFER_TIGHT_S
        return min([d] + [m["t0"] - 1e-3 for m in path if not any(m is u for u in under)
                          and m["t0"] >= L["t1"] - 1e-3])

    def chain(after, gap, frm):                           # every move under the drawing, in order, after it
        out, here, s = [], frm, after
        for L in under:
            due = due_of(L)
            need = max(DEFER_MIN_S, dist((here["x"], here["y"]), (L["to"]["x"], L["to"]["y"])) / 2000.0)
            s0 = s + gap
            if s0 + need > due + 1e-6:
                return None
            new = {**L, "t0": round(s0, 4), "t1": round(min(s0 + max(need, L["t1"] - L["t0"]), due), 4)}
            out.append(new)
            here, s = L["to"], new["t1"]
        return out

    retreat = gs[-1] if gs[-1].get("gesture") == "retreat" else None
    for after, gap, drop in ((g_end, DEFER_GAP_S, False), (g_end, DEFER_TIGHT_S, False),
                             (shape["t1"], DEFER_TIGHT_S, True)):
        if drop and retreat is None:
            continue
        moved = chain(after, gap, shape["to"] if drop else gs[-1]["to"])
        if moved is None:
            continue
        if drop:
            gs.remove(retreat)
            gestures.remove(retreat)
            warns.append(f"{shape['step']}: its arrow's retreat is dropped: {under[0]['step']}'s move to its click comes "
                         "straight after the drawing (P14)")
        for L, new in zip(under, moved):
            path[next(i for i, m in enumerate(path) if m is L)] = new
        return moved, warns
    for L in under:
        warns.append(f"{L['step']}: the take's move ({L['t0']:.2f} to {L['t1']:.2f}s) runs while {shape['step']}'s "
                     f"added {shape['gesture']} is drawn and has no room after it before its click or the take's next "
                     "move: the pointer jumps (P14: name the mark earlier, or lengthen the lead-in)")
    return [], warns


def lay_out(marks, moves, ms, W, H, names=(), broken=None, clicks=()):
    """marks: [{step, kind, style, t_name, box}] in edit time and frame px. moves: the logged cursor moves in edit time.
    Adds each draw mark's gesture to the cursor path, chains every move from where the cursor really is, and returns
    (moves, mark layers, warnings). Per mark, opt-in: from_box (an arrow between two things), arrow_len_px (its own
    arrow length), draw_s (its own draw time, for things named closer together than the house draw allows),
    release_at_next (P5, P7: released as the next mark is drawn, house minimum or not, or as the next of names is
    spoken: the highlights the planner places after this), added (R258: placed in the edit, not by the take; the
    layer says so, for its own Premiere tracks), on_click (an added mark on its step's click target, drawn in the
    lead-in: held as a click target's mark, marks.click_hold_min_s, and released on the click, P6). clicks: [{step, t[, drag]}]
    in edit time, for defer_overlapping (a take move running under an added drawing goes after it, by its click)."""
    warnings, layers, gestures, at_next = [], [], [], {}
    clicks = sorted(clicks or (), key=lambda c: c["t"])
    together_key, together_lead = None, None              # R342: the last `together` group's (step, word), its first
    path = sorted(moves, key=lambda m: m["t0"])
    for mk in sorted(marks, key=lambda m: m["t_name"]):
        b = mk["box"]
        if mk["kind"] == "rect":
            p = ms["rect_pad_px"]
            a, c = (b[0] - p, b[1] - p), (b[2] + p, b[3] + p)
        else:
            a, c = arrow_points(b, W, H, ms, length=mk.get("arrow_len_px"), direction=mk.get("dir"))
            if mk.get("from_box"):                       # R258: from one thing to the other (the planner checked
                a, c = arrow_points(b, W, H, ms, frm=mk["from_box"]) or (a, c)   # that an arrow fits between them)
        if mk.get("drag_span"):                           # a drag's curved arrow (DAVID_NOTES s5): drawn by itself
            press, drop = mk["drag_span"]                 # before the press, held through the carry, gone at the drop;
            prev = layers[-1]["fade0"] if layers else None   # no pointer gesture, no cut by the carry's move
            if mk.get("drag_release") is not None:        # R607 (job FC, 07-A r8): an arrow at the drop target, there
                d0, d1, f0, f1, warn = drop_arrow_times(press, drop, mk["drag_release"], prev, ms)   # as the pointer
                if mk.get("drag_hold_to") is not None and mk["drag_hold_to"] > f0:   # job FD (R607, 01-B frame 5975):
                    f0 = mk["drag_hold_to"]             # a drop that shows nothing where it lands (it opens a dialog):
                    f1 = f0 + ms["fade_s"]              # the arrow stays up until its until_word has been said
            else:                                         # arrives and up until the button is let go
                d0, d1, f0, f1, warn = drag_curve_times(press, drop, prev, ms)
            if warn:
                warnings.append(f"{mk['step']}: {warn}")
            ctrl = curve_ctrl(a, c, mk.get("bend", CURVE_BEND))
            layer = {"step": mk["step"], "kind": "arrow", "style": "draw",
                     "from": {"x": round(a[0], 1), "y": round(a[1], 1)}, "to": {"x": round(c[0], 1), "y": round(c[1], 1)},
                     "ctrl": {"x": round(ctrl[0], 1), "y": round(ctrl[1], 1)}, "drag_arrow": True,
                     "draw0": round(d0, 4), "draw1": round(d1, 4), "fade0": round(f0, 4), "fade1": round(f1, 4)}
            if mk.get("added"):
                layer["added"] = True
            layers.append(layer)
            continue
        d0 = mk["t_name"] + ms["after_name_s"]
        key = (mk["step"], mk["t_name"]) if mk.get("together") else None   # R342, P13: small things named together
        if key is not None and key == together_key:       # each get a mark, drawn with the first at once: its times,
            lead = together_lead                          # and no cursor gesture of its own (Fable, R108: from the
            layer = {"step": mk["step"], "kind": mk["kind"], "style": mk["style"],   # group's first, not layers[-1])
                     "from": {"x": round(a[0], 1), "y": round(a[1], 1)}, "to": {"x": round(c[0], 1), "y": round(c[1], 1)},
                     "together": True, **{k: lead[k] for k in ("draw0", "draw1", "fade0", "fade1")}}
            if mk.get("added"):
                layer["added"] = True
            if mk.get("frame_box") and mk["kind"] == "rect":   # job K1 (R108 S6): framing, not timing, so it
                layer["frame_box"] = [round(float(v), 1) for v in mk["frame_box"]]   # holds in a group too
            lost = [k for k in ("on_click", "reads", "release_at_next", "from_box") if mk.get(k)] + (
                ["stops"] if mk.get("stops") else [])
            if lost:                                      # its own timing opt-ins can't hold: it keeps the first's
                warnings.append(f"{mk['step']}: a mark drawn together with the first on its word ignores its "
                                f"{', '.join(lost)} (R342)")
            layers.append(layer)
            continue
        if key is not None:                               # a new group starts (a mark without the opt-in between
            together_key = key                            # two of one group's doesn't end it)
        if layers and len(layers) - 1 in at_next and d0 < layers[-1]["fade0"]:
            # P5, P7 (opt-in on the mark before): released as this one is named, once its shape is complete
            last = layers[-1]
            last["fade0"] = round(max(last["draw1"], d0), 4)
            last["fade1"] = round(last["fade0"] + ms["fade_s"], 4)
        if layers and d0 < layers[-1]["fade0"]:         # R51: one mark at a time; the next is drawn as the last fades
            if layers[-1]["fade0"] - d0 > 0.3:
                warnings.append(f"{mk['step']}: {mk['kind']} drawn {layers[-1]['fade0'] - d0:.2f}s after its word "
                                f"(the mark before it was still up)")
            d0 = layers[-1]["fade0"]
        layer = {"step": mk["step"], "kind": mk["kind"], "style": mk["style"], "from": {"x": round(a[0], 1), "y": round(a[1], 1)},
                 "to": {"x": round(c[0], 1), "y": round(c[1], 1)}}
        if mk.get("added"):
            layer["added"] = True
        if mk.get("reads"):                               # R283: a value to read: the camera makes it readable
            layer["reads"] = True
        if mk.get("on_click"):                            # held as a click target's mark (the checks read it)
            layer["on_click"] = True
        if mk.get("option"):                              # R630: on a menu or list option (its hold: click_hold)
            layer["option"] = True
        if mk.get("press_point"):                         # P4: drawn on the press point, no element box (the
            layer["press_point"] = True                   # mark frames check holds it to its label)
        if mk.get("zoom_min"):                            # job F04B: a box's own K7 zoom (plan.py reads it as a
            layer["zoom_min"] = mk["zoom_min"]            # highlight's)
        if mk.get("frame_box") and mk["kind"] == "rect":   # job K1 (note 12): the part of the box the camera
            layer["frame_box"] = [round(float(v), 1) for v in mk["frame_box"]]   # frames (plan.py, linecheck)
        if key is not None:                               # R342: the first of a group drawn together
            layer["together"] = True
            together_lead = layer
        if mk.get("release_at_next") and key is not None:   # P5, P7 can't release one of a group early without the
            warnings.append(f"{mk['step']}: release_at_next on a mark drawn together with others is ignored: the "
                            "group is released as one (R342)")   # rest (Fable, R108)
        elif mk.get("release_at_next"):
            at_next[len(layers)] = mk["t_name"]
        deferred = []                                     # take moves put after this mark's drawing (P14)
        if mk["style"] == "draw":
            # where the cursor rests just before the gesture: the end of the last move before it
            before = [m for m in path + gestures if m["t1"] <= d0]
            rest = max(before, key=lambda m: m["t1"]) if before else None
            rest_pt = (rest["to"]["x"], rest["to"]["y"]) if rest else (W / 2, H / 2)
            m = approach_s(rest_pt, a)
            t0 = d0 - 0.05 - m
            if rest and t0 < rest["t1"]:
                shift = rest["t1"] - t0
                t0, d0 = t0 + shift, d0 + shift
                if shift > 0.3:
                    warnings.append(f"{mk['step']}: {mk['kind']} drawn {shift:.2f}s after its word (the cursor was busy)")
            t0 = max(0.0, t0)
            carry = max((L for L in path if not L.get("gesture") and is_carry(L, clicks) and L["t1"] > t0 + 1e-3
                         and L["t0"] < d0 + (mk.get("draw_s") or ms["draw_s"])
                         and not (mk.get("before_click") and L["step"] == mk["step"])),   # Fable #6: R291's mark on
                        key=lambda L: L["t1"], default=None)   # the drag's own source belongs before its press
            if carry is not None:                         # P14 (04-C round 2's p1.02: the Filter Field dialog, named
                m = approach_s((carry["to"]["x"], carry["to"]["y"]), a)   # as the drag carries the pill, opens at the
                shift = carry["t1"] + m + 0.05 - d0       # drop): a drag's carry is never moved, so the mark waits
                t0, d0 = carry["t1"], d0 + shift          # for the drop and is drawn from there
                warnings.append(f"{mk['step']}: {mk['kind']} drawn {shift:.2f}s after its word, after {carry['step']}'s "
                                "drag drops (P14)")
            d1 = d0 + (mk.get("draw_s") or ms["draw_s"])   # its own draw time: things named close together
            n0 = len(gestures)                                # this mark's legs start here
            gestures.append({"step": mk["step"], "t0": round(t0, 4), "t1": round(t0 + m, 4), "to": {"x": a[0], "y": a[1]},
                             "gesture": "approach"})
            gestures.append({"step": mk["step"], "t0": round(d0, 4), "t1": round(d1, 4), "to": {"x": c[0], "y": c[1]},
                             "gesture": mk["kind"]})
            if mk["kind"] == "arrow" and ms.get("retreat_px"):
                # the cursor's body hangs down-right of its tip and would cover what the arrow names: back off
                k = ms["retreat_px"] / max(1.0, dist(a, c))
                back = (c[0] + (a[0] - c[0]) * k, c[1] + (a[1] - c[1]) * k)
                gestures.append({"step": mk["step"], "t0": round(d1 + 0.2, 4), "t1": round(d1 + 0.55, 4),
                                 "to": {"x": back[0], "y": back[1]}, "gesture": "retreat"})
            gs = gestures[n0:]                                # this mark's legs
            deferred, warn_ = defer_overlapping(path, t0, gs, gestures, clicks, rest)   # P14: a take move under
            warnings += warn_                                                           # them goes after them
            hold = click_hold(ms, mk, ms.get("click_hold_min_s", ms["hold_s"])) if mk.get("on_click") else ms["hold_s"]   # on_click: an
            release = max(d1 + hold, (mk.get("t_release") or 0) + ms["release_after_s"])   # added mark on its click
            release = option_cap(ms, mk, d1, release, ms.get("click_hold_min_s", ms["hold_s"]))   # (R630)
            layer.update(draw0=round(d0, 4), draw1=round(d1, 4), fade0=round(release, 4))  # target, held as R128's
        elif mk["kind"] == "arrow" and mk.get("stops"):
            keys, d0, d1, release = overview_path(mk, ms, W, H)
            layer.update(path=keys, draw0=round(d0, 4), draw1=round(d1, 4), fade0=round(release, 4))
        else:
            release = max(d0 + ms["fade_in_s"] + ms["hold_s"], (mk.get("t_release") or 0) + ms["release_after_s"])
            layer.update(draw0=round(d0, 4), draw1=round(d0 + ms["fade_in_s"], 4), fade0=round(release, 4))
        # the next logged move cuts the hold short: the mark is gone before the cursor heads off (then the click); a
        # move defer_overlapping put after this drawing doesn't (in the take it ran under it, and the hold stays)
        nxt = min((mv for mv in path if mv["t0"] >= layer["draw1"] - 1e-6
                   and not any(mv is x for x in deferred)), key=lambda mv: mv["t0"], default=None)
        if nxt and nxt["t0"] < layer["fade0"] + ms["fade_s"]:
            min_h = click_hold(ms, mk, ms.get("click_hold_min_s", ms["min_hold_s"])) if mk.get("on_click") else ms["min_hold_s"]
            layer["fade0"] = round(option_cap(ms, mk, layer["draw1"], max(layer["draw1"] + min_h, nxt["t0"] - ms["fade_s"]),
                                              ms.get("click_hold_min_s", ms["min_hold_s"])) if mk.get("on_click")
                                   else max(layer["draw1"] + min_h, nxt["t0"] - ms["fade_s"]), 4)
            if nxt["t0"] < layer["fade0"]:
                warnings.append(f"{mk['step']}: next cursor move starts {layer['fade0'] - nxt['t0']:.2f}s before the "
                                f"{mk['kind']} fades")
        layer["fade1"] = round(layer["fade0"] + ms["fade_s"], 4)
        layers.append(layer)
    for i, t in at_next.items():                          # P5, P7: a highlight named next releases it too (Fable,
        nxt = min((x for x in names if x > t + 1e-6), default=None)   # R108: it held on, stacked with the dim)
        ly = layers[i]
        if nxt is not None and nxt + ms["after_name_s"] < ly["fade0"]:
            ly["fade0"] = round(max(ly["draw1"], nxt + ms["after_name_s"]), 4)
            ly["fade1"] = round(ly["fade0"] + ms["fade_s"], 4)
    # one continuous path: every move starts where the cursor is
    out, here, prev = [], None, None
    added_ids = {id(g) for g in gestures}
    approach_of = {id(gestures[i + 1]): g for i, g in enumerate(gestures[:-1])   # an added shape's own approach
                   if g.get("gesture") == "approach" and gestures[i + 1].get("gesture") in ("rect", "arrow")}
    for mv in sorted(path + gestures, key=lambda m: m["t0"]):
        frm = here or mv.get("from") or {"x": W / 2, "y": H / 2}
        to = {"x": round(mv["to"]["x"], 1), "y": round(mv["to"]["y"], 1)}
        own = approach_of.get(id(mv))
        if broken is not None and own is not None and prev is not own \
                and dist((frm["x"], frm["y"]), (own["to"]["x"], own["to"]["y"])) > 2:
            # Fable's R108 S1: the added shape's layer is drawn from its box, but the pointer would draw it from
            # elsewhere; plan.py's lead-in pass mends an on_click one (Athena p3.18), so this only warns
            warnings.append(f"{mv['step']}: its added {mv['gesture']} (drawn {mv['t0']:.2f} to {mv['t1']:.2f}s) comes "
                            f"after {prev['step']}'s {prev.get('gesture') or 'move'} ({prev['t0']:.2f} to "
                            f"{prev['t1']:.2f}s), not its own approach: the pointer draws it from ({frm['x']:.0f}, "
                            f"{frm['y']:.0f}) unless the lead-in pass redraws it")
        if broken is not None and prev is not None and mv.get("live") and mv.get("gesture") in ("rect", "arrow") \
                and id(prev) in added_ids and mv.get("from") \
                and dist((frm["x"], frm["y"]), (mv["from"]["x"], mv["from"]["y"])) > 2:
            # R51, R258 (Themes round 1, 04:37): an added mark's gesture timed into the take's drawing of a shape leaves
            # that shape starting where the added gesture ends (plan.py draws a live shape from this move), so p3.02's
            # Edit box stretched to the Properties pane's corner. (An added shape chained from the take's move is
            # left to plan.py: the lead-in pass redraws it from its own approach, Athena p3.18.)
            broken.append({"step": mv["step"], "mark": mv.get("mark"), "kind": mv["gesture"],
                           "why": f"{mv['step']}: the take's {mv['gesture']} (mark {mv.get('mark')}, drawn {mv['t0']:.2f} "
                                  f"to {mv['t1']:.2f}s) would start at ({frm['x']:.0f}, {frm['y']:.0f}), where "
                                  f"{prev['step']}'s added {prev.get('gesture') or 'move'} ends ({prev['t0']:.2f} to "
                                  f"{prev['t1']:.2f}s), not at its own ({mv['from']['x']:.0f}, {mv['from']['y']:.0f})"})
        out.append({"step": mv["step"], "t0": mv["t0"], "t1": mv["t1"], "from": {"x": round(frm["x"], 1), "y": round(frm["y"], 1)},
                    "to": to, **{k: mv[k] for k in ("gesture", "mark", "live") if k in mv}})
        here, prev = to, mv
    return out, layers, warnings
