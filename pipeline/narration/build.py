"""Voice every narration line of a step list, through the audio cache (SPEC §5.4).

    python -m pipeline.narration.build <steps file> [--force] [--estimate] [--max-units=8000] [--units-per-char=1.0]

--estimate prints the lines that would be voiced, their characters and units, and the account's units left (a free
GET), and voices and writes nothing. On a billed engine (ElevenLabs) a run whose estimate is over --max-units stops
before voicing anything, and a run stops before any call that would take its spend over it (each call's
character-cost header is the spend, and sets the rate for the rest); clips voiced till then stay cached.

Writes audio_cache/<key>.mp3 + <key>.json and exercises/<ex>/lines.json (line_id -> key, text, length, cue offset).
Only lines whose key changed are generated: editing a line, its respelling or the voice regenerates exactly those.
The voice is exercises/<ex>/voice.json, or the step list's own "voice_file" (the CSC13 test's clone, R98); a step
list may also name its own "pronunciation_file" and "lines_file" (R248's reel: a second voice beside the clone's files,
neither overwriting the other). A line
with an em dash (R93), or a word it could say two ways that no pronunciation entry spells (R359, W25), stops the build
before anything is voiced; so does a respelled term written across a sentence end (respell.spans_sentence: its words
are timed as one block, which hides the sentence end from the planner; the pause it wanted is the line's `pauses`).

Word times (R227): the voice file's "word_timing" is "aligner" unless it says "engine". With the aligner, every line is
voiced first, then all the clips are timed in one aligner run (pipeline.narration.timing, cached beside each clip, so
a re-build aligns only new clips), and the run-on check (its floor the voice's sentence_pause_min_aligner_s, since the
engine's sentence_pause_min_s was set against its own times: timing.pause_min), cue and click offsets and marks use
those times; each line in lines.json says "words_from": "aligner" so every later reader takes the same times. With "engine" the build writes
exactly what it did before R227 (Section A and the CSC13 test, R195). A cut clip whose sentence end measures under the
floor is kept, not voiced again (R320), and its line in lines.json lists those ends under "run_on_kept".

Eleven v4 (R260): the voice file's tag and a pronunciation entry's "ipa" reach ElevenLabs only (engines.ElevenLabs,
pipeline.narration.phonemes). The spoken text keeps each term's plain stand-in, so the aligner, the cache key's
spoken_text, lines.json's "spoken" and the display mapping never see a tag or phoneme markup; the text sent, when it
differs, is the key's voice_text.

A clip says its own line (R312 item 7): after voicing and timing, every clip of the step list without a kept verdict
is heard (pipeline.narration.clipwords, faster-whisper offline), whether this run voiced it or a crashed one did, and
compared with its line; lines.json isn't written while one says something else (Redshift's "and type dev." clip said
"Under username"), and a cached clip whose kept verdict fails stays refused until it is voiced again or accepted
(heard_ok).
"""
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from pipeline.config import EXERCISES, ROOT, tool
from pipeline.ml import align
from pipeline.narration import clipwords, engines, phonemes, timing
from pipeline.edit import sentences
from pipeline.edit.marks import release_time, word_time
from pipeline.narration.respell import (entries, load_terms, one_piece, one_term, respell, series_conflicts,
                                        spans_sentence, spoken_to_display, two_way)

CACHE = ROOT / "audio_cache"
WORD = re.compile(r"[\w][\w'’.\-/]*[\w]|[\w]")      # display words: keeps github.com/codespaces and <YOUR_REPO>
DASHES = re.compile("\u2014| \u2013 |--")     # R93: an em dash, or a spaced en dash or double hyphen for one


def r93(text):
    """The em dashes (R93) in a text the viewer or David reads or hears: [(position, what)]."""
    return [(m.start(), m.group(0)) for m in DASHES.finditer(text or "")]


def r639(doc, nars, spoken):
    """R639 (pipeline.narration.saved_names): each voiced line whose step clicks a saved item's row in a list and
    doesn't say its on-screen name, or says a hyphen in it other than "dash": [(line id, message, the step's `lint`
    R639 reason or None)]. nars, spoken: spoken_lines()'s (the text with its variables filled in, what the voice
    gets)."""
    from pipeline.narration import saved_names
    step_of = {(s.get("narration") or {}).get("line_id"): s for s in doc["steps"]}
    out = []
    for n, (sp, pieces, _) in zip(nars, spoken):
        s = step_of.get(n["line_id"])
        if s is None:
            continue
        why = (s.get("lint") or {}).get("R639")
        out += [(n["line_id"], m, why) for m in saved_names.r639_line(s, n["text"], sp, pieces)]
    return out


def word_index(text, words, word):
    """Which of a line's words a cue or click word is: where it first stands whole in the text, so a word WORD splits
    ("cancelled_%_correct": "cancelled_", "_correct") is found at its first piece. None if it isn't there."""
    hit = re.search(rf"(?<!\w){re.escape(word)}(?!\w)", text) if word else None
    return next((i for i, w in enumerate(words) if hit and w["char"][0] <= hit.start() < w["char"][1]), None)


def word_start(tm, word):
    """When a cue or click word starts in a line's timing (display_text, words), or None."""
    i = word_index(tm["display_text"], tm["words"], word)
    return None if i is None else tm["words"][i]["start"]


