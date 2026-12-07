"""The measured checks for proposals B4 to B9 of David's review of 2026-11-18 (marks, clicks and the pointer; accepted
under R625; VIDEO_RULES P1, P6, P20, W2, K15). Run by the line check with the other measured checks
(pipeline.edit.checks.run_edit), and on their own with

    python -m pipeline.edit.checks runs/<run_id>
        --only=ring_close,click_mark,list_mark,result_lead,pointer_rest,drag_arrow

  ring_close    B4  a click's ring, and the box on what it clicks, end when the window, list or menu the click closed
                    goes. On the recording: the text and lines under the click's target (its logged box cut to the
                    ring's 88 px, else the whole box) at the click, against each frame the viewer sees after it;
                    under GONE_KEPT of them still there, the target has gone (the window closed). The ring showing
                    over RING_LATE_S past that, or the box on the target (a rect or spotlight round the click point,
                    up at the click) fully faded BOX_LATE_S or more past it, fails
  click_mark    B5  every "click X" line has a mark on X: a step that clicks (left or double, not a drag) and names
                    its click word has a rect, arrow or spotlight round the click point (or pointing at it) up at
                    some time from its line's start to the click; else a recorded reason, the step's `not_pointed`
                    entry for its click word (R186), or `marks_ok`
  list_mark     B6  a mark on what a click picks is drawn before the click: a mark round the click point drawn after
                    the click, on a target the click closed (ring_close's measure: gone by the time it is whole),
                    marks what is no longer there (a list option, after the list has closed)
  result_lead   B7  a sentence that announces a result ("... opens", "... appears") never starts before the click that
                    causes it: its first word against the step's last click before the sentence's end (the plan's
                    click and word times), by RESULT_LEAD_S or more
  pointer_rest  B8  the drawn pointer never rests on a label the line names: still for REST_MIN_S or more while a line
                    plays, inside the camera's frame, its arrow on a word the line says (OCR, named_area's cache) or
                    on text beside the box it has just drawn (NEAR_MARK_PX)
  drag_arrow    B9  a drag's arrow has its own minimum time: a drag's arrow (a layer with drag_arrow) whole for
                    DRAG_ARROW_WHOLE_S at least; and a drag whose drop opens a window (a right-drag, or an expect that
                    waits for a window) has its drop arrow (K15, R607)

Each finding's rule is its proposal's VIDEO_RULES rule (P6, P1, W2, P20, K15), with " listed" (shown in the
report, no marker or stop) in a video David passed (checks.passed_video) and " waived" with the step's `marks_ok`
entry for the check (a reason). A check that raises gives "<rule> not run", which the line check stops on.
Calibration and proof: research/tj2_04_fix/X05/MARKS.md.
"""
import math
import re
from pathlib import Path

import numpy as np

from pipeline.edit import linecheck as lc
from pipeline.edit.checks import _gray_at, _mark_box, finding, passed_video

NAMES = ("ring_close", "click_mark", "list_mark", "result_lead", "pointer_rest", "drag_arrow")

# ---------------------------------------------------------------------------------------------- B4: what a click closed
SCALE = 2               # frames read at half size (960 by 540): Tableau's 11 to 14 px text keeps its strokes
EDGE_DIFF = 40          # grey levels between two neighbouring pixels (at SCALE) that count as a stroke's edge
EDGE_MIN_PX = 25        # fewer edge pixels than this under the target (at SCALE): nothing to follow, not measured
RING_HALF_PX = 44       # the ring's reach round the click point (remotion constants.ts RING_MAX_DIAMETER_PX 88 / 2)
TARGET_CORE_PX = 20     # with no logged target box: the square this far round the click point
GONE_KEPT = 0.45        # under this share of the target's edges still in place (within a pixel): it has gone
GONE_FRAMES = 2         # ... for this many frames in a row (a one-frame dip is a hover or a flash)
LOOK_S = 2.5            # how long after the click to look for the target going (a window's close is 1 to 4 frames)
BASE_FRAMES = 2         # the target as it was: this many frames before the click (the calibration can put a click's
                        # change on its own frame: 04-E round 5's p3.02, the menu already gone at the click's frame)
RING_LATE_S = 0.3       # B4: the ring may show up to this long past the close: its last 0.3 s is its fade (T8), so a
                        # ring ending this soon after the close is already fading out with the window (F04B's
                        # ring_until "shows", 0.1 s past the first change: 0.10 s on 04-B's OK in round 7; 04-B round
                        # 5's p1.03, a dialog opening over Microsoft Excel, 0.22 s; 04-D's Text file, the Open dialog
                        # over it, 0.25 s). The cases: 04-B round 5's OK 0.62 s, Open 0.55 s, the other OK 0.52 s;
                        # 04-C round 5's DATE pick 0.62 s; 04-E round 5's menu item 0.65 s
BOX_LATE_S = 0.25       # B4: a box on the target fully faded this long past the close (05-B's spotlights held 1.8 s
                        # past the click that closed what they lit: 0.55 to 1.98 s)
RELEASED_AT_CLICK_S = 0.1   # a box that starts to fade this soon after the click (an on_click box, released on it) is
                        # already doing what B4 asks and passes, however soon the target went (R108 review B2b, must
                        # 4: its 0.25 s fade against the 0.25 s limit failed it whenever the target went on the
                        # click's own frame, 7 of 9 closes on 04-E)


