"""Display text -> spoken text (SPEC §5.5), keeping a character map so word timings can be read back in display text.

Matching is whole-word and case-sensitive, and the longest match wins. A term may give a different spelling per engine
(`by_engine`), since each voice stumbles on different words.

The series' spellings (R313 item 7: Quick Sight, IATA, JSON) are in exercises/pronunciation_common.json, each naming
the exercises it leaves out ("skip_exercises") or, instead, the only ones it is for ("only_exercises"): R260 gave them
to Section B, and Section A's lines say "Quick Sight", JSON and IATA as written, so a common entry reaching them would
change their spoken text and their cache keys. entries() reads both files for both loaders (load_terms here,
phonemes.load).
"""
import json
import re

from pipeline.config import EXERCISES


def applies(term, exercise):
    """True when a pronunciation entry is for this exercise: not named in its "skip_exercises", and named in its
    "only_exercises" when it has one (R313 item 7)."""
    return exercise not in term.get("skip_exercises", ()) and exercise in term.get("only_exercises", (exercise,))


def entries(exercises, exercise, own="pronunciation.json"):
    """[(path, entry)]: exercises/pronunciation_common.json's entries for this exercise (applies()), then the
    exercise's own file's (own: its file name; a second voice may have its own file). An own entry replaces a common
    one with the same display text, as respell() always let the later one win."""
    by = {}
    for path in (exercises / "pronunciation_common.json", exercises / exercise / own):
        if path.exists():
            for t in json.loads(path.read_text(encoding="utf-8"))["terms"]:
                if applies(t, exercise):
                    by.pop(t["display"], None)
                    by[t["display"]] = (path, t)
    return list(by.values())


SERIES_OK = "series_ok"     # an own entry's waiver for series_conflicts: the reason, in David's words


def _whole(term):
    """A pattern for `term` as a whole word, any case (respell()'s own word edges)."""
    return re.compile(r"(?<![\w-])" + re.escape(term) + r"(?![\w-])", re.I)


LAC_IN = re.compile(r"(?<![a-z])lac", re.I)    # R666: LAC in a display text, in a name too ("daily_avg_lac"), not "Black"
LACK = re.compile(r"\black(?:s|-)?\b", re.I)   # ... said as the word "lack" (U4's R108 review, S7)


def series_conflicts(exercises, exercise, engine, own="pronunciation.json"):
    """R616 (one pronunciation for a term across a series): the exercise's own entries that respell a term the series
    file sets, as lines for the build's stop; [] when none. 04-B to 04-E's own files spelled IATA "eye-AH-tuh" in plain
    text over the series' IPA entry (entries() lets the own entry win), and the clone read it differently from line to
    line (David, 2026-11-18). Two kinds, both against the series entries that apply to this exercise (applies()):

    - the same term, any case ("Iata" against the series' "IATA"): the own entry must say exactly what a series entry
      of that term says for this engine, stand-in and IPA both. A plain copy passes (Section B's files keep copies of
      the entries R260 gave them, and a copy changes no spoken text);
    - a longer entry that holds the term as a whole word ("IATA is the airport code", there for W31's pause): its
      spoken text must hold the series' stand-in as often as its display text holds the term ("iata - is the airport
      code"), so the IPA still reaches the word (phonemes.subs looks for stand-ins inside respelled pieces).

    An own entry with a "series_ok" reason is let through (a call of David's on one video, recorded where it is made).
    """
    common, mine = exercises / "pronunciation_common.json", exercises / exercise / own
    if not (common.exists() and mine.exists()):
        return []
    said = lambda t: t.get("by_engine", {}).get(engine, t["spoken"])
    series = {}
    for c in json.loads(common.read_text(encoding="utf-8"))["terms"]:
        if applies(c, exercise):
            series.setdefault(c["display"].casefold(), []).append(c)
    out = []
    for t in json.loads(mine.read_text(encoding="utf-8"))["terms"]:
        if not applies(t, exercise) or t.get(SERIES_OK):
            continue
        if LAC_IN.search(t["display"]) and LACK.search(said(t)):
            out.append(f"{t['display']!r} spoken {said(t)!r}: R666, LAC is said letter by letter, never 'lack' "
                       "(the series entries: LAC 'L A C', LAC-A 'L A C dash A', LAC-W 'L A C dash W'). Write 'L A C' "
                       "for it in the spoken text, or delete the entry")
            continue
        same = series.get(t["display"].casefold())
        if same is not None:
            if not any(said(t) == said(c) and t.get("ipa") == c.get("ipa") for c in same):
                c = same[0]
                out.append(f"{t['display']!r} spoken {said(t)!r}" + (f" (ipa {t['ipa']!r})" if "ipa" in t else "")
                           + f": the series says {c['display']!r} as {said(c)!r}"
                           + (f" (ipa {c['ipa']!r})" if "ipa" in c else "") + ". Delete the exercise's entry")
            continue
        for fold, cs in series.items():
            n = len(_whole(fold).findall(t["display"]))
            stands = sorted({said(c) for c in cs}, key=len, reverse=True)
            if n and sum(len(_whole(s).findall(said(t))) for s in stands) < n:
                out.append(f"{t['display']!r} spoken {said(t)!r}: it holds the series term {cs[0]['display']!r}, "
                           f"which the series says as {stands[0]!r}"
                           + (f" (ipa {cs[0]['ipa']!r})" if "ipa" in cs[0] else "")
                           + f". Write {stands[0]!r} for it in the spoken text")
    return out