def one_span(words):
    """True when a line's timed display words (two or more) all share one time span: its captions, cue and click
    words, marks and sentence breaks would all read the whole line's span (the Athena intro's narration.spoken
    override, 2026-10-27: every sentence reported as running on, and the stage crashed)."""
    return len(words) >= 2 and len({(w["start"], w["end"]) for w in words}) == 1


COLLAPSED = ("its display words would all share one time span, so captions, cue and click words, marks and sentence "
             "breaks lose their timing. A narration.spoken override is mapped as one piece: put the spellings in the "
             "exercise's pronunciation.json instead")


def cache_key(engine, spoken, tighten, prev_spoken=None, next_spoken=None, voice_text=None, old_ok=True):
    """A line's key is its own spoken text and the voice (R99). The neighbouring lines go to the engine as context
    when the line is voiced (ElevenLabs' previous_text and next_text, which aren't billed) but stay out of the key, so
    adding or editing a neighbour doesn't voice this line again. previous_text and next_text stay in the fields as
    None, which keeps every key made before R99 for engines without context (edge-tts) unchanged. voice_text: the
    text the engine sends when it isn't the spoken text (a term's inline IPA in place of its stand-in, R260), in the
    key only then, so changing one term's IPA voices again only the lines that say it.

    R536: a voice with a tail tag goes on new lines only. A line already voiced without it (the same fields less
    tail_tag) keeps that clip while no tagged one is cached, so turning the tag on voices nothing again; old_ok=False
    (a --force build) asks for the tagged key itself."""
    fields = {**engine.key_fields(), "spoken_text": spoken, "tighten": tighten, "previous_text": None,
              "next_text": None}
    if voice_text is not None and voice_text != spoken:
        fields["voice_text"] = voice_text
    key = _hash(fields)
    if old_ok and "tail_tag" in fields and not _cached(key):
        old = {k: v for k, v in fields.items() if k != "tail_tag"}
        if _cached(_hash(old)):
            return _hash(old), old
    return key, fields


def _hash(fields):
    return hashlib.sha256(json.dumps(fields, sort_keys=True).encode("utf-8")).hexdigest()[:20]


def _cached(key):
    return (CACHE / f"{key}.mp3").exists() and (CACHE / f"{key}.json").exists()


def mp3_length(path):
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True, check=True)
    return round(float(out.stdout.strip()), 3)


def display_words(display, spoken, pieces, boundaries):
    """Engine word boundaries (spoken text) -> timed display words, for cue words and captions."""
    located, pos = [], 0
    for text, t0, t1 in boundaries:                  # find each boundary's characters in the spoken text, in order
        i = spoken.find(text, pos)
        if i < 0:
            continue
        located.append((i, i + len(text), t0, t1))
        pos = i + len(text)
    words = []
    for m in WORD.finditer(display):
        hits = []
        for s0, s1, t0, t1 in located:
            d0, d1 = spoken_to_display(pieces, s0, s1)
            if d0 is not None and d0 < m.end() and d1 > m.start():
                hits.append((t0, t1))
        if hits:
            words.append({"word": m.group(0), "start": min(h[0] for h in hits), "end": max(h[1] for h in hits),
                          "char": [m.start(), m.end()]})
    return words


def with_ellipses(spoken, pieces, stops):
    """Turn the full stops at display positions `stops` into ellipses in the spoken text, keeping the character map:
    each stop sits in a plain (not respelled) piece, which is split so the stop and its ellipsis map as one block."""
    for d in sorted(stops, reverse=True):
        k = next((i for i, (ds, de, ss, se, rs) in enumerate(pieces) if ds <= d < de and not rs), None)
        if k is None:                                         # the stop is part of a respelled term: left as it is
            continue
        ds, de, ss, se, _ = pieces[k]
        at = ss + (d - ds)                                    # the stop in the spoken text
        spoken = spoken[:at] + "..." + spoken[at + 1:]
        split = [(ds, d, ss, at, False), (d, d + 1, at, at + 3, True), (d + 1, de, at + 3, se + 2, False)]
        pieces = (pieces[:k] + [p for p in split if p[1] > p[0]]
                  + [(a, b, c + 2, e + 2, r) for a, b, c, e, r in pieces[k + 1:]])
    return spoken, pieces


COUNT = r"(?:\d+|(?i:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve))"


def same_label(lb, said):
    """True when label lb repeats a label already said: the same text, or that text plus a number or count word (the
    step Quick Sight names after the menu item: "Filter" then "Filter 1"). "Date format" after "Date" is another
    thing on screen, and keeps its pause."""
    return any(lb == s or re.fullmatch(re.escape(s) + " " + COUNT, lb) for s in said)