def edges(g, diff=EDGE_DIFF):
    """The stroke edges of a grey picture: pixels whose right or lower neighbour differs by diff grey levels or more."""
    g = np.asarray(g, dtype=np.int16)
    e = np.zeros(g.shape, bool)
    e[:, :-1] |= np.abs(np.diff(g, axis=1)) >= diff
    e[:-1, :] |= np.abs(np.diff(g, axis=0)) >= diff
    return e


def _grow(e):
    """Edges grown by a pixel each way (a stroke that moved a pixel in the re-encode is still there)."""
    out = e.copy()
    out[1:, :] |= e[:-1, :]
    out[:-1, :] |= e[1:, :]
    out[:, 1:] |= e[:, :-1]
    out[:, :-1] |= e[:, 1:]
    return out


def kept_share(before, after, diff=EDGE_DIFF, min_px=EDGE_MIN_PX):
    """The share of before's edges still in place in after (within a pixel), or None when before has fewer than
    min_px edges (a blank area: nothing to follow). A pressed button or a lit row keeps its text (0.8 to 1.0); a
    window that closed leaves what was under it (0.0 to 0.3)."""
    e0 = edges(before, diff)
    n = int(e0.sum())
    if n < min_px:
        return None
    return float((e0 & _grow(edges(after, diff))).sum()) / n


def target_region(click, targets):
    """The recording px boxes ring_close follows for a click, in order of preference: its step's logged target box
    (click_targets) cut to the ring's reach round the click point, then the whole logged box (a list option clicked
    right of its word: 04-D round 1's DATE pick, the cut holding only the row's hover tint), else the TARGET_CORE_PX
    square round it. gone_time follows each that has something to follow."""
    x, y = click["at"]["x"], click["at"]["y"]
    ring = (x - RING_HALF_PX, y - RING_HALF_PX, x + RING_HALF_PX, y + RING_HALF_PX)
    for b in targets.get(click["step"]) or []:
        box = (b[0] - 2, b[1] - 2, b[2] + 2, b[3] + 2)
        if box[0] <= x <= box[2] and box[1] <= y <= box[3]:
            cut = (max(box[0], ring[0]), max(box[1], ring[1]), min(box[2], ring[2]), min(box[3], ring[3]))
            out = [cut] if cut[2] - cut[0] >= 6 and cut[3] - cut[1] >= 6 else []
            return out + ([box] if box != cut else [])
    return [(x - TARGET_CORE_PX, y - TARGET_CORE_PX, x + TARGET_CORE_PX, y + TARGET_CORE_PX)]


def _crop(g, box, scale=SCALE):
    H, W = g.shape
    x0, y0 = max(0, int(box[0] / scale)), max(0, int(box[1] / scale))
    x1, y1 = min(W, int(math.ceil(box[2] / scale))), min(H, int(math.ceil(box[3] / scale)))
    return g[y0:y1, x0:x1]


def gone_time(plan, click, region, frames, fps, look=LOOK_S):
    """The edit time the click's target goes (the first of GONE_FRAMES frames in a row whose share of the target's
    edges at the click, kept_share, is under GONE_KEPT), or None (still there, or nothing to follow). frames:
    {source time: grey frame at 1/SCALE} holding src_at of the click's time and of every frame up to look after it.
    Also returns the curve [(edit t, share)]. region: a box, or target_region's list: every one whose picture at the
    click has EDGE_MIN_PX edges is followed, and the target has gone only when all of them have (the share is their
    largest): the ring's cut alone could read a lit row's outline going at the press, its words still there, as the
    target going."""
    t0 = click["t"]
    s0 = base_src(plan, t0, fps)
    boxes = [region] if region and not isinstance(region[0], (tuple, list)) else list(region or [])
    follow = [(r, _crop(frames[s0], r)) for r in boxes if int(edges(_crop(frames[s0], r)).sum()) >= EDGE_MIN_PX]
    if not follow:
        return None, []
    curve, low = [], 0
    for k in range(0, int(round(look * fps)) + 1):
        t = t0 + k / fps
        s = lc.src_at(plan, t)[0]
        share = max(kept_share(base, _crop(frames[s], r)) for r, base in follow)
        curve.append((round(t, 4), round(share, 3)))
        low = low + 1 if share < GONE_KEPT else 0
        if low >= GONE_FRAMES:
            return curve[-GONE_FRAMES][0], curve
    return None, curve


def base_src(plan, t, fps):
    """The source time of the target as it was: BASE_FRAMES before the click in source time, inside the click's own
    segment (R108 review B2b, S3: two frames back in edit time is the screen before a cut when the click is a frame or
    two after one)."""
    return max(0.0, lc.src_at(plan, t)[0] - BASE_FRAMES / fps)


def frames_after(plan, clicks, fps, look=LOOK_S):
    """The source times gone_time reads for these clicks: the base (base_src) and every frame from the click to look
    after it."""
    out = set()
    for c in clicks:
        out.add(base_src(plan, c["t"], fps))
        for k in range(0, int(round(look * fps)) + 1):
            out.add(lc.src_at(plan, c["t"] + k / fps)[0])
    return sorted(out)


