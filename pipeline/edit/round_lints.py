"""Loop build 1 (research/loop_speed/PLAN.md): the precheck's lints for the worker mistakes of the night of
2026-11-10/11, and the card placements made by rule. Each lint returns findings in the round file's shape,
{"kind", "rule", "tc", "step", "what", "fix"}: `fix` is the edit that clears it where the lint knows one, else None.

Lints (each a stop in `tools/overlay_review.py precheck`):
  pip_anchors     every oval anchor in pip_spec.json, pip_keep_clear.json (and pip_presence.json) is in lines.json:
                  a step id names a line, a presence `from` starts a sentence of its line as voiced (GOTCHAS 05-B:
                  a wording fix leaves the anchor stale; EVIDENCE row 14)
  marks_order     a step's added marks come after the take's own (R258), and the take's own aren't fewer than the
                  take drew (R51: an added mark can't replace a take mark after the take; GOTCHAS 05-C; rows 21, 25)
  camera          no zoom shorter than its beat: a `whole` framed to zoom whose zoomed part covers under ZOOM_SHARE
                  of its span (rows 17, 24). Two camera keys under CAMERA_GAP_S apart (a blip, GOTCHAS 05-B) are
                  listed, not a stop (build 1b: a short hold between two moves sits in passed plans, Pivot Table r4,
                  Section C LAC r10, Themes r5, Table r3, and 05-B's own failing plan wasn't kept to tell them apart)
  a2_stops        R625 (proposal A2): what the line check only listed and a round chained past, now stops: a pan too
                  far to pan (R345), a zoom out and back in near the shot before and a run of zooms (R509), a click
                  well before its name (W2 early); the fourth, a box line through a neighbouring row of the same kind
                  (P3), is checks_r52x.check_stroke_text's, in m07_lints. A step's `lint` waives one with David's
                  reason; a video David passed lists them

Card fixes (in `time_cards`, so `cards` and `precheck` place them the same way), each with a note:
  title_safe      a term chip or keys card (input_card) whose box is outside title-safe is moved inside it (G15)
  clear_captions  one under a caption's own box is moved off it, up or down first (its hand-set x kept), then sideways
  sentence_end    one whose exit starts mid-sentence is held to that sentence's end (G26, R492)
A card's hand-set box stays its first choice: it moves only when the gate's own test would find it (G15's
checks.overlay_captions, the title-safe band, G26's checks.past_sentence), and only as far as it must.
"""
import difflib
import json
import math
import re
from pathlib import Path

PIP_TIERS = {1, 2}               # the presence tiers pip.py resolves (chain_remotion.sh: --tiers=1,2)
SAFE_X, SAFE_Y = 96, 54          # title-safe, as `check`'s G15 (overlay_review.cmd_check) and VIDEO_RULES G15
CARD_LAYOUTS = ("term_chip", "input_card")
CARD_PAD = 16                    # a card's drawn extent past its box (shadow) when tested against a caption's box
CAMERA_GAP_S = 0.5               # GOTCHAS 05-B: a pair of keys under 0.5 s apart is a blip
ZOOM_SHARE = 0.5                 # a whole framed to zoom: its zoomed part at least half of its span
ZOOM_MIN_S = 0.5                 # a whole's inner span shorter than this isn't judged
EDGE_S = 0.6                     # a whole's ends left out: the moves into and out of it (0.5 to 0.6 s)
ZOOM_TOP = 1.1                   # a whole whose top scale in its span is under this never zoomed
CLICK_EARLY_S = 1.0              # R625 (A2): a click this far or more before its name starts stops (04-D round 3's
                                 # p2.05, "click Open." 1.40 s early, found only on the worker's frames of the final;
                                 # the seven videos of 2026-11-18's other clicks land at most 0.50 s early). A drag is
                                 # left out: its press comes before the drop's name by design (04-A's three, 1.1 to 1.6 s)
WAIVE_NEAR_S = 1.0               # R625 (A2): a camera move's waiver sits on the line playing as it starts or, when it
                                 # starts in a pause, on the next line if that starts up to this long after it ends


def tc(t, fps=30):
    if t is None:
        return None
    f = round(t * fps)
    return f"{f // (fps * 3600):02d}:{f // (fps * 60) % 60:02d}:{f // fps % 60:02d}:{f % fps:02d}"


def finding(kind, rule, t, step, what, fix=None):
    return {"kind": kind, "rule": rule, "tc": tc(t) if isinstance(t, (int, float)) else t, "step": step,
            "what": what, "fix": fix}


# ------------------------------------------------------------------------------------------------- pip anchors
_flat = lambda t: re.sub(r"\W+", " ", t or "").lower().strip()        # as pipeline.edit.pip.moments_windows


def sentences_of(text):
    """A line's sentences, split after a word ending in . ? or ! (pipeline.edit.pip.sentences' rule)."""
    out, cur = [], []
    for w in (text or "").split():
        cur.append(w)
        if re.search(r"[.?!][\"')\]]*$", w):
            out.append(" ".join(cur))
            cur = []
    if cur:
        out.append(" ".join(cur))
    return out


def _line_text(v):
    if not isinstance(v, dict):
        return str(v)
    return v.get("display_text") or v.get("text") or v.get("spoken") or ""   # pip.sentences: display_text first


def display_texts(plan):
    """{line_id: display_text} of a plan's placed lines, as pip.sentences reads them (timing.of), where it can."""
    out = {}
    try:
        from pipeline.narration import timing
    except Exception:                                    # noqa: BLE001
        return out
    for n in (plan or {}).get("narration") or []:
        try:
            t = timing.of(n).get("display_text")
        except Exception:                                # noqa: BLE001 (an old plan's line: lines.json's text)
            t = None
        if t and n.get("line_id"):
            out[n["line_id"]] = t
    return out