def load_terms(exercise, engine, own="pronunciation.json"):
    """The common spoken forms, then the exercise's own (entries()). An entry spoken as it's written is left out, unless
    it carries an "ipa" (R260, pipeline.narration.phonemes): its stand-in may be the display text itself ("iata"), and
    it must still be a respelled piece for the IPA to be sent."""
    terms = []
    for _, t in entries(EXERCISES, exercise, own):
        spoken = t.get("by_engine", {}).get(engine, t["spoken"])
        if spoken != t["display"] or "ipa" in t:
            terms.append({"display": t["display"], "spoken": spoken, "tighten": t.get("tighten", False)})
    return sorted(terms, key=lambda t: -len(t["display"]))


OVERRIDE = "override"     # the respelled flag of a narration.spoken override's one piece (truthy, like True)


def respell(text, terms, override=None):
    """Returns (spoken, pieces, tighten). pieces: (disp_start, disp_end, spoken_start, spoken_end, respelled), covering
    both texts in order; respelled is True for a term, OVERRIDE for a narration.spoken override's piece."""
    if override:                                    # narration.spoken: a one-off for this line, mapped as one piece
        return override, [(0, len(text), 0, len(override), OVERRIDE)], []
    if terms:
        pat = re.compile(r"(?<![\w-])(" + "|".join(re.escape(t["display"]) for t in terms) + r")(?![\w-])")
        by = {t["display"]: t for t in terms}
    pieces, out, tighten, pos, sp = [], [], [], 0, 0
    for m in (pat.finditer(text) if terms else []):
        if m.start() > pos:
            plain = text[pos:m.start()]
            pieces.append((pos, m.start(), sp, sp + len(plain), False))
            out.append(plain)
            sp += len(plain)
        t = by[m.group(1)]
        pieces.append((m.start(), m.end(), sp, sp + len(t["spoken"]), True))
        out.append(t["spoken"])
        sp += len(t["spoken"])
        if t["tighten"]:
            tighten.append(t["display"])
        pos = m.end()
    if pos < len(text):
        pieces.append((pos, len(text), sp, sp + len(text) - pos, False))
        out.append(text[pos:])
    return "".join(out), pieces, sorted(set(tighten))


def _holder(pieces, spans):
    """The respelled flag of the one piece holding all the display words (spans: their (start, end) in the display
    text), two or more of them; None when no piece holds them all. Every word in such a piece maps back to the piece's
    whole time span (spoken_to_display)."""
    if len(spans) < 2:
        return None
    return next((rs for ds, de, _, _, rs in pieces if rs and all(ds <= a and b <= de for a, b in spans)), None)


def one_piece(pieces, spans):
    """True when a narration.spoken override holds all of a line's display words (two or more), so they all get the
    whole line's time span (the Athena intro: 99 words, each timed 0.0 to 38.16 s). A line that is exactly one term
    of the pronunciation table ("Amazon Quick Sight.") is not this: its words share the term's span by design."""
    return _holder(pieces, spans) == OVERRIDE


