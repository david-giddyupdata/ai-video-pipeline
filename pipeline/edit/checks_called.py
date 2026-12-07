"""Listing checks from David's review of 2026-12-02 (evening; research/reviews/qs27_david_20261202_eve/REVIEW.md), built
by job H4 of the Quick Sight 2027 batch (research/qs2027/H4/DONE_H4.md says why the older checks let each note through).
Every finding's rule ends " listed" (or " waived"): the line check shows it in the report and makes no marker and no
stop. AIDV_H4_STOP names the checks whose firm class stops instead (a comma list of the names below; unset: none),
never in a video David passed. On their own:

    python -X utf8 -m pipeline.edit.checks_called runs/<run_id> [--plan=<edit_plan.json>] [--only=<name>,...]
                                                  [--out=<folder for the frames and the report>]

  called_out    P1   notes 4, 6, 10, 11, 19 to 21: a clause that says a window, editor or page opens (kind "window"),
                     describes a visual ("This sheet has a table", "The table shows ...": "visual"), says something
                     new appears ("new"), or names values one by one ("Technology has the tallest bar, then
                     Furniture": "items"; a pane or menu that opens: "pane", soft) has a mark of its own: a mark
                     layer whose drawing starts from CALL_LEAD_S before the clause's first word to CALL_LAG_S after
                     its last. The mark on a click's own target is not the result's mark, the camera framing the
                     thing is not a mark (note 4: "the camera zooms out but nothing points at the visual"), and a
                     mark left up from an earlier clause only softens the finding. Clauses under a chapter card, and
                     clauses that are conditions, negatives or general statements ("If ...", "has no visual yet",
                     "A table can hold ..."), are left out. A step's `not_pointed` phrase or `marks_ok`
                     {"called_out": reason} waives it. Firm class (AIDV_H4_STOP): window, visual, new.
  formula_read  K11  note 12: a formula read aloud is readable on a phone. A step that types a call (a formula or
                     SQL: `name(`) and has no `reads` of its own: on each sentence of its line that explains the
                     formula (and of the line-only steps straight after it), the OCR words that hold one of the
                     formula's words are measured in the output frame (K7's measure); the sentence where they read
                     smallest is listed when under FORMULA_AIM_PX (36), and says so when under FORMULA_FLOOR_PX (27:
                     the firm class). A code word's box holds its brackets and braces, about a third taller than its
                     letters, so these are K11's 26 and 20 px for plain words. David's two readings: 10's formula at
                     2.27x, 31 px here ("may not be zoomed in enough"); H3's cure at 2.84x, about 39 px.
  word_cut      S13  notes 2 and 5: an edit inside a word. A voice clip split in two (a beat put in, or a stretch
                     taken out) where the cut has under CUT_QUIET_S of quiet before it and the voice is back above
                     CUT_AFTER_DB within CUT_AFTER_S after it: sound runs through the cut. Firm class: the cut is
                     CUT_INSIDE_S or more inside an aligned word, or the voice is above CUT_STRONG_DB right before
                     it. (Ordinary beats measure 80 ms or more of quiet after the cut and -51 dB or lower there;
                     08's "A .csv" -12/-13 dB with no quiet, 09's "selected" -44/-22 dB inside the word.)

A check that raises gives "<rule> not run listed" (the module is listing only, so a crash here never stops a round).
"""
import hashlib
import json
import os
import re
import statistics
import sys
from pathlib import Path

from pipeline.edit import linecheck as lc
from pipeline.edit import sentences
from pipeline.edit.camera import cam_at
from pipeline.edit.checks import _clip_samples, _norm, _windows_db, finding, passed_video
from pipeline.narration import timing

NAMES = ("called_out", "formula_read", "word_cut")
RULES = {"called_out": "P1", "formula_read": "K11", "word_cut": "S13"}


def _stops(check, plan):
    """True when AIDV_H4_STOP names the check and David hasn't passed this video: its firm class stops."""
    on = {x.strip() for x in os.environ.get("AIDV_H4_STOP", "").split(",") if x.strip()}
    return check in on and not passed_video(plan)


def played(n):
    """A narration entry's display text, its aligned words, and each word's (start, end) in edit time (None for a
    word the edit left out)."""
    meta = timing.of(n)
    text, ws = meta["display_text"], meta["words"]
    parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n.get("audio_s") or n.get("length") or 1e9}]
    at = []
    for w in ws:
        p = next((p for p in parts if p["in"] - 0.02 <= w["start"] < p["out"] + 0.02), None)
        at.append(None if p is None else (p["at"] + w["start"] - p["in"], p["at"] + w["end"] - p["in"]))
    return text, ws, at


