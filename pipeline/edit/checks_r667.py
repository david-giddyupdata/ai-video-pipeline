"""R667 (David, 2026-12-04: less camera movement; mark and click before the camera moves, and don't move when both
fit) as three measured checks on a plan, run with the marks checks (pipeline.edit.checks.run_edit, --only=marks or
--only=draw_moving,click_move,title_pan). Listings (job U4: "listings first"); a step's `"lint": {"R667": "..."}`
waives one with its reason.

  draw_moving  (a) a mark drawn while the camera moves: a camera move overlapping the mark's draw (draw0 to draw1) by a
               frame or more that carries the mark's box DRAW_MOVE_PX or more on the screen over the overlap (22 at
               13:49.2, note 80: the arrow to the Visuals pane icon drawn while the camera zoomed out; "zoom out earlier
               so that we can see the drawing of that arrow"). K16 (R540) counts only moves that start after a draw
               starts, and leaves a click target's mark to P6. And (job Q1, 2026-12-05, Y2's proposal 3: "the mark is
               whole and gone before any move") the same for its fade (fade0 to fade1), listed apart (phase "fade").
  click_move   (b) a click whose picture moves before its mark has been whole for CLICK_WHOLE_S: from the draw of the
               click's own mark (a box on its target, P6's), or from the click, until that box's draw end and the
               click's ring (its grow, RING_GROW_S) are whole and CLICK_WHOLE_S more, a camera move that carries the
               click's ring (its extent, pip.ring_radius) or its box CLICK_MOVE_PX or more on the screen (a zoom
               centred on the click moves them, not the point) (22 at 3:33.0, note 65: the title boxed, then the pan
               began before the box was whole and before the click; "draw the rectangle around the title and also
               click on it before we pan"). And a click made off the screen: at the click, its point outside the
               frame, the camera having left it (16 at 5:42.4, note 47: the pan to the Properties pane began 0.5 s
               before the click on Actions). R651's check (checks_r643.click_hold) counts from the click's ring end.
               A box drawn in the line before for this click (R499: its step's mark's `until_click` names the click's
               step; the planner holds it as the click's mark) counts as the click's box: from its draw, or, where
               R499's zoom in to it runs (the last zoom in between its draw and the click), from the camera's arrival
               at that zoom's end; the zoom in itself is no move here (R675 (3), David 2026-12-04: "the camera holds
               still from when it arrives through the click and 0.65 s after", R586).
  title_pan    (c) a pan between a panel's title mark and the next line's target when both fit in one view at the
               phone floor (K7): a title mark is a drawn box round one line of text (TITLE_MAX_H_PX tall at most, at
               least TITLE_MIN_RATIO times as wide) in a step whose line says a pane, panel, editor, dialog or form
               opens or appears (not a box on the step's click target); the next line's target is its click point,
               else its first mark's box; a pan (its zoom changing by PAN_ZOOM_SHARE at most: a zoom to read is K7's)
               between the title mark's draw end and that target's click or draw that carries the title's box
               DRAW_MOVE_PX or more, when the two boxes (PAD_PX round) fit in the frame at the floor zoom (the plan's
               rest level x FLOOR_SHARE, K7's "camera 2.0 to 2.2x at browser zoom 100%", or a framed term's own need
               inside either box) (22 at 11:13.1, note 77: "Edit Calculated Field" boxed, then a pan to the formula
               "there's really no need to pan at all").

    run(plan, by_id) -> [finding]       (pipeline.edit.checks.finding dicts, rule "R667 listed" or "R667 waived")
"""
import math
import re

from pipeline.edit import camera as cam

