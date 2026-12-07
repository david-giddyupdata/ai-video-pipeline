"""The overlay round's designed checks "to build" (job Q1, sub_O): T7's hold (R603), G25's hand-over gap (R369, R377)
and G28's panel fit for the body's overlays (R409, R532), as measured checks on a plan and its overlay round. Listings
first (job U4's way: a check lists before it stops; none of these rules' rows in VIDEO_RULES Part 2 says it stops); a
piece's manifest review block `"waive": {"<rule>": "..."}` (an overlay) or a step's `"lint": {"<rule>": "..."}` (a
mark) waives one with its reason.

  finished_hold  T7 (R603: "a finished animation stays up 1 to 2 s before it leaves"): every overlay on the round's
                 picked track (and the plan's own compositions) and every mark P7's floor covers holds its finished
                 state at least HOLD_S before its exit begins. An overlay's finished state: its last part
                 (checks.last_part: its last item, timed prop, or the term chip's meaning) whole, its entrance done
                 (the composition's own entrance, ENTER_S: the panel's from t0, a part's from its word, as
                 remotion/src/overlays/tokens.json and the components time them); its exit begins at t1 less
                 checks.exit_of. A mark's: its draw ended (draw1); its release begins at fade0. A click target's mark
                 (live, on_click: P6, R128's click_hold_min_s, R630's option hold, mark_timing measures them), a mark
                 P5 releases for the next name (release_at_next, P7's exception) and the highlighter's dim (kind
                 highlight: its fades are the swap's, R142) are not T7's. The house value HOLD_S is set as R603 says,
                 from the median of the current animations' holds with the highs and lows thrown out, inside the rule's
                 1 to 2 s (HOLD_RANGE); how it was found is under HOLD_S. Under it: "T7 listed". R185's reading time
                 (checks.display_time) stays its own check: a piece may pass one and not the other.

  handover_gap   G25 (R369, R377): a picture stays up while the narration is about it, and the one that follows it
                 comes in on its word with the earlier still up: no stretch of the stale screen between. Measured: two
                 pictures one after the other on the picked track (PICTURES: an aside, or a built piece) where the later
                 comes in within the next line (the line playing as it comes in no later than the line after the one
                 playing when the earlier starts to leave) and after the earlier has started to leave, more than
                 checks.HANDOVER_S (G25's hand-over, as checks.past_sentence counts it) later: "G25 listed", with the
                 gap (from the earlier's exit start to the later's entrance) and the words said in it. Left to the
                 reviewer: whether the narration in the gap is still about the earlier picture (only then is the gap a
                 fault: a picture whose subject has ended may go, G26), and the hints and fixes no timing shows.

  panel_fit      G28 (R409, R532): a card's panel fits its text, as wide as its longest line plus its padding, no
                 third or half of it empty. Measured on the overlay round's own stills (tools/overlay_review.py check
                 keeps checks/<id>.<version>/raw_hold.png, the overlay alone with its alpha, at mid-hold): each panel
                 (an opaque region of one colour, PANEL_MIN_PX or more each way) of a text layout whose side padding
                 its component sets (PAD_X), its ink's width (the pixels inside it that differ from its fill) against
                 its inside (its width less its two rules and its padding). Over textfit.EMPTY_MAX past the ink, plus
                 INK_SLACK_PX (ink is narrower than the text's advance by the glyphs' side bearings, measured on the
                 body's term chips, which make_overlays sizes with textfit), is "G28 listed", with the share of the inside
                 left empty. A chapter card (full frame), a picture card (aside, art) and a piece whose padding isn't
                 known aren't measured; a round with no stills for a piece says so ("G28 not run listed").

    run(plan, layers, want=NAMES, round_dir=None, by_id=None, reviews=None) -> [finding]
        (pipeline.edit.checks.finding dicts, rule "<rule> listed", "<rule> waived" or "<rule> not run listed")
"""
import json
from collections import Counter
from pathlib import Path

