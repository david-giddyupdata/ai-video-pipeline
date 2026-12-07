"""Checks from David's review of 2026-12-03 (research/reviews/qs27_david_20261203/REVIEW.md), built by job K4 of the
Quick Sight 2027 batch (research/qs2027/K4/DONE_K4.md says why the older checks let each of his notes through).

    python -X utf8 -m pipeline.edit.checks_r643 runs/<run_id> [--plan=<edit_plan.json>] [--only=<name>,...]
                                               [--out=<folder for frames and the report>]

  named_mark   R643  notes 1, 2, 9, 12, 18, 19 (and 12-02's 4, 6, 10, 11): a thing on screen the line names, with no
                     mark on it while it is said, STOPS the round. Two readings, one finding a clause:
                     (a) a name the clause says (the step's labels, a quoted term, a capitalised word run with the
                     words after it the screen shows with it, "New dashboard"; the noun after "every", "each" or "all"
                     when it heads its phrase, "every category is back") that OCR reads on the recording at its word or
                     as the clause ends, and that no mark points at while its sentence plays: a box (or a highlight's
                     lit region) over it, or an arrow whose head is by it. A mark drawn in the clause on something else
                     doesn't count (note 12: the arrow at the sheet's title as "every category" is said; note 18: the
                     window's title boxed, the tab it names not). Values named one by one (two or more names in the
                     line) each take the mark drawn in turn as it is named, before the next name's word, when the mark
                     lines up with the value's label (an arrow to its bar in the label's row or column, a box in its
                     row): a bar's arrow, not its axis label. A name said again while the mark that pointed at it is
                     still up, "Aggregation says Custom" with the box on Custom by its label, the click target a click
                     in the last NAMED_CLICK_BACK_S hit (its ring and mark showed it), a name pointed at earlier in the
                     same place, a landmark ("next to the X"), a sentence's lone first word ("Dashboards hide the
                     navigation") and text the step types are left out.
                     (b) the clause kinds checks_called.called_out reads for what has no text of its own: a window
                     or editor opens, a visual is described, something new appears (note 2: "the new visual becomes
                     an empty waterfall chart"), with no mark drawn in the clause (the click's own mark and the
                     camera's framing don't count; a mark drawn after the step's click, or added for the line, does;
                     "lands on" a page is the whole page, no new thing).
                     Instructions ("I'll click ..."), conditions, negatives and general statements are left out.
                     Waived with the reason in the step's `lint` ({"R643": "..."}) or a `not_pointed` phrase; listed,
                     not a stop, on a video David passed (checks.passed_video).
                     K4's proposal 5 (job L5; MATCH_L5, False gives K4's matching): (a) a not_pointed phrase waives
                     the one name it holds (or that holds it), not every name in its clause; (b) a name is on screen
                     only where OCR shows it as a whole label somewhere (whole_label: no word runs on from it, an
                     icon read as a short token is no word, a bracketed tail is allowed), a mark on any of its places
                     still pointing at it; a label or quoted term whole, never a piece; a set noun never a structural
                     word ("every row", GENERIC_SET), an all-caps label or a field under one (in_well: the ROWS
                     well's Category); (c) a capitalised name never matches lower-case text, nor a label the line says
                     as a plain word ("show profit"); (d) a capitalised name never runs on into lower-case words that
                     end on a joining word ("Category and", "Profit in").
  panel_caption R650 note 20: a caption cue over a side panel (a whole that names a pane or panel, or stands tall and
                     narrow at the recording's left or right edge; run down to the frame's bottom) while a line of a
                     step that works in it plays (the step that opens it, then each next step whose click targets and
                     marks lie in it, lines-only steps between them), PANEL_COVER_PX wide or more, when one of the
                     planner's caption spots (R521's three- and four-line side wraps too) stays clear of the panel,
                     the marks up and the planner's own keep-outs through the cue. STOPS the round (R650_STOP; quiet
                     on passed 08 and 12); listed on a passed video; waived by the step's `lint` {"R650": "..."}.
                     K4's proposal 5 (e) (job L5; LIST_PANELS): a list or table the line names as where it clicks
                     ("In the list of saved analyses, I'll click ...": 20's r7) is a panel too, while that sentence
                     is said until the click has rung (list_panels: the click's column, a row above, ten below).
  click_hold   R651  notes 6, 17: a click whose picture moves on before its ring has gone and HOLD_AFTER_RING_S more
                     (ClickRing: grows 0.35 s, fades 0.3 s, cut at the click's `until`): the pointer's move off the
                     click point, the camera's move that carries the point (CLICK_HOLD_MOVE_PX on the screen), or a
                     cut (a dissolve or swipe isn't counted). The whole ring unless the step's ring_until ends it.
                     Fixed by the step's
                     click_hold_s (job K2). Listed.
  name_gap     R653  note 10: a gap over NAME_GAP_S between two words of a name in a line's voice, as played (the
                     silence measured on the voice clip, plus a beat the edit put in): the step's labels of two words
                     or more and runs of two or more capitalised words ("Group by", "Category Detail"), with the UI noun
                     after them ("well", "pane"); never across a sentence's, a list's or a clause's break. Listed.

  mark_edge    R661  note 29 (David's 12-03 evening review, 18 at 2:28.4; job L2): a box whose drawn outline (the stroke
                     centred on the box, under the plan's own camera: camera.ts's clamped centre) runs within EDGE_PX
                     of the frame's edge, or off it, for EDGE_MIN_S or more while it shows (from its draw's end to its
                     fade's start). Each says whether the box sits at the recording's own edge (or the page's top),
                     where no camera move adds a margin, or the camera cuts it (ease out, R661). Listed.
                     K4's proposal 3 (job L5): a box's outline or a highlight's lit region (its extra holes too) that
                     the camera shows less than whole (off the frame on a side where the recording shows it) for
                     EDGE_CUT_STOP_S or more from its draw's end to its fade's start STOPS the round
                     (EDGE_CUT_STOP; a shorter cut, the camera passing, is
                     listed); waived by the step's lint {"R661": "..."}, listed on a video David passed or for a
                     frame_box mark. A highlight is measured only where the recording shows its lit region.
  cue_moved    K4.8  K4's proposal 8 (job L5; 20's p1.02 moved onto the list when R651 held p1.01 a frame longer): a
                     cue whose corner, lines or cut (its words, or its time in its line by CUE_TIME_S) differs from
                     the last round's (the run's newest other layers_rN plan, or AIDV_CUE_BASE) when its step didn't
                     change (the steps' fingerprints, pipeline.edit.surgical, when the last round has them; else its
                     line and the corner its step asks for are the same, and the finding says so). Listed.

A check that raises gives "<rule> not run" (a stop for R643 unless the video was passed, a listing for the rest).
"""
import hashlib
import json
import math
import os
import re
import sys
from pathlib import Path

from pipeline.config import ROOT
from pipeline.edit import camera as cam
from pipeline.edit import checks_called as cc
from pipeline.edit import linecheck as lc
from pipeline.edit.checks import (NAMED_IGNORE, STARTERS, _norm, _screen_box, cue_box, find_on_screen, finding,
                                  passed_video)

NAMES = ("named_mark", "panel_caption", "click_hold", "name_gap", "mark_edge", "cue_moved")
RULES = {"named_mark": "R643", "panel_caption": "R650", "click_hold": "R651", "name_gap": "R653",
         "mark_edge": "R661", "cue_moved": "K4.8"}


def tc(t, fps=30):
    if t is None:
        return None
    f = int(round(t * fps))
    return f"{f // (3600 * fps):02d}:{f // (60 * fps) % 60:02d}:{f // fps % 60:02d}:{f % fps:02d}"


# ------------------------------------------------------------------------------------------------------ named_mark
NAME_LEAD_S = 0.3            # a name's frame is read this long after its first word starts (checks.NAME_LEAD_S) ...
END_LAG_S = 0.3              # ... and this long after its clause's last word ends (what a click brings up)
MARK_LATE_S = 0.5            # a mark drawn up to this long after the sentence ends still points at what it named
MARK_FADED_S = 0.05          # a mark fading this long before the name's word is no longer on it (checks.points_at)
BOX_PAD = 10                 # px (output): a box's stroke and a little round it
BOX_SHARE = 0.4              # a box points at a name when it covers this share of the name's OCR box ...
ARROW_REACH = 40             # ... an arrow when its head is this near the name's box (output px)
MIN_READ_PX = 12             # R81: text under this on the output isn't readable, so isn't "on screen"
NAMED_CLICK_BACK_S = 6.0     # a name in the place a click hit this recently was pointed at by that click
SAME_PLACE_PX = 30           # recording px: a name pointed at earlier within this of the same place is a repeat
MAX_RUN = 4                  # words a name may run to past its capitalised first word ("New dashboard", "Group by")
LANDMARK = re.compile(r"(?:next to|to the (?:right|left) of|(?:right|left) of|beside|below|above|under|underneath|"
                      r"near|at the (?:top|bottom) of|on the (?:right|left) of)\s+(?:the\s+)?$", re.I)
SET_RE = re.compile(r"\b(?:every|each|all(?: of)?(?: the| its| their)?|both)\s+([a-z][\w-]+)", re.I)
SET_NEXT = set("is are was were in on of back now with that has have shows show from stays stay and or gets get goes "
               "go appears appear keeps keep changes change turns turn still here there below above at to by for "
               "its their lists list sits sit".split())
SAYS_RE = re.compile(r"^\s*(?:now |already |still |also )?(?:says|shows|reads|is set to|reads as)\b", re.I)
QUOTE_RE = re.compile(r"[\"“]([^\"”]{2,40})[\"”]")
STOP_WORDS = ({w.lower() for w in cc.ITEM_STOP} | STARTERS | {"i", "i'll", "i'm", "we've", "let's", "ok", "okay"}
              ) - {"sales", "profit"}
DOES_RE = re.compile(r"^(?:and |then |so |now )*(?:also )?(?:click|double-click|right-click|choose|pick|select|type|"
                     r"press|drag|drop|open|expand|check|uncheck|clear|enter|paste|set|turn|switch|rename|name|close|"
                     r"go|scroll|hover|point)\b", re.I)        # an instruction's second verb, its "I'll" before the comma
GENERAL_B = re.compile(r"^(?:and |but |so )?(?:a|an)\s|\b(?:mostly|usually|often|generally|typically)\b", re.I)
SKIP_CLAUSE = re.compile(r"^(?:here is|here's|that's|this is how|so far|to recap|in this video|in short|recap|"
                         r"your goal|your turn|try it|on your own)\b", re.I)


def _words(text):
    """[(word as written, char start, char end)] of a clause."""
    return [(m.group(0), m.start(), m.end()) for m in re.finditer(r"\+?[\w][\w'&+./-]*", text)]


def _cap(w):
    """A word of a capitalised name: an upper-case or digit start ("Office", "2023", "+Add"), never "I"."""
    b = w.strip(".,;:!?'\"()")
    return bool(b) and (b[0].isupper() or b[0].isdigit() or (b[0] == "+" and len(b) > 1)) and b not in ("I", "I'll")


def _brk(ws, j):
    """A break after word j: a comma, colon or other mark between it and the next word (the gap is more than one
    space; _words drops the mark), or a period on the word itself."""
    return j + 1 >= len(ws) or ws[j + 1][1] - ws[j][2] > 1 or ws[j][0].endswith(".")