NAMES = ("draw_moving", "click_move", "title_pan")
DRAW_MOVE_PX = 6.0           # (a), (c): a move that carries a mark's box less far than this on the screen is no move
CLICK_MOVE_PX = 6.0          # (b): as checks_r643.CLICK_HOLD_MOVE_PX
CLICK_WHOLE_S = 0.5          # (b): the click's mark is seen whole this long before the camera moves
RING_GROW_S = 0.35           # remotion/src/constants.ts RING_GROW_S: the click's ring is whole when grown
ON_CLICK_LEAD_S = 0.1        # (b): a box on the click target drawn no later than this after the click is the click's
TITLE_MAX_H_PX = 64          # (c): a title mark's box is one line of text: this tall at most (recording px) ...
TITLE_MIN_RATIO = 2.0        # ... and at least this many times as wide as tall
PAD_PX = 8                   # (c): room kept round the two boxes in the one view
FLOOR_ZOOM_100 = 2.0         # (c): K7, "at browser zoom 100% that's camera 2.0 to 2.2x": the floor's zoom ...
FLOOR_SHARE = FLOOR_ZOOM_100 / 2.2   # ... as a share of the plan's rest level (2.2x at 100%; 1.40x Tableau's K1 rest)
PAN_ZOOM_SHARE = 0.05        # (c): a move whose zoom changes by this share or less is a pan
PANEL = re.compile(r"\b(?:panes?|panels?|editors?|dialogs?|forms?|windows?|menus?)\b", re.I)
OPENS = re.compile(r"\b(?:opens?|opened|appears?|pops? up)\b", re.I)


def finding(check, rule, t, what, **more):
    from pipeline.edit.checks import finding as f
    return f(check, rule, t, what, **more)


def tc(t):
    from pipeline.edit.checks import tc as f
    return f(t)


def _box(ly):
    a, c = ly["from"], ly["to"]
    return (min(a["x"], c["x"]), min(a["y"], c["y"]), max(a["x"], c["x"]), max(a["y"], c["y"]))


def _corners(b):
    return [(b[0], b[1]), (b[2], b[1]), (b[0], b[3]), (b[2], b[3])]


def _shift(keys, t0, t1, pts, W, H, fps=30):
    """The farthest any of `pts` (recording px) moves on the screen between edit times t0 and t1, in output px,
    sampled every frame at the plan's fps (a move that goes and comes back is still a move)."""
    if t1 <= t0:
        return 0.0
    first = [cam.to_screen(keys, t0, p, W, H) for p in pts]
    n = max(1, int(math.ceil((t1 - t0) * fps)))
    far = 0.0
    for i in range(1, n + 1):
        t = t0 + (t1 - t0) * i / n
        for p, q in zip(pts, first):
            s = cam.to_screen(keys, t, p, W, H)
            far = max(far, math.hypot(s[0] - q[0], s[1] - q[1]))
    return far


def _moves(keys):
    """The camera's moves [(t0, t1)]: runs of consecutive keys that change the view."""
    out = []
    for a, b in zip(keys, keys[1:]):
        if b["t"] - a["t"] < 1e-4 or (a["s"], a["x"], a["y"]) == (b["s"], b["x"], b["y"]):
            continue
        if out and abs(out[-1][1] - a["t"]) < 1e-4:
            out[-1] = (out[-1][0], b["t"])
        else:
            out.append((a["t"], b["t"]))
    return out


def _is_pan(keys, t0, t1, W, H):
    """(c) counts pans: a move whose zoom changes by PAN_ZOOM_SHARE or less (a zoom to read is K7's, not this)."""
    s0, s1 = cam.cam_at(keys, t0, W, H)[0], cam.cam_at(keys, t1, W, H)[0]
    return abs(s1 / s0 - 1) <= PAN_ZOOM_SHARE


def _kind(keys, t0, t1, W, H):
    s0, s1 = cam.cam_at(keys, t0, W, H)[0], cam.cam_at(keys, t1, W, H)[0]
    if abs(s1 - s0) <= 0.01 * s0:
        return "pan"
    return f"zoom {'in' if s1 > s0 else 'out'} ({s0:.2f}x to {s1:.2f}x)"