def first_labels_only(display, spoken, pieces, labels, terms):
    """The label pause before each label's first occurrence in a line only ("reads - Spice. Spice is ...", not
    "reads - Spice. - Spice is ..."), and none before a label that is a label already said plus a number ("choose -
    Filter. Filter one joins ...", not "- Filter. - Filter one"; David, 2026-10-27, from Fable's R108 review; "choose
    - Date ... a blue - Date format link" keeps both). Such a later label is respelled as plain text would be
    (respell(label, terms)), its pieces spliced into the character map in place of the label's. -> (spoken, pieces,
    tighten of the spliced terms). A narration.spoken override's piece is never a label's, so it is left as it is."""
    seen, out, new, pos, tight = set(), [], [], 0, []
    for ds, de, ss, se, rs in pieces:
        lb = display[ds:de]
        if rs is True and lb in labels and same_label(lb, seen):
            seen.add(lb)
            sp_lb, pc_lb, t_lb = respell(lb, terms)
            out.append(sp_lb)
            new += [(ds + a, ds + b, pos + c, pos + d, r) for a, b, c, d, r in pc_lb]
            pos += len(sp_lb)
            tight += t_lb
            continue
        if rs is True and lb in labels:
            seen.add(lb)
        out.append(spoken[ss:se])
        new.append((ds, de, pos, pos + se - ss, rs))
        pos += se - ss
    return "".join(out), new, tight


def spoken_lines(doc, voice, terms):
    """The build's text path, nothing voiced: (the clone's narration lines, their text's variables filled in; for each,
    (spoken, pieces, tighten) from respell). On-screen labels get a spoken pause before them (David, 2026-10-06:
    "under - By repository"; captions unchanged). A voice file's "label_pause_first_only" puts it before a label's
    first occurrence in a line only (Section B, 2026-10-27); without it every occurrence gets one, as every line voiced
    before then was (Section A, R195: its cache keys stay as they are)."""
    variables = doc.get("variables", {})
    sub = lambda s: re.sub(r"\{(\w+)\}", lambda m: variables.get(m.group(1), m.group(0)), s)
    nars = [dict(s["narration"], text=sub(s["narration"]["text"])) for s in doc["steps"]
            if s.get("narration", {}).get("source", "clone") == "clone" and s["narration"].get("text")]
    pause = voice.get("label_pause", " - ").strip()
    with_labels = lambda n: sorted(terms + [{"display": lb, "spoken": f"{pause} {respell(lb, terms)[0]}", "tighten": False}
                                            for lb in n.get("labels", [])], key=lambda t: -len(t["display"]))
    spoken = []
    for n in nars:
        sp, pieces, tighten = respell(n["text"], with_labels(n), n.get("spoken"))
        if voice.get("label_pause_first_only") and n.get("labels") and not n.get("spoken"):
            sp, pieces, more = first_labels_only(n["text"], sp, pieces, set(n["labels"]), terms)
            tighten = sorted(set(tighten) | set(more))
        spoken.append((sp, pieces, tighten))
    return nars, spoken


SENTENCE_END = re.compile(r"[.?!…][\"'”’)\]]*\s*$")
CONTINUES = re.compile(r"[\s,;:—–-]+$")


def as_previous(text):
    """R585 (S14): the previous line as the engine's context (ElevenLabs' previous_text) ends on a sentence's end. A
    line that continues the previous line's sentence ("I'll open Border," then "and its menu") is voiced as a sentence
    of its own: sent unfinished, the engine voiced the context again (07-A's p2.14b said "I'll open Border" twice;
    clipwords' R572 check catches it after). Its comma, colon or dash becomes a full stop; one already ending a
    sentence is sent as written. previous_text isn't in the cache key (R99), so no cached line is voiced again."""
    if not text or SENTENCE_END.search(text):
        return text
    return CONTINUES.sub("", text) + "."


def sent_text(engine, sp, pieces, forms):
    """(the text the engine sends for spoken text sp, the tag aside; its IPA substitutions, or [] when it sends sp
    itself). R260: a term's IPA (forms: phonemes.load) goes to an engine that reads it in place of its plain stand-in;
    sp (the aligner's text, the key's spoken_text, the display mapping) keeps the stand-in."""
    render = getattr(engine, "voice_text", None)
    subs = phonemes.subs(sp, pieces, forms) if render else []
    vt = render(sp, subs) if subs else sp
    return (vt, subs) if vt != sp else (sp, [])


def line_key(doc, voice, engine, terms, forms, narration):
    """One narration line's (spoken, pieces, tighten, key, key fields) exactly as build() keys it: the same text path
    (spoken_lines: respellings, label pauses), the same text sent (sent_text) and cache_key. For a tool that puts a
    clip in the cache under the build's key (cut_head, cut_span)."""
    one = {"exercise": doc["exercise"], "variables": doc.get("variables", {}), "steps": [{"narration": narration}]}
    nars, spoken = spoken_lines(one, voice, terms)
    if not nars:
        raise ValueError(f"{narration.get('line_id')}: not a line the clone voices")
    sp, pieces, tighten = spoken[0]
    key, fields = cache_key(engine, sp, tighten, voice_text=sent_text(engine, sp, pieces, forms)[0])
    return sp, pieces, tighten, key, fields


CLIP_WORDS_FIX = ("Listen to each. A wrong clip: delete audio_cache/<key>.mp3 and .json and build again (voiced "
                  "again, billed), or change the line. A right one (Whisper misheard it): python -m "
                  "pipeline.narration.clipwords accept <key> --why=\"...\"")