# ------------------------------------------------------------------------------------------------------- called_out
CALL_LEAD_S = 0.9       # a mark for a clause may start drawing this long before the clause's first word
CALL_LAG_S = 0.15       # ... or this long after its last
CLAUSE_CUT = re.compile(r",\s+(?:and|so|but|then|which|where|because|with)\b|[;:]\s")
VIS = (r"(?:pivot table|table|bar chart|line chart|chart|map|visual|diagram|KPI|donut|pie|tree map|gauge|legend|"
       r"control|slider|sparklines?|heat map|waterfall|funnel|scatter plot|histogram|box plot|word cloud|sankey|"
       r"bullet chart|dashboard)")
WINDOW_RE = re.compile(r"\b(?:window|editor|dialog|page|screen|wizard|form)\b.*\b(?:opens|appears?|comes up|shows up|"
                       r"loads?|is back)\b|\b(?:opens|appears?)\b.*\b(?:window|editor|dialog)\b", re.I)
VISUAL_RE = re.compile(
    r"\b(?:sheet|it|page|tab|analysis|dashboard|view|canvas)\b.{0,25}\b(?:has|shows|holds|opens (?:with|on)|lists|"
    r"carries)\b.*\b" + VIS + r"\b|"
    r"^(?:and |so |but |then |now )?(?:the|this|that|a|an|its|each|our|both|one|two) [\w' -]{0,30}\b" + VIS +
    r"s?\b.{0,40}\b(?:shows?|lists?|has|have|now|draws?|redraws?|appears?|is back|changes?|shrinks?|narrows?|follows?|"
    r"reads?|says?|stays?|keeps?|updates?|fills?|sits?|holds?|becomes?|turns?|goes|comes|grows?|moves?)\b", re.I)
NEW_RE = re.compile(
    r"\b(?:new|empty|blank|second|third|another|more)\b.{0,40}\b(?:visual|table|chart|sheet|tab|rows?|columns?|field|"
    r"card|step|box(?:es)?|rule|control|wells?|section|line|entry|option|button|tile|node|dataset|icon)\b.*\b(?:appears?|"
    r"lands?|is added|are added|opens?|shows up|comes in|is created|joins?|is placed)\b|"
    r"\b(?:appears?|lands?|is added|are added)\b", re.I)
PANE_RE = re.compile(r"\b(?:pane|panel|menu|list|settings|palette|grid|section|rule|action|drop-?down|picker|calendar|"
                     r"tooltip|options?)\b.*\b(?:opens?|open|appears?|comes up|drops down|unfolds?|expands?)\b", re.I)
ITEM_VERB = (r"(?:has|have|had|is|are|was|were|still|sells?|earns?|leads?|comes?|shows?|loses?|lost|made|makes?|gets?|"
             r"got|takes?|stands?|sits?|drops?|rises?|falls?|tops?|ranks?|holds?|keeps?|stays?|now|alone|reads?|runs?|"
             r"goes|accounts?|brings?|carries|carry|ends?|starts?|moves?|jumps?|grows?|grew|shrinks?|beats?|trails?|"
             r"follows?|turns?)")
ITEM_RE = re.compile(r"^(?:and |but |yet |so |then |while |though |with |only )?((?:[A-Z][\w&'-]*)(?: (?:and |of )?"
                     r"[A-Z0-9][\w&'-]*){0,3})(?:'s [\w -]{1,25})? " + ITEM_VERB + r"\b|"
                     r"^(?:and )?then ((?:[A-Z][\w&'-]*)(?: [A-Z0-9][\w&'-]*){0,3})[.,]?$")
ITEM_STOP = set(
    "This The It Now Then Next In I'll I And But So Yet That These Those A An Its Their They We We'll Let's Here There "
    "With For From On Under At To Each Both Our Your You If When Because As Only One Two Three Four Five Six Every All "
    "No Not Before After Once Since While Quick Amazon Otherwise Of By Also Still Again Instead First Second Third Last "
    "Either Any Some Most Many What Which Where How Why Who Up Down Above Below Beside Without Inside Nothing "
    "Everything Something Another Other Such Just Even Like Unlike Over Between Across Along Through Until Later "
    "Earlier Today Finally Lastly Together Readers Reader Viewers People Sales Profit Let".split())
