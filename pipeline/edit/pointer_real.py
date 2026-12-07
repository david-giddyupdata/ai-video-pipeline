"""X4 on a Tableau Desktop take (David 2026-11-07 on Box Plot's 02:14 to 02:20, "do we have a mouse in two places
here?"): the drawn pointer agrees with the take's real mouse whenever it shows. The real mouse is hidden in the
recording, but Tableau's own hover marks (an axis handle, a lit menu item) show where it is, so a drawn pointer
elsewhere reads as a second mouse. X4's image check looks for a second pointer picture and can't see hover marks.

The real mouse: the take's cursor_track.json (recording time; the desktop runner moves it with SendInput along exactly
these eased paths, pipeline.driver.runner.move_mouse). The drawn pointer: the plan's cursor moves (edit time), as
remotion/src/track.ts cursorAt draws them (the first move in list order whose span holds t, eased; else where the last
one left it). Each edit time is mapped to the recording time its frame shows (a clip's src_in plus the elapsed time
times its speed; a hold's frozen src_t: its hover marks are frozen with it). Where the pointer is hidden (R47) or
before its first move, nothing is compared.

The drawn pointer leaves the real mouse by design wherever the edit draws a mark (R49, R128: the pointer draws an
added box or arrow on its own path, often on a freeze), and that shows nothing while the real mouse rests on nothing
that lights. So a parting is reported only when Tableau can show the real mouse:
  - "moving": the real mouse moves in the footage (or stopped under FRESH_S before), over TOL_PX from the drawn
    pointer, and not on its way to where the drawn pointer is going (the next move after a drawn mark sets off from
    the mark and meets the real mouse at the target: converging, not reported). Things light and go dark under it.
  - "menu": a menu is open (from a click to the next click on a MenuItem target, recording time) and the drawn
    pointer is over TOL_PX from the real mouse: the item under the real mouse is lit.

Why they parted in Box Plot round 2 (layers_r4, MP4 spans_r4, nest at 34.1 s): the planner draws "added" marks on its
own path (p2.01's axis box from fixed px, p2.02's box on Edit Axis): the drawn pointer traces them while the footage's
real mouse does what the take did. p2.01's own move (98.61 to 102.07 s, the take's live approach-draw-return folded
into one straight move) overlaps its added approach and rect, so from 99.58 s the drawn pointer glides to the axis
handle and never draws the rect, while the real mouse swept the axis to its right end and back (02:13.7 to 02:16.2);
p2.02's added approach and rect take the drawn pointer to Edit Axis 0.5 s before the real mouse leaves the menu's
last item, Show Header (02:19.5 to 02:20.8). The planner warned of the first ("its added rect ... comes after p2.01's
move ..., not its own approach"). No cut, speed-up or correction layer is involved.

    python -m pipeline.edit.pointer_real runs/<run_id> [--plan=<edit_plan.json>] [--offset=<s>]   # spans, worst first
"""
import json
import math
import sys
from pathlib import Path
from pipeline.edit import marks as mk

TOL_PX = 40.0        # recording px: a drawn pointer this far from the real mouse is on something else (a menu item is
                     # 22 to 26 px tall at Tableau's 125%; an axis handle 20 px). Tuned on the nine Tableau videos of
                     # 2026-11-09: where the plan keeps the take's path the two agree within 1 px
MIN_S = 0.5          # a parting shorter than this is not reported (a hover mark lit for under half a second, beside a
                     # pointer moving elsewhere, doesn't read as a second mouse; Box Plot's were 0.8 to 4.2 s)
STEP_S = 1 / 30      # sampled every frame
REST_S = 1.5         # "arrived": the real mouse arrived this recently (its hover mark lit where it stopped)
MENU_PAD_X = 12      # "menu": the next item's box widened by this either side (the menu's own column) ...
MENU_REACH_Y = 450   # ... and this up and down (a menu's other items): the real mouse there lights an item
DESKTOP = "tableau-desktop"


def _ease(u):
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def cursor_at(moves, t):
    """remotion/src/track.ts cursorAt: the first move (list order) whose [t0, t1) holds t, eased; before a move
    starts, where the one before left it. None before the first move."""
    if not moves or t < moves[0]["t0"]:
        return None
    rest = moves[0]["from"]
    for m in moves:
        if t < m["t0"]:
            return rest["x"], rest["y"]
        if t < m["t1"]:
            e = _ease((t - m["t0"]) / max(1e-9, m["t1"] - m["t0"]))
            return m["from"]["x"] + (m["to"]["x"] - m["from"]["x"]) * e, m["from"]["y"] + (m["to"]["y"] - m["from"]["y"]) * e
        rest = m["to"]
    return rest["x"], rest["y"]


