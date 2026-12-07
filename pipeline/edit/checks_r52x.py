"""R520, R521, R524's measured checks (VIDEO_RULES P4, C2, K15, P16; David's review of the Tableau finals, 2026-11-07).
Run by the line check with the other measured checks (pipeline.edit.checks.run_edit), and on their own with

    python -m pipeline.edit.checks runs/<run_id> --only=box_cover,caption_over,zoom_back,drop_hold

  box_cover     P4, R520  a drawn box (a rect mark) on a list, rows or bars holds every item of it its line is about:
                          the OCR rows of the list the box frames (inside it, or the labels beside the bars it frames),
                          read on the frame it is drawn on, that run on past its top or bottom edge. Named rows outside
                          fail; a line that names none (it is about the list) fails when BOX_CONT_MIN rows or more run
                          on past one edge. A step's `cover_ok` ("why") waives it (a sorted list's top N, say)
  caption_over  C2, R521  every caption cue's box against each mark's drawn box while the mark is up (any line's), and
                          each dialog's box while it is up (the plan's `wholes` and `about` entries that are dialogs):
                          over a mark fails; partly over a dialog fails where some caption spot (the planner's nine,
                          and R521's three and four line wraps at the sides) stays clear of both through the cue, and is
                          listed ("C2 listed") where none does (R521: then a partial cover is accepted). C11 (R625):
                          a cue over the words of its subject (a dialog, or an `about` box) on the recording, past
                          a word's middle, fails ("C2 text") where a spot clears them (check_caption_text); C12
                          (R625): a refused pin is listed with what it would have covered (pin_refusals)
  zoom_back    K15, R524 a zoom followed within ZOOM_BACK_S (a zoom in: ZOOM_IN_BACK_S, 4 s, widened 2026-11-09) by
                          a move the other way that undoes under ZOOM_BACK_SHARE of it, toward the same view (one
                          target, two moves). A fuller reversal that quick is R509's blip: listed
  drop_hold     K15, P16  a pan or zoom that starts after a drag's press and before its drop has landed (the drop
                          not seen landing) fails; one starting within the house hold after the drop (DROP_HOLD_S,
                          edit_settings zoom.drop_hold_s) is listed, as is a zoom out under way at the drop that keeps
                          the drop point in view throughout

And the checks David's review of 2026-11-09 14:08 showed missing (research/reviews/tj1_david_20261109_1408/build/
checks/RESULTS.md):
  zoom_stutter  K6        two zooms the same way with under 1.0 s still between (camera_churn.stutters)
  mark_then_move K16, R540 a pan or zoom starting before a drawn mark's draw end plus about 1.0 s (not a click
                          target's mark: P6, K10)
  subject_beat  S15, R540 a step marked `"beat": "subject"` with under 1.0 s of silence heard before its line
  mark_dup      P1        two marks on one box (IoU over 0.7), up at once or in the same step

Listed findings carry " listed" (or " waived") in their rule: the line check makes no marker of them (checks/report.md
shows them). A check that raises gives "<rule> not run", which the line check stops on (Fable 2026-11-09, #7a).
Calibration and what each found on the Tableau finals: research/reviews/tj1_batch_20261107/checks/PROGRESS.md.
"""
import json
import math
import os
import re
import shutil
import subprocess
from pathlib import Path

from pipeline.config import ROOT
from pipeline.edit import camera as cam

# ---------------------------------------------------------------------------------------------- house values
DROP_HOLD_S = 0.8            # K15, P16 (R524): the camera holds this long after a drop lands before it moves on
ZOOM_BACK_S = 1.5            # K15 (R524): a move the other way starting within this of a zoom's end is its second move
ZOOM_IN_BACK_S = 4.0         # K15 widened (David 2026-11-09 14:08, 04-B r2 01:23: held 1.6 s, then out): after a zoom IN
ZOOM_BACK_SHARE = 0.9        # and "a little": it undoes under this share of the zoom (log scale; was 0.5, 04-B's 62%
                             # passed as a blip); a fuller return is R509's blip, listed
ZOOM_MIN = 0.05              # a zoom: its scale changes by at least this (log, about 5%)
PAN_ZOOM = 0.01              # a move whose scale changes under this share is a pan (03-D 00:53: 1.184x to 1.185x)
ONE_TARGET = 0.5             # the two moves' end views share at least this much of the smaller: one target
BOX_CONT_MIN = 2             # P4 (R520): rows of the framed list running on past one edge of its box (a header is one)
BOX_IN_MIN = 3               # the box holds at least this many of the list's rows (fewer: it frames items, not a list)
BOX_BESIDE_PX = 400          # labels whose right edge sits within this left of the box: the rows of the bars it frames
BARS_SHARE = 0.7             # where this share of the rows inside its height are filled from label to box (their bars)
BAR_FILL = 0.6               # a row is filled where this share of the strip's pixels differ from the page by BAR_DIFF
BAR_DIFF = 25                # (0-255 grey)
LIST_MIN = 4                 # a list: at least this many rows aligned at one edge, evenly spaced
PITCH_TOL = 0.35             # evenly: each gap within this share of the list's median gap
MARK_PAD_PX = 4              # an arrow's stroke either side of its line (output px)
COVER_DEPTH_PX = 6           # a caption covers a mark's box when they overlap this far both ways (the cue's box is
                             # the planner's estimate, checks.cue_box: a touch at the edge isn't a cover)
STEP_S = 0.2                 # caption_over samples each cue this often
COVER_SAMPLES = 2            # and a cover holds over this many samples in a row


def finding(check, rule, t, what, **more):
    from pipeline.edit.checks import finding as f
    return f(check, rule, t, what, **more)


def tc(t):
    from pipeline.edit.checks import tc as f
    return f(t)


def _box(m):
    a, c = m["from"], m["to"]
    return (min(a["x"], c["x"]), min(a["y"], c["y"]), max(a["x"], c["x"]), max(a["y"], c["y"]))


def _screen(keys, t, b, W, H, pad=0.0):
    (x0, y0), (x1, y1) = cam.to_screen(keys, t, (b[0], b[1]), W, H), cam.to_screen(keys, t, (b[2], b[3]), W, H)
    return (x0 - pad, y0 - pad, x1 + pad, y1 + pad)


def _inter(a, b):
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _in_view(b, W, H):
    return b[2] > 0 and b[0] < W and b[3] > 0 and b[1] < H


def _seg_hits_box(p, q, b):
    """The segment p-q crosses box b (Liang-Barsky)."""
    (x0, y0), (x1, y1) = p, q
    dx, dy = x1 - x0, y1 - y0
    lo, hi = 0.0, 1.0
    for pk, qk in ((-dx, x0 - b[0]), (dx, b[2] - x0), (-dy, y0 - b[1]), (dy, b[3] - y0)):
        if abs(pk) < 1e-12:
            if qk < 0:
                return False
            continue
        r = qk / pk
        if pk < 0:
            lo = max(lo, r)
        else:
            hi = min(hi, r)
        if lo > hi:
            return False
    return True


def _view(keys, t, W, H):
    """The source-frame box the camera shows at edit time t."""
    s, cx, cy = cam.cam_at(keys, t, W, H)
    return (cx - W / 2 / s, cy - H / 2 / s, cx + W / 2 / s, cy + H / 2 / s)


def _inside(p, v):
    return v[0] <= p[0] <= v[2] and v[1] <= p[1] <= v[3]


# ------------------------------------------------------------------------------------------------ camera moves
def camera_moves(keys, eps=1e-4):
    """The camera's moves, each a dict {t0, t1, k0, k1, dir}: consecutive keyframe pairs that change the view, joined
    while they run on without a hold and keep one zoom direction (dir: +1 in, -1 out, 0 a pan, its scale changing
    under PAN_ZOOM; a pan run on from a zoom joins it). A hold, however short, or a change of zoom direction starts a new move."""
    keys = sorted(keys or [], key=lambda k: k["t"])
    out = []
    for a, b in zip(keys, keys[1:]):
        if b["t"] - a["t"] < 1e-4 or (abs(a["s"] - b["s"]) <= eps and abs(a["x"] - b["x"]) <= eps
                                       and abs(a["y"] - b["y"]) <= eps):
            continue
        ds = b["s"] - a["s"]
        d = 0 if abs(ds) <= PAN_ZOOM * a["s"] else (1 if ds > 0 else -1)   # a hair of zoom on a pan is a pan
        last = out[-1] if out else None
        if last and abs(last["t1"] - a["t"]) < 1e-4 and (d == 0 or last["dir"] in (0, d)):
            last["t1"], last["k1"] = b["t"], b
            last["dir"] = last["dir"] or d
        else:
            out.append({"t0": a["t"], "t1": b["t"], "k0": a, "k1": b, "dir": d})
    return out


def _kind(m):
    return "zoom in" if m["dir"] > 0 else "zoom out" if m["dir"] < 0 else "pan"


# --------------------------------------------------------------------------------------------- zoom_back (K15)
NEW_LINE_AHEAD_S = 0.5       # K15 widened: the line the second move serves is the one playing this long after it ends


def _line_at(plan, t):
    """The narration entry playing at edit time t, or the last one started before it (None before the first)."""
    last = None
    for n in plan.get("narration") or []:
        if n["start"] <= t + 1e-6:
            last = n
    return last


def check_zoom_back(plan):
    """K15 (R524; Box-and-Whisker round 2, 02:27 to 02:28: 1.31x in to 2.2x, then 0.03 s later back out to 2.15x): a
    zoom (its scale changes by ZOOM_MIN or more) followed within ZOOM_BACK_S of its end by a move the other way that
    undoes under ZOOM_BACK_SHARE of it, toward the same view (the end views share ONE_TARGET of the smaller): one
    target, two moves; it should go straight there. A fuller reversal within ZOOM_BACK_S is R509's blip, which the
    planner folds where it can: listed, not failed.

    Widened after David's review of 2026-11-09 14:08 (04-B r2 01:23 to 01:25: in to 2.2x, held 1.6 s, out to 1.35x,
    "We should only zoom in to the point where we are at 125 instead of the current double zoom"): a zoom IN is
    looked at for ZOOM_IN_BACK_S (4 s, K15's "never in and then a little back out"), and "a little" is any partial
    reversal, under ZOOM_BACK_SHARE (0.9; was 0.5, which called 04-B's 62% a blip). A zoom out keeps ZOOM_BACK_S.
    Past ZOOM_BACK_S, "no new target named": where the line playing just after the second move (NEW_LINE_AHEAD_S on)
    isn't the one playing at the zoom's end, the second move serves a new line's target, and it is listed instead
    (Field Name's box at 02-A 01:10, the result of a drag at 01-B 00:33). The line at the zoom's end is taken
    NEW_LINE_AHEAD_S on too (Fable 2026-11-09, #2): the camera lands on or just before its line's first word, so
    the line playing at its very end is often the one before, which made the zoom's own line look new.

    Each zoom is paired with the next zoom, pans skipped (Fable #4: with 4 s to look in, a pan between the zoom in
    and its partial zoom out hid the pair); "one target" is still measured on the two end views.

    Not counted: R345's move too far to pan, out to the rest view, held and back in (camera.too_far between the zoom
    out's start and the zoom in's end, at the plan's far_rest or level, as R569's one_move_pairs skips it): R675 (5),
    David 2026-12-04, "R345 stands; every other change of view is one move"."""
    W, H = plan["width"], plan["height"]
    z = (plan.get("settings") or {}).get("zoom") or {}
    within_out = z.get("zoom_back_s", ZOOM_BACK_S)
    within_in = max(within_out, z.get("zoom_in_back_s", ZOOM_IN_BACK_S))
    out = []
    mv = [m for m in camera_moves(plan.get("camera")) if m["dir"]]     # zooms only: a pan between doesn't part them
    rest = z.get("far_rest") or z.get("level")                          # R345's rest (camera.far_rest_of)
    for a, b in zip(mv, mv[1:]):
        within = within_in if a["dir"] > 0 else within_out
        if a["dir"] == b["dir"] or b["t0"] - a["t1"] > within + 1e-6:
            continue
        if rest and a["dir"] < 0 and b["dir"] > 0 and cam.too_far(a["k0"], b["k1"], rest, W, H):
            continue                                  # R345 (R675 (5)): too far to pan, out to the rest, held and back
            #                                           in: R345's one way there, not two moves to one target (as R569)
        la = math.log(a["k1"]["s"] / a["k0"]["s"])
        lb = math.log(b["k1"]["s"] / b["k0"]["s"])
        if abs(la) < ZOOM_MIN:
            continue
        va, vb = cam.view_of(a["k1"], W, H), cam.view_of(b["k1"], W, H)
        one = _inter(va, vb) / max(1.0, min(_area(va), _area(vb)))
        share = abs(lb) / abs(la)
        what = (f"{_kind(a)} {a['k0']['s']:.2f}x to {a['k1']['s']:.2f}x ({a['t0']:.2f} to {a['t1']:.2f}s), then "
                f"{b['t0'] - a['t1']:.2f}s later {_kind(b)} to {b['k1']['s']:.2f}x ({b['t0']:.2f} to {b['t1']:.2f}s)")
        new = None
        if b["t0"] - a["t1"] > within_out + 1e-6:     # the widened stretch: a new line naming the next target
            la_ = _line_at(plan, a["t1"] + NEW_LINE_AHEAD_S)    # the zoom's own line, landed on just before it
            lb_ = _line_at(plan, b["t1"] + NEW_LINE_AHEAD_S)
            new = lb_ if lb_ is not None and lb_ is not la_ else None
        if share < ZOOM_BACK_SHARE and one >= ONE_TARGET and new is not None:
            out.append(finding("zoom_back", "K15 listed", a["t0"], f"{what}: undoes {share:.0%} of it, but a new "
                               f"line ({new['step']}) names the next target (R524, widened 2026-11-09)",
                               share=round(share, 3), shared=round(one, 3)))
        elif share < ZOOM_BACK_SHARE and one >= ONE_TARGET:
            out.append(finding("zoom_back", "K15", a["t0"], f"{what}: one target, two moves (it undoes {share:.0%} of "
                               f"the zoom, the views {one:.0%} shared); one zoom should go straight to the view "
                               "(R524)", share=round(share, 3), shared=round(one, 3)))
        elif share >= ZOOM_BACK_SHARE:
            out.append(finding("zoom_back", "K15 listed", a["t0"], f"{what}: undoes {share:.0%} of it within "
                               f"{within:g} s (R509's blip, R524)", share=round(share, 3), shared=round(one, 3)))
    return out


# --------------------------------------------------------------------------------------------- drop_hold (K15)
def drops(plan):
    """Each drag's (step, press t, drop t, drop point in source px or None): the plan's click targets with an `until`
    (a drag's strip, held to just after its drop: plan.target_until), the drop being the end of the carry, the pointer
    move that starts at the press with no gesture (else the target's until less 0.5 s)."""
    cur = plan.get("cursor") or {}
    clicks = {c["step"]: c for c in cur.get("clicks") or []}
    moves = cur.get("moves") or []
    out = []
    for ct in plan.get("click_targets") or []:
        if ct.get("until") is None:
            continue
        c = clicks.get(ct["step"])
        carry = next((m for m in moves if c and m["step"] == ct["step"] and abs(m["t0"] - c["t"]) < 0.02
                      and not m.get("gesture")), None)
        drop_t = carry["t1"] if carry else ct["until"] - 0.5
        at = (carry["to"]["x"], carry["to"]["y"]) if carry else None
        out.append((ct["step"], c["t"] if c else drop_t, drop_t, at))
    from pipeline.edit import m07
    if m07.on():                                      # loop build 5a: the drop lands at the release, after the step's
        wig = drop_wiggles(plan)                      # drop_wiggle_s (06-B r1 01:22, 06-C r2 01:35: the camera left
        out = [(s, p, d + _edit_dur(plan, d, wig.get(s, 0.0)), a) for s, p, d, a in out]   # 0.8 s after the
    return out                                        # pointer's arrival, as the pill was let go)