def _waive(by_id, step, f):
    why = ((by_id.get(step) or {}).get("lint") or {}).get("R667")
    if why and str(why).strip():                       # R680 (1): only with a written reason, never a blank one
        f.update(rule="R667 waived", what=f["what"] + f" (waived by {step}'s lint: {why})")
    return f


def _on_screen(pt, W, H, inset=0.0):
    return inset <= pt[0] <= W - inset and inset <= pt[1] <= H - inset


def _hidden(plan, t):
    return any(a <= t <= b for a, b in (plan.get("cursor") or {}).get("hidden") or [])


# ------------------------------------------------------------------------------------------- (a) draw_moving
def check_draw_moving(plan, by_id=None):
    """(a): every drawn mark (rects, arrows, the take's own too) under a camera move while it draws, or (job Q1, Y2's
    proposal 3) while it fades. One a mark for each (its draw, its fade)."""
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    fps = plan.get("fps") or 30
    mv = _moves(keys)
    out = []
    for ly in (plan.get("marks") or {}).get("layers") or []:
        if ly.get("style") != "draw" or "from" not in ly or "to" not in ly:
            continue
        # the draw, and (job Q1, Y2's proposal 3: "the mark is whole and gone before any move", R667) the fade
        for phase, d0, d1 in (("draw", ly["draw0"], ly["draw1"]), ("fade", ly.get("fade0"), ly.get("fade1"))):
            if d0 is None or d1 is None or d1 - d0 <= 0:
                continue
            hit = None                               # every move under it, the first that carries it (U4 R108 N1)
            for a, b in mv:
                if min(b, d1) - max(a, d0) < 1.0 / fps - 1e-6:
                    continue
                far = _shift(keys, max(a, d0), min(b, d1), _corners(_box(ly)), W, H, fps)
                if far >= DRAW_MOVE_PX:
                    hit = (a, b, far)
                    break
            if hit is None:
                continue
            a, b, far = hit
            lo, hi = max(a, d0), min(b, d1)
            if phase == "draw":
                how = (f"under way from {a - d0:.2f} s before the draw starts" if a < d0 else
                       f"starting {a - d0:.2f} s into the draw")
                what = (f"{ly['step']}: the {ly['kind']} mark draws ({tc(d0)} to {tc(d1)}) while the camera moves "
                        f"({_kind(keys, a, b, W, H)}, {a:.2f} to {b:.2f} s, {how}), carrying it {far:.0f} px over "
                        f"{hi - lo:.2f} s of its draw: the camera settles first, then the mark is drawn (R667: \"zoom "
                        "out earlier so that we can see the drawing of that arrow\")")
            else:
                how = (f"under way from {a - d0:.2f} s before the fade starts" if a < d0 else
                       f"starting {a - d0:.2f} s into the fade")
                what = (f"{ly['step']}: the {ly['kind']} mark fades ({tc(d0)} to {tc(d1)}) while the camera moves "
                        f"({_kind(keys, a, b, W, H)}, {a:.2f} to {b:.2f} s, {how}), carrying it {far:.0f} px over "
                        f"{hi - lo:.2f} s of its fade: the mark is whole and gone before any move (R667; Y2's "
                        "proposal 3)")
            out.append(_waive(by_id or {}, ly["step"], finding(
                "draw_moving", "R667 listed", lo, what, step=ly["step"], kind=ly["kind"], overlap_s=round(hi - lo, 3),
                moved_px=round(far, 1), **({"phase": "fade"} if phase == "fade" else {}))))
    return out