def pip_anchors(ex_dir, lines=None, plan=None, tiers=PIP_TIERS):
    """Every oval anchor of an exercise against its lines.json. ex_dir: exercises/<ex>; lines: lines.json read
    (default: read from ex_dir); plan: its placed lines' display_text is read first, as pip.py reads it; tiers: the
    presence tiers pip.py resolves (others can't stop a round). Files that don't exist are skipped."""
    ex = Path(ex_dir)
    lines = lines if lines is not None else json.loads((ex / "lines.json").read_text(encoding="utf-8"))
    if not lines:
        return []
    shown = display_texts(plan)
    if shown:
        lines = {k: (dict(v, display_text=shown[k]) if isinstance(v, dict) and k in shown else v)
                 for k, v in lines.items()}
    prefix = next(iter(lines)).split(".", 1)[0]
    out = []
    lid = lambda step: step if step.startswith(prefix + ".") else f"{prefix}.{step}"

    def line_missing(file, path, step):
        out.append(finding("pip_anchor", "R222", None, step, f"{file} {path} names {step!r}, and lines.json has no "
                           f"line {lid(step)} (a step renamed or split since): name a voiced step's id",
                           {"file": file, "path": path, "set": None}))

    def sentence_missing(file, path, line_id, said, field="from"):
        sents = sentences_of(_line_text(lines[line_id]))
        best = difflib.get_close_matches(_flat(said), [_flat(s) for s in sents], n=1, cutoff=0.0)
        cand = None
        if best:
            s = sents[[_flat(x) for x in sents].index(best[0])]
            cand = " ".join(s.split()[:max(2, len(said.split()))])
        out.append(finding("pip_anchor", "R222", None, line_id.split(".", 1)[-1],
                           f"{file} {path}: {field} {said!r} starts no sentence of {line_id} as voiced "
                           f"(\"{_line_text(lines[line_id])[:70]}...\"; GOTCHAS 05-B: a wording fix left it stale)"
                           + (f": set it to {cand!r}" if cand else ""),
                           {"file": file, "path": f"{path}.{field}", "from": said, "to": cand} if cand else None))

    def check_sentence(file, path, line_id, m):
        if line_id not in lines:
            line_missing(file, path, line_id)
            return
        starts = [_flat(s) for s in sentences_of(_line_text(lines[line_id]))]
        for field in ("from", "to"):
            said = m.get(field)
            if said and not any(s.startswith(_flat(said)) for s in starts):
                sentence_missing(file, path, line_id, said, field)

    spec = ex / "pip_spec.json"
    if spec.exists():
        d = json.loads(spec.read_text(encoding="utf-8"))
        for i, k in enumerate(d.get("keep_clear") or []):
            for f in ("from", "to"):
                v = k.get(f)
                if v and v != "end" and lid(v) not in lines:
                    line_missing("pip_spec.json", f"keep_clear[{i}].{f}", v)
        for i, m in enumerate(d.get("presence") or []):
            if m.get("step"):
                check_sentence("pip_spec.json", f"presence[{i}]", lid(m["step"]), m)
    kc = ex / "pip_keep_clear.json"
    if kc.exists():
        d = json.loads(kc.read_text(encoding="utf-8"))
        for i, it in enumerate(d.get("items") or []):
            for k, a in (it.get("anchors") or {}).items():
                if a.get("line") and a["line"] not in lines:
                    line_missing("pip_keep_clear.json", f"items[{i}].anchors.{k}.line", a["line"])
    pr = ex / "pip_presence.json"
    if pr.exists():
        d = json.loads(pr.read_text(encoding="utf-8"))
        for i, m in enumerate(d.get("moments") or []):
            if m.get("line_id") and (tiers is None or m.get("tier") in tiers):
                check_sentence("pip_presence.json", f"moments[{i}]", m["line_id"], m)
    return out


# ------------------------------------------------------------------------------------------------- marks order
def _take_marks(step):
    """Indexes of the marks the take draws (target `of`, not added; not a drag's `of: action`), as
    pipeline.edit.plan.remap_take_marks counts them."""
    sm = step.get("marks") or []
    drag = (step.get("action") or {}).get("type") == "drag"
    return [i for i, m in enumerate(sm) if (m.get("target") or {}).get("of") and not m.get("added")
            and not (drag and m["target"]["of"] == "action")]


def logged_marks(events):
    """{step id: set of mark indexes the take drew}, from the run log's events (plan.remap_take_marks' legs)."""
    out = {}
    for e in events or []:
        d = e.get("detail") if isinstance(e.get("detail"), dict) else {}
        if not (e.get("step_id") and isinstance(d.get("mark"), int)):
            continue
        if (e.get("phase") in ("cursor_move_start", "cursor_arrive") and d.get("gesture") in
                ("approach", "rect", "arrow", "retreat")) or (e.get("phase") == "dwell_end" and d.get("release")):
            out.setdefault(e["step_id"], set()).add(d["mark"])
    return out


def marks_order(doc, events=None):
    """R258: in each step's list the take's marks come first, the added ones after them; R51: with the run log's
    events, a step whose take drew N live marks lists at least N take marks still (an added one in a take mark's
    place draws at the same moment and the plan stops)."""
    out = []
    drawn = logged_marks(events) if events is not None else {}
    for s in doc.get("steps") or []:
        sm = s.get("marks") or []
        seen_added, bad = False, []
        for i, m in enumerate(sm):
            if m.get("added"):
                seen_added = True
            elif seen_added:
                bad.append(i)
        if bad:
            order = [i for i, m in enumerate(sm) if not m.get("added")] + [i for i, m in enumerate(sm) if m.get("added")]
            out.append(finding("marks_order", "R258", None, s["id"],
                               f"{s['id']}: mark(s) {bad} (the take's) come after an added mark; added marks go last "
                               f"(R258: the take's measurements pair by place): reorder the list as {order}",
                               {"step": s["id"], "order": order}))
        got = drawn.get(s["id"])
        if got and len(_take_marks(s)) < len(got):
            out.append(dict(finding("marks_order", "R51", None, s["id"],
                               f"{s['id']}: the take drew {len(got)} live mark(s), the step lists {len(_take_marks(s))} "
                               "take mark(s) now: an added mark can't replace one after the take (R51, GOTCHAS 05-C); "
                               "if the plan stops on R51, put the take's marks back (live(...)) and add the new one "
                               "after them", None), stop=False))   # listed: the plan times the clash (3949) and
                                                                     # passed videos (02-A, 03-D) carry such steps
    return out


# ------------------------------------------------------------------------------------------------------ camera
def _same(a, b, eps=1e-3):
    return abs(a["s"] - b["s"]) <= eps and abs(a["x"] - b["x"]) <= eps and abs(a["y"] - b["y"]) <= eps


def scale_at(keys, t):
    """The camera's scale at edit time t, linear between keys (the plan's keys are its moves' ends)."""
    if not keys:
        return 1.0
    if t <= keys[0]["t"]:
        return keys[0]["s"]
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t <= b["t"]:
            u = 0 if b["t"] == a["t"] else (t - a["t"]) / (b["t"] - a["t"])
            return a["s"] + (b["s"] - a["s"]) * u
    return keys[-1]["s"]