def drop_wiggles(plan):
    """Loop build 5a (K15): each drag step's action.drop_wiggle_s, plus its drop_dwell_s (loop build 5c: runner.up
    holds the button still at the drop point that long first) (runner: the real pointer circles over the drop
    target, the button held, for that long before the release; the drawn pointer rests at the drop point meanwhile),
    {step: source s}: the plan's click_targets' own (the planner writes it there under AIDV_M07_CHECKS), else the
    exercise's step list (the run's runlog names the exercise, the plan its steps file). {} where neither reads."""
    got = {c["step"]: c["drop_wiggle_s"] for c in plan.get("click_targets") or [] if c.get("drop_wiggle_s")}
    if got or not plan.get("run_id"):
        return got
    try:
        head = json.loads((ROOT / "runs" / plan["run_id"] / "runlog.jsonl").open(encoding="utf-8").readline())
        doc = json.loads((ROOT / "exercises" / head["exercise"] / plan.get("steps_file", "steps_full.json"))
                         .read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    return {s["id"]: float((s.get("action") or {}).get("drop_wiggle_s") or 0)    # the dwell before it too (loop
            + float((s.get("action") or {}).get("drop_dwell_s") or 0)             # build 5c: runner.up dwells,
            for s in doc.get("steps") or []                                       # wiggles, then lets go)
            if (s.get("action") or {}).get("drop_wiggle_s") or (s.get("action") or {}).get("drop_dwell_s")}


def _edit_dur(plan, t, src_s):
    """src_s source seconds as edit seconds at edit time t (a sped-up segment plays them faster)."""
    if not src_s:
        return 0.0
    seg = next((s for s in plan.get("segments") or [] if s["t"] <= t < s["t"] + s.get("dur", 0)), None)
    return src_s / max(1e-6, (seg or {}).get("speed", 1.0) or 1.0)


def check_drop_hold(plan):
    """K15, P16 (R524; Bar-in-Bar round 2, 00:45: the pan down from Rows began 0.57 s before Dest Region landed there;
    00:53 to 00:56: the zoom in began 0.08 s before Taxi In landed on Columns): no pan or zoom starts after a drag's
    press and before its drop has landed and held the house hold (DROP_HOLD_S; edit_settings zoom.drop_hold_s).

    Fails: a move starting before the drop that is still under way at it, or that leaves the drop point out of its
    view (the drop isn't seen landing). Listed ("K15 listed"): a move starting within the hold after the drop, and a
    zoom out under way at the drop that keeps the drop point in view all through it. A move that ends before the drop
    with the drop point in view has got there first and is passed."""
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    fps = plan.get("fps", 30)
    hold = ((plan.get("settings") or {}).get("zoom") or {}).get("drop_hold_s", DROP_HOLD_S)
    mv = camera_moves(keys)
    from pipeline.edit import m07
    if m07.on():                                      # loop build 5a: the hold fails (K15's 9 blind stops)
        return _drop_hold_m07(plan, drops(plan), mv, hold)
    out = []
    for step, press, drop, at in drops(plan):
        for m in mv:
            if m["t0"] < press - 1.0 / fps or m["t0"] >= drop + hold - 1e-6:
                continue
            when = f"({m['t0']:.2f} to {m['t1']:.2f}s, {m['k0']['s']:.2f}x to {m['k1']['s']:.2f}x)"
            seen = [at is None or _inside(at, _view(keys, t, W, H)) for t in (m["t0"], min(drop, m["t1"]), m["t1"])]
            if m["t0"] < drop - 1e-6:
                if m["t1"] <= drop - 1.0 / fps + 1e-6 and seen[2]:
                    continue                              # there before the drop, the drop point in view
                if m["dir"] < 0 and all(seen):
                    out.append(finding("drop_hold", "K15 listed", m["t0"], f"{step}: a zoom out {when} is under way as "
                                       f"the drop lands ({drop:.2f}s), the drop point in view all through it (R524)",
                                       step=step, drop=round(drop, 3), before=round(drop - m["t0"], 3)))
                    continue
                lost = "" if seen[2] else ", and the drop point ends outside the view"
                out.append(finding("drop_hold", "K15", m["t0"], f"{step}: a {_kind(m)} {when} starts "
                                   f"{drop - m['t0']:.2f}s before the drop lands ({drop:.2f}s){lost}: the drop should "
                                   f"be seen landing and held {hold:g} s before the camera moves (R524)", step=step,
                                   drop=round(drop, 3), before=round(drop - m["t0"], 3)))
            else:
                out.append(finding("drop_hold", "K15 listed", m["t0"], f"{step}: a {_kind(m)} {when} starts "
                                   f"{m['t0'] - drop:.2f}s after the drop lands ({drop:.2f}s), inside the {hold:g} s "
                                   "hold (R524)", step=step, drop=round(drop, 3), after=round(m["t0"] - drop, 3)))
    return out


HOLD_TOL_S = 1e-3   # loop build 5c (5a review MUST-FIX 1): camera.wait_for_rings writes a held move's key at
#                     round(drop + hold, 4), which can round down by up to 0.00005 s (a wiggle in a sped-up segment:
#                     0.6 / 1.37); the planner's own held move then read as "inside the hold" (100 of 200 cases)


def _drop_hold_m07(plan, drop_list, mv, hold):
    """K15 as loop build 5a reads it (AIDV_M07_CHECKS=1; GOLDFISH_r1 finding 2: 9 stops, the check only listed): the
    drop is seen landing, then the camera holds `hold` s. Fails: a pan or zoom under way at the drop (whenever it
    started: 03-C r7 01:05, 06-B r1 01:22 and 02:07, 06-C r2 01:35 were zooms out already moving as the pill landed,
    passed before as "the drop point in view"), one starting after the press that leaves the drop point out of its
    view, and one starting inside the hold after the drop. Passed: a move done the frame before the drop with the
    drop point in its end view (it got there first). The voice isn't part of it: the planner's hold
    (camera.hold_after_drops) delays the camera, never the next line (S14 stays as it is)."""
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    f = 1.0 / plan.get("fps", 30)
    out = []
    for step, press, drop, at in drop_list:
        for m in mv:
            under = m["t0"] < drop - 1e-6 < m["t1"] - f
            after_press = press - f <= m["t0"] < drop + hold - HOLD_TOL_S
            if not (under or after_press):
                continue
            when = f"({m['t0']:.2f} to {m['t1']:.2f}s, {m['k0']['s']:.2f}x to {m['k1']['s']:.2f}x)"
            seen_end = at is None or _inside(at, _view(keys, m["t1"], W, H))
            if m["t1"] <= drop - f + 1e-6:
                if seen_end:
                    continue                              # there before the drop, the drop point in view
                out.append(finding("drop_hold", "K15", m["t0"], f"{step}: a {_kind(m)} {when} ends before the drop "
                                   f"({drop:.2f}s) with the drop point outside the view: the drop isn't seen landing "
                                   "(R524)", step=step, drop=round(drop, 3), before=round(drop - m["t0"], 3)))
            elif m["t0"] < drop - 1e-6:
                out.append(finding("drop_hold", "K15", m["t0"], f"{step}: a {_kind(m)} {when} is under way as the "
                                   f"drop lands ({drop:.2f}s), {drop - m['t0']:.2f}s after it set off: the drop should "
                                   f"be seen landing and held {hold:g} s before the camera moves (R524)", step=step,
                                   drop=round(drop, 3), before=round(drop - m["t0"], 3)))
            else:
                out.append(finding("drop_hold", "K15", m["t0"], f"{step}: a {_kind(m)} {when} starts "
                                   f"{m['t0'] - drop:.2f}s after the drop lands ({drop:.2f}s), inside the {hold:g} s "
                                   "hold (R524)", step=step, drop=round(drop, 3), after=round(m["t0"] - drop, 3)))
    return out


# ------------------------------------------------------------------------------------------ caption_over (C2)
DIALOG_WORDS = re.compile(r"\b(?:dialog|dialogue|window|pop-?up|wizard)\b", re.I)


def dialog_boxes(plan):
    """The dialogs on screen, [(t0, t1, source box, what, step)]: the plan's `wholes` that are dialogs (K14's `dialog`
    box where the shot keeps only its top, else a whole whose `what` names a dialog, from when it is shown to its end)
    and the `about` boxes that name one."""
    from pipeline.edit import zoom as zoom_
    b5c = zoom_.b5c_on()                               # loop build 5e: as the caption placer reads a whole R565 cut
    out = []                                           # short (shown whole first) or narrowed (plan.py's subjects):
    for w in plan.get("wholes") or []:                 # up to its old end, its whole box (the dialog is still there)
        if w.get("dialog") or DIALOG_WORDS.search(w.get("what") or ""):
            t1 = (w.get("r565_t1") or w["t1"]) if b5c else w["t1"]
            box = w.get("dialog") or (w.get("r565_box") if b5c else None) or w["box"]
            out.append((w.get("shown", w["t0"]), t1, tuple(box), w.get("what") or "a dialog", w["step"]))
    for a in plan.get("about") or []:
        if not a.get("room") and DIALOG_WORDS.search(a.get("what") or ""):
            out.append((a["t0"], a["t1"], tuple(a["box"]), a["what"], a["step"]))
    return out


DIALOG_MAX_FRAC = 0.6        # a dialog's measured box: at most this share of the frame
DIALOG_HOLDS = 0.8           # and holding at least this share of the plan's box for it


def _src_frame(run, src_t, fps, cache):
    """The source frame at src_t (RGB float array), cached in `cache` (pipeline.edit.appear.frame's, elsewhere)."""
    import numpy as np
    from PIL import Image
    from pipeline.config import tool
    cache.mkdir(parents=True, exist_ok=True)
    png = cache / f"{int(round(src_t * fps)):06d}.png"
    if not png.exists():
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{max(0.0, src_t):.3f}", "-i",
                        str(Path(run) / "raw.mp4"), "-frames:v", "1", str(png)], check=True)
    return np.asarray(Image.open(png).convert("RGB")).astype(np.float32) if png.exists() else None


def dialog_extent(run, plan, t_shown, box, cache):
    """The whole dialog round a plan box that holds only part of it (K14 keeps a tall dialog's title and the part
    worked in; Bullet's Reference Line dialog ran on below its "Scope and Line settings" box, under the caption at
    01:56): what appeared (pipeline.edit.appear's measure: the change the page's shade factor doesn't explain) between
    just before the last click before t_shown and 0.5 s after it, in source px. The plan's box where the measure
    finds nothing that holds it."""
    import numpy as np
    from pipeline.edit import appear
    from pipeline.edit.linecheck import src_at
    fps = plan.get("fps", 30)
    clicks = [c["t"] for c in (plan.get("cursor") or {}).get("clicks") or [] if c["t"] <= t_shown + 1e-6]
    if not clicks:
        return box
    a = _src_frame(run, src_at(plan, max(0.0, clicks[-1] - 0.1))[0], fps, cache)
    b = _src_frame(run, src_at(plan, t_shown + 0.5)[0], fps, cache)
    if a is None or b is None:
        return box
    la, lb = a.mean(axis=2), b.mean(axis=2)
    bright = la > 120
    k = float(np.median(lb[bright] / la[bright])) if bright.any() else 1.0
    got, _ = appear.largest_box(np.abs(b - k * a).max(axis=2) > appear.TOL)
    H, W = a.shape[:2]
    if got is None or _area(got) > DIALOG_MAX_FRAC * W * H or _inter(got, box) < DIALOG_HOLDS * _area(box):
        return box
    return (min(got[0], box[0]), min(got[1], box[1]), max(got[2], box[2]), max(got[3], box[3]))


def dialog_up_test(run, plan, dialogs, cache):
    """up(i, t): dialog i (of dialogs) is still on screen at edit time t: its title strip (the top
    dialogs.TITLE_MIN_PX of its box, source px) reads as it did 0.5 s after it was shown (mean difference under
    dialogs.SAME_TOL). A plan's `whole` lasts to its camera's next shot, which may come after the dialog closed
    (Box-and-Whisker round 2: the X clicked at 02:43.1, the whole held to 02:46.8)."""
    import numpy as np
    from pipeline.edit import dialogs as dl
    from pipeline.edit.linecheck import src_at
    fps = plan.get("fps", 30)
    memo, refs = {}, {}

    def strip(i, t):
        t0, t1, b, what, s = dialogs[i]
        f = _src_frame(run, src_at(plan, t)[0], fps, cache)
        if f is None:
            return None
        y0, y1 = int(max(0, b[1])), int(min(f.shape[0], b[1] + dl.TITLE_MIN_PX))
        return f[y0:y1, int(max(0, b[0])):int(min(f.shape[1], b[2]))].mean(axis=2)

    def up(i, t):
        key = (i, round(t * 5) / 5)
        if key not in memo:
            if i not in refs:
                refs[i] = strip(i, dialogs[i][0] + 0.5)
            a, b = refs[i], strip(i, key[1])
            memo[key] = (a is None or b is None or a.shape != b.shape or a.size == 0
                         or float(np.abs(a - b).mean()) < dl.SAME_TOL)
        return memo[key]
    return up


def mark_spans(plan):
    """Each drawn mark while it is up (its draw to its fade), [(t0, t1, kind, [source boxes] or a segment for an
    arrow, label)]."""
    out = []
    for ly in (plan.get("marks") or {}).get("layers") or []:
        t0, t1 = ly["draw0"], ly["fade0"]                 # from its draw to its fade (fading out, it is leaving)
        label = f"the {ly['kind']} mark of {ly['step']}"
        if ly["kind"] == "arrow":
            out.append((t0, t1, "arrow", ((ly["from"]["x"], ly["from"]["y"]), (ly["to"]["x"], ly["to"]["y"])), label))
        else:
            out.append((t0, t1, ly["kind"], [_box(ly)] + [_box(e) for e in ly.get("extra") or []], label))
    return out


def _mark_hit(keys, t, cb, kind, geom, W, H):
    if kind == "arrow":
        p, q = cam.to_screen(keys, t, geom[0], W, H), cam.to_screen(keys, t, geom[1], W, H)
        return _seg_hits_box(p, q, (cb[0] - MARK_PAD_PX, cb[1] - MARK_PAD_PX, cb[2] + MARK_PAD_PX, cb[3] + MARK_PAD_PX))
    return any(_depth(cb, _screen(keys, t, b, W, H)) >= COVER_DEPTH_PX for b in geom)


def _depth(a, b):
    """How far boxes a and b overlap: the smaller of the overlap's width and height (0 when apart)."""
    return max(0.0, min(min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])))