def _run_len(ws, i):
    """How many words from i make one capitalised run ("Category Detail" in "the Category Detail dashboard"): the
    run ends at a lower-case word or at a break."""
    n = 1
    while i + n < len(ws) and _cap(ws[i + n][0]) and not _brk(ws, i + n - 1):
        n += 1
    return n


def name_candidates(ctext, labels):
    """[(start word index, max words, kind)] where a name may start in a clause: a label (its words), a quoted term,
    a capitalised word that isn't a sentence starter and doesn't sit inside a capitalised run (the run's first word
    is the candidate: "Filled Map", not "Map"), the noun after every/each/all."""
    ws = _words(ctext)
    out = []
    low = ctext.lower()
    for lb in labels or []:
        for m in re.finditer(r"(?<![\w+])" + re.escape(lb.lower()) + r"(?![\w])", low):
            if not same_caps(lb, ctext[m.start():m.end()]):
                continue                          # (c) "region" in the line is the word, not the label Region
            i = next((k for k, w in enumerate(ws) if w[1] <= m.start() < w[2]), None)
            if i is not None:
                out.append((i, max(1, len(_words(lb))), "label"))
    for m in QUOTE_RE.finditer(ctext):
        i = next((k for k, w in enumerate(ws) if w[1] >= m.start(1)), None)
        if i is not None:
            out.append((i, len(_words(m.group(1))), "quoted"))
    for i, (w, a, b) in enumerate(ws):
        bare = w.strip(".,;:!?'\"")
        if not bare or not (bare[0].isupper() or (bare[0] == "+" and len(bare) > 1)):
            continue
        if bare.lower() in STOP_WORDS and not re.fullmatch(r"[A-Z]{2,}\d*|\w*[\d_]\w*", bare):
            continue
        if bare.lower() in ("quick", "sight") or bare == "I":
            continue
        prev = ws[i - 1][0] if i else ""
        if prev and _cap(prev) and not _brk(ws, i - 1) \
                and prev.strip(".,;:!?'\"()").lower() not in STOP_WORDS | {"quick", "sight"}:
            continue                              # inside a run: its first word is the candidate
        out.append((i, max(MAX_RUN, _run_len(ws, i)), "name"))
    for m in SET_RE.finditer(ctext):
        i = next((k for k, w in enumerate(ws) if w[1] == m.start(1)), None)
        nxt = ws[i + 1][0].lower() if i is not None and i + 1 < len(ws) else ""
        if i is not None and MATCH_L5 and _sing(ws[i][0]) in GENERIC_SET:
            continue                              # (b) "every row": the table's rows, not a header named Rows
        if i is not None and (not nxt or ws[i][0].endswith(".") or ctext[ws[i][2]:ws[i][2] + 1] in tuple(",;:!?")
                              or nxt in SET_NEXT):
            out.append((i, 1, "set"))             # "every category is back", not "each source value"
    return ws, out


def _sing(w):
    w = _norm(w)
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    return w


def find_name(ws, i, most, kind, seen):
    """The longest name starting at word i (at most `most` words, never across a comma) that the OCR words `seen`
    show, with its boxes: (name, [box]) or None. A set noun matches one OCR word, plural or singular."""
    if kind == "set":
        n = _sing(ws[i][0])

        def alone(w):                                 # no other OCR word just before or after it on its row
            return not any(o is not w and abs((o[2] + o[4] / 2) - (w[2] + w[4] / 2)) < w[4] / 2
                           and (0 <= o[1] - (w[1] + w[3]) <= 0.8 * w[4] or 0 <= w[1] - (o[1] + o[3]) <= 0.8 * w[4])
                           for o in seen)
        hits = [(w[1], w[2], w[1] + w[3], w[2] + w[4]) for w in seen if _sing(w[0]) == n and len(n) >= 3
                and alone(w) and not (MATCH_L5 and (_caps(w[0]) or in_well(w, seen)))]
        return (ws[i][0].strip(".,;:!?"), hits) if hits else None
    run = _run_len(ws, i)
    least = run if kind == "name" else (most if MATCH_L5 else 1)   # a capitalised run whole, or more, never a piece
    for k in range(min(most, len(ws) - i), least - 1, -1):         # of it; a label or quoted term whole (L5)
        part = ws[i:i + k]
        if any(_brk(ws, j) for j in range(i, i + k - 1)):
            continue
        name = re.sub(r"['’]s$", "", " ".join(w[0] for w in part).strip(".,;:!?'\""))   # Furniture's bar
        if len(_norm(name)) < 3 or name.lower() in NAMED_IGNORE:
            continue
        hits = [h for h in find_on_screen(name, seen) if h[3] - h[1] >= MIN_READ_PX]
        if MATCH_L5:                              # (b): on screen only as a whole label somewhere; a mark on any
            whole = [h for h in hits if whole_label(h, seen)]               # of its places still points at it
            joined = kind == "name" and k > run and part[-1][0].strip(".,;:!?'\"").lower() in JOIN_END
            if not whole and (said_as_thing(ws, i + k) or (kind in ("label", "quoted") and k >= 2)
                              or (joined and dangles(ws, i + k - 1))):
                whole = [h for h in hits if whole_label(h, seen, lead=True)]   # a label's first words: "A Date format
                #   link", a label of two words or more the step's data or a quote gives, "open Group by and choose"
                #   (second R108 pass; third: never one word, "Remove" is no "Remove calculation")
            if joined and not whole:
                continue                          # (d) "Category and", "Profit in": not a name, unless on screen
            hits = whole + [h for h in hits if h not in whole] if whole else []   # whole ("Save as", "Group by")
        if hits:
            return name, hits
    return None


THING_NOUN = re.compile(r"^(?:link|option|checkbox|check|toggle|setting|heading|title|item|entry)s?$", re.I)


def said_as_thing(ws, j):
    """(b) The line calls the words before word j a thing's name: a UI noun follows them in the clause ("A Date
    format link appears", "The Group by well holds Region"), so the first words of a longer label on screen are
    what it means ("Date format is set to ..."). "and Remove is at the bottom" has none."""
    if j >= len(ws) or _brk(ws, j - 1):
        return False
    w = ws[j][0].strip(".,;:!?'\"")
    return bool(UI_NOUN.match(w) or THING_NOUN.match(w))


DANGLE_NEXT = set("and or to then is are now so".split())
DANGLE_JOIN = set("by of to in for on per as at from with".split())   # the labels that end in one: Group by, Sort by,
#                                     Applied to, Show as, Open in, Calculate as (third R108 pass: never and/is/the)


def dangles(ws, j):
    """(d, second R108 pass) The joining word j ends a label's name in the line, not a phrase: a preposition (third
    pass: "Sales and then Profit", "Profit is now" are no labels) with a break after it or a clause word next ("I'll
    open Group by and choose Region", "Under Group by, I'll", "set Sort by to Sales"). "Profit in place of", "Profit
    in the chart", "Category and Sub-Category" go on into what the word joins."""
    if ws[j][0].strip(".,;:!?'\"").lower() not in DANGLE_JOIN:
        return False
    return _brk(ws, j) or ws[j + 1][0].strip(".,;:!?'\"").lower() in DANGLE_NEXT


# K4's proposal 5 (job L5): what a name is matched against. MATCH_L5 False gives K4's matching.
MATCH_L5 = True
GENERIC_SET = set("row column cell value field bar point line slice mark item record entry dot bubble label number "
                  "total result one thing".split())          # (b) "every row": the table's, never a header or field
JOIN_END = set("and or in of to the a an with for on at by from as is are its their this that".split())
WELL_ABOVE_ROWS = 6          # (b) a field chip: an all-caps well label (ROWS, COLUMNS) this many of its heights above
WELL_COL_PX = 40             # ... and this near its left edge


def _caps(w):
    b = re.sub(r"[^A-Za-z]", "", str(w))
    return len(b) >= 3 and b.isupper()


def _wordish(t):
    """An OCR token that is a word, not an icon read as letters ("ZI", "v", "a", "0110"): three letters or more."""
    return len(re.sub(r"[^A-Za-z]", "", str(t))) >= 3


def whole_label(h, seen, lead=False):
    """(b) The OCR box h (output px) is a whole label: no word runs on from it on its row (within 0.8 of its height,
    through at most two short tokens: "Date format is set", "Add a dimension"), bar a bracketed tail ("Sales (Sum)",
    "ROWS (2)"). An icon read as a short token ("ZI" before Properties, "v" after a sheet's tab) is no word. "this" in
    "Only this visual", "Remove" in "Remove calculation", "Profit by" in "Sum of Profit by Sub-category" are pieces.
    lead: its first words will do (no word before it on its row), for a name the line calls a thing (said_as_thing)."""
    x0, y0, x1, y1 = h
    ht, cy = y1 - y0, (y0 + y1) / 2
    row = [o for o in seen if abs((o[2] + o[4] / 2) - cy) < ht / 2 and not (o[1] >= x0 - 2 and o[1] + o[3] <= x1 + 2)]

    def runs_on(edge, right):
        for _ in range(3):
            near = [(o[1] - edge if right else edge - (o[1] + o[3]), o) for o in row]
            near = [(g, o) for g, o in near if 0 <= g <= 0.8 * ht]
            if not near:
                return False
            o = min(near, key=lambda x: x[0])[1]
            if right and str(o[0]).startswith("("):
                return False                      # a bracketed tail: "Sales (Sum)", "ROWS (2)"
            if _wordish(o[0]):
                return True
            edge = o[1] + o[3] if right else o[1]
        return False

    bracketed = any(str(o[0]).startswith("(") and abs(o[1] - x0) <= 2 and abs((o[2] + o[4] / 2) - cy) < ht / 2
                    for o in seen)                # "(Custom)" in "DynamicMeasure (Custom)": the chip's own label,
    return (lead or not runs_on(x1, True)) and (bracketed or not runs_on(x0, False))   # whole on its bracket's side


def in_well(w, seen):
    """(b) An OCR word under an all-caps well label in its column (ROWS (2) over Category, Sub-Category): a field
    in a field well, which a set noun ("each category") never names."""
    x0, y0, h = w[1], w[2], w[4]
    return any(o is not w and _caps(o[0]) and len(re.sub(r"[^A-Za-z]", "", str(o[0]))) >= 4
               and abs(o[1] - x0) <= WELL_COL_PX and 0 < y0 - o[2] <= WELL_ABOVE_ROWS * h for o in seen)


def same_caps(label, said):
    """(c) The line says the label with its capitals: each word the label starts upper-case starts upper-case there."""
    if not MATCH_L5:
        return True
    return all(not (a[:1].isupper() and b[:1].islower()) for a, b in zip(label.split(), said.split()))


def waives(phrase, name):
    """(a) A step's not_pointed phrase waives the one name it holds (or that holds it), not every name in its clause:
    the name's words in the phrase, or the phrase's in the name, plural or singular."""
    if not MATCH_L5:
        return True
    a = [_sing(t) for t in re.findall(r"[\w]+", phrase) if _norm(t)]
    b = [_sing(t) for t in re.findall(r"[\w]+", name) if _norm(t)]
    sub = lambda x, y: bool(x) and any(y[i:i + len(x)] == x for i in range(len(y) - len(x) + 1))
    p = [_norm(t) for t in re.findall(r"[\w]+", phrase) if _norm(t)]
    run = lambda n: any("".join(p[i:j]) in (n, _sing(n)) for i in range(len(p)) for j in range(i + 1, len(p) + 1))
    return sub(b, a) or sub(a, b) or run(_norm(name))   # run: "subcategory" for Sub-category, never "summary" for Sum