def heard_ok(jobs):
    """R312 item 7: a clip says its own line (pipeline.narration.clipwords: faster-whisper, offline). Hears every clip
    of the step list without a kept verdict (clipwords.kept: one made from this clip's bytes and this line's texts),
    whether this run voiced it or not: a clip voiced again, a run-on's ellipsis, a cut clip (cut_head's "cut_from"),
    and a clip a crashed run left cached unheard. Fable's M1: only the clips this run voiced were heard, so a crash
    between voicing and this check (the flat refusal, an aligner error, the model not loading) let the retry, every
    clip "cached" by then, write lines.json with clips nobody had heard. Reads every other clip's kept verdict, and
    refuses lines.json while one fails unaccepted: Redshift's "and type dev." said "Under username", and only David's
    listening found it. A clip that can't be heard here is reported, keeps no verdict, and is heard on the next build
    that can (the first build after the change hears the clips voiced before it, once: about 5.8 s a clip on this PC,
    each verdict kept as it lands, Fable's r2 N1)."""
    clips = [(j["key"], j["n"]["text"], j["sp"]) for j in jobs]
    fresh = {k for k, d, s in clips if clipwords.kept(k, d, s, CACHE) is None}     # heard now: their notes are new
    got = clipwords.check(clips, CACHE)
    bad, unheard = [], {}
    for j in jobs:
        v = got.get(j["key"])
        if v is None:                               # a clip missing from the cache (Fable's r2 N4)
            print(f"  WARNING {j['n']['line_id']} ({j['key']}): no clip in the cache to hear")
            continue
        if v.get("ok") is None:                     # one warning per reason, not one per clip (Fable's r2 N3)
            unheard.setdefault(v["why"], []).append(j["n"]["line_id"])
        elif clipwords.failed(v):
            bad.append(clipwords.describe(j["n"]["line_id"], j["key"], v))
        elif j["key"] in fresh and v["ok"] and v["differs"] and not v.get("accepted"):
            print(f"  NOTE {clipwords.describe(j['n']['line_id'], j['key'], v)}")
    for why, ids in unheard.items():
        more = f" and {len(ids) - 5} more" if len(ids) > 5 else ""
        print(f"  WARNING the clip-words check didn't run on {len(ids)} clip(s) ({', '.join(ids[:5])}{more}): {why}; "
              "they are heard on the next build that can")
    if bad:
        raise SystemExit("clips that don't say their line (R312; lines.json isn't written):\n  " + "\n  ".join(bad)
                         + "\n" + CLIP_WORDS_FIX)


def tail_cut(jobs, engine, voiced):
    """S12's tail (R415; David 2026-11-07, Tableau Bullet's 03:17: "taxi out" lost its "t", cut in the file ElevenLabs
    returned): every clip's own end measured (pipeline.narration.tailcut). A cut word is a WARNING; an inhale cut in the
    trailing silence a NOTE. With tailcut.REPORT_ONLY (the batch of 2026-11-09) nothing is voiced again; otherwise a
    cut clip is voiced again with the next seeds (the voice's fixed seed repeats the cut) and the first that ends
    cleanly replaces it (a later build finds it cached). A clip cut from a voiced one (cut_head, cut_span) or grafted is
    only reported. Returns the jobs voiced again (to be timed). Known limit (Fable's R108 review, 2026-11-09): the
    sentence-end (run-on) pass ran on the cut clip and isn't repeated for its replacement; unused under REPORT_ONLY."""
    from pipeline.narration import tailcut
    again = []
    for j in jobs:
        lid, key = j["n"]["line_id"], j["key"]
        try:
            r = tailcut.check(CACHE / f"{key}.mp3")
        except Exception as e:                       # noqa: BLE001 (said, never raised: the check can't vouch for it)
            print(f"  WARNING {lid} ({key}): S12's tail check couldn't read the clip ({type(e).__name__})")
            continue
        if r["verdict"] == "cut_breath":
            print(f"  NOTE {lid} ({key}): S12 tail: {tailcut.describe(r)}")
        if r["verdict"] not in tailcut.FINDINGS:
            continue
        seed = getattr(engine, "seed", None)
        if tailcut.REPORT_ONLY or seed is None or j["meta"].get("cut_from") or j["meta"].get("grafted_from"):
            print(f"  WARNING {lid} ({key}): S12 tail: {tailcut.describe(r)}; reported only"
                  + (" (REPORT_ONLY)" if tailcut.REPORT_ONLY else "") + ": voice it again with another seed")
            continue
        for alt in tailcut.retry_seeds(seed):
            engine.seed = alt                         # in the key's fields too: its own cache entry
            try:
                key2, meta2, state2 = voiced(j["n"], j["sp"], j["pieces"], j["tighten"], j["prev"], j["next"])
            finally:
                engine.seed = seed
            if tailcut.check(CACHE / f"{key2}.mp3")["verdict"] not in tailcut.FINDINGS:
                j["key"], j["meta"] = key2, meta2
                j["state"] += f", S12 tail cut: voiced again with seed {alt} ({state2})"
                again.append(j)
                break
        else:
            print(f"  WARNING {lid} ({key}): S12 tail: {tailcut.describe(r)}; still cut with seeds "
                  f"{tailcut.retry_seeds(seed)}: kept, listen to it")
    return again


UNITS_PER_CHAR = 0.44     # credits a character on Eleven v4 on David's Creator plan, measured on Section B's re-voice
                          # (2026-10-27: 10,609 credits for 24,118 characters, every header agreeing with the account;
                          # the pay-as-you-go plan measured 0.22, R99). Each call's character-cost header sets the rate
                          # for the rest of a run (never under this)
