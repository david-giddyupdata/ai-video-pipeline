"""A pronunciation entry's IPA (R260): what a voice that reads inline IPA says for a term, while every other reader
keeps the entry's plain "spoken" form, its stand-in.

    load(exercises, exercise, engine, own) -> {stand-in: ipa}     the entries with an "ipa", common file first
    subs(spoken, pieces, forms) -> [(start, end, ipa)]            the stand-ins in the respelled pieces of a line

An entry such as {"display": "IATA", "spoken": "iata", "ipa": "iˈɑːtə"} respells the display text to the stand-in
exactly as any other entry does (respell.py, its character map unchanged: the term maps to its whole display term).
The stand-in is what the aligner times (R227), what the cache key's "spoken_text" and lines.json's "spoken" hold, and
what a voice without inline IPA says. The engine alone turns it into its own markup (Eleven v4: "/iˈɑːtə/",
engines.ElevenLabs.voice_text) when it sends the line, so the aligner never sees phoneme markup.

A stand-in is plain: one or more words of letters, each lowercase after an optional capital ("iata", "Jason"). Measured
on Eleven v4 clips (research/voice_ab_20261027/audition_v4/README.md): the aligner times a hyphenated or capitalised
stand-in ("ee-AH-tuh", "IATA") at a sentence end through the following pause in three clips of four (pause 0.00 s
over a 0.5 s silence), so the build's run-on check would re-voice the line; "iata" measured 0.24 to 0.48 s there, so
lowercase is the measured choice. The stand-in may be the display text itself (Athena's "iata"): respell.load_terms
keeps an entry with an "ipa" even when it is spoken as written.

Only respelled pieces are searched, so a "Jason" written in the display text itself is never replaced.
"""
import re

from pipeline.narration.respell import entries

STAND_IN = re.compile(r"[A-Za-z][a-z']*(?: [A-Za-z][a-z']*)*")


def load(exercises, exercise, engine, own="pronunciation.json"):
    """{stand-in: ipa} from exercises/pronunciation_common.json, then the exercise's own file (respell.entries, the
    files, order and skip_exercises that respell.load_terms reads, R313 item 7; a by_engine spelling is the stand-in
    for that engine)."""
    forms = {}
    for path, t in entries(exercises, exercise, own):
        if "ipa" not in t:
            continue
        stand = t.get("by_engine", {}).get(engine, t["spoken"])
        ipa = t["ipa"]
        if not STAND_IN.fullmatch(stand):
            raise SystemExit(f"{path}: {t['display']!r}: the stand-in {stand!r} for an IPA entry must be plain "
                             "words (letters, a capital only first: 'iata', 'Jason'); the aligner times "
                             "hyphenated or capitalised ones through the pause after them (phonemes.py)")
        if not ipa or "/" in ipa or "[" in ipa or "]" in ipa:
            raise SystemExit(f"{path}: {t['display']!r}: ipa {ipa!r} must be the bare IPA (no slashes or brackets)")
        if forms.get(stand, ipa) != ipa:
            raise SystemExit(f"{path}: the stand-in {stand!r} has two IPA forms ({forms[stand]!r}, {ipa!r})")
        forms[stand] = ipa
    return forms


def subs(spoken, pieces, forms):
    """[(start, end, ipa)]: each whole-word stand-in of `forms` inside a respelled piece of `spoken` (pieces from
    respell.respell: (disp_start, disp_end, spoken_start, spoken_end, respelled)), longest first, in order."""
    if not forms:
        return []
    pat = re.compile(r"(?<![\w-])(" + "|".join(re.escape(s) for s in sorted(forms, key=len, reverse=True))
                     + r")(?![\w-])")
    out = []
    for _, _, ss, se, respelled in pieces:
        if respelled:
            out += [(ss + m.start(), ss + m.end(), forms[m.group(1)]) for m in pat.finditer(spoken[ss:se])]
    return sorted(out)