def camera(plan, gap_s=CAMERA_GAP_S, share=ZOOM_SHARE):
    """Two camera keys under gap_s apart (a hold or a move that short, after the opening's first key: a blip), and a
    whole framed to zoom (fit "zoom", framed) whose zoomed part is under `share` of its span while the camera does zoom
    somewhere in it (the zoom cut short by a beat before or after it; GOTCHAS 05-B's park)."""
    keys = sorted(plan.get("camera") or [], key=lambda k: k["t"])
    cut = 1.5 / plan.get("fps", 30)                     # a cut is a move one frame long (checks.camera_moves)
    from pipeline.edit import camera as cam_, zoom as zoom_
    b5e = zoom_.b5c_on()                                # loop build 5e (Fable on 5c, finding 2): with the switch, a
    # move under camera.BLIP_MOVE_MIN_S and a shot held under BLIP_SHOT_MIN_S between two moves stop (the planner's
    # last pass, camera.no_blips, leaves none it could fix); the rest stay listed
    out = []
    pairs = list(zip(keys, keys[1:]))
    real = lambda i: 0 <= i < len(pairs) and not _same(*pairs[i]) and pairs[i][1]["t"] - pairs[i][0]["t"] > cut
    for i, (a, b) in enumerate(pairs):
        d = b["t"] - a["t"]
        if a["t"] < 0 or d >= gap_s - 1e-3 or d <= cut:
            continue
        if _same(a, b):                                 # a hold this short between two real moves: the blip,
            if not (real(i - 1) and real(i + 1)):       # listed (build 1b: passed plans hold such; not a stop)
                continue
            stop = b5e and d < cam_.BLIP_SHOT_MIN_S - 1e-3
            out.append(dict(finding("camera", "K15", a["t"], _step_at(plan, a["t"]),
                                    f"the camera holds {pairs[i - 1][1]['s']:.2f}x only {d:.2f} s between two moves "
                                    f"({tc(a['t'])} to {tc(b['t'])}): two keys under {gap_s:g} s apart look like a "
                                    "blip (GOTCHAS 05-B); if it reads as one, frame the step's beat apart (zoom read) "
                                    "or widen its whole"
                                    + (" (a stop, loop build 5e: the planner's last pass couldn't drop it)" if stop
                                       else ""), None), stop=stop))
        else:                                           # a move this quick: listed, not a stop
            stop = b5e and d < cam_.BLIP_MOVE_MIN_S - 1e-3
            out.append(dict(finding("camera", "K15", a["t"], _step_at(plan, a["t"]),
                                    f"the camera moves {a['s']:.2f}x to {b['s']:.2f}x in {d:.2f} s ({tc(a['t'])} to "
                                    f"{tc(b['t'])}): quicker than {gap_s:g} s"
                                    + (f" (a stop under {cam_.BLIP_MOVE_MIN_S:g} s, loop build 5e: a jump to the eye, "
                                       "R558; the planner's last pass had no room: frame the step's beat apart)"
                                       if stop else ""), None), stop=stop))
    for w in plan.get("wholes") or []:
        if w.get("fit") != "zoom" or not w.get("framed"):
            continue
        t0 = max(w["t0"], w.get("shown") or w["t0"]) + EDGE_S   # its neighbours' moves reach into its ends
        t1 = w["t1"] - EDGE_S
        if t1 - t0 <= ZOOM_MIN_S:
            continue
        n = max(4, int((t1 - t0) * 10))
        ss = [scale_at(keys, t0 + (t1 - t0) * (i + 0.5) / n) for i in range(n)]
        top = max(ss)
        if top < ZOOM_TOP:
            continue                                     # never zoomed: framed whole at full frame (the plan says why),
                                                         # or only a neighbour's move reaching into its span
        zoomed = sum(1 for s in ss if s >= top - 0.02) / n
        if zoomed < share:
            out.append(finding("camera", "K15", t0, w["step"],
                               f"{w['step']}'s whole ({w.get('what', '')[:50]}) is framed at {top:.2f}x for only "
                               f"{zoomed:.0%} of its {t1 - t0:.1f} s ({tc(t0)} to {tc(t1)}): a zoom shorter than its beat "
                               "(GOTCHAS 05-B: the beat before swallowed it); frame the beat apart (zoom read on the "
                               "step before) or give both the same whole", None))
    return out


def narrowed_wholes(plan):
    """Loop build 5e (Fable on 5c, finding 3): every whole the planner narrowed to a part of its box (R565: no time
    to show it whole first, the same box shown whole just before, or R509's window after another whole shown first),
    listed with the share of its box kept; a dialog's from its top (K14). K1's order puts K7's floor before a dialog
    whole, so none of these stops; the list is for the review. Off: nothing."""
    from pipeline.edit import zoom as zoom_
    if not zoom_.b5c_on():
        return []
    out = []
    for w in plan.get("wholes") or []:
        if w.get("r565_dropped") and w.get("box"):     # loop build 5g (Fable on 5e, finding 2): dropped altogether
            dialog = bool(w.get("r565_dialog"))
            out.append(dict(finding("narrowed_whole", "K14 narrowed dialog listed" if dialog else "K1 narrowed whole listed",
                                    w["t0"], w["step"],
                                    f"{w['step']}'s whole ({(w.get('what') or '')[:60]}) "
                                    f"{tuple(round(v) for v in w['box'])} isn't framed whole from {tc(w['t0'])} to "
                                    f"{tc(w.get('r565_t1') or w['t1'])}: 0% kept"
                                    + (", its title never shown (K14)" if dialog else "")
                                    + (f"; {w['r565_why']}" if w.get("r565_why") else ""), None),
                            stop=False, share=0.0))
            continue
        if not w.get("r565_box") or not w.get("box"):
            continue
        share = w.get("r565_share")
        if share is None:
            share = round(zoom_.share_kept(w["r565_box"], w["box"]), 3)
        dialog = bool(w.get("r565_dialog"))
        out.append(dict(finding("narrowed_whole", "K14 narrowed dialog listed" if dialog else "K1 narrowed whole listed",
                                w["t0"], w["step"],
                                f"{w['step']}'s whole ({(w.get('what') or '')[:60]}) "
                                f"{tuple(round(v) for v in w['r565_box'])} is narrowed to "
                                f"{tuple(round(v) for v in w['box'])} from {tc(w['t0'])} to {tc(w['t1'])}: "
                                f"{share:.0%} of its box kept" + (", from its top (K14)" if dialog else "")
                                + (f"; {w['r565_why']}" if w.get("r565_why") else ""), None),
                        stop=False, share=share))
    return out


def late_arrivals(plan):
    """Loop build 5g (Fable on 5e, finding 4): each short move the planner's last pass (camera.no_blips) lengthened by
    arriving later, listed (never past the first beat its view serves, nor into a whole shown first's 1.5 s); the
    precheck's summary counts them. Off: nothing."""
    from pipeline.edit import zoom as zoom_
    if not zoom_.b5c_on():
        return []
    return [dict(finding("camera", "K6 late arrival listed", a["planned"], _step_at(plan, a["planned"]),
                         f"the move {a['s0']:.2f}x to {a['s1']:.2f}x arrives {a['later_s']:.2f} s later than planned "
                         f"({tc(a['planned'])} to {tc(a['t1'])}), for its length (K6)", None), stop=False)
            for a in plan.get("late_arrivals") or []]


_KIND = re.compile(r"^(?:\d\d:\d\d:\d\d:\d\d )?(fixed by rule|[^:()]{1,48}?)(?: \(|:)")


def listed_kinds(listed):
    """Loop build 5e (Fable on 5c, finding 4): the precheck's listed lines counted by kind (the rule before the first
    colon: "K7 named aim", "C2 listed", "K1 narrowed whole listed"), most first, for its summary line."""
    from collections import Counter
    n = Counter((m.group(1).strip() if (m := _KIND.match(x or "")) else "other") for x in dict.fromkeys(listed))
    return ", ".join(f"{k} {v}" for k, v in n.most_common())


def _step_at(plan, t):
    prev = None
    for n in sorted(plan.get("narration") or [], key=lambda n: n["start"]):
        if n["start"] > t + 1e-6:
            break
        prev = n["step"]
    return prev


# ------------------------------------------------------------------------------------------------- card fixes
def _box(ly):
    b = ly.get("box")
    return b if isinstance(b, dict) and all(k in b for k in ("x", "y", "w", "h")) else None


def _waived(meta, ly, rule):
    return rule in (((meta or {}).get(ly["id"]) or {}).get("review", {}).get("waive") or {})


def gate_count(plan, ly):
    """How many findings the gate's own G13 and G15 tests (tools/overlay_review.overlay_gate's check_overlay_cover and
    overlay_captions) make on one piece where it sits now: a card rule's move or hold that raises it is dropped
    (build 1b: Athena r7's AT19, held to its sentence's end, came to cover the chart)."""
    from pipeline.edit import checks as ck
    n = len(ck.check_overlay_cover(plan, [ly]))
    if (plan.get("captions") or {}).get("cues") and (plan.get("settings") or {}).get("captions"):
        n += len(ck.overlay_captions(plan, [ly]))
    return n