def _src(keys, t, b, W, H):
    s, cx, cy = cam.cam_at(keys, t, W, H)
    return ((b[0] - W / 2) / s + cx, (b[1] - H / 2) / s + cy, (b[2] - W / 2) / s + cx, (b[3] - H / 2) / s + cy)


def _inter(a, b):
    return max(0.0, min(a[2], b[2]) - max(a[0], b[0])) * max(0.0, min(a[3], b[3]) - max(a[1], b[1]))


def _dist(p, b):
    dx = max(b[0] - p[0], 0, p[0] - b[2])
    dy = max(b[1] - p[1], 0, p[1] - b[3])
    return math.hypot(dx, dy)


def points_at(m, hit, t, keys, W, H):
    """Mark m points at the name's OCR box `hit` (output px on the frame at edit time t): a box or highlight region
    covering BOX_SHARE of it, or an arrow whose head is within ARROW_REACH of it."""
    if m.get("kind") == "arrow":
        hx, hy = cam.to_screen(keys, t, (m["to"]["x"], m["to"]["y"]), W, H)
        return _dist((hx, hy), hit) <= ARROW_REACH
    area = max(1.0, (hit[2] - hit[0]) * (hit[3] - hit[1]))
    for e in [m] + [{**m, **x} for x in m.get("extra") or []]:
        sb = _screen_box(keys, t, cc._mark_box(e), W, H, pad=BOX_PAD)
        if _inter(sb, hit) >= BOX_SHARE * area:
            return True
    return False


ROW_NEAR_X_PX = 300                                  # a value's box this near its label across
LINE_UP_PX = 15             # recording px: a value's mark lines up with its label this near (its row or column)
ROW_GROW_PX = 20             # a box's row, grown this much (a well's label sits just above its box)
FIELD_NEAR_PX = 80           # a field's box this near its label: "Aggregation says Custom", the box on Custom


def lined_up(m, r):
    """A mark for a value named in a list lines up with the value's label r (recording box): an arrow across to a
    horizontal bar in the label's row, an arrow down to a column's top in the label's column, a box or highlight in
    the label's row (a table's row, a well under its label). Not a mark on something else drawn as it is named."""
    if m.get("kind") == "arrow":
        (fx, fy), (hx, hy) = (m["from"]["x"], m["from"]["y"]), (m["to"]["x"], m["to"]["y"])
        if abs(hx - fx) >= abs(hy - fy):
            return r[1] - LINE_UP_PX <= hy <= r[3] + LINE_UP_PX
        return r[0] - LINE_UP_PX <= hx <= r[2] + LINE_UP_PX
    cy = (r[1] + r[3]) / 2                            # in its row, and near it across (another chart's row at the
    return any(b[1] - ROW_GROW_PX <= cy <= b[3] + ROW_GROW_PX   # same height doesn't count, Opus review S5)
               and max(b[0] - r[2], 0, r[0] - b[2]) <= ROW_NEAR_X_PX
               for b in [cc._mark_box(m)] + [cc._mark_box({**m, **x}) for x in m.get("extra") or []])


def near_field(m, r):
    """A box on a field's value lies this near the field's label r (recording box)."""
    b = cc._mark_box(m) if m.get("kind") != "arrow" else (m["to"]["x"], m["to"]["y"], m["to"]["x"], m["to"]["y"])
    dx = max(b[0] - r[2], 0, r[0] - b[2])
    dy = max(b[1] - r[3], 0, r[1] - b[3])
    return math.hypot(dx, dy) <= FIELD_NEAR_PX


def _ocr_cached(fdir, paths):
    """{frame name: OCR words} for the frames asked for, read once: k4_ocr.json in the frames' folder keeps each
    frame's words by name (the name carries its time, the folder the camera and cuts), so a plan-try, the precheck and
    the line check OCR only the frames no earlier call read (Opus review S2)."""
    import shutil
    cache_p = Path(fdir) / "k4_ocr.json"
    try:
        cache = json.loads(cache_p.read_text(encoding="utf-8")) if cache_p.exists() else {}
    except ValueError:
        cache = {}
    missing = [Path(q) for q in paths if Path(q).name not in cache and Path(q).exists()]
    if missing:
        tmp = Path(fdir) / "_k4_new"
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        for q in missing:
            shutil.copy2(q, tmp / q.name)
        got = lc.ocr(tmp)
        shutil.rmtree(tmp, ignore_errors=True)
        for q in missing:
            cache[q.name] = got.get(q.name) or []
        cache_p.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    return {Path(q).name: [tuple(w) for w in cache.get(Path(q).name) or []] for q in paths}


def _frames_dir(out, plan, tag):
    sig = hashlib.sha256(json.dumps([plan["camera"], plan["segments"]], sort_keys=True).encode()).hexdigest()[:10]
    return Path(out) / f"{tag}_{sig}"


def _plan_clauses(plan, by_id, words_of=None):
    """[(narration entry, step, sentence, (s0, s1), clause, i0, i1, words, at)] for every clause the checks read."""
    out = []
    for n in plan.get("narration") or []:
        sid = n["step"]
        st = by_id.get(sid) or {}
        if st.get("card_s") and not st.get("card_until"):
            continue                                  # a chapter card's line names nothing on screen
        text, ws, at = (words_of or cc.played)(n)
        if not ws:
            continue
        first = 0
        if st.get("card_s") and st.get("card_until"):
            first = next((i for i, w in enumerate(ws) if w["word"].strip(".,;:!?\"'") == st["card_until"]), 0)
        for sent, cl in cc.clauses(text, ws):
            sp_all = [at[i] for _, i0, i1 in cl for i in range(i0, i1 + 1) if at[i] is not None]
            if not sp_all:
                continue
            s0, s1 = sp_all[0][0], sp_all[-1][1]
            for ctext, i0, i1 in cl:
                if i0 < first or not any(at[i] for i in range(i0, i1 + 1)):
                    continue
                out.append((n, st, sent, (s0, s1), ctext, i0, i1, ws, at))
    return out


TOLD_RE = re.compile(r"\b(?:I'll|I will|let's|we'll|we will)\s+\w+", re.I)   # "I'll find the globe ... and choose
#                                                  Filled Map", "let's try Office Supplies" (Opus review M2)


def _told(ctext):
    """A clause that tells what the narrator does ("I'll click ...", "and choose Table as its type", "let's try
    Office Supplies": its click's ring and mark show the thing), a condition, a general statement or the closing
    challenge: it names nothing to mark."""
    return bool(cc.INSTRUCTION_RE.search(ctext) or cc.CONDITION_RE.search(ctext) or cc.GENERAL_RE.search(ctext)
                or SKIP_CLAUSE.search(ctext) or DOES_RE.search(ctext) or TOLD_RE.search(ctext))


BRIEF_ZOOM_MIN = 1.05       # P1, W13: a brief step's close-in: the camera at least this far in as the name is said


def exempt(st, t, zoom, cards=None):
    """P1's kinds of name that need no mark, as the steps file and the overlay round tell them (job Q1; VIDEO_RULES
    P1: "waived per step today, to build from the steps file"): the reason, or None. A finding with one is waived with
    it (R643 waived, listed with the reason), never dropped. A repeat's choice (T10: the step's repeat_choice or
    repeat_of); a step said briefly because it was taught before, while the camera is closed in (W13: the step's
    `brief`, the zoom BRIEF_ZOOM_MIN or more); words said while a full-screen card or picture is wholly up (the overlay
    round's layer, checks.full_frame, from its t0 to its t1: the card gets its own marks, P17). The other kinds (a value
    read where the viewer already looks, a product named in an explanation) stay with the step's lint."""
    from pipeline.edit.checks import full_frame
    rep = st.get("repeat_choice") or st.get("repeat_of")
    if rep:
        return f"a repeat's choice, said briefly without marks; {rep} showed it marked (P1, T10)"
    if st.get("brief") and zoom is not None and zoom >= BRIEF_ZOOM_MIN:
        return f"said briefly, taught in full at {st['brief']}; the camera's close-in ({zoom:.2f}x) stands for the mark (P1, W13)"
    for ly in cards or []:
        if full_frame(ly) and ly.get("t0") is not None and t is not None and ly["t0"] <= t <= ly.get("t1", ly["t0"]):
            return f"said over the full-screen card {ly.get('id') or ly.get('layout')} (P1, P17: the card gets its own marks)"
    return None