# --------------------------------------------------------------------------------------------- (b) click_move
def _on_click_mark(plan, c, targets):
    """The click's own box (P6's: a drawn rect on its step's click target, or marked on_click), drawn by the click."""
    from pipeline.edit.checks_r52x import _on_click_target
    best = None
    for ly in (plan.get("marks") or {}).get("layers") or []:
        if (ly.get("step") != c.get("step") or ly.get("style") != "draw" or ly.get("kind") != "rect"
                or ly["draw0"] > c["t"] + ON_CLICK_LEAD_S or ly.get("fade1", 1e9) < c["t"] - 1.0):
            continue
        if _on_click_target(ly, targets):
            best = ly if best is None or ly["draw0"] > best["draw0"] else best
    return best


def _held_mark(plan, c, by_id):
    """R499's box for this click: drawn in an earlier line (its step's mark `until_click` names the click's step),
    held through the camera's moves as the click's mark (the planner sets it on_click), its box holding the click's
    point. The latest drawn, or None."""
    p = c.get("at") or {}
    best = None
    for ly in (plan.get("marks") or {}).get("layers") or []:
        st = by_id.get(ly.get("step")) or {}
        if (ly.get("step") == c.get("step") or not ly.get("on_click") or ly["draw0"] >= c["t"]
                or not any(m.get("until_click") == c.get("step") for m in st.get("marks") or [])):
            continue
        b = _box(ly)
        if b[0] <= p["x"] <= b[2] and b[1] <= p["y"] <= b[3]:
            best = ly if best is None or ly["draw0"] > best["draw0"] else best
    return best


def _zoom_in(keys, mv, t0, t1, W, H):
    """R675 (3): R499's zoom in to the held box: the last camera move that zooms in, from the box's draw (t0) and
    ended by the click (t1). The camera has arrived at its end. Or None."""
    for a, b in reversed(mv):
        if a >= t0 - 1e-6 and b <= t1 + 1e-6 and cam.cam_at(keys, b, W, H)[0] > 1.01 * cam.cam_at(keys, a, W, H)[0]:
            return a, b
    return None