def one_term(pieces, spans):
    """True when the line is exactly one respelled term of the table (two or more display words in it): its words
    share one time span by design, so the build's timed check lets it through (Fable's R108 review)."""
    return _holder(pieces, spans) is True


SENTENCE_STOP = re.compile(r"[.?!…]+[\"'”’)\]]*\s+(?=\S)")     # a stop, any closing quote or bracket, a space, a word


def spans_sentence(text, spoken, pieces):
    """A respelled term can't span a sentence end (job FG, 2026-11-16, FABLE_B's S1): [(display, spoken)] for each
    term piece whose display text has a stop followed by a space and a word, not an abbreviation's
    (pipeline.edit.sentences.ABBREV, NUMBERED), and whose spoken text keeps sentence punctuation before a word too.
    Every display word of a term is timed as the whole term (spoken_to_display), and a stop between two words timed
    as one is read as part of a name, not a sentence's end (sentences.same_block): right for "B. Dashboard Actions"
    spoken "B Dashboard Actions", and wrong, silently, for an entry written across two sentences to force a pause
    ("...of the whole. We'll build..." spoken "...of the whole... We'll build...", 06-C's intro once): no S7 or R62
    beat, no run-on check, one caption cue through the sentence end. The build refuses such a term before anything is
    voiced; the pause it wanted is the line's `pauses` (R490). A narration.spoken override's piece is not a term (the
    build refuses a whole line mapped as one piece on its own, one_piece)."""
    from pipeline.edit.sentences import ABBREV, NUMBERED
    out = []
    for ds, de, ss, se, respelled in pieces:
        if respelled is not True:
            continue
        disp = text[ds:de]
        for m in SENTENCE_STOP.finditer(disp):
            head = text[:ds + m.start()] + m.group(0).strip()
            if ABBREV.search(head) or (NUMBERED.search(head) and disp[m.end():m.end() + 1].isdigit()):
                continue
            if SENTENCE_STOP.search(spoken[ss:se]):
                out.append((disp, spoken[ss:se]))
                break
    return out


TWO_WAY = re.compile(r"(?<![\w'’-])(read|lead|live|lives|close|record|records|present|presents)(?![\w'’-])", re.I)
# R359, W25: words a voice can say two ways (the rule's list, with the inflections that are two-way too; "reads",
# "closes" and "leads" have one sound and aren't here). Extend it when a voice misreads another.


def two_way(text, spoken, pieces, kept=()):
    """R359, W25: the words of a line's display text a voice could say two ways that nothing spells: [(position, word)].
    A word is spelled when it is inside a respelled piece (a pronunciation term, or the line's own narration.spoken
    override) whose spoken text no longer holds a two-way word (a label's "- Close" only adds a pause, and an override
    that still says "read" spells nothing: Fable's R108 S2), or inside a pronunciation entry spoken as it's written
    (kept: those entries' display texts; load_terms leaves them out, so they make no piece), which records that the
    word was heard and is right."""
    held = [(ds, de) for ds, de, ss, se, rs in pieces if rs and not TWO_WAY.search(spoken[ss:se])]
    if kept:
        pat = re.compile(r"(?<![\w-])(" + "|".join(re.escape(k) for k in sorted(kept, key=len, reverse=True))
                         + r")(?![\w-])")
        held += [m.span() for m in pat.finditer(text)]
    return [(m.start(), m.group(0)) for m in TWO_WAY.finditer(text)
            if not any(a <= m.start() and m.end() <= b for a, b in held)]


def spoken_to_display(pieces, s0, s1):
    """Spoken character range -> display character range. Inside a respelled term, the whole term."""
    d0 = d1 = None
    for ds, de, ss, se, respelled in pieces:
        if se <= s0 or ss >= s1:
            continue
        lo = ds if respelled else ds + (max(s0, ss) - ss)
        hi = de if respelled else ds + (min(s1, se) - ss)
        d0 = lo if d0 is None else min(d0, lo)
        d1 = hi if d1 is None else max(d1, hi)
    return d0, d1
