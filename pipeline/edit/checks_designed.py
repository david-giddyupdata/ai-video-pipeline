"""The rulebook's designed checks, built (job Q1 of the Quick Sight 2027 batch, 2026-12-05: "rules go", David;
research/qs2027/RULEBOOK_OPTIONS_20261205.md option 1). Each measures the part of a rule the index marked "to build"
(VIDEO_RULES.md, Part 1's italic tails), on a plan, and is a listing in its first life (rule "<id> listed", never a
stop), run with the marks checks (pipeline.edit.checks.run_edit, --only=marks or --only=<name>) and in the round's
precheck (round_lints.precheck_lints, `precheck`), so a plan-try lists them too. A step's `"lint": {"<id>": "..."}`
waives one with its reason ("<id> waived").

  draw_path      P18 (R547): the pointer draws every box it marks. For each drawn rectangle (style "draw"): the
                 pointer is shown, at the box's starting corner as the draw begins (within P18_TOL_PX, recording px)
                 and at the far corner as it ends, moving with the drawing edge between (a move covering the draw).
                 Listed: a box drawn while the pointer is elsewhere, hidden, or still; two boxes drawn at once (P13's
                 small marks drawn together) are each listed where the pointer is on neither.
  drop_mark      P16 (R372): a mark on what an action just put on screen waits until it has landed and held about a
                 second, and its approach starts after the action's move ends. Measured for a drop (checks_r52x.drops:
                 a mark whose box is within P16_NEAR_PX of the drop point, drawn within P16_LOOK_S after it) and for
                 a click's own result (a mark of the clicking step drawn after its click, on a box away from the click
                 point): the mark's start (its approach move, else its draw) under P16_HOLD_S after the drop or click
                 is listed, one before the action ends too.
  pointer_caption C8 (R413): a caption sits away from the pointer's work. Part 2's "near": the pointer's work (a move
                 or a click, shown, on screen through the camera) within C8_NEAR_PX of the bottom-centre spot's box
                 for the cue's text, for C8_STAY_S or more (C3's 0.6 s) while the cue is up: then the cue belongs in
                 the bottom corner farthest from that work (bottom right when it is on the left or in the middle).
                 Listed where it sits anywhere else; a cue on a corner set by hand (the step's caption_spot, the
                 editor's caption_override) says so. C3's order puts C2, C7 and G15 first: what keeps the far corner
                 out is left to the reviewer.
  repeat_speed   T10 (R374, R517): in a repeat, each choice (a click of a step that is `repeat_of` a summarising step,
                 or a `repeat_choice`) plays at real speed: the footage from T10_LEAD_S before the click to its ring's
                 end (marks.CLICK_RING_S) at 1x; only the travel between choices plays faster. Listed: a choice inside
                 sped-up footage. And the shot that framed the first item holds through the rest: a zoom change over
                 T10_ZOOM_PCT inside a repeat's rest is listed. Whole sentences and the brief wording stay the
                 reviewer's (the script lint's W27).
  stands_in      X9 (R574, R589, R675 (7)): a picture card that stands in for a window the take didn't record names
                 its click's step in `stands_in`, so card_ring times and checks it. Found: an aside or picture card
                 (an overlay with art, `props.art`) whose line's step, or the step before it, clicks, where the card
                 has no `stands_in`: listed for the author to say whether it stands in for a window (then add
                 `stands_in`) or not (a `review.waive` {"X9": "..."} on the card, or the step's lint).
  name_beside    K13 (R408): what's clicked is framed with its name. For each click on a control no bigger than
                 K13_CONTROL_PX (a field's three dots, a well's chip, a menu's button; a wider or taller target is an
                 area clicked into), the recording read by OCR (named_area.OcrCache) K13_BEFORE_S before the click:
                 the nearest word in the control's row within K13_BESIDE_PX must be in the camera's frame at the
                 click. Listed where it is cut off or out of frame; no word found is said, not passed.
  type_scroll    X8 (R407): typed text never jumps from part of a word to the whole of it. On the shown typing's
                 frames (OCR every X8_EVERY_S, at most X8_MAX_READS) round the typed box: a word read as a stretch
                 from its middle (the box scrolled as it filled) is listed; the typing cut X8_CUT_S or more before its
                 result on part of a word, the next shot showing it whole, is listed as the jump.

  Outside `run` (round_lints.precheck_lints and tools/overlay_review.precheck_findings call them):
  click_off_screen K10, R667 (Y2's proposal 2): a click made off the screen stops the precheck (waived by the
                 step's lint "R667", listed on a passed video).
  k9_precheck    K9 (R275, R643): a value a zoomed line names with no `values` entry stops the precheck (waived by
                 the step's lint "K9", listed on a passed video).
  shared_step_data V4 (Y2's proposal 5): one entry, equal in two or more steps, whose `why` names a step id (a
                 shared dict in the steps writer), listed (waived by a holder's lint "V4").

    run(plan, by_id, want, overlays=None, run_dir=None) -> [checks.finding dicts]
    precheck(run_dir, plan, doc, layers=None) -> [round_lints.finding dicts, each "stop": False]
"""
from pipeline.edit import camera as cam
from pipeline.edit import marks as mk

NAMES = ("draw_path", "drop_mark", "pointer_caption", "repeat_speed", "stands_in", "name_beside", "type_scroll")
RULE = {"draw_path": "P18", "drop_mark": "P16", "pointer_caption": "C8", "repeat_speed": "T10", "stands_in": "X9",
        "name_beside": "K13", "type_scroll": "X8"}

