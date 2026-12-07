"""R675 (David, 2026-12-04, "Correct" to job U5's nine questions) and the combined rulebook's checks "to build"
(job U5's proposals, job V2) as measured checks on a plan, run with the marks checks (pipeline.edit.checks.run_edit,
--only=marks or --only=<name>). Listings first (job U4's way: a check lists before it stops); a step's
`"lint": {"<rule>": "..."}` waives one with its reason.

  mark_gone    R594 with R675 (6): a highlight, which means any mark, is gone, its fade ended, by the first word of the
               next line that names something else (a line whose step marks or clicks something outside the mark's
               box; a line naming the same thing doesn't end it, nor a later line of the mark's own step: what a step
               names is known by the step, not the line). Where the mark couldn't be gone by then and still
               stay up its floor (P6, P7: marks.draw_s + marks.hold_s, 1.8 s, or a click mark's click_hold), the floor
               wins and the mark stays a moment into the next line: listed as the floor's, no fault (`floor_wins`).

  card_ring    R675 (7) (R574, R589, X9): a picture card standing in for a window the take didn't record (an overlay
               whose manifest entry's `stands_in` names the step whose click opens it; plan.stand_in_cards times it)
               comes up as the click's ring goes, about 0.9 s after the click (the ring's 0.65 s and R651's 0.25 s
               hold), measured on its first visible frame (the frame after its pop: Aside.tsx's card fades in from
               there): listed when it shows while the ring still plays, or more than CARD_LATE_S after its time (R589's
               case, a card 2 s late, still a fault); a stand-in whose step has no click is listed too. Needs the
               overlay round's layers (run_edit's `overlays`); without them it measures nothing.

  mark_again   R499 (P1): a box drawn in one line and drawn again in the next line for that line's click (released,
               then a second box on the same thing, IoU over checks_r52x.DUP_IOU): hold the first to the click instead
               (its mark's `until_click`). Boxes up at once, or twice in one step, are mark_dup's.
  box_early    R592 (P6): a box on a click's target, or on what a hover step points at (a hover that opens a submenu
               included), is whole before the pointer reaches it: the end of the pointer's last move onto the box
               from outside it, before the click (r567.box_order measures the box against the press only). A box
               the pointer draws (the take's live mark, or the edit's R128 gesture) is the pointer's own, and a move
               that draws a mark is no arrival.
  key_said     R588 with R675 (4) (W40): a key a silent step presses (a step with no line of its own), where a line
               names that key (the line playing at the press, the one before or the one after), is said within
               KEY_SAID_S of the press; a key no line names may stay silent (R550). Needs the run's log for the press
               (its logged act through the plan's segments); without it it measures nothing.
  aside_clear  R590 (G15): an aside card in the video's body (an overlay round's `aside` layer) sits above the caption
               band (the settings' caption band, plan.caption_band) and clear of the pointer (its tip on screen
               inside the card while it is up and the pointer shown). Needs the overlay round's layers.

    run(plan, by_id, want, overlays, run_dir) -> [finding]   (pipeline.edit.checks.finding dicts, rule "<R> listed"
                                                               or "<R> waived")
"""
import json
import re
from pathlib import Path

from pipeline.edit import camera as cam
from pipeline.edit import marks as mk

NAMES = ("mark_gone", "card_ring", "mark_again", "box_early", "key_said", "aside_clear")


def finding(check, rule, t, what, **more):
    from pipeline.edit.checks import finding as f
    return f(check, rule, t, what, **more)


def tc(t):
    from pipeline.edit.checks import tc as f
    return f(t)


def _box(ly):
    a, c = ly["from"], ly["to"]
    return (min(a["x"], c["x"]), min(a["y"], c["y"]), max(a["x"], c["x"]), max(a["y"], c["y"]))


def _waive(by_id, step, rule, f):
    why = ((by_id.get(step) or {}).get("lint") or {}).get(rule)
    if why:
        f.update(rule=f"{rule} waived", what=f["what"] + f" (waived by {step}'s lint: {why})")
    return f


def words(n):
    """A narration entry's display text and its words with edit times (checks_b625.line_words: the plan's parts),
    or (its text, []) where its timing isn't on this machine."""
    from pipeline.edit.checks_b625 import line_words
    try:
        return line_words(n)
    except Exception:                                # noqa: BLE001 (no timing: no words)
        return n.get("display_text") or "", []