def src_time(segments, t):
    """The recording time the edit's frame at t shows, or None (no footage)."""
    for s in segments:
        if s["t"] <= t < s["t"] + s["dur"]:
            if s["type"] == "clip":
                return s["src_in"] + (t - s["t"]) * s.get("speed", 1.0)
            if s["type"] == "hold":
                return s["src_t"]
            return None
    return None


def is_desktop(run):
    """A Tableau Desktop take: its run log's header names the channel."""
    p = Path(run) / "runlog.jsonl"
    if not p.exists():
        return False
    with p.open(encoding="utf-8") as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("record") == "header":
                return (d.get("browser") or {}).get("channel") == DESKTOP
    return False


def _hidden(spans, t):
    return any(a <= t < b for a, b in spans or [])


def _active(moves, t):
    """The move cursor_at draws at t (the first in list order whose span holds it), else None."""
    for m in moves:
        if m["t0"] <= t < m["t1"]:
            return m
        if t < m["t0"]:
            return None
    return None


def _target(moves, t):
    """Where the drawn pointer is going at t: its active move's end, else where it rests."""
    m = _active(moves, t)
    if m is not None:
        return m["to"]["x"], m["to"]["y"]
    p = cursor_at(moves, t)
    return p


def _steps_and_boxes(run):
    """(steps by id, {step: its logged target box (x0, y0, x1, y1), recording px}) of the take."""
    run = Path(run)
    boxes, hdr = {}, None
    with (run / "runlog.jsonl").open(encoding="utf-8") as f:
        for x in f:
            try:
                d = json.loads(x)
            except ValueError:
                continue
            if d.get("record") == "header":
                hdr = d
            b = d.get("target_css_box")
            if b and d.get("step_id") and d.get("phase") in ("cursor_move_start", "action"):
                boxes.setdefault(d["step_id"], (b["x"], b["y"], b["x"] + b["width"], b["y"] + b["height"]))
    try:
        from pipeline.config import EXERCISES
        doc = json.loads((EXERCISES / hdr["exercise"] / "steps_full.json").read_text(encoding="utf-8"))
        steps = {s["id"]: s for s in doc.get("steps") or []}
    except Exception:                                     # noqa: BLE001 (no steps file: no menus known)
        steps = {}
    return steps, boxes


def _locator(step):
    return str((((step or {}).get("action") or {}).get("target") or {}).get("locator", ""))


PARK_LOCATORS = ("m_statusBarStatsPaneLabel",)          # where an exercise's park hovers (make_steps.py's PARK)


def park_steps(steps):
    """The steps that park the real mouse: a silent hover (no line) on the exercise's park (the status bar's blank
    part, where the take's hover lights nothing). The real mouse resting there is no second pointer (2026-11-09, v04c:
    04-C p2.09c and p2.13, (177, 1068) on raw.mp4's crops). A silent hover anywhere else is no park: on the viz or a
    menu the real mouse lights something (Fable 5.2's second review, 2: 03-D p2.12b on the VisualWidget)."""
    return {sid for sid, st in (steps or {}).items()
            if ((st.get("action") or {}).get("type") == "hover") and not ((st.get("narration") or {}).get("text"))
            and any(k in _locator(st) for k in PARK_LOCATORS)}


def menu_spans(run, real_clicks):
    """[(a, b, box)] while a menu is open, recording s: from a click that opens one (a right-click, or a click on a
    MenuItem: a menu bar's or a submenu's) to the next click, when that one's step clicks a MenuItem. box: the region
    where the real mouse is over the menu (the next item's logged box widened by MENU_PAD_X and MENU_REACH_Y), so the
    item under it is lit."""
    steps, boxes = _steps_and_boxes(run)
    item = lambda sid: "MenuItem" in _locator(steps.get(sid))
    opener = lambda sid: item(sid) or ((steps.get(sid) or {}).get("action") or {}).get("button") == "right"
    cs = sorted(real_clicks, key=lambda c: c["t"])
    out = []
    for a, b in zip(cs, cs[1:]):
        if opener(a["step"]) and item(b["step"]) and b["step"] in boxes:
            x0, y0, x1, y1 = boxes[b["step"]]
            out.append((a["t"], b["t"], (x0 - MENU_PAD_X, y0 - MENU_REACH_Y, x1 + MENU_PAD_X, y1 + MENU_REACH_Y)))
    return out