def check_named_mark(run, plan, by_id, out_dir, words_of=None, ocr=None, passed=None, cards=None):
    """R643 (see the module's doc). ocr: a stand-in for linecheck.ocr (tests). passed: David passed the video (None:
    read the tracker). cards: the overlay round's layers (exempt's full-screen cards; None: none known)."""
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    marks = [m for m in (plan.get("marks") or {}).get("layers") or [] if "draw0" in m and "from" in m and "to" in m]
    clicks = sorted((plan.get("cursor") or {}).get("clicks") or [], key=lambda c: c["t"])
    targets = {}
    for t_ in plan.get("click_targets") or []:
        targets.setdefault(t_["step"], []).append(tuple(t_["box"]))
    approved = passed_video(plan) if passed is None else passed
    rows = []                                         # (clause row, ws, cands)
    times = set()
    for row in _plan_clauses(plan, by_id, words_of):
        n, st, sent, (s0, s1), ctext, i0, i1, ws, at = row
        if _told(ctext):
            continue
        labels = (st.get("narration") or {}).get("labels") or []
        cws, cands = name_candidates(ctext, labels)
        if not cands:
            continue
        span = [at[i] for i in range(i0, i1 + 1) if at[i] is not None]
        c_end = span[-1][1]
        tt = []
        for wi, _, _ in cands:                        # the clause's word i of the plan's words
            k = _clause_word(ws, i0, i1, ctext, cws[wi])
            tw = at[k][0] if k is not None and at[k] else span[0][0]
            tt.append(round(tw + NAME_LEAD_S, 2))
        te = round(c_end + END_LAG_S, 2)
        times |= set(tt) | {te}
        rows.append((row, cws, cands, tt, te))
    fdir = _frames_dir(out_dir, plan, "r643_frames")
    tl = sorted(times)
    seen_at = {}
    if tl:
        paths = lc.frames(Path(run), plan, tl, fdir)
        words = ocr(fdir) if ocr else _ocr_cached(fdir, paths)
        seen_at = {t: words.get(p.name, []) for t, p in zip(tl, paths)}
    out, pointed_before = [], []                      # pointed_before: (norm name, recording box)
    reported = set()
    found = {}                                        # (step, line start) -> {norm name: its word's start}: the
    for row, cws, cands, tt, te in rows:              # names on screen in the line's told-free clauses (a list of
        n, st, sent, (s0, s1), ctext, i0, i1, ws, at = row   # values: two or more; a name's own words once:
        taken = set()                                        # "Office Supplies" is one, not "Supplies" after it)
        for (wi, most, kind), tw in sorted(zip(cands, tt), key=lambda x: (x[0][0], -x[0][1])):
            if wi in taken or kind not in ("name", "label", "quoted"):
                continue
            g = max((g for t_ in (tw, te) if (g := find_name(cws, wi, most, kind, seen_at.get(t_, [])))),
                    key=lambda g: len(_words(g[0])), default=None)
            if g:
                taken |= set(range(wi, wi + len(_words(g[0]))))
                found.setdefault((n["step"], n["start"]), {}).setdefault(_norm(g[0]), tw - NAME_LEAD_S)
    name_marks, used_by = {}, {}                      # norm name -> the marks that pointed at it; line -> marks used
    own = {id(m) for m in marks if cc._on_click(m, [c for c in clicks if c.get("step") == m.get("step")],
                                                targets.get(m.get("step")) or [])}
    for row, cws, cands, tt, te in rows:
        n, st, sent, (s0, s1), ctext, i0, i1, ws, at = row
        sid = n["step"]
        why = (st.get("lint") or {}).get("R643")
        waived = {k.lower(): v for k, v in (st.get("not_pointed") or {}).items()}
        act = st.get("action") or {}
        used = set()
        used_marks = used_by.setdefault((sid, n["start"]), set())
        for (wi, most, kind), tw in sorted(zip(cands, tt), key=lambda x: (x[0][0], -x[0][1])):
            if wi in used:
                continue
            got = [(g, t_) for t_ in dict.fromkeys((tw, te)) if (g := find_name(cws, wi, most, kind,
                                                                                 seen_at.get(t_, [])))]
            if not got:
                continue
            longest = max(len(_words(g[0])) for g, _ in got)   # the name as the screen shows most of it, at the
            got = [(g, t_) for g, t_ in got if len(_words(g[0])) == longest]   # name's word or as the clause ends
            (name, hits), tf = got[0]
            if (kind == "name" and wi == 0 and len(_words(name)) < 2
                    and sent.lstrip().startswith(ctext.lstrip()[:20])):
                continue                              # a sentence's first word alone: "Dashboards hide the ..." (K2)
            used |= set(range(wi, wi + len(_words(name))))
            before = ctext[:cws[wi][1]]
            if LANDMARK.search(before):
                continue                              # a landmark helps find something else
            if act.get("type") == "type" and name.lower() in (act.get("text") or "").lower():
                continue                              # the text the step types
            t_word = tw - NAME_LEAD_S
            recs = [_src(keys, t_, h, W, H) for (_, hs), t_ in got for h in hs]
            ok = [m for m in marks if m["draw0"] <= s1 + MARK_LATE_S
                  and (m.get("fade0") if m.get("fade0") is not None else m.get("fade1", 1e9)) >= t_word - MARK_FADED_S
                  and any(points_at(m, h, t_, keys, W, H) for (_, hs), t_ in got for h in hs)]
            nm = _norm(name)
            if not ok:                                # named again while the mark that pointed at it is still up
                ok = [m for m in name_marks.get(nm, []) if m["draw0"] <= s1 + MARK_LATE_S and (
                    m.get("fade0") if m.get("fade0") is not None else m.get("fade1", 1e9)) >= t_word - MARK_FADED_S]
            others = found.get((sid, n["start"])) or {}
            listed_value = kind in ("name", "label", "quoted") and (len(others) >= 2 or cc.kind_of(ctext) == "items")
            label_of = kind != "set" and SAYS_RE.match(ctext[cws[min(wi + len(_words(name)), len(cws)) - 1][2]:])
            if not ok and (listed_value or label_of):  # values named one by one: each one's own mark, drawn as it
                k = _clause_word(ws, i0, i1, ctext, cws[wi])   # is named (an arrow to its bar, not to its label),
                k1 = None if k is None else k + len(_words(name)) - 1   # the first not taken by a name before it in
                w_end = at[k1][1] if k1 is not None and k1 <= i1 and at[k1] else t_word + 0.5   # the line, drawn
                hi = max(w_end + 0.3, s1 + MARK_LATE_S)   # before the next name's word; a field named as it "says"
                nxt = [t for t in others.values() if t > t_word + 0.05]   # a value: the box on its value
                if nxt and not label_of:
                    hi = min(hi, min(nxt) - 0.05)
                ok = sorted((m for m in marks if id(m) not in own and id(m) not in used_marks
                             and t_word - cc.CALL_LEAD_S <= m["draw0"] <= hi
                             and any((near_field if label_of else lined_up)(m, r) for r in recs)),
                            key=lambda m: m["draw0"])[:1]
            if ok:
                used_marks.update(id(m) for m in ok)
                name_marks.setdefault(nm, []).extend(m for m in ok if m not in name_marks.get(nm, []))
                pointed_before += [(nm, r) for r in recs]
                continue
            clicked = [c for c in clicks if t_word - NAMED_CLICK_BACK_S <= c["t"] <= s1 and any(
                _inter(_grow(b, 8), r) > 0 for b in targets.get(c["step"]) or [] for r in recs)]
            if clicked:
                pointed_before += [(nm, r) for r in recs]
                continue                              # the click's ring and mark pointed it out a moment ago
            if any((p == nm or (len(p) >= 4 and (p in nm or nm in p))) and _inter(_grow(r0, SAME_PLACE_PX), r) > 0
                   for p, r0 in pointed_before for r in recs):
                continue                              # pointed at before in the same place: a repeat (R199)
            key = (sid, nm)
            if key in reported:
                continue
            reported.add(key)
            phrase = next((k for k in waived if k in ctext.lower() and waives(k, name)), None)   # (a) its own name
            k_ = cam.cam_at(keys, tf, W, H)[0]
            what = (f"{sid} names \"{name}\" (\"{ctext[:90]}\"), on screen at "
                    f"{tuple(round(v) for v in hits[0])} at {k_:.2f}x, and no mark points at it while it is said"
                    + (" (a mark is drawn in the clause, on something else)" if any(
                        s0 - cc.CALL_LEAD_S <= m["draw0"] <= s1 + cc.CALL_LAG_S for m in marks) else "")
                    + ": a box round it (or an arrow to it) as it is named (R643; David, 2026-12-03: \"anything that"
                      " is mentioned on the screen, there needs to be a visual call-out\")")
            out.append(_verdict(finding("named_mark", "R643", t_word, what, step=sid, name=name, kind=kind,
                                        clause=ctext, box=[round(v) for v in hits[0]], t_box=tf, zoom=round(k_, 2),
                                        reading="name"),
                                why or exempt(st, t_word, k_, cards), phrase and f"not_pointed {phrase!r}", approved))
    # (b) what has no text of its own: called_out's firm kinds, no mark drawn in the clause
    named_clauses = {(f["step"], f["clause"]) for f in out}
    span_of = {}
    for n, st, sent, _, ctext, i0, i1, ws, at in _plan_clauses(plan, by_id, words_of):
        sp = [at[i] for i in range(i0, i1 + 1) if at[i] is not None]
        span_of[(n["step"], ctext)] = (sp[0][0], sp[-1][1])
    for f in cc.check_called_out(plan, by_id, words_of or cc.played):
        if f.get("kind") not in cc.FIRM or f.get("up") or (f["step"], f.get("clause")) in named_clauses:
            continue
        cl = f.get("clause") or ""
        if f.get("kind") == "new" and re.search(r"\blands?\b", cl, re.I) and not cc.NEW_RE.search(
                re.sub(r"\blands?\b", "", cl)):
            continue                                  # "and lands on its detail": the page it goes to, all of it
        if GENERAL_B.search(cl):
            continue                                  # "A filled map of totals mostly shows ...": about any such
        c0, c1 = span_of.get((f["step"], cl), (f["t"], f["t"]))   # visual, not this one (Opus review S1)
        t_click = min((c["t"] for c in clicks if c.get("step") == f["step"]), default=None)
        if any(c0 - cc.CALL_LEAD_S <= m["draw0"] <= c1 + cc.CALL_LAG_S
               and (m.get("added") or (t_click is not None and m["draw0"] > t_click + 0.1)) for m in marks):
            continue                                  # a mark drawn for what the click brought (checks_called reads
                                                      # it as the click's own when it holds the click point; K2)
        st = by_id.get(f["step"]) or {}
        if f["rule"] == "P1 waived":
            out.append(dict(f, check="named_mark", rule="R643 waived", stop=False, reading="kind"))
            continue
        what = (f["what"].split("; the camera")[0] + f"; the camera is at {f.get('zoom')}x. A box round the "
                "visual, the table or the window's title as it is named (R643)")
        out.append(_verdict(finding("named_mark", "R643", f["t"], what, step=f["step"], kind=f.get("kind"),
                                    clause=f.get("clause"), zoom=f.get("zoom"), reading="kind"),
                            (st.get("lint") or {}).get("R643") or exempt(st, f["t"], f.get("zoom"), cards), None,
                            approved))
    out.sort(key=lambda f: f["t"] or 0)
    return out


def _grow(b, d):
    return (b[0] - d, b[1] - d, b[2] + d, b[3] + d)


def _clause_word(ws, i0, i1, ctext, cw):
    """The index (in the line's aligned words) of the clause word cw (as written, char offset in the clause)."""
    base = ws[i0]["char"][0]
    for i in range(i0, i1 + 1):
        a = ws[i]["char"][0] - base
        if a <= cw[1] < max(a + 1, ws[i]["char"][1] - base):
            return i
    return None


def _verdict(f, why, phrase, approved):
    if why or phrase:
        f.update(rule=f"{f['rule']} waived", stop=False, what=f"{f['what']} (waived: {why or phrase})")
    elif approved:
        f.update(rule=f"{f['rule']} listed", stop=False, what=f"{f['what']} (listed: a video David passed)")
    else:
        f["stop"] = True
    return f


# ------------------------------------------------------------------------------------------------------- click_hold
RING_S = 0.35 + 0.3          # remotion/src/constants.ts: RING_GROW_S + RING_FADE_S
RING_DOUBLE_GAP_S = 0.22     # ... and a double-click's second ring starts this much later
CLICK_HOLD_PX = 12           # recording px: a move starting this near the click point is the pointer leaving it
CLICK_HOLD_MOVE_PX = 6       # ... and one that goes less far than this is a twitch, not a move
HOLD_AFTER_RING_S = 0.25     # and the picture holds this long after the ring has gone before anything moves (16 at
                             # 2:56.9: the camera left the instant the ring ended; David: "pause a little bit")


def _hidden(plan, t):
    return any(a <= t <= b for a, b in (plan.get("cursor") or {}).get("hidden") or [])