def first_word(n):
    """The edit time of a narration entry's first word, else its start."""
    ws = words(n)[1]
    return ws[0]["start"] if ws else n["start"]


# ------------------------------------------------------------------------------------------------ mark_gone (R594)
SAME_SHARE = 0.5             # a box sharing this much of the smaller with the mark's is the same thing


def _same(b, m):
    if b[0] == b[2] and b[1] == b[3]:                # a click's point: the same thing inside the mark's box
        return m[0] <= b[0] <= m[2] and m[1] <= b[1] <= m[3]
    ix = max(0.0, min(b[2], m[2]) - max(b[0], m[0]))
    iy = max(0.0, min(b[3], m[3]) - max(b[1], m[1]))
    small = max(1.0, min((b[2] - b[0]) * (b[3] - b[1]), (m[2] - m[0]) * (m[3] - m[1])))
    return ix * iy / small >= SAME_SHARE


def _named(plan):
    """{step: [what the step names, as boxes]}: its marks' boxes and its clicks' points (recording px)."""
    out = {}
    for ly in (plan.get("marks") or {}).get("layers") or []:
        out.setdefault(ly["step"], []).append(_box(ly))
        for e in ly.get("extra") or []:              # a highlight that lights a group (P2) lights each box (each
            out[ly["step"]].append(_box(e))          # {"from", "to"}, as checks_r52x._boxes reads them)
    for c in (plan.get("cursor") or {}).get("clicks") or []:
        p = c.get("at") or {}
        if p.get("x") is not None:
            out.setdefault(c["step"], []).append((p["x"], p["y"], p["x"], p["y"]))
    return out


def check_mark_gone(plan, by_id=None):
    """R594 with R675 (6): one finding per mark still up (its fade not ended) at the first word of the next line that
    names something else. Listed; `floor_wins` where the floor kept it up (no fault)."""
    by_id = by_id or {}
    fps = plan.get("fps") or 30
    ms = (plan.get("settings") or {}).get("marks") or {}
    lines = sorted((n for n in plan.get("narration") or [] if n.get("step") is not None), key=lambda n: n["start"])
    named = _named(plan)
    out = []
    for ly in (plan.get("marks") or {}).get("layers") or []:
        if ly.get("fade1") is None or ly.get("draw0") is None:
            continue
        own = [n for n in lines if n["start"] <= ly["draw0"] + 1.0 / fps]
        if not own:
            continue
        own = own[-1]                                # the line playing as it is drawn
        m = _box(ly)
        nxt = next((n for n in lines if n["start"] > own["start"] and n["step"] != ly["step"]
                    and any(not _same(b, m) for b in named.get(n["step"]) or [])), None)
        if nxt is None:
            continue
        fw = first_word(nxt)
        if ly["fade1"] <= fw + 1.0 / fps:
            continue
        click_mark = ly.get("live") or ly.get("on_click")
        floor = (mk.click_hold(ms, ly, ms.get("click_hold_min_s", ms.get("hold_s", 1.0))) if click_mark
                 else ms.get("draw_s", 0.8) + ms.get("hold_s", 1.0))     # check_mark_timing's floor (P6, P7)
        latest = fw - (ly["fade1"] - ly["fade0"])     # the latest its fade could start and end by the word
        up = latest - (ly["draw1"] if click_mark else ly["draw0"])
        wins = up < floor - 1.0 / fps
        over = ly["fade1"] - fw
        what = (f"the {ly['kind']} mark of {ly['step']} (drawn {tc(ly['draw0'])}) is still up {over:.2f} s into "
                f"{nxt['step']}'s line, which names something else (its first word {tc(fw)}, the mark gone "
                f"{tc(ly['fade1'])}): ")
        what += (f"gone by that word it would be up {max(0.0, up):.2f} s, under its {floor:.2f} s floor; the floor "
                 "wins and the mark stays a moment into the next line (R675 (6)): no fault" if wins else
                 f"it can be gone by then and still keep its {floor:.2f} s floor: a highlight is gone, its fade "
                 "ended, by the first word of the next line that names something else (R594)")
        out.append(_waive(by_id, ly["step"], "R594", finding(
            "mark_gone", "R594 listed", fw, what, step=ly["step"], next_step=nxt["step"], over_s=round(over, 3),
            floor_wins=wins, floor_s=round(floor, 3))))
    return out