def title_safe(layers, plan, meta=None):
    """G15: a term chip or keys card (input_card) whose box leaves title-safe moves just inside it. Returns fixes
    {"kind": "card_title_safe", ...} (the round file's finding shape, `fix` the box moved). Changes the layers."""
    W, H = plan["width"], plan["height"]
    out = []
    for ly in layers:
        b = _box(ly)
        if ly.get("layout") not in CARD_LAYOUTS or not b or _waived(meta, ly, "G15"):
            continue
        x, y = b["x"], b["y"]
        if b["w"] <= W - 2 * SAFE_X:
            x = min(max(x, SAFE_X), W - SAFE_X - b["w"])
        if b["h"] <= H - 2 * SAFE_Y:
            y = min(max(y, SAFE_Y), H - SAFE_Y - b["h"])
        if (x, y) == (b["x"], b["y"]):
            continue
        old = dict(b)
        ly["box"] = dict(b, x=x, y=y)
        out.append(finding("card_title_safe", "G15", ly["t0"], ly.get("step"),
                           f"{ly['id']}: its box x {old['x']} y {old['y']} w {old['w']} h {old['h']} runs outside "
                           f"title-safe ({SAFE_X}/{SAFE_Y} px); moved to x {x} y {y} (fixed by rule; set it in "
                           "make_overlays.py to keep it)", {"id": ly["id"], "box": ly["box"], "was": old}))
    return out


def clear_captions(layers, plan, meta=None):
    """G15: a term chip or keys card under a caption's own box while both are up moves off it, the smallest move
    that clears every cue it meets and stays in title-safe: up or down first (its hand-set x kept), then sideways.
    No such move: left alone (the gate stops on it). Changes the layers; returns fixes."""
    from pipeline.edit import checks as ck
    if not ((plan.get("captions") or {}).get("cues") and (plan.get("settings") or {}).get("captions")):
        return []
    style = dict(plan["settings"]["captions"], **plan["captions"].get("style", {}))
    W, H = plan["width"], plan["height"]
    out = []
    for ly in layers:
        b = _box(ly)
        if ly.get("layout") not in CARD_LAYOUTS or not b or _waived(meta, ly, "G15") or ly.get("over_captions"):
            continue
        if not ck.overlay_captions(plan, [ly]):        # the gate's own G15 test (no pad): it finds nothing, the
            continue                                   # card stays where it was set (build 1b: no approved card moves)
        end = ly["t1"] - ck.exit_of(ly)
        cues = [ck.cue_box(c, style) for c in plan["captions"]["cues"] if min(end, c["end"]) > max(ly["t0"], c["start"])]
        rect = lambda bb: (bb["x"] - CARD_PAD, bb["y"] - CARD_PAD, bb["x"] + bb["w"] + CARD_PAD,
                           bb["y"] + bb["h"] + CARD_PAD)   # landed CARD_PAD clear: its shadow (05-D r5b)
        cands = []
        for cb in cues:                                   # each edge of each cue it meets, both axes
            g = CARD_PAD + 2
            cands += [("y", cb[1] - b["h"] - g), ("y", cb[3] + g), ("x", cb[0] - b["w"] - g), ("x", cb[2] + g)]
        best, was = None, len(ck.check_overlay_cover(plan, [ly]))
        for ax, v in cands:
            nb = dict(b, **{ax: round(v)})
            if not (SAFE_X <= nb["x"] and nb["x"] + nb["w"] <= W - SAFE_X and SAFE_Y <= nb["y"]
                    and nb["y"] + nb["h"] <= H - SAFE_Y):
                continue
            if any(ck._overlap(rect(nb), cb) for cb in cues):
                continue
            if len(ck.check_overlay_cover(plan, [dict(ly, box=nb)])) > was:
                continue                                  # off the caption onto what a line is about (G13)
            cost = (0 if ax == "y" else 1, abs(nb[ax] - b[ax]))
            if best is None or cost < best[0]:
                best = (cost, nb)
        if best is None:
            continue
        old = dict(b)
        ly["box"] = best[1]
        out.append(finding("card_clear_caption", "G15", ly["t0"], ly.get("step"),
                           f"{ly['id']}: its box x {old['x']} y {old['y']} sat under a caption's own box; moved to "
                           f"x {best[1]['x']} y {best[1]['y']} (fixed by rule; set it in make_overlays.py to keep it)",
                           {"id": ly["id"], "box": ly["box"], "was": old}))
    return out


def sentence_end(layers, plan, meta=None, others=None):
    """G26 (R492): a card whose exit starts mid-sentence of its own line is held to that sentence's last word (a
    second past it, PAST_S, when that is the line's last sentence), never into the next piece's entrance or past the
    sequence's end. Every timed piece but a chapter card (past_sentence's own scope). Changes the layers; returns
    fixes. A piece still mid-sentence after (no room) is left to the precheck's G26 stop."""
    from pipeline.edit import checks as ck
    by_step = {n["step"]: n for n in plan.get("narration") or []}
    others = layers if others is None else others
    end_s = (plan["durationInFrames"] - 1) / plan["fps"]
    out = []
    for ly in layers:
        if _waived(meta, ly, "G26"):
            continue
        got = [m for m in ck.past_sentence(plan, [ly], others=others) if m["stop"]]
        if not got:
            continue
        was = gate_count(plan, ly)
        n = by_step.get(ly.get("step"))
        own = ck.line_sentences(n)
        ex = ck.exit_of(ly)
        e = ly["t1"] - ex
        mid = next((s for s in own if s[0] - 1e-3 <= e < s[1] - 0.15), None)
        if not mid:
            continue
        last = mid is own[-1]
        want = mid[1] + (ck.PAST_S if last else 0.1)
        nxt = min((o["t0"] for o in others if o is not ly and o["t0"] > ly["t0"] + 1e-6 and o["t0"] >= e - 1e-6
                   and _meets(ly, o)), default=None)
        cap = min(x for x in (end_s, (nxt - 0.05) if nxt is not None else None) if x is not None)
        t1 = round(min(want + ex, cap), 4)
        if t1 - ex < mid[1] - 0.15 or t1 <= ly["t1"] + 1e-3:
            continue                                      # no room: the stop stays
        old = ly["t1"]
        ly["t1"] = t1
        if any(m["stop"] for m in ck.past_sentence(plan, [ly], others=others)) or gate_count(plan, ly) > was:
            ly["t1"] = old                                # still mid-sentence (the next one starts within 0.1 s),
            continue                                      # or held over what a line is about / a caption: no fix
        words = mid[2].split()
        out.append(finding("card_sentence_end", "G26", e, ly.get("step"),
                           f"{ly['id']}: left {mid[1] - e:.1f} s before its sentence ends (\"...{' '.join(words[-4:])}\"); "
                           f"held to {tc(t1 - ex)} (fixed by rule; an until_word on the sentence's last word keeps it)",
                           {"id": ly["id"], "t1": t1, "was": old, "until_word": re.sub(r"[^\w'-]+$", "", words[-1])}))
    return out