def check_click_hold(run, plan, by_id):
    """R651 (see the module's doc): every click whose pointer sets off before its ring has ended. Listed."""
    moves = sorted((plan.get("cursor") or {}).get("moves") or [], key=lambda m: m["t0"])
    fps = plan.get("fps") or 30
    out = []
    for c in sorted((plan.get("cursor") or {}).get("clicks") or [], key=lambda c: c["t"]):
        st = by_id.get(c.get("step")) or {}
        if (st.get("action") or {}).get("type") in ("drag", "drag_drop", "type") or _hidden(plan, c["t"]):
            continue
        ring = c["t"] + RING_S + (RING_DOUBLE_GAP_S if (st.get("action") or {}).get("double") or c.get("double")
                                  or c.get("n") == 2 or (st.get("action") or {}).get("clicks") == 2   # R548 (V2)
                                  else 0.0)
        short = None                                  # the planner ended the ring at a cut or a move (Opus review
        if c.get("until") is not None and c["until"] < ring - 0.02:   # S3): measured against the whole ring; only
            if st.get("ring_until"):                  # a step's own ring_until (B4: it ends with what the click
                ring = c["until"]                     # closed) ends it sooner
            else:
                short = c["until"]
        p = c.get("at") or {}
        if p.get("x") is None:
            continue
        until = ring + HOLD_AFTER_RING_S
        mv = next((m for m in moves if m["t0"] >= c["t"] - 0.02 and math.hypot(m["from"]["x"] - p["x"],
                                                                                m["from"]["y"] - p["y"]) <= CLICK_HOLD_PX
                   and math.hypot(m["to"]["x"] - m["from"]["x"], m["to"]["y"] - m["from"]["y"]) >= CLICK_HOLD_MOVE_PX),
                  None)
        went = []                                     # (t, what moved it on)
        if mv is not None and mv["t0"] < until - 1e-3 and not _hidden(plan, mv["t0"]):
            went.append((mv["t0"], f"the pointer sets off ({mv.get('gesture') or 'a move'} of "
                                   f"{math.hypot(mv['to']['x'] - p['x'], mv['to']['y'] - p['y']):.0f} px)"))
        cm = _camera_leaves(plan, c["t"], until, (p["x"], p["y"]))
        if cm is not None:
            went.append((cm, "the camera moves off the click"))
        cut = next((g["t"] for g in plan.get("segments") or [] if c["t"] + 0.02 < g["t"] < until - 1e-3
                    and g.get("type") == "clip" and g.get("transition_in") == "cut"), None)
        if cut is not None:
            went.append((cut, "the edit cuts away"))
        if not went:
            continue
        t_go, how = min(went, key=lambda w: w[0] - (1 / fps if w[1] == "the edit cuts away" else 0))   # a camera
        #                                             key at a cut (within a frame) is the cut's (job L5: 18's p2.14)
        why = (st.get("lint") or {}).get("R651")
        what = (f"{c['step']}'s click at {tc(c['t'])}: {how} {t_go - c['t']:.2f} s after it, "
                + (f"{ring - t_go:.2f} s before its ring has gone" if t_go < ring else
                   f"{t_go - ring:.2f} s after its ring has gone (under {HOLD_AFTER_RING_S} s)")
                + (f", the ring cut short there ({ring - short:.2f} s of it unseen)" if short is not None
                   and abs(short - t_go) <= 0.05 else "")
                + ": hold the picture after the click (the step's hold, a held frame) so the ring is gone first "
                  "(R651; David, 2026-12-03: \"the circle that pulsates around the cursor disappears before movement "
                  "happens\", \"pause a little bit\")" + (f" (waived: {why})" if why else ""))
        out.append(finding("click_hold", "R651 waived" if why else "R651 listed", c["t"], what, step=c["step"],
                           early_s=round(until - t_go, 3), move_t=round(t_go, 3), ring_end=round(ring, 3), how=how))
    return out


def _camera_leaves(plan, t0, t1, at):
    """When the camera starts to move the click point `at` (recording px) on the screen, between t0 and t1, or
    None: a key whose view the next key changes enough to carry the point CLICK_HOLD_MOVE_PX or more."""
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    p0 = cam.to_screen(keys, t0, at, W, H)
    for a, b in zip(keys, keys[1:]):
        if b["t"] <= t0 or a["t"] >= t1:
            continue
        if (a["s"], a["x"], a["y"]) == (b["s"], b["x"], b["y"]):
            continue
        start = max(a["t"], t0)
        p1 = cam.to_screen(keys, min(b["t"], start + 0.2), at, W, H)
        if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) >= CLICK_HOLD_MOVE_PX:
            return start
    return None


# --------------------------------------------------------------------------------------------------------- name_gap
NAME_GAP_S = 0.15            # R653: a gap over this inside a name, as heard
GAP_QUIET_DB = -42.0         # the voice's level under this in a 10 ms window is the gap's silence
UI_NOUN = re.compile(r"^(?:well|pane|tab|field|box|button|menu|chart|sheet|icon|list|panel|window|editor|dialog|"
                     r"control|action|parameter|page|form|section|card|filter|visual|column|row)s?$", re.I)
JOIN = {"by", "of", "to", "in", "for", "on", "per", "vs", "vs."}   # (not "and", "the": "Sales and Profit" is two)


def name_spans(text, ws, labels):
    """[(first word index, last word index, name as written)] of the names in a line: its labels of two or more
    words, quoted terms, runs of capitalised words (with by, of, to ... inside them), each with the UI noun after it
    ("the Group by well")."""
    spans = []
    toks = [w["word"].strip(".,;:!?\"'()") for w in ws]
    low = [t.lower() for t in toks]

    def brk(k):                                       # a break after word k: a sentence's, a list's, a clause's
        a = ws[k]["char"][1] if ws[k].get("char") else None
        b = ws[k + 1]["char"][0] if k + 1 < len(ws) and ws[k + 1].get("char") else len(text)
        return bool(re.search(r"[,.;:!?]$", ws[k]["word"])) or (a is not None and bool(re.search(r"[,.;:!?()\"]",
                                                                                                  text[a:b])))

    def first(k):                                     # the first word of a sentence
        return k == 0 or brk(k - 1) and bool(re.search(r"[.!?:]", text[ws[k - 1]["char"][1]:ws[k]["char"][0]]
                                                       if ws[k].get("char") else ws[k - 1]["word"][-1:]))
    for lb in labels or []:
        lw = [x.lower() for x in re.findall(r"[\w+'-]+", lb)]
        for i in range(len(low) - len(lw) + 1):
            if len(lw) >= 2 and low[i:i + len(lw)] == lw:
                spans.append((i, i + len(lw) - 1))
    i = 0
    while i < len(toks):
        if toks[i][:1].isupper() and not (first(i) and (low[i] in STOP_WORDS or DOES_RE.match(low[i]))):
            j = i
            while j + 1 < len(toks) and not brk(j) and (toks[j + 1][:1].isupper() or (
                    low[j + 1] in JOIN and j + 2 < len(toks) and not brk(j + 1) and toks[j + 2][:1].isupper())):
                j += 1
            if sum(1 for k in range(i, j + 1) if toks[k][:1].isupper()) >= 2:
                spans.append((i, j))
            i = j + 1
        else:
            i += 1
    out = {}
    for a, b in spans:
        if b + 1 < len(toks) and UI_NOUN.match(toks[b + 1]) and not brk(b):
            b += 1                                    # "the Group by well": the noun is said as part of the name
        if b > a and not any(brk(k) for k in range(a, b)):
            out[(a, b)] = " ".join(toks[a:b + 1])
    return [(a, b, nm) for (a, b), nm in sorted(out.items())]


def check_name_gap(run, plan, by_id, words_of=None):
    """R653 (see the module's doc): a gap over NAME_GAP_S between two words of a name, as played: the silence on the
    voice clip between the aligned words (under GAP_QUIET_DB, 10 ms windows) plus any beat the edit put in there.
    Listed."""
    from pipeline.edit.checks import _clip_samples, _windows_db
    out = []
    for n in plan.get("narration") or []:
        st = by_id.get(n["step"]) or {}
        text, ws, at = (words_of or cc.played)(n)
        if not ws:
            continue
        labels = [lb for lb in (st.get("narration") or {}).get("labels") or [] if " " in lb.strip()]
        spans = name_spans(text, ws, labels)
        if not spans:
            continue
        try:
            x, sr = _clip_samples(Path(run) / n["src"])
        except Exception:                             # noqa: BLE001 (no clip: the aligned times alone)
            x, sr = None, None
        for a, b, nm in spans:
            for k in range(a, b):
                w0, w1 = ws[k], ws[k + 1]
                if at[k] is None or at[k + 1] is None:
                    continue
                played = at[k + 1][0] - at[k][1]      # edit time: the aligned gap plus a beat put in
                put_in = played - (w1["start"] - w0["end"])
                quiet = 0.0
                if x is not None:                     # the longest run of quiet in the clip round the aligned gap
                    db = _windows_db(x, sr, max(0.0, w0["end"] - 0.08), min(len(x) / sr, w1["start"] + 0.08), 0.01)
                    run_, best = 0, 0
                    for v in db:
                        run_ = run_ + 1 if v < GAP_QUIET_DB else 0
                        best = max(best, run_)
                    quiet = min(best * 0.01, max(0.0, w1["start"] - w0["end"]) + 0.06)   # the window's 0.08 s
                    #                                 into each word can't make a gap the alignment hasn't (review N4)
                gap = (quiet if x is not None else w1["start"] - w0["end"]) + max(0.0, put_in)
                if gap <= NAME_GAP_S:
                    continue
                why = (st.get("lint") or {}).get("R653")
                what = (f"{n['step']}: a {gap:.2f} s gap inside \"{nm}\", between \"{w0['word']}\" and "
                        f"\"{w1['word']}\" ({quiet:.2f} s of silence on the clip"
                        + (f", {put_in:.2f} s put in by the edit" if put_in > 0.02 else "")
                        + f"): R653, a name on screen is voiced with no pause inside it (over {NAME_GAP_S} s); voice "
                          "it again (a hyphenated spelling for the voice only), or cut the gap"
                        + (f" (waived: {why})" if why else ""))
                out.append(finding("name_gap", "R653 waived" if why else "R653 listed", at[k][1], what,
                                   step=n["step"], name=nm, gap_s=round(gap, 3), quiet_s=round(quiet, 3),
                                   clip_s=round(w0["end"], 3)))
    return out

# ---------------------------------------------------------------------------------------------------- panel_caption
PANE_RE = re.compile(r"\bpan(?:e|el)s?\b", re.I)
PANEL_EDGE_PX = 40           # recording px: a whole this near the frame's left or right edge ...
PANEL_TALL = 0.25            # ... at least this share of the frame's height ...
PANEL_WIDE = 0.4             # ... and at most this share of its width is a side panel
PANEL_COVER_PX = 24          # a caption covers the panel where they overlap this wide (and COVER_DEPTH_PX tall)
PANEL_IN_PX = 20             # recording px: a click target or mark whose centre is this near the panel is in it
R650_STOP = True             # a stop (quiet on passed 08 and 12, job K4 (b)); listed on a video David passed


def panels(plan):
    """The side panels steps open and work in, [(t shown, source box run down to the frame's bottom, what, step)]:
    the plan's wholes that name a pane or panel, or stand tall and narrow against the frame's left or right edge (a
    dialog is caption_over's, C2)."""
    from pipeline.edit.checks_r52x import DIALOG_WORDS
    W, H = plan["width"], plan["height"]
    out = []
    for w in plan.get("wholes") or []:
        b, what = w["box"], w.get("what") or ""
        if DIALOG_WORDS.search(what) and not PANE_RE.search(what):
            continue
        side = ((b[0] <= PANEL_EDGE_PX or b[2] >= W - PANEL_EDGE_PX) and b[3] - b[1] >= PANEL_TALL * H
                and b[2] - b[0] <= PANEL_WIDE * W)
        edge = b[0] <= PANEL_EDGE_PX or b[2] >= W - PANEL_EDGE_PX
        tall = b[3] - b[1] >= PANEL_TALL * H              # a pane's whole against an edge or tall, never a small
        if (PANE_RE.search(what) and b[2] - b[0] <= PANEL_WIDE * W and (edge or tall)) or side:   # one mid-frame
            out.append((w.get("shown", w["t0"]), (b[0], b[1], b[2], H), what, w["step"]))
    return out