# ------------------------------------------------------------------------------------------------- shared by the checks
RULES = {"ring_close": "P6", "click_mark": "P1", "list_mark": "P6", "result_lead": "W2", "pointer_rest": "P20",
         "drag_arrow": "K15", "drop_arrow": "K15"}   # the VIDEO_RULES rule each finding is under (B4 to B9, R625)
MARK_PAD_PX = 8         # a rect or spotlight is on the click's target when the click point is inside it, or this near
ARROW_REACH_PX = 36     # an arrow is on it when its head is this near the target's logged box (marks.arrow_points puts
                        # the head arrow_gap_px outside the box)
ARROW_NEAR_PX = 60      # ... or, with no logged box, this near the click point
ON_BOX_SHARE = 0.5      # or a rect or spotlight this much of which lies inside the target's logged box
NO_X = {"click", "it", "this", "that", "here", "there", "right-click", "double-click", "choose", "select", "pick",
        "them", "one"}  # a click word that names no X ("I'll click it"): click_mark has nothing to look for


def _rule(check, passed, why):
    """The finding's rule: its VIDEO_RULES id, " waived" with a reason from the step's `marks_ok`, " listed" in a
    video David passed."""
    base = RULES[check]
    return f"{base} waived" if why else f"{base} listed" if passed else base


def _waiver(by_id, step, check):
    return ((by_id.get(step) or {}).get("marks_ok") or {}).get(check)


def _targets(plan):
    out = {}
    for t in plan.get("click_targets") or []:
        out.setdefault(t["step"], []).append(tuple(t["box"]))
    return out


def _target_box(click, targets):
    """The click's logged target box (recording px) that holds its point, or None."""
    x, y = click["at"]["x"], click["at"]["y"]
    return next((b for b in targets.get(click["step"]) or [] if b[0] - 2 <= x <= b[2] + 2 and b[1] - 2 <= y <= b[3] + 2),
                None)


def on_target(m, click, targets):
    """True when mark layer m marks the click's target: a rect or spotlight (or one of a spotlight's extra regions)
    holding the click point (MARK_PAD_PX), or an arrow whose head is ARROW_REACH_PX from the target's box (or
    ARROW_NEAR_PX from the point). A drag's arrow marks a drag, not a click's target."""
    x, y = click["at"]["x"], click["at"]["y"]
    if m.get("drag_arrow"):
        return False
    if m["kind"] == "arrow":
        hx, hy = m["to"]["x"], m["to"]["y"]
        box = _target_box(click, targets)
        if box is not None:
            return (box[0] - ARROW_REACH_PX <= hx <= box[2] + ARROW_REACH_PX
                    and box[1] - ARROW_REACH_PX <= hy <= box[3] + ARROW_REACH_PX)
        return math.dist((hx, hy), (x, y)) <= ARROW_NEAR_PX
    box = _target_box(click, targets)
    for b in [m] + list(m.get("extra") or []):
        x0, y0, x1, y1 = _mark_box(b)
        if x0 - MARK_PAD_PX <= x <= x1 + MARK_PAD_PX and y0 - MARK_PAD_PX <= y <= y1 + MARK_PAD_PX:
            return True
        if box is not None and (x1 - x0) * (y1 - y0) > 0:   # a box on the target's label, the click beside it in the
            ix = max(0.0, min(x1, box[2]) - max(x0, box[0]))   # same row (04-B's p1.09: "New Union" boxed, the click
            iy = max(0.0, min(y1, box[3]) - max(y0, box[1]))   # 14 px to its right)
            if ix * iy >= ON_BOX_SHARE * (x1 - x0) * (y1 - y0):
                return True
    return False


def _clicks(plan):
    return sorted((plan.get("cursor") or {}).get("clicks") or [], key=lambda c: c["t"])


def _action(by_id, step):
    return (by_id.get(step) or {}).get("action") or {}


def closing_click(c, by_id):
    """A click whose target may close: a left click or a double-click (a right-click opens a menu over its target, and
    a drag's press closes nothing). A step the steps file doesn't hold is measured."""
    a = _action(by_id, c["step"])
    return not a or (a.get("type") == "click" and a.get("button") != "right")


def unread_closes(run_dir, plan, by_id):
    """Why ring_close and list_mark can't measure (R108 review B2b, S4): the plan has segments and closing clicks but
    the run's recording isn't there (moved to an archive). None when there is a recording, or nothing to measure."""
    video = None if run_dir is None else Path(run_dir) / (plan.get("video") or "raw.mp4")
    if not plan.get("segments") or (video is not None and video.is_file()):
        return None
    n = sum(1 for c in _clicks(plan) if closing_click(c, by_id))
    return f"no recording ({video}) to read whether {n} closing click(s)' targets went" if n else None