CONDITION_RE = re.compile(r"^(?:and |so |but |then |now )?(?:if|when|whenever|each time|every time|once|until|before|"
                          r"after|while|because|since|unless|as soon as)\b", re.I)
GENERAL_RE = re.compile(r"\b(?:can|could|will|would|we'll|you'll|should|may|might|must|suits?|no|not|never|without|"
                        r"nothing|none)\b|n't\b", re.I)
RELATIVE_RE = re.compile(r"\b(?:as|that|which|where|when|once|until|how|what)(?:\s+(?:it|they|this|that))?\s*$", re.I)
INSTRUCTION_RE = re.compile(r"\b(?:I'll|I will|we'll|let's|I)\s+(?:[\w-]+\s+){0,2}?(?:click|double-click|right-click|"
                            r"open|choose|select|expand|press|drag|type|check|pick|scroll|point|hover|shut|close|use|"
                            r"set|turn|switch|go|leave|keep|clear|drop|move)\b|"
                            r"^(?:and |then |so )?(?:in|on|under|from|at)\b[^,]*,\s+(?:choose|click|pick|select)\b", re.I)
PRONOUN_START = re.compile(r"^(?:and |but |so |then )?(?:they|it|these|those|he|she|you|we)\b", re.I)
COMPARES = re.compile(r"\b(?:\w+est|more|less|most|least|ahead|behind|next|higher|lower|taller|shorter|bigger|smaller|"
                      r"longer|above|below|\d[\d,.]*%?)\b", re.I)
BE_HAVE = re.compile(r"^(?:is|are|was|were|has|have|had|still|now|alone)$", re.I)
FIRM = ("window", "visual", "new")
KIND_SAYS = {"window": "says a window opens", "visual": "describes a visual", "new": "says something new appears",
             "items": "names values one by one", "pane": "says a pane or menu opens"}


def kind_of(clause):
    """The kind of call-out a clause makes, or None."""
    if CONDITION_RE.search(clause) or INSTRUCTION_RE.search(clause):
        return None                                   # a condition, or what the narrator does ("I'll click ...")
    general = bool(GENERAL_RE.search(clause))
    opens = re.search(r"\b(?:appears?|lands?|is added|are added|opens?|shows up|comes up|comes in|is created|joins?|"
                      r"is placed|drops down|unfolds?|expands?)\b", clause, re.I)
    relative = bool(opens and RELATIVE_RE.search(clause[:opens.start()]))   # "the list that opens"
    if WINDOW_RE.search(clause) and not relative:
        return "window"
    if not general and VISUAL_RE.search(clause):
        return "visual"
    m = NEW_RE.search(clause)
    if m and not general and not relative and not (m.group(0) == (opens.group(0) if opens else None)
                                                   and PRONOUN_START.search(clause)):
        return "new"                                  # (a bare "they appear in PDF exports" is no new thing)
    if PANE_RE.search(clause) and not relative:
        return "pane"
    m = ITEM_RE.search(clause)
    if m and not general and (m.group(1) or m.group(2) or "").split(" ")[0] not in ITEM_STOP:
        verb = re.search(r" (" + ITEM_VERB + r")\b", clause[len(m.group(1) or ""):])
        if m.group(2) or not verb or not BE_HAVE.match(verb.group(1)) or COMPARES.search(clause):
            return "items"                            # "String is the type for text" defines; "Technology has the
    return None                                       # tallest bar" names a value on the chart


def clauses(text, ws):
    """[(sentence, [(clause, first word index, last word index)])] of a line's display text and aligned words."""
    cuts = [b["after"] for b in sentences.breaks(text, ws)] + [len(ws) - 1]
    out, a = [], 0
    for z in cuts:
        if z < a:
            continue
        c0, end = ws[a]["char"][0], ws[z]["char"][1]
        while end < len(text) and not text[end].isspace():
            end += 1                                  # the sentence's closing punctuation
        sent = text[c0:end]
        edges = [0] + [m.start() for m in CLAUSE_CUT.finditer(sent)] + [len(sent)]
        cl = []
        for x, y in zip(edges, edges[1:]):
            ctext = sent[x:y].strip(" ,;:")
            idx = [i for i in range(a, z + 1) if c0 + x <= ws[i]["char"][0] < c0 + y]
            if ctext and idx:
                cl.append((ctext, idx[0], idx[-1]))
        out.append((sent.strip(), cl))
        a = z + 1
    return out