import numpy as np

NAMES = ("finished_hold", "handover_gap", "panel_fit")

# ------------------------------------------------------------------------------------------------- T7's hold (R603)
HOLD_RANGE = (1.0, 2.0)          # R603: "somewhere between one and two seconds"
HOLD_S = 1.6                     # T7's house value, as R603 sets it: house_value() of the current animations' holds,
#                                  the ones this check measures, on the delivered rounds of Quick Sight 2027's videos
#                                  13 to 22 (2026-12-05; their newest overlay rounds and those rounds' plans): 80
#                                  overlays and 211 P7 marks, the lowest and highest tenth thrown out (holds under
#                                  1.0 s and over 4.4 s), median 1.63 s, inside HOLD_RANGE; rounded to 1.6. Today's
#                                  P6/P7 row (a 1.0 s hold after the 0.8 s draw) and R272's chapter card (its title
#                                  whole 1.4 s before its exit) sit under it: listed, the editor's call (REPORT)
MARK_HOLD_S = 1.0                # a P7 mark's T7 hold: Part 2's P6/P7 row sets it ("the 0.8 s draw plus a 1.0 s hold"),
#                                  so marks keep it and HOLD_S is the overlays' (job Q1: sub_O's option (b); the
#                                  chapter cards' 1.4 s under HOLD_S is David's call, DONE_Q1)
FRAME_SLACK_S = 1 / 30 + 1e-6    # one frame's rounding
# each composition's entrance (tokens.json motion and the components): (the panel's from t0, a part's from its word)
ENTER_S = {"chapter_card": (1.0, 1.0),       # composition.chapterCard.inS: the title's words in by 1.0 s
           "term_chip": (0.3, 0.3),          # termChip.inS, the meaning's own from meaning_at
           "choice_panel": (0.5, 0.25),      # choicePanel.inS, itemS
           "word_build": (0.5, 0.25),        # wordBuild.inS, wordS
           "map_pins": (0.5, 0.25),          # mapPins.inS, pinS
           "mini_diagram": (0.5, 0.5),       # miniDiagram.elementS
           "checklist": (0.5, 0.4),          # MOTION.baseS (Checklist.tsx's panel), checklist.itemS
           "aside": (0.76, 0.4),             # MOTION.pop.durationS (the art's pop), Aside.tsx INSET_IN_S
           "flip_card": (0.35, 0.35),        # flipCard.cardS
           "input_card": (0.5, 0.5),         # InputCard.tsx IN_S (MOTION.baseS)
           "count_up": (0.0, 0.0),           # checks.last_part times the landed number itself
           "data_wipe": (0.0, 0.0)}          # and the typed rows whole
ENTER_DEFAULT = (0.5, 0.5)                   # MOTION.baseS
# R680 (2) (David, 2026-12-05): a chapter card holds its finished title HOLD_S too, so its house length is 3.2 s:
# the title's entrance, the hold, the way out. Every exercise's make_steps.py (CARD_S, a line's card_s) and
# make_overlays.py (chapter()'s hold_s: the card less the plan's overlay tail and the exit) read these, so a new round
# gets it; videos already passed keep the 3.0 s they were passed with (T7 lists them, nothing is re-rendered).
CHAPTER_EXIT_S = 0.6                         # make_overlays.py's chapter(): exit_s
CHAPTER_TAIL_S = 0.2                         # plan.plan_overlays: the mark style's overlay_tail_s (its default)
CHAPTER_CARD_S = round(ENTER_S["chapter_card"][0] + HOLD_S + CHAPTER_EXIT_S, 2)        # 3.2 s
CHAPTER_HOLD_S = round(CHAPTER_CARD_S - CHAPTER_TAIL_S - CHAPTER_EXIT_S, 2)            # 2.4 s, chapter()'s hold_s


def finding(check, rule, t, what, **more):
    from pipeline.edit.checks import finding as f
    return f(check, rule, t, what, **more)