def check_click_move(plan, by_id=None):
    """(b): every click (not a drag's or a typing step's; not with the pointer hidden). One a click."""
    from pipeline.edit.pip import ring_radius
    by_id = by_id or {}
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    fps = plan.get("fps") or 30
    targets = {c["step"]: tuple(c["box"]) for c in plan.get("click_targets") or []}
    mv = _moves(keys)
    out = []
    for c in sorted((plan.get("cursor") or {}).get("clicks") or [], key=lambda c: c["t"]):
        st = by_id.get(c.get("step")) or {}
        p = c.get("at") or {}
        if ((st.get("action") or {}).get("type") in ("drag", "drag_drop", "type") or p.get("x") is None
                or _hidden(plan, c["t"])):
            continue
        pt = (p["x"], p["y"])
        # what the viewer sees chosen: the ring (its extent, drawn in recording px inside the camera) and the click's
        # box; a zoom centred on the click leaves the point still and moves these (U4's R108 review, S5)
        r = ring_radius(plan)
        m = _on_click_mark(plan, c, targets)
        held = zin = None
        if m is None:                                  # R499: the box drawn in the line before, held to this click
            held = _held_mark(plan, c, by_id)
        seen = [pt, (pt[0] - r, pt[1] - r), (pt[0] + r, pt[1] - r), (pt[0] - r, pt[1] + r), (pt[0] + r, pt[1] + r)]
        seen += _corners(_box(m)) if m else []
        start = min(m["draw0"], c["t"]) if m else c["t"]
        if held:                                       # R675 (3): it stays up while the camera zooms in to it (R499);
            seen += _corners(_box(held))               # the camera holds from its draw (R586), or, where R499's zoom
            zin = _zoom_in(keys, mv, held["draw0"], c["t"], W, H)   # in runs, from when it arrives, through the
            start = zin[1] if zin else held["draw0"]   # click and its ring
        whole = max(c["t"] + RING_GROW_S, m["draw1"] if m else 0.0)
        until = whole + CLICK_WHOLE_S
        scr = cam.to_screen(keys, c["t"], pt, W, H)
        if not _on_screen(scr, W, H):
            gone = next((a for a, b in reversed(mv) if a < c["t"] and _on_screen(cam.to_screen(keys, a, pt, W, H),
                                                                                W, H)), None)
            out.append(_waive(by_id, c["step"], finding(
                "click_move", "R667 listed", c["t"],
                f"{c['step']}'s click at {tc(c['t'])} is made off the screen (its point at {scr[0]:.0f}, {scr[1]:.0f} "
                "on the frame)" + (f": the camera left it at {tc(gone)}, {c['t'] - gone:.2f} s before the click "
                                   f"({_kind(keys, gone, c['t'], W, H)})" if gone is not None else "")
                + ": the click's target stays in view until the viewer has seen it chosen (R667: \"it needs to pause "
                  "long enough so that the end user can see the actions was clicked on\")",
                step=c["step"], off_screen=True, left_at=gone)))
            continue
        hit = None
        for a, b in mv:
            if b <= start or a >= until:
                continue
            lo = max(a, start)
            far = _shift(keys, lo, min(b, until), seen, W, H, fps)
            if far >= CLICK_MOVE_PX:
                hit = (a, b, lo, far)
                break
        if hit is None:
            continue
        a, b, lo, far = hit
        rel = lo - c["t"]
        out.append(_waive(by_id, c["step"], finding(
            "click_move", "R667 listed", lo,
            f"{c['step']}'s click at {tc(c['t'])}" + (f" and its box ({tc(m['draw0'])} to {tc(m['draw1'])})" if m else "")
            + f": the camera moves ({_kind(keys, a, b, W, H)}, {a:.2f} to {b:.2f} s) "
            + (f"{-rel:.2f} s before the click" if rel < 0 else f"{rel:.2f} s after the click")
            + f", carrying the click's ring{' and box' if m else ''} {far:.0f} px, before the {'box and the ' if m else ''}click's ring "
              f"{'are' if m else 'is'} whole and {CLICK_WHOLE_S:g} s more ({tc(until)}): box, click, then the move "
              "(R667: \"we can draw the rectangle around the title and also click on it before we pan\")"
            + (f"; its box was drawn in {held['step']}'s line at {tc(held['draw0'])} and held to the click (R499): "
               + (f"the camera arrived at {tc(zin[1])} and holds from there (R675 (3), R586)" if zin else
                  "the camera holds from its draw (R586)") if held else ""),
            step=c["step"], move_t=round(lo, 3), until=round(until, 3), moved_px=round(far, 1),
            with_box=bool(m), held_from=held["step"] if held else None,
            arrived=round(zin[1], 3) if zin else None)))
    return out


# ---------------------------------------------------------------------------------------------- (c) title_pan
def _line_text(plan, by_id, step):
    """The step's line as the plan voices it (its narration entries' display text), else the steps file's."""
    said = " ".join(n.get("display_text") or "" for n in plan.get("narration") or [] if n.get("step") == step)
    return said.strip() or (((by_id.get(step) or {}).get("narration") or {}).get("text") or "")


def _title_marks(plan, by_id):
    from pipeline.edit.checks_r52x import _on_click_target
    targets = {c["step"]: tuple(c["box"]) for c in plan.get("click_targets") or []}
    for ly in (plan.get("marks") or {}).get("layers") or []:
        if (ly.get("style") != "draw" or ly.get("kind") != "rect" or "from" not in ly
                or _on_click_target(ly, targets)):    # a box on what the step clicks is the click's (b), not a title
            continue
        b = _box(ly)
        w, h = b[2] - b[0], b[3] - b[1]
        text = _line_text(plan, by_id, ly["step"])
        if 0 < h <= TITLE_MAX_H_PX and w >= TITLE_MIN_RATIO * h and PANEL.search(text) and OPENS.search(text):
            yield ly, b


