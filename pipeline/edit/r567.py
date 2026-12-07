"""R567's measured check (David, 2026-11-14, research/reviews/tj1_david_20261114/REVIEW.md, 07-A "Boxes (marks)" 1 to
6 and 07-B 1): a box goes round the visible part of what the line names, and comes before the click or drag.

    python -m pipeline.edit.r567 runs/<run_id> [--plan=<edit_plan.json>] [--offset=<s>] [--json=<out.json>]

Two checks on every drawn box (a rect mark of style draw in plan["marks"]["layers"]), each finding on plan time:

  box_order  R567, R49  a box on its step's click target is whole (draw1) before that click or the drag's press. On
                        the target (on_target): the press lands inside the box, or within PRESS_NEAR_PX of it while the
                        box sits on the pressed element (a drag's press point is on the source's row, often just past
                        the text the box frames); a box over REGION_RATIO times the pressed element's area frames a
                        region round it (a menu or pane the click opens: 05-B p1.03, 05-D p2.01), not the target.
                        07-A's Map, Tree and Area boxes were whole 2.6 to 3.1 s after the press: the steps' fixed boxes
                        ended 6 px short of the press point (only the drawn pad reached it), so the planner (plan.py,
                        the added mark on its own click target) didn't take them for the click target's mark; R291
                        moved them past the press's circle and marks.lay_out's P14 carry rule waited for the drop.
  box_cover  R567, R522 the box frames the whole of what it names and its line clears the text:
                        - fragment: a box made from the click (a press_point square, or an `of: action` mark) frames
                          under FRAG_SHARE of the element the click lands on (the take's logged element, clipped to
                          the frame): a square on the note, the area chart or a title (07-A 1550, 2800, 6250, 8200).
                          A small click target (an element no longer than SMALL_PX: a handle, a button, a radio) is
                          boxed where the click lands and passes (07-A 8253); an element over WINDOW_SHARE of the
                          frame is the window or canvas (a point on it): nothing to frame. A box holding every word OCR
                          reads in the element frames its visible part and passes (06-A's "Percent of Total": the
                          words of a menu row wider than them).
                        - cut: a term the line names (named_area.line_jobs: labels, quoted words, capitalised runs,
                          numbers, `reads`), found by OCR on the recording at the box's draw end, that the box touches
                          and whose OCR box one of its edges runs through (CROSS_IN_PX inside it): "Floating" at 07-A
                          13200, "Map" at 07-A's drags. A stop when half the text or more is inside the box (it frames
                          part of the term); listed when less is (its line crosses a named word beside it, R522:
                          05-B's "Search" over a menu's box). An edge on the OCR box's border passes (06-A's "Entire
                          View", the live box tight round the item, its line clear of the glyphs on the frame).
                        - beside (listed, not a stop): the box holds no text, isn't on a click, and a named term sits
                          within NEAR_PX outside it: the box on empty space next to its target.

Built beside checks_r52x.box_cover (R520: a box on a list holds every row its line is about) and
checks.check_mark_objects (R479: a fixed box whose at_word names a whole map or chart against the logged elements);
neither is repeated here. The OCR is named_area's cache (runs/<run>/named_ocr/<run>_ocr.json), read on the recording,
so a re-plan whose camera moved reuses it; a frame not cached is read once (ffmpeg + Windows OCR, no render).
"""
import json
import sys
from pathlib import Path

from pipeline.config import ROOT

ORDER_SLACK_S = 0.02         # a box whole this little after its click (under a frame) still reads as before it
PRESS_NEAR_PX = 12           # a press this close outside a box (frame px) is on it (07-A's Map: on the padded edge)
SMALL_PX = 64                # an element no longer than this (frame px) is a small click target: boxed where clicked
WINDOW_SHARE = 0.4           # an element over this share of the frame is the window or the canvas: no element
FRAG_SHARE = 0.6             # a box from the click framing under this share of its element frames a fragment of it
REGION_RATIO = 20            # a box over this many times the pressed element's area frames a region round it
CROSS_IN_PX = 1              # an edge this far inside a named term's OCR box runs through its glyphs (OCR's box holds
                             # a px or two of slack: 06-A's live box on "Entire View", 2 px under it, clears the text)