def _mark_box(m):
    a, c = m["from"], m["to"]
    return (min(a["x"], c["x"]), min(a["y"], c["y"]), max(a["x"], c["x"]), max(a["y"], c["y"]))


def _on_click(m, clicks, targets, pad=8, reach=60):
    """True when the mark is on the target of one of the step's own clicks: a box holding the click point (or half
    inside the target's logged box), an arrow whose head is near it. Such a mark shows where the click goes, never
    what the click brings."""
    if m.get("drag_arrow"):
        return False
    if m.get("kind") == "arrow":
        hx, hy = m["to"]["x"], m["to"]["y"]
        return any(abs(hx - c["at"]["x"]) <= reach and abs(hy - c["at"]["y"]) <= reach for c in clicks)
    x0, y0, x1, y1 = _mark_box(m)
    if any(x0 - pad <= c["at"]["x"] <= x1 + pad and y0 - pad <= c["at"]["y"] <= y1 + pad for c in clicks):
        return True
    area = (x1 - x0) * (y1 - y0)
    for b in targets:                                 # the step's logged click targets, whatever its clicks
        ix = max(0.0, min(x1, b[2]) - max(x0, b[0]))
        iy = max(0.0, min(y1, b[3]) - max(y0, b[1]))
        if area > 0 and ix * iy >= 0.5 * area:
            return True
    return False


def check_called_out(plan, by_id, words_of=played):
    marks = [m for m in (plan.get("marks") or {}).get("layers") or [] if "draw0" in m and "from" in m and "to" in m]
    all_clicks = (plan.get("cursor") or {}).get("clicks") or []
    targets = {}
    for t in plan.get("click_targets") or []:
        targets.setdefault(t["step"], []).append(tuple(t["box"]))
    stop = _stops("called_out", plan)
    out = []
    for n in plan.get("narration") or []:
        sid = n["step"]
        st = by_id.get(sid) or {}
        if st.get("card_s") and not st.get("card_until"):
            continue                                  # a chapter card's line names nothing on screen
        text, ws, at = words_of(n)
        if not ws:
            continue
        first = 0
        if st.get("card_s") and st.get("card_until"):  # the words before card_until are said over the card
            first = next((i for i, w in enumerate(ws) if w["word"].strip(".,;:!?\"'") == st["card_until"]), 0)
        why = (st.get("marks_ok") or {}).get("called_out")
        waived = [k.lower() for k in (st.get("not_pointed") or {})]
        clicks = [c for c in all_clicks if c["step"] == sid]
        own = [m for m in marks if m.get("step") == sid and _on_click(m, clicks, targets.get(sid) or [])]
        own_ids = {id(m) for m in own}
        for sent, cl in clauses(text, ws):
            items = []
            for ctext, i0, i1 in cl:
                kind = kind_of(ctext)
                span = [at[i] for i in range(i0, i1 + 1) if at[i] is not None]
                if kind is None or i0 < first or not span:
                    continue
                c0, c1 = span[0][0], span[-1][1]
                if any(c0 - CALL_LEAD_S <= m["draw0"] <= c1 + CALL_LAG_S for m in marks if id(m) not in own_ids):
                    continue
                up = [m for m in marks if id(m) not in own_ids and m["draw0"] < c0 - CALL_LEAD_S
                      and (m["fade0"] if m.get("fade0") is not None else m["draw0"]) > (c0 + c1) / 2]
                if kind == "items":
                    items.append((ctext, c0, up))
                    continue
                out.append(_called(plan, sid, kind, ctext, sent, c0, up, why, waived, stop))
            if items:                                 # one finding for the values a sentence names one by one
                ctext = ", ".join(i[0].rstrip(".") for i in items)
                out.append(_called(plan, sid, "items", ctext, sent, items[0][1], [u for i in items for u in i[2]], why,
                                   waived, stop))
    return out