def measure_closes(run_dir, plan, by_id, frames=None):
    """[{click, region, gone (edit s or None), look}] for every closing click: when its target went (gone_time). Each
    click looks as far as anything on it shows: its ring, a mark on its target up at the click or drawn after it
    (LOOK_S at most). frames: {source time: grey frame at 1/SCALE} for the tests; else each click's frames are read
    from the run's recording on their own (a few dozen half-size frames at a time). None when there is nothing to
    read (no recording, no segments)."""
    video = None if run_dir is None else Path(run_dir) / (plan.get("video") or "raw.mp4")
    if not plan.get("segments") or (frames is None and (video is None or not video.is_file())):
        return None
    from pipeline.edit import marks as mk
    fps, targets = plan["fps"], _targets(plan)
    marks = (plan.get("marks") or {}).get("layers") or []
    out = []
    for c in _clicks(plan):
        if not closing_click(c, by_id):
            continue
        ends = [min(c["t"] + mk.ring_s(c), c.get("until", math.inf))]
        ends += [m["fade1"] for m in marks if m["draw0"] <= c["t"] + 0.05 < m["fade1"] and on_target(m, c, targets)]
        ends += [m["draw1"] for m in marks if c["t"] - 0.05 <= m["draw0"] <= c["t"] + LOOK_S and on_target(m, c, targets)]
        look = min(LOOK_S, max(ends) - c["t"] + 0.1)
        region = target_region(c, targets)
        fr = frames if frames is not None else _gray_at(video, frames_after(plan, [c], fps, look), fps, scale=SCALE)
        g, _ = gone_time(plan, c, region, fr, fps, look)
        out.append({"click": c, "region": region, "gone": g, "look": round(look, 3)})
    return out


# ------------------------------------------------------------------------------------------------------- B4 ring_close
def check_ring_close(run_dir, plan, by_id, closes=None, passed=None):
    """B4 (R625; P6): a click's ring, and the box on its target, end when the window, list or menu the click closed
    goes. For each closing click whose target went (measure_closes): its ring showing over RING_LATE_S past that
    (the ring ends at the click plus marks.ring_s, or at its `until`: a cut, or the step's `ring_until`), and each rect
    or spotlight on its target that is up at the click and fully faded BOX_LATE_S or more past it. One finding each."""
    closes = measure_closes(run_dir, plan, by_id) if closes is None else closes
    if not closes:
        return []
    from pipeline.edit import marks as mk
    targets = _targets(plan)
    marks = (plan.get("marks") or {}).get("layers") or []
    passed = passed_video(plan) if passed is None else passed
    found = []
    for x in closes:
        c, g = x["click"], x["gone"]
        if g is None:
            continue
        why = _waiver(by_id, c["step"], "ring_close")
        rule = _rule("ring_close", passed, why)
        tail = f": waived, {why}" if why else ""
        end = min(c["t"] + mk.ring_s(c), c.get("until", math.inf))
        if end - g > RING_LATE_S + 1e-6:
            found.append(finding("ring_close", rule, g, f"{c['step']}'s click closes what it clicked {g - c['t']:.2f}s "
                                 f"after the click, and its ring shows {end - g:.2f}s more, over what was under it "
                                 f"(B4: the ring ends with what it closed, at most {RING_LATE_S}s after; give the step "
                                 f"`ring_until: \"shows\"`){tail}", step=c["step"], late=round(end - g, 3)))
        for m in marks:
            if m["kind"] in ("rect", "highlight") and m["draw0"] <= c["t"] + 0.05 < m["fade1"] \
                    and m["fade0"] > c["t"] + RELEASED_AT_CLICK_S \
                    and on_target(m, c, targets) and m["fade1"] - g >= BOX_LATE_S - 1e-6:
                found.append(finding("ring_close", rule, g, f"the {m['kind']} of {m['step']} on {c['step']}'s click "
                                     f"target is still up {m['fade1'] - g:.2f}s after the click closed it (gone "
                                     f"{g - c['t']:.2f}s after the click; the mark fades {m['fade0']:.2f} to "
                                     f"{m['fade1']:.2f}s): B4, a click target's box ends with what the click closed, "
                                     f"faded at most {BOX_LATE_S}s after ("
                                     + ("it is released at the click (on_click), but its hold carries the fade "
                                        f"{m['fade0'] - c['t']:.2f}s past it: shorten its hold, or waive it"
                                        if m.get("on_click") else "release it at the click") + f"){tail}",
                                     step=c["step"], mark_step=m["step"], late=round(m["fade1"] - g, 3)))
    return found


# -------------------------------------------------------------------------------------------------------- B6 list_mark
LIST_LATE_S = 0.1       # B6: a mark on a click's target whole this long after the target went marks what has gone


def check_list_mark(plan, by_id, closes, passed=None):
    """B6 (R625; P6): a mark on what a click picks is drawn before the click. A mark on a closing click's target (a
    rect, spotlight or arrow: on_target) that starts at or after the click and is whole LIST_LATE_S or more after the
    target went (measure_closes) marks what is no longer there: a list option after the list closed (04-D round 1's
    picks, R291's delay drawing the arrow after the click's ring). One finding a mark."""
    if not closes:
        return []
    targets = _targets(plan)
    marks = (plan.get("marks") or {}).get("layers") or []
    passed = passed_video(plan) if passed is None else passed
    found = []
    for x in closes:
        c, g = x["click"], x["gone"]
        if g is None:
            continue
        for m in marks:
            if m["draw0"] >= c["t"] - 0.05 and m["draw1"] - g >= LIST_LATE_S and m["draw0"] <= c["t"] + LOOK_S \
                    and on_target(m, c, targets):
                why = _waiver(by_id, m["step"], "list_mark")
                found.append(finding("list_mark", _rule("list_mark", passed, why), m["draw0"],
                                     f"the {m['kind']} of {m['step']} is drawn on {c['step']}'s click target "
                                     f"{m['draw0'] - c['t']:.2f}s after the click, but the click closed it "
                                     f"{g - c['t']:.2f}s after: it marks what is no longer there (B6: a mark on what a "
                                     f"click picks is drawn before the click; give the mark `before_click: true`)"
                                     + (f": waived, {why}" if why else ""), step=m["step"], click=c["step"]))
    return found