def planner_clear(plan, run=None):
    """For a cue, a test of a caption spot by the planner's own measure (plan.keep_clear and spot_clear, as
    checks.check_caption_moves reads it: click targets, the lines' marks, what they are about, dialogs, overlays,
    click rings, a cursor that stays), so a spot this check calls free is one the planner could have taken. With the
    run, a soft region blank on the recording under the spot doesn't block it (build 2b, plan.blank_under)."""
    from pipeline.edit import plan as planner
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    style = dict(plan["settings"]["captions"], **plan["captions"].get("style", {}))
    targets = {c["step"]: tuple(c["box"]) for c in plan.get("click_targets") or []}
    until = {c["step"]: c["until"] for c in plan.get("click_targets") or [] if c.get("until") is not None}
    ko = plan.get("caption_keep_out")
    if ko:
        subjects, cards = [tuple(x) for x in ko["subjects"]], [tuple(x) for x in ko["cards"]]
    else:
        subjects = ([(w["t0"], w["t1"], w.get("dialog", w["box"]), "soft") for w in plan.get("wholes") or []]
                    + [(a["t0"], a["t1"], a["box"]) for a in plan.get("about") or [] if not a.get("room")])
        cards = []
    lines = [(n["start"], n["start"] + n["length"], n["step"]) for n in plan.get("narration") or []]
    cur = plan.get("cursor") or {}
    stay = max(1, int(round(style.get("cursor_stay_s", 0.0) / 0.1)))
    changed = {}
    for c0, c1, tc_, b, share in (ko or {}).get("changes") or []:
        changed.setdefault((round(c0, 3), round(c1, 3)), []).append((tc_, b, share))
    blank = None
    if run is not None:
        try:
            blank = planner.blank_under(Path(run), plan["segments"], keys, W, H, style)
        except Exception:                             # no recording: soft regions block as before
            blank = None

    def for_cue(c):
        try:
            hard, soft, cursor = planner.keep_clear(c["start"], c["end"], cur.get("moves") or [],
                                                    cur.get("clicks") or [], targets, plan["marks"]["layers"], keys,
                                                    (W, H), subjects, cards, lines, until,
                                                    planner.changes_for(changed, c["start"], c["end"]))
        except Exception:                             # an older plan the planner can't read: marks and dialogs only
            return lambda sp: True
        return lambda sp: planner.spot_clear(sp, hard, [r for r in soft if not (
            blank and planner._overlaps(planner.spot_box(sp), r) and blank(sp, r, c["start"], c["end"]))], cursor, stay)

    def soft_under(c, sp):
        """Build 2b: the soft regions (the line's subject, a dialog) under spot sp that aren't blank there."""
        try:
            _, soft, _ = planner.keep_clear(c["start"], c["end"], cur.get("moves") or [], cur.get("clicks") or [],
                                            targets, plan["marks"]["layers"], keys, (W, H), subjects, cards, lines,
                                            until, planner.changes_for(changed, c["start"], c["end"]))
        except Exception:
            return []
        b = planner.spot_box(sp)
        return [r for r in soft if planner._overlaps(b, r) and not (blank and blank(sp, r, c["start"], c["end"]))]
    def keep(c):
        """C12 (R625): the planner's keep-out for a cue, (hard, soft, cursor samples), rebuilt from the plan; each
        box says what it is and when it applies (plan.Why)."""
        return planner.keep_clear(c["start"], c["end"], cur.get("moves") or [], cur.get("clicks") or [], targets,
                                  plan["marks"]["layers"], keys, (W, H), subjects, cards, lines, until,
                                  planner.changes_for(changed, c["start"], c["end"]))
    for_cue.soft_under = soft_under
    for_cue.has_blank = blank is not None
    for_cue.keep = keep
    for_cue.stay = stay
    return for_cue


def caption_spots_r521(text, settings, frame):
    """The planner's nine spots (plan.caption_spots) and, at the four corners and the two middle sides, the text
    wrapped to three and four lines (R521: a caption may run three or four lines to fit a free corner)."""
    from pipeline.edit import plan as planner
    spots = list(planner.caption_spots(text, settings, frame))
    flat = " ".join(text.split())
    longest = max((len(w) for w in flat.split()), default=1)
    for n in (3, 4):
        chars = max(longest, math.ceil(len(flat) / n) + 2)
        st = dict(settings, off_centre_max_chars=chars, off_centre_max_lines=n)
        spots += [s for s in planner.caption_spots(text, st, frame) if s[0] not in ("bottom-centre", "top-centre",
                                                                                    "middle-centre")
                  and s[5].count("\n") + 1 <= n]
    for chars in planner.NARROWER:                    # build 2b: the planner's narrower side wraps too (C3, round 2's
        st = dict(settings, off_centre_max_chars=chars, off_centre_max_lines=planner.NARROWER_LINES)   # S3 18)
        spots += [s for s in planner.caption_spots(text, st, frame) if not s[0].endswith("centre")]
    return spots


def split_halves(c):
    """R557: the cue's two halves [(text, start, end)] at its natural break nearest the middle, or None where it has
    none: plan.split_cut, the planner's own (each half SPLIT_MIN_CHARS and SPLIT_MIN_S at least; build 2c, Fable 2b
    #8). A plan carries no word times, so the halves are timed by characters here."""
    from pipeline.edit import plan as planner
    return planner.split_cut(c)


def check_caption_over(plan, step=STEP_S, run=None, out_dir=None):
    """C2 (R521; Bullet round 2, 00:43, a top-left caption over the box drawn round the empty sheet, and 01:56, a
    bottom-right one over the Reference Line dialog; Bar-in-Bar round 2, 01:44, 02:38 and 02:48, top-left captions over
    the boxes round the chart): each cue's box (checks.cue_box) against every drawn mark while it is up, from its draw
    to the end of its fade, whatever line it belongs to (R182 holds a caption off its own line's marks; R521 off any),
    and against each dialog's box while it is up, sampled every `step` s through the camera. Over a mark fails. Partly
    over a dialog fails where a caption spot stays clear of every mark and dialog through the cue (it names them),
    and is listed where none does (R521: then a partial cover is accepted; Box-and-Whisker round 2, 02:43). With the
    run and an out_dir, each dialog's box is widened to the whole dialog the take shows (dialog_extent; frames cached
    in out_dir/caption_over_frames)."""
    from pipeline.edit.checks import cue_box
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    settings = plan["settings"]["captions"]
    style = dict(settings, **plan["captions"].get("style", {}))
    marks, dialogs = mark_spans(plan), dialog_boxes(plan)
    up = lambda i, t: True
    if run is not None and out_dir is not None and dialogs:
        cache = Path(out_dir) / "caption_over_frames"
        try:
            dialogs = [(t0, t1, dialog_extent(run, plan, t0, b, cache), what, s) for t0, t1, b, what, s in dialogs]
            up = dialog_up_test(run, plan, dialogs, cache)
        except Exception:                             # no recording: the plan's boxes and spans stand
            pass
    out = []

    from pipeline.edit import plan as planner

    def times(c):                                     # build 2c (Fable 2b #6): the planner's views (plan.check_times)
        return planner.check_times(keys, c["start"], c["end"], step)

    def blocked(cb, ts):
        """What covers box cb at COVER_SAMPLES of the times ts in a row: [(kind, label, first t[, share])] (a mark
        swept under it by a camera move for one sample isn't a cover: Bar Chart round 7's 01:03.1, a box drawn while
        the camera zoomed out). Each mark and dialog keeps its own run by its index, not its label: two marks of one
        step share a label, and the one not up yet cleared the other's run at every sample (04-C r2 02:28, David
        2026-11-09: p2.07's box round the line under a top-right caption, found by no check)."""
        hits, run_ = {}, {}
        ts = sorted(ts, key=lambda x: (x[2], x[0]))   # the samples in order, then the moves' middles
        for t, tv, seen in ts:                        # tv: the view at rest; seen: a long move's middle (Fable 2b #6)
            for j, (t0, t1, kind, geom, label) in enumerate(marks):
                key = ("mark", j)
                if key in hits:
                    continue
                if t0 <= t <= t1 and _mark_hit(keys, tv, cb, kind, geom, W, H):
                    run_.setdefault(key, []).append(t)
                    if len(run_[key]) >= COVER_SAMPLES or seen:
                        hits[key] = ("mark", label, run_[key][0])
                elif not seen:
                    run_.pop(key, None)
            for i, (t0, t1, b, what, s) in enumerate(dialogs):
                key = ("dialog", i)
                if key in hits:
                    continue
                sb = _screen(keys, tv, b, W, H)
                if (t0 <= t <= t1 and _in_view(sb, W, H) and _depth(cb, sb) >= COVER_DEPTH_PX and up(i, t)):
                    run_.setdefault(key, []).append(t)
                    if len(run_[key]) >= COVER_SAMPLES or seen:
                        hits[key] = ("dialog", what, run_[key][0], _inter(cb, sb) / max(1.0, _area(cb)))
                elif not seen:
                    run_.pop(key, None)
        return list(hits.values())

    planner_ok = planner_clear(plan, run)

    def free_spot(c, ts, first=None, half=False):
        """The first caption spot clear of every mark and dialog through ts and by the planner's measure (David's
        corner, `first`, tried before the others), other than the cue's own; for a split's half, the planner's own
        two-line spots (plan.half_spots; build 2c, Fable 2b #14)."""
        ok = planner_ok(c)
        spots = (planner.half_spots(c["text"], settings, (W, H)) if half
                 else caption_spots_r521(c["text"], settings, (W, H)))
        if first:
            spots.sort(key=lambda sp: sp[0] != first)
        for sp in spots:
            if sp[0] == c["pos"]["where"] and sp[5] == c["text"]:
                continue
            sbx = (sp[1], sp[2], sp[1] + sp[3], sp[2] + sp[4])
            if ok(sp) and not blocked(sbx, ts):
                return f"{sp[0]} ({sp[5].count(chr(10)) + 1} lines)"
        return None

    first_mark = planner.mark_first(settings)             # R629: the exercise's captions.mark_outranks_dialog
    passed_ = _passed(plan) if first_mark else False

    def free_mark_spot(c, ts):
        """R629: the first caption spot (the planner's nine and the side wraps) clear of every mark through ts and of
        the planner's keep-outs no dialog's cover excuses (plan.dialogish: click targets, rings, cards, the oval; a
        pointer that stays), a dialog under it or not; other than the cue's own."""
        try:
            hard, _soft, cursor = planner_ok.keep(c)
        except Exception:                             # noqa: BLE001 (an older plan: marks only)
            hard, cursor = [], []
        strict = planner.strict_keep(hard, (W, H))      # (not a frame-wide one: no spot clears it, plan.strict_keep)
        for sp in caption_spots_r521(c["text"], settings, (W, H)):   # (its side spots' narrower wraps included)
            if sp[0] == c["pos"]["where"] and sp[5] == c["text"]:
                continue
            sbx = (sp[1], sp[2], sp[1] + sp[3], sp[2] + sp[4])
            if (planner.spot_clear(sp, strict, [], cursor, planner_ok.stay)
                    and not any(h[0] == "mark" for h in blocked(sbx, ts))):
                return f"{sp[0]} ({sp[5].count(chr(10)) + 1} lines)"
        return None

    def free_split(c, first=None):
        """Build 2b (R557): where no spot clears the whole cue, its two halves, each with a clear spot."""
        halves = split_halves(c)
        if not halves:
            return None
        got = []
        for txt, t0, t1 in halves:
            h = dict(c, text=txt, start=t0, end=t1, pos={"where": None})
            sp = free_spot(h, times(h), first, half=True)
            if not sp:
                return None
            got.append(f'"{txt[:40]}" {sp}')
        return "split the cue in two (R557): " + ", then ".join(got)

    for c in plan["captions"]["cues"]:
        cb = cue_box(c, style)
        ts = times(c)
        text = " ".join(c["text"].split())
        hits = blocked(cb, ts)
        if not hits:
            continue
        mine = c.get("caption_override")               # David's own corner for the line (R521's override)
        corner = mine.split(",")[0].strip() if mine else None
        free = free_spot(c, ts, corner)
        split = None
        if not free and any(h[0] == "mark" for h in hits):
            split = free_split(c, corner)              # build 2b: R557's split where no spot clears the whole cue
        for h in hits:
            if mine and h[0] == "mark" and (free or split):   # build 2b (D r4 01:55, blind stop 15): his corner
                out.append(finding("caption_over", "C2", h[2], f"the caption \"{text[:50]}\" "   # over a mark (hard)
                                   f"({c['pos']['where']}, {tc(c['start'])}, David's own corner) covers {h[1]} while "
                                   f"it is up; clear: {free or split} (R521: his corner, never over a hard one while "
                                   "a spot is clear)", cue_start=c["start"], free=free, split=split))
            elif mine:
                out.append(finding("caption_over", "C2 listed", h[2], f"the caption \"{text[:50]}\" "
                                   f"({c['pos']['where']}, {tc(c['start'])}, David's own corner) is over {h[1]} "
                                   "(R521)", cue_start=c["start"]))
            elif h[0] == "mark" and (free or split):
                out.append(finding("caption_over", "C2", h[2], f"the caption \"{text[:50]}\" ({c['pos']['where']}, "
                                   f"{tc(c['start'])}) covers {h[1]} while it is up (R521); clear: {free or split}",
                                   cue_start=c["start"], free=free, split=split))
            elif h[0] == "mark" and first_mark and (fm := free_mark_spot(c, ts)):   # R629: a spot clears the mark,
                if passed_:                               # over the dialog or not: a stop naming it; on a video David
                    out.append(finding("caption_over", "C2 listed", h[2], f"the caption \"{text[:50]}\" "   # passed,
                                       f"({c['pos']['where']}, {tc(c['start'])}) covers {h[1]} while it is up; "   # listed
                                       f"{fm} clears the mark (R629; a video David passed: listed)",
                                       cue_start=c["start"]))
                else:
                    out.append(finding("caption_over", "C2", h[2], f"the caption \"{text[:50]}\" "
                                       f"({c['pos']['where']}, {tc(c['start'])}) covers {h[1]} while it is up; clear "
                                       f"of every mark: {fm} (R629: the mark outranks the dialog, which may be partly "
                                       "covered)", cue_start=c["start"], free=fm))
            elif h[0] == "mark":                       # nowhere clear, no split that clears (as before: C2; the
                # precheck stops only on a named fix)
                out.append(finding("caption_over", "C2", h[2], f"the caption \"{text[:50]}\" "   # precheck stops
                                   f"({c['pos']['where']}, {tc(c['start'])}) covers {h[1]} while it is up (R521); no "
                                   "spot or R557 split clears every mark and dialog", cue_start=c["start"]))
            elif free:
                out.append(finding("caption_over", "C2", h[2], f"the caption \"{text[:50]}\" ({c['pos']['where']}, "
                                   f"{tc(c['start'])}) is over {h[1]} ({h[3]:.0%} of the caption) while the dialog is "
                                   f"up; {free} stays clear of it (R521)", cue_start=c["start"], free=free))
            else:
                out.append(finding("caption_over", "C2 listed", h[2], f"the caption \"{text[:50]}\" "
                                   f"({c['pos']['where']}, {tc(c['start'])}) is partly over {h[1]} ({h[3]:.0%} of the "
                                   "caption); no caption spot is clear of it (R521: accepted)", cue_start=c["start"]))
    return out


OPEN_COVER_SAMPLES = 2       # loop build 5a (C2 read-ahead): a cue over something that opened, at this many samples
                             # in a row (changes.STEP_S, 0.25 s apart: at least 8 frames at 30 fps) covers it; one
                             # sample is a menu passing or a region's fade, under a viewer's fixation (~0.3 s)


GAP_MAX_S = 10.0             # C11's gap: look back at most this far before a cue for what opened (changes.TRANSIENT_MAX_S)
GAP_INTO_S = 1.0             # and read this far into the cue, so a window that opened just before it holds
                             # changes.PERSIST samples (04-D r3: the gap was 0.75 s, three samples)


C11_GAP_ENV = "AIDV_C11_GAP"   # "0" leaves C11's gap read-ahead out, in the planner and the check alike
C11_GAP_KEY = "gap_read_ahead"  # the exercise's captions setting that turns it on (R108 review B3, M3 and M4)