def _called(plan, sid, kind, ctext, sent, t, up, why, waived, stop):
    phrase = next((k for k in waived if k in ctext.lower()), None)
    soft = kind == "pane" or bool(up)
    if why or phrase:
        rule = "P1 waived"
    elif stop and kind in FIRM and not up:
        rule = "P1"
    else:
        rule = "P1 soft listed" if soft else "P1 items listed" if kind == "items" else "P1 listed"
    k = cam_at(plan["camera"], t, plan["width"], plan["height"])[0]
    what = (f"{sid} {KIND_SAYS[kind]} (\"{ctext[:90]}\") and no mark is drawn for it"
            + (" (a mark drawn earlier is still up: look whether it is on this)" if up else "")
            + f"; the camera is at {k:.2f}x. A box round a visual, a table or a window's title as it is named, an "
              "arrow to each value as it's named (David, 2026-12-02); the camera's framing and a click's own mark "
              "don't count. A reason not to: the step's `marks_ok` {\"called_out\": ...} or a `not_pointed` phrase"
            + (f": waived, {why or 'not_pointed ' + repr(phrase)}" if why or phrase else ""))
    return finding("called_out", rule, t, what, step=sid, kind=kind, clause=ctext, sentence=sent[:200],
                   zoom=round(k, 2), up=len(up))


# ----------------------------------------------------------------------------------------------------- formula_read
CODE_RE = re.compile(r"[A-Za-z_]\w*\(")                # a call: a calculated field's formula, or SQL
CODE_CHARS = set("(){}[]$'\"=<>,")                     # an OCR word of the formula carries one of these, or is a token
FORMULA_AIM_PX = 36                                    # K11's 26 px aim on a code word's box (brackets and all)
FORMULA_FLOOR_PX = 27                                  # K11's 20 px floor, the same way
EXPLAINS = re.compile(r"\b(?:formula|function|condition|parameter|dollar sign|braces?|brackets?|quotes?|returns?|"
                      r"divided|argument|comma|partition|level|field|sum|average|total|query|select)\b", re.I)


def typed_code(step):
    a = (step or {}).get("action") or {}
    t = a.get("text")
    return t if a.get("type") == "type" and isinstance(t, str) and CODE_RE.search(t) else None


def code_tokens(code):
    """The formula's own words, as OCR would read them (letters and digits, lower case), four letters or more."""
    return list(dict.fromkeys(_norm(t) for t in re.findall(r"[A-Za-z_][A-Za-z_0-9]{3,}", code)))


def _sentence_spans(n, words_of=played):
    """[(sentence, start, end)] in edit time, the played words only."""
    text, ws, at = words_of(n)
    out = []
    for sent, cl in clauses(text, ws) if ws else []:
        idx = [i for _, i0, i1 in cl for i in range(i0, i1 + 1) if at[i] is not None]
        if idx:
            out.append((sent, at[idx[0]][0], at[idx[-1]][1]))
    return out


def formula_jobs(plan, by_id, words_of=played):
    """[(typing step, code, tokens, [(step, sentence, t)])]: for each step that types a call and has no `reads`, the
    sentences that explain it (its own line's after the first, which is said while it is typed, and those of the
    line-only steps straight after it), each with the edit time its frame is read at (the sentence's middle)."""
    narr = plan.get("narration") or []
    order = [n["step"] for n in narr]
    jobs = []
    for j, n in enumerate(narr):
        st = by_id.get(n["step"]) or {}
        code = typed_code(st)
        if not code or st.get("reads"):
            continue
        toks = code_tokens(code)
        said = re.compile(r"\b(?:" + "|".join(re.escape(t) for t in re.findall(r"[A-Za-z]{4,}", code)) + r")\b", re.I) \
            if re.findall(r"[A-Za-z]{4,}", code) else None
        talks = lambda s: bool(EXPLAINS.search(s) or (said and said.search(s)))
        spans = _sentence_spans(n, words_of)
        mine = [(n["step"], s, (a + b) / 2) for s, a, b in (spans[1:] if len(spans) > 1 else spans) if talks(s)]
        for k in range(j + 1, len(narr)):
            nx = by_id.get(order[k]) or {}
            if ((nx.get("action") or {}).get("type") or "none") != "none":
                break
            mine += [(order[k], s, (a + b) / 2) for s, a, b in _sentence_spans(narr[k], words_of) if talks(s)]
        if not mine and spans:                # no sentence here or in the line-only steps after explains it: read
            mine = [(n["step"], spans[-1][0], max(spans[-1][2] - 0.3, spans[-1][1]))]   # at the line's end
        jobs.append((n["step"], code, toks, mine))
    return jobs