# ------------------------------------------------------------------------------------------------------- B5 click_mark
def check_click_mark(plan, by_id, passed=None):
    """B5 (R625; P1): every "click X" line has a mark on X. A clicking step (any button; not a drag) whose line names
    its click word (not one in NO_X) needs a mark on the click's target (on_target) up at some time from its line's
    start to the later of its end and the end of the click's ring (one drawn after the click counts here; list_mark
    judges its timing, B6); else a recorded reason: the step's `not_pointed` entry for the click word (R186),
    `marks_ok: {"click_mark": why}`, or its `brief` reason (W13: taught before, the camera's close-in stands for the
    mark, which P1 waives). A repeat's rest (`repeat_of`: T10) needs none. One finding a click."""
    from pipeline.edit import marks as mk
    targets = _targets(plan)
    marks = (plan.get("marks") or {}).get("layers") or []
    lines = {n["step"]: n for n in plan.get("narration") or []}
    passed = passed_video(plan) if passed is None else passed
    found, seen = [], set()
    for c in _clicks(plan):
        st = by_id.get(c["step"]) or {}
        a, nar = st.get("action") or {}, st.get("narration") or {}
        word = (nar.get("click_word") or "").strip()
        if a.get("type") != "click" or not word or word.lower() in NO_X or st.get("repeat_of") \
                or c["step"] not in lines or c["step"] in seen:
            continue
        n = lines[c["step"]]
        t0, t1 = min(n["start"], c["t"]) - 0.05, max(c["t"] + mk.ring_s(c), n["start"] + n["length"])
        if any(m["draw0"] <= t1 and m["fade1"] >= t0 and on_target(m, c, targets) for m in marks):
            continue
        seen.add(c["step"])
        brief = st.get("brief") if isinstance(st.get("brief"), str) and st.get("brief").strip() else None
        reason = {k.lower(): v for k, v in (st.get("not_pointed") or {}).items()}.get(word.lower()) \
            or _waiver(by_id, c["step"], "click_mark") or brief
        found.append(finding("click_mark", _rule("click_mark", passed, reason), c["t"],
                             f"{c['step']} says to click \"{word}\" and nothing marks it while its line plays or its ring "
                             "shows, only the ring (B5: every \"click X\" line has a mark on X, or a recorded reason: "
                             "the step's `not_pointed` entry for the word, `marks_ok`, or `brief`)"
                             + (f": waived, {reason}" if reason else ""), step=c["step"], word=word))
    return found


# ------------------------------------------------------------------------------------------------------ B7 result_lead
RESULT_RE = re.compile(r"\b(opens|appears|pops up|shows up|comes up|drops down|is added|closes|disappears|goes away)\b",
                       re.I)            # a sentence that announces a result (04-E's "The Blend Relationships dialog opens")
RELATIVE_RE = re.compile(r"\b(that|which|where|as it|when it|once it|until it)\s+$", re.I)   # "the list that opens":
                        # what an earlier click opened, not this sentence's announcement
RESULT_LEAD_S = 0.3     # B7: the announcement may start this little before the click (a click lands while a sentence's
                        # first word is said); 04-E round 5's "The Blend Relationships dialog opens," led its click by
                        # 0.9 s


def line_words(n):
    """A narration entry's display text and its words with edit times: (text, [{word, start, end, char}])."""
    from pipeline.narration import timing
    meta = timing.of(n)
    parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n["audio_s"]}]
    at = lambda o: next((p["at"] + o - p["in"] for p in reversed(parts) if p["in"] <= o + 1e-6), n["start"] + o)
    return meta["display_text"], [{**w, "start": at(w["start"]), "end": at(w["end"])} for w in meta["words"]]