CROSS_MIN_PX = 2             # the text and the box overlap at least this much both ways (a touch is not a cut)
CUT_STOP_SHARE = 0.5         # a cut term with this share of its box inside the box: a fragment of it (a stop)
NEAR_PX = 40                 # a named term this close outside an empty box: the box sits beside its target
TEXT_IN = 0.5                # a word with this share of its box inside the box is text the box holds
OCR_AFTER_S = 0.1            # the frame read for a box: its draw end plus this (as the box is whole on screen)


def finding(check, rule, t, what, **more):
    from pipeline.edit.checks import finding as f
    return f(check, rule, t, what, **more)


def _box(ly):
    a, c = ly["from"], ly["to"]
    return (min(a["x"], c["x"]), min(a["y"], c["y"]), max(a["x"], c["x"]), max(a["y"], c["y"]))


def _area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _inter(a, b):
    return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def _near(p, b, d):
    return b[0] - d <= p[0] <= b[2] + d and b[1] - d <= p[1] <= b[3] + d


def _r(b):
    return [round(v) for v in b]


def boxes(plan):
    """The drawn boxes: rect marks of style draw, each (layer, box in frame px)."""
    return [(ly, _box(ly)) for ly in (plan.get("marks") or {}).get("layers") or []
            if ly.get("kind") == "rect" and ly.get("style", "draw") == "draw"]


def clicks_by_step(plan):
    out = {}
    for c in (plan.get("cursor") or {}).get("clicks") or []:
        if c.get("at"):
            out.setdefault(c["step"], []).append(c)
    return out


def press_elements(run, W, H):
    """{step: [element box (frame px, clipped to the frame)]}: the element under each press, from the run log's
    cursor_arrive and action events (target_css_box through the calibration's geometry, as checks.logged_elements).
    A drag's action event carries its press-to-drop strip, not the element: left out (its cursor_arrive has it)."""
    try:
        cal = json.loads((Path(run) / "calibration.json").read_text(encoding="utf-8"))
        g = cal["geometry_measured"]
        ox, oy, k = g["viewport_origin_px"]["x"], g["viewport_origin_px"]["y"], g["px_per_css"]
        lines = (Path(run) / "runlog.jsonl").read_text(encoding="utf-8").splitlines()
    except (OSError, KeyError, ValueError, TypeError):
        return {}
    out = {}
    for line in lines:
        e = json.loads(line) if line.strip() else {}
        b = e.get("target_css_box") if e.get("record") == "event" else None
        if not b or e.get("phase") not in ("cursor_arrive", "action") or (e.get("detail") or {}).get("gesture"):
            continue
        if e.get("phase") == "action" and (e.get("detail") or {}).get("drag_to_css"):
            continue
        box = (max(0.0, ox + b["x"] * k), max(0.0, oy + b["y"] * k), min(float(W), ox + (b["x"] + b["width"]) * k),
               min(float(H), oy + (b["y"] + b["height"]) * k))
        if box[2] > box[0] and box[3] > box[1]:
            lst = out.setdefault(e.get("step_id"), [])
            if box not in lst:
                lst.append(box)
    return out


def element_at(elems, p):
    """The smallest logged element holding the press point p, or None."""
    hold = [e for e in elems or [] if _near(p, e, 2)]
    return min(hold, key=_area) if hold else None


def _window(e, W, H):
    return e is not None and _area(e) > WINDOW_SHARE * W * H


def on_target(c, b, elems, W, H):
    """Is box b on click c's target? The press inside b, or within PRESS_NEAR_PX of it with b on the pressed element
    (half the smaller of the two overlapping); not when b is over REGION_RATIO times the element (a region round it).
    An element the size of the window is no element (a point on the canvas)."""
    p = (c["at"]["x"], c["at"]["y"])
    if not _near(p, b, PRESS_NEAR_PX):
        return False
    e = element_at(elems, p)
    if e is None or _window(e, W, H):
        return True
    if _area(b) > REGION_RATIO * max(1.0, _area(e)):
        return False
    return _near(p, b, 0) or _inter(b, e) >= 0.5 * min(_area(b), _area(e))