P18_TOL_PX = 16          # recording px: the pointer this near the box's corner is at it (the drawn pointer's tip)
P16_HOLD_S = 1.0         # R372: "held about a second" (1 to 1.5 s); a mark starting sooner is listed
P16_NEAR_PX = 60         # recording px: a mark's box this near a drop point is on what the drop put there
P16_LOOK_S = 3.0         # a mark drawn this long after the action or more isn't about what it just put on screen
C8_NEAR_PX = 300         # Part 2's C8 row: the pointer's work within about 300 px of the bottom-centre cue's box
C8_STAY_S = 0.6          # C3's row: the pointer must stay 0.6 s to move a caption
C8_STEP_S = 0.1          # the pointer sampled every 0.1 s while a cue is up
T10_LEAD_S = 0.3         # a choice is seen from a moment before its click
T10_ZOOM_PCT = 0.03      # K6's nudge: a zoom change under 3% isn't a move


def finding(check, rule, t, what, **more):
    from pipeline.edit.checks import finding as f
    return f(check, rule, t, what, **more)


def _waive(by_id, step, rule, f):
    why = ((by_id.get(step) or {}).get("lint") or {}).get(rule)
    if why:
        f.update(rule=f"{rule} waived", what=f["what"] + f" (waived by {step}'s lint: {why})")
    return f


def _box(ly):
    a, c = ly["from"], ly["to"]
    return (min(a["x"], c["x"]), min(a["y"], c["y"]), max(a["x"], c["x"]), max(a["y"], c["y"]))


def _near(p, q, tol):
    return p is not None and abs(p[0] - q[0]) <= tol and abs(p[1] - q[1]) <= tol


def _hidden(plan, t0, t1):
    """The pointer is hidden somewhere in [t0, t1] (the plan's cursor `hidden` spans)."""
    return any(a < t1 and b > t0 for a, b in ((plan.get("cursor") or {}).get("hidden") or []))


def _moves(plan):
    return (plan.get("cursor") or {}).get("moves") or []


# ------------------------------------------------------------------------------------------------ P18
def draw_path(plan):
    """P18 (R547): each drawn rectangle against the pointer's track (pointer_real.cursor_at, as track.ts draws it)."""
    from pipeline.edit.pointer_real import cursor_at
    moves = _moves(plan)
    out = []
    rects = [ly for ly in (plan.get("marks") or {}).get("layers") or []
             if ly.get("kind") == "rect" and ly.get("style", "draw") == "draw" and "draw0" in ly]
    for ly in rects:
        a, b = ly["from"], ly["to"]
        start, far = (a["x"], a["y"]), (b["x"], b["y"])
        d0, d1 = ly["draw0"], ly["draw1"]
        what = f"the box of {ly['step']} ({tuple(round(v) for v in _box(ly))}, drawn {d0:.2f} to {d1:.2f} s)"
        if _hidden(plan, d0, d1):
            out.append(finding("draw_path", "P18 listed", d0, f"{what} is drawn while the pointer is hidden: it draws "
                               "itself (P18, R547: the pointer draws every box it marks)", step=ly["step"]))
            continue
        p0 = cursor_at(moves, d0 + 1e-3)
        p1 = cursor_at(moves, max(d0, d1 - 1e-3))
        mid = cursor_at(moves, (d0 + d1) / 2)
        moving = any(m["t0"] <= d0 + 0.05 and m["t1"] >= d1 - 0.05 for m in moves)
        miss = []
        if not _near(p0, start, P18_TOL_PX):
            miss.append("not at its starting corner as the draw begins"
                        + (f" (the pointer at {tuple(round(v) for v in p0)}, the corner {start})" if p0 else ""))
        if not _near(p1, far, P18_TOL_PX):
            miss.append("not at its far corner as the draw ends"
                        + (f" (the pointer at {tuple(round(v) for v in p1)}, the corner {far})" if p1 else ""))
        if not moving or (p0 and mid and _near(p0, mid, 1) and _near(mid, p1, 1)):
            miss.append("not moving with the drawing edge")
        if not miss:
            continue
        others = [o for o in rects if o is not ly and o["draw0"] < d1 and o["draw1"] > d0]
        out.append(finding("draw_path", "P18 listed", d0, f"{what}: the pointer is " + "; ".join(miss)
                           + (f" (drawn at once with {len(others)} other box(es): P13's marks together)" if others
                              else "") + " (P18, R547: the pointer draws every box it marks)", step=ly["step"]))
    return out


# ------------------------------------------------------------------------------------------------ P16
def _mark_start(plan, ly):
    """When a mark's approach starts: the pointer's `approach` move onto it (same step and mark index, ending at its
    draw), else its draw."""
    for m in _moves(plan):
        if (m.get("gesture") == "approach" and m.get("step") == ly["step"] and m.get("mark") == ly.get("mark")
                and abs(m["t1"] - ly["draw0"]) <= 0.1):
            return m["t0"]
    return ly["draw0"]


def _inside(p, b, pad=0):
    return b[0] - pad <= p[0] <= b[2] + pad and b[1] - pad <= p[1] <= b[3] + pad