def _next_target(plan, after_t, step):
    """(time, box, step) of the first line after `step`'s (by start, after after_t): its click point (a 1 px box), else
    its first drawn mark's box; None when the next line has neither."""
    lines = sorted(plan.get("narration") or [], key=lambda n: n["start"])
    clicks = (plan.get("cursor") or {}).get("clicks") or []
    marks = (plan.get("marks") or {}).get("layers") or []
    for n in lines:
        if n["start"] <= after_t - 1e-6 or n.get("step") == step:
            continue
        c = next((c for c in clicks if c.get("step") == n["step"] and (c.get("at") or {}).get("x") is not None), None)
        if c is not None:
            p = c["at"]
            return c["t"], (p["x"], p["y"], p["x"] + 1, p["y"] + 1), n["step"]
        ms = sorted((ly for ly in marks if ly.get("step") == n["step"] and "from" in ly), key=lambda ly: ly["draw0"])
        if ms:
            return ms[0]["draw0"], _box(ms[0]), n["step"]
        return None
    return None


def _floor_zoom(plan, boxes):
    z = ((plan.get("settings") or {}).get("zoom") or {})
    s = (z.get("level") or 2.2) * FLOOR_SHARE
    for e in plan.get("named_zoom") or []:
        bx = e.get("box")
        if bx and e.get("need") and any(bx[0] >= b[0] - 2 and bx[1] >= b[1] - 2 and bx[2] <= b[2] + 2
                                        and bx[3] <= b[3] + 2 for b in boxes):
            s = max(s, float(e["need"]))
    return s


def check_title_pan(plan, by_id=None):
    """(c): a pan between a panel's title mark and the next line's target that both fit in one view at the floor."""
    by_id = by_id or {}
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    fps = plan.get("fps") or 30
    mv = _moves(keys)
    out = []
    for ly, b in _title_marks(plan, by_id):
        nxt = _next_target(plan, ly["draw0"], ly["step"])
        if nxt is None:
            continue
        t_tg, tb, tstep = nxt
        if t_tg <= ly["draw1"]:
            continue
        hit = None
        for a, e in mv:
            if e <= ly["draw1"] or a >= t_tg or not _is_pan(keys, a, e, W, H):
                continue
            far = _shift(keys, max(a, ly["draw1"]), min(e, t_tg), _corners(b), W, H, fps)
            if far >= DRAW_MOVE_PX:
                hit = (a, e, far)
                break
        if hit is None:
            continue
        u = (min(b[0], tb[0]) - PAD_PX, min(b[1], tb[1]) - PAD_PX, max(b[2], tb[2]) + PAD_PX, max(b[3], tb[3]) + PAD_PX)
        s = _floor_zoom(plan, [b, tb])
        uw, uh = u[2] - u[0], u[3] - u[1]
        if uw > W / s or uh > H / s:
            continue
        a, e, far = hit
        out.append(_waive(by_id, ly["step"], finding(
            "title_pan", "R667 listed", a,
            f"{ly['step']}'s title box ({tc(ly['draw0'])}) and {tstep}'s target ({tc(t_tg)}) fit in one view at the "
            f"floor ({uw:.0f} x {uh:.0f} px of the recording; {W / s:.0f} x {H / s:.0f} at {s:.2f}x), but the camera "
            f"moves between them ({_kind(keys, a, e, W, H)}, {a:.2f} to {e:.2f} s, the title carried {far:.0f} px): "
            "frame both and hold (R667: \"there's really no need to pan at all ... less movement is better\")",
            step=ly["step"], next_step=tstep, union=[round(v) for v in u], floor_zoom=round(s, 3))))
    return out


def run(plan, by_id=None, want=NAMES):
    """The R667 checks `want` asks for (NAMES), each a listing."""
    jobs = {"draw_moving": check_draw_moving, "click_move": check_click_move, "title_pan": check_title_pan}
    found = []
    for name in NAMES:
        if name in want:
            found += jobs[name](plan, by_id)
    return found