def steps_of(plan, run=None):
    """{step id: step} from the exercise's step list (the run log's first line names the exercise, the plan its steps
    file), {} where it can't be read."""
    try:
        rid = Path(run).name if run else plan["run_id"]
        head = json.loads((ROOT / "runs" / rid / "runlog.jsonl").open(encoding="utf-8").readline())
        doc = json.loads((ROOT / "exercises" / head["exercise"] / plan.get("steps_file", "steps_full.json"))
                         .read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError, TypeError):
        return {}
    return {s["id"]: s for s in doc.get("steps") or []}


def _is_drag(step, c):
    return bool(c.get("drag")) or ((step or {}).get("action") or {}).get("type") == "drag"


# ------------------------------------------------------------------------------------------------- box_order
def check_order(plan, by_id=None, elems=None):
    """R567, R49: every box on its step's click target whole before that click (a drag's press). elems: {step:
    [element box]} (press_elements), {} for none."""
    by_id, elems = by_id or {}, elems or {}
    W, H = plan["width"], plan["height"]
    cl = clicks_by_step(plan)
    out = []
    for ly, b in boxes(plan):
        on = sorted((c for c in cl.get(ly["step"], []) if on_target(c, b, elems.get(ly["step"]), W, H)),
                    key=lambda c: c["t"])
        if not on:
            continue
        c = on[0]
        late = ly["draw1"] - c["t"]
        if late <= ORDER_SLACK_S or any(o["t"] >= ly["draw1"] - ORDER_SLACK_S for o in on[1:]):
            continue                                  # whole before it (or before a later click on it: that one's)
        drag = _is_drag(by_id.get(ly["step"]), c)
        verb = "drag's press" if drag else "click"
        fix = (f"the press at ({c['at']['x']:.0f}, {c['at']['y']:.0f}) is outside the step's own box (inside only "
               "its drawn pad), so the planner didn't take the box for the drag source's mark and marks.lay_out "
               "waited for the drop: widen the step's fixed box to hold the press point and the whole name (the "
               "planner then draws it in the lead-in and releases it at the press), or press inside it"
               if drag and ly.get("added") and not ly.get("on_click") else
               "draw it in the lead-in as the click target's mark (on_click: name it before the click, or move the "
               "click after its name)")
        out.append(finding("box_order", "R567", ly["draw0"],
                           f"the box of {ly['step']} on its {'drag source' if drag else 'click target'} is whole "
                           f"{late:.2f}s after the {verb} ({c['t']:.2f}s; drawn {ly['draw0']:.2f} to "
                           f"{ly['draw1']:.2f}s): draw, then click or drag (R567, R49). Fix: {fix}",
                           step=ly["step"], stop=True, box=_r(b), press_t=round(c["t"], 3), late_s=round(late, 3),
                           drag=drag))
    return out


# ------------------------------------------------------------------------------------------------- box_cover
def ocr_words(run, plan, times, cache=None):
    """{edit t: OCR words [(text, x, y, w, h)] in recording px} at each edit time, from named_area's cache."""
    from pipeline.edit import named_area as na
    cache = cache or na.OcrCache(run, na.cache_dir(run))
    src = {t: na.src_at(plan["segments"], t) for t in times}
    got = cache.words(list(src.values()))
    return {t: got[na.OcrCache.key(s)] for t, s in src.items()}


def named_terms(plan, by_id):
    """{step: [term]}: what each step's line names (named_area.line_jobs), plus the step's marks' target.match."""
    from pipeline.edit import named_area as na
    out = {}
    for j in na.line_jobs(plan.get("narration") or [], by_id):
        if j["kind"] != "region" and j["term"] not in out.setdefault(j["step"], []):
            out[j["step"]].append(j["term"])
    for sid, st in by_id.items():
        for m in st.get("marks") or []:
            mt = (m.get("target") or {}).get("match")
            if mt and mt not in out.setdefault(sid, []):
                out[sid].append(mt)
    return out


def cut_edges(b, t, cross=CROSS_IN_PX, overlap=CROSS_MIN_PX):
    """The edges of box b whose line runs through the text box t (at least `cross` inside it): [side], [] when the text
    is clear of every edge or the two only touch."""
    if min(b[2], t[2]) - max(b[0], t[0]) < overlap or min(b[3], t[3]) - max(b[1], t[1]) < overlap:
        return []
    out = []
    for side, e, lo, hi, a0, a1 in (("left", b[0], t[0], t[2], t[1], t[3]), ("right", b[2], t[0], t[2], t[1], t[3]),
                                    ("top", b[1], t[1], t[3], t[0], t[2]), ("bottom", b[3], t[1], t[3], t[0], t[2])):
        span = (b[1], b[3]) if side in ("left", "right") else (b[0], b[2])
        if lo + cross <= e <= hi - cross and min(span[1], a1) - max(span[0], a0) >= overlap:
            out.append(side)
    return out


