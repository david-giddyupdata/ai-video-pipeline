"""R572 (VIDEO_RULES S12): the voice has no clicks, gaps or repeats. No click or glitch before a line's first word, no
drop-out inside a line, no line said twice; a find stops the round. David's review of 2026-11-14 heard: a click before
"Next" at 05-C 3:00.5, before "Now" at 06-D 4:30.3 (frame 8110), before "Next" at 06-E 1:45.0 (frame 3150); in 07-A
"Next, we'll tidy the top with a container" silent after "we'll" for about 2 s (frames 7630 to 7685) and "I'll open
Border" said twice (frames 10300, 10350).

The causes (research/tj1_r14/DONE_K.md):
  click    the clone says a short syllable before a line's first word and runs into it ("Ne-Next", "Na-Now"): about
           0.06 s of loud vowel-like sound starting 0.11 to 0.13 s before the word, in the clip ElevenLabs returned
           (audio_cache/<key>.mp3), passed through untouched (clean.head_burst needs a dip before the word). Fixed at
           the source: pipeline.narration.clean version 4 silences it (head_stutter) where the first word starts with
           a consonant; this check stops on any left.
  drop-out 07-A's chapter card wait (R272: card_until="tidy", a word inside the sentence): the planner held the line
           1.76 s after "Next, we'll" while the card played. The plan check stops on a beat inside a sentence that
           holds the voice over the mid-sentence cap (S14's, house 0.8 s); the fix is the card line's own sentence.
  repeat   ElevenLabs voiced the line's previous_text ("I'll open Border,") again at the head of the next clip ("and
           pick dark gray..."); the clip-words check heard it (ratio 0.889) and passed it, the ratio being over 0.8.
           Fixed at the source: pipeline.narration.clipwords fails extra words at a clip's start or end
           (EXTRA_END_WORDS), on kept verdicts too (judged again from the hearing they keep).

Two places, as R572 asks:
  plan_findings(run, plan)          the round's precheck: each line's played clip (its head), the beats between its
                                    parts against its sentences, each clip's words verdict, the junction of two lines
  final_findings(final_dir, plan)   the final's own sound (the MP4 that ships): each line's head as the final plays
                                    it, each word's span heard (not silent), each silence inside a sentence, and
                                    (hear=True) faster-whisper over the whole sound for a phrase said twice that the
                                    script doesn't say twice

    python -m pipeline.edit.r572 plan runs/<run_id> [--plan=<edit_plan.json>]
    python -m pipeline.edit.r572 final <final dir> --plan=<edit_plan.json> [--no-hear] [--cache=<dir>]
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

from pipeline.config import ROOT, tool
from pipeline.narration import clean, clipwords, timing

CACHE = ROOT / "audio_cache"
SR = clean.SR
MID_CAP_S = 0.8                  # S14's house cap (plan.MID_SENTENCE_MAX_S; the plan's pacing mid_sentence_max_s wins)
SENTENCE_END = re.compile(r"[.!?]")
SILENT_DB = -45.0                # a 10 ms window of the final under this is silence (the clone's pauses: -75 to -90)
WORD_JUDGED_S = 0.06             # a word's span, less WORD_EDGE_S at each end, at least this long is judged heard or not
WORD_EDGE_S = 0.03               # (the aligner's 80 ms frames put a word's edges up to a frame off)
REPEAT_MIN_WORDS = 3             # a phrase this long heard twice ...
REPEAT_WINDOW_S = 8.0            # ... its second time starting within this of its first
JUNCTION_MAX_WORDS = 6           # two lines' junction: the last k words of one equal to the first k of the next
PART_OVERLAP_S = 0.05            # a part starting this far before the last one's end plays words again
HEAR_SR = 16000


def _finding(check, t, what, **more):
    from pipeline.edit.checks import finding
    return finding(check, "R572", t, what, stop=True, **more)


def _listed(check, t, what, **more):
    """A note the round carries, not a stop (the line check's " listed" rule; the precheck lists it)."""
    from pipeline.edit.checks import finding
    return finding(check, "R572 listed", t, what, stop=False, **more)


def cap_of(plan):
    return ((plan.get("settings") or {}).get("pacing") or {}).get("mid_sentence_max_s", MID_CAP_S)


def line_words(n, cache=CACHE):
    """A narration entry's words as it was built (timing.of: the aligner's, on its display text), each with
    "ends_sentence" (a . ! or ? between it and the next word)."""
    meta = timing.of(n) if cache == CACHE else timing.of(n, cache=cache)   # (the line check's tests stand in for of(n))
    ws, disp = meta["words"], meta.get("display_text") or ""
    out = []
    for i, w in enumerate(ws):
        if "char" in w and disp:
            nxt = ws[i + 1]["char"][0] if i + 1 < len(ws) and "char" in ws[i + 1] else len(disp)
            tail = disp[w["char"][1]:nxt]
        else:
            tail = w["word"][-1:]
        out.append({**w, "ends_sentence": bool(SENTENCE_END.search(tail))})
    return out


def _parts(n):
    return sorted(n.get("parts") or [], key=lambda p: p["in"])


def _name(n):
    return n.get("step") or n.get("line_id")


# ---------------------------------------------------------------------------------------------------- the plan
def plan_clicks(run, plan, cache=CACHE):
    """A syllable before a line's first word (clean.head_glitch) in the clip the plan plays, where its head plays."""
    out, run = [], Path(run)
    for n in plan.get("narration") or []:
        parts = _parts(n)
        if not parts or not n.get("src"):
            continue                                  # nothing played, or no clip (a silent step)
        inn = parts[0]["in"]
        try:
            ws = [w for w in line_words(n, cache) if w["start"] >= inn - 0.02]
            if not ws or ws[0]["start"] - inn < clean.GLITCH_LEAD_S:
                continue                              # no head before the first word played (a cut head, R234)
            x = clean.decode(run / n["src"])[int(round(inn * SR)):]
        except Exception as e:                        # noqa: BLE001 (reported: the check can't vouch for the line)
            out.append(_finding("voice_click", n["start"], f"{_name(n)}: its clip can't be read to measure its start "
                                f"({type(e).__name__}): R572's click check unmeasured", step=n.get("step")))
            continue
        g = clean.head_glitch(x, SR, ws[0]["start"] - inn)   # (in the part's own time: the played head)
        if g:
            g = {**g, "onset": round(g["onset"] + inn, 3)}
            out.append(_finding("voice_click", parts[0]["at"] + g["onset"] - inn,
                                click_text(_name(n), ws[0]["word"], g), step=n.get("step"), glitch=g))
    return out


def click_text(name, word, g):
    vowel = not clean.stutter_cuttable(word)
    return (f"{name}: a syllable before its first word \"{word}\": {g['vowel_s']:.2f} s of vowel-like sound (peak "
            f"{g['peak_db']:.0f} dB) from {g['onset']:.2f} s of the clip, {g['lead_s']:.2f} s before the word, heard as "
            "a click (R572). " + ("The cleaner never cuts before a word that starts vowel-like: voice the line again with "
                                  "another seed, or cut its head (pipeline.narration.cut_head)" if vowel else
                                  "pipeline.narration.clean (version 4) silences it: plan the round again (its clips "
                                  "are cleaned again), or voice the line again with another seed"))


def plan_dropouts(plan, cache=CACHE):
    """A silence inside a sentence over the cap where a line's parts meet (a beat, a chapter card's wait, a cut):
    from the last word played before the boundary to the first after it, on the plan's own times."""
    cap, out = cap_of(plan), []
    for n in plan.get("narration") or []:
        parts = _parts(n)
        if len(parts) < 2:
            continue
        try:
            ws = line_words(n, cache)
        except Exception as e:                        # noqa: BLE001 (reported: the check can't vouch for the line)
            out.append(_finding("voice_dropout", n["start"], f"{_name(n)}: its words can't be read "
                                f"({type(e).__name__}): R572's drop-out check unmeasured", step=n.get("step")))
            continue
        for p, q in zip(parts, parts[1:]):
            before = [w for w in ws if p["in"] - 0.02 <= w["start"] < p["out"] - 0.01]   # (its end may run past
            #                                     the part's out: the aligner's 80 ms frames, 07-A's "container")
            after = [w for w in ws if w["start"] >= q["in"] - 0.02]
            if not before or not after or before[-1]["ends_sentence"]:
                continue
            w1, w2 = before[-1], after[0]
            t1 = p["at"] + min(w1["end"], p["out"]) - p["in"]
            t2 = q["at"] + max(w2["start"], q["in"]) - q["in"]
            if t2 - t1 > cap + 1e-3:
                beat = next((b for at, b in n.get("beats") or [] if abs(at - p["out"]) < 0.02), None)
                out.append(_finding("voice_dropout", t1, f"{_name(n)}: {t2 - t1:.2f} s of silence inside the sentence "
                                    f"\"...{w1['word']}\" | \"{w2['word']}...\"" + (f" (a {beat:.2f} s beat)" if beat
                                    else "") + f", over the {cap:.1f} s a sentence allows (S14): the voice drops out "
                                    "(R572). Put the wait at a sentence's end or shorten it; a chapter card's wait "
                                    "(R272's card_until) needs the card's words to be a sentence of their own, "
                                    "card_until on the next sentence's first word", step=n.get("step")))
    return out


def plan_repeats(plan, cache=CACHE):
    """Words said twice: a clip whose kept words verdict has extra words (clipwords.extra_words, judged again from its
    hearing), the same words ending one line and starting the next, a part that plays its clip's words again."""
    out, nar = [], sorted(plan.get("narration") or [], key=lambda n: n["start"])
    for n in nar:
        meta_p = cache / f"{n['key']}.json"
        if meta_p.exists():
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            spoken = (meta.get("key_fields") or {}).get("spoken_text")
            v = next((v for v in (clipwords.kept(n["key"], d, spoken, cache) for d in dict.fromkeys(
                [n.get("display_text"), meta.get("display_text")]) if d) if v), None)
            if v is None:                             # (Fable 2026-11-14 M2: a skipped line was silent)
                out.append(_listed("voice_repeat", n["start"], f"{_name(n)}: no words verdict for its clip as voiced "
                                   "(none kept, or kept for other text): R572's repeat check can't judge it on the "
                                   "plan (run the narration build; the final's hearing still covers it)",
                                   step=n.get("step")))
            elif v.get("extra") and not v.get("accepted"):
                out.append(_finding("voice_repeat", n["start"], f"{_name(n)}: its clip says words its line doesn't ("
                                    + ", ".join(f"\"{e['words']}\" at its {e['where']}" for e in v["extra"])
                                    + f"; heard \"{v['heard']}\"): the voice says them twice (R572). Voice it again "
                                    "(another seed, or without the previous line as context)", step=n.get("step")))
        parts = _parts(n)
        for p, q in zip(parts, parts[1:]):
            if q["in"] < p["out"] - PART_OVERLAP_S:
                out.append(_finding("voice_repeat", q["at"], f"{_name(n)}: a part plays its clip from {q['in']:.2f} s, "
                                    f"before the last part's end at {p['out']:.2f} s: those words are said twice "
                                    "(R572)", step=n.get("step")))
    for a, b in zip(nar, nar[1:]):
        wa = clipwords.norm(a.get("display_text") or "")
        wb = clipwords.norm(b.get("display_text") or "")
        k = next((k for k in range(min(JUNCTION_MAX_WORDS, len(wa), len(wb)), REPEAT_MIN_WORDS - 1, -1)
                  if wa[-k:] == wb[:k]), None)
        if k:
            out.append(_finding("voice_repeat", b["start"], f"{_name(a)} ends and {_name(b)} starts with the same words "
                                f"\"{' '.join(wb[:k])}\": said twice (R572)", step=b.get("step")))
    return out


def plan_findings(run, plan, cache=CACHE):
    """R572's checks on the plan, for the round's precheck: each a stop (stop True), except a line whose clip has no
    words verdict to judge (listed). A fault of the check itself is a stop, "R572 not run": the round can't pass
    unchecked."""
    try:
        return plan_clicks(run, plan, cache) + plan_dropouts(plan, cache) + plan_repeats(plan, cache)
    except Exception as e:                            # noqa: BLE001
        from pipeline.edit.checks import finding
        return [finding("voice_click", "R572 not run", None, f"R572 checks not run: {type(e).__name__}: "
                        f"{str(e)[-200:]}", stop=True)]


# --------------------------------------------------------------------------------------------- the final's sound
def decode(path, sr=SR):
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f",
                          "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def windows_db(x, sr, a, b, win=0.01):
    i0, i1, k = max(0, int(a * sr)), min(len(x), int(b * sr)), int(win * sr)
    if i1 - i0 < k:
        return np.array([])
    m = (i1 - i0) // k
    seg = x[i0:i0 + m * k].astype(np.float64).reshape(m, k)
    return 20 * np.log10(np.sqrt((seg ** 2).mean(axis=1)) + 1e-12)


def longest_run(mask):
    best = cur = 0
    for v in mask:
        cur = cur + 1 if v else 0
        best = max(best, cur)
    return best


def placed_words(n, events, fps, cache=CACHE):
    """[(word, start, end)] on the final: the line's words through its voice events in the final (each event plays
    its clip from `in` for `n` frames at `at`)."""
    ws = line_words(n, cache)
    out = []
    for w in ws:
        for e in events:
            a, b = e["in"] / fps, (e["in"] + e["n"]) / fps
            if a - 0.02 <= w["start"] < b - 0.01:
                t = e["at"] / fps + max(w["start"], a) - a
                out.append((w, t, e["at"] / fps + min(w["end"], b) - a))
                break
    return out


def hear_final(mp4, cache_file=None, shared_dir=None):
    """faster-whisper's words over the final's sound: [(word, start, end)], kept in cache_file (by the MP4's size and
    time) and in shared_dir/<the sound's hash>.json, so another round with the same sound (a span round, a fix of
    pictures only) hears nothing again. None when it can't hear here (the reason printed)."""
    mp4 = Path(mp4)
    st = mp4.stat()
    sig = {"mp4": str(mp4), "size": st.st_size, "mtime": int(st.st_mtime), "model": clipwords.MODEL}
    if cache_file and Path(cache_file).exists():
        kept = json.loads(Path(cache_file).read_text(encoding="utf-8"))
        if kept.get("sig") == sig:
            return [tuple(w) for w in kept["words"]]
    audio = decode(mp4, HEAR_SR)
    import hashlib
    sound = hashlib.sha1(np.round(audio * 32767).astype(np.int16).tobytes()).hexdigest()[:20]
    shared = Path(shared_dir) / f"{sound}.json" if shared_dir else None
    if shared and shared.exists():                    # the same sound heard for another round: its words again
        words = [tuple(w) for w in json.loads(shared.read_text(encoding="utf-8"))["words"]]
        if cache_file:
            Path(cache_file).write_text(json.dumps({"sig": sig, "device": "kept", "sound": sound, "words": words}),
                                        encoding="utf-8")
        return words
    import os
    os.environ["HF_HUB_OFFLINE"] = "1"
    try:
        from pipeline.ml.whisper import Listener
        ears = Listener(clipwords.MODEL)
    except Exception as e:                            # noqa: BLE001 (not installed, not cached, no GPU and no CPU)
        print(f"  R572: the final's sound can't be heard here ({type(e).__name__}: {e}); repeats unchecked on it")
        return None

    def run(model):
        segs, _ = model.transcribe(audio, language="en", beam_size=5, word_timestamps=True,
                                   condition_on_previous_text=False, vad_filter=False)
        return [(w.word.strip(), round(w.start, 3), round(w.end, 3)) for s in segs for w in (s.words or [])]

    words = ears.run(run)
    if cache_file:
        Path(cache_file).write_text(json.dumps({"sig": sig, "device": ears.device, "sound": sound, "words": words}),
                                    encoding="utf-8")
    if shared:
        shared.parent.mkdir(parents=True, exist_ok=True)
        shared.write_text(json.dumps({"model": clipwords.MODEL, "words": words}), encoding="utf-8")
    return words


def _norm_words(items):
    """[(normalized word, start, end)] from [(text, start, end)]: clipwords.norm's words, a text giving none dropped,
    one giving several ("18" -> eighteen) each at its text's times."""
    out = []
    for text, a, b in items:
        for w in clipwords.norm(text):
            out.append((w, a, b))
    return out


def repeats_heard(heard, expected, body):
    """Phrases said twice that the script says once: the heard words (faster-whisper on the final) aligned with the
    script's (expected: the plan's words placed on the final) by difflib; a run of REPEAT_MIN_WORDS or more heard words
    the script doesn't have there (an insert) that repeats the words heard just before or after it is a repeat. A
    word heard differently ("Dep Delay" as "depth delay": a replace) is never one, nor a phrase the script itself
    says twice. body: (start, end) of the final's narrated part; a repeat outside it (the avatar's intro and outro,
    whose words the plan doesn't hold) is listed, not stopped on. [(phrase, t1, t2, in_body)]: t1 the first saying's
    start, t2 the second's."""
    import difflib
    hw, ew = _norm_words(heard), _norm_words(expected)
    hs, es = [w for w, _, _ in hw], [w for w, _, _ in ew]
    found, k = [], REPEAT_MIN_WORDS
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, es, hs, autojunk=False).get_opcodes():
        if op not in ("insert", "replace") or (j2 - j1) - (i2 - i1) < k:
            continue
        ins = hs[j1:j2]
        for L in range(len(ins), k - 1, -1):           # the longest repeated run at either end of the extra words
            if hs[j1 - L:j1] == ins[:L] and j1 - L >= 0:
                t1, t2 = hw[j1 - L][1], hw[j1][1]
                break
            if hs[j2:j2 + L] == ins[-L:]:
                t1, t2 = hw[j2 - L][1], hw[j2][1]
                break
        else:
            continue
        phrase = " ".join(ins[:L]) if hs[j1 - L:j1] == ins[:L] else " ".join(ins[-L:])
        found.append((phrase, t1, t2, body[0] <= t1 and t2 <= body[1]))
    return found