def gap_on(captions):
    """C11's gap read-ahead (R625): on for an exercise whose captions settings say `gap_read_ahead: true` (each new
    exercise, from Journey 2's module 06 on), off otherwise, so no passed video's cues move (R108 review B3,
    M3: on by default it moved 10 cues on 6 passed videos, a chart redrawn in the gap counted as a window that
    opened); AIDV_C11_GAP=0 turns it off everywhere. The planner (plan.cue_changes) and the check
    (check_caption_opened) both read it, so a plan made with it off is never stopped for not having moved (M4)."""
    if os.environ.get(C11_GAP_ENV, "").strip() == "0":
        return False
    return bool((captions or {}).get(C11_GAP_KEY))


def _passed(plan):
    """checks.passed_video, imported late (checks imports this module)."""
    from pipeline.edit.checks import passed_video
    return bool(passed_video(plan))


def gap_regions(frames, segs, cues, W, H, step=None):
    """C11 (R625, "the caption chooser re-places a cue when a dialog opens under it"; 04-D r3 04:58: the Drop Field
    window opened at 297.9 s, in the 0.75 s between two cues, under the bottom-right cue from 298.5 s): for each cue,
    what opened on the recording in the gap since the cue before it ended (at most GAP_MAX_S back) and is still up at
    the cue's first frame, {(start, end): [(cue start, recording box, share, base source s, peak)]}, the shape
    changes.regions_carried gives. regions_carried reads a cue's own span and carries what opened under the cue
    before; a window that opened between two cues was in neither, so neither the planner nor check_caption_opened
    kept it clear. Unlike regions_carried, a region needn't close again within changes.TRANSIENT_MAX_S: it joins this
    one cue only, as the cue's own changes do (`regions`), and a dialog that closes onto a changed sheet never reads
    as closed (04-D's Drop Field window closes onto the new rows). A new page's moments don't count."""
    from pipeline.edit import changes as ch
    step = step or ch.STEP_S
    out, prev_end = {}, None
    if not hasattr(frames, "shape"):                      # no grey copy (or a test's stand-in): no gap to read
        return {(round(c["start"], 3), round(c["end"], 3)): [] for c in cues}
    for c in sorted(cues, key=lambda c: c["start"]):
        t0, t1 = c["start"], c["end"]
        key = (round(t0, 3), round(t1, 3))
        g0 = t0 - GAP_MAX_S if prev_end is None else max(prev_end, t0 - GAP_MAX_S)
        prev_end = t1 if prev_end is None else max(prev_end, t1)
        out[key] = []
        base, s0 = ch.src_at(segs, max(0.0, g0)), ch.src_at(segs, t0)
        if frames is None or t0 - g0 < step or base is None or s0 is None:
            continue
        t_to = min(t1, t0 + GAP_INTO_S)
        for tf, box, share in ch.regions_split(frames, segs, max(0.0, g0), t_to, W, H, step):
            if tf > t0 + 1e-6:
                continue                                  # opened under the cue: its own (regions_carried)
            fr = [x for x in (ch._frac(frames, base, s, box, W, H) for t, s in ch.samples(segs, g0, t_to, step)
                              if t >= tf) if x is not None]
            peak = max(fr, default=0.0)
            now = ch._frac(frames, base, s0, box, W, H)
            if not (peak > 0 and now is not None and now >= ch.PRESENT_FRAC * peak):
                continue                                  # closed again before the cue began
            out[key].append((round(t0, 3), box, share, base, peak))
    return out


def check_caption_opened(plan, run=None, frames=None, step=None, gaps=None):
    """C2's read-ahead over the caption's whole span (loop build 5a, behind AIDV_M07_CHECKS; GOLDFISH_r1 finding 3:
    14 stops, "the read-ahead over the caption's whole span: to build"): for every cue, whatever its line says, the
    boxes of what opens on the recording while it is up (pipeline.edit.changes.regions_carried: a menu, submenu,
    dialog, drop-down or tooltip changing at most changes.HARD_SHARE of the frame, measured on the take's own frames,
    the grey copy changes.npz; and one opened under an earlier cue that is still up at this cue's first frame) join
    what the line is about. The cue's box against each region's box, through the camera, while the region is up: over
    it by COVER_DEPTH_PX both ways at OPEN_COVER_SAMPLES samples in a row fails, naming a spot clear of every region
    and by the planner's measure (planner_clear); where none is clear it is listed (C2: partly covering a dialog is
    accepted where no spot is free). The region's whole box counts, not its changed pixels: a caption on a dialog's
    blank corner covers the dialog (05-D r6 03:27, missed by checks.check_caption_read_ahead's 8% of changed pixels).
    David's own corner (caption_override): listed. A region that changes most of its box every sample (a playing
    animation, a chart redrawing) is a result, not counted: share over HARD_SHARE. gaps (C11, R625): what opened
    between the cue before and this one and is still up at its first frame counts too (gap_regions; 04-D r3's Drop
    Field window); its finding says so. None: the exercise's setting (gap_on, as the planner reads it); a gap finding
    on a video David passed is listed (R108 review B3, M4)."""
    from pipeline.edit import changes as ch, plan as planner
    from pipeline.edit.checks import cue_box
    if frames is None:
        frames = ch.load(run) if run is not None else None
    if frames is None:
        return [finding("caption_opened", "C2 listed", None, "not run: no recording to read (raw.mp4)")]
    W, H, keys, segs = plan["width"], plan["height"], plan.get("camera") or [], plan["segments"]
    settings = plan["settings"]["captions"]
    style = dict(settings, **plan["captions"].get("style", {}))
    step = step or ch.STEP_S
    cues = plan["captions"]["cues"]
    regs = ch.regions_carried(frames, segs, cues, W, H)
    gapped = set()
    gaps = gap_on(settings) if gaps is None else gaps
    if gaps:                                              # C11 (R625): what opened between the cue before and this one
        for k, more in gap_regions(frames, segs, cues, W, H).items():
            have = regs.setdefault(k, [])
            for r in more:
                if not any(r[1] == x[1] for x in have):
                    have.append(r)
                    gapped.add((k, tuple(r[1])))
    ok_for = planner_clear(plan, run)
    out = []
    from pipeline.edit import zoom as _z
    b5c, prev_all = _z.b5c_on(), []
    for c in cues:
        key = (round(c["start"], 3), round(c["end"], 3))
        allr = regs.get(key, [])
        mine = [r for r in allr if r[2] <= ch.HARD_SHARE]
        # loop build 5c (5a review 4, module 07's dialogs): what the read-ahead doesn't count, a region over
        # HARD_SHARE of the frame (an Edit Action dialog, 22%) or one still up at this cue's first frame though it
        # didn't close within TRANSIENT_MAX_S (an Actions dialog through several lines), is listed where the caption
        # covers it, so the worker looks
        big = [r for r in allr if r[2] > ch.HARD_SHARE] if b5c else []
        lasting = [r for r in prev_all if b5c and not any(r[1] == x[1] for x in allr)
                   and ch.up_at(frames, segs, r, c["start"] + 0.05, W, H)]
        prev_all = [r for r in allr if (key, tuple(r[1])) not in gapped] + lasting   # a gap's region: this cue only
        if not mine and not big and not lasting:
            continue
        ts = [x for x in planner.check_times(keys, c["start"], c["end"], step)]
        cb = cue_box(c, style)

        def covers(box, reg):
            """The first sample of a run of OPEN_COVER_SAMPLES where box covers the region while it is up."""
            run_ = []
            for t, tv, seen in sorted(ts, key=lambda x: (x[2], x[0])):
                if t < reg[0] - 1e-6:
                    continue
                sb = _screen(keys, tv, reg[1], W, H)
                if _in_view(sb, W, H) and _depth(box, sb) >= COVER_DEPTH_PX and ch.up_at(frames, segs, reg, t, W, H):
                    run_.append(t)
                    if len(run_) >= OPEN_COVER_SAMPLES or seen:
                        return run_[0]
                elif not seen:
                    run_ = []
            return None
        hits = [(r, t) for r in mine for t in [covers(cb, r)] if t is not None]
        xhits = [(r, t) for r in big + lasting for t in [covers(cb, r)] if t is not None]
        if xhits and not hits:
            r, t = min(xhits, key=lambda x: x[1])
            kind_ = (f"a region of {r[2]:.0%} of the frame, over the {ch.HARD_SHARE:.0%} counted as something that "
                     "opened" if r in big else f"a region still up from an earlier line, past the "
                     f"{ch.TRANSIENT_MAX_S:g} s a carried one closes within")
            out.append(finding("caption_opened", "C2 listed", t, f"the caption \"{' '.join(c['text'].split())[:50]}\" "
                               f"({c['pos']['where']}, {tc(c['start'])}) is over {kind_}, at "
                               f"{tuple(round(v) for v in r[1])} (recording px, from {tc(r[0])}): the read-ahead "
                               "doesn't count it; look (a dialog: C2; loop build 5c)", cue_start=c["start"],
                               cue_end=c["end"], box=list(r[1])))
        if not hits:
            continue
        flat = " ".join(c["text"].split())
        r, t = min(hits, key=lambda x: x[1])
        shape = dict(share=r[2], fill=round(r[2] * W * H / max(1.0, (r[1][2] - r[1][0]) * (r[1][3] - r[1][1])), 3),
                     size=[round(r[1][2] - r[1][0]), round(r[1][3] - r[1][1])])   # the region: changed share of its box
        where = f"{tuple(round(v) for v in r[1])} (recording px, from {tc(r[0])}" + (
            ", opened before the cue began: C11, R625)" if (key, tuple(r[1])) in gapped else ")")
        known = {tuple(round(v) for v in b_) for c0, c1, t_, b_, sh_ in (plan.get("caption_keep_out") or {}).get(
            "changes") or [] if abs(c0 - c["start"]) < 1e-3 or (c0 - 1e-3 <= c["start"] and c["end"] <= c1 + 1e-3)}
        mine_corner = bool(c.get("caption_override"))
        if mine_corner and tuple(round(v) for v in r[1]) in known:   # the planner knew it and still took his corner:
            out.append(finding("caption_opened", "C2 listed", t, f"the caption \"{flat[:50]}\" "   # his call to sit
                               f"({c['pos']['where']}, {tc(c['start'])}, David's own corner) is over what opens "   # over
                               f"under it at {where} (R521; 05-C C11's over_changes)", cue_start=c["start"],   # it
                               cue_end=c["end"]))
            continue
        ok, free = ok_for(c), None
        for sp in caption_spots_r521(c["text"], settings, (W, H)):
            if (sp[0], sp[5]) == (c["pos"]["where"], c["text"]):
                continue
            bx = (sp[1], sp[2], sp[1] + sp[3], sp[2] + sp[4])
            if ok(sp) and not any(covers(bx, r_) is not None for r_ in mine):
                free = f"{sp[0]} ({sp[5].count(chr(10)) + 1} lines)"
                break
        whose = ", David's own corner, not knowing it (R521: never over a hard one while a spot is clear)" if (
            mine_corner) else ""
        gap_passed = free and (key, tuple(r[1])) in gapped and _passed(plan)
        if gap_passed:                                    # C11's gap on a video David passed: listed (review B3, M4)
            out.append(finding("caption_opened", "C2 listed", t, f"the caption \"{flat[:50]}\" ({c['pos']['where']}, "
                               f"{tc(c['start'])}) covers what opened under it before it began, at {where}; clear "
                               f"through the cue: {free} (a video David passed: listed)", cue_start=c["start"],
                               cue_end=c["end"], free=free, box=list(r[1]), **shape))
        elif free:
            out.append(finding("caption_opened", "C2", t, f"the caption \"{flat[:50]}\" ({c['pos']['where']}, "
                               f"{tc(c['start'])}{whose}) covers what opens under it while it is up, at {where}, from "
                               f"{tc(t)}; clear through the cue: {free} (C2's read-ahead, R477)", cue_start=c["start"],
                               cue_end=c["end"], free=free, box=list(r[1]), **shape))
        else:
            out.append(finding("caption_opened", "C2 listed", t, f"the caption \"{flat[:50]}\" ({c['pos']['where']}, "
                               f"{tc(c['start'])}{whose}) is over what opens under it at {where}; no spot is clear of "
                               "it (C2: accepted where no spot is free)", cue_start=c["start"], cue_end=c["end"],
                               box=list(r[1]), **shape))
    return out


# ------------------------------------------------------------------------------------------ P3 (loop build 5a)
STROKE_MARGIN_PX = 1.0       # P3: text this close to a stroke's edge (recording px, past half the stroke) is touched
                             # by it (03-A r4 00:43: the title box's right stroke "against the U"); Windows OCR's word
                             # boxes hug the glyphs, so one pixel is the stroke's antialiased edge
STROKE_MIN_WORD_PX = 5       # an OCR word under this tall in the recording is noise (named_area.MIN_SRC_PX)
STROKE_OCR_AT_S = 0.05       # the frame read: just after the draw ends (the mark complete, the screen as it holds)
LIKE_ROW_X_PX = 8            # R625 (A2): a crossed word outside the box is a neighbouring row of the same kind when a
                             # word inside the box starts within this of its left edge (04-B's and 04-C's MDY box in
                             # the Drop Field list: "MY(DATE)" above "MDY(DATE)", both at x 798, recording px)
LIKE_ROW_H = 0.3             # ... and their heights differ by at most this share of the taller
LIKE_ROW_DEPTH_PX = 2.0      # ... and the stroke's centreline runs at least this far into the crossed word: through
                             # its letters (the MDY box's top line 5 px into "MY(DATE)"), not along its edge (the
                             # boxes on the seven videos' date lists, -3 to 0 px, and 04-A's MDY box at 0 px)
LIKE_ROW_SIMILAR = 0.6       # ... and the two read alike (difflib's ratio, lower case): near-identical names the
                             # viewer picks between ("my(date)" against "mdy(date)" 0.94). Left-aligned labels of other
                             # kinds stay listed: "Marks" under "Filters" (04-A 01:39.7, 0.17), "Relationship" beside
                             # "Union" (04-E 00:17.0), "Month," over "February" (04-C 03:44.3)


def _edges(b):
    x0, y0, x1, y1 = b
    return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]


def _seg_depth(p, q, b):
    """How far a stroke's centreline p-q runs inside box b (px; negative: its nearest point is outside by that much
    along one side), sampled every pixel along it."""
    n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1])))
    best = -math.inf
    for i in range(n + 1):
        x, y = p[0] + (q[0] - p[0]) * i / n, p[1] + (q[1] - p[1]) * i / n
        best = max(best, min(x - b[0], b[2] - x, y - b[1], b[3] - y))
    return best


STROKE_SHIFT_MAX_PX = 6       # P3 in the planner (loop build 5c): how far an edge of a rect mark may move to clear text


def _rect_hits(b, words, g):
    """The words (OCR (text, x, y, w, h), filtered as check_stroke_text does) one of box b's four strokes touches."""
    segs_ = _edges(b)
    return sum(1 for w in words if any(_seg_hits_box(p, q, (float(w[1]) - g, float(w[2]) - g,
                                                               float(w[1]) + float(w[3]) + g,
                                                               float(w[2]) + float(w[4]) + g)) for p, q in segs_))