def code_heights(words, toks):
    """The heights (output px) of the OCR words that are part of the formula: a word that holds one of its tokens and
    carries a code character (a bracket, a brace, a quote, a comma, a comparison), so a field's name in a list
    beside the editor is not taken for the formula."""
    hs = []
    for w in words:
        n = _norm(w[0])
        if n and any(t in n for t in toks) and (set(w[0]) & CODE_CHARS):
            hs.append(float(w[4]))
    return hs


def check_formula_read(run, plan, by_id, out_dir, words_of=played, seen_at=None):
    """seen_at: {edit time: OCR words} for the tests; else the frames are cut and read (lc.frames, lc.ocr)."""
    jobs = [j for j in formula_jobs(plan, by_id, words_of) if j[3]]
    if not jobs:
        return []
    if seen_at is None:
        times = sorted({round(t, 2) for _, _, _, ss in jobs for _, _, t in ss})
        sig = hashlib.sha256(json.dumps([plan["camera"], plan["segments"]], sort_keys=True).encode()).hexdigest()[:10]
        fdir = Path(out_dir) / f"formula_frames_{sig}"
        paths = lc.frames(run, plan, times, fdir)
        seen = lc.ocr(fdir)
        seen_at = {t: seen.get(p.name, []) for t, p in zip(times, paths)}
    stop = _stops("formula_read", plan)
    W, H = plan["width"], plan["height"]
    out = []
    for step, code, toks, ss in jobs:
        rows = []
        for sid, sent, t in ss:
            hs = code_heights(seen_at.get(round(t, 2), []), toks)
            if hs:
                rows.append((statistics.median(hs), t, sid, sent))
        if not rows:
            out.append(finding("formula_read", "K11 unread listed", ss[0][2], f"{step}: OCR reads none of the typed "
                               f"formula's words (\"{code[:50]}\") on the frames of the {len(ss)} sentence(s) that "
                               "explain it: look at the frames", step=step))
            continue
        px, t, sid, sent = min(rows)
        if px >= FORMULA_AIM_PX:
            continue
        k = cam_at(plan["camera"], t, W, H)[0]
        floor = px < FORMULA_FLOOR_PX
        rule = "K11" if floor and stop else "K11 formula listed" if floor else "K11 formula aim listed"
        out.append(finding(
            "formula_read", rule, t,
            f"{step}: the formula typed here (\"{code[:50]}\") reads {px:.0f} px tall at {k:.2f}x while {sid} says "
            f"\"{sent[:70]}\": under the {FORMULA_FLOOR_PX if floor else FORMULA_AIM_PX} px "
            f"{'floor' if floor else 'aim'} (K11; David, 2026-12-02: a formula read aloud is readable on a phone). "
            f"Measured on {len(rows)} of {len(ss)} explaining sentence(s), smallest to largest "
            f"{min(r[0] for r in rows):.0f} to {max(r[0] for r in rows):.0f} px. A closer shot on the formula box "
            "while it is explained (the step's zoom `on` with `read`), or `reads` to hold it to K11",
            step=step, px=round(px, 1), zoom=round(k, 2),
            readings=[{"step": r[2], "t": round(r[1], 2), "px": round(r[0], 1)} for r in sorted(rows, key=lambda r: r[1])]))
    return out


# --------------------------------------------------------------------------------------------------------- word_cut
CUT_WIN_S = 0.01        # the level is read in windows this long
CUT_LOOK_S = 0.30       # ... this far each side of the cut
CUT_QUIET_DB = -45.0    # a window under this is quiet
CUT_QUIET_S = 0.05      # under this much quiet right before the cut ...
CUT_AFTER_S = 0.05      # ... and the voice back within this long after it ...
CUT_AFTER_DB = -40.0    # ... above this: sound runs through the cut
CUT_STRONG_DB = -30.0   # firm: the voice above this in the CUT_AFTER_S before the cut,
CUT_INSIDE_S = 0.08     # or the cut this far inside an aligned word
CUT_MIN_GAP_S = 0.03    # a cut that neither puts in nor takes out this much is no edit a viewer hears