def drop_mark(plan):
    """P16 (R372): a mark on what a drop or a click just put on screen, against the action's end."""
    from pipeline.edit.checks_r52x import drops
    layers = [ly for ly in (plan.get("marks") or {}).get("layers") or [] if "draw0" in ly and ly.get("kind") != "highlight"]
    out, seen = [], set()
    for step, _press, drop, at in drops(plan):
        if at is None:
            continue
        for ly in layers:
            st = _mark_start(plan, ly)
            if not (drop - 0.5 <= st <= drop + P16_LOOK_S) or not _inside(at, _box(ly), P16_NEAR_PX):
                continue
            wait = st - drop
            if wait < P16_HOLD_S - 1e-6:
                seen.add(id(ly))
                out.append(finding("drop_mark", "P16 listed", st, f"the {ly['kind']} mark of {ly['step']} on what "
                                   f"{step}'s drop put there starts {wait:.2f} s after the drop lands ({drop:.2f} s)"
                                   + (": before it lands" if wait < 0 else "") + f": it waits until the drop has "
                                   f"landed and held about {P16_HOLD_S:g} s (P16, R372)", step=ly["step"],
                                   wait=round(wait, 3)))
    clicks = (plan.get("cursor") or {}).get("clicks") or []
    for c in clicks:
        at = (c["at"]["x"], c["at"]["y"])
        for ly in layers:
            if id(ly) in seen or ly["step"] != c["step"] or ly["draw0"] <= c["t"] or _inside(at, _box(ly), 8):
                continue
            st = _mark_start(plan, ly)
            wait = st - c["t"]
            if wait <= P16_LOOK_S and wait < P16_HOLD_S - 1e-6:
                out.append(finding("drop_mark", "P16 listed", st, f"the {ly['kind']} mark of {ly['step']} on its "
                                   f"click's result starts {wait:.2f} s after the click ({c['t']:.2f} s): it waits "
                                   f"until the result has landed and held about {P16_HOLD_S:g} s (P16, R372)",
                                   step=ly["step"], wait=round(wait, 3)))
    return out


# ------------------------------------------------------------------------------------------------ C8
def _bottom_centre_box(c, plan):
    from pipeline.edit import plan as planner
    style = dict(plan["settings"]["captions"])
    spot = planner.caption_spots(" ".join(c["text"].split()), style, (plan["width"], plan["height"]))[0]
    _, x, y, w, h, _ = spot
    return (x, y, x + w, y + h)


def _work_at(plan, t):
    """The pointer's working position on screen at edit time t (a move under way, or a click within the moment
    before it to its ring's end), or None where it rests, is hidden or isn't on screen."""
    from pipeline.edit.pointer_real import cursor_at
    if _hidden(plan, t, t):
        return None
    moves = _moves(plan)
    busy = any(m["t0"] <= t < m["t1"] for m in moves) or any(
        c["t"] - T10_LEAD_S <= t <= c["t"] + mk.CLICK_RING_S for c in (plan.get("cursor") or {}).get("clicks") or [])
    if not busy:
        return None
    p = cursor_at(moves, t)
    if p is None:
        return None
    W, H = plan["width"], plan["height"]
    x, y = cam.to_screen(plan.get("camera") or [], t, p, W, H)
    return (x, y) if 0 <= x <= W and 0 <= y <= H else None


def _dist(p, b):
    dx = max(b[0] - p[0], 0, p[0] - b[2])
    dy = max(b[1] - p[1], 0, p[1] - b[3])
    return (dx * dx + dy * dy) ** 0.5


def pointer_caption(plan, by_id):
    """C8 (R413): the pointer's work near the bottom-centre spot while a cue is up puts the cue in the far bottom
    corner."""
    from pipeline.edit.checks import cue_box
    W = plan["width"]
    style = dict(plan["settings"]["captions"], **(plan.get("captions") or {}).get("style", {}))
    out = []
    for c in (plan.get("captions") or {}).get("cues") or []:
        box, own = _bottom_centre_box(c, plan), cue_box(c, style)
        near, xs, t = 0, [], c["start"]
        best, first, beside = 0, None, 0
        while t < c["end"]:
            p = _work_at(plan, t)
            if p is not None and _dist(p, box) <= C8_NEAR_PX:
                near += 1
                xs.append(p[0])
                beside += _dist(p, own) <= C8_NEAR_PX       # the work beside or over the cue itself
                first = first if first is not None else t
                best = max(best, near)
            else:
                near = 0
            t += C8_STEP_S
        if best * C8_STEP_S < C8_STAY_S - 1e-6:
            continue
        x = sum(xs) / len(xs)
        far = "bottom-right" if x < W * 0.6 else "bottom-left"
        where = c["pos"]["where"]
        if where == far:
            continue
        over = beside * C8_STEP_S >= C8_STAY_S - 1e-6      # R413's case: the cue sits where the action is
        step = c.get("step") or next((n["step"] for n in plan.get("narration") or []
                                      if n["start"] - 0.05 <= c["start"] < n["start"] + n.get("length", 0) + 0.05), "")
        hand = ("the editor's corner (caption_override)" if c.get("caption_override")
                else "its step's caption_spot" if (by_id.get(step) or {}).get("caption_spot") else "")
        f = finding("pointer_caption", "C8 listed" if over else "C8 corner listed", first,
                    f"the caption \"{' '.join(c['text'].split())[:50]}\" ({where}, from {c['start']:.2f} s): the "
                    f"pointer works within {C8_NEAR_PX} px of the bottom-centre spot for {best * C8_STEP_S:.1f} s "
                    f"while it is up (around x {x:.0f})"
                    + (f", {beside * C8_STEP_S:.1f} s of it within {C8_NEAR_PX} px of the caption itself" if over else
                       ", the caption itself further off")
                    + f": it belongs in the {far} corner, away from the work (C8, R413)"
                    + (f"; it sits on {hand}" if hand else "")
                    + "; C2, C7 and G15 come first in C3's order: say if one rules the corner out", step=step,
                    cue_start=c["start"], far=far, beside=over)
        out.append(_waive(by_id, step, "C8", f) if step else f)
    return out


# ------------------------------------------------------------------------------------------------ T10
def _speed_at(plan, t):
    for s in plan.get("segments") or []:
        if s["t"] <= t < s["t"] + s.get("dur", 0):
            return (s.get("speed") or 1.0) if s.get("type") == "clip" else 1.0
    return 1.0