def check_result_lead(plan, by_id, passed=None, words_of=line_words):
    """B7 (R625; W2): a sentence that announces a result (RESULT_RE, not in a relative clause: "the list that opens")
    never starts before the click that causes it: the step's own clicks (a line-only step: none, its result comes from
    a click before its line). The announcement starts at its clause (the sentence's first word, or the first after the
    last comma before the result's word); a click of the step that lands RESULT_LEAD_S or more after that start, and
    no later than 1.5 s after the result's word, causes a result the line has already announced. words_of: the
    entry's (display text, timed words) for the tests."""
    from pipeline.edit import sentences
    passed = passed_video(plan) if passed is None else passed
    clicks = _clicks(plan)
    found = []
    for n in plan.get("narration") or []:
        mine = [c for c in clicks if c["step"] == n["step"]]
        if not mine:
            continue
        text, ws = words_of(n)
        if not ws:
            continue
        cuts = [b["after"] for b in sentences.breaks(text, ws)] + [len(ws) - 1]
        a = 0
        for z in cuts:
            sent_ws, a = ws[a:z + 1], z + 1
            if not sent_ws:
                continue
            c0 = sent_ws[0]["char"][0]
            sent = text[c0:sent_ws[-1]["char"][1]]            # char: [start, end) of the word
            for mt in RESULT_RE.finditer(sent):
                if RELATIVE_RE.search(sent[:mt.start()]):
                    continue
                vw = next((w for w in sent_ws if w["char"][0] <= c0 + mt.start() < w["char"][1]), sent_ws[-1])
                comma = sent.rfind(",", 0, mt.start())
                start_w = next((w for w in sent_ws if w["char"][0] > c0 + comma), sent_ws[0]) if comma >= 0 \
                    else sent_ws[0]
                late = [c for c in mine if start_w["start"] + RESULT_LEAD_S <= c["t"] <= vw["end"] + 1.5]
                if not late:
                    continue
                c = late[0]
                why = _waiver(by_id, n["step"], "result_lead")
                found.append(finding("result_lead", _rule("result_lead", passed, why), start_w["start"],
                                     f"{n['step']}'s \"{sent.strip()[:80]}\" announces \"{mt.group(0)}\" from "
                                     f"{start_w['start']:.2f}s, {c['t'] - start_w['start']:.2f}s before the click that "
                                     "causes it (B7: a sentence that announces a result never starts before its click; "
                                     "move the click into the pause before the sentence, its cue word earlier)"
                                     + (f": waived, {why}" if why else ""), step=n["step"],
                                     lead=round(c["t"] - start_w["start"], 3)))
    return found


# ----------------------------------------------------------------------------------------------------- B8 pointer_rest
REST_MIN_S = 2.0        # B8: a drawn pointer still this long during a line, on a label the line names (04-B's 2.5 s on
                        # the Text tile and 16 s on New Union; 04-D's 100 s on the table's digits)
ARROW = ((0.5, 0.5), (0.5, 16.2), (4.4, 12.6), (7.1, 18.6), (9.5, 17.6), (6.9, 11.7), (11.8, 11.7))
ARROW_GRID_H = 19       # the drawn pointer's outline on its 12 by 19 grid, tip at (0, 0) (remotion/src/Cursor.tsx ARROW,
                        # GRID_H), drawn cursor.style.height_px tall in recording px (in source space, R46)
GLYPH_COVER = 0.25      # a word is under the pointer when the arrow covers this share of one of its letters (a cell
                        # as tall as the word, 0.6 of that wide), or its tip is in the word's box: 04-D's arrow on the
                        # first digit of 260.0 beside the boxed 48 covers 0.38 of it
NEAR_MARK_PX = 40       # B8: text this near the box the pointer has just drawn is what the viewer reads round the
                        # marked label (04-D's next column, 8 to 11 px from each box), so the pointer rests off it too


def _norm(w):
    """A word as read or said, for matching: lower case, letters and digits only; a number's ".0" and commas dropped
    (the table's "48.0" is the line's "48")."""
    w = re.sub(r"(?<=\d),(?=\d)", "", str(w).lower())
    w = re.sub(r"(?<=\d)\.0+\b", "", w)
    return re.sub(r"[^a-z0-9.]", "", w).strip(".")


def rests(plan, min_s=REST_MIN_S):
    """The drawn pointer's rests: [(t0, t1, (x, y), step)] where it is still for min_s or more, in edit time: from a
    move's end to the next move's start (or the plan's end), the hidden spans (R47) taken out."""
    cur = plan.get("cursor") or {}
    ms = sorted(cur.get("moves") or [], key=lambda m: m["t0"])
    end = plan.get("duration_s") or max([s["t"] + s["dur"] for s in plan.get("segments") or []] + [0.0])
    out = []
    for i, m in enumerate(ms):
        a, b = m["t1"], (ms[i + 1]["t0"] if i + 1 < len(ms) else end)
        pieces = [(a, b)]
        for h0, h1 in cur.get("hidden") or []:
            pieces = [q for p0, p1 in pieces for q in ((p0, min(p1, h0)), (max(p0, h1), p1)) if q[1] > q[0]]
        out += [(p0, p1, (m["to"]["x"], m["to"]["y"]), m.get("step")) for p0, p1 in pieces if p1 - p0 >= min_s]
    return out


def arrow_area(p, h, box):
    """The area (px squared) of box (x0, y0, x1, y1) the drawn pointer with its tip at p, h px tall, covers: the
    ARROW outline sampled on a half-pixel grid."""
    k = h / ARROW_GRID_H
    poly = [(p[0] + x * k, p[1] + y * k) for x, y in ARROW]
    xs = [q[0] for q in poly]
    ys = [q[1] for q in poly]
    x0, y0 = max(box[0], min(xs)), max(box[1], min(ys))
    x1, y1 = min(box[2], max(xs)), min(box[3], max(ys))
    if x1 <= x0 or y1 <= y0:
        return 0.0
    gx, gy = np.meshgrid(np.arange(math.floor(x0), math.ceil(x1), 0.5) + 0.25, np.arange(math.floor(y0), math.ceil(y1), 0.5) + 0.25)
    keep = (gx >= x0) & (gy >= y0) & (gx <= x1) & (gy <= y1)
    gx, gy = gx[keep], gy[keep]
    inside = np.zeros(gx.shape, bool)
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):   # even-odd rule
        cross = (ay > gy) != (by > gy)
        with np.errstate(divide="ignore", invalid="ignore"):
            xc = ax + (gy - ay) * (bx - ax) / np.where(by == ay, 1e-9, by - ay)
        inside ^= cross & (gx < xc)
    return float(inside.sum()) / 4