def tc(t):
    from pipeline.edit.checks import tc as f
    return f(t)


def overlay_hold(ly):
    """An overlay's finished state and its hold: {"whole": when its last part is whole and its entrance done, "exit":
    when its exit begins, "hold": exit - whole, "text": the last part's text}."""
    from pipeline.edit.checks import exit_of, last_part
    t, text = last_part(ly)
    panel_in, part_in = ENTER_S.get(ly.get("layout"), ENTER_DEFAULT)
    whole = ly["t0"] + panel_in
    if t > ly["t0"] + 1e-6:                   # a part after the panel: whole its own entrance after its word
        whole = max(whole, t + part_in)
    else:
        whole = max(whole, t)
    exit_at = ly["t1"] - exit_of(ly)
    return {"whole": round(whole, 4), "exit": round(exit_at, 4), "hold": round(exit_at - whole, 4), "text": text}


def t7_marks(plan):
    """The marks T7's hold measures (P7's floor: not a click target's mark, not one P5 releases for the next name, not
    the highlighter's dim), each with its hold: [(mark layer, draw1, fade0, hold)]."""
    out = []
    for m in (plan.get("marks") or {}).get("layers") or []:
        if m.get("live") or m.get("on_click") or m.get("release_at_next") or m.get("kind") == "highlight":
            continue
        if m.get("draw1") is None or m.get("fade0") is None:
            continue
        out.append((m, m["draw1"], m["fade0"], m["fade0"] - m["draw1"]))
    return out


def house_value(holds, lo=HOLD_RANGE[0], hi=HOLD_RANGE[1], trim=0.1):
    """R603's house value: the median of the holds with the lowest and highest `trim` share thrown out, clamped into
    [lo, hi]. Returns (value, the raw median of what was kept, how many were kept)."""
    v = sorted(float(h) for h in holds)
    if not v:
        return lo, None, 0
    k = int(len(v) * trim)
    kept = v[k:len(v) - k] or v
    med = float(np.median(kept))
    return round(min(hi, max(lo, med)), 2), round(med, 3), len(kept)


def _waived(review, rules):
    w = (review or {}).get("waive") or {}
    return next((w[r] for r in rules if w.get(r)), None)


def check_finished_hold(plan, layers, by_id=None, reviews=None, floor=HOLD_S, mark_floor=MARK_HOLD_S):
    """T7 (R603): each overlay's finished state held at least `floor`, each P7 mark's at least `mark_floor` (P6/P7's
    house hold), before its exit (listed)."""
    by_id, reviews = by_id or {}, reviews or {}
    out = []
    for ly in layers or []:
        if ly.get("t0") is None or ly.get("t1") is None:
            continue
        h = overlay_hold(ly)
        if h["hold"] >= floor - FRAME_SLACK_S:
            continue
        what = (f"{ly['id']} ({ly.get('layout')}, {tc(ly['t0'])} to {tc(ly['t1'])}): its finished state (its last part "
                + (f"\"{h['text'][:30]}\" " if h["text"] else "") + f"whole at {tc(h['whole'])}) is held "
                f"{max(0.0, h['hold']):.2f} s before its exit begins ({tc(h['exit'])}); T7's hold is {floor:.1f} s (R603: "
                "a finished animation stays up 1 to 2 s before it leaves; its exit may overlap the next move)")
        r185 = _waived(reviews.get(ly["id"]), ("R185",))
        if r185:
            what += f"; its reading time (R185) is waived: {r185}"
        why = _waived(reviews.get(ly["id"]), ("T7", "R603"))
        out.append(finding("finished_hold", "T7 waived" if why else "T7 listed", h["exit"],
                           what + (f" (waived: {why})" if why else ""), id=ly["id"], hold=h["hold"], stop=False))
    for m, d1, f0, hold in t7_marks(plan):
        if hold >= mark_floor - FRAME_SLACK_S:
            continue
        why = (((by_id.get(m.get("step")) or {}).get("lint")) or {}).get("T7")
        out.append(finding("finished_hold", "T7 waived" if why else "T7 listed", f0,
                           f"the {m.get('kind')} mark of {m.get('step')}: drawn by {tc(d1)}, its release begins at {tc(f0)}: "
                           f"held {max(0.0, hold):.2f} s whole; a mark's T7 hold is {mark_floor:.1f} s (R603; P6/P7's 1.0 s hold)"
                           + (f" (waived by {m.get('step')}'s lint: {why})" if why else ""),
                           step=m.get("step"), hold=round(hold, 4), stop=False))
    return out