def repeat_speed(plan, by_id):
    """T10 (R374, R517): a repeat's choices at 1x; its rest under one held shot."""
    out = []
    clicks = (plan.get("cursor") or {}).get("clicks") or []
    rest_steps = {sid for sid, s in by_id.items() if s.get("repeat_of") or s.get("repeat_choice")}
    for c in clicks:
        if c["step"] not in rest_steps:
            continue
        t = c["t"] - T10_LEAD_S
        worst = 1.0
        while t <= c["t"] + mk.CLICK_RING_S:
            worst = max(worst, _speed_at(plan, t))
            t += 0.05
        if worst > 1.05:
            f = finding("repeat_speed", "T10 listed", c["t"], f"{c['step']}'s choice (a repeat's click at "
                        f"{c['t']:.2f} s) plays at {worst:g}x: each choice plays at real speed, only the travel between "
                        "them faster (T10, R374)", step=c["step"], speed=worst)
            out.append(_waive(by_id, c["step"], "T10", f))
    keys = plan.get("camera") or []
    groups = {}
    for c in clicks:
        g = (by_id.get(c["step"]) or {}).get("repeat_of")
        if g:
            groups.setdefault(g, []).append(c["t"])
    for g, ts in groups.items():
        t0, t1 = min(ts), max(ts) + mk.CLICK_RING_S
        zs = [k["s"] for k in keys if t0 <= k["t"] <= t1] + [cam.cam_at(keys, t0, plan["width"], plan["height"])[0]]
        if max(zs) > min(zs) * (1 + T10_ZOOM_PCT):
            f = finding("repeat_speed", "T10 listed", t0, f"the repeat summarised by {g}: the camera zooms "
                        f"{min(zs):.2f}x to {max(zs):.2f}x over its rest ({t0:.2f} to {t1:.2f} s): the shot that framed "
                        "the first item holds through it, no zoom in for each click (T10, R517)", step=g)
            out.append(_waive(by_id, g, "T10", f))
    return out


# ------------------------------------------------------------------------------------------------ X9
CLICKS = ("click", "double_click", "right_click")


def stands_in(plan, by_id, overlays):
    """X9: a picture card at a click's step with no `stands_in`."""
    order = list(by_id)
    lines = {n.get("line_id"): n for n in plan.get("narration") or []}
    out = []
    for ly in overlays or []:
        if ly.get("stands_in") or ly.get("layout") not in ("aside", "piece", "picture"):
            continue
        art = ly.get("art") or (ly.get("props") or {}).get("art") or {}   # a timed layer carries its props flat
        if not art:
            continue
        step = ly.get("step") or (lines.get(ly.get("line")) or {}).get("step")
        if step not in by_id:
            continue
        i = order.index(step)
        cands = [order[j] for j in (i, i - 1) if 0 <= j < len(order)]
        clicker = next((s for s in cands if ((by_id[s].get("action") or {}).get("type") in CLICKS)), None)
        if not clicker:
            continue
        waived = ((ly.get("review") or {}).get("waive") or {}).get("X9")
        f = finding("stands_in", "X9 waived" if waived else "X9 listed", ly.get("t0"),
                    f"the picture card {ly.get('id')} comes up on {step}'s line, by {clicker}'s click, with no "
                    "`stands_in`: if it stands in for a window the take didn't record (a page, a native dialog), "
                    f"name {clicker} in its `stands_in`, so it comes up as the click's ring goes (X9, R675 (7)); if "
                    "not, waive X9 with why" + (f" (waived: {waived})" if waived else ""), step=step, id=ly.get("id"))
        out.append(f if waived else _waive(by_id, step, "X9", f))
    return out


# ------------------------------------------------------------------------------------------------ K13
K13_ROW_SHARE = 0.75     # a word is in the control's row when its centre line is within this share of the taller
#                          of the two boxes from the control's centre line
K13_BESIDE_PX = 320      # recording px: the name sits this near the control along its row (a well's chip: 05-B's
#                          flight_date sat 60 to 280 px left of its three dots)
K13_EDGE_PX = 4          # output px: the name's box inside the frame by this, or it is cut off
K13_BEFORE_S = 0.3       # the recording is read this long before the click: the page as the viewer sees the control,
#                          not what the click opens (the first run read 02-B's p4.11 after its panel had changed)
K13_CONTROL_PX = (400, 64)   # recording px: a click target wider or taller than this is an area clicked into (a
#                          formula editor, a tile, "an empty spot"'s made-up box), not a control with a name beside it
LETTERS = __import__("re").compile(r"[A-Za-z]{2,}")


def OWN_NAME(label):
    """A line that names the clicked control itself: the click verb straight before the label ("I'll click Save")."""
    import re
    return re.compile(r"\b(?:click|double-click|right-click|choose|select|pick|press|tick|check)\s+(?:on\s+)?"
                      r"(?:the\s+)?[\"“]?" + re.escape(label) + r"(?!\w)", re.I)


def _row_words(words, tb):
    """OCR words (text, x, y, w, h; recording px) in the control's row, within K13_BESIDE_PX of it, nearest first."""
    cy, th = (tb[1] + tb[3]) / 2, tb[3] - tb[1]
    out = []
    for w in words:
        if not LETTERS.search(w[0]):
            continue
        wy, wh = w[2] + w[4] / 2, w[4]
        if abs(wy - cy) > K13_ROW_SHARE * max(th, wh):
            continue
        gap = max(tb[0] - (w[1] + w[3]), w[1] - tb[2], 0)
        if gap <= K13_BESIDE_PX:
            out.append((gap, w))
    return [w for _, w in sorted(out, key=lambda g: g[0])]