def mark_boxes(drawn, pad=TOL_PX):
    """{step: [box]}: the boxes the drawn pointer draws (each rect gesture's corners, an arrow's ends), padded. The real
    mouse inside one rests on what the mark frames: its lit hover mark is inside the box being drawn, not a second
    mouse."""
    out = {}
    for m in drawn:
        if m.get("gesture") in ("rect", "arrow"):
            xs, ys = (m["from"]["x"], m["to"]["x"]), (m["from"]["y"], m["to"]["y"])
            out.setdefault(m["step"], []).append((min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad))
    return out


def _inside(q, boxes):
    return any(b[0] <= q[0] <= b[2] and b[1] <= q[1] <= b[3] for b in boxes)


def jumps(plan, tol=TOL_PX):
    """The drawn pointer's teleports: [(edit s, px)] at a move's start or end where cursorAt's point changes by over tol
    px in 2 ms: moves that overlap in list order (past the first, it rests at a later-listed move's end) or a move that
    starts away from where the last one left it."""
    ms = (plan.get("cursor") or {}).get("moves") or []
    out = {}
    for t in sorted({m[k] for m in ms for k in ("t0", "t1")}):
        a, b = cursor_at(ms, t - 1e-3), cursor_at(ms, t + 1e-3)
        if a is not None and b is not None and math.dist(a, b) > tol:
            out[round(t, 3)] = round(math.dist(a, b))
    return sorted(out.items())


def shown_jumps(plan):
    """P14's teleports that checks.check_pointer_pace can't see: [(edit s, screen px, before, after)] where cursorAt's
    point changes in one frame because moves overlap in list order (Box Plot's 799 px at 02:16.2), at least
    plan.POINTER_SEEN_PX on screen at the camera's zoom, with either end inside its frame. A gap between two moves in a
    row is the pace check's (it measures the same way)."""
    from pipeline.edit import plan as pl
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    ms = (plan.get("cursor") or {}).get("moves") or []
    gaps = {round(b["t0"], 3): math.dist((a["to"]["x"], a["to"]["y"]), (b["from"]["x"], b["from"]["y"]))
            for a, b in zip(ms, ms[1:])}
    out = []
    for t, _ in jumps(plan, tol=1.0):
        p, q = cursor_at(ms, t - 1e-3), cursor_at(ms, t + 1e-3)
        d = math.dist(p, q)
        if abs(gaps.get(round(t, 3), -99.0) - d) < 1.0:
            continue
        s, fr = pl._frame_at(keys, t, W, H)
        if d * s >= pl.POINTER_SEEN_PX and (pl._in_box(p, fr) or pl._in_box(q, fr)):
            out.append((t, round(d * s), tuple(round(v) for v in p), tuple(round(v) for v in q)))
    return out