# ------------------------------------------------------------------------------------------- G25's hand-over gap
PICTURES = ("aside", "piece")    # G25's pictures: a drop-in picture or code card (Aside.tsx), a built piece; a layer
#                                  with "art" counts too. Term chips, checklists, keys cards and chapter cards aren't.
NEXT_LINES = 1                   # "within the next line or so": the later's line at most this many lines after the one
#                                  playing as the earlier starts to leave


def is_picture(ly):
    from pipeline.edit.checks import full_frame
    return not full_frame(ly) and (ly.get("layout") in PICTURES or bool(ly.get("art")))


def _lines(plan):
    ns = sorted(plan.get("narration") or [], key=lambda n: n["start"])
    return [(n, n["start"], n["start"] + (n.get("length") or n.get("audio_s") or 0.0)) for n in ns]


def _line_at(lines, t):
    """The index of the line playing at t, else the last that started before it (-1: none)."""
    idx = -1
    for i, (_, a, _b) in enumerate(lines):
        if a <= t + 1e-6:
            idx = i
    return idx


def _said_between(lines, a, b):
    """The words the plan's lines say between a and b, from their timed words where this machine has them."""
    from pipeline.edit.checks_r675 import words
    got = []
    for n, s, e in lines:
        if e < a or s > b:
            continue
        _, ws = words(n)
        got += [w.get("word") or w.get("text") or "" for w in ws if a <= w.get("start", -1) < b]
    return " ".join(x for x in got if x)


def check_handover_gap(plan, layers, reviews=None, handover_s=None):
    """G25: a picture that follows another within the next line comes in while the earlier is still up (listed)."""
    from pipeline.edit.checks import HANDOVER_S, exit_of
    hs = HANDOVER_S if handover_s is None else handover_s
    reviews = reviews or {}
    lines = _lines(plan)
    pics =sorted((ly for ly in layers or [] if is_picture(ly) and ly.get("t0") is not None), key=lambda ly: ly["t0"])
    out = []
    for a, b in zip(pics, pics[1:]):
        e = a["t1"] - exit_of(a)
        gap = b["t0"] - e
        if gap <= hs + 1e-6:
            continue                          # the later comes in before the earlier leaves, or as it does (G25)
        at_exit = _line_at(lines, e)
        jb = _line_at(lines, b["t0"])         # the line playing as the later comes in (its step may have several)
        if at_exit < 0 or jb - at_exit > NEXT_LINES:
            continue                          # not the next picture of the same stretch: G26's own case
        said = _said_between(lines, e, b["t0"])
        why = _waived(reviews.get(a["id"]), ("G25",))
        out.append(finding("handover_gap", "G25 waived" if why else "G25 listed", e,
                           f"{a['id']} starts to leave at {tc(e)} (gone {tc(a['t1'])}) and {b['id']}, the next picture, "
                           f"comes in {gap:.2f} s later ({tc(b['t0'])}): the screen stands without either "
                           + (f"while \"{said[-80:]}\" is said" if said else "in that stretch")
                           + "; if the narration is still about it, hold it until the next comes in (until_word or "
                           "until_line, G25)" + (f" (waived: {why})" if why else ""),
                           id=a["id"], next=b["id"], gap=round(gap, 4), stop=False))
    return out