def _meets(a, b):
    """Two pieces share screen: either has no box (a full-frame card, a pinned piece) or their boxes overlap."""
    from pipeline.edit import checks as ck
    ba, bb = _box(a), _box(b)
    if not ba or not bb:
        return True
    r = lambda x: (x["x"], x["y"], x["x"] + x["w"], x["y"] + x["h"])
    return ck._overlap(r(ba), r(bb))


def fix_cards(layers, plan, meta=None, only=None):
    """The three card rules in order (title-safe, the sentence's end, then clear of the captions over the card's
    final place and time: the plan placed its captions off the manifest's boxes, caption_keep_out, before any move)
    on the layers `only` names (default: all). Returns their fixes."""
    sel = [ly for ly in layers if only is None or ly["id"] in only]
    return (title_safe(sel, plan, meta) + sentence_end(sel, plan, meta, others=layers)
            + clear_captions(sel, plan, meta))


def precheck_lints(run_dir, plan, doc, ex_dir, layers=None):
    """Every lint for the precheck: findings, each a stop unless it says stop False (listed)."""
    from pipeline.post.s1_report import load_log
    lines_p = Path(ex_dir) / "lines.json"
    found = pip_anchors(ex_dir, plan=plan) if lines_p.exists() else []
    try:
        _, events = load_log(run_dir)
    except Exception:                                    # noqa: BLE001 (no run log: R258's order alone)
        events = None
    found += marks_order(doc, events)
    found += camera(plan)
    found += caption_lints(run_dir, plan)
    from pipeline.edit import r558                       # loop build 3: R558's camera snaps and recorded black
    found += r558.precheck(run_dir, plan)
    from pipeline.edit import r569, zoom as zoom_       # R569 (2026-11-14): one camera move between two framings; a
    one = r569.precheck(plan, layers)                    # stop, except a detour that served a new line (listed). With
    if not zoom_.b5c_on():                               # the planner's one-move pass off (AIDV_M07_CHECKS), listed:
        one = [{**f, "stop": False, "what": f["what"] + " (listed: the planner's one-move pass is off, "
                "AIDV_M07_CHECKS=1 turns it on)"} for f in one]   # a re-plan couldn't fix it
    found += one
    from pipeline.edit import m07
    if m07.on():                                         # loop build 5a: K15's drop hold and P3's strokes
        found += m07_lints(run_dir, plan, doc)
    found += narrowed_wholes(plan)                       # loop build 5e: listed, the switch on
    found += late_arrivals(plan)                         # loop build 5g: listed, the switch on
    found += a2_stops(run_dir, plan, doc)                # R625 (A2): stops with the switch on, listed without
    found += r639_r640(run_dir, plan, doc)               # rule-checks 2026-12: a saved item's row named, and
    found += r629_targets(plan, doc, run_dir)            # clicked after its whole name; no caption over a click
    #                                                      target as the click comes, a silent step's included
    try:                                                 # the rulebook's designed checks (job Q1, 2026-12-05): P18,
        from pipeline.edit import checks_designed        # P16, C8, T10, X9, listed, so a plan-try lists them too
        found += checks_designed.precheck(run_dir, plan, doc, layers)
    except Exception as e:                               # noqa: BLE001 (listed: these never stop a round)
        f = finding("designed", "designed not run listed", None, None, f"checks_designed not run: "
                    f"{type(e).__name__}: {str(e)[-200:]}")
        f["stop"] = False
        found.append(f)
    try:                                                 # K10, R667 (job Q1; Y2's proposal 2): a click made off the
        from pipeline.edit import checks_designed        # screen stops, waived by the step's lint ("R667"), listed
        found += checks_designed.click_off_screen(run_dir, plan, doc)   # on a passed video
    except Exception as e:                               # noqa: BLE001 (not measured: a stop, as R567's not run;
        f = finding("click_off_screen", "K10 not run", None, None, f"the off-screen click check not run: "   # V1:
                    f"{type(e).__name__}: {str(e)[-200:]}")   # listed where the check itself only lists, a
        try:                                             # passed video; R108 review's NIT)
            f["stop"] = not _passed(plan, run_dir)
        except Exception:                                # noqa: BLE001 (not known to be passed: a stop)
            f["stop"] = True
        found.append(f)
    try:                                                 # V4 (job Q1; Y2's proposal 5): one step's entry carried to
        from pipeline.edit import checks_designed        # others by a shared dict in the steps writer, listed
        found += checks_designed.shared_step_data(doc)
    except Exception as e:                               # noqa: BLE001 (listed: it never stops a round)
        f = finding("shared_step_data", "V4 not run listed", None, None, f"the shared step data lint not run: "
                    f"{type(e).__name__}: {str(e)[-200:]}")
        f["stop"] = False
        found.append(f)
    return found


# ------------------------------------------------------------------------------- R639, R640 (rule-checks 2026-12)
def r639_r640(run_dir, plan, doc):
    """R639 and R640 on the plan (pipeline.narration.saved_names; docs/rule-checks-2026-12.md): for each line whose
    step clicks a saved item's row in a list (an analysis in the Analyses list, a dataset in the datasets list):
      R639  the line says the item's on-screen name, a hyphen in it spoken "dash" (the narration build stops on a line
            about to be voiced; this catches one voiced before the check, or with the build skipped);
      R640  the plan's click lands after the name's last word and a beat (plan.R640_BEAT_S, less two frames, as the
            planner's own R640 warning): a click inside the name stops.
    Each a stop; listed on a video David passed (named_area.approved_run, as A2's); waived with the reason in the
    step's `lint` ("R639" or "R640", R453's field). A check that raises: "R639/R640 not run", a stop unless passed."""
    from pipeline.narration import saved_names as sn
    approved = _passed(plan, run_dir)
    lints = _lint_of(doc)
    by_id = {s["id"]: s for s in (doc or {}).get("steps") or [] if s.get("id")}
    out = []

    def add(kind, rule, t, step, what, fix):
        f = finding(kind, rule, t, step, what, fix)
        why = (lints.get(step) or {}).get(rule)
        if why:
            f.update(rule=f"{rule} waived", stop=False, what=f"{what} (waived by {step}'s lint: {why})")
        elif approved:
            f.update(rule=f"{rule} listed", stop=False, what=f"{what} (listed: a video David passed)")
        else:
            f["stop"] = True
        out.append(f)

    try:
        from pipeline.edit.checks_b625 import line_words
        from pipeline.edit.plan import R640_BEAT_S
        from pipeline.narration import script as sc
        terms = sc.terms_for(doc) if doc and doc.get("exercise") else []
        from pipeline.narration.respell import respell
        fps = plan.get("fps") or 30
        clicks = sorted(((plan.get("cursor") or {}).get("clicks") or []), key=lambda c: c["t"])
        for n in plan.get("narration") or []:
            s = by_id.get(n.get("step"))
            name = sn.saved_name(s) if s else None
            if not name:
                continue
            text, words = line_words(n)
            sp, pieces, _ = respell(text, terms, (s.get("narration") or {}).get("spoken"))
            for m in sn.r639_line(s, text, sp, pieces):
                add("saved_name", "R639", n["start"], n["step"], f"{n['step']} {m}",
                    "say the name as its row shows it, a hyphen as \"dash\" (a pronunciation entry), and voice the "
                    "line again")
            end = sn.name_end(words, text, name)
            click = next((c["t"] for c in clicks if c.get("step") == n["step"]), None)
            if end is None or click is None:
                continue
            if click < end + R640_BEAT_S - 2.0 / fps:
                add("name_click", "R640", click, n["step"],
                    f"{n['step']}'s click on {name!r} lands "
                    + (f"{end - click:.2f} s before the name's last word ends" if click < end else
                       f"only {click - end:.2f} s after the name's last word ends")
                    + f" ({tc(end)}); R640 asks the whole name, a {R640_BEAT_S:g} s beat, then the click",
                    "the step's `option_mark` and `click_after_name` (the planner holds the click after the name), "
                    "and a word after the name (\"..., and it opens\")")
    except Exception as e:                               # noqa: BLE001 (review A: not run is a stop where it stops)
        out.append(not_run("saved_name", "R639/R640", e, not approved,
                           " (listed: a video David passed)" if approved else ""))
    return out


