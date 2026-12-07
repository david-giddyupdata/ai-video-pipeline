"""Does each narration clip say its own line? (R312 item 7) faster-whisper hears the clip, offline, and its words are
compared with the line's.

    python -m pipeline.narration.clipwords <steps file> [--all]       every clip the step list's lines.json plays
    python -m pipeline.narration.clipwords --keys=<key>[,<key>...]    cached clips by key (the line in each one's meta)
    python -m pipeline.narration.clipwords accept <key> --why="..."   a clip heard as another line, listened to, kept

Why: Redshift round 1 (David, 02:17): the clip filed for "and type dev." says "Under username" (ElevenLabs voiced
the next line's text for a very short line), and nothing checked a clip's words until he heard it. A Whisper pass
over all 101 clips (the round's scratch script, brought in here) found only that one, and "and paste" heard as
"Unpaste" (a word heard differently: listed to listen to, not failed).

The comparison (verdict): letters only, so word splits don't count ("QuickSightClass", "T-Min"), as a difflib ratio
(MIN_RATIO), against the display text and the spoken text both, the better one counting: a pronunciation file's
respelling is heard either way ("Quick Sight" voiced as QuickSight, "5439" as fifty-four thirty-nine, IATA as its
IPA, written back by Whisper as "IATA"). Numbers are read as words on both sides ("18" and "eighteen"), and a few
homophones count as one word (HOMOPHONES: "two" and "to"). A clip under the ratio fails; a passing clip whose words
still differ lists them ("differs"), to listen to.

The verdict is kept beside the clip, audio_cache/<key>.words.json, with "fields" (the model, the clip's SHA-256, the
texts compared): a clip voiced again under its key (--force), or a line's new text, is heard again; anything else
never is, so a re-build hears nothing new. pipeline.narration.build hears every clip of the step list without a kept
verdict, whether that run voiced it or not (a run-on's ellipsis, a cut clip, a clip a crashed run left cached), and
doesn't write lines.json while a clip's verdict fails, unless it was accepted here: a cached clip whose kept verdict
fails is refused again on every build. A clip the check can't hear (faster-whisper missing, its model not cached here,
a decoder or Whisper error) is reported, keeps no verdict, is heard by the next build that can, and never blocks a
build: the check guards the words, and the build has just measured the clip with ffprobe (build.mp3_length).
"""
import difflib
import hashlib
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

from pipeline.config import EXERCISES, ROOT

CACHE = ROOT / "audio_cache"
MODEL = "mobiuslabsgmbh/faster-whisper-large-v3-turbo"   # tools/review_frames.py's, cached for offline use
MIN_RATIO = 0.8           # the scratch script's: of Redshift's 101 clips, only the one saying another line was under
EXTRA_END_WORDS = 2       # R572: this many heard words or more that the line doesn't have, at the clip's start or end,
                          # fail it whatever the ratio: ElevenLabs voicing its previous_text ("I'll open Border," said
                          # again at the head of 07-A's p2.14b, ratio 0.889: David heard "I'll open Border" twice)