# ---------------------------------------------------------------------------------------------- G28's panel fit
RULE_PX = 2                      # tokens.json layout.panel.ruleWidthPx
PAD_X = {"term_chip": (16, 32),  # TermChip.tsx: padding 14px 32px 14px 16px
         "checklist": (36, 48),  # Checklist.tsx: 24px 48px 30px 36px
         "input_card": (36, 36),  # InputCard.tsx: 24px 36px
         "choice_panel": (46, 46),  # ChoicePanel.tsx: 34px 46px 38px
         "word_build": (32, 48),  # WordBuild.tsx (its word list; data mode 44 both sides)
         "count_up": (44, 44),   # CountUp.tsx: 22px 44px 26px (its stacked layout)
         "mini_diagram": (30, 30),  # MiniDiagram.tsx: 18px 30px
         "flip_card": (40, 40),  # FlipCard.tsx: 22px 40px 30px
         "source_flow": (36, 36)}  # SourceFlow.tsx: 24px 36px
NOT_PANELS = ("chapter_card", "aside")   # a full-frame card (G20), a picture card (G36's, not G28's)
PANEL_MIN_PX = (160, 60)         # a panel at least this wide and tall (output px)
OPAQUE = 200                     # alpha this or more: the panel (its shadow is fainter)
FILL_SHARE = 0.35                # a panel: at least this share of its opaque pixels within FILL_TOL of its fill
FILL_TOL = 14
INK_DIFF = 60                    # a pixel this far from the fill (its largest channel difference) is ink
EDGE_PX = 16                     # the rule and the rounded corner (radius 14 + the 2 px rule) kept out of the ink
INK_SLACK_PX = 11                # ink is narrower than the text's advance by its glyphs' side bearings: on the 12 body
#                                  term chips of 13 to 22 (sized by textfit, R409), the empty width measured here ran
#                                  -13 to +11 px from textfit's own (median +2); the most it ran over is allowed