R629_LEAD_S = 1.0          # the target stays clear this long before its click (the pointer's approach) and to the click
R629_RUN = 3               # samples (0.1 s apart) in a row that make a cover, as C2's COVER_SAMPLES ...
R629_AT_CLICK_S = 0.2      # ... or any cover this close to the click
R629_WHOLE = 0.5           # a target box over this share of the frame is no target (a whole-window stand-in) ...
R629_POINT_PX = 16         # ... so the click's own point, this far round, is checked instead


def r629_targets(plan, doc=None, run_dir=None):
    """R629 (a caption never covers a click target) on every click, a silent step's too (rule-checks 2026-12,
    docs/rule-checks-2026-12.md). C2 (caption_lints) holds captions off drawn marks and dialogs, and the line check's
    R182 holds a caption off its own line's click target, but the line check never stops a round, and a step with no
    line had no check at all: Quick Sight 2027 J1 02 (12-01 review, note 1), the caption over the click on the High
    Level sheet tab, a silent step. Here: each click target's box, through the camera, against every caption cue up
    in the R629_LEAD_S before its click, sampled every 0.1 s; a small target fails on any overlap, a region (over 15%
    of the screen) when the caption covers 30% of itself with it (checks.check_captions' measure), held R629_RUN
    samples in a row or there within R629_AT_CLICK_S of the click. One finding per click. A target box over
    R629_WHOLE of the frame is a desktop take's whole-window stand-in, not a target (every Tableau 06 click: 28 false
    stops in the backfill): the click's own point is checked in its place. A stop; listed on a video David passed; waived with the reason in the step's `lint` ("R629"). A check
    that raises: "R629 not run", a stop unless passed."""
    from pipeline.edit import checks as ck
    approved = _passed(plan, run_dir) if run_dir is not None else False
    lints = _lint_of(doc)
    out = []
    try:
        W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
        style = dict(plan["settings"]["captions"], **plan["captions"].get("style", {}))
        cues = [(c, ck.cue_box(c, style)) for c in plan["captions"].get("cues") or []]
        boxes = {c["step"]: c["box"] for c in plan.get("click_targets") or []}
        for cl in sorted((plan.get("cursor") or {}).get("clicks") or [], key=lambda c: c["t"]):
            step, t1 = cl.get("step"), cl["t"]
            b = boxes.get(step)
            if b is None:
                continue
            at = cl.get("at") or {}
            if (b[2] - b[0]) * (b[3] - b[1]) > R629_WHOLE * W * H:   # a desktop take's whole-window stand-in
                if at.get("x") is None or at.get("y") is None:      # (Tableau's 06-A: [0, 44, 1920, 1080]):
                    continue                                        # the click's own point, R629_POINT_PX round
                b = [at["x"] - R629_POINT_PX, at["y"] - R629_POINT_PX, at["x"] + R629_POINT_PX, at["y"] + R629_POINT_PX]
            t0 = t1 - R629_LEAD_S
            big = (b[2] - b[0]) * (b[3] - b[1]) > 0.15 * W * H
            hit = None
            for c, cb in cues:
                if c["end"] <= t0 or c["start"] >= t1:
                    continue
                area = max(1.0, (cb[2] - cb[0]) * (cb[3] - cb[1]))
                t, first, n_in = max(t0, c["start"]), None, 0
                while t <= min(t1, c["end"] - 0.05) + 1e-9:
                    sb = ck._screen_box(keys, t, b, W, H, pad=0 if big else 8)
                    ov = (max(0, min(cb[2], sb[2]) - max(cb[0], sb[0]))
                          * max(0, min(cb[3], sb[3]) - max(cb[1], sb[1])))
                    if ck._in_view(sb, W, H) and (ov > 0.3 * area if big else ck._overlap(cb, sb)):
                        first, n_in = (first if n_in else t), n_in + 1
                        if n_in >= R629_RUN or t >= t1 - R629_AT_CLICK_S:   # held 0.3 s, or there at the click
                            hit = (c, first)                                # (one sample at the window's edge, a
                            break                                           # cue leaving or a pan passing, isn't)
                    else:
                        n_in = 0
                    t += 0.1
                if hit:
                    break
            if not hit:
                continue
            c, t = hit
            what = (f"the caption \"{c['text'][:40]}\" ({(c.get('pos') or {}).get('where')}) covers {step}'s click "
                    f"target at {tc(t)}, {t1 - t:.1f} s before its click at {tc(t1)} (R629: a caption never covers a "
                    "click target; the line check's R182 only lists it, and a silent step's click had no check)")
            f = finding("caption_target", "R629", t, step, what,
                        {"file": "make_steps.py", "step": step,
                         "caption": "a caption_override spot clear of the target, or a split of the cue"})
            why = (lints.get(step) or {}).get("R629")
            if why:
                f.update(rule="R629 waived", stop=False, what=f"{what} (waived by {step}'s lint: {why})")
            elif approved:
                f.update(rule="R629 listed", stop=False, what=f"{what} (listed: a video David passed)")
            else:
                f["stop"] = True
            out.append(f)
    except Exception as e:                               # noqa: BLE001 (review A: not run is a stop where it stops)
        out.append(not_run("caption_target", "R629", e, not approved,
                           " (listed: a video David passed)" if approved else ""))
    return out


def m07_lints(run_dir, plan, doc=None):
    """Loop build 5a (AIDV_M07_CHECKS): K15's drop hold (checks_r52x.check_drop_hold, a stop: the planner holds the
    camera 0.8 s after each drop, so one left is a fault to fix in the step's zoom) and P3's strokes through text
    (check_stroke_text: a stop on a video not yet approved, listed on an approved one; R625, A2: the planner's
    leftover through a neighbouring row of the same kind stops too). A check that raises is never a crash: "<rule>
    not run", a stop where the check could stop (R108 review A, 2026-11-18). doc: the steps doc; a P3 stop whose step's `lint` names "P3" is listed as waived, with the reason (R625, A2)."""
    from pipeline.edit import checks_r52x as cr
    lines = [(n["start"], n["start"] + n["length"], n["step"]) for n in plan.get("narration") or []]
    lints = _lint_of(doc)
    out = []
    for name, fn in (("drop_hold", lambda: cr.check_drop_hold(plan)),
                     ("stroke_text", lambda: cr.check_stroke_text(plan, run=run_dir))):
        try:
            got = fn()
        except Exception as e:                           # noqa: BLE001 (R108 review A: a check that raises stops
            could = name == "drop_hold" or not _passed(plan, run_dir)   # where it could stop: K15 always, P3 on a
            out.append(not_run(name, {"drop_hold": "K15", "stroke_text": "P3"}[name], e, could,   # video not passed
                               "" if could else " (listed: the editor passed this video, where P3 only lists)"))
            continue
        for f in got:
            t = f.get("t") or 0.0
            step = f.get("step") or next((sid for a, b, sid in lines if a - 0.05 <= t <= b), None)
            g = {"kind": name, "rule": f["rule"], "tc": f.get("tc"), "step": step, "what": f["what"],
                 "fix": None, "stop": " listed" not in f["rule"] and "not run" not in f["rule"]}
            why = (lints.get(step) or {}).get("P3") if name == "stroke_text" and g["stop"] else None
            if why:                                      # R625 (A2): seen and kept, with David's reason
                g.update(rule="P3 waived", stop=False, what=f"{g['what']} (waived by {step}'s lint: {why})")
            out.append(g)
    return out