MAX_UNITS = 8000          # a build stops before voicing more than this (--max-units=N to allow it)
NO_ALIGNMENT = ("ElevenLabs answered without character times (no alignment). The clip is paid for and kept in the "
                "cache, so a retry won't pay for it again; but this voice times its words from the engine "
                "(word_timing \"engine\"). Time it with the aligner, or delete audio_cache/{key}.mp3 and .json to "
                "voice it again")


def build(steps_path, force=False, estimate=False, max_units=MAX_UNITS, units_per_char=UNITS_PER_CHAR):
    """Voice what changed and write lines.json. estimate: print what would be voiced (lines, characters, units) and
    stop, voicing and writing nothing. max_units: on an engine that bills (ElevenLabs), refuse before voicing anything
    when the estimate is over it, and stop before any call that would take the run's spend over it (the clips voiced
    till then stay cached)."""
    doc = json.loads(Path(steps_path).read_text(encoding="utf-8"))
    ex_dir = EXERCISES / doc["exercise"]
    voice = json.loads((ex_dir / doc.get("voice_file", "voice.json")).read_text(encoding="utf-8"))
    engine = engines.make(voice)
    terms = load_terms(doc["exercise"], engine.name, doc.get("pronunciation_file", "pronunciation.json"))
    clash = series_conflicts(EXERCISES, doc["exercise"], engine.name,
                             doc.get("pronunciation_file", "pronunciation.json"))
    if clash:                                             # R616: before anything is voiced (paid)
        raise SystemExit("R616: one pronunciation for a term across a series. "
                         f"exercises/{doc['exercise']}/{doc.get('pronunciation_file', 'pronunciation.json')} respells a "
                         "term exercises/pronunciation_common.json sets, so its lines would say it another way than "
                         "the rest of the series (04-B to 04-E's IATA, 2026-11-18):\n  " + "\n  ".join(clash))
    CACHE.mkdir(exist_ok=True)
    lines_path = ex_dir / doc.get("lines_file", "lines.json")
    lines = json.loads(lines_path.read_text(encoding="utf-8")) if lines_path.exists() else {}

    variables = doc.get("variables", {})
    sub = lambda s: re.sub(r"\{(\w+)\}", lambda m: variables.get(m.group(1), m.group(0)), s)
    marks_by_line = {s["narration"]["line_id"]: s.get("marks", []) for s in doc["steps"]}
    nars, spoken = spoken_lines(doc, voice, terms)
    dashed = [f"{n['line_id']}: {w!r} at {i}" for n, (sp, _, _) in zip(nars, spoken)
              for t in (n["text"], sp) for i, w in r93(t)]
    if dashed:
        raise SystemExit("R93: em dashes in the narration; use a comma, a colon, a period or parentheses:\n  "
                         + "\n  ".join(dict.fromkeys(dashed)))
    kept = [t["display"] for _, t in entries(EXERCISES, doc["exercise"], doc.get("pronunciation_file", "pronunciation.json"))
            if t.get("by_engine", {}).get(engine.name, t["spoken"]) == t["display"] and "ipa" not in t]
    unspelled = [f"{n['line_id']}: {w!r} at {i}" for n, (sp, pieces, _) in zip(nars, spoken)
                 for i, w in two_way(n["text"], sp, pieces, kept)]
    if unspelled:                                         # R359, W25: before anything is voiced (paid)
        raise SystemExit("R359 (W25): words the voice could say two ways, with no spoken spelling. Give each phrase an "
                         "entry in the exercise's pronunciation file, spelled so only one sound can be read (\"Now read "
                         "Florida's row\" -> \"Now reed Florida's row\"; start it on a cue or click word, so the word's time "
                         "holds), or spoken as written once David has heard it right:\n  " + "\n  ".join(unspelled))
    one = [n["line_id"] for n, (_, pieces, _) in zip(nars, spoken)    # refused before anything is voiced (paid)
           if one_piece(pieces, [m.span() for m in WORD.finditer(n["text"])])]
    if one:
        raise SystemExit(f"lines refused, {COLLAPSED}:\n  " + "\n  ".join(one))
    across = [f"{n['line_id']}: {d!r} spoken {s!r}" for n, (sp, pieces, _) in zip(nars, spoken)
              for d, s in spans_sentence(n["text"], sp, pieces)]
    if across:                                            # FABLE_B's S1 (job FG): before anything is voiced (paid)
        raise SystemExit("lines refused: a respelled term can't span a sentence end. Its display words are timed as "
                         "one block, so the stop inside it reads as part of a name: no sentence break, no beat, one "
                         "caption cue through it. For a longer pause between the two sentences use the line's `pauses` "
                         "(R490), not a pronunciation entry; a name with a stop in it is spoken without the stop "
                         "(\"B. Dashboard Actions\" -> \"B Dashboard Actions\"):\n  " + "\n  ".join(across))
    words_from = timing.source(voice)                # R227: the aligner's word times, unless the voice says "engine"
    min_pause = timing.pause_min(voice, words_from)  # (each source's own floor: the engine's times run pauses short)
    # R260: a term's IPA goes to an engine that reads it in place of its plain stand-in; sp (the aligner's text, the
    # key's spoken_text, the display mapping) keeps the stand-in, and the engine sends its own tag
    forms = phonemes.load(EXERCISES, doc["exercise"], engine.name, doc.get("pronunciation_file", "pronunciation.json"))
    sent = lambda sp, pieces: sent_text(engine, sp, pieces, forms)
    lead, trail = getattr(engine, "lead", ""), getattr(engine, "trail", "")
    billed = getattr(engine, "billed", False)

    # what this run would voice (the first pass; a run-on's ellipsis voices a line again on top), before any call
    todo = []
    for n, (sp, pieces, tighten) in zip(nars, spoken):
        vt = sent(sp, pieces)[0]
        key = cache_key(engine, sp, tighten, voice_text=vt, old_ok=not force)[0]
        if force or not ((CACHE / f"{key}.mp3").exists() and (CACHE / f"{key}.json").exists()):
            todo.append((n["line_id"], len(lead + vt + trail), lead + vt + trail))
    named = r639(doc, nars, spoken)                       # R639 (rule-checks 2026-12): before anything is voiced
    stop639 = [f"{lid}: {m}" for lid, m, why in named if why is None and any(lid == t[0] for t in todo)]
    for lid, m, why in named:                             # a line already voiced: the round's precheck stops on it
        if why is None and not any(lid == t[0] for t in todo):
            print(f"  NOTE R639 (already voiced, the precheck stops on it): {lid}: {m}")
        elif why is not None:
            print(f"  R639 waived ({why}): {lid}: {m}")
    if stop639 and not estimate:
        raise SystemExit("R639: a line that opens something saved earlier says its on-screen name, with a hyphen "
                         "spoken \"dash\" (\"In the list, I'll click C dash Calcs\"). Nothing was voiced. Fix the line "
                         "or its pronunciation entry, or keep it with the step's `\"lint\": {\"R639\": \"<why>\"}`:\n  "
                         + "\n  ".join(stop639))
    for s in stop639 if estimate else []:
        print(f"  R639 (the build would stop): {s}")
    chars = sum(c for _, c, _ in todo)
    units = chars * units_per_char if billed else 0
    if estimate:
        print(f"{len(todo)} of {len(nars)} lines would be voiced: {chars} characters"
              + (f", about {units:.0f} units at {units_per_char} a character" if billed else " (not billed)")
              + (", plus any run-on line voiced again with an ellipsis" if todo else ""))
        for lid, c, text in todo:
            print(f"  {lid}: {c} characters | {text[:100]}")
        if billed and hasattr(engine, "account"):
            acc = engine.account()
            if acc and acc.get("character_limit") is not None:
                left = acc["character_limit"] - (acc.get("character_count") or 0)
                print(f"  account: {acc.get('tier')}, {acc.get('character_count')} of {acc['character_limit']} used, "
                      f"{left} left")
        print(f"  cap: --max-units={max_units:g} (a run over it stops before voicing)")
        return None
    if billed and units > max_units:
        raise SystemExit(f"{len(todo)} lines to voice, {chars} characters, about {units:.0f} units at "
                         f"{units_per_char} a character: over --max-units={max_units:g}. Nothing was voiced. See "
                         "them with --estimate; raise --max-units to go ahead")
    spend = {"units": 0.0, "chars": 0, "charged": 0, "charged_chars": 0}

    def rate():
        """Units a character: each call's character-cost header once any came, never under units_per_char."""
        seen = spend["charged"] / spend["charged_chars"] if spend["charged_chars"] else 0
        return max(units_per_char, seen)

    def voiced(n, sp, pieces, tighten, prev_sp, next_sp):
        vt, subs = sent(sp, pieces)
        key, fields = cache_key(engine, sp, tighten, prev_sp, next_sp, voice_text=vt, old_ok=not force)
        mp3, meta_path = CACHE / f"{key}.mp3", CACHE / f"{key}.json"
        if not force and mp3.exists() and meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if meta.get("engine_alignment_missing") and words_from == "engine":
                raise SystemExit(f"{n['line_id']}: " + NO_ALIGNMENT.format(key=key))
            return key, meta, "cached" + (", voiced before the tail tag (R536)"
                                          if trail and "tail_tag" not in meta.get("key_fields", {}) else "")
        c = len(lead + vt + trail)
        if billed and not trail and getattr(engine, "name", "") == "elevenlabs" and not spend.get("noted_tail"):
            spend["noted_tail"] = True                 # R536: once a build, at the first line it pays for
            print("  NOTE R536: new ElevenLabs lines end with a tail tag (voice.json \"tail_tag\": \"[short pause]\"); "
                  "this voice has none, so a clip may stop on its last word (S12)")
        if billed and spend["units"] + c * rate() > max_units:
            raise SystemExit(f"stopped before voicing {n['line_id']} ({c} characters, about {c * rate():.0f} units): "
                             f"this run has spent about {spend['units']:.0f} units, and --max-units={max_units:g}. "
                             "The clips voiced so far are cached; raise --max-units to go on")
        more = {"subs": subs} if subs else {}
        audio, boundaries = engine.synth(sp, prev_sp, next_sp, **more) if engine.uses_neighbours else \
            engine.synth(sp, **more)
        mp3.write_bytes(audio)                         # first: the clip is paid for, whatever follows
        cost = getattr(engine, "last_cost", None)
        spend["units"] += cost if cost is not None else c * rate()
        if cost is not None:
            spend["charged"] += cost
            spend["charged_chars"] += c
        missing = boundaries is None
        trimmed = None
        if trail and not boundaries:                   # no engine times: the last word's start unknown
            print(f"  WARNING {n['line_id']} ({key}): no engine word times, so the tail tag's pause isn't trimmed "
                  "(R536): the clip keeps its pause and anything after it; S12's tail check still reads it")
        if trail and boundaries:                       # R536: the tag's pause capped, anything after it cut
            from pipeline.narration import tailtrim
            try:
                trimmed = tailtrim.trim(mp3, boundaries[-1][1])
            except Exception as e:                     # noqa: BLE001 (the clip is paid for: kept as returned, said)
                print(f"  WARNING {n['line_id']} ({key}): the tail tag's pause not trimmed ({type(e).__name__}: "
                      f"{str(e)[-120:]}); the clip kept as returned")
        meta = {"key": key, "key_fields": fields, "context": {"previous_text": prev_sp, "next_text": next_sp}
                if engine.uses_neighbours else None, "display_text": n["text"], "length_s": mp3_length(mp3),
                "boundaries": boundaries or [], "words": display_words(n["text"], sp, pieces, boundaries or [])}
        if trimmed is not None:
            meta["tail_trim"] = trimmed
        if cost is not None:
            meta["character_cost"] = cost
        if missing:
            meta["engine_alignment_missing"] = True
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        if missing and words_from == "engine":
            raise SystemExit(f"{n['line_id']}: " + NO_ALIGNMENT.format(key=key))
        return key, meta, "generated"

    def timed(js):
        """Each job's timed display words ("tm": the meta the rest of the build reads): the engine's, or the
        aligner's mapped onto the display text exactly as the engine's are, all of the jobs' clips in one batch."""
        if words_from == "engine":
            for j in js:
                j["tm"] = j["meta"]
            return
        spoken_words = timing.aligned([(j["key"], j["sp"]) for j in js])
        for j in js:
            words = display_words(j["n"]["text"], j["sp"], j["pieces"], align.as_boundaries(spoken_words[j["key"]]))
            timing.keep_display(j["key"], j["n"]["text"], words)
            j["tm"] = {**j["meta"], "display_text": j["n"]["text"], "words": words}

    jobs = []                                        # every line voiced first, so the aligner loads once for all
    for i, n in enumerate(nars):
        sp, pieces, tighten = spoken[i]
        alone = doc.get("standalone_lines")              # lines that don't follow each other (an intro and an outro)
        prev_sp = as_previous(sent(*spoken[i - 1][:2])[0]) if i > 0 and not alone else None  # the neighbours as sent
        next_sp = sent(*spoken[i + 1][:2])[0] if i + 1 < len(nars) and not alone else None
        key, meta, state = voiced(n, sp, pieces, tighten, prev_sp, next_sp)
        jobs.append({"n": n, "sp": sp, "pieces": pieces, "tighten": tighten, "prev": prev_sp, "next": next_sp,
                     "key": key, "meta": meta, "state": state})
    timed(jobs)
    again = []
    for j in jobs:
        n, tm = j["n"], j["tm"]
        # every sentence end is heard (R31, R85): edge-tts reads "dev." or "lib." as an abbreviation and runs on, so a
        # sentence end that paused under min_pause gets an ellipsis in the spoken text and is voiced again
        short = [b for b in sentences.breaks(n["text"], tm["words"]) if b["pause_s"] < min_pause]
        ends = {id(b): tm["words"][b["after"]]["char"][1] + re.search(r"[.?!]", n["text"][tm["words"][b["after"]]["char"][1]:]).start()
                for b in short}
        if [b for b in short if n["text"][ends[id(b)]] != "."]:      # a question or an exclamation keeps its mark
            print(f"  WARNING {n['line_id']}: a sentence end that isn't a full stop runs on "
                  f"({[b['before_text'][-30:] for b in short if n['text'][ends[id(b)]] != '.']}); fix it in the text")
            short = [b for b in short if n["text"][ends[id(b)]] == "."]
        if short and not n.get("spoken"):
            stops = [ends[id(b)] for b in short]
            sp2, pieces2 = with_ellipses(j["sp"], j["pieces"], stops)
            vt2 = sent(sp2, pieces2)[0]
            key2 = cache_key(engine, sp2, j["tighten"], voice_text=vt2)[0]
            if (j["meta"].get("cut_from") or j["meta"].get("grafted_from")) and not force and not (
                    (CACHE / f"{key2}.mp3").exists() and (CACHE / f"{key2}.json").exists()):
                # R320: a clip cut from a voiced one (cut_head, cut_span) is never voiced again for a run-on: a new
                # alignment can read a pause under the floor (the PostgreSQL intro has three at it), and the cut exists
                # so that nothing is voiced. Its pauses are the voice's own; say so, in lines.json too, and keep it.
                # R397: so is a grafted one (pipeline.edit.graft_outro): Section A's lines keep ElevenLabs' logged
                # times (R195), which give the v4 donor's "thumbs up." 0.12 s against the 0.32 s heard
                j["run_on_kept"] = [b["before_text"][-30:] for b in short]
                print(f"  WARNING {n['line_id']}: a cut clip's sentence end measures under the run-on floor on these "
                      f"times ({j['run_on_kept']}); kept, nothing voiced. Listen to it")
                continue
            j["sp"], j["pieces"] = sp2, pieces2
            j["key"], j["meta"], state2 = voiced(n, j["sp"], j["pieces"], j["tighten"], j["prev"], j["next"])
            j["state"] += f", run-on at {', '.join(repr(b['before_text'][-20:]) for b in short)} re-voiced ({state2})"
            again.append(j)
        elif short:
            print(f"  WARNING {n['line_id']}: sentence end runs on ({[b['before_text'][-30:] for b in short]}); "
                  "the line has its own spoken text, so fix it there")
    timed(again)
    for j in again:
        left = [b for b in sentences.breaks(j["n"]["text"], j["tm"]["words"]) if b["pause_s"] < min_pause]
        if left:
            print(f"  WARNING {j['n']['line_id']}: sentence end still runs on after the ellipsis: "
                  f"{[b['before_text'][-30:] for b in left]}")
    timed(tail_cut(jobs, engine, voiced))            # S12's tail (R415): a clip the engine returned cut off
    for j in jobs:                                   # R490 (G29): a longer pause inside a line, made from the voiced
        if j["n"].get("pauses"):                     # clip (pipeline.narration.pauses): nothing voiced again
            from pipeline.narration import pauses    # (here: it imports cut_span, which imports this module)
            pauses.apply(j, words_from, CACHE)
    # however it came about (the voice, the aligner), lines.json isn't written; a line that is exactly one term of
    # the table shares the term's span by design (Fable's R108 review)
    flat = [j["n"]["line_id"] for j in jobs if one_span(j["tm"]["words"])
            and not one_term(j["pieces"], [m.span() for m in WORD.finditer(j["n"]["text"])])]
    if flat:
        raise SystemExit(f"lines refused, as timed: {COLLAPSED}:\n  " + "\n  ".join(flat))
    heard_ok(jobs)
    for j in jobs:
        n, tm, key, sp, state = j["n"], j["tm"], j["key"], j["sp"], j["state"]
        cue = n.get("cue_word")
        cue_s = word_start(tm, cue)
        click = n.get("click_word")
        click_s = word_start(tm, click)
        if click and click_s is None:
            print(f"  WARNING {n['line_id']}: click word {click!r} not found in the word timings")
        if cue and cue_s is None:
            print(f"  WARNING {n['line_id']}: cue word {cue!r} not found in the word timings")
        marks = []
        for m in marks_by_line.get(n["line_id"], []):
            phrase = sub(m["at_word"])
            marks.append({"at_s": word_time(tm, phrase, m.get("occurrence", 1)),
                          "release_s": release_time(tm, phrase, m.get("occurrence", 1),
                                                    sub(m["until_word"]) if m.get("until_word") else None)})
        lines[n["line_id"]] = {"key": key, "status": n.get("status", "draft"), "text": n["text"], "spoken": sp,
                               "engine": engine.name, "voice": voice.get("voice"), "length_s": tm["length_s"],
                               "cue_word": cue, "cue_offset_s": cue_s,
                               "click_word": click, "click_offset_s": click_s, "marks": marks}
        if words_from == "aligner":                  # only then: an engine build writes what it did before R227
            lines[n["line_id"]]["words_from"] = "aligner"
        if j.get("run_on_kept"):                     # only then (Fable's L-C): for the notes pass and the second reader
            lines[n["line_id"]]["run_on_kept"] = j["run_on_kept"]
        if j.get("paused"):                          # only then: R490's pauses, each as measured and made
            lines[n["line_id"]]["paused"] = j["paused"]
        print(f"{n['line_id']}: {state} {key}  {tm['length_s']:.2f}s  cue {cue!r} at {cue_s}  click {click!r} at {click_s}  | {sp}")
    for lid in prune_silent(lines, doc):             # build 4a: a step made silent drops its old voice
        print(f"{lid}: pruned (its step has no text now; the old voiced line would still play)")
    lines_path.write_text(json.dumps(lines, indent=2, ensure_ascii=False), encoding="utf-8")
    return lines