def clear_strokes(layers, ms, words_of, max_px=STROKE_SHIFT_MAX_PX, notes=None):
    """P3 (R522: "a box whose stroke would run through text moves a little to clear it") in the planner, loop build
    5c (5a review 6: 9 to 16 grazes a video, each 0.5 to 3 px): each rect mark (from, to in recording px) whose strokes
    touch a word (words_of(layer): the OCR words at its draw end, as the check reads them) has each edge moved, one at
    a time and three rounds, by up to max_px either way to the place touching the fewest words (ties: the smallest
    move, growing before shrinking). The layer's from and to change where that touches fewer words; one still touching
    text gets `p3_left` (the words and why), which check_stroke_text lists rather than stops on. An arrow, or a rect
    with `extra` boxes, is left to the check. Returns the layers moved."""
    moved = []
    for ly in layers:
        if ly.get("kind") != "rect" or "from" not in ly or "to" not in ly or ly.get("extra"):
            continue
        live = ly.get("style", "draw") == "draw"
        g = float(ms.get("stroke_px", 5) if live else ms.get("overview_stroke_px", 8)) / 2 + STROKE_MARGIN_PX
        words = [w for w in words_of(ly) if float(w[4]) >= STROKE_MIN_WORD_PX and str(w[0]).strip()]
        b = list(_box(ly))
        n0 = _rect_hits(b, words, g)
        if not n0:
            continue
        cur = b[:]
        for _ in range(3):
            for i in range(4):
                opts = []
                for d in range(-max_px, max_px + 1):
                    c = cur[:]
                    c[i] = b[i] + d
                    if c[2] - c[0] < 8 or c[3] - c[1] < 8:
                        continue
                    inward = sum(max(0, c[k] - b[k]) for k in (0, 1)) + sum(max(0, b[k] - c[k]) for k in (2, 3))
                    opts.append(((_rect_hits(c, words, g), sum(abs(c[k] - b[k]) for k in range(4)) + 0.5 * inward), c))
                cur = min(opts, key=lambda o: o[0])[1]
        n1 = _rect_hits(cur, words, g)
        if n1 < n0:
            fx = ly["from"]["x"] <= ly["to"]["x"]
            fy = ly["from"]["y"] <= ly["to"]["y"]
            ly["from"] = dict(ly["from"], x=cur[0] if fx else cur[2], y=cur[1] if fy else cur[3])
            ly["to"] = dict(ly["to"], x=cur[2] if fx else cur[0], y=cur[3] if fy else cur[1])
            moved.append(ly)
            if notes is not None:
                notes.append(f"{ly.get('step')}: its rect mark moves {tuple(round(v - u) for v, u in zip(cur, b))} px "
                             f"(left, top, right, bottom) to {tuple(cur)}, its strokes clear of {n0 - n1} of {n0} "
                             "word(s) (P3, R522; loop build 5c)")
        if n1:
            hit = [str(w[0]) for w in words if _rect_hits(cur, [w], g)]
            ly["p3_left"] = (f"{n1} word(s) ({', '.join(hit[:4])}) still touched: no edge move up to {max_px} px "
                             "clears them (text on every side, or the mark's own label against its edge)")
    return moved


def like_rows(hit, words, boxes):
    """R625 (A2; 04-B and 04-C both shipped the box on MDY through MY, listed in every round): of the words a rect's
    strokes cross (hit: [(text, (x0, y0, x1, y1), depth)]), those in a neighbouring row of the same kind as a row the
    box holds: the word's centre outside every box of the mark, a word inside one (its centre) starting within
    LIKE_ROW_X_PX of its left edge, their heights within LIKE_ROW_H of each other, the two reading alike (difflib's
    ratio LIKE_ROW_SIMILAR or more), and the stroke's centreline LIKE_ROW_DEPTH_PX or more into the crossed word.
    words: the OCR words at the mark ((text, x, y, w, h)). Returns [(crossed text, the boxed word's text)]."""
    import difflib
    alike = lambda a, b: difflib.SequenceMatcher(None, a.lower(), b.lower()).ratio() >= LIKE_ROW_SIMILAR
    inside = lambda cx, cy, b: b[0] <= cx <= b[2] and b[1] <= cy <= b[3]
    inner = []
    for w in words:
        x, y, ww, hh = float(w[1]), float(w[2]), float(w[3]), float(w[4])
        if hh >= STROKE_MIN_WORD_PX and str(w[0]).strip() and any(inside(x + ww / 2, y + hh / 2, b) for b in boxes):
            inner.append((str(w[0]), x, hh))
    out = []
    for text, b, depth in hit:
        if depth < LIKE_ROW_DEPTH_PX or any(inside((b[0] + b[2]) / 2, (b[1] + b[3]) / 2, bx) for bx in boxes):
            continue
        h = b[3] - b[1]
        mate = next((t for t, x, hh in inner if abs(x - b[0]) <= LIKE_ROW_X_PX
                     and abs(hh - h) <= LIKE_ROW_H * max(hh, h) and alike(text, t)), None)
        if mate is not None:
            out.append((text, mate))
    return out


def check_stroke_text(plan, run=None, cache_dir=None, words_at=None):
    """P3 (loop build 5a, behind AIDV_M07_CHECKS; R522: "a box whose stroke would run through text moves a little to
    clear it"; GOLDFISH_r1 and FABLE_EGM: 5 stops, 06-A and 06-C stopped on it, no check covered it): each drawn
    rectangle's four strokes and each arrow's shaft (the plan's marks: from, to, in recording px; the stroke drawn in
    the recording's space, so it zooms with the camera: marks.stroke_px live, overview_stroke_px for an overview mark)
    against the text on screen when the mark is complete (Windows OCR words on the recording at its draw end plus
    STROKE_OCR_AT_S, named_area.OcrCache, cached by source time): a stroke passing within half its width plus
    STROKE_MARGIN_PX of a word's box crosses it. An arrow's last head_px (its tip, which touches its target by R522)
    isn't tested. A highlight has no stroke. Fails ("P3") on a video not yet approved; listed ("P3 listed") on an
    approved one (named_area.approved_run). words_at: a test's stand-in for the OCR, {draw end edit s: [(text, x, y,
    w, h)]}."""
    from pipeline.edit import named_area as na
    ms = (plan.get("settings") or {}).get("marks") or {}
    layers = [ly for ly in (plan.get("marks") or {}).get("layers") or [] if ly.get("kind") in ("rect", "arrow")
              and "from" in ly and "to" in ly]
    if not layers:
        return []
    segs = plan["segments"]
    t_of = lambda ly: ly.get("draw1", ly["draw0"]) + STROKE_OCR_AT_S
    if words_at is None:
        if run is None:
            return [finding("stroke_text", "P3 listed", None, "not run: no recording to read")]
        cache = na.OcrCache(run, cache_dir or na.cache_dir(run))
        if not (Path(run) / cache.video).exists():
            return [finding("stroke_text", "P3 listed", None, f"not run: no recording to read ({cache.video})")]
        srcs = {id(ly): na.src_at(segs, t_of(ly)) for ly in layers}
        got = cache.words(list(srcs.values()))
        words = lambda ly: got.get(cache.key(srcs[id(ly)]), [])
    else:
        words = lambda ly: words_at.get(round(t_of(ly) - STROKE_OCR_AT_S, 3), [])
    approved = bool(run is not None and na.approved_run(run))
    rule = "P3 listed" if approved else "P3"
    out = []
    for ly in layers:
        live = ly.get("style", "draw") == "draw"
        sw = float(ms.get("stroke_px", 5) if live else ms.get("overview_stroke_px", 8))
        g = sw / 2 + STROKE_MARGIN_PX
        if ly["kind"] == "rect":
            segs_ = [s for b in [_box(ly)] + [_box(e) for e in ly.get("extra") or []] for s in _edges(b)]
        else:
            (ax, ay), (bx, by) = (ly["from"]["x"], ly["from"]["y"]), (ly["to"]["x"], ly["to"]["y"])
            L = math.hypot(bx - ax, by - ay)
            head = float(ms.get("head_px", 22) if live else ms.get("overview_head_px", 40))
            if L <= head:
                continue
            k = (L - head) / L
            segs_ = [((ax, ay), (ax + (bx - ax) * k, ay + (by - ay) * k))]
        hit = []
        for w in words(ly):
            text, x, y, ww, hh = w[0], float(w[1]), float(w[2]), float(w[3]), float(w[4])
            if hh < STROKE_MIN_WORD_PX or not str(text).strip():
                continue
            wb = (x - g, y - g, x + ww + g, y + hh + g)
            if any(_seg_hits_box(p, q, wb) for p, q in segs_):
                hit.append((str(text), (round(x), round(y), round(x + ww), round(y + hh)),
                            max(_seg_depth(p, q, (x, y, x + ww, y + hh)) for p, q in segs_)))
        if hit:
            names = ", ".join(f"\"{t}\" {b}" for t, b, _ in hit[:4]) + (f" and {len(hit) - 4} more" if len(hit) > 4 else "")
            if ly.get("p3_left"):                          # loop build 5c: the planner tried and couldn't: listed
                like = like_rows(hit, words(ly), _boxes(ly)) if ly["kind"] == "rect" else []
                if like and not approved:                  # R625 (A2): through a neighbouring row of the same kind,
                    out.append(finding(                    # where the viewer picks between near-identical names
                        "stroke_text", "P3", ly["draw0"], f"the {ly['kind']} mark of {ly['step']} ({_box(ly)}) runs "
                        "its line through " + ", ".join(f"\"{a}\" (a neighbouring row of the same kind as the boxed "
                                                        f"\"{b}\")" for a, b in like)
                        + f": the viewer picks between them, so it stops (R625); set the box's edge between the rows "
                        f"by hand, or an arrow instead (R522); the planner's shift: {ly['p3_left']} (P3, R522)",
                        step=ly["step"], words=[t for t, _, _ in hit], depths=[round(d, 1) for _, _, d in hit],
                        like_rows=[list(x) for x in like]))
                    continue
                out.append(finding("stroke_text", "P3 listed", ly["draw0"], f"the {ly['kind']} mark of {ly['step']} "
                                   f"({_box(ly)}) runs its line through text: {names}; the planner's shift: "
                                   f"{ly['p3_left']} (P3, R522)"
                                   + (" (through a neighbouring row of the same kind: approved video, listed)"
                                      if like else ""), step=ly["step"]))
                continue
            out.append(finding("stroke_text", rule, ly["draw0"], f"the {ly['kind']} mark of {ly['step']} "
                               f"({_box(ly)}, {sw:g} px stroke) runs its {'shaft' if ly['kind'] == 'arrow' else 'line'}"
                               f" through text: {names} (recording px; P3, R522: move it a little to clear it)"
                               + (" (approved video: listed)" if approved else ""), step=ly["step"],
                               words=[t for t, _, _ in hit], depths=[round(d, 1) for _, _, d in hit]))
    return out


def check_corner_cover(plan, run=None):
    """C2, R53 (build 2b; 05-A r7 01:48, David: "caption over the crosstab: goes to the right"): a cue placed on its
    step's own caption corner (make_steps.py, placement_corner; not David's lines override) over the line's subject
    where the recording isn't blank, while another spot is clear of it by the planner's measure (the subject blank
    there, nothing hard, the pointer not staying), is listed naming that spot (build 2c, Fable 2b #2: listed, not a
    stop, until David rules on R413's amendment). A cue on David's own corner (R521's override, caption_override:
    the planner never sets it aside) is listed the same way, as his to change (05-A r7 01:48, 05-B r3 03:40: corners
    an earlier round set, which his later review moved). Needs the run (the blank test); without it, or for a plan
    from before build 2b, nothing."""
    if run is None:
        return []
    W, H = plan["width"], plan["height"]
    settings = plan["settings"]["captions"]
    from pipeline.edit import plan as planner
    pc = planner_clear(plan, run)
    if not pc.has_blank:
        return []
    out = []
    for c in plan["captions"]["cues"]:
        davids = (c.get("caption_override") or "").split(",")[0].strip()
        if not ((c.get("placement_corner") and c["pos"]["where"] == c["placement_corner"])
                or (davids and c["pos"]["where"] == davids)):
            continue
        own = next((sp for sp in caption_spots_r521(c["text"], settings, (W, H))
                    if sp[0] == c["pos"]["where"] and sp[5] == c["text"]), None)
        if own is None:
            own = next((sp for sp in caption_spots_r521(c["text"], settings, (W, H)) if sp[0] == c["pos"]["where"]),
                       None)
        under = pc.soft_under(c, own) if own else []
        if not under:
            continue
        ok = pc(c)
        free = next((f"{sp[0]} ({sp[5].count(chr(10)) + 1} lines)" for sp in caption_spots_r521(c["text"], settings,
                                                                                               (W, H))
                     if sp[0] != c["pos"]["where"] and ok(sp)), None)
        if free:
            out.append(finding("caption_over", "C2 listed", c["start"],   # build 2c (Fable 2b #2): listed until
                               f"the caption \"{' '.join(c['text'].split())[:50]}\" "   # David rules on R413's amendment
                               f"({c['pos']['where']}, {tc(c['start'])}, "
                               + ("David's own corner, R521" if davids else "its step's corner") + ") covers "
                               f"{getattr(under[0], 'why', '') or 'the line subject'} where it isn't blank; clear: {free} "
                               + ("(R53: his call: keep it, or change the line's caption corner)" if davids else
                                  "(R53: drop or change the step's corner)"), cue_start=c["start"], free=free))
    return out


def check_caption_reason(plan):
    """C3 (build 2b; 05-B r3 03:40, David: captions top-left "for no reason", bottom middle free): a cue goes bottom
    centre unless something there is in the way, and the planner names it (placement_reason: what lies under bottom
    centre, David's corner, or C4's last side while that side is clear). A cue off bottom centre with no reason is
    listed. Plans from before build 2b record no reasons: nothing to check (none listed). C12 (R625): a pin the
    planner refused (the line's `caption` override or the step's `caption_spot`) is listed with what it would have
    covered (pin_refusals), on any plan."""
    cues = plan["captions"]["cues"]
    out = pin_refusals(plan)                              # C12 (R625): a refused pin with its reason, any plan
    if not any("C3, build 2b" in n for n in plan.get("notes") or []):
        return out
    for c in cues:
        if c["pos"]["where"] != "bottom-centre" and not c.get("placement_reason"):
            out.append(finding("caption_over", "C3 listed", c["start"], f"the caption \"{' '.join(c['text'].split())[:50]}\" "
                               f"({c['pos']['where']}, {tc(c['start'])}) is off bottom centre and the planner names no "
                               "reason (C3: bottom centre unless something there is in the way)", cue_start=c["start"]))
    return out


PIN_REFUSED = re.compile(r"caption override ([a-z]+-[a-z]+)(?:, (\d) lines,)? covers something that must stay clear")
# the planner's own words for a refused pin (plan._place_one), read on a plan made before C12's build