def check_word_cut(run, plan):
    stop = _stops("word_cut", plan)
    out = []
    for n in plan.get("narration") or []:
        parts = n.get("parts") or []
        if len(parts) < 2:
            continue
        x, sr = _clip_samples(Path(run) / n["src"])
        meta = timing.of(n)
        ws = meta["words"]
        for a, b in zip(parts, parts[1:]):
            e, s = a["out"], b["in"]
            put_in = b["at"] - (a["at"] + a["out"] - a["in"])
            if abs(put_in) < CUT_MIN_GAP_S and abs(s - e) < CUT_MIN_GAP_S:
                continue
            before = _windows_db(x, sr, max(0.0, e - CUT_LOOK_S), e, CUT_WIN_S)
            after = _windows_db(x, sr, s, min(len(x) / sr, s + CUT_LOOK_S), CUT_WIN_S)
            if not len(before) or not len(after):
                continue
            quiet = next((i for i, v in enumerate(before[::-1]) if v > CUT_QUIET_DB), len(before)) * CUT_WIN_S
            k = max(1, int(round(CUT_AFTER_S / CUT_WIN_S)))
            db_b, db_a = float(before[-k:].max()), float(after[:k].max())
            if quiet >= CUT_QUIET_S or db_a <= CUT_AFTER_DB:
                continue
            ends = (e, s) if s - e >= CUT_MIN_GAP_S else (e,)     # a stretch taken out: where the clip comes back too
            inside = next((w for w in ws if any(w["start"] + CUT_INSIDE_S < v < w["end"] - CUT_INSIDE_S for v in ends)),
                          None)
            firm = inside is not None or db_b > CUT_STRONG_DB
            near = [w["word"] for w in ws if any(w["start"] - 0.4 < v < w["end"] + 0.4 for v in ends)]
            t = a["at"] + a["out"] - a["in"]
            rule = "S13" if firm and stop else "S13 cut listed" if firm else "S13 cut weak listed"
            out.append(finding(
                "word_cut", rule, t,
                f"{n['step']}: the edit {e:.2f} s into its clip ("
                + (f"a {put_in:.2f} s pause put in" if put_in >= CUT_MIN_GAP_S else f"{s - e:.2f} s taken out")
                + f") runs through sound: {quiet * 1000:.0f} ms of quiet before it, the voice at {db_b:.0f} dB in the "
                f"{CUT_AFTER_S * 1000:.0f} ms before and {db_a:.0f} dB in the {CUT_AFTER_S * 1000:.0f} ms after"
                + (f", inside the word \"{inside['word']}\" ({inside['start']:.2f} to {inside['end']:.2f} s)"
                   if inside else f" (words there: {' '.join(near)})" if near else "")
                + ". Listen to it; the cure is the line split at that sentence break or the line voiced again "
                  "(David, 2026-12-02: a word lost its middle)",
                step=n["step"], clip_s=round(e, 3), quiet_ms=round(quiet * 1000), db_before=round(db_b, 1),
                db_after=round(db_a, 1), firm=firm, word=(inside or {}).get("word")))
    return out


# -------------------------------------------------------------------------------------------------------------- run
def run(run_dir, plan, by_id, out_dir, want):
    """The checks `want` asks for; one that raises says so in a listing and leaves the others to run."""
    jobs = [("called_out", lambda: check_called_out(plan, by_id)),
            ("formula_read", lambda: check_formula_read(run_dir, plan, by_id, out_dir)),
            ("word_cut", lambda: check_word_cut(run_dir, plan))]
    found = []
    for name, job in jobs:
        if name not in want:
            continue
        try:
            found += job()
        except Exception as e:                        # noqa: BLE001 (said in the report, the rest still run)
            found.append(finding(name, f"{RULES[name]} not run listed", None, f"{name} not run: {type(e).__name__}: "
                                 f"{str(e)[-200:]}"))
    return found


if __name__ == "__main__":
    from pipeline.edit.checks import _steps_doc
    sys.stdout.reconfigure(errors="replace")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=", 1)[0][2:]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    run_dir = Path(args[0]).resolve()
    pp = Path(opt["plan"]) if "plan" in opt else run_dir / "edit_plan.json"
    plan_ = json.loads(pp.read_text(encoding="utf-8"))
    out_ = Path(opt["out"]) if "out" in opt else pp.parent / "checks"
    out_.mkdir(parents=True, exist_ok=True)
    by_id_ = {s["id"]: s for s in _steps_doc(run_dir, plan_)[0]["steps"]}
    fs = run(run_dir, plan_, by_id_, out_, set(opt["only"].split(",")) if "only" in opt else set(NAMES))
    fs.sort(key=lambda f: (f["t"] is None, f["t"] or 0))
    (out_ / "called_findings.json").write_text(json.dumps(fs, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(fs)} finding(s) ({pp})")
    for f in fs:
        print(f" - {f['tc'] or '-'} {f['rule']} {f['check']}: {f['what']}")