def under_pointer(p, words, h):
    """The OCR words [(text, x, y, w, h)] the drawn pointer at p covers: its tip inside the word's box, or the arrow
    (arrow_area) over GLYPH_COVER of one letter's cell."""
    out = []
    for w in words:
        x0, y0, x1, y1 = w[1], w[2], w[1] + w[3], w[2] + w[4]
        if w[3] <= 0 or w[4] <= 0:
            continue
        if (x0 - 2 <= p[0] <= x1 + 2 and y0 - 2 <= p[1] <= y1 + 2) \
                or arrow_area(p, h, (x0, y0, x1, y1)) >= GLYPH_COVER * w[4] * min(w[3], 0.6 * w[4]):
            out.append(w)
    return out


def drawn_before(plan, t0, p):
    """The box of the mark the pointer has just drawn when its rest at p starts at t0 (the move ending there is a
    mark's gesture, and a layer of that step finishes drawing then), or None."""
    cur = plan.get("cursor") or {}
    mv = next((m for m in cur.get("moves") or [] if abs(m["t1"] - t0) < 0.02 and m.get("gesture") in
               ("rect", "arrow", "highlight", "underline")), None)
    if mv is None:
        return None
    lay = [m for m in (plan.get("marks") or {}).get("layers") or []
           if m["step"] == mv["step"] and abs(m["draw1"] - t0) < 0.1 and not m.get("drag_arrow")]
    return _mark_box(lay[0]) if lay else None


def check_pointer_rest(run_dir, plan, by_id, words=None, passed=None, words_of=line_words):
    """B8 (R625; P20): the drawn pointer parks beside, never on, a label the line names. Each rest of REST_MIN_S or
    more (rests) while a line plays, inside the camera's frame at its middle, whose pointer covers (under_pointer) an
    OCR'd word the lines playing then say (_norm: "48.0" is "48"), or text within NEAR_MARK_PX of the box it has just
    drawn (drawn_before: the pointer left at the box's corner, on the next column's digits, 04-D), fails. The step's
    `pointer_park` moves or hides the pointer through such a rest (pipeline.edit.pointer_real.park_moves);
    `marks_ok: {"pointer_rest": why}` waives it. words: {edit time: OCR words} for the tests; else named_area's OCR
    cache (r567.ocr_words). One finding a rest."""
    from pipeline.edit import plan as pl
    lines = plan.get("narration") or []
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    h = ((plan.get("cursor") or {}).get("style") or {}).get("height_px", 36)
    cand = []
    for t0, t1, p, step in rests(plan):
        on = [n for n in lines if n["start"] < t1 and t0 < n["start"] + n["length"]]
        heard = sum(min(t1, n["start"] + n["length"]) - max(t0, n["start"]) for n in on)
        if heard < REST_MIN_S:
            continue
        a = max(t0, min(n["start"] for n in on))
        b = min(t1, max(n["start"] + n["length"] for n in on))
        tm = round((a + b) / 2, 3)
        if not pl._in_box(p, pl._frame_at(keys, tm, W, H)[1]):
            continue
        cand.append((t0, t1, p, step, on, tm))
    if not cand:
        return []
    if words is None:
        from pipeline.edit import r567
        words = r567.ocr_words(run_dir, plan, sorted({x[5] for x in cand}))
    passed = passed_video(plan) if passed is None else passed
    moved = {m.get("step") for m in (plan.get("cursor") or {}).get("moves") or []}
    found = []
    for t0, t1, p, step, on, tm in cand:
        said = {_norm(w["word"]) for n in on for w in words_of(n)[1]} - {""}
        box = drawn_before(plan, t0, p)
        near = (lambda w: box is not None and box[0] - NEAR_MARK_PX <= w[1] + w[3] and w[1] <= box[2] + NEAR_MARK_PX
                and box[1] - NEAR_MARK_PX <= w[2] + w[4] and w[2] <= box[3] + NEAR_MARK_PX)
        hits = [w for w in under_pointer(p, words.get(tm) or [], h) if _norm(w[0]) in said or near(w)]
        if not hits:
            continue
        sid = on[0]["step"]
        why = _waiver(by_id, sid, "pointer_rest") or _waiver(by_id, step, "pointer_rest")
        names = ", ".join(sorted({f"\"{w[0]}\"" for w in hits}))
        whose = f"which {sid}'s line says" if any(_norm(w[0]) in said for w in hits) else "beside the box it drew"
        park, whom = sid, "the step"                      # park_moves parks a step's rests after its own moves, and
        if step and step != sid and sid in moved:         # only a step without moves the rest its line starts in
            park, whom = step, f"{step}, whose move ends in this rest ({sid}'s line plays over it; R108 review B2b)"
        found.append(finding("pointer_rest", _rule("pointer_rest", passed, why), t0,
                             f"the drawn pointer rests {t1 - t0:.1f}s ({t0:.2f} to {t1:.2f}s) at ({p[0]:.0f}, "
                             f"{p[1]:.0f}), on {names}, {whose} (B8: the pointer parks beside, never on, a label the "
                             f"line names; give {whom} `pointer_park`: a point beside it, or \"hide\")"
                             + (f": waived, {why}" if why else ""), step=park, rest_s=round(t1 - t0, 2)))
    return found