def pin_refusals(plan):
    """C12 (R625, VIDEO_RULES C2; 05-B p4.16's top-right asked for twice and placed top-left on the pane its line
    opens, 05-A p3.02 and 04-A p2.06: each plan said only "covers something that must stay clear" and no check
    listed it): every cue whose pin the planner refused, listed with what the pin would have covered. A pin is the
    line's `caption` override (David's corner, R521: the cue's `pin_refused`, written by the planner with its
    `placement_warning`) or the step's `caption_spot` (R413: the cue's `corner_refused`). For a plan made before this
    build (the warning names nothing) the reason is worked out here from the plan's own keep-out (planner_clear's
    rebuild of plan.keep_clear: click targets, rings, marks, subjects, cards, what opens), by the planner's own test
    (plan.covers_what), and the finding says so; `over_changes` isn't in an old plan, so a reason that is only "what
    opens or changes under it (R477)" may be one the pin was allowed over. Listed, never a stop: where the cue went is
    judged by the caption checks; this says why the pin wasn't taken, so the pin can be moved or the thing cleared."""
    from pipeline.edit import plan as planner
    W, H = plan["width"], plan["height"]
    style = dict(plan["settings"]["captions"], **(plan["captions"].get("style") or {}))
    keep = None
    out = []
    for c in plan["captions"]["cues"]:
        flat = " ".join(c["text"].split())
        head = f"the caption \"{flat[:50]}\" ({c['pos']['where']}, {tc(c['start'])})"
        ref, how = c.get("pin_refused"), ""
        m = None if ref else PIN_REFUSED.search(c.get("placement_warning") or "")
        if m:                                             # an older plan: the reason rebuilt from the plan
            want, n = m.group(1), int(m.group(2)) if m.group(2) else None
            covers = []
            try:
                keep = keep or planner_clear(plan)
                hard, _, cursor = keep.keep(c)
                g = planner.SUBJECT_PAD_PX                # David's corner yields to what it covers, not the house pad
                core = [planner.Why((r[0] + g, r[1] + g, r[2] - g, r[3] - g), r.why, getattr(r, "at", None))
                        if getattr(r, "why", "") == "the line's subject" else r for r in hard]
                cand = (planner.override_spot(c, style, (W, H), want, n) if n else
                        next((s for s in planner.caption_spots(flat, style, (W, H)) if s[0] == want), None))
                covers = planner.covers_what(cand, core, cursor, keep.stay) if cand else []
            except Exception:                             # a plan the planner can't read: the pin is still listed
                covers = []
            ref = {"asked": f"{want}, {n} line{'' if n == 1 else 's'}" if n else want, "covers": covers}
            how = (" (worked out from the plan's keep-out: the plan was made before the planner named it)" if covers
                   else " (the plan was made before the planner named it, and its keep-out shows nothing under the "
                        "pin now: plan again to have the planner's own reason)")
        if ref:
            why = ("it would cover " + planner.covers_text(ref["covers"])) if ref.get("covers") else \
                "the planner names nothing under it"
            if c["pos"]["where"] == ref["asked"].split(",")[0]:   # on the pin's corner all the same: say how
                why += ("; no spot was clear, so the cue sits on that corner all the same"
                        if "no clear spot" in (c.get("placement_warning") or "") else
                        "; the corner's own wrap, clear of it, was taken instead")
            out.append(finding("caption_over", "C2 listed", c["start"],
                               f"{head}: its pin {ref['asked']} (the line's caption override, R521) was refused: "
                               f"{why}{how} (C12, R625: move the pin, or clear what it covers)",
                               cue_start=c["start"], pin=ref["asked"], covers=ref.get("covers") or []))
        if c.get("corner_refused"):
            out.append(finding("caption_over", "C2 listed", c["start"], f"{head}: {c['corner_refused']} (C12, R625)",
                               cue_start=c["start"]))
    return out


# ---------------------------------------------------------------- caption_over: the subject's text (C11, R625)
TEXT_COVER_X_PX = 10         # a word is under the caption where the cue's box (checks.cue_box) overlaps it this far
                             # across: the box Remotion draws lies 2 to 9 px inside cue_box at each side (04-D's final
                             # r5, 14 cues measured on the MP4's frames: X05/CAPTIONS.md), so a word the plan's box
                             # reaches by less isn't covered on screen
TEXT_COVER_Y_PX = 6          # and this far down (COVER_DEPTH_PX: the drawn box's top and bottom are the plan's to 1 px)
TEXT_COVER_SHARE = 0.5       # and over at least this share of the word's height on screen: past its middle, where its
                             # letters stop reading. A box along a word's top or bottom edge leaves it readable (04-A
                             # r7 0:54, passed: the top-left cue over the top 10 px of a 31 px "2021_Feb_Flights.csv",
                             # the grid's source label above the columns its line is about; R625's C11: a caption may
                             # cover text the line isn't about). 04-C r4's first letters and 04-D r3's rows are covered
                             # whole in height
TEXT_STEP_S = 0.5           # the recording's words are read this often under a cue (named_area's cache: 0.2 s frames)
TEXT_SAMPLES = 2             # a cover holds over this many reads in a row (a short cue's only read counts)
TEXT_MIN_CHARS = 2           # a word of fewer letters and digits is an icon or a rule misread by the OCR
TEXT_NAMED_MAX = 6           # a finding names at most this many of the words covered
DIALOG_BACK_S = (0.5, 1.0, 2.0, 5.0)   # a dialog inside a shot: what appeared from this long before the shot is shown
                             # to 0.5 s after (the first look-back that finds one; 04-D p3.02b's Drop Field window:
                             # 735,260 to 1165,875 at 0.5 s back, the window itself being 750,260 to 1145,835)
DIALOG_MIN_FRAC = 0.02       # its box at least this share of the frame (04-D's hover row: 0.006; its window: 0.13)
DIALOG_IN_SHOT = 0.6         # with this share of it inside the shot's box
DIALOG_OF_SHOT = 0.9         # and under this share of the shot's box (else the shot's box is the dialog already)
DIALOG_STAYS = 0.5           # and still there near the shot's end: this share of its changed cells (changes.PRESENT_FRAC)


# C11: the words a line says that name nothing on screen (a dialog's word counts as the line's subject only where it
# shares one of the line's other words): the small words, the verbs of working a dialog, and the names of its kinds
TEXT_STOP = frozenset((
    "the", "and", "for", "you", "your", "this", "that", "these", "those", "with", "from", "into", "its", "now",
    "then", "here", "there", "which", "what", "when", "where", "will", "can", "are", "was", "were", "one", "two",
    "all", "each", "has", "have", "had", "not", "but", "too", "also", "just", "our", "out", "off", "over", "under",
    "than", "them", "they", "their", "how", "why", "who", "see", "let", "again", "already", "still", "only", "some",
    "any", "same", "else", "would", "could", "should", "doe", "did", "click", "choose", "press", "type", "select",
    "pick", "open", "close", "dialog", "dialogue", "window", "popup", "pop", "wizard", "menu", "button", "first",
    "next", "last", "new", "way"))


def _terms(text):
    """C11: a text's words as keys to match a line against the screen: letters (three or more) or digits (two or
    more), lower case, a plural's s dropped ("Flights" is "flight"), TEXT_STOP's left out."""
    out = set()
    for tok in re.findall(r"[A-Za-z]+|\d+", text or ""):
        k = tok.lower()
        if (len(k) < 3 and not k.isdigit()) or (k.isdigit() and len(k) < 2):
            continue
        key = k[:-1] if len(k) > 3 and k.endswith("s") and not k.endswith("ss") else k
        if k not in TEXT_STOP and key not in TEXT_STOP:
            out.add(key)
    return out


def line_terms(plan, c):
    """C11: what a cue's line says, as _terms: the display text of every narration line playing under the cue, and
    the cue's own text."""
    out = set(_terms(c.get("text")))
    for n in plan.get("narration") or []:
        if n["start"] < c["end"] and c["start"] < n["start"] + n.get("length", 0):
            out |= _terms(n.get("display_text") or "")
    return out


def dialog_inside(frames, segs, t_shown, t1, box, W, H):
    """C11: the dialog a shot's box holds only as a part ("the Drop Field window and the Data pane on its left",
    04-D p3.02b: the shot's box filled the view, so every caption spot was "over the dialog" and check_caption_over
    could only list it): what appeared on the recording (pipeline.edit.changes' grey copy) between DIALOG_BACK_S
    before the shot is shown and 0.5 s after, mostly inside the shot's box, dialog-sized, and still up near the
    shot's end. (x0, y0, x1, y1) in recording px, or None where nothing such appeared (a dialog up since an earlier
    shot: the shot's own box stands)."""
    from pipeline.edit import changes as ch
    if frames is None:
        return None
    s_after = ch.src_at(segs, min(t_shown + 0.5, t1))
    s_late = ch.src_at(segs, max(min(t_shown + 0.5, t1), t1 - 0.5))
    if s_after is None:
        return None
    w, h = ch.SIZE
    for back in DIALOG_BACK_S:
        s_before = ch.src_at(segs, max(0.0, t_shown - back))
        if s_before is None:
            continue
        m = ch.changed(frames, s_before, s_after)
        if m.mean() > ch.NEW_PAGE:
            continue
        best = None
        for x0, y0, x1, y1, n in ch._boxes(m, max(1, int(ch.MIN_REGION * w * h))):
            b = (x0 * W / w, y0 * H / h, x1 * W / w, y1 * H / h)
            if not (DIALOG_MIN_FRAC * W * H <= _area(b) <= DIALOG_MAX_FRAC * W * H
                    and _inter(b, box) >= DIALOG_IN_SHOT * _area(b) and _area(b) <= DIALOG_OF_SHOT * _area(box)):
                continue
            if s_late is not None:                        # still up near the shot's end (a menu that closed isn't it)
                part = m[y0:y1, x0:x1]
                late = ch.changed(frames, s_before, s_late)[y0:y1, x0:x1]
                if part.sum() and (part & late).sum() < DIALOG_STAYS * part.sum():
                    continue
            if best is None or _area(b) > _area(best):
                best = b
        if best:
            return best
    return None


def subject_regions(plan, run=None, frames=None):
    """C11: where the text of each shot's subject is, [(t0, t1, recording box, what, step, how)]: the plan's `about`
    boxes (how "about": what the line is about, a box of its own), its `wholes` that are a dialog (K14's `dialog`
    box, or the dialog measured inside a whole that names one with something else: how "dialog"), and its other
    `wholes` (how "shot": the framing box, which holds whatever else sits inside it). With no run (or no recording)
    a whole that names a dialog keeps its own box, as a shot."""
    from pipeline.edit import changes as ch
    from pipeline.edit import zoom as zoom_
    W, H, segs = plan["width"], plan["height"], plan.get("segments") or []
    b5c = zoom_.b5c_on()                                  # as dialog_boxes reads a whole R565 cut short or narrowed
    out, tried = [], frames is not None
    for a in plan.get("about") or []:
        if not a.get("room"):
            out.append((a["t0"], a["t1"], tuple(a["box"]), a.get("what") or "what the line is about", a["step"],
                        "about"))
    last = None                                           # the dialog last measured: (what, box, source s it was read)
    for w in sorted(plan.get("wholes") or [], key=lambda w: w.get("shown", w["t0"])):
        t0 = w.get("shown", w["t0"])
        t1 = (w.get("r565_t1") or w["t1"]) if b5c else w["t1"]
        box = tuple(w.get("dialog") or (w.get("r565_box") if b5c else None) or w["box"])
        what, how = w.get("what") or "the shot's subject", "dialog" if w.get("dialog") else "shot"
        if how == "shot" and DIALOG_WORDS.search(what) and (run is not None or frames is not None):
            if not tried:
                tried = True
                try:
                    frames = ch.load(run)
                except Exception:                         # no ffmpeg, an unreadable recording: the shot's box stands
                    frames = None
            got = dialog_inside(frames, segs, t0, t1, box, W, H)
            s_now = ch.src_at(segs, min(t0 + 0.5, t1)) if frames is not None else None
            if got:
                box, how, last = got, "dialog", (what, got, s_now)
            elif last and last[0] == what and s_now is not None and last[2] is not None and _strip_same(
                    frames, last[2], s_now, last[1], W, H):
                box, how = last[1], "dialog"              # the same dialog, still up (04-D's Join window: ten shots)
            if how == "dialog":                           # up(t): still there at edit time t (it may close before
                out.append((t0, t1, box, what, w["step"], how,   # its shot ends: 04-D p2.14 closes the Join window)
                            lambda t, b=box, s=last[2]: (ch.src_at(segs, t) is not None
                                                         and _strip_same(frames, s, ch.src_at(segs, t), b, W, H))))
                continue
        out.append((t0, t1, box, what, w["step"], how))
    return out


def _strip_same(frames, s_a, s_b, box, W, H):
    """A dialog's title strip (the top dialogs.TITLE_MIN_PX of its box) reads the same at source times s_a and s_b on
    the grey copy (mean difference under dialogs.SAME_TOL): it is still up (dialog_up_test's measure, on the copy)."""
    import numpy as np
    from pipeline.edit import changes as ch
    from pipeline.edit import dialogs as dl
    cells = ch._cells((box[0], box[1], box[2], box[1] + dl.TITLE_MIN_PX), W, H)
    if cells is None:
        return False
    x0, y0, x1, y1 = cells
    a, b = ch.frame_at(frames, s_a)[y0:y1, x0:x1], ch.frame_at(frames, s_b)[y0:y1, x0:x1]
    return float(np.abs(a.astype(np.int16) - b.astype(np.int16)).mean()) < dl.SAME_TOL


TEXT_LINT = "C11"            # a step's `lint` key (schemas/steps.schema.json, R453's seen-and-kept) that waives C11 for
                             # the cues of its line, with the reason (as R625's A2 waivers in round_lints)