def name_beside(plan, by_id, run_dir, cache=None):
    """K13 (R408): what's clicked is framed with its name. For each click on a control with no name of its own (no
    word inside its click-target box: a field's three dots, a menu's caret, an icon), the name of what's acted on sits
    beside it, in its row: the line's own label for the step where OCR reads it there, else the nearest words along the
    row (a well's chip). Read on the recording K13_BEFORE_S before the click (named_area.OcrCache, recording px), then
    put through the camera; a target over K13_CONTROL_PX is an area, not a control, and is left out: the name's box wholly inside the frame (K13_EDGE_PX in) at the click, "even when the same name is on screen
    elsewhere". Listed: the name cut off or out of the shot ("K13 listed"); no name read beside the control ("K13
    unread listed", left to the reviewer: OCR misses small grey text)."""
    from pipeline.edit import named_area as na
    from pipeline.edit.checks import find_on_screen
    if run_dir is None:
        raise ValueError("no run folder: the recording's frames can't be read")
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    targets = {c["step"]: tuple(c["box"]) for c in plan.get("click_targets") or [] if c.get("box")}
    segs = plan.get("segments") or []
    jobs = []
    for c in sorted((plan.get("cursor") or {}).get("clicks") or [], key=lambda c: c["t"]):
        st = by_id.get(c.get("step")) or {}
        if (st.get("action") or {}).get("type") not in CLICKS or c["step"] not in targets or _hidden(plan, c["t"], c["t"]):
            continue
        tb = targets[c["step"]]
        if tb[2] - tb[0] > K13_CONTROL_PX[0] or tb[3] - tb[1] > K13_CONTROL_PX[1]:
            continue                                  # an area clicked into, not a control
        try:
            s = max(0.0, na.src_at(segs, c["t"]) - K13_BEFORE_S)
        except (KeyError, IndexError, TypeError):
            continue
        jobs.append((c, st, targets[c["step"]], s))
    if not jobs:
        return []
    cache = cache or na.OcrCache(run_dir, na.cache_dir(run_dir))
    got = cache.words([s for *_, s in jobs])
    out = []
    for c, st, tb, s in jobs:
        words = got.get(na.OcrCache.key(s)) or []
        inside = [w for w in words if LETTERS.search(w[0]) and tb[0] <= w[1] + w[3] / 2 <= tb[2]
                  and tb[1] <= w[2] + w[4] / 2 <= tb[3]]
        if inside:
            continue                                  # a labelled control: its own name is what's clicked (K7, P4)
        text = (st.get("narration") or {}).get("text") or ""
        if any(OWN_NAME(x).search(text) for x in (st.get("narration") or {}).get("labels") or []):
            continue                                  # "I'll click Save": the line names the control itself (OCR
            #                                           missed the text inside it); its name is K7's and P4's
        row = _row_words(words, tb)
        in_row = {id(w) for w in row}
        ordered = [w for w in words if id(w) in in_row]   # OCR's own order: a name of several words reads in order
        labels = [x for x in (st.get("narration") or {}).get("labels") or [] if LETTERS.search(x)]
        name, box = None, None
        for lab in labels:                            # the line's own name for it, read beside the control
            near = find_on_screen(lab, ordered)
            if near:
                name, box = lab, near[0]
                break
        if box is None and row:                       # else the nearest words along its row (the chip's text)
            w = row[0]
            name, box = w[0], (w[1], w[2], w[1] + w[3], w[2] + w[4])
        at = cam.to_screen(keys, c["t"], (c["at"]["x"], c["at"]["y"]), W, H)
        if not (0 <= at[0] <= W and 0 <= at[1] <= H):
            continue                                  # the click itself off the screen: K10's (click_off_screen)
        if box is None:
            out.append(finding("name_beside", "K13 unread listed", c["t"], f"{c['step']}'s click on a control with no "
                               f"name of its own ({tuple(round(v) for v in tb)}) at {c['t']:.2f} s: no name read beside "
                               "it in its row: check the shot shows the name of what's acted on beside the control "
                               "(K13, R408)", step=c["step"]))
            continue
        (x0, y0), (x1, y1) = (cam.to_screen(keys, c["t"], (box[0], box[1]), W, H),
                              cam.to_screen(keys, c["t"], (box[2], box[3]), W, H))
        e = K13_EDGE_PX
        if x0 >= e and y0 >= e and x1 <= W - e and y1 <= H - e:
            continue
        cut = ("out of the shot" if x1 <= 0 or x0 >= W or y1 <= 0 or y0 >= H else
               "cut off by the frame's edge")
        out.append(finding("name_beside", "K13 listed", c["t"], f"{c['step']}'s click at {c['t']:.2f} s: the name of "
                           f"what's acted on, \"{name}\" beside the control, is {cut} at the click (on screen "
                           f"{x0:.0f}, {y0:.0f} to {x1:.0f}, {y1:.0f}): the shot shows the name beside the control, "
                           "even when the same name is on screen elsewhere (K13, R408)", step=c["step"], name=name))
    return out


# ------------------------------------------------------------------------------------------------ X8 typed text
X8_EVERY_S = 0.25        # the shown typing read this often (source s) ...
X8_MAX_READS = 12        # ... this many frames a step at most
X8_MIN_LETTERS = 4       # a fragment this long or more counts (OCR reads shorter bits of other words everywhere)
X8_PAD_PX = (300, 80)    # recording px: the typed box's reading area, the click target it is found from grown this
#                          much each side (03-B's p1.11 types into the sheet's tab, 50 px left of and 30 px above the
#                          menu's Rename that opened it)
X8_MATCH = 0.8           # a read word matches a stretch of a typed word at this difflib ratio (small tab text: OCR
#                          read 03-B's scrolled "ndition" as "nditid")