def partings(run, plan, tol=TOL_PX, min_s=MIN_S):
    """[{t0, t1 (edit s), max_px, at (edit s of the worst), drawn, real (px there), src (recording s), step, kinds}]
    where the drawn pointer is over tol px from the real mouse for min_s or longer and Tableau can show the real one,
    worst first. kinds: "arrived" (the real mouse has arrived within REST_S and rests where the drawn pointer isn't
    going, and not inside a box the drawn pointer draws for that step: mark_boxes), "menu" (the real mouse is over an
    open menu: its item is lit), "jump" (the drawn pointer teleported into the parting); only while the real mouse is
    inside the camera's frame. [] for a take that isn't on the desktop, or without its cursor track."""
    run = Path(run)
    tp = run / "cursor_track.json"
    if not is_desktop(run) or not tp.exists():
        return []
    track = json.loads(tp.read_text(encoding="utf-8"))
    real = track["moves"]
    cur = plan.get("cursor") or {}
    drawn, hidden = cur.get("moves") or [], cur.get("hidden") or []
    if not drawn or not real:
        return []
    from pipeline.edit import plan as pl
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    menus = menu_spans(run, track.get("clicks") or [])
    parks = park_steps(_steps_and_boxes(run)[0])
    tele = jumps(plan, tol)
    framed = mark_boxes(drawn)
    end = plan.get("duration_s") or max(s["t"] + s["dur"] for s in plan["segments"])
    out, run_ = [], None
    for i in range(int(end / STEP_S) + 1):
        t = i * STEP_S
        src = src_time(plan["segments"], t)
        p = None if src is None or _hidden(hidden, t) else cursor_at(drawn, t)
        q = cursor_at(real, src) if p is not None else None
        d = math.dist(p, q) if p is not None and q is not None else 0.0
        kinds = set()
        if d > tol and pl._in_box(q, pl._frame_at(keys, t, W, H)[1]):   # what Tableau lights there is on screen
            if any(a <= src < b and bx[0] <= q[0] <= bx[2] and bx[1] <= q[1] <= bx[3] for a, b, bx in menus):
                kinds.add("menu")
            last = max((m for m in real if m["t1"] <= src), key=lambda m: m["t1"], default=None)
            moving = any(m["t0"] <= src < m["t1"] for m in real)
            if last is not None and not moving and src - last["t1"] <= REST_S and last.get("step") not in parks:
                g, am = _target(drawn, t), _active(drawn, t)
                near = [b for st in {last["step"], (am or {}).get("step")} for b in framed.get(st, [])]
                if (g is None or math.dist(g, (last["to"]["x"], last["to"]["y"])) > tol) and not _inside(q, near):
                    kinds.add("arrived")
        if kinds:
            if run_ is None:
                run_ = {"t0": t, "t1": t, "max_px": d, "at": t, "drawn": p, "real": q, "src": src, "kinds": set()}
            run_["t1"] = t + STEP_S
            run_["kinds"] |= kinds
            if d > run_["max_px"]:
                run_.update(max_px=d, at=t, drawn=p, real=q, src=src)
        elif run_ is not None:
            out.append(run_)
            run_ = None
    if run_ is not None:
        out.append(run_)
    out = [r for r in out if r["t1"] - r["t0"] >= min_s - 1e-9]
    for r in out:
        if any(r["t0"] - 0.5 <= jt <= r["t1"] for jt, _ in tele):
            r["kinds"].add("jump")
        st = [m["step"] for m in drawn if m["t0"] <= r["at"] + 1e-6] or [None]
        r["step"] = st[-1]
        r["kinds"] = sorted(r["kinds"])
        r.update(max_px=round(r["max_px"]), drawn=tuple(round(v) for v in r["drawn"]),
                 real=tuple(round(v) for v in r["real"]), t0=round(r["t0"], 2), t1=round(r["t1"], 2),
                 at=round(r["at"], 2), src=round(r["src"], 2))
    return sorted(out, key=lambda r: -r["max_px"] * (r["t1"] - r["t0"]))


PARK_AFTER_S = 1.6     # B8 (R625, P20): the drawn pointer stays where it clicked or drew this long, then parks: past the
                       # click's ring (0.65 s) and past REST_S, so on a desktop take the real mouse's hover has settled
                       # before the drawn one leaves it (partings' "arrived"); under the check's 2 s rest (REST_MIN_S)
PARK_MOVE_S = 0.4      # the park's own move, as long as a short retreat (plan.POINTER_RETREAT_MIN_S's order)
PARK_LEAD_S = 0.25     # a hidden park ends this long before the next move, as plan.py keeps the pointer shown 0.25 s
                       # before a drawn mark's approach (R47's gesture trim), so it fades in before it sets off
PARK_HIDE_MIN_S = 0.5  # a hidden park this long at least (plan.py drops a hidden sliver under 0.5 s: it only blinks)
PARK_MIN_S = 2.0       # a rest shorter than this is left alone: checks_b625.REST_MIN_S, the check's shortest
PARK_WAIT_MIN_S = 1.0  # in a rest too short for PARK_AFTER_S, the pointer still stays this long (past the ring) first


def _step_rests(moves, sid, line, end):
    """The rests a step's `pointer_park` applies to: [(index of the move it rests after, rest start, rest end)]. A
    step with moves of its own: the rest after each of them; a step without (a line that only reads the screen): the
    rest its line starts in, from the line's start."""
    own = [i for i, m in enumerate(moves) if m["step"] == sid]
    if not own and line:
        own = [i for i, m in enumerate(moves) if m["t1"] <= line["start"] + 1e-6
               and (i + 1 == len(moves) or moves[i + 1]["t0"] > line["start"])]
    out = []
    for i in own:
        a = moves[i]["t1"]
        b = moves[i + 1]["t0"] if i + 1 < len(moves) else end
        if not any(m["step"] == sid for m in moves) and line:
            a = max(a, line["start"] - PARK_AFTER_S)
        out.append((i, a, b))
    return out


PARK_CLICK_EDGE_S = 0.15  # a click this close to a rest's end (or just past it) is the next move's press: the pointer
                         # must be on it, so the rest is left alone (R108 review B2b, must 1)


def _last_click(clicks, a, b):
    """The last click in a rest [a, b] (or up to PARK_CLICK_EDGE_S past its end), or None. Every click in a rest is on
    the point the pointer rests on, so a park must wait for it and its ring."""
    ins = [c for c in clicks or [] if a - 1e-6 <= c["t"] <= b + PARK_CLICK_EDGE_S]
    return max(ins, key=lambda c: c["t"]) if ins else None