def check_caption_text(plan, run=None, cache_dir=None, words_at=None, regions=None, approved=None, shots=False,
                       switch=None, by_id=None):
    """C11 (R625, VIDEO_RULES C2; 04-D p3.02b: a bottom-right caption on the Drop Field window's rows from round 1 to
    final r3; 05-A: one over the Open dialog's date, type and size): a caption never covers text of the shot's
    subject, measured on the cue's box (checks.cue_box, which holds the box the render draws) against the
    recording's words (OCR, named_area's cache) inside the subject (subject_regions), read every TEXT_STEP_S through
    the camera's view at rest. A cover holds TEXT_SAMPLES reads in a row and reaches TEXT_COVER_X_PX across and past
    the word's middle down (TEXT_COVER_SHARE of its height on screen, TEXT_COVER_Y_PX at least): a box along a word's
    top or bottom edge leaves it readable.

    The subject is an `about` box (every word in it) or a dialog (K14's box, or the dialog measured inside a shot
    that names one), where only the words that share one of the line's own words count (line_terms: R625's C11, "a
    caption may cover text the line isn't about"; 05-B, passed, had eleven cues over a dialog's other labels,
    Washout, Name, Image Options, and none over what its line said; 04-D r3's cue covered "DAY(Flight Date)" and the
    other choices of the line's "MDY of Flight Date"). Over that text, with a caption spot that covers none of it and nothing hard (the planner's keep-out: plan.covers_what;
    what only opens or changes under the cue, R477, is said, not counted): fails ("C2 text"), naming the spot. Listed
    ("C2 text listed") where no spot is clear (R521: accepted), where the cue is on David's own corner (R521: his
    call), on a video David passed (named_area.approved_run), and without AIDV_M07_CHECKS=1 (switch: the Tableau
    chain's checks; the Quick Sight videos keep their old line check). A step whose `lint` names TEXT_LINT ("C11")
    with a reason waives it for the cues of its line ("C2 text waived"; by_id: the steps by id). One finding a cue.

    A shot's framing box (a `whole` that is no dialog) is not judged: it holds whatever else sits in the frame, and
    David's reading of C11 is the text the line is about, not any text on screen (04-D r3: 56 of 115 cues sat on
    words inside their shot's box; r5 and 04-C r6 passed with captions on the Data pane and the Measure Values card
    inside theirs). shots=True lists those too, each "C2 text listed" (a builder's own look: 04-C r4's captions over
    the first letters of the table's dates are found this way); it reads a frame every TEXT_STEP_S of most cues.

    words_at (tests): edit time -> [(text, x, y, w, h)] in recording px; regions: subject_regions' list."""
    from pipeline.edit import named_area as na
    from pipeline.edit import plan as planner
    from pipeline.edit.checks import cue_box
    W, H, keys, segs = plan["width"], plan["height"], plan.get("camera") or [], plan.get("segments") or []
    settings = plan["settings"]["captions"]
    style = dict(settings, **plan["captions"].get("style", {}))
    regs = regions if regions is not None else subject_regions(plan, run)
    if not shots:
        regs = [r for r in regs if r[5] != "shot"]
    if not regs or not keys:
        return []
    order = {"about": 0, "dialog": 1, "shot": 2}
    regs = sorted(regs, key=lambda r: order.get(r[5], 3))   # a word in two regions belongs to the more exact one
    jobs = []
    for c in plan["captions"]["cues"]:
        rs = [r for r in regs if r[0] < c["end"] and c["start"] < r[1]]
        if not rs:
            continue
        cb = cue_box(c, style)
        ts = [(t, tv, seen) for t, tv, seen in planner.check_times(keys, c["start"], c["end"], TEXT_STEP_S)]
        if any(r[0] <= t <= r[1] and _depth(cb, _screen(keys, tv, r[2], W, H)) >= TEXT_COVER_Y_PX
               for t, tv, _ in ts for r in rs):           # the box reaches a subject at all: worth reading the frames
            jobs.append((c, cb, rs, ts))
    if not jobs:
        return []
    if words_at is None:
        if run is None:
            return [finding("caption_over", "C2 text listed", None, "caption_text not run: no recording to read")]
        cache = na.OcrCache(run, cache_dir or na.cache_dir(run))
        if not (Path(run) / cache.video).exists():
            return [finding("caption_over", "C2 text listed", None,
                            f"caption_text not run: no recording to read ({cache.video})")]
        got = cache.words(sorted({na.src_at(segs, t) for _, _, _, ts in jobs for t, _, _ in ts}))
        words_at = lambda t: got.get(cache.key(na.src_at(segs, t)), [])   # noqa: E731
    if approved is None:
        approved = bool(run is not None and na.approved_run(run))
    if switch is None:
        from pipeline.edit import m07
        switch = m07.on()
    memo = {}

    def words(t):                                         # the frame's words worth counting, once a frame
        k = round(t, 3)
        if k not in memo:
            memo[k] = [(str(x[0]), float(x[1]), float(x[2]), float(x[3]), float(x[4])) for x in words_at(t)
                       if float(x[4]) >= na.MIN_SRC_PX and sum(ch_.isalnum() for ch_ in str(x[0])) >= TEXT_MIN_CHARS]
        return memo[k]

    ups = {}

    def up_at(r, t):                                      # a measured dialog's own test (subject_regions), once a time
        k = (id(r), round(t, 3))
        if k not in ups:
            try:
                ups[k] = bool(r[6](t))
            except Exception:                             # no frame to read: taken as up, as the plan says
                ups[k] = True
        return ups[k]

    def under(box, t, tv, rs, terms):
        """The subject's words under box at edit time t (view at rest tv): [(word key, text, region)]. In a dialog,
        only a word that shares one of the line's own words (terms: line_terms) is the line's subject (R625's C11: a
        caption may cover text the line isn't about); in an `about` box, every word is."""
        out = []
        live = [r for r in rs if r[0] <= t <= r[1] and (len(r) < 7 or up_at(r, t))]   # a measured dialog: still up
        for text, x, y, w, h in words(t) if live else ():
            r = next((r for r in live if r[2][0] <= x + w / 2 <= r[2][2] and r[2][1] <= y + h / 2 <= r[2][3]), None)
            if r is None or (r[5] == "dialog" and not (_terms(text) & terms)):
                continue
            (x0, y0), (x1, y1) = cam.to_screen(keys, tv, (x, y), W, H), cam.to_screen(keys, tv, (x + w, y + h), W, H)
            if (min(box[2], x1) - max(box[0], x0) >= TEXT_COVER_X_PX
                    and min(box[3], y1) - max(box[1], y0) >= max(TEXT_COVER_Y_PX, TEXT_COVER_SHARE * (y1 - y0))):
                out.append(((text, int(x // 8), int(y // 8)), text, r))
        return out

    def held(box, ts, rs, terms):
        """The words box covers for TEXT_SAMPLES reads in a row (a long move's middle, or a cue's only read, at
        once): {word key: (text, region, first t)}."""
        got_, run_ = {}, {}
        plain = [x for x in ts if not x[2]]
        for t, tv, seen in sorted(ts, key=lambda x: (x[2], x[0])):
            now = {k: (text, r) for k, text, r in under(box, t, tv, rs, terms)}
            for k, (text, r) in now.items():
                run_.setdefault(k, []).append(t)
                if k not in got_ and (seen or len(run_[k]) >= min(TEXT_SAMPLES, max(1, len(plain)))):
                    got_[k] = (text, r, run_[k][0])
            if not seen:
                for k in [k for k in run_ if k not in now]:
                    run_.pop(k)
        return got_

    def n_under(sp, ts, rs, terms):                       # a spot: any read counts (it must be clear throughout)
        sbx = (sp[1], sp[2], sp[1] + sp[3], sp[2] + sp[4])
        return len({k for t, tv, _ in ts for k, _, _ in under(sbx, t, tv, rs, terms)})

    keep = planner_clear(plan)
    out = []
    for c, cb, rs, ts in jobs:
        terms = line_terms(plan, c)
        hit = held(cb, ts, rs, terms)
        if not hit:
            continue
        flat = " ".join(c["text"].split())
        texts = list(dict.fromkeys(text for text, _, _ in hit.values()))
        first_t = min(t for _, _, t in hit.values())
        reg = min((r for _, r, _ in hit.values()), key=lambda r: order.get(r[5], 3))
        exact = reg[5] in ("about", "dialog")
        kind = {"about": "what the line is about", "dialog": "the dialog", "shot": "the shot's subject"}[reg[5]]
        mine = c.get("caption_override")
        corner = mine.split(",")[0].strip() if mine else None
        try:
            hard, _, cursor = keep.keep(c)
        except Exception:                                 # an older plan the planner can't read: no spot is offered
            hard, cursor = None, []
        free, fewer, over_r477 = None, None, None
        if hard is not None:
            spots = caption_spots_r521(c["text"], settings, (W, H))
            if corner:
                spots.sort(key=lambda sp: sp[0] != corner)
            for sp in spots:
                if sp[0] == c["pos"]["where"] and sp[5] == c["text"]:
                    continue
                cov = planner.covers_what(sp, hard, cursor, keep.stay)
                if any("(R477)" not in x["what"] for x in cov):
                    continue                              # over something hard: not a spot to offer
                n = n_under(sp, ts, rs, terms)
                name = f"{sp[0]} ({sp[5].count(chr(10)) + 1} lines)"
                if n == 0 and not cov:
                    free = name
                    break
                if n == 0 and over_r477 is None:
                    over_r477 = name
                if 0 < n < len(hit) and not cov and (fewer is None or n < fewer[1]):
                    fewer = (name, n)
        named = ", ".join(f"\"{t}\"" for t in texts[:TEXT_NAMED_MAX]) + (
            f" and {len(texts) - TEXT_NAMED_MAX} more" if len(texts) > TEXT_NAMED_MAX else "")
        head = (f"the caption \"{flat[:50]}\" ({c['pos']['where']}, {tc(c['start'])}"
                + (", David's own corner" if mine else "") + f") covers text of {kind} ({reg[3]}): {named} "
                f"({len(hit)} word{'' if len(hit) == 1 else 's'}, from {tc(first_t)}; the cue's box on the "
                "recording's words, C11, R625)")
        clear = free or over_r477
        if clear:
            fix = f"; clear of it: {clear}" + ("" if free else ", which is over what opens or changes under the cue "
                                               "(R477): pin it there with over_changes if that is nothing to read")
        elif fewer:
            fix = (f"; no caption spot is clear of the subject's text (R521: accepted); fewer under {fewer[0]} "
                   f"({fewer[1]} word{'' if fewer[1] == 1 else 's'})")
        else:
            fix = "; no caption spot is clear of the subject's text (R521: accepted)"
        steps = [n["step"] for n in plan.get("narration") or []
                 if n["start"] < c["end"] and c["start"] < n["start"] + n.get("length", 0)]
        waived = next(((s, ((by_id or {}).get(s) or {}).get("lint", {}).get(TEXT_LINT)) for s in steps
                       if ((by_id or {}).get(s) or {}).get("lint", {}).get(TEXT_LINT)), None)
        stop = bool(free) and exact and not mine and not approved and switch and not waived   # review B3, M2: a
        why = ("" if stop or not clear else                  # spot over what opens under the cue is no clear spot
               " (the only spot clear of the text is over what opens under the cue, R477: listed)" if not free else
               " (R521: his corner, his call)" if mine else
               " (the shot's framing box holds more than its subject: listed)" if not exact else
               f" (waived by {waived[0]}'s lint: {waived[1]})" if waived else
               " (approved video: listed)" if approved else
               " (listed: C11 stops only with AIDV_M07_CHECKS=1, the Tableau chain's checks)")
        if stop:
            fix += (f", or give {' or '.join(steps[:2]) or 'its step'} `\"lint\": {{\"{TEXT_LINT}\": \"<why the "
                    "text may be covered>\"}` (R625)")
        rule = "C2 text" if stop else "C2 text waived" if waived and free and exact and not mine else "C2 text listed"
        out.append(finding("caption_over", rule, first_t, head + fix + why,
                           cue_start=c["start"], words=texts, n_words=len(hit), subject=reg[5], free=clear,
                           fewer=fewer[0] if fewer else None))
    return out


# --------------------------------------------------------------------------------------------- box_cover (P4)
def ocr_lines(folder):
    """{file name: [{"text", "box", "words": [(text, x, y, w, h)]}]} for every image in the folder: Windows OCR's own
    text lines (pipeline/privacy/winocr.ps1, one PowerShell call), not the flattened words linecheck.ocr returns."""
    res = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                          str(ROOT / "pipeline" / "privacy" / "winocr.ps1"), str(folder)],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    out = {}
    for rec in (json.loads(l) for l in res.splitlines() if l.strip().startswith("{")):
        lines = []
        for ln in rec["lines"] or []:
            ws = [(w["t"], w["x"], w["y"], w["w"], w["h"]) for w in ln.get("words") or []]
            if ws:
                lines.append({"text": ln.get("text") or " ".join(w[0] for w in ws), "words": ws})
        out[rec["file"]] = lines
    return out


def cells(lines):
    """The text items on a frame, [(text, (x0, y0, x1, y1))]: each OCR line split where its words are further apart
    than twice their height (a list row and the "Abc" beside it are two items)."""
    out = []
    for ln in lines:
        ws = sorted(ln["words"], key=lambda w: w[1])
        cur = [ws[0]]
        for w in ws[1:]:
            p = cur[-1]
            if w[1] - (p[1] + p[3]) > 2 * max(p[4], w[4]):
                out.append(cur)
                cur = [w]
            else:
                cur.append(w)
        out.append(cur)
    return [(" ".join(w[0] for w in c), (min(w[1] for w in c), min(w[2] for w in c),
                                          max(w[1] + w[3] for w in c), max(w[2] + w[4] for w in c))) for c in out]


def lists_of(items):
    """The vertical lists among text items: runs of LIST_MIN or more items sharing a left or a right edge (within
    0.4 of their height, at least 6 px), evenly spaced (each gap within PITCH_TOL of the run's median), each
    [(text, box)] top to bottom."""
    out = []
    for edge in (0, 2):
        pool = sorted(items, key=lambda it: it[1][edge])
        used = set()
        for i, it in enumerate(pool):
            if i in used:
                continue
            h = it[1][3] - it[1][1]
            tol = max(6.0, 0.4 * h)
            group = [j for j, o in enumerate(pool) if j not in used and abs(o[1][edge] - it[1][edge]) <= tol]
            if len(group) < LIST_MIN:
                continue
            col = sorted((pool[j] for j in group), key=lambda o: o[1][1])
            for run in _even_runs(col):
                if len(run) >= LIST_MIN:
                    out.append(run)
                    used |= {j for j in group if pool[j] in run}
    uniq = []
    for r in sorted(out, key=len, reverse=True):          # a run found at both edges counts once
        if not any(set(map(id, r)) <= set(map(id, u)) for u in uniq):
            uniq.append(r)
    return uniq


def _even_runs(col):
    """col (top to bottom) split into runs of even spacing."""
    if len(col) < 2:
        return [col]
    cy = [(o[1][1] + o[1][3]) / 2 for o in col]
    gaps = [b - a for a, b in zip(cy, cy[1:])]
    pos = sorted(g for g in gaps if g > 1)
    if not pos:
        return [col]
    med = pos[len(pos) // 2]
    runs, cur = [], [col[0]]
    for o, g in zip(col[1:], gaps):
        if abs(g - med) <= PITCH_TOL * med:
            cur.append(o)
        else:
            runs.append(cur)
            cur = [o]
    runs.append(cur)
    return runs


def _named(text, line):
    """The list row's text is named in the line (its words, punctuation aside, in order)."""
    w = re.findall(r"[a-z0-9]+", text.lower())
    if not w or len("".join(w)) < 3:
        return False
    return re.search(r"\b" + r"\W+".join(map(re.escape, w)) + r"\b", line.lower()) is not None


NUMBER = re.compile(r"[-+$(]?\d[\d,.]*[%)]?")


def _numeric(rows):
    """Most of the rows read as numbers."""
    return sum(1 for o in rows if NUMBER.fullmatch(o[0].strip())) * 2 > len(rows)


def box_rows(box, items, bars=None):
    """The lists box frames, as [(run, inside, above, below, relation)]: a list whose rows sit inside the box ("list"),
    or whose labels end left of it while the box spans their rows and each row's bar runs from its label into the
    box ("rows": the bars it frames; bars(label box, x) says a row is filled from the label's right edge to x, read
    on the frame; without it no "rows" list is found), with BOX_IN_MIN rows or more inside its height; above and
    below: the run's rows past its top and bottom edges (a row the edge cuts through counts as outside), from the edge
    outwards."""
    out = []
    for run in lists_of(items):
        x0, x1 = min(o[1][0] for o in run), max(o[1][2] for o in run)
        h = sorted(o[1][3] - o[1][1] for o in run)[len(run) // 2]
        within = x0 >= box[0] - h and x1 <= box[2] + h
        beside = box[0] - BOX_BESIDE_PX <= x1 <= box[0] + h and x0 < box[0] and bars is not None
        if not (within or beside):
            continue
        inside = [o for o in run if o[1][1] >= box[1] - 1 and o[1][3] <= box[3] + 1]
        if len(inside) < BOX_IN_MIN:
            continue
        if not within and sum(1 for o in inside if bars(o[1], box[0] + 2)) < BARS_SHARE * len(inside):
            continue                                  # labels beside it, but not of bars running into it
        kind = _numeric(inside)                       # a column's header isn't one of its rows: rows outside count
        same = lambda rows: next((rows[:i] for i, o in enumerate(rows) if _numeric([o]) != kind), rows)   # while
        above = same([o for o in run if o[1][1] < box[1] - 1][::-1])   # they are of the kind inside (numbers or
        below = same([o for o in run if o[1][3] > box[3] + 1])         # words: Highlight Table's "East" over 5.22)
        out.append((run, inside, above, below, "list" if within else "rows"))
    return out


def judge_box(box, items, line, waiver=None, bars=None):
    """P4 (R520) on one box: [(rule, what)] for the lists it frames (box_rows). A row outside that the line names
    fails; a line naming none of the list's rows (it is about the list) fails when BOX_CONT_MIN rows or more run on
    past one edge; a line naming rows that all sit inside passes. A waiver (the step's `cover_ok`) lists it instead."""
    out = []
    for run, inside, above, below, rel in box_rows(box, items, bars):
        named_out = [o[0] for o in above + below if _named(o[0], line)]
        named_in = [o[0] for o in inside if _named(o[0], line)]
        what = "list" if rel == "list" else "rows (their labels beside it)"
        if named_out:
            say = f"the line names {', '.join(named_out[:3])}, outside the box"
        elif named_in:
            continue                                  # it frames the rows its line names
        elif len(below) >= BOX_CONT_MIN or len(above) >= BOX_CONT_MIN:
            parts = []
            if len(below) >= BOX_CONT_MIN:
                parts.append(f"{len(below)} below its bottom edge (from {below[0][0]})")
            if len(above) >= BOX_CONT_MIN:
                parts.append(f"{len(above)} above its top edge (from {above[0][0]})")
            say = f"it holds {len(inside)} of the {what}, {inside[0][0]} to {inside[-1][0]}; the {what} " + \
                  ("runs" if rel == "list" else "run") + " on: " + \
                  " and ".join(parts)
        else:
            continue
        out.append(("P4 waived" if waiver else "P4", say + (f" (waived: {waiver})" if waiver else "")))
    return out


def _frames_for(run, plan, times, out_dir):
    """The frames the viewer sees at times (linecheck.frames), reusing check_named's frame of the same time where it
    is on disk; [path] in the order of times, copied into one folder for ocr_lines."""
    import hashlib
    from pipeline.edit import linecheck as lc
    sig = hashlib.sha256(json.dumps([plan["camera"], plan["segments"]], sort_keys=True).encode()).hexdigest()[:10]
    fdir = Path(out_dir) / f"box_cover_frames_{sig}"
    fdir.mkdir(parents=True, exist_ok=True)
    named = [Path(run) / "checks" / f"named_frames_{sig}", Path(out_dir) / f"named_frames_{sig}"]
    paths, todo = [], []
    for i, t in enumerate(times):
        p = fdir / f"f{i:04d}_{t:08.3f}.png"
        if not p.exists():
            src = next((q for d in named if d.exists() for q in d.glob(f"f*_{t:08.3f}.png")), None)
            if src:
                shutil.copyfile(src, p)
            else:
                todo.append((i, t))
        paths.append(p)
    if todo:
        tmp = fdir / "_render"
        made = lc.frames(Path(run), plan, [t for _, t in todo], tmp)
        for (i, t), q in zip(todo, made):
            shutil.move(str(q), str(paths[i]))
        shutil.rmtree(tmp, ignore_errors=True)
    return fdir, paths


def bar_test(png):
    """bars(label box, x) for a frame: the strip from the label's right edge (plus 3 px) to x, at the label's middle
    (5 px tall), differs from the page (the frame's brightest common grey) by BAR_DIFF in BAR_FILL of its pixels."""
    import numpy as np
    from PIL import Image
    g = np.asarray(Image.open(png).convert("L"), dtype=np.int16)
    page = int(np.percentile(g, 90))

    def bars(lb, x):
        y = int((lb[1] + lb[3]) / 2)
        a, b = int(lb[2]) + 3, int(x)
        if b - a < 4:
            return True                               # the box starts at the label: nothing between to read
        strip = g[max(0, y - 2):y + 3, max(0, a):min(g.shape[1], b)]
        return strip.size > 0 and float((abs(strip - page) > BAR_DIFF).mean()) >= BAR_FILL
    return bars


def check_box_cover(run, plan, by_id, out_dir, lines_at=None, bars_at=None):
    """P4 (R520; Bullet round 2, 00:56 to 00:58: the box round the Dest City Name list stopped at "Bangor, ME" with
    three cities below it, and 02:44: the box on the bars stopped at Augusta with four rows below): each rect mark,
    read on the frame it is drawn on (draw end + 0.2 s, as the named check reads it), against the vertical lists of
    text OCR finds there (judge_box). lines_at: {t: OCR lines} and bars_at: {t: bars test} in place of the frames
    and OCR (tests)."""
    from pipeline.narration import timing
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    layers = [ly for ly in (plan.get("marks") or {}).get("layers") or [] if ly["kind"] == "rect"]
    if not layers:
        return []
    mark_t = [round(min(ly["draw1"] + 0.2, ly["fade0"]), 2) for ly in layers]
    if lines_at is None:
        try:
            fdir, paths = _frames_for(run, plan, sorted(set(mark_t)), out_dir)
            got = ocr_lines(fdir)
            lines_at = {t: got.get(p.name, []) for t, p in zip(sorted(set(mark_t)), paths)}
            bars_at = {t: bar_test(p) for t, p in zip(sorted(set(mark_t)), paths)}
        except Exception as e:                        # no recording, or OCR unavailable: say so, fail nothing
            return [finding("box_cover", "P4 listed", None, f"not run: {type(e).__name__}: {str(e)[-200:]}")]
    lines = {n["step"]: n for n in plan.get("narration") or []}
    out = []
    for ly, t in zip(layers, mark_t):
        step = by_id.get(ly["step"]) or {}
        n = lines.get(ly["step"])
        text = timing.of(n)["display_text"] if n else ""
        waiver = step.get("cover_ok")
        sb = _screen(keys, t, _box(ly), W, H)
        for rule, say in judge_box(sb, cells(lines_at.get(t) or []), text, waiver, (bars_at or {}).get(t)):
            out.append(finding("box_cover", rule, ly["draw0"], f"the rect mark of {ly['step']} ({tc(t)}, "
                               f"{[round(v) for v in sb]}): {say} (R520: a box holds everything it is about)",
                               step=ly["step"], box=[round(v) for v in sb]))
    return out


# ------------------------------------------------- the checks David's review of 2026-11-09 14:08 showed missing
DUP_IOU = 0.7                # P1: two marks whose boxes overlap over this (intersection over union) mark one box
MARK_REST_S = 1.0            # K16 (R540): a drawn mark is seen at rest this long after its draw ends ...
MARK_REST_SLACK_S = 0.1      # ... "about" 1.0 s: a move this much early passes (04-A r2 p1.06's pan at 0.96 s)
CLICK_MARK_IOU = 0.5         # K16: a mark on its step's click target (this much IoU, or holding it) is P6's, not K16's
SUBJECT_BEAT_S = 1.0         # S15 (R540): the silence heard before a line that turns to a new subject, at least


def _iou(a, b):
    i = _inter(a, b)
    u = _area(a) + _area(b) - i
    return i / u if u > 0 else 0.0


def _boxes(ly):
    return [_box(ly)] + [_box(e) for e in ly.get("extra") or []]


def _origin(ly):
    return "the take's own" if ly.get("live") else "an on-click" if ly.get("on_click") else "an added"


def check_mark_dup(plan):
    """P1 (nothing is marked a second time; David 2026-11-09 14:08 on 04-B r2 02:04, "Add all members": "something in
    our code that is causing some double drawing"; there the take's own box and the planner's on-click box on one
    spot, 0.4 s apart): two marks that draw a box (rects and highlights; arrows aren't boxes) on one box, their boxes'
    IoU over DUP_IOU, up at once (from one's draw to the other's fade's end) or in the same step. Reported at the
    second's draw."""
    ls = sorted([ly for ly in (plan.get("marks") or {}).get("layers") or [] if ly["kind"] != "arrow"],
                key=lambda ly: ly["draw0"])
    out = []
    for i, a in enumerate(ls):
        for b in ls[i + 1:]:
            iou = max(_iou(x, y) for x in _boxes(a) for y in _boxes(b))
            at_once = b["draw0"] < a["fade1"] - 1e-6
            if iou <= DUP_IOU or not (at_once or a["step"] == b["step"]):
                continue
            how = (f"both up at once from {tc(b['draw0'])}" if at_once else
                   f"again {b['draw0'] - a['fade1']:.1f} s after the first faded, in the same step")
            out.append(finding("mark_dup", "P1", b["draw0"], f"{b['step']}: {_origin(b)} {b['kind']} mark "
                               f"({tc(b['draw0'])}) on the box {_origin(a)} {a['kind']} mark of {a['step']} drew at "
                               f"{tc(a['draw0'])} ({[round(v) for v in _box(b)]}, IoU {iou:.2f}), {how}: one box "
                               "marked twice (P1: nothing is marked a second time; keep one, the take's own where it "
                               "is one)", step=b["step"], first=a["step"], iou=round(iou, 3), at_once=at_once))
    return out


def _on_click_target(ly, targets):
    """The mark is on its step's click target (P6's mark: released at the click, the camera free to follow it)."""
    if ly.get("on_click"):
        return True
    t = targets.get(ly["step"])
    if t is None:
        return False
    b = _box(ly)
    return _iou(b, t) >= CLICK_MARK_IOU or (b[0] <= t[0] and b[1] <= t[1] and b[2] >= t[2] and b[3] >= t[3]
                                            and _area(b) <= 4 * _area(t))


def check_mark_then_move(plan):
    """K16 (R540; David 2026-11-09 14:08, 04-A r2 01:00 to 01:03, the box on the single bar: "we zoom in immediately,
    and I think it just needs to pause for a little bit"; 04-B r2 01:44, the axis box): the camera holds still while a
    mark is drawn and about MARK_REST_S after its draw ends, so the viewer sees it at rest before the camera moves on.
    A pan or zoom starting from the mark's draw to MARK_REST_S (less MARK_REST_SLACK_S) after its draw end fails. A
    mark on its step's click target is P6's (released at its click; K10 holds the camera for the click's ring), not
    this rule's; a highlight dims rather than draws. One finding per mark, at the move's start."""
    keys = plan.get("camera") or []
    rest = ((plan.get("settings") or {}).get("zoom") or {}).get("mark_rest_s", MARK_REST_S)
    targets = {c["step"]: tuple(c["box"]) for c in plan.get("click_targets") or []}
    mv = camera_moves(keys)
    out = []
    for ly in (plan.get("marks") or {}).get("layers") or []:
        if ly.get("style") != "draw" or _on_click_target(ly, targets):
            continue
        m = next((m for m in mv if ly["draw0"] - 1e-6 <= m["t0"] < ly["draw1"] + rest - MARK_REST_SLACK_S), None)
        if m is None:
            continue
        after = m["t0"] - ly["draw1"]
        out.append(finding("mark_then_move", "K16", m["t0"], f"{ly['step']}: a {_kind(m)} ({m['t0']:.2f} to "
                           f"{m['t1']:.2f}s, {m['k0']['s']:.2f}x to {m['k1']['s']:.2f}x) starts "
                           + (f"{after:.2f} s after" if after >= 0 else f"{-after:.2f} s before the end of")
                           + f" the {ly['kind']} mark's draw ({tc(ly['draw0'])} to {tc(ly['draw1'])}): the mark is "
                           f"seen at rest {rest:g} s before the camera moves on (R540: draw it earlier, or a pause)",
                           step=ly["step"], rest=round(after, 3), draw1=round(ly["draw1"], 3)))
    return out


def heard_before(narration):
    """[(silence heard before the line, the line's first word's time, narration entry)]: word to word, as
    plan.heard_silences measures S4 (the first line has none)."""
    from pipeline.edit.plan import shifted
    from pipeline.narration import timing
    out, said = [], None
    for n in narration:
        ws, bts = timing.of(n)["words"], [tuple(x) for x in n.get("beats", [])]
        if not ws:
            continue
        first = n["start"] + shifted(ws[0]["start"], bts)
        if said is not None:
            out.append((round(first - said, 3), round(first, 3), n))
        said = n["start"] + shifted(ws[-1]["end"], bts)
    return out


def check_subject_beat(plan, by_id):
    """S15 (R540; David 2026-11-09 14:08 on 04-B r2 01:44 to 01:46, before "Dest State is the state each flight lands
    in.": "the topic has changed, and so we need to have a little bit of a breather there ... add at least a second,
    on up to our max of two seconds"): a step marked `"beat": "subject"` in its steps file (set in the script; the
    planner gives it its `pause_before_s`, R505) has at least SUBJECT_BEAT_S of silence heard before its line, from the
    last line's last word to its first. Over S4's 2 s ceiling is S4's (heard_silences), not this check's. A marked
    step it can't measure (its line not in the plan's narration, the plan's first line, or no words) is listed, never
    passed over in silence (Fable 2026-11-09, #7b)."""
    beat = {sid for sid, s in (by_id or {}).items() if s.get("beat") == "subject"}
    if not beat:
        return []
    want = ((plan.get("settings") or {}).get("pacing") or {}).get("subject_beat_s", SUBJECT_BEAT_S)
    out, seen = [], set()
    for gap, first, n in heard_before(plan.get("narration") or []):
        if n.get("step") in beat:
            seen.add(n["step"])
        if n.get("step") in beat and gap < want - 1e-3:
            head = " ".join((n.get("display_text") or "").split()[:6])
            out.append(finding("subject_beat", "S15", first - gap, f"{n['step']} turns to a new subject (`beat: "
                               f"subject`), but only {gap:.2f} s of silence is heard before \"{head}...\" "
                               f"({tc(first)}): at least {want:g} s, up to S4's 2 s (R540: its pause_before_s)",
                               step=n["step"], gap=gap))
    out += [finding("subject_beat", "S15 listed", None, f"{sid} is marked `beat: subject`, but its line isn't in the "
                    "plan's narration with words after another line's (not voiced, or the first line): not measured",
                    step=sid) for sid in sorted(beat - seen)]
    return out


def check_zoom_stutter(plan):
    """K6 (camera moves are decisive; David 2026-11-09 14:08 on 04-A r2 03:10 to 03:12: "two zooms in two seconds into
    the Filters shelf ... That just needs to be one zoom"): two zooms the same way with under STUTTER_REST_S still
    between them (pipeline.edit.camera_churn.stutters) are one zoom made in two."""
    from pipeline.edit import camera_churn as cc
    rest = ((plan.get("settings") or {}).get("zoom") or {}).get("stutter_rest_s", cc.STUTTER_REST_S)
    return [finding("zoom_stutter", "K6", s["t0"], f"zoom {'in' if s['dir'] > 0 else 'out'} {s['scales'][0]:.2f}x to "
                    f"{s['scales'][1]:.2f}x, {s['rest']:.2f} s still, then {'in' if s['dir'] > 0 else 'out'} again to "
                    f"{s['scales'][2]:.2f}x ({tc(s['t0'])} to {tc(s['t1'])}): one zoom made in two, under {rest:g} s "
                    "apart (K6: go there in one move)", rest=s["rest"], scales=s["scales"])
            for s in cc.stutters(plan, rest)]


# -------------------------------------------------------------------------------------------------- all of them
NAMES = ("box_cover", "caption_over", "zoom_back", "drop_hold", "zoom_stutter", "mark_then_move", "subject_beat",
         "mark_dup")


def run(run_dir, plan, by_id, out_dir, want):
    """The checks that `want` (a set of check names) asks for; one that can't run says so in its own section and
    leaves the others to run."""
    jobs = [("zoom_back", "K15", lambda: check_zoom_back(plan)),
            ("zoom_stutter", "K6", lambda: check_zoom_stutter(plan)),                 # 2026-11-09 14:08
            ("drop_hold", "K15", lambda: check_drop_hold(plan)),
            ("mark_then_move", "K16", lambda: check_mark_then_move(plan)),           # R540
            ("subject_beat", "S15", lambda: check_subject_beat(plan, by_id)),        # R540
            ("mark_dup", "P1", lambda: check_mark_dup(plan)),                        # 2026-11-09 14:08
            ("caption_over", "C2", lambda: check_caption_over(plan, run=run_dir, out_dir=out_dir)
             + check_corner_cover(plan, run_dir) + check_caption_reason(plan)),                                         # build 2b (C3)
            ("caption_over", "C2 text", lambda: check_caption_text(plan, run=run_dir, by_id=by_id)),   # C11 (R625)
            ("box_cover", "P4", lambda: check_box_cover(run_dir, plan, by_id, out_dir))]
    found = []
    for name, rule, job in jobs:
        if name not in want:
            continue
        try:
            found += job()
        except Exception as e:                        # noqa: BLE001 (said in the report, the rest still run)
            # "not run", not "listed": the line check stops on it, so a crashed check can't pass (Fable #7a)
            found.append(finding(name, f"{rule} not run", None, f"{name} not run: {type(e).__name__}: "
                                 f"{str(e)[-200:]}"))
    return found