def _typed_box(plan, sid, by_id, targets):
    """The box the step types into: its own click target, else (typing into the box a click left active, `focused`)
    the click target of the last step before it that has one."""
    if sid in targets:
        return targets[sid]
    ids = list(by_id)
    if sid in ids:
        for prev in reversed(ids[:ids.index(sid)]):
            if prev in targets:
                return targets[prev]
    return None


def _shown_src(segs, a, b):
    """[(edit t, source t)] of the footage the edit shows from source a to b: each played clip's stretch inside it,
    sampled every X8_EVERY_S; a held frame inside it once."""
    out = []
    for s in segs:
        if s.get("type") == "hold":
            if a <= s.get("src_t", -1) <= b:
                out.append((s["t"], s["src_t"]))
            continue
        sp = s.get("speed") or 1.0
        lo, hi = max(a, s["src_in"]), min(b, s["src_in"] + s["dur"] * sp)
        x = lo
        while x <= hi:
            out.append((s["t"] + (x - s["src_in"]) / sp, x))
            x += X8_EVERY_S
    return out


def _piece_of(token, words, least):
    """(typed word, where in it the read token starts) for the stretch of a typed word the token best reads as
    (difflib ratio X8_MATCH or more, its own length and one either side), or None; the whole word gives where None."""
    import difflib
    t = token.lower().strip(".,;:'\"()[]|")
    if len(t) < least or not t.isalpha():
        return None
    best = None
    for w in words:
        lw = w.lower()
        if t == lw or difflib.SequenceMatcher(None, t, lw).ratio() >= 0.92:
            return (w, None)                          # the whole word (read whole, or nearly)
        for n in {len(t) - 1, len(t), len(t) + 1}:
            for i in range(0, max(0, len(lw) - n) + 1):
                if n < least or i + n > len(lw):
                    continue
                r = difflib.SequenceMatcher(None, t, lw[i:i + n]).ratio()
                if r >= X8_MATCH and (best is None or r > best[0] or (r == best[0] and i < best[2])):
                    best = (r, w, i, n)
    return None if best is None else (best[1], best[2])


def mid_fragment(token, words):
    """The typed word `token` is read from the middle of (not its start, not the whole of it), or None. A scrolled box
    shows "itional Formatt" where typing shows "Conditional Form" (read fuzzily: _piece_of)."""
    got = _piece_of(token, words, X8_MIN_LETTERS)
    return got[0] if got and got[1] else None


def start_fragment(token, words):
    """The typed word `token` is the start of, short of its whole ("Cond" of "Conditional"), or None."""
    t = token.lower().strip(".,;:'\"()[]|")
    if len(t) < 2 or not t.isalpha():
        return None
    exact = next((w for w in words if w.lower() != t and w.lower().startswith(t)), None)
    if exact or len(t) < X8_MIN_LETTERS:
        return exact
    got = _piece_of(token, words, X8_MIN_LETTERS)
    return got[0] if got and got[1] == 0 and len(t) < len(got[0]) - 1 else None


X8_CUT_S = 0.3           # the typing's shown footage stopping this long or more before its result is a cut over it


def _last_typing_shown(segs, a, end):
    """(edit t, source t) of the last frame the edit shows of the typing (source a to end) when the typing is cut short:
    its shown footage stops X8_CUT_S or more before the result and footage from the result on follows; else None."""
    last, later = None, False
    fr = 1 / 30
    for s in segs:
        if s.get("type") == "hold":
            continue
        sp = s.get("speed") or 1.0
        s0, s1 = s["src_in"], s["src_in"] + s["dur"] * sp
        if s0 < end - fr and s1 > a:                 # a played stretch of the typing
            hi = min(s1, end) - fr
            if last is None or hi > last[1]:
                last = (s["t"] + (hi - s0) / sp, hi)
        if s1 >= end:                                # footage from the result on (the text whole)
            later = True
    if last is None or not later or last[1] > end - X8_CUT_S:
        return None
    return last