# --------------------------------------------------------------------------------------- R625 (A2): listed to stop
def _passed(plan, run_dir):
    """David passed the run's video (named_area.approved_run); a tracker that can't be read: not passed."""
    try:
        from pipeline.edit import named_area as na
        return bool(na.approved_run(plan.get("run_id") or (Path(run_dir).name if run_dir else "")))
    except Exception:                                    # noqa: BLE001 (no tracker: not passed, the stop stands)
        return False


def _lint_of(doc):
    """{step id: its `lint` block} (R453's field: a finding seen and kept, by its check id, with the reason)."""
    return {s["id"]: s.get("lint") or {} for s in (doc or {}).get("steps") or [] if s.get("id")}


def _steps_near(plan, t0, t1):
    """The one step whose `lint` may waive a camera move from t0 to t1, as a list ([] for none): the line playing as
    the move starts; in a pause, the next line if it starts by WAIVE_NEAR_S past t1 (the line the move serves); else
    the line last started. One step a move, never the lines round it (R108 review B2a, M2: with every line the move
    touched, one line's waiver covered a neighbouring move, and a 10 s run of zooms took five lines)."""
    lines = sorted(plan.get("narration") or [], key=lambda n: n["start"])
    for n in lines:
        if n["start"] - 1e-6 <= t0 < n["start"] + n.get("length", 0.0):
            return [n["step"]]
    nxt = next((n for n in lines if n["start"] > t0), None)
    if nxt is not None and nxt["start"] <= t1 + WAIVE_NEAR_S:
        return [nxt["step"]]
    return [s for s in [_step_at(plan, t0)] if s]


def _a2_verdict(f, key, steps, lints, on, approved, fix):
    """R625 (A2): a listed item's finding as a stop, or listed as waived (a step's `lint` names key), as passed
    (approved) or with the switch off (on False)."""
    who = next((s for s in steps if (lints.get(s) or {}).get(key)), None)
    if who:
        return dict(f, rule=f"{key} waived", stop=False, what=f"{f['what']} (waived by {who}'s lint: "
                                                              f"{lints[who][key]})")
    if approved:
        return dict(f, rule=f"{key} approved listed", stop=False, what=f"{f['what']} (a video David passed: listed)")
    if not on:
        return dict(f, rule=f"{key} listed", stop=False, what=f"{f['what']} (listed: R625's stop needs "
                                                              "AIDV_M07_CHECKS=1)")
    return dict(f, stop=True, what=f"{f['what']}: {fix}, or give {' or '.join(steps[:2]) or 'its step'} "
                                   f"`\"lint\": {{\"{key}\": \"<David's reason>\"}}` (R625)")


_SPAN = re.compile(r"(\d+(?:\.\d+)?) to (\d+(?:\.\d+)?)s")
_OUT_BACK = re.compile(r"out to (\d+(?:\.\d+)?)x for (\d+(?:\.\d+)?)s and back in to (\d+(?:\.\d+)?)x near the "
                       r"shot before \((\d+(?:\.\d+)?)x\)")   # camera.whiplash's wording


def a2_stops(run_dir, plan, doc=None):
    """R625 (proposal A2, accepted by David 2026-11-18): listed items a round chained past (04-B lost two unrendered
    rounds to the first two), each now a stop in the precheck, so a plan-try sees it too
    (overlay_review.precheck_findings):
      R345      a pan too far to pan (checks.check_camera's "R345": the planner had no room to go out to rest and back
                in). 04-B round 1 chained with two (01:34.1, sliding 1455 px). Its "R345 hold" stays listed.
      R509      a zoom out and back in near the shot before that the planner kept (camera.whiplash, through
                camera_churn.kept: a wider view held under 4 s between two closer shots sharing part of their view),
                and a run of zooms changing direction three times within 10 s (camera_churn.churn, which K1 already
                calls a fail). 04-B round 2 chained with the first (out to 1.39x for 2.1 s and back in at 01:34.1).
                A dip under camera_churn.ZOOM_MIN (5%) isn't a zoom and is left out (04-A 00:39.0, 2.2x to 2.126x).
                A zoom in held under 1.5 s and then out stays listed (the proposal names out and back in), and so does
                check_zoom_back's "R509's blip": out to rest, held 1 s and in elsewhere is R345's own route (04-B
                02:40.6, 04-A 01:02.6).
      W2 early  a click CLICK_EARLY_S or more before its name starts (the plan's click_after_name_s; W2 asks 0.35 s
                after it). 04-D round 3's p2.05 ("click Open.", 1.40 s early). A drag's press is left out.
    The fourth item, a box line through a neighbouring row of the same kind (P3), is check_stroke_text's (m07_lints).
    Each is a stop with the switch on (pipeline.edit.m07, AIDV_M07_CHECKS=1, as every Tableau video runs) and listed
    without it (the Quick Sight videos keep their precheck); listed on a video David passed (named_area.approved_run,
    as K7 and P3 are); and listed as waived where the step's `lint` names it with David's reason
    (`"lint": {"R345": "..."}`, R453's field for a finding seen and kept). A camera move's waiver sits on one line
    only (_steps_near: the line playing as it starts, or in a pause the next one), which the finding names. A check
    that raises reports
    "<rule> not run" (review A): a stop where its findings would stop, listed (with why) where they would list."""
    from pipeline.edit import m07
    on = m07.on()
    approved = _passed(plan, run_dir)
    lints = _lint_of(doc)
    actions = {s["id"]: ((s.get("action") or {}).get("type") or "") for s in (doc or {}).get("steps") or []
               if s.get("id")}
    out = []

    def add(kind, key, t0, t1, what, fix, steps=None):
        steps = steps if steps is not None else _steps_near(plan, t0, t1)
        f = finding(kind, key, t0, steps[0] if steps else None, what)
        out.append(_a2_verdict(f, key, steps, lints, on, approved, fix))

    def guarded(name, key, fn):
        try:
            fn()
        except Exception as e:                           # noqa: BLE001 (review A: not run is a stop, where it stops)
            out.append(not_run(name, key, e, on and not approved,
                               "" if on and not approved else
                               " (listed: a video David passed)" if approved else
                               " (listed: R625's stop needs AIDV_M07_CHECKS=1)"))

    def r345():
        from pipeline.edit import checks as ck
        for f in ck.check_camera(plan):
            if f["rule"] != "R345":
                continue
            m = _SPAN.search(f["what"])
            t1 = float(m.group(2)) if m else f["t"]
            add("camera", "R345", f["t"], t1, f["what"], "give the camera room to go out to rest and back in (a "
                "pause before the next step's click, `pause_before_s`, or the step's `zoom` at the rest)")

    def r509():
        from pipeline.edit import camera_churn as cc
        for sp in cc.churn(plan):
            add("camera_churn", "R509", sp["t0"], sp["t1"],
                f"{sp['moves']} zooms from {tc(sp['t0'])} to {tc(sp['t1'])}, changing direction {sp['reversals']} "
                f"times ({' > '.join(f'{x:g}x' for x in sp['scales'])}): whiplash (R509, K1)",
                "one shot, or a pan, for the lines there")
        for t, text in cc.kept(plan):
            m = _OUT_BACK.match(text)                    # a zoom in and back out: listed, as before
            if not m:
                continue
            out_s, held, back, before = (float(x) for x in m.groups())
            if math.log(min(back, before) / out_s) < cc.ZOOM_MIN:   # a dip too small to be a zoom (04-A 00:39.0:
                continue                                 # 2.2x to 2.126x and back; R302 calls under 3% a nudge)
            add("camera_churn", "R509", t, t + held + 1.0, f"the planner kept a zoom out and back in: {text} (R509)",
                "hold the closer shot through (the wider view's result in a line of its own, or the next action "
                "started in the closer view)")

    def w2():
        after = ((plan.get("settings") or {}).get("pacing") or {}).get("click_after_name_s", 0.35)
        for n in plan.get("narration") or []:
            a = n.get("click_after_name_s")
            if a is None or a > -CLICK_EARLY_S + 1e-9 or actions.get(n["step"]) == "drag":
                continue
            t = (n.get("name_at") or n["start"]) + a
            add("click_early", "W2 early", t, t, f"{n['step']}'s click lands {-a:.2f} s before its name starts "
                f"({tc(n.get('name_at'))}; W2 asks about {after:g} s after it)",
                "voice the line so its name comes first (the click's word earlier in the sentence) or retime the "
                "step's lead-in", steps=[n["step"]])

    guarded("camera", "R345", r345)
    guarded("camera_churn", "R509", r509)
    guarded("click_early", "W2 early", w2)
    return out