# ------------------------------------------------------------------------------------------- card_ring (R675 (7))
CARD_LATE_S = 0.25           # a stand-in card first seen this much after its time is late (R589's 2 s, a fault)


def check_card_ring(plan, overlays, by_id=None):
    """R675 (7): each overlay with `stands_in`, its first visible frame against its click's ring. Listed."""
    from pipeline.edit.plan import STAND_IN_AFTER_S, STAND_IN_DOUBLE_S, RING_S
    by_id = by_id or {}
    fps = plan.get("fps") or 30
    clicks = {}
    for c in sorted((plan.get("cursor") or {}).get("clicks") or [], key=lambda c: c["t"]):
        clicks.setdefault(c["step"], c)
    out = []
    for ly in overlays or []:
        sid = ly.get("stands_in")
        if not sid:
            continue
        c = clicks.get(sid)
        if c is None:
            out.append(_waive(by_id, sid, "R589", finding(
                "card_ring", "R589 listed", ly.get("t0"), f"{ly.get('id')} stands in for {sid}'s window, but {sid} "
                "has no click in the plan: its time can't be measured (R675 (7))", step=sid, card=ly.get("id"))))
            continue
        items = ly.get("items") or []
        pop = next((it for it in items if it.get("key") == "pop"), items[0] if items else None)
        up = (max(ly["t0"], pop["at"]) if pop else ly["t0"]) + 1.0 / fps   # its first visible frame
        dbl = STAND_IN_DOUBLE_S if c.get("n") == 2 else 0.0   # R548: a double click is the plan's "n": 2
        gone, due = c["t"] + RING_S + dbl, c["t"] + STAND_IN_AFTER_S + dbl
        if gone - 1e-3 <= up <= due + 1.0 / fps + CARD_LATE_S:
            continue
        late = up > gone
        out.append(_waive(by_id, sid, "R589", finding(
            "card_ring", "R589 listed", up,
            f"{ly.get('id')}, the card standing in for {sid}'s window, is first seen at {tc(up)}, "
            f"{up - c['t']:.2f} s after the click ({tc(c['t'])}): "
            + (f"{up - due:.2f} s after it is due" if late else "while the click's ring still plays")
            + f"; it comes up as the ring goes, about {STAND_IN_AFTER_S:g} s after the click (R675 (7), R589)",
            step=sid, card=ly.get("id"), after_click_s=round(up - c["t"], 3), late=late)))
    return out


# ----------------------------------------------------------------------------------------- mark_again (R499, P1)
def _line_at(lines, t, fps):
    """The index of the line playing at edit time t (the last to start by then), or None."""
    i = None
    for k, n in enumerate(lines):
        if n["start"] <= t + 1.0 / fps:
            i = k
    return i


def check_mark_again(plan, by_id=None):
    """R499: a click's box drawn again in the line after one that boxed the same thing. Listed at the second draw."""
    from pipeline.edit.checks_r52x import DUP_IOU, _boxes, _iou, _on_click_target
    by_id = by_id or {}
    fps = plan.get("fps") or 30
    lines = sorted((n for n in plan.get("narration") or [] if n.get("step") is not None), key=lambda n: n["start"])
    targets = {c["step"]: tuple(c["box"]) for c in plan.get("click_targets") or []}
    clicks = {c["step"] for c in (plan.get("cursor") or {}).get("clicks") or []}
    ls = sorted((ly for ly in (plan.get("marks") or {}).get("layers") or [] if ly["kind"] != "arrow"),
                key=lambda ly: ly["draw0"])
    out = []
    for b in ls:
        if (b["step"] not in clicks or b["kind"] != "rect" or b.get("style", "draw") != "draw"
                or not _on_click_target(b, targets)):
            continue
        lb = _line_at(lines, b["draw0"], fps)
        for a in ls:
            if a is b or a["step"] == b["step"] or a["draw0"] >= b["draw0"] or a["fade1"] > b["draw0"] + 1e-6:
                continue                             # (up at once, or in one step: mark_dup's)
            la = _line_at(lines, a["draw0"], fps)
            if la is None or lb is None or lb != la + 1:
                continue
            iou = max(_iou(x, y) for x in _boxes(a) for y in _boxes(b))
            if iou <= DUP_IOU:
                continue
            f = finding("mark_again", "R499 listed", b["draw0"],
                        f"{b['step']}'s box for its click ({tc(b['draw0'])}) marks again what {a['step']}'s "
                        f"{a['kind']} mark boxed in the line before ({tc(a['draw0'])} to {tc(a['fade1'])}, IoU "
                        f"{iou:.2f}): hold that one to the click instead ({a['step']}'s mark `until_click`: "
                        f"\"{b['step']}\"), so it isn't drawn a second time (R499, P1)",
                        step=b["step"], first=a["step"], iou=round(iou, 3))
            why = next((((by_id.get(x) or {}).get("lint") or {}).get("R499") for x in (b["step"], a["step"])
                        if ((by_id.get(x) or {}).get("lint") or {}).get("R499")), None)
            if why:
                f.update(rule="R499 waived", what=f["what"] + f" (waived by the step's lint: {why})")
            out.append(f)
            break
    return out