def final_findings(final_dir, plan, fps=None, mp4=None, hear=True, cache_dir=None, cache=CACHE):
    """R572 on the final's own sound. {"ok", "stops": [text], "listed": [text], "findings": [...], "heard": n words or
    None}. The final's folder holds the MP4 (or mp4=) and sound_events.json (where each line's clip plays)."""
    from pipeline.edit.checks import tc
    d = Path(final_dir)
    mp4 = Path(mp4) if mp4 else next(iter(sorted(d.glob("*_final_remotion.mp4"))), None)
    fps = fps or plan.get("fps", 30)
    if not (d / "sound_events.json").exists() or mp4 is None:   # (Fable 2026-11-14 S2: never a silent pass)
        return {"ok": False, "skipped": "no sound_events.json or no MP4", "findings": [], "heard": None, "listed": [],
                "stops": [f"R572 not measured: no sound_events.json or no MP4 in {d}"]}
    ev = json.loads((d / "sound_events.json").read_text(encoding="utf-8"))["final"]
    x = decode(mp4)
    nar = {n["line_id"]: n for n in plan.get("narration") or []}
    by_line = {}
    for e in ev:
        if e.get("name") in nar:
            by_line.setdefault(e["name"], []).append(e)
    cap, found, listed, expected = cap_of(plan), [], [], []
    for lid, es in by_line.items():
        n, es = nar[lid], sorted(by_line[lid], key=lambda e: e["at"])
        try:
            pw = placed_words(n, es, fps, cache)
        except Exception as e:                        # noqa: BLE001
            listed.append(f"{_name(n)}: its words can't be read ({type(e).__name__}): R572 unmeasured on it")
            continue
        expected += [(w["word"], a, b) for w, a, b in pw]
        e0 = es[0]                                    # the line's first event: its head as played (from its in)
        rel = pw[0][0]["start"] - e0["in"] if pw else -1
        if rel >= clean.GLITCH_LEAD_S:
            t0 = e0["at"] / fps
            g = clean.head_glitch(x, SR, rel, t0=t0)
            if g:
                found.append(_finding("voice_click", t0 + g["onset"], click_text(_name(n), pw[0][0]["word"], g),
                                      step=n.get("step"), glitch=g))
        for w, a, b in pw:                            # a word whose span is silent: the voice dropped out there
            a2, b2 = a + WORD_EDGE_S, b - WORD_EDGE_S
            if b2 - a2 >= WORD_JUDGED_S:
                lv = windows_db(x, SR, a2, b2)
                if len(lv) and float(lv.max()) < SILENT_DB:
                    found.append(_finding("voice_dropout", a, f"{_name(n)}: the final is silent where \"{w['word']}\" "
                                          f"is placed ({a:.2f} to {b:.2f} s, loudest {float(lv.max()):.0f} dB): the "
                                          "voice drops out (R572)", step=n.get("step")))
        for (w1, a1, b1), (w2, a2, b2) in zip(pw, pw[1:]):   # a silence inside a sentence over the cap
            if w1["ends_sentence"] or a2 - b1 <= cap:
                continue
            lv = windows_db(x, SR, b1, a2)
            run_s = longest_run(lv < SILENT_DB) * 0.01
            if run_s > cap:
                found.append(_finding("voice_dropout", b1, f"{_name(n)}: {run_s:.2f} s of silence inside the sentence "
                                      f"\"...{w1['word']}\" | \"{w2['word']}...\" on the final ({tc(b1)} to "
                                      f"{tc(a2)}), over the {cap:.1f} s a sentence allows (S14): the voice drops out "
                                      "(R572)", step=n.get("step")))
    heard = None
    if hear and expected:
        cf = Path(cache_dir) / "r572_heard.json" if cache_dir else d / "r572_heard.json"
        heard = hear_final(mp4, cf, Path(cache_dir) if cache_dir else d.parent / "r572_heard")
        if heard is None:                             # (Fable 2026-11-14 S2: unheard is a stop when asked for)
            found.append(_finding("voice_repeat", None, "the final's sound couldn't be heard (faster-whisper): repeats "
                                  "unchecked on it (AIDV_R572_HEAR=0 rests them on the precheck's clip verdicts)"))
        else:
            body = (min(a for _, a, _ in expected) - 0.5, max(b for _, _, b in expected) + 0.5)
            for phrase, t1, t2, in_body in repeats_heard(heard, sorted(expected, key=lambda w: w[1]), body):
                text = (f"\"{phrase}\" heard twice, at {tc(t1)} and {tc(t2)}, where the script says it once: a line "
                        "said twice (R572)")
                if in_body:
                    found.append(_finding("voice_repeat", t1, text))
                else:
                    listed.append(f"{tc(t1)} R572 (outside the narrated body, the avatar's words: listen): {text}")
    stops = [f"{(f['tc'] + ' ') if f['tc'] else ''}{f['rule']} {f['check']}: {f['what']}"
             for f in sorted(found, key=lambda f: (f["t"] is None, f["t"] or 0))]
    return {"ok": not stops, "stops": stops, "listed": listed, "findings": found,
            "heard": None if heard is None else len(heard), "mp4": str(mp4)}