def type_scroll(plan, by_id, run_dir, cache=None, times=None):
    """X8 (R407): typed text never jumps from part of a word to the whole of it. Where a box scrolls as it fills, a
    word is seen from its middle while it is typed ("atting" of "Conditional Formatting", 03-B's tab), and the typing
    should have been dropped (the step's `drop` from type0 to the result) so the text appears whole. For each typing
    step (action type, not a paste) whose typing (the take's type0 to its result, or type1 where no result comes
    after it: plan.beats on the run's log; the box stays scrolled from the last key until Enter shows it whole) the edit
    shows, the frames it shows are read (named_area.OcrCache, recording px; X8_EVERY_S apart, X8_MAX_READS at most) in
    the box typed into (_typed_box, X8_PAD_PX round it), and a word new since the frame before the typing that is a
    typed word's middle (mid_fragment) is listed: "X8 listed". And the jump itself: typing the edit cuts short
    (_last_typing_shown: its shown footage stops X8_CUT_S or more before the result, footage from the result on
    following) whose last shown frame holds part of a typed word (start_fragment: "Cond" of "Conditional") is listed
    too ("X8 listed", jump). The other half (the line over the typing frames what comes next, so the next move is
    short) stays the reviewer's. times: {step: {"type0", "type1", "result"}} (tests)."""
    from pipeline.edit import named_area as na
    if run_dir is None:
        raise ValueError("no run folder: the take's log and frames can't be read")
    if times is None:
        import json
        from pathlib import Path
        from pipeline.edit.plan import beats
        from pipeline.post.s1_report import load_log
        _, events = load_log(Path(run_dir))
        cal = json.loads((Path(run_dir) / "calibration.json").read_text(encoding="utf-8"))
        times = beats(events, lambda t: cal["offset_s"] + cal["scale"] * t)
    targets = {c["step"]: tuple(c["box"]) for c in plan.get("click_targets") or [] if c.get("box")}
    segs = plan.get("segments") or []
    jobs = []
    for sid, st in by_id.items():
        act = st.get("action") or {}
        text = act.get("text") or ""
        if act.get("type") != "type" or act.get("typing_mode") == "paste" or sum(ch.isalpha() for ch in text) < 4:
            continue
        b = times.get(sid) or {}
        if b.get("type0") is None or b.get("type1") is None:
            continue
        end = b["result"] if b.get("result") is not None and b["result"] >= b["type1"] else b["type1"] + X8_EVERY_S
        shown = _shown_src(segs, b["type0"] + 0.05, end - 0.05)   # the box stays scrolled from the last key to the
        #                                                         result (Enter shows the text whole)
        if not shown:
            continue                                  # the typing dropped: the text appears whole
        step_n = max(1, len(shown) // X8_MAX_READS + (len(shown) % X8_MAX_READS > 0))
        last = _last_typing_shown(segs, b["type0"] + 0.05, end)   # the typing cut short: its last frame shown
        jobs.append((sid, st, text, b["type0"], shown[::step_n][:X8_MAX_READS],
                     _typed_box(plan, sid, by_id, targets), last))
    if not jobs:
        return []
    cache = cache or na.OcrCache(run_dir, na.cache_dir(run_dir))
    want = sorted({max(0.0, j[3] - 0.3) for j in jobs} | {s for j in jobs for _, s in j[4]}
                  | {j[6][1] for j in jobs if j[6]})
    got = cache.words(want)
    out = []
    import re
    for sid, st, text, t0, shown, box, last in jobs:
        words = re.findall(r"[A-Za-z]+", text)
        area = None if box is None else (box[0] - X8_PAD_PX[0], box[1] - X8_PAD_PX[1], box[2] + X8_PAD_PX[0],
                                         box[3] + X8_PAD_PX[1])

        def inside(w):
            if area is None:
                return True
            cx, cy = w[1] + w[3] / 2, w[2] + w[4] / 2
            return area[0] <= cx <= area[2] and area[1] <= cy <= area[3]
        before = {w[0].lower() for w in got.get(na.OcrCache.key(max(0.0, t0 - 0.3))) or [] if inside(w)}
        for te, s in shown:
            hit = next(((w[0], whole) for w in got.get(na.OcrCache.key(s)) or [] if inside(w)
                        and w[0].lower() not in before and (whole := mid_fragment(w[0], words))), None)
            if hit:
                f = finding("type_scroll", "X8 listed", te,
                            f"{sid}'s typing (\"{text[:40]}\") shows \"{hit[0]}\", the middle of \"{hit[1]}\", at "
                            f"{te:.2f} s: the box scrolls as it fills, so a word jumps from part of it to the whole; "
                            "drop the typing (the step's drop from type0 to the result) so the text appears whole "
                            "(X8, R407)", step=sid, token=hit[0], word=hit[1])
                out.append(_waive(by_id, sid, "X8", f))
                break
        else:
            if last:                                  # the typing cut before its end: the last frame shown before
                te, s = last                          # the cut holds part of a word, the next the whole text
                part = next(((w[0], whole) for w in got.get(na.OcrCache.key(s)) or [] if inside(w)
                             and w[0].lower() not in before and (whole := start_fragment(w[0], words))), None)
                if part:
                    f = finding("type_scroll", "X8 listed", te,
                                f"{sid}'s typing (\"{text[:40]}\") is cut at {te:.2f} s on \"{part[0]}\", part of "
                                f"\"{part[1]}\", and the next shot has the text whole: typed text jumps from part of a "
                                "word to the whole of it; drop the typing from its start (the step's drop from type0) "
                                "so the text appears whole, or show it to a word's end (X8, R407)", step=sid,
                                token=part[0], word=part[1], jump=True)
                    out.append(_waive(by_id, sid, "X8", f))
    return out


# ------------------------------------------------------------------------------------------------ K10: off the screen
def click_off_screen(run_dir, plan, doc):
    """K10, R667 (job Q1; Y2's proposal 2: "a viewer can never see a click the camera has left; this case has no taste
    in it"): a click made off the screen (checks_r667.click_move's off-screen case: at the click, its point outside
    the frame, the camera having left it) stops the round's precheck, and so a plan-try. The step's
    `"lint": {"R667": "..."}` waives it with its reason (listed); on a passed video it is listed. round_lints'
    finding shape, `stop` set."""
    from pipeline.edit import checks_r667 as r667
    from pipeline.edit import round_lints as rl
    by_id = {s["id"]: s for s in (doc or {}).get("steps") or [] if s.get("id")}
    passed = rl._passed(plan, run_dir)
    out = []
    for f in r667.check_click_move(plan, by_id):
        if not f.get("off_screen"):
            continue
        waived = f["rule"] == "R667 waived"
        g = rl.finding("click_off_screen", "K10 waived" if waived else "K10 listed" if passed else "K10", f["t"],
                       f.get("step"), f["what"] + (" (a passed video: listed)" if passed and not waived else ""))
        g["stop"] = not (waived or passed)
        out.append(g)
    return out


# ------------------------------------------------------------------------------------------------ K9 in the precheck
def k9_precheck(nf, plan, doc, run_dir=None):
    """K9 (R275, R643): a value a zoomed line names, read on screen, that isn't in its step's `values`
    (checks.check_values_listed, run inside checks.check_named) stops the round's precheck, before any render, so
    check_value_labels can hold it to its row and column labels; on a passed video it is listed (R643, as R643's own
    stops), and the step's `"lint": {"K9": "..."}` waives it with its reason. nf: check_named's findings. Returns
    [(stop, line)] in the precheck's line form."""
    from pipeline.edit import round_lints as rl
    lint = {s["id"]: (s.get("lint") or {}) for s in (doc or {}).get("steps") or [] if s.get("id")}
    passed = rl._passed(plan, run_dir)
    out = []
    for f in nf or []:
        if f.get("check") != "values" or f.get("rule") != "K9":
            continue
        why = (lint.get(f.get("step")) or {}).get("K9")
        head = f"{(f.get('tc') or '') + ' ' if f.get('tc') else ''}"
        if why:
            out.append((False, f"{head}K9 waived: {f['what']} (waived by {f.get('step')}'s lint: {why})"))
        elif passed:
            out.append((False, f"{head}K9 listed: {f['what']} (a passed video: listed, R643)"))
        else:
            out.append((True, f"{head}K9: {f['what']}"))
    return out


# ------------------------------------------------------------------------------------------------ V4: shared step data
STEP_ID = __import__("re").compile(r"\bp\d+\.\d+[a-z]?\b")


def _whys(v):
    """Every `why` string inside a step's value (a speed_up or drop list, a dict)."""
    if isinstance(v, dict):
        return ([v["why"]] if isinstance(v.get("why"), str) else []) + [w for x in v.values() for w in _whys(x)]
    if isinstance(v, list):
        return [w for x in v for w in _whys(x)]
    return []


def shared_step_data(doc):
    """V4 (R61, R263: each part of the edit is its own entry, so a note changes that one entry; job Q1, Y2's proposal
    5): 22's make_steps.py gave 18 steps one `FASTER` list, and U2's change for p1.07 alone (from_s 0.4, its note in the
    `why`) changed all 18. Once written, steps that held one dict hold equal copies, so the sign read here is an entry
    meant for one step: the same value of one key (a speed_up, a drop, ...) in two or more steps, with a `why` in it
    that names a step id. Listed (a heuristic: a why may name another step on purpose), waived when any holder's
    `"lint": {"V4": "..."}` says why. round_lints' finding shape, `stop` False."""
    import json as _json
    from pipeline.edit import round_lints as rl
    groups = {}
    for st in (doc or {}).get("steps") or []:
        for k, v in st.items():
            if k in ("narration", "lint") or not isinstance(v, (dict, list)):
                continue
            named = sorted({m for w in _whys(v) for m in STEP_ID.findall(w)})
            if named:
                groups.setdefault((k, _json.dumps(v, sort_keys=True)), (named, []))[1].append(st)
    out = []
    for (k, _), (named, holders) in groups.items():
        if len(holders) < 2:
            continue
        ids = [s["id"] for s in holders]
        why = next(((s.get("lint") or {}).get("V4") for s in holders if (s.get("lint") or {}).get("V4")), None)
        what = (f"{len(ids)} steps ({', '.join(ids[:8])}{', ...' if len(ids) > 8 else ''}) hold one and the same "
                f"`{k}` entry, and its why names {', '.join(named)}: an entry meant for one step that a shared dict "
                "carried to the others? Give each step its own copy in the steps writer (copy.deepcopy), or say why "
                "in a step's lint (V4; Y2's proposal 5)")
        f = rl.finding("shared_step_data", "V4 waived" if why else "V4 listed", None, ids[0],
                       what + (f" (waived by the lint: {why})" if why else ""))
        f["stop"] = False
        out.append(f)
    return out


# ------------------------------------------------------------------------------------------------ the runners
def run(plan, by_id, want, overlays=None, run_dir=None):
    out = []
    for name, fn in (("draw_path", lambda: draw_path(plan)), ("drop_mark", lambda: drop_mark(plan)),
                     ("pointer_caption", lambda: pointer_caption(plan, by_id)),
                     ("repeat_speed", lambda: repeat_speed(plan, by_id)),
                     ("stands_in", lambda: stands_in(plan, by_id, overlays)),
                     ("name_beside", lambda: name_beside(plan, by_id, run_dir)),
                     ("type_scroll", lambda: type_scroll(plan, by_id, run_dir))):
        if name not in want:
            continue
        if name == "stands_in" and overlays is None:  # as checks_r675's card_ring: said, never a silent "none"
            out.append(finding(name, "X9 not run listed", None, "stands_in not run: no overlay round's layers were "
                               "read (run the checks with `overlays` too, and a round timed on this plan)"))
            continue
        try:
            got = fn()
            if name in ("draw_path", "drop_mark", "name_beside"):
                got = [_waive(by_id, f.get("step"), RULE[name], f) for f in got]
            out += got
        except Exception as e:                        # a listing: said, never silently skipped (V1)
            out.append(finding(name, f"{RULE[name]} not run listed", None, f"{name} not run: {type(e).__name__}: "
                               f"{str(e)[-200:]}"))
    return out


def precheck(run_dir, plan, doc, layers=None):
    """The same checks in the round's precheck (and so in a plan-try): round_lints' shape, each listed."""
    from pipeline.edit import round_lints as rl
    by_id = {s["id"]: s for s in (doc or {}).get("steps") or [] if s.get("id")}
    out = []
    for f in run(plan, by_id, set(NAMES), overlays=layers, run_dir=run_dir):
        g = rl.finding(f["check"], f["rule"], f["t"], f.get("step"), f["what"])
        g["stop"] = False
        out.append(g)
    return out