# ------------------------------------------------------------------------------------------ box_early (R592, P6)
def _inside(p, b, pad=0.0):
    return b[0] - pad <= p[0] <= b[2] + pad and b[1] - pad <= p[1] <= b[3] + pad


def _arrival(moves, b, before, pad):
    """The end of the pointer's last move onto box b from outside it, ending by edit time `before`; None. A move that
    draws a mark (its `gesture`: the approach to a shape's first corner, the shape, the retreat; R128, plan.draws_here)
    is the mark, not the pointer going to a target."""
    best = None
    for m in moves:
        if m["t1"] > before + 1e-6 or m.get("gesture") in DRAWING:
            continue
        to, frm = (m["to"]["x"], m["to"]["y"]), (m["from"]["x"], m["from"]["y"])
        if _inside(to, b, pad) and not _inside(frm, b, pad):
            best = m["t1"] if best is None or m["t1"] > best else best
    return best


DRAWING = ("approach", "rect", "arrow", "retreat")   # the gestures of a mark the pointer draws (R128, plan.DRAWS)


def _pointer_drawn(ly, moves):
    """The edit's pointer traces this box (R128): a move of its step whose gesture is its kind, over its draw
    (as plan._shift_drawing matches them)."""
    return any(m.get("gesture") == ly["kind"] and m.get("step") == ly["step"] and abs(m["t0"] - ly["draw0"]) < 2e-3
               and abs(m["t1"] - ly["draw1"]) < 2e-3 for m in moves)


def check_box_early(plan, by_id=None):
    """R592: each drawn box (not live) on a click's target or a hover's point, whole by the pointer's arrival on it.
    Listed at the arrival."""
    from pipeline.edit.r567 import ORDER_SLACK_S, PRESS_NEAR_PX, boxes, clicks_by_step, on_target
    by_id = by_id or {}
    W, H = plan["width"], plan["height"]
    moves = sorted((plan.get("cursor") or {}).get("moves") or [], key=lambda m: m["t0"])
    cl = clicks_by_step(plan)
    out = []
    for ly, b in boxes(plan):
        if ly.get("live") or _pointer_drawn(ly, moves):
            continue                                 # the pointer draws it (the take's, or the edit's R128 gesture)
        st = by_id.get(ly["step"]) or {}
        on = sorted((c for c in cl.get(ly["step"], []) if on_target(c, b, {}, W, H)), key=lambda c: c["t"])
        what = "click"
        if on:
            until = on[0]["t"]
        elif (st.get("action") or {}).get("type") == "hover":
            mine = [m for m in moves if m.get("step") == ly["step"]
                    and _inside((m["to"]["x"], m["to"]["y"]), b, PRESS_NEAR_PX)]
            if not mine:
                continue
            until, what = mine[-1]["t1"], "hover"
        else:
            continue
        at = _arrival(moves, b, until, PRESS_NEAR_PX)
        if at is None or ly["draw1"] - at <= ORDER_SLACK_S:
            continue
        f = finding("box_early", "R592 listed", at,
                    f"the box of {ly['step']} on its {what} target is whole at {tc(ly['draw1'])}, "
                    f"{ly['draw1'] - at:.2f} s after the pointer reached it ({tc(at)}): the box comes before the "
                    f"pointer reaches its target{', a hover that opens a submenu included' if what == 'hover' else ''}"
                    " (R592; draw it earlier in the lead-in, or the pointer's move later)",
                    step=ly["step"], arrive_t=round(at, 3), late_s=round(ly["draw1"] - at, 3), hover=what == "hover")
        out.append(_waive(by_id, ly["step"], "R592", f))
    return out