def check_final_dir(out, mp4, plan, fps, hear=True):
    """final_remotion's R572 check: the result kept in out/r572.json."""
    res = final_findings(out, plan, fps, mp4=mp4, hear=hear)
    (Path(out) / "r572.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    return res


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    opt = {a.split("=", 1)[0][2:]: (a.split("=", 1)[1] if "=" in a else True) for a in argv if a.startswith("--")}
    if len(args) < 2 or args[0] not in ("plan", "final"):
        raise SystemExit(__doc__)
    if args[0] == "plan":
        run = Path(args[1])
        pp = Path(opt["plan"]) if "plan" in opt else run / "edit_plan.json"
        plan = json.loads(pp.read_text(encoding="utf-8"))
        fs = plan_findings(run, plan)
        for f in fs:
            print(f"STOP {f['tc']} {f['rule']} {f['check']}: {f['what']}")
        print(f"R572 plan: {len(fs)} stop(s)")
        return 1 if fs else 0
    d = Path(args[1])
    plan = json.loads(Path(opt["plan"]).read_text(encoding="utf-8"))
    res = final_findings(d, plan, hear="no-hear" not in opt, cache_dir=opt.get("cache"))
    for s in res["stops"]:
        print(f"STOP {s}")
    for s in res["listed"]:
        print(f"LISTED {s}")
    print(f"R572 final: {len(res['stops'])} stop(s), {len(res['listed'])} listed, heard {res['heard']} words")
    if opt.get("json"):
        Path(opt["json"]).write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    return 1 if res["stops"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