LIST_PANELS = True           # K4's proposal 5 (e) (job L5): a list or table the line names is the panel it works in
LIST_RE = re.compile(r"\b(?:in|from|on|down|through|of|under|across|along|into)\s+(?:the|this|that|its|our|their)\s+"
                     r"(?:(?!(?:it|that|which|they)\b)[\w-]+\s+){0,2}(?:list|table)s?\b", re.I)   # "from the sheets
#                    it lists": the verb, not a list (second R108 pass)
LIST_ROWS_ABOVE = 1          # rows of the list taken above the thing the step clicks in it (a caption over a list or menu, not above it) ...
LIST_ROWS_BELOW = 10         # ... and below it
LIST_ROW_MAX_PX = 48         # a list's row is 18 to about 48 px: a taller click target is a region, its rows this tall (second R108 pass)


def list_panels(plan):
    """(e) The lists and tables a line names as the place it clicks in ("In the list of saved analyses, I'll click
    Highcharts-Starter": 20's r7 put that caption over the list's names), [(t open, source box, what, step, t end,
    t click)]: the column of what the step clicks, PANEL_IN_PX wider each side, LIST_ROWS_ABOVE rows above it to
    LIST_ROWS_BELOW below (a row no taller than LIST_ROW_MAX_PX, however tall the target), inside the recording,
    while the sentence that names the list is said, until the click has rung (what it opens replaces the list); a
    cue that starts at or after the click is not counted (check_panel_caption). The list is named in a clause that
    gives the instruction ("In the list ..., I'll click X", "choose X from the list"); a line that names a list it
    doesn't click in ("the partition list", an idea, "I'll click its X, and CatParamCalc is now in the list") has
    none. The column is the target the click lands in (every target of the step when none holds it)."""
    where = {}
    for c in plan.get("click_targets") or []:
        where.setdefault(c["step"], []).append(tuple(c["box"]))
    clicks = (plan.get("cursor") or {}).get("clicks") or []
    W, H = plan.get("width") or 1920, plan.get("height") or 1080
    out = []
    for n in plan.get("narration") or []:
        boxes = where.get(n["step"]) or []
        if not boxes:
            continue
        if not (n.get("key") or n.get("audio_key")):
            continue                                  # a line with no voice names nothing (a synthetic plan)
        text, ws, at = cc.played(n)
        if not text or not ws:
            continue
        for m in LIST_RE.finditer(text):
            sent = next(((i0, i1, cl) for _, cl in cc.clauses(text, ws)
                         for i0, i1 in [(cl[0][1], cl[-1][2])]
                         if ws[i0]["char"][0] <= m.start() < ws[i1]["char"][1] + 2), None)
            if sent is None:
                continue
            own = next((ct for ct, a, b in sent[2] if ws[a]["char"][0] <= m.start() < ws[b]["char"][1] + 2), "")
            if not (cc.INSTRUCTION_RE.search(own) or DOES_RE.search(own)):
                continue                          # the list is where a result shows, not where the click goes
            span = [at[i] for i in range(sent[0], sent[1] + 1) if at[i]]
            if not span:
                continue
            t0, t1 = span[0][0], span[-1][1]
            here = [c for c in clicks if c.get("step") == n["step"] and t0 - 0.05 <= c["t"] <= t1 + 0.05]
            rung = [c["t"] + RING_S for c in here]
            if not rung:
                continue                          # no click in this sentence: the list isn't where it works
            hit = [b for b in boxes for c in here if c.get("at")
                   and b[0] <= c["at"]["x"] <= b[2] and b[1] <= c["at"]["y"] <= b[3]]
            col = hit[:1] or boxes                # the target the click lands in, else every target of the step
            row = min(LIST_ROW_MAX_PX, max(18.0, sorted(b[3] - b[1] for b in col)[len(col) // 2]))   # (second
            #   R108 pass) a target taller than a row is a region: its rows are a list's tallest, not its own height
            box = (max(0.0, min(b[0] for b in col) - PANEL_IN_PX), max(0.0, min(b[1] for b in col) - LIST_ROWS_ABOVE * row),
                   min(float(W), max(b[2] for b in col) + PANEL_IN_PX),
                   min(float(H), max(b[3] for b in col) + LIST_ROWS_BELOW * row))   # inside the recording
            out.append((t0, box, f"the {m.group(0).split()[-1].lower()} the line names (\"{m.group(0)}\")",
                        n["step"], min(rung), min(c["t"] for c in here)))
            break
    return out


def panel_spans(plan, box, t_open, step0):
    """The edit spans [(t0, t1)] of the lines that work in a panel: the line of the step that opens it (from t_open),
    then each next step whose click targets and marks all lie in it, with the steps that have neither between them;
    up to the first step that works elsewhere."""
    inside = lambda b: (box[0] - PANEL_IN_PX <= (b[0] + b[2]) / 2 <= box[2] + PANEL_IN_PX
                        and box[1] - PANEL_IN_PX <= (b[1] + b[3]) / 2 <= box[3] + PANEL_IN_PX)
    where = {}
    for c in plan.get("click_targets") or []:
        where.setdefault(c["step"], []).append(tuple(c["box"]))
    for m in (plan.get("marks") or {}).get("layers") or []:
        if "from" in m and "to" in m:
            where.setdefault(m["step"], []).append(cc._mark_box(m))
    lines = sorted(plan.get("narration") or [], key=lambda n: n["start"])
    order = list(dict.fromkeys(n["step"] for n in lines))
    if step0 not in order:
        return []
    spans = {}
    for n in lines:
        spans.setdefault(n["step"], []).append((n["start"], n["start"] + n["length"]))
    out, pending = [], []
    for sid in order[order.index(step0):]:
        boxes = where.get(sid) or []
        if sid == step0 or (boxes and all(inside(b) for b in boxes)):
            out += pending + spans[sid]
            pending = []
        elif boxes:
            break
        else:
            pending += spans[sid]
    return [(max(a, t_open), b) for a, b in out if b > t_open]


def check_panel_caption(run, plan, by_id, passed=None):
    """R650 (see the module's doc): a caption over a side panel the step works in, where one of the planner's spots
    (with R521's three- and four-line wraps at the sides) stays clear of the panel, the marks up and the planner's own
    keep-outs through the cue. Listed (a stop with R650_STOP, on a video David hasn't passed)."""
    from pipeline.edit import plan as planner
    from pipeline.edit.checks_r52x import (COVER_DEPTH_PX, COVER_SAMPLES, STEP_S, _mark_hit, _screen,
                                           caption_spots_r521, mark_spans, planner_clear)
    if not (plan.get("captions") or {}).get("cues"):     # no captions: nothing over a panel
        return []
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    settings = plan["settings"]["captions"]
    style = dict(settings, **plan["captions"].get("style", {}))
    cues = plan["captions"].get("cues") or []
    marks = mark_spans(plan)
    lines = sorted(plan.get("narration") or [], key=lambda n: n["start"])
    approved = passed_video(plan) if passed is None else passed
    clear_for = None
    out, done = [], set()

    def over(cb, sb):
        return (min(cb[2], sb[2]) - max(cb[0], sb[0]) >= PANEL_COVER_PX
                and min(cb[3], sb[3]) - max(cb[1], sb[1]) >= COVER_DEPTH_PX)

    jobs = [(t_open, box, what, step0, panel_spans(plan, box, t_open, step0), None)
            for t_open, box, what, step0 in panels(plan)]
    if LIST_PANELS:
        jobs += [(t_open, box, what, step0, [(t_open, t_end)], t_click)
                 for t_open, box, what, step0, t_end, t_click in list_panels(plan)]
    for t_open, box, what, step0, spans, before in jobs:
        for i, c in enumerate(cues):
            if i in done or (before is not None and c["start"] >= before):
                continue                              # (second R108 pass) a cue said after the list's click tells
                #                                       what it opened: the list is going
            segs = [(max(a, c["start"]), min(b, c["end"])) for a, b in spans if min(b, c["end"]) - max(a, c["start"]) > STEP_S]
            if not segs:
                continue
            ts = sorted(x for a, b in segs for x in planner.check_times(keys, a, b, STEP_S))
            cb = cue_box(c, style)
            run_, first = 0, None
            for t, tv, seen in ts:
                if over(cb, _screen(keys, tv, box, W, H)):
                    run_ += 1
                    first = first if first is not None else t
                    if run_ >= COVER_SAMPLES or seen:
                        break
                else:
                    run_, first = 0, None
            else:
                continue
            if clear_for is None:
                clear_for = planner_clear(plan, run)
            ok = clear_for(c)
            spot = None
            for sp in caption_spots_r521(c["text"], settings, (W, H)):
                if sp[0] == c["pos"]["where"] and sp[5] == c["text"]:
                    continue
                sbx = (sp[1], sp[2], sp[1] + sp[3], sp[2] + sp[4])
                if not ok(sp) or any(over(sbx, _screen(keys, tv, box, W, H)) for _, tv, _ in ts):
                    continue
                if any(t0 <= t <= t1 and _mark_hit(keys, tv, sbx, kind, geom, W, H)
                       for t, tv, _ in ts for t0, t1, kind, geom, _ in marks):
                    continue
                spot = f"{sp[0]} ({sp[5].count(chr(10)) + 1} lines)"
                break
            if not spot:
                continue                              # no clear spot: a partial cover is accepted (R521's way)
            done.add(i)
            sid = next((n["step"] for n in lines if n["start"] - 0.05 <= c["start"] < n["start"] + n["length"]),
                       step0)
            why = ((by_id.get(sid) or {}).get("lint") or {}).get("R650")
            what_ = (f"{sid}'s caption \"{c['text'][:60]}\" ({c['pos']['where']}, {tc(c['start'])} to "
                     f"{tc(c['end'])}) covers {what[:70]} ({step0}'s panel, worked in by these lines) from "
                     f"{tc(first)}, while {spot} stays clear: move it there, or wrap it narrower (R650; David, "
                     "2026-12-03: \"there's plenty of space\")" + (f" (waived: {why})" if why else ""))
            f = finding("panel_caption", "R650", c["start"], what_, step=sid, panel_step=step0, where=c["pos"]["where"],
                        spot=spot, cover_t=round(first, 3), cue_end=round(c["end"], 3))
            if why:
                f.update(rule="R650 waived", stop=False)
            elif R650_STOP and not approved:
                f["stop"] = True
            else:
                f["rule"] = "R650 listed"
            out.append(f)
    out.sort(key=lambda f: f["t"])
    return out

# -------------------------------------------------------------------------------------------------------- mark_edge
EDGE_PX = 12                 # R661: a box's drawn outline within about this of the frame's edge (output px), or off it
EDGE_MIN_S = 0.1             # under three frames is the camera passing, not a box shown cut
EDGE_STEP_S = 1 / 30         # every frame


EDGE_CUT_STOP = True         # K4's proposal 3 (job L5): a mark the camera cuts (part of it off the frame where the
#                              recording itself shows it) STOPS the round; listed on a video David passed
EDGE_CUT_STOP_S = 0.2        # ... cut this long or more (six frames); a shorter cut is the camera passing: listed
EDGE_CUT_SLACK_PX = 1.0      # output px: a box's own edge (a lit region's) this far past the frame is rounding, not cut


def _edge_box(keys, t, m, W, H, stroke):
    """((x0, y0, x1, y1), zoom): rect mark m's drawn outline on the output at t, as remotion/src/camera.ts draws it (the
    clamped centre) with Marks.tsx's stroke centred on the box's edge. m's from/to are recording px, either way round."""
    s, x, y = cam.cam_at(keys, t, W, H)
    hw, hh = W / (2 * s), H / (2 * s)
    x, y = min(max(x, hw), W - hw), min(max(y, hh), H - hh)
    f, to = m["from"], m["to"]
    x0, x1 = sorted(((f["x"] - x) * s + W / 2, (to["x"] - x) * s + W / 2))
    y0, y1 = sorted(((f["y"] - y) * s + H / 2, (to["y"] - y) * s + H / 2))
    h = stroke / 2
    return (x0 - h, y0 - h, x1 + h, y1 + h), s


def _edge_room(keys, t, W, H, page_top, chrome):
    """{side: recording px}: how much more of the recording the camera could show past each side of its view at t
    (camera.ts's clamped centre). 0 at the recording's own edge; the top's is measured from the page's top while the
    camera keeps the browser's bar out (R269: crop_chrome, at a zoom whose view fits inside the page)."""
    s, x, y = cam.cam_at(keys, t, W, H)
    hw, hh = W / (2 * s), H / (2 * s)
    y0 = y - hh
    up = y0 - page_top if chrome and H / s <= H - page_top and y0 >= page_top - 0.5 else y0
    return {"left": max(0.0, x - hw), "right": max(0.0, W - x - hw), "top": max(0.0, up),
            "bottom": max(0.0, H - y - hh)}


def _edge_parts(m, ms):
    """[(part, stroke px)] the check measures of mark m: a rect's outline (Marks.tsx: stroke_px live, the overview's
    overview_stroke_px), a highlight's lit hole and each of its `extra` holes (no stroke; HighlightDim). Arrows: none."""
    if m.get("kind") == "rect":
        return [(m, ms.get("overview_stroke_px", 8) if m.get("style") == "fade" else ms.get("stroke_px", 5))]
    if m.get("kind") == "highlight":
        return [(m, 0)] + [(dict(m, **x), 0) for x in m.get("extra") or [] if "from" in x and "to" in x]
    return []


def edge_rows(plan, margin=EDGE_PX, min_s=EDGE_MIN_S):
    """R661 rows: each mark whose outline (a rect's) runs within `margin` px of the frame's edge, or whose outline or
    lit region (a rect's, a highlight's holes) runs off it, for `min_s` or more between the end of its draw and the
    start of its fade. recording_edge: on every side near or off the frame's edge, the camera's view already meets
    the recording's own edge (or the page's top under the browser's bars, R269), so no camera move adds a margin
    (only a tighter box can); else the camera cuts it (ease out). cut_s (job L5, K4's proposal 3): how long the box's
    own edge (a lit region's) is past the frame by more than EDGE_CUT_SLACK_PX where the recording holds it, that is,
    where the camera's view stops short of the recording's edge (the R108 review: a box near the recording's edge is
    cut too when the view stops short of it): the camera shows the mark less than whole. A highlight is measured for
    that only (no outline: the 12 px margin is a rect's). Times on the plan."""
    W, H = plan["width"], plan["height"]
    keys = plan.get("camera") or []
    ms = (plan.get("marks") or {}).get("style") or {}
    top = plan.get("page_top", 0) or 0
    chrome = bool((((plan.get("settings") or {}).get("zoom") or {}).get("crop_chrome")))
    out = []
    for m in (plan.get("marks") or {}).get("layers") or []:
        parts = _edge_parts(m, ms) if "from" in m and "to" in m else []
        if not parts:
            continue
        t0, t1 = m.get("draw1", m.get("draw0")), m.get("fade0", m.get("fade1"))
        if t0 is None or t1 is None or t1 <= t0:
            continue
        lit = m.get("kind") == "highlight"
        hits = cuts = n = 0
        worst, sides, cut_sides, cam_sides = None, set(), set(), set()
        first = last = None
        while t0 + n * EDGE_STEP_S <= t1 + 1e-9:
            t = t0 + n * EDGE_STEP_S
            n += 1
            bad_any = cut_any = False
            room = _edge_room(keys, t, W, H, top, chrome)
            for p, stroke in parts:
                b, s = _edge_box(keys, t, p, W, H, stroke)
                e = {"left": b[0], "top": b[1], "right": W - b[2], "bottom": H - b[3]}
                hidden = {k: min(-v - stroke / 2, room[k] * s) for k, v in e.items() if v < 0}   # (R108 review,
                #   MUST 1; second pass, the stroke counted once) output px of the box's own edge (its line's centre)
                #   past the frame that the recording holds: what the camera leaves out. A box at the recording's own
                #   edge is cut too when the camera's view stops short of that edge
                cut = {k for k, v in hidden.items() if v > EDGE_CUT_SLACK_PX}   # half the side's line or more (a
                #                                 lit region's edge) off the frame where the recording shows it
                bad = ({k: e[k] for k in cut} if lit                # a lit region past the recording's own edge
                       else {k: v for k, v in e.items() if v < margin})   # loses nothing; no margin (no outline)
                if not bad:
                    continue
                bad_any = True
                sides |= set(bad)
                cam_sides |= {k for k in bad if room[k] * s > EDGE_CUT_SLACK_PX}   # the camera could show more there
                if cut:
                    cut_any = True
                    cut_sides |= cut
                lo = min(bad.values())
                if worst is None or lo < worst[0]:
                    worst = (lo, t, s)
            if bad_any:
                hits += 1
                first = t if first is None else first
                last = t
            cuts += cut_any
        dur = hits * EDGE_STEP_S
        if not hits or dur < min_s:
            continue
        bx0, bx1 = sorted((m["from"]["x"], m["to"]["x"]))
        by0, by1 = sorted((m["from"]["y"], m["to"]["y"]))
        out.append({"step": m.get("step"), "kind": m.get("kind"), "added": bool(m.get("added")),
                    "from_t": round(first, 2), "to_t": round(last, 2), "shows": [round(t0, 2), round(t1, 2)],
                    "dur_s": round(dur, 2), "share": round(dur / max(t1 - t0, 1e-6), 2), "sides": sorted(sides),
                    "worst_px": round(worst[0]), "worst_t": round(worst[1], 2), "zoom": round(worst[2], 3),
                    "off": worst[0] < 0, "frame_box": bool(m.get("frame_box")),
                    "recording_edge": not cam_sides,   # (R108 review) on every side near or off the frame, the
                    #                                   view meets the recording's own edge (or the page's top, R269)
                    "cut_s": round(cuts * EDGE_STEP_S, 2), "cut_sides": sorted(cut_sides),
                    "box": [bx0, by0, bx1, by1]})
    return out


def check_mark_edge(plan, margin=EDGE_PX, min_s=EDGE_MIN_S, by_id=None, passed=False):
    """R661 (David's note 29 on 18, 2026-12-03 evening; job L2) with K4's proposal 3 (job L5): a mark the camera
    shows less than whole (a rect's outline or a highlight's lit region off the frame, on a side where the recording
    itself shows it, for EDGE_CUT_STOP_S or more between its draw's end and its fade: 21's plan-try 5 drew p1.01's highlight as
    the camera left) STOPS the round, waived by the step's lint {"R661": "..."}, listed on a video David passed
    (`passed`) or on a frame_box mark (its part outside the camera's box may run off by design). A rect whose outline
    runs within EDGE_PX of the frame's edge, or off it at the recording's own edge, is listed: no camera move adds a
    margin there; one the camera cuts wants the camera eased out and the box hugging the thing."""
    out = []
    for r in edge_rows(plan, margin, min_s):
        cut = r["cut_s"] >= max(min_s, EDGE_CUT_STOP_S)
        if cut:
            why = (f"the camera cuts it ({'/'.join(r['cut_sides'])} off the frame for {r['cut_s']:.2f} s, where the "
                   "recording shows it): ease the camera out, or keep it on the mark until it fades (R661)")
        elif r["recording_edge"] or not r["off"]:
            why = ("at the recording's own edge (or the page's top): no camera move adds a margin" if r["recording_edge"]
                   else "the camera brings the frame's edge within the margin: ease the camera out, the box hugging the "
                        "thing (R661)")
        else:
            why = "the camera cuts it: ease the camera out, the box hugging the thing (R661)"
        if r["frame_box"]:
            why += "; frame_box: the part outside the camera's box may run off"
        lint = ((by_id or {}).get(r["step"]) or {}).get("lint") or {}
        what = (f"{r['step']} {'added ' if r['added'] else ''}{'highlight' if r['kind'] == 'highlight' else 'box'} "
                f"{'off' if r['off'] else 'near'} the {'/'.join(r['sides'])} edge for {r['dur_s']:.2f} s "
                f"({int(r['share'] * 100)}% of its showing), worst {r['worst_px']} px at {r['zoom']}x: {why}")
        f = finding("mark_edge", "R661 listed", r["worst_t"], what, step=r["step"], edge=r)
        if cut and lint.get("R661"):
            f.update(rule="R661 waived", what=f"{what} (waived: {lint['R661']})")
        elif cut and EDGE_CUT_STOP and not r["frame_box"]:
            if passed:
                f.update(what=f"{what} (listed: a video David passed)")
            else:
                f.update(rule="R661", stop=True)
        out.append(f)
    return sorted(out, key=lambda f: f["t"])


# ------------------------------------------------------------------------------------------------- cue_moved
CUE_TIME_S = 0.25            # K4's proposal 8 (job L5): a cue starting or ending this much earlier or later in its
#                              line (from the line's start) than in the last round is cut differently
CUE_BASE_ENV = "AIDV_CUE_BASE"   # a plan to compare with instead of the run's newest other layers_rN/edit_plan.json
SPOT_RE = re.compile(r"\b((?:top|middle|bottom)-(?:left|centre|right))\b")


def base_plan(run_dir, plan):
    """(path, plan) of the last round to compare a plan with: AIDV_CUE_BASE's plan, else the run's newest
    layers_rN/edit_plan.json whose plan isn't this one (a check run again on a round's own plan compares it with the
    round before), else (None, None)."""
    named = os.environ.get(CUE_BASE_ENV)
    if named:
        return Path(named), json.loads(Path(named).read_text(encoding="utf-8"))
    rounds = []
    for q in Path(run_dir).glob("layers_r*/edit_plan.json"):
        m = re.fullmatch(r"layers_r(\d+)", q.parent.name)
        if m:
            rounds.append((int(m.group(1)), q))
    this = json.loads(json.dumps(plan))                   # as it reads back from disk (tuples are lists there)
    for _, q in sorted(rounds, reverse=True):
        old = json.loads(q.read_text(encoding="utf-8"))
        if old != this:
            return q, old
    return None, None


def line_cues(plan):
    """{(step, line id): (the line's narration entry, [cue, ...])}: each cue under the line it overlaps most."""
    nar = [n for n in plan.get("narration") or [] if n.get("step") is not None]
    out = {}
    for c in (plan.get("captions") or {}).get("cues") or []:
        lap = lambda n, c=c: min(c["end"], n["start"] + n["length"]) - max(c["start"], n["start"])
        n = max(nar, key=lap, default=None)
        if n is not None and lap(n) > 0:
            out.setdefault((n["step"], n.get("line_id")), (n, []))[1].append(c)
    return out


def asked_spot(cues):
    """The caption corners the step asked for on these cues (its caption override or caption_spot, taken or
    refused), in order: the part of the step's own data a cue's place shows."""
    got = []
    for c in cues:
        for v in (c.get("caption_override"), (c.get("pin_refused") or {}).get("asked"), c.get("placement_corner"),
                  c.get("corner_refused")):
            m = SPOT_RE.search(v) if isinstance(v, str) else None
            if m:
                got.append(m.group(1))
                break
        else:
            got.append(None)
    return got


def _words_of(c):
    return " ".join(c["text"].split())


def _ex_dir(run_dir):
    try:
        with (Path(run_dir) / "runlog.jsonl").open(encoding="utf-8") as f:
            ex = json.loads(f.readline()).get("exercise", "")
    except (OSError, ValueError):
        return None
    d = ROOT / "exercises" / ex if ex else None
    return d if d is not None and d.is_dir() else None


def step_prints(run_dir, plan, by_id):
    """{step: hash} of each step's inputs (pipeline.edit.surgical.fingerprints: the step, its line in lines.json, the
    overlay round's pieces on it): the plan's own record when it has one, else taken now from the steps as given."""
    from pipeline.edit import surgical as sg
    rec = (plan.get(sg.KEY) or {}).get("fingerprints")
    if rec:
        return rec.get("steps")
    ex = _ex_dir(run_dir)
    if ex is None or not by_id:
        return None
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        sp = Path(td) / "steps_full.json"
        sp.write_text(json.dumps({"exercise": ex.name, "steps": list(by_id.values())}), encoding="utf-8")
        return sg.fingerprints(sp, ex_dir=ex, run_dir=run_dir)["steps"]


def check_cue_moved(run_dir, plan, by_id):
    """K4's proposal 8 (job L5; 20's p1.02: R651's held frame on p1.01 let C4 keep the cue before's corner and the
    caption landed on the list, with nothing changed on p1.02): every cue whose corner, lines (its wrap) or cut (the
    words it holds, or its start or end in its line by CUE_TIME_S or more) differs from the last round's
    (base_plan) when its step's data didn't change, listed. "Didn't change": the step's fingerprint is the same
    (pipeline.edit.surgical: both plans need one; the last round's own record, or the file `surgical seed` wrote
    beside it); with none for the last round, the line said is the same (its text and voice length) and so are the
    caption corners its step asks for (its override or caption_spot, taken or refused), and the finding says that is
    all that is known. Never a stop."""
    from pipeline.edit import surgical as sg
    bp, base = base_plan(run_dir, plan)
    if base is None:
        return []
    old_fp = sg.lock_fingerprints(bp, base)
    old_fp = (old_fp or {}).get("steps")
    new_fp = step_prints(run_dir, plan, by_id) if old_fp else None
    tag = bp.parent.name if bp.parent.name.startswith("layers_r") else str(bp)
    a, b = line_cues(base), line_cues(plan)
    out = []
    for key, (n, cues) in b.items():
        if key not in a:
            continue
        n0, cues0 = a[key]
        step = key[0]
        if old_fp and new_fp:
            if step not in old_fp or old_fp.get(step) != new_fp.get(step):
                continue
            known = "its step's inputs are the same (fingerprints)"
        else:
            if (n.get("display_text") != n0.get("display_text")
                    or abs((n.get("audio_s") or 0) - (n0.get("audio_s") or 0)) >= 0.02
                    or [x for x in asked_spot(cues) if x] != [x for x in asked_spot(cues0) if x]):
                continue
            why = (f"{tag} records no step fingerprints" if not old_fp else
                   "this plan's step fingerprints can't be taken (no exercise folder found from its run)")
            known = (f"its line and the caption corner its step asks for are the same ({why}, so the step's other "
                     "data may have changed)")
        say = lambda c: f"\"{_words_of(c)[:60]}{'...' if len(_words_of(c)) > 60 else ''}\""
        spot = lambda c: f"{c['pos']['where']}, {c['text'].count(chr(10)) + 1} line{'s' if chr(10) in c['text'] else ''}"
        if [_words_of(c) for c in cues] != [_words_of(c) for c in cues0]:
            out.append(finding("cue_moved", "K4.8 listed", cues[0]["start"],
                               f"{step}'s line is cut into {len(cues)} cue{'s' if len(cues) != 1 else ''} "
                               f"({' | '.join(say(c) for c in cues)}) where {tag} had {len(cues0)} "
                               f"({' | '.join(say(c) for c in cues0)}) with no change to its step: {known}",
                               step=step))
            continue
        for c, c0 in zip(cues, cues0):
            what = []
            if c["pos"]["where"] != c0["pos"]["where"]:
                what.append(f"corner {c0['pos']['where']} -> {c['pos']['where']}")
            if c["text"] != c0["text"]:
                what.append(f"lines {c0['text'].count(chr(10)) + 1} -> {c['text'].count(chr(10)) + 1} "
                            f"({c0['text']!r} -> {c['text']!r})")
            d0 = (c0["start"] - n0["start"], c0["end"] - n0["start"])
            d1 = (c["start"] - n["start"], c["end"] - n["start"])
            if max(abs(d1[0] - d0[0]), abs(d1[1] - d0[1])) >= CUE_TIME_S:
                what.append(f"its time in the line {d0[0]:.2f}-{d0[1]:.2f} s -> {d1[0]:.2f}-{d1[1]:.2f} s")
            if what:
                out.append(finding("cue_moved", "K4.8 listed", c["start"],
                                   f"{step}'s cue {say(c)}: {'; '.join(what)} with no change to its step ({tag}: "
                                   f"{spot(c0)}; {known})", step=step))
    return sorted(out, key=lambda f: f["t"])


# -------------------------------------------------------------------------------------------------------------- run
def run(run_dir, plan, by_id, out_dir, want=NAMES, passed=None, ocr=None, cards=None):
    """The checks `want` asks for; one that raises says so ("<rule> not run": a stop for R643 unless passed). cards:
    the overlay round's layers, for named_mark's full-screen cards (P1, job Q1)."""
    approved = passed_video(plan) if passed is None else passed
    jobs = [("named_mark", lambda: check_named_mark(run_dir, plan, by_id, out_dir, ocr=ocr, passed=approved,
                                                    cards=cards))]
    jobs += [("panel_caption", lambda: check_panel_caption(run_dir, plan, by_id, passed=approved)),
             ("click_hold", lambda: check_click_hold(run_dir, plan, by_id)),
             ("name_gap", lambda: check_name_gap(run_dir, plan, by_id)),
             ("mark_edge", lambda: check_mark_edge(plan, by_id=by_id, passed=approved)),
             ("cue_moved", lambda: check_cue_moved(run_dir, plan, by_id))]
    found = []
    for name, job in jobs:
        if name not in want:
            continue
        try:
            found += job()
        except Exception as e:                        # noqa: BLE001 (said in the report, the rest still run)
            f = finding(name, f"{RULES[name]} not run", None, f"{name} not run: {type(e).__name__}: {str(e)[-200:]}")
            f["stop"] = (name == "named_mark" or (name == "panel_caption" and R650_STOP)
                         or (name == "mark_edge" and EDGE_CUT_STOP)) and not approved
            if not f["stop"]:
                f["rule"] += " listed"
            found.append(f)
    return found


FIX = {"named_mark": "a mark on the thing while its name is said (make_steps: a box, highlight or arrow on the step), "
                     "or the step's lint {\"R643\": \"<why no mark>\"}",
       "panel_caption": "the step's caption spot clear of the panel (make_steps: captions where), or the step's lint "
                        "{\"R650\": \"<why>\"}",
       "mark_edge": "the camera on the whole mark from its draw to its fade (make_steps: the mark later or the camera "
                    "held, a zoom_min the mark fits at), or the step's lint {\"R661\": \"<why>\"}"}


def precheck_lints(run_dir, plan, doc, out, cards=None):
    """The round's precheck (tools/overlay_review.precheck_findings; a plan-try runs it too): R643's and R650's
    findings and R661's mark the camera cuts (job L5) STOP the round (unless waived by the step's lint, or on a video
    David passed: listed), R651's, R653's and R661's near the edge are listed. Each a lint dict (rule, tc, what,
    stop). The OCR frames go under `out` (cached per camera and cut). A check that raises gives "<rule> not run" (a
    stop for R643, R650 and R661 unless the video was passed)."""
    try:
        by_id = {s["id"]: s for s in (doc or {}).get("steps") or []}
        out = Path(out)
        out.mkdir(parents=True, exist_ok=True)
        found = run(Path(run_dir), plan, by_id, out, cards=cards)
    except Exception as e:                            # noqa: BLE001 (the module's promise: never silently skipped)
        found = [dict(finding("named_mark", "R643 not run", None, f"checks_r643 not run: {type(e).__name__}: "
                                                                  f"{str(e)[-200:]}"), stop=not passed_video(plan))]
    lints = []
    for f in found:
        lints.append({"kind": f["check"], "rule": f["rule"], "tc": f.get("tc"), "step": f.get("step"),
                      "what": f["what"], "fix": FIX.get(f["check"]) if f.get("stop") else None,
                      "stop": bool(f.get("stop")), "t": f.get("t"), "check": f["check"]})
    return lints


def line_check(run_dir, plan, by_id, out_dir, want=NAMES, cards=None):
    """The line check's listings (checks.run_edit): the same findings, never a stop there (the precheck stops)."""
    fs = run(run_dir, plan, by_id, out_dir, want, cards=cards)
    for f in fs:
        if f.get("stop"):
            f["stop"] = False
        if not f["rule"].endswith(("listed", "waived")):
            f["rule"] += " listed"
    return fs


def main(argv):
    """The CLI (the module's doc): the findings printed by time, and <out>/r643_findings.json."""
    from pipeline.edit.checks import _steps_doc
    args = [a for a in argv if not a.startswith("--")]
    opt = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    if not args:
        print(__doc__)
        return 2
    rd = Path(args[0])
    plan_p = Path(opt["plan"]) if "plan" in opt else max(
        rd.glob("layers_r*/edit_plan.json"), key=lambda q: int(q.parent.name.split("_r")[-1]))
    plan = json.loads(plan_p.read_text(encoding="utf-8"))
    doc, _ = _steps_doc(rd, plan)
    by_id = {st["id"]: st for st in doc["steps"]}
    out = Path(opt.get("out") or plan_p.parent / "checks")
    out.mkdir(parents=True, exist_ok=True)
    want = set(opt["only"].split(",")) if "only" in opt else set(NAMES)
    fs = run(rd, plan, by_id, out, want)
    (out / "r643_findings.json").write_text(json.dumps(fs, indent=1, ensure_ascii=False), encoding="utf-8")
    stops = [f for f in fs if f.get("stop")]
    print(f"{rd.name} ({plan_p}): {len(fs)} findings, {len(stops)} stops")
    for f in fs:
        print(f"  {'STOP ' if f.get('stop') else ''}{f['rule']} {f.get('tc') or ''} {f.get('step') or ''}: {f['what']}")
    return 1 if stops else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