# --------------------------------------------------------------------------------- key_said (R588, R675 (4), W40)
KEY_SAID_S = 1.0             # R588: a silent step's key is said within this of its press
KEY_NAMES = {"Escape": ("Escape", "Esc"), "Enter": ("Enter", "Return"), "Delete": ("Delete", "Del"),
             "Backspace": ("Backspace",), "PageDown": ("Page Down",), "PageUp": ("Page Up",),
             "NumpadAdd": ("plus",), "NumpadSubtract": ("minus",), "Equal": ("plus", "equals"), "Minus": ("minus",),
             "ArrowDown": ("Down arrow", "down arrow"), "ArrowUp": ("Up arrow", "up arrow"),
             "ArrowLeft": ("Left arrow", "left arrow"), "ArrowRight": ("Right arrow", "right arrow"),
             "+": ("plus",)}
MOD_NAMES = {"Control": ("Control", "Ctrl"), "Ctrl": ("Control", "Ctrl"), "Shift": ("Shift",),
             "Alt": ("Alt", "Option"), "Option": ("Option", "Alt"), "Meta": ("Command", "Cmd"),
             "Command": ("Command", "Cmd"), "Cmd": ("Command", "Cmd")}
JOIN = r"(?:\s*[+-]\s*|\s+(?:and\s+)?(?:then\s+)?(?:(?:press|hit|tap)\s+)?(?:plus\s+)?)"   # "Ctrl+A", "Control A",
#                                       "hold Control and press plus" (05-A p2.05c), "Shift and End", "Control plus A"
ORDINARY = {"End", "Enter", "Return", "Delete", "Del", "Home", "Insert", "Space", "Tab", "Shift", "Control", "Alt",
            "Option", "Command"}                                                         # also ordinary words
LOWER = {"plus", "minus", "equals"}                                                     # ordinary in any case


def key_parts(key):
    """The step list's key as [modifier, ..., key]: "Control+A" -> ["Control", "A"]; Playwright's "Control++" ->
    ["Control", "+"] (its key is the plus sign)."""
    s = str(key).strip()
    if s.endswith("++"):
        return [x.strip() for x in s[:-2].split("+") if x.strip()] + ["+"]
    return [x.strip() for x in s.split("+") if x.strip()] or [s]


def key_pattern(key):
    """A regex for a line that names the key (as the step list writes it: "End", "Control+A", "Control+NumpadAdd").
    A chord: its own modifiers, capitalised as names are ("Control", "Ctrl"; a lower-case "control" is Quick Sight's
    noun), then its key's spoken name in any case, joined as the narration joins them ("Ctrl+A", "Control A", "Control
    plus", "hold Control and press plus", "Shift and End"). A single key: a name that is also an ordinary word ("End",
    "Enter", "Delete") capitalised and not at a sentence's start (an ordinary "End." isn't the key); "plus", "minus",
    "equals" only as "<name> key"; a letter only as "<letter> key"; any other name (Escape, Esc, Backspace, Page Down,
    the arrows) anywhere, any case."""
    parts = key_parts(key)
    main = parts[-1]
    names = KEY_NAMES.get(main, (main,))
    alt = "|".join(re.escape(x) for x in names)
    if len(parts) > 1:
        mods = [r"\b(?:" + "|".join(re.escape(x) for x in MOD_NAMES.get(p, (p,))) + ")" for p in parts[:-1]]
        return re.compile(JOIN.join(mods) + JOIN + r"(?i:" + alt + r")\b")
    ways = []
    for x in names:
        if len(x) == 1 or x in LOWER:
            ways.append(r"\b" + re.escape(x) + r" key\b")
        elif x in ORDINARY:
            ways.append(r"(?<![.!?]\s)(?<!^)\b" + re.escape(x) + r"\b")
        else:
            ways.append(r"(?i:\b" + re.escape(x) + r"\b)")
    return re.compile("|".join(f"(?:{w})" for w in ways))