def _components(mask, q=4):
    """Connected regions of a boolean mask, found on a grid q px a cell: [(x0, y0, x1, y1)] in full px (inclusive
    ends), each the bounding box of one region."""
    h, w = mask.shape
    g = mask[: h - h % q, : w - w % q].reshape(h // q, q, w // q, q).mean(axis=(1, 3)) >= 0.5
    seen = np.zeros_like(g, dtype=bool)
    boxes = []
    H, W = g.shape
    for y, x in zip(*np.nonzero(g)):
        if seen[y, x]:
            continue
        stack, seen[y, x] = [(y, x)], True
        y0 = y1 = y
        x0 = x1 = x
        while stack:
            cy, cx = stack.pop()
            y0, y1, x0, x1 = min(y0, cy), max(y1, cy), min(x0, cx), max(x1, cx)
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < H and 0 <= nx < W and g[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        boxes.append((x0 * q, y0 * q, x1 * q + q - 1, y1 * q + q - 1))
    return boxes


def panels_of(rgba):
    """The text panels in an overlay's still (an RGBA array): [{"box": (x0, y0, x1, y1) the panel's opaque extent,
    "fill": its colour, "ink": (x0, x1) the ink's columns or None}]."""
    a = rgba[..., 3]
    rgb = rgba[..., :3].astype(int)
    opaque = a >= OPAQUE
    out = []
    H, W = opaque.shape
    for (x0, y0, x1, y1) in _components(opaque):
        x0, y0, x1, y1 = max(0, x0 - 4), max(0, y0 - 4), min(W - 1, x1 + 4), min(H - 1, y1 + 4)   # the grid's cell
        sub = opaque[y0:y1 + 1, x0:x1 + 1]                                    # left out an edge under half its own
        ys, xs = np.nonzero(sub)
        if not len(xs):
            continue
        bx0, bx1, by0, by1 = x0 + xs.min(), x0 + xs.max(), y0 + ys.min(), y0 + ys.max()
        if bx1 - bx0 + 1 < PANEL_MIN_PX[0] or by1 - by0 + 1 < PANEL_MIN_PX[1]:
            continue
        px = rgb[by0:by1 + 1, bx0:bx1 + 1][opaque[by0:by1 + 1, bx0:bx1 + 1]]
        fill = Counter(map(tuple, (px // 4 * 4).tolist())).most_common(1)[0][0]
        fill = np.array(fill) + 2
        if (np.abs(px - fill).max(axis=1) <= FILL_TOL).mean() < FILL_SHARE:
            continue                                  # not one colour: a picture, not a panel
        ix0, ix1, iy0, iy1 = bx0 + EDGE_PX, bx1 - EDGE_PX, by0 + EDGE_PX, by1 - EDGE_PX
        if ix1 <= ix0 or iy1 <= iy0:
            continue
        inner = rgb[iy0:iy1 + 1, ix0:ix1 + 1]
        ink = (np.abs(inner - fill).max(axis=2) > INK_DIFF) & opaque[iy0:iy1 + 1, ix0:ix1 + 1]
        cols = np.nonzero(ink.any(axis=0))[0]
        out.append({"box": (int(bx0), int(by0), int(bx1), int(by1)), "fill": tuple(int(c) for c in fill),
                    "ink": (int(ix0 + cols.min()), int(ix0 + cols.max())) if len(cols) else None})
    return out


def panel_empty(p, pad):
    """A panel's px left empty past its ink inside its padding: (empty px, inside px, ink px)."""
    x0, _, x1, _ = p["box"]
    inside = (x1 - x0 + 1) - 2 * RULE_PX - pad[0] - pad[1]
    ink = p["ink"][1] - p["ink"][0] + 1
    return inside - ink, inside, ink


def still_of(round_dir, ly, review=None):
    """The round's mid-hold still of a piece's overlay alone (checks/<key>/raw_hold.png): its library version's, else
    its one built version's; None when there is none (or several, none of them the library's)."""
    d = Path(round_dir) / "checks"
    lib = d / f"{ly['id']}.lib" / "raw_hold.png"
    if lib.exists():
        return lib
    got = sorted(p for p in d.glob(f"{ly['id']}.*/raw_hold.png"))
    return got[0] if len(got) == 1 else None


def check_panel_fit(layers, round_dir, reviews=None, empty_max=None):
    """G28: each text panel of the body's overlays fits its text, on the round's stills (listed)."""
    from PIL import Image
    from pipeline.edit import textfit
    from pipeline.edit.checks import full_frame
    limit = (textfit.EMPTY_MAX if empty_max is None else empty_max) + INK_SLACK_PX
    reviews = reviews or {}
    out, unknown = [], []
    for ly in layers or []:
        if full_frame(ly) or ly.get("layout") in NOT_PANELS or ly.get("art"):
            continue
        pad = PAD_X.get(ly.get("layout"))
        if pad is None:
            unknown.append(ly["id"])
            continue
        still = still_of(round_dir, ly, reviews.get(ly["id"])) if round_dir else None
        if still is None:
            out.append(finding("panel_fit", "G28 not run listed", ly.get("t0"),
                               f"panel_fit not run for {ly['id']}: the round keeps no mid-hold still of it "
                               "(checks/<id>.<version>/raw_hold.png from overlay_review.py check)", id=ly["id"]))
            continue
        rgba = np.array(Image.open(still).convert("RGBA"))
        for p in panels_of(rgba):
            if p["ink"] is None:
                continue
            empty, inside, ink = panel_empty(p, pad)
            if empty <= limit:
                continue
            why = _waived(reviews.get(ly["id"]), ("G28",))
            out.append(finding("panel_fit", "G28 waived" if why else "G28 listed", ly.get("t0"),
                               f"{ly['id']} ({ly.get('layout')}): its panel at x {p['box'][0]} to {p['box'][2]} leaves "
                               f"{empty} px of its {inside} px inside empty past its text ({empty / inside:.0%}; its "
                               f"ink {ink} px wide): a panel fits its text, its longest line plus its padding (G28, "
                               f"R409; textfit's limit {limit - INK_SLACK_PX} px past the text)"
                               + (f" (waived: {why})" if why else ""),
                               id=ly["id"], empty_px=int(empty), inside_px=int(inside), still=str(still), stop=False))
    if unknown:
        out.append(finding("panel_fit", "G28 not run listed", None,
                           f"panel_fit not measured for {', '.join(unknown)}: no side padding known for their layout "
                           "(PAD_X); the reviewer looks at them (G28)"))
    return out


# ------------------------------------------------------------------------------------------------- the round
def round_dir(run, plan, review=None):
    """The overlay round the checks read (checks.review_layers' choice): `review`, else the newest round in the run
    timed on this plan; None when none fits."""
    import re
    from pipeline.config import ROOT, run_path
    from pipeline.edit.checks import _timing_sig
    run, sig = Path(run), _timing_sig(plan)
    if review:
        return Path(review) if Path(review).is_absolute() else ROOT / review
    num = lambda p: int(m.group(1)) if (m := re.search(r"_r(\d+)$", p.name)) else -1
    for r in sorted(run.glob("overlays_review_r*"), key=num, reverse=True):
        rp = r / "round.json"
        if not (r / "cards.json").exists() or not rp.exists():
            continue
        sp = run_path(json.loads(rp.read_text(encoding="utf-8"))["source_round"]) / "edit_plan.json"
        if sp.exists() and _timing_sig(json.loads(sp.read_text(encoding="utf-8"))) == sig:
            return r
    return None


def reviews_of(round_dir_):
    """Each piece's review block from a round's cards.json (its waivers), by id."""
    if not round_dir_ or not (Path(round_dir_) / "cards.json").exists():
        return {}
    cards = json.loads((Path(round_dir_) / "cards.json").read_text(encoding="utf-8"))
    return {c["layer"]["id"]: c.get("review") or {} for c in cards}


def run(plan, layers, want=NAMES, round_dir=None, by_id=None, reviews=None):
    """The checks `want` asks for (NAMES), each a listing. layers: the overlay round's picked track (and the plan's own
    compositions), or None when no round fits this plan (finished_hold then measures the plan's own overlays and the
    marks; the other two say they weren't run); round_dir: the round's folder (panel_fit's stills; its cards.json's
    waivers when `reviews` isn't given); by_id: the steps by id (a mark's lint); reviews: each piece's review block."""
    if reviews is None:
        reviews = reviews_of(round_dir)
    own = [o for o in plan.get("overlays") or [] if o.get("plan_overlay")]
    found = []
    for name in NAMES:
        if name not in want:
            continue
        rule = {"finished_hold": "T7", "handover_gap": "G25", "panel_fit": "G28"}[name]
        if layers is None and name != "finished_hold":
            found.append(finding(name, f"{rule} not run listed", None, f"{name} not run: no overlay round's layers were "
                                 "read (a round timed on this plan)"))
            continue
        try:
            if name == "finished_hold":
                found += check_finished_hold(plan, own if layers is None else layers, by_id, reviews)
            elif name == "handover_gap":
                found += check_handover_gap(plan, layers, reviews)
            else:
                if round_dir is None:
                    found.append(finding(name, "G28 not run listed", None, "panel_fit not run: no overlay round's "
                                         "folder (its stills) was given"))
                    continue
                found += check_panel_fit(layers, round_dir, reviews)
        except Exception as e:                       # noqa: BLE001 (one check's fault lists that check)
            found.append(finding(name, f"{rule} not run listed", None, f"{name} not run: {type(e).__name__}: "
                                 f"{str(e)[-200:]}"))
    return found