EXTRA_MID_WORDS = 3       # ... and this many inside it (a phrase said twice in the middle)
HOMOPHONES = {"two": "to", "too": "to", "four": "for", "won": "one", "write": "right", "their": "there",
              "theyre": "there", "know": "no", "knew": "new", "ate": "eight", "buy": "by", "bye": "by",
              "hear": "here", "sea": "see", "weather": "whether", "dew": "due", "some": "sum",
              "canceled": "cancelled"}       # (and Whisper's US spelling, Redshift's p3.29)
ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
        "seventeen eighteen nineteen").split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def number_words(digits):
    """A run of digits as the words it is read as: "18" -> eighteen, "5439" -> five thousand four hundred thirty
    nine; one with a leading zero or over six digits (an account number) digit by digit."""
    if (len(digits) > 1 and digits[0] == "0") or len(digits) > 6:
        return [ONES[int(d)] for d in digits]

    def say(n):
        if n < 20:
            return [ONES[n]]
        if n < 100:
            return [TENS[n // 10]] + ([ONES[n % 10]] if n % 10 else [])
        if n < 1000:
            return [ONES[n // 100], "hundred"] + (say(n % 100) if n % 100 else [])
        return say(n // 1000) + ["thousand"] + (say(n % 1000) if n % 1000 else [])
    return say(int(digits))


def norm(text):
    """A text's words for the comparison: lower case, "&" as "and", apostrophes dropped ("I'll" -> ill), an ordinal's
    suffix dropped, split at anything else that isn't a letter or a digit, digits as words, homophones as one."""
    text = re.sub(r"['’]", "", text.lower().replace("&", " and "))
    text = re.sub(r"(\d)(?:st|nd|rd|th)\b", r"\1", text)          # "February 16th" as "February 16"
    out = []
    for w in re.findall(r"[a-z]+|\d+", text):
        out += number_words(w) if w.isdigit() else [w]
    return [HOMOPHONES.get(w, w) for w in out]


def verdict(display, spoken, heard):
    """{ok, ratio, against, heard, differs}: the heard text against the line's display and spoken text, letters only,
    the better counting (ok: ratio >= MIN_RATIO); differs: [[the line's words, the heard words]] where they differ."""
    got = norm(heard)
    best = None
    for name, text in (("display", display), ("spoken", spoken or display)):
        want = norm(text)
        r = difflib.SequenceMatcher(None, "".join(want), "".join(got), autojunk=False).ratio()
        if best is None or r > best[0] + 1e-9:
            best = (r, name, want)
    r, name, want = best
    ops = difflib.SequenceMatcher(None, want, got, autojunk=False).get_opcodes()
    differs = [[" ".join(want[a:b]), " ".join(got[c:d])] for op, a, b, c, d in ops if op != "equal"]
    # a word heard split or joined ("quick sight", "quicksight") differs only in its spaces: not listed
    differs = [d for d in differs if d[0].replace(" ", "") != d[1].replace(" ", "")]
    extra = extra_words(ops, want, got)
    out = {"ok": r >= MIN_RATIO and not extra, "ratio": round(r, 3), "against": name, "heard": heard,
           "differs": differs}
    if extra:
        out["extra"] = extra
    return out


def extra_words(ops, want, got):
    """R572: words heard that the line doesn't have, enough to be a repeat: EXTRA_END_WORDS or more inserted before
    the line's first word or after its last (the engine voicing its previous or next text), or EXTRA_MID_WORDS or more
    inserted inside it. A replace counts by how many more words were heard than the line has there (Fable 2026-11-14
    S1: "then pick" heard "I'll open Border and pick" is a replace of one word by four). [{"where": "start"|"end"|
    "inside", "words": "..."}]. A word heard differently, one for one, isn't one: the ratio judges those."""
    out = []
    for op, a, b, c, d in ops:
        if op not in ("insert", "replace"):
            continue
        if op == "replace" and difflib.SequenceMatcher(None, "".join(got[c:d]), "".join(want[a:b])).ratio() >= 0.8:
            continue                                  # the same letters heard as more words ("ShortOrLongFlight",
            #                                           "A-T-L"): a respelling, not a repeat
        where = "start" if a == 0 else "end" if b == len(want) else "inside"
        if (d - c) - (b - a) >= (EXTRA_MID_WORDS if where == "inside" else EXTRA_END_WORDS):
            out.append({"where": where, "words": " ".join(got[c:d])})
    return out


def _why(err):
    """An exception as a report's reason: its class and its message's first line (the Hub's run to a paragraph)."""
    first = (str(err).strip().splitlines() or [""])[0]
    return f"{type(err).__name__}: {first[:200]}"


def transcribe(paths, each=None):
    """{path: (heard text, None)}, or (None, why) for a clip that can't be heard here; each(path, result), when
    given, as each clip is heard (Fable's r2 N1: about 5.8 s a clip on this PC, so the caller keeps each verdict as it
    lands, and a build stopped part-way keeps what it heard). The model loads once, and only
    when a clip decodes. HF_HUB_OFFLINE: the model is cached, and this PC's IPv6 route to the Hub resets (GOTCHAS).
    Never raises (Fable's M1 on R312 item 7): a model that won't load (not cached on this machine, as on the secondary laptop
    failover or after a cache clean, with the Hub forced offline) leaves every decoded clip unheard, and a clip Whisper
    fails on leaves that clip unheard, as a decoder error does. The build had died after voicing (its clips cached and
    billed, no lines.json); now it warns, keeps no verdict, and the next build that can hear them does."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        from faster_whisper import decode_audio
    except ImportError as err:
        return {p: (None, f"faster-whisper isn't installed ({err})") for p in paths}
    audio, out = {}, {}
    for p in paths:
        try:
            audio[p] = decode_audio(str(p), sampling_rate=16000)
        except Exception as err:                    # PyAV's errors are its own classes
            out[p] = (None, f"not decoded ({type(err).__name__}: {err})")
    if not audio:
        return out
    try:
        from pipeline.ml.whisper import Listener
        ears = Listener(MODEL)                      # the GPU when it works there (2026-11-07), else the CPU
    except Exception as err:                        # not in the cache, offline (huggingface_hub's own classes)
        return {**out, **{p: (None, f"the model didn't load ({_why(err)})") for p in audio}}

    def hear(a):
        def run(model):                             # the segments are a generator: the decoding runs in the join
            segs, _ = model.transcribe(a, language="en", beam_size=5, condition_on_previous_text=False)
            return " ".join(s.text.strip() for s in segs).strip()
        return run

    for p, a in audio.items():
        try:                                        # a GPU error mid-run (VRAM taken): this clip and the rest heard
            out[p] = (ears.run(hear(a)), None)      # on the CPU, said in one line (Fable's R108 S2)
        except Exception as err:
            out[p] = (None, f"not transcribed ({_why(err)})")
        if each:
            each(p, out[p])
    return out


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _fields(path, display, spoken):
    return {"model": MODEL, "sha256": _sha(path), "display": display, "spoken": spoken}


def kept(key, display, spoken, cache=None):
    """The verdict kept beside a clip, when it was made from this clip and these texts; else None."""
    cache = cache or CACHE
    side, mp3 = cache / f"{key}.words.json", cache / f"{key}.mp3"
    if not side.exists() or not mp3.exists():
        return None
    v = json.loads(side.read_text(encoding="utf-8"))
    if v.get("fields") != _fields(mp3, display, spoken):
        return None
    if v.get("heard") is not None:                  # R572: judged again from the hearing it keeps (no Whisper), so a
        v = {**v, "ok": None, "extra": None}        # verdict kept before the extra-words rule meets it too
        v.pop("extra")
        v.update(verdict(display, spoken, v["heard"]))
    return v


def check(clips, cache=None, hear=None):
    """{key: verdict} for clips [(key, display, spoken)]: the kept verdict where it still fits, and for each clip in
    `hear` (every one when None) without one, faster-whisper's, kept beside the clip. A clip that can't be heard gets
    {"ok": None, "why": ...}, and nothing kept. A clip outside `hear` without a kept verdict is left out."""
    cache, out, todo = cache or CACHE, {}, []
    for key, display, spoken in clips:
        v = kept(key, display, spoken, cache)
        if v is not None:
            out[key] = v
        elif (hear is None or key in hear) and (cache / f"{key}.mp3").exists():
            todo.append((key, display, spoken))
    texts, t0 = {cache / f"{k}.mp3": (k, d, s) for k, d, s in todo}, time.monotonic()

    def keep(mp3, result):                          # each verdict kept as it lands (Fable's r2 N1)
        key, display, spoken = texts[mp3]
        text, why = result
        if text is None:
            out[key] = {"ok": None, "why": why}
            return
        out[key] = v = {**verdict(display, spoken, text), "fields": _fields(mp3, display, spoken)}
        (cache / f"{key}.words.json").write_text(json.dumps(v, indent=1, ensure_ascii=False), encoding="utf-8")
        n = sum(1 for k in out if k in {x for x, _, _ in todo} and out[k].get("ok") is not None)
        if n == 1 or n % 20 == 0 or n == len(todo):
            per = (time.monotonic() - t0) / n
            print(f"  clip words: {n} of {len(todo)} heard ({per:.1f} s a clip, about "
                  f"{per * (len(todo) - n) / 60:.0f} min left)", flush=True)

    if todo:
        if len(todo) > 1:
            print(f"  clip words: hearing {len(todo)} clips with no kept verdict (several seconds each, once)", flush=True)
        heard = transcribe(list(texts), each=keep)
        for mp3, result in heard.items():           # a clip the decoder or the model never reached
            if texts[mp3][0] not in out:
                keep(mp3, result)
    return out


def failed(v):
    """A verdict that fails and that nobody accepted (accept)."""
    return v is not None and v.get("ok") is False and not v.get("accepted")


def accept(key, why, cache=None):
    """Keep a clip whose verdict failed, once it has been listened to (a wrong hearing): the kept verdict says so,
    with why and when, and the build passes it."""
    side = (cache or CACHE) / f"{key}.words.json"
    if not side.exists():
        raise SystemExit(f"{side}: no kept verdict (run the check first)")
    v = json.loads(side.read_text(encoding="utf-8"))
    v["accepted"] = {"why": why, "on": date.today().isoformat()}
    side.write_text(json.dumps(v, indent=1, ensure_ascii=False), encoding="utf-8")
    return v


def describe(line, key, v):
    """One verdict as a report line."""
    if v.get("ok") is None:
        return f"{line}: not heard, {v['why']} (audio_cache/{key}.mp3)"
    s = f"{line}: {v['ratio']:.2f} against its {v['against']} text, heard {v['heard']!r} (audio_cache/{key}.mp3)"
    if v.get("accepted"):
        s += f"; accepted {v['accepted']['on']}: {v['accepted']['why']}"
    elif v["ok"] and v["differs"]:
        s += "; differs: " + ", ".join(f"{a!r} heard {b!r}" for a, b in v["differs"])
    if v.get("extra") and not v.get("accepted"):
        s += "; extra words (R572: a repeat): " + ", ".join(f"{e['words']!r} at its {e['where']}" for e in v["extra"])
    return s


def from_steps(path):
    """[(line id, key, display, spoken)]: the clips a step list's lines.json plays for its clone lines."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    lines_path = EXERCISES / doc["exercise"] / doc.get("lines_file", "lines.json")
    lines = json.loads(lines_path.read_text(encoding="utf-8")) if lines_path.exists() else {}
    out = []
    for s in doc["steps"]:
        n = s.get("narration") or {}
        ln = lines.get(n.get("line_id"))
        if n.get("source", "clone") == "clone" and n.get("text") and ln:
            out.append((n["line_id"], ln["key"], ln["text"], ln.get("spoken")))
    return out


def from_keys(keys, cache=None):
    """[(key, key, display, spoken)]: cached clips by key, the line each one's meta says it was voiced for."""
    out = []
    for k in keys:
        meta = json.loads(((cache or CACHE) / f"{k}.json").read_text(encoding="utf-8"))
        out.append((k, k, meta["display_text"], meta.get("key_fields", {}).get("spoken_text")))
    return out


def main(argv):
    opts = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    args = [a for a in argv if not a.startswith("--")]
    if args[:1] == ["accept"] and len(args) == 2 and opts.get("why"):
        print(describe(args[1], args[1], accept(args[1], opts["why"])))
        return 0
    if opts.get("keys") and not args:
        rows = from_keys(opts["keys"].split(","))
    elif len(args) == 1 and not opts:
        rows = from_steps(args[0])
    else:
        print(__doc__)
        return 2
    got = check([(k, d, s) for _, k, d, s in rows])
    bad = [(ln, k) for ln, k, _, _ in rows if failed(got.get(k))]
    unheard = [(ln, k) for ln, k, _, _ in rows if (got.get(k) or {}).get("ok") is None]
    differ = [(ln, k) for ln, k, _, _ in rows if got.get(k, {}).get("ok") and got[k].get("differs")]
    for title, which in (("Says another line (fails)", bad), ("Not heard", unheard), ("Heard differently (listen)",
                                                                                       differ)):
        if which:
            print(f"{title}:")
            for ln, k in which:
                print("  " + describe(ln, k, got[k]))
    if "--all" in argv:
        print("Every clip:")
        for ln, k, _, _ in rows:
            print("  " + describe(ln, k, got[k]))
    print(f"{len(rows)} clips: {len(bad)} fail, {len(unheard)} not heard, {len(differ)} heard differently")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main(sys.argv[1:]))