def press_times(run_dir, plan, sids):
    """{step: edit t} of each step's logged act (else its start), from the run's log through the plan's segments."""
    from pipeline.edit.plan import beats
    from pipeline.edit.surgical import to_edit_near
    from pipeline.post.s1_report import load_log
    if not ((Path(run_dir) / "calibration.json").exists() and (Path(run_dir) / "runlog.jsonl").exists()):
        return None                                  # no log to time the presses by: key_said says it didn't run
    cal = json.loads((Path(run_dir) / "calibration.json").read_text(encoding="utf-8"))
    _, events = load_log(Path(run_dir))
    b = beats(events, lambda t: cal["offset_s"] + cal["scale"] * t)
    out = {}
    for sid in sids:
        s = b.get(sid) or {}
        src = s.get("act", s.get("start"))
        if src is not None:
            out[sid] = round(to_edit_near(plan["segments"], src), 4)
    return out


def check_key_said(plan, by_id=None, run_dir=None):
    """R588 with R675 (4): each silent key step's press against the nearest naming of its key in the lines around it.
    Listed at the press."""
    by_id = by_id or {}
    fps = plan.get("fps") or 30
    lines = sorted((n for n in plan.get("narration") or [] if n.get("step") is not None), key=lambda n: n["start"])
    voiced = {n["step"] for n in lines}
    keys = {sid: (st.get("action") or {}).get("key") for sid, st in by_id.items()
            if (st.get("action") or {}).get("type") == "key" and (st.get("action") or {}).get("key")
            and sid not in voiced}
    if not keys:
        return []
    at = press_times(run_dir, plan, list(keys)) if run_dir is not None else None
    if at is None:                                   # R675 review F7: measured nothing, and says so
        return [finding("key_said", "R675 not run listed", None,
                        f"key_said not run: {len(keys)} silent key step(s) ({', '.join(sorted(keys))}), and no run "
                        "log to time their presses by (calibration.json and runlog.jsonl)")]
    out = []
    for sid, key in keys.items():
        t = at.get(sid)
        if t is None:
            continue
        i = _line_at(lines, t, fps)
        near = [lines[k] for k in ((i - 1, i, i + 1) if i is not None else (0,)) if 0 <= k < len(lines)]
        pat = key_pattern(key)
        said, untimed = [], []
        for n in near:
            text, ws = words(n)
            for m in pat.finditer(text):
                w = next((w for w in ws if w["char"][0] <= m.start() < w["char"][1]), None)
                if w is not None:
                    said.append((w["start"], n["step"]))
                elif not ws:
                    untimed.append(n["step"])
        if not said and untimed:                     # R675 re-review F3: named, but its words can't be timed
            out.append(finding("key_said", "R675 not run listed", t,
                               f"key_said not run for {sid} ({key}): {', '.join(sorted(set(untimed)))}'s line names "
                               "it, but its word timing can't be read (the aligner's file missing or stale: run "
                               "pipeline.narration.build again)", step=sid, key=key))
            continue
        if not said:
            continue                                 # no line names it: it may stay silent (R550, R675 (4))
        ws_, step_ = min(said, key=lambda x: abs(x[0] - t))
        if abs(ws_ - t) <= KEY_SAID_S + 1.0 / fps:
            continue
        f = finding("key_said", "R588 listed", t,
                    f"{sid} presses {key} silently at {tc(t)}; {step_}'s line names it at {tc(ws_)}, "
                    f"{abs(ws_ - t):.2f} s {'before' if ws_ < t else 'after'} the press: a key a line names is said "
                    f"within {KEY_SAID_S:g} s of its press (R588, R675 (4); move the word, or the press)",
                    step=sid, key=key, said_at=round(ws_, 3), off_s=round(ws_ - t, 3))
        out.append(_waive(by_id, sid, "R588", f))
    return out