# ------------------------------------------------------------------------------------------------------- B9 drag_arrow
DRAG_ARROW_WHOLE_S = 0.6   # B9: a drag's arrow whole (drawn to its fade) at least this long: P6's click target minimum
                           # (marks.click_hold_min_s 0.6), the least any drawn mark holds; the house's drop arrow held
                           # 0.2 s (marks.drop_arrow_times), the review's "P7's 1.8 s can't be met by an arrow that
                           # tracks a one-second carry" (04-B, 04-C)


def opens_window(step):
    """A drag whose drop opens a window: a right-drag (Tableau's Drop Field window) or one whose expect waits for a
    window (uia type Window, as the Filter dialog a field dropped on Filters opens)."""
    a, ex = step.get("action") or {}, step.get("expect") or {}
    return a.get("type") == "drag" and (a.get("button") == "right" or "type:Window" in str(ex.get("locator") or ""))


def check_drag_arrow(plan, by_id, passed=None):
    """B9 (R625; K15): a drag's arrow has its own minimum time: each drag arrow (a layer with drag_arrow) whole
    for DRAG_ARROW_WHOLE_S at least (K15); and a drag whose drop opens a window (opens_window) has its drop arrow, an
    arrow that tracks to the drop (K15, R607). `marks_ok: {"drag_arrow": why}` waives either. One finding each."""
    marks = (plan.get("marks") or {}).get("layers") or []
    passed = passed_video(plan) if passed is None else passed
    found = []
    for m in marks:
        if not m.get("drag_arrow"):
            continue
        whole = m["fade0"] - m["draw1"]
        if whole < DRAG_ARROW_WHOLE_S - 1e-6:
            why = _waiver(by_id, m["step"], "drag_arrow")
            found.append(finding("drag_arrow", _rule("drag_arrow", passed, why), m["draw1"],
                                 f"{m['step']}'s drag arrow is whole for {whole:.2f}s ({m['draw1']:.2f} to "
                                 f"{m['fade0']:.2f}s), under {DRAG_ARROW_WHOLE_S}s (B9: a drag's arrow has its own "
                                 "minimum time; the exercise's marks.drag_arrow_hold_s)"
                                 + (f": waived, {why}" if why else ""), step=m["step"], whole=round(whole, 3)))
    drawn = {m["step"] for m in marks if m.get("drag_arrow")}

    def has_drop_arrow(sid, st):
        """The step's own marks hold an arrow `at_drop` (R607) and the plan drew a drag arrow for it. A layer doesn't
        say which kind it is (marks.lay_out sets drag_arrow on both), so the steps file decides (R108 review B2b,
        must 2: the curved arrow alone, gone at the drop, passed)."""
        return sid in drawn and any(m.get("drag_arrow") and m.get("at_drop") for m in st.get("marks") or [])

    t_of = {c["step"]: c["t"] for c in _clicks(plan)}
    for sid, st in by_id.items():
        if sid in t_of and opens_window(st) and not has_drop_arrow(sid, st):
            why = _waiver(by_id, sid, "drag_arrow")
            found.append(finding("drag_arrow", _rule("drop_arrow", passed, why), t_of[sid],
                                 f"{sid}'s drop opens a window and has no drop arrow (B9, K15: a drag whose drop opens "
                                 "a dialog gets an arrow that tracks to the drop, R607: an arrow mark with `at_drop`)"
                                 + (f": waived, {why}" if why else ""), step=sid))
    return found


def run(run_dir, plan, by_id, out_dir, want):
    """The checks that `want` (a set of check names) asks for; one that can't run says so in its own section and
    leaves the others to run. ring_close and list_mark share one reading of the recording (measure_closes)."""
    closes = {}

    def got_closes():
        if "v" not in closes:                         # read once, even when it raises (review B2b's NIT: list_mark
            try:                                      # read the recording again and raised again)
                closes["v"] = measure_closes(run_dir, plan, by_id)
            except Exception as e:                    # noqa: BLE001 (each check that wanted it says "not run")
                closes["v"], closes["e"] = None, e
        if "e" in closes:
            raise closes["e"]
        return closes["v"]

    def closing(name, check):
        got = got_closes()
        why = unread_closes(run_dir, plan, by_id) if got is None else None
        if why:                                       # R108 review B2b, S4: "none" would read as every ring right
            rule = "P6 not run listed" if passed_video(plan) else "P6 not run"
            return [finding(name, rule, None, f"{name} not run: {why} (R108 review B2b; a video David passed: listed)"
                            if rule.endswith("listed") else f"{name} not run: {why} (R108 review B2b)")]
        return check(got or [])

    jobs = [("ring_close", "P6", lambda: closing("ring_close",
                                                 lambda got: check_ring_close(run_dir, plan, by_id, closes=got))),
            ("click_mark", "P1", lambda: check_click_mark(plan, by_id)),
            ("list_mark", "P6", lambda: closing("list_mark", lambda got: check_list_mark(plan, by_id, got))),
            ("result_lead", "W2", lambda: check_result_lead(plan, by_id)),
            ("pointer_rest", "P20", lambda: check_pointer_rest(run_dir, plan, by_id)),
            ("drag_arrow", "K15", lambda: check_drag_arrow(plan, by_id))]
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