def park_moves(moves, hidden, steps_by, narration, end=None, clicks=None):
    """B8 (R625, P20): a step's `pointer_park` takes the drawn pointer off the label it rests on. "hide": hidden from
    PARK_AFTER_S into each of the step's rests (_step_rests) to PARK_LEAD_S before the next move (R47's fade at each
    edge); [x, y] (recording px, as pointer_at): a "park" move there over PARK_MOVE_S from PARK_AFTER_S into the rest,
    and the next move sets off from it. A rest too short for that parks sooner (PARK_WAIT_MIN_S at least); one under
    PARK_MIN_S, or too short even so, is left (with a note). clicks (edit time, plan.py's): a click inside the rest
    (a click is not always at its move's end) moves the rest's start to it, so the park waits for it and its ring
    (marks.ring_s); a rest that ends on a click or a press (the next move is the carry) is left alone (R108 review
    B2b, must 1: parked before the click, the ring showed with no pointer on it). moves (sorted by t0) and hidden
    change in place; end: the plan's end (the last rest's). Returns notes in edit time. Called by plan.py before
    pace_moves (which re-joins each move to the one before), so a park needs nothing else; a step without the field
    changes nothing."""
    notes = []
    lines = {n["step"]: n for n in narration or []}
    end = end if end is not None else max([m["t1"] for m in moves] + [0.0]) + 3600
    for sid, st in (steps_by or {}).items():
        park = st.get("pointer_park")
        if park is None:
            continue
        for i, a, b in sorted(_step_rests(moves, sid, lines.get(sid), end), reverse=True):   # last first: an
            need = PARK_LEAD_S + PARK_HIDE_MIN_S if park == "hide" else PARK_MOVE_S + 0.2      # insert shifts none
            c = _last_click(clicks, a, b)
            if c is not None and c["t"] >= b - PARK_CLICK_EDGE_S:
                notes.append(f"{sid}: its pointer_park left the rest {a:.2f} to {b:.2f}s alone (it ends on a click "
                             f"or a press at {c['t']:.2f}s; B8)")
                continue
            if c is not None and c["t"] > a:              # the rest starts again at a click inside it
                a = c["t"]
            ring = mk.ring_s(c) if c is not None else 0.0
            wait = min(PARK_AFTER_S, (b - a) - need)      # a short rest parks sooner, so what's left is under 2 s
            if b - a < PARK_MIN_S or wait < max(PARK_WAIT_MIN_S, ring):
                if b - a >= PARK_WAIT_MIN_S:
                    notes.append(f"{sid}: its pointer_park left the rest {a:.2f} to {b:.2f}s alone (too short to "
                                 "park; B8)")
                continue
            t0 = round(a + wait, 4)
            if park == "hide":
                h1 = round(b - PARK_LEAD_S, 4) if b < end else round(b, 4)
                hidden.append([t0, h1])
                hidden.sort()
                notes.append(f"{sid}: the drawn pointer is hidden {t0:.2f} to {h1:.2f}s, off what the line reads (B8, "
                             "R625)")
                continue
            m = moves[i]
            pt = {"x": float(park[0]), "y": float(park[1])}
            mv = {"step": sid, "t0": t0, "t1": round(t0 + PARK_MOVE_S, 4), "from": dict(m["to"]), "to": pt,
                  "gesture": "park"}
            k = next((j for j, x in enumerate(moves) if x["t0"] > t0), len(moves))
            moves.insert(k, mv)
            if k + 1 < len(moves):
                moves[k + 1]["from"] = dict(pt)
            notes.append(f"{sid}: the drawn pointer parks at ({pt['x']:.0f}, {pt['y']:.0f}) from {t0:.2f}s, off the "
                         "label it rested on (B8, R625)")
    return notes


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=", 1)[0][2:]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    r = Path(args[0])
    plan = json.loads(Path(opt.get("plan", r / "edit_plan.json")).read_text(encoding="utf-8"))
    off = float(opt.get("offset", 0))
    ps = partings(r, plan)
    print(f"{len(ps)} parting(s) over {TOL_PX:.0f} px for {MIN_S} s or more" + ("" if is_desktop(r) else
                                                                                   " (not a desktop take)"))
    for p in ps:
        print(f"  {p['t0'] + off:7.2f} to {p['t1'] + off:7.2f} s: up to {p['max_px']} px at {p['at'] + off:.2f} "
              f"(drawn {p['drawn']}, real {p['real']}, {p['step']}, {'+'.join(p['kinds'])})")