def not_run(kind, rule, e, stop, note=""):
    """A check that raised (R625, review A: "a check that raises reports '<rule> not run', and that stops"): its
    finding, a stop where the check itself could have stopped (stop), else listed with why (note)."""
    return {"kind": kind, "rule": f"{rule} not run", "tc": None, "step": None, "fix": None, "stop": bool(stop),
            "what": f"{rule} not run: {kind} raised {type(e).__name__}: {str(e)[-200:]}{note}"}


def spot_fix(free):
    """Build 2c: a check's clear spot ("top-left (2 lines)") as the caption override plan.caption_override reads
    ({"corner": "top-left", "lines": 2}); 2b wrote the whole text as the corner, which the planner refuses."""
    import re
    m = re.fullmatch(r"\s*([a-z]+-[a-z]+)(?:\s*\((\d+) lines?\))?\s*", str(free))
    if not m:
        return {"corner": str(free)}
    return {"corner": m.group(1), **({"lines": int(m.group(2))} if m.group(2) else {})}


def desktop_plan(plan, run_dir=None):
    """A desktop app's video (Tableau Desktop: its step list has a `desktop` block): the plan's zoom settings carry
    a rest zoom (zoom.for_camera, the switch on), else the run's step list says so. Loop build 5c."""
    if ((plan.get("settings") or {}).get("zoom") or {}).get("rest"):
        return True
    ROOT = Path(__file__).resolve().parents[2]
    try:
        rid = plan.get("run_id") or (Path(run_dir).name if run_dir else None)
        head = json.loads((ROOT / "runs" / rid / "runlog.jsonl").open(encoding="utf-8").readline())
        doc = json.loads((ROOT / "exercises" / head["exercise"] / plan.get("steps_file", "steps_full.json"))
                         .read_text(encoding="utf-8"))
        return bool(doc.get("desktop"))
    except (OSError, ValueError, KeyError, TypeError):
        return False


def caption_lints(run_dir, plan):
    """Build 2b: C2 (R521) captions over a drawn mark or a dialog, and C3's reasons, in the precheck: a cover with a
    clear spot is a stop naming that corner; the rest are listed (build 2c: an R557 split that would clear it is named
    in the text, listed; the corner-cover check is listed until David rules on R413's amendment). The check itself is
    pipeline.edit.checks_r52x's (the line check runs it too). A fault of its own is never a crash: "C2 not run" stops
    (review A: not run means stop), "C2 opened not run" stops where it could stop (a desktop app's video), and a
    fault in the refused-pin lister (words only) is listed without touching C2's stops (review A, C12-2)."""
    from pipeline.edit import checks_r52x as cr
    from pipeline.edit import m07
    try:
        found = cr.check_caption_over(plan, run=run_dir) + cr.check_corner_cover(plan, run_dir)
    except Exception as e:                               # noqa: BLE001 (R625, review A: not run is a stop)
        return [not_run("caption_over", "C2", e, True)]
    out = []
    try:                                                 # review A, C12-2: the refused pins' reasons (words only) in
        found += cr.check_caption_reason(plan)           # their own try, so a fault there never drops C2's stops
    except Exception as e:                               # noqa: BLE001
        out.append({"kind": "caption_over", "rule": "C2 listed", "tc": None, "step": None, "fix": None, "stop": False,
                    "what": f"C2 listed: the refused-pin lister failed: {type(e).__name__}: {str(e)[-200:]}"})
    if m07.on():                                         # loop build 5a: C2's read-ahead over the whole cue, in its
        desk = desktop_plan(plan, run_dir)               # own try (loop build 5c, 5a review 5: a fault of its own
        try:                                             # no longer hides the stops found above)
            opened = cr.check_caption_opened(plan, run=run_dir)
            if not desk:                                 # 5a review 7: a browser video lists it until the web
                for f in opened:                         # noise is cut (106 new stops on 8 of 9 passed Quick Sight
                    if f["rule"] == "C2":                # videos)
                        f["rule"] = "C2 listed"
                        f["what"] += " (listed: not a desktop app's video, loop build 5c)"
            found += opened
        except Exception as e:                           # noqa: BLE001 (a stop where it could stop: a desktop video)
            out.append(not_run("caption_over", "C2 opened", e, desk,
                               "" if desk else " (listed: not a desktop app's video, where it only lists)"))
    lines = [(n["start"], n["start"] + n["length"], n["step"]) for n in plan.get("narration") or []]
    for f in found:
        t = f.get("cue_start", f.get("t")) or 0.0
        step = next((sid for a, b, sid in lines if a - 0.05 <= t <= b), None)
        fix = ({"file": "make_steps.py", "step": step, "caption": spot_fix(f["free"])} if f.get("free")
               else None)                                # build 2c (Fable 2b #14): a split has no key a round file
        # or caption_override reads (the planner splits by itself), so a finding whose only fix is one is listed
        out.append({"kind": "caption_over", "rule": f["rule"], "tc": f.get("tc"), "step": step, "what": f["what"],
                    "fix": fix, "stop": f["rule"] == "C2" and fix is not None})   # a stop names its fix
    return out