def held_text(b, words):
    return [w for w in words if w[3] > 0 and w[4] > 0
            and _inter(b, (w[1], w[2], w[1] + w[3], w[2] + w[4])) >= TEXT_IN * w[3] * w[4]]


def _gap(b, t):
    dx = max(b[0] - t[2], t[0] - b[2], 0.0)
    dy = max(b[1] - t[3], t[1] - b[3], 0.0)
    return (dx * dx + dy * dy) ** 0.5


def judge(ly, b, entry, clicks, elems, terms, words, W, H):
    """box_cover on one box: [(rule, stop, what, more)]. entry: its step mark (checks.mark_entries) or None; clicks:
    its step's clicks; elems: its step's logged elements; terms: what its line names; words: OCR at its draw end."""
    from pipeline.edit import checks as ck
    out = []
    on = [c for c in clicks if on_target(c, b, elems, W, H)]
    from_click = bool(ly.get("press_point")) or ((entry or {}).get("target") or {}).get("of") == "action"
    # fragment: a box made from the click against the element the click lands on
    if from_click and on:
        e = element_at(elems, (on[0]["at"]["x"], on[0]["at"]["y"]))
        if e is not None:
            ev = (max(0.0, e[0]), max(0.0, e[1]), min(float(W), e[2]), min(float(H), e[3]))
            big = max(ev[2] - ev[0], ev[3] - ev[1]) > SMALL_PX
            window = _area(ev) > WINDOW_SHARE * W * H
            share = _inter(b, ev) / max(1.0, _area(ev))
            inside = [w for w in words if _inter(ev, (w[1], w[2], w[1] + w[3], w[2] + w[4])) >= 0.8 * w[3] * w[4]]
            whole_words = bool(inside) and len(held_text(b, inside)) == len(inside)
            if big and not window and share < FRAG_SHARE and not whole_words:
                want = ev
                if inside and (ev[3] - ev[1]) <= 3 * max(w[4] for w in inside):    # a title or a text line: its words
                    want = (min(w[1] for w in inside), min(w[2] for w in inside),
                            max(w[1] + w[3] for w in inside), max(w[2] + w[4] for w in inside))
                what = ("a square on the press point" if ly.get("press_point") else "a box from the click")
                out.append(("R567", True, f"{what} ({int(b[2] - b[0])}x{int(b[3] - b[1])}) frames {share:.0%} of the "
                            f"element the click lands on, {_r(ev)} ({int(ev[2] - ev[0])}x{int(ev[3] - ev[1])}): a "
                            f"fragment, not the visible whole; box {_r(want)}" + (" (its words)" if want != ev else ""),
                            {"element": _r(ev), "share": round(share, 3), "want": _r(want), "kind": "fragment"}))
    # cut: the box's line runs through a named term's text
    for term in terms:
        for t in ck.find_on_screen(term, words):
            sides = cut_edges(b, t)
            if not sides:
                continue
            ins = _inter(b, t) / max(1.0, _area(t))
            stop = ins >= CUT_STOP_SHARE
            edges = f"its {' and '.join(sides)} edge{'s' if len(sides) > 1 else ''} run{'' if len(sides) > 1 else 's'}"
            out.append(("R567" if stop else "R567 listed", stop,
                        f"{edges} through \"{term}\" {_r(t)}, {ins:.0%} of it inside: "
                        + (f"box the whole text, its line clear of it (R567, R522); box "
                           f"{_r((t[0] - 6, t[1] - 6, t[2] + 6, t[3] + 6))}" if stop else
                           "its line crosses a named word beside what it frames (R522): move the edge clear of it"),
                        {"term": term, "text_box": _r(t), "sides": sides, "inside": round(ins, 2),
                         "kind": "cut" if stop else "crosses"}))
    # beside: an empty box (not on a click) next to a named term
    if not on and not held_text(b, words) and not any(o[3]["kind"] in ("fragment", "cut", "crosses") for o in out):
        near = [(round(_gap(b, t)), term, t) for term in terms for t in ck.find_on_screen(term, words)
                if _inter(b, t) == 0 and _gap(b, t) <= NEAR_PX]
        if near:
            d, term, t = min(near)
            out.append(("R567 listed", False, f"the box holds no text and \"{term}\" sits {d} px outside it {_r(t)}: "
                        "on empty space beside its target? (look at the frame)",
                        {"term": term, "text_box": _r(t), "kind": "beside"}))
    return out