def prune_silent(lines, doc):
    """Drop from lines (in place) every entry of a step in this steps file whose narration has no text: a step made
    silent keeps no voice (03-D, 05-C p1.06c played their old line). Entries of steps the file doesn't hold (another
    steps file sharing lines.json) stay, and so do a live step's waiting for its text (status pending_post_run:
    Section A's steps_full.json, whose lines steps_full_take02.json voiced). Returns the line ids dropped."""
    silent = [s["narration"]["line_id"] for s in doc.get("steps") or []
              if (s.get("narration") or {}).get("line_id") and not s["narration"].get("text")
              and not str(s["narration"].get("status") or "").startswith("pending")]
    gone = [lid for lid in silent if lid in lines]
    for lid in gone:
        del lines[lid]
    return gone


def main(argv):
    opts = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    args = [a for a in argv if not a.startswith("--")]
    unknown = {a.split("=", 1)[0] for a in argv if a.startswith("--")} - {"--force", "--estimate", "--max-units",
                                                                         "--units-per-char"}
    if len(args) != 1 or unknown:
        print(__doc__)
        return 2
    build(args[0], force="--force" in argv, estimate="--estimate" in argv,
          max_units=float(opts.get("max-units", MAX_UNITS)),
          units_per_char=float(opts.get("units-per-char", UNITS_PER_CHAR)))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main(sys.argv[1:]))