# ------------------------------------------------------------------------------------------ aside_clear (R590, G15)
def check_aside_clear(plan, overlays, by_id=None):
    """R590: each aside card in the body (an overlay round's `aside` layer, not a full-frame card) above the caption
    band and clear of the pointer while it is up. Listed."""
    from pipeline.edit.checks import full_frame, overlay_screen_box
    from pipeline.edit.pip import pointer_at
    from pipeline.edit.plan import caption_band
    by_id = by_id or {}
    W, H = plan["width"], plan["height"]
    keys = plan.get("camera") or []
    moves = sorted((plan.get("cursor") or {}).get("moves") or [], key=lambda m: m["t0"])
    hidden = (plan.get("cursor") or {}).get("hidden") or []
    try:
        band = H - caption_band((plan.get("settings") or {})["captions"])
    except (KeyError, TypeError):
        band = None
    zoom = (plan.get("settings") or {}).get("zoom") or {}
    safe = cam.margins(zoom) if zoom.get("safe_px") else None   # R123's title-safe (left, top, right, bottom), output
    #                               px; without the exercise's safe_px, not the camera's framing margin: no measure
    out = []
    for ly in overlays or []:
        if ly.get("layout") != "aside" or full_frame(ly) or ly.get("t0") is None or ly.get("t1") is None:
            continue
        sid = ly.get("step")
        if not ly.get("box") and not ly.get("pin"):     # its place would be overlay_screen_box's guess: say so
            out.append(finding("aside_clear", "R675 not run listed", ly["t0"],
                               f"aside_clear not run for {ly.get('id')}: the card has no box (or pin) to measure",
                               step=sid, card=ly.get("id")))
            continue
        t_in = ly["t0"] + 0.5
        b = overlay_screen_box(ly, plan, t_in)
        if band is not None and b[3] > band + 1.0:
            out.append(_waive(by_id, sid, "R590", finding(
                "aside_clear", "R590 listed", ly["t0"],
                f"{ly.get('id')}, an aside card ({tc(ly['t0'])} to {tc(ly['t1'])}), reaches {b[3]:.0f} px, into the "
                f"caption band (from {band:.0f} px): an aside card sits above the caption band (R590, G15)",
                step=sid, card=ly.get("id"), over_band=True)))
        elif safe is not None:
            sides = [n for n, out_ in (("left", b[0] < safe[0] - 1.0), ("top", b[1] < safe[1] - 1.0),
                                       ("right", b[2] > W - safe[2] + 1.0), ("bottom", b[3] > H - safe[3] + 1.0))
                     if out_]
            if sides:
                out.append(_waive(by_id, sid, "R590", finding(
                    "aside_clear", "R590 listed", ly["t0"],
                    f"{ly.get('id')}, an aside card ({tc(ly['t0'])} to {tc(ly['t1'])}), reaches past title-safe on the "
                    f"{', '.join(sides)} ({[round(v) for v in b]}; title-safe {[round(v) for v in safe]} px in from "
                    "each edge): an aside card sits inside title-safe (R590, R123)",
                    step=sid, card=ly.get("id"), over_band=False, outside_safe=sides)))
        if not moves:
            continue
        t, hit = ly["t0"], None
        while t <= ly["t1"]:
            if not any(a <= t <= c for a, c in hidden):
                q = cam.to_screen(keys, t, pointer_at(moves, t), W, H) if keys else pointer_at(moves, t)
                if b[0] <= q[0] <= b[2] and b[1] <= q[1] <= b[3]:
                    hit = t
                    break
            t += 0.1
        if hit is not None:
            out.append(_waive(by_id, sid, "R590", finding(
                "aside_clear", "R590 listed", hit,
                f"{ly.get('id')}, an aside card ({tc(ly['t0'])} to {tc(ly['t1'])}), is under the pointer at {tc(hit)}: "
                "an aside card sits clear of the pointer (R590, G15; move the card, or the pointer's rest)",
                step=sid, card=ly.get("id"), over_band=False)))
    return out


# --------------------------------------------------------------------------------------------------------------- run
def run(plan, by_id=None, want=NAMES, overlays=None, run_dir=None):
    """The checks `want` asks for (NAMES), each a listing. overlays: the overlay round's layers (card_ring's,
    aside_clear's); run_dir: the run, for its log (key_said's)."""
    jobs = {"mark_gone": lambda: check_mark_gone(plan, by_id),
            "card_ring": lambda: check_card_ring(plan, overlays, by_id),
            "mark_again": lambda: check_mark_again(plan, by_id),
            "box_early": lambda: check_box_early(plan, by_id),
            "key_said": lambda: check_key_said(plan, by_id, run_dir),
            "aside_clear": lambda: check_aside_clear(plan, overlays, by_id)}
    found = []
    for name in NAMES:
        if name in want and name in ("card_ring", "aside_clear") and overlays is None:
            found.append(finding(name, "R675 not run listed", None, f"{name} not run: no overlay round's layers were "
                                 "read (run the checks with `overlays` too, and a round timed on this plan)"))
            continue
        if name in want:
            try:
                found += jobs[name]()
            except Exception as e:                   # noqa: BLE001 (one check's fault lists that check, not its
                found.append(finding(name, "R675 not run listed", None,   # neighbours: a run with no log, say)
                                     f"{name} not run: {type(e).__name__}: {str(e)[-200:]}"))
    return found
