"""W32 (R410, David 2026-11-03): a spoken line has no commas where the speech runs on. A short alternative or aside
inside a sentence ("on time or early") isn't set off by commas, because the voice pauses at every comma (Conditional
Formatting: Background round 1, 05:01: "left on time, or early, that year"). A comma a speaker breathes at stays
("On average," after an opening phrase).

A flag in the script lint (job Q1, never a stop, never a pass): a pair of commas inside one sentence around

- an alternative of one to three words after "or" (ALT: ", or early,", ", or on time,", ", or LAC-A for short,"), the
  book's own form, or
- a short aside from a closed list (ASIDES: ", though,", ", say,", ", too,", ", on average,").

Measured on every exercise's 4,449 lines and variants (2026-12-05): two of each form. Not flagged: a single comma
("On average, ...", a list's "..., or West."), any other words between two commas (a clause, "..., I'll click Save,
..."; a list item), and a pair right after a one-word opener ("Then, too, ...": both commas close the opening). A flag
doesn't say the commas are wrong, and a line without one isn't cleared: the reviewer and David's ear decide (W32's
"review; David (by ear)").

The body is read as heard (a sentence goes on across steps where a line ends on a comma, semicolon or colon, or the
next starts lower-case, as script.spoken_sentences joins them); a flag goes to the step whose line holds the words
between the commas. The intro and outro (`frame`) and each variant are read alone. A step's `"lint": {"W32": "..."}`
keeps a flag seen, with its reason (script.split_waived).

    lint(steps, frame=())   [(step id, "W32", message)] in script order
"""
import re

WORD = r"[\w'’-]+"
ALT = re.compile(rf"(?<=\S),\s+(or\s+{WORD}(?:\s+{WORD}){{0,2}})\s*,")
ASIDES = ("too", "again", "though", "of course", "for example", "for instance", "say", "instead", "as well",
          "in turn", "in fact", "at least", "at most", "roughly", "approximately", "if any", "if needed",
          "if you like", "maybe", "perhaps", "also", "still", "so far", "for now", "this time", "once more",
          "once again", "in short", "as before", "as usual", "as expected", "on average", "in other words",
          "that is", "likewise", "similarly", "anyway", "after all", "for short", "then")
ASIDE = re.compile(r"(?<=\S),\s+(" + "|".join(a.replace(" ", r"\s+") for a in sorted(ASIDES, key=len, reverse=True))
                   + r")\s*,", re.I)
SENTENCE_END = re.compile(r"[.!?][\"')\]]*\s+")
JOINS = re.compile(r"[,;:]$")


def _heard(steps):
    """[(text, [(offset, step id)])]: the body's lines joined as heard (a line ending on , ; : or a next line starting
    lower-case goes on), each chunk with where each step's line starts in it."""
    out, chunk, starts = [], "", []
    for s in steps:
        text = ((s.get("narration") or {}).get("text") or "").strip()
        if not text:
            continue
        if chunk and not text[:1].islower() and not JOINS.search(chunk):
            out.append((chunk, starts))
            chunk, starts = "", []
        chunk += " " if chunk else ""
        starts.append((len(chunk), s["id"]))
        chunk += text
    if chunk:
        out.append((chunk, starts))
    return out


def _sentence(text, at):
    """The sentence of `text` holding character `at`."""
    cuts = [0] + [m.end() for m in SENTENCE_END.finditer(text)]
    a = max(c for c in cuts if c <= at)
    nxt = [c for c in cuts if c > at]
    return text[a:(nxt[0] if nxt else len(text))].strip()


def flags(text):
    """[(char start of the words between the commas, the words, "alternative" | "aside")] in one text."""
    out = []
    for kind, rx in (("alternative", ALT), ("aside", ASIDE)):
        for m in rx.finditer(text):
            head = text[:m.start()]
            cut = max([0] + [x.end() for x in SENTENCE_END.finditer(head)])
            if re.fullmatch(r"\s*[\w'’-]+\s*", head[cut:]):      # "Then, too, ...": the pair closes a one-word opener
                continue
            out.append((m.start(1), " ".join(m.group(1).split()), kind))
    return sorted(out)


def _message(phrase, kind, sentence, pre=""):
    what = "a short alternative" if kind == "alternative" else "a short aside"
    return (pre + f"\", {phrase},\" in \"{sentence}\": {what} set off by a pair of commas; the voice pauses at every "
            "comma, and a person saying it wouldn't (W32, R410: \"left on time or early that year\"). Drop the pair "
            "unless a speaker would breathe there; a line that keeps it says why in its `lint` (W32). A flag for the "
            "reviewer, not a verdict")


def lint(steps, frame=()):
    """[(step id, "W32", message)]: each flagged pair, the body as heard, then the intro and outro and the variants
    alone."""
    out = []
    for chunk, starts in _heard(steps):
        for at, phrase, kind in flags(chunk):
            sid = next(sid for off, sid in reversed(starts) if off <= at)
            out.append((sid, "W32", _message(phrase, kind, _sentence(chunk, at))))
    for s in frame:
        text = (s.get("narration") or {}).get("text") or ""
        out += [(s["id"], "W32", _message(p, k, _sentence(text, at))) for at, p, k in flags(text)]
    for s in list(steps) + list(frame):
        for case, alt in ((s.get("narration") or {}).get("variants") or {}).items():
            out += [(s["id"], "W32", _message(p, k, _sentence(alt, at), f"[{case}] ")) for at, p, k in flags(alt or "")]
    return out