def check_cover(run, plan, by_id=None, words_at=None, elems=None, terms=None):
    """R567, R522: each box frames the whole of what it names, its line clear of the text (judge). words_at: {edit t:
    OCR words} in place of the OCR (tests); elems: {step: [element box]} in place of the run log; terms: {step:
    [term]} in place of what the lines name."""
    from pipeline.edit import checks as ck
    by_id = by_id or {}
    W, H = plan["width"], plan["height"]
    bx = boxes(plan)
    if not bx:
        return []
    layers = (plan.get("marks") or {}).get("layers") or []
    entries = dict(zip(map(id, layers), ck.mark_entries(plan, by_id))) if by_id else {}
    times = {id(ly): round(min(ly["draw1"] + OCR_AFTER_S, ly.get("fade0", ly["draw1"] + 1)), 2) for ly, _ in bx}
    if words_at is None:
        try:
            words_at = ocr_words(run, plan, sorted(set(times.values())))
        except Exception as e:                        # no recording, or OCR unavailable: a stop, so the round can't
            return [finding("box_cover", "R567 not run", None, f"R567 box_cover not run: {type(e).__name__}: "
                            f"{str(e)[-200:]}", stop=True)]   # pass unmeasured (Fable 2026-11-14 S8)
    elems = press_elements(run, W, H) if elems is None else elems
    terms = named_terms(plan, by_id) if terms is None else terms
    cl = clicks_by_step(plan)
    out = []
    for ly, b in bx:
        for rule, stop, what, more in judge(ly, b, entries.get(id(ly)), cl.get(ly["step"], []),
                                            elems.get(ly["step"], []), terms.get(ly["step"], []),
                                            words_at.get(times[id(ly)]) or [], W, H):
            out.append(finding("box_cover", rule, ly["draw0"], f"the box of {ly['step']} {_r(b)}: {what}",
                               step=ly["step"], stop=stop, box=_r(b), **more))
    return out


def check(run_dir, plan, out_dir=None, by_id=None):
    """R567's findings (box_order, box_cover) on plan time, each with stop True/False. plan: the plan or its path;
    out_dir: r567.json written there."""
    run_dir = Path(run_dir)
    if not isinstance(plan, dict):
        plan = json.loads(Path(plan).read_text(encoding="utf-8"))
    by_id = steps_of(plan, run_dir) if by_id is None else by_id
    elems = press_elements(run_dir, plan["width"], plan["height"])
    out = check_order(plan, by_id, elems) + check_cover(run_dir, plan, by_id, elems=elems)
    out.sort(key=lambda f: (f["t"] is None, f["t"] or 0))
    if out_dir:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        (Path(out_dir) / "r567.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    opt = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    if not args:
        print(__doc__.split("\n\n")[1])
        return 2
    run = Path(args[0])
    run = run if run.is_absolute() else ROOT / run
    plan_p = Path(opt["plan"]) if opt.get("plan") else run / "edit_plan.json"
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    off = float(opt["offset"]) if opt.get("offset") else None
    fps = plan.get("fps") or 30
    got = check(run, plan)
    for f in got:
        t = f["t"]
        when = "-" if t is None else f"plan {t:8.2f}s" + (f"  final {int((t + off) // 60)}:{(t + off) % 60:04.1f} "
                                                          f"f{round((t + off) * fps)}" if off is not None else "")
        print(f"{'STOP' if f.get('stop') else 'list'}  {f['check']:9} {when}  {f['what']}")
    stops = sum(1 for f in got if f.get("stop"))
    print(f"{len(got)} findings, {stops} stops ({plan_p})")
    if opt.get("json"):
        Path(opt["json"]).write_text(json.dumps(got, indent=1), encoding="utf-8")
    return 1 if stops else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
