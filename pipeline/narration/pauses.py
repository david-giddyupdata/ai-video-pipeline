"""R490 (G29: the move after an opening pop-up waits for it): a longer pause inside a voiced line, made from the clip
the build voiced, so nothing is voiced again and every reader (the stage, the edit, the avatar's upload) hears it.

A narration line may carry
    "pauses": [{"word": "We'll", "nth": 2, "pause_s": 1.8, "why": "..."}]
which makes the silence before that word (the nth match, at or after the first match of "after" when given; the words
compared as pipeline.edit.stage.at_word compares them, so the spec can name the same word as the stage's left_move)
pause_s long: from the previous word's last sound to the word's first sound, a breath before the word counted as the
word's. The build (pipeline.narration.build) applies it after voicing, timing and its run-on check:

  * where: measured on the clip cleaned as every reader hears it (clean.clean), as cut_span measures (its Sound, the
    same threshold and breath detection): the previous word's last sound (after breaths.beat_point's silence) and the
    next sound after it (a breath or the word). The silence goes in at the quietest point between them with QUIET_S
    of silence on each side, so an inhale before the word stays with the word;
  * how: digital silence spliced into the clip's own samples (its own rate), the clip's samples within FADE_S of the
    joint faded to it and back, so no click is possible; encoded at the clip's bitrate (cut_span.encode, which proves
    the MP3 sits on what was spliced);
  * the new clip: audio_cache/<key>.mp3 and .json under a key made from the voiced clip's key and the pauses
    ("paused_from" in its meta names the clip and each pause's at_s and added_s); its engine words and boundaries,
    and its alignment (a side file made for the new clip: its SHA-256, the same spoken text), are the voiced clip's
    shifted by each added silence, so nothing is aligned again;
  * checked on the new MP3, cleaned: the word starts where it should (the old onset plus what was added, within
    cut_span's MP3_SLACK_S), the silence is silent, no click near either joint, and the pause measures pause_s within
    PAUSE_TOL_S. Refused: a pause already as long (nothing to add), a target over MAX_PAUSE_S (S4's 2 s ceiling on
    heard silence), a word that isn't in the line, or the first word.

A clip already made for the same voiced clip and pauses is reused (nothing written). The voiced clip stays cached under
its own key. cut_head and cut_span work on the voiced line's key: to cut a paused line, take its "pauses" off, cut,
and put them back (the build pauses the cut clip).
"""
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from pipeline.config import tool
from pipeline.narration import breaths, clean, timing
from pipeline.narration.cut_span import MP3_SLACK_S, QUIET_S, STEP_S, Sound, encode, word_onset

MAX_PAUSE_S = 1.95        # S4: heard silence fails at 2.0 s; the planner keeps 0.05 s under it
PAUSE_TOL_S = 0.02        # the pause measured on the new MP3 against pause_s (an MP3 granule is 13 ms, the measure 1 ms)
FADE_S = 0.005            # the clip's samples faded into and out of the added silence (both sides are already quiet)
CLICK_NEAR_S = 0.02
TAIL_GRACE_S = 0.08       # 2026-11-09 (04-C's clone outro): the cleaning may silence the previous word's soft
                          # release once the silence after it is longer (56 ms of "virtually"), so the heard
                          # pause runs that much over the one asked; allowed up to this, when that is the cause
SPEC_KEYS = ("word", "nth", "after", "pause_s")


def norm(w):
    """pipeline.edit.stage.norm: the stage's word matching, so a pause can name the left_move's word as it does."""
    return re.sub(r"[^a-z0-9']", "", w.lower())


def word_at(words, spec):
    """The index of the word a pause spec names in a line's timed display words: the nth match (1 by default) at or
    after the first match of "after" (as stage.at_word)."""
    w, nth, i0 = norm(spec["word"]), spec.get("nth", 1), 0
    if spec.get("after"):
        i0 = next((i for i, x in enumerate(words) if norm(x["word"]) == norm(spec["after"])), None)
        if i0 is None:
            raise SystemExit(f"pauses: no word {spec['after']!r} in the line (the spec's after)")
    hits = [i for i in range(i0, len(words)) if norm(words[i]["word"]) == w]
    if len(hits) < nth:
        raise SystemExit(f"pauses: no word {spec} in the line")
    if hits[nth - 1] == 0:
        raise SystemExit("pauses: a pause goes between two words, not before the line's first")
    return hits[nth - 1]


def spec_of(pauses):
    """The pauses as they key the new clip: the reasons left out, nth 1 and pause_s as a float whether written or not
    (Fable's could: "nth" left out and "nth": 1 are the same pause, one clip)."""
    out = []
    for p in pauses:
        s = {"word": p["word"], "nth": int(p.get("nth", 1)), "pause_s": round(float(p["pause_s"]), 4)}
        if p.get("after"):
            s["after"] = p["after"]
        out.append(s)
    return out


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def paused_key(base_key, pauses):
    blob = json.dumps({"paused_from": base_key, "pauses": spec_of(pauses)}, sort_keys=True)   # (the voiced clip's
    # bytes aren't in the key: a clip voiced again under its key makes a new paused clip under the same key, apply())
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:20]


def measure(snd, brs, wav, words, i):
    """The pause before words[i] on a cleaned clip: (the previous word's last sound end, the first sound after it, a
    breath included, the word's own onset past any breath)."""
    q = breaths.beat_point(wav, words[i - 1]["start"], words[i]["start"])
    if q is None:
        raise SystemExit(f"pauses: no silence found after {words[i - 1]['word']!r}")
    off = snd.last_end(q)
    nxt = snd.first(q)
    on, _ = word_onset(snd, q, brs)
    if off is None or nxt is None or on is None:
        raise SystemExit(f"pauses: no sound found around the silence before {words[i]['word']!r}")
    return off, nxt, on


def plan(mp3, words, pauses, tmp, also=None):
    """Where each pause goes on the clip: [{word, index, pause_s, at_s (the joint), added_s, was_s, onset_s}], in
    clip order; measured on the clip cleaned as the edit plays it. also: other timed lists of the same display words
    (the engine's), whose word must move too. The joint stays before the word's logged start in every list (Fable's
    S1: the aligner's starts come in 80 ms steps, up to 0.28 s before the sound; shifted() moves a word only when its
    start is at or after the joint, so a joint past it would leave the word, and the stage's move, where they were)."""
    wav = Path(tmp) / "_pause_plan.wav"
    clean.clean(mp3, wav)
    x = clean.decode(wav)
    snd = Sound(x, clean.SR)
    brs = breaths.detect(wav, words)
    out = []
    for p in pauses:
        want = float(p["pause_s"])
        if want > MAX_PAUSE_S:
            raise SystemExit(f"pauses: {want} s is over {MAX_PAUSE_S} s (S4: heard silence fails at 2.0 s)")
        i = word_at(words, p)
        off, nxt, on = measure(snd, brs, wav, words, i)
        was = round(on - off, 4)
        add = round(want - was, 4)
        if add <= 0.01:
            raise SystemExit(f"pauses: the pause before {p['word']!r} is already {was} s (asked {want} s)")
        starts = [words[i]["start"]] + [ws[i]["start"] for ws in also or [] if len(ws) > i]
        ends_before = [words[i - 1]["start"]] + [ws[i - 1]["start"] for ws in also or [] if len(ws) > i]
        lo, hi = max([off] + ends_before) + QUIET_S, min([nxt] + starts) - QUIET_S
        if hi < lo:
            raise SystemExit(f"pauses: the word times put {p['word']!r} at {min(starts):.3f} s, before the silence "
                             f"after {words[i - 1]['word']!r} ends ({off:.3f} s): no joint both the sound and the word "
                             "list agree on")
        best = None
        for a in np.arange(lo, hi + 1e-9, STEP_S):
            a = round(float(a), 4)
            if not snd.quiet(a - QUIET_S, a + QUIET_S):
                continue
            lv = snd.level(a, QUIET_S)
            if best is None or lv < best[1] - 1e-9:
                best = (a, lv)
        if best is None:
            raise SystemExit(f"pauses: no silent point between {words[i - 1]['word']!r} and {p['word']!r} "
                             f"({off:.3f} to {nxt:.3f} s)")
        out.append({"word": p["word"], "nth": p.get("nth", 1), "index": i, "pause_s": want, "was_s": was,
                    "added_s": add, "at_s": best[0], "joint_dbfs": best[1], "onset_s": on, "sound_end_s": off})
    breaths._FEAT.pop(str(wav), None)
    out.sort(key=lambda r: r["at_s"])
    if len({r["index"] for r in out}) != len(out):
        raise SystemExit("pauses: two pauses before the same word")
    return out


def splice(x, sr, cuts):
    """x with each cut's silence put in at its at_s (clip seconds), the samples within FADE_S faded to it and back.
    -> (y, [(at_n, added_n)] in x's samples)."""
    h = max(1, int(round(FADE_S * sr)))
    ramp = np.sin(np.linspace(0, np.pi / 2, h)) ** 2          # 0 -> 1
    x = np.asarray(x, np.float64).copy()
    parts, pos, made = [], 0, []
    for c in cuts:
        a = int(round(c["at_s"] * sr))
        n = int(round(c["added_s"] * sr))
        if a - h < pos or a + h > len(x):
            raise SystemExit("pauses: a joint's fade runs off the clip or into another")
        x[a - h:a] *= ramp[::-1]                                 # out of the clip into the silence
        x[a:a + h] *= ramp                                       # and back
        parts += [x[pos:a], np.zeros(n)]
        pos = a
        made.append((a, n))
    parts.append(x[pos:])
    return np.concatenate(parts).astype(np.float32), made


def shifted(items, cuts, start, end):
    """Copies of timed items with every item starting at or after a joint moved later by that joint's silence (and
    every earlier one's). cuts: [{at_s, added_s}] in clip order (the voiced clip's seconds)."""
    out = []
    for it in items:
        d = sum(c["added_s"] for c in cuts if it[start] >= c["at_s"] - 1e-9)
        out.append(dict(it, **{start: round(it[start] + d, 3), end: round(it[end] + d, 3)}) if d else dict(it))
    return out


def check(mp3, words, cuts, tmp):
    """The new clip, cleaned as the edit plays it: each word starts its added silence later (within MP3_SLACK_S), the
    silence is silent, no click near either joint, and the pause is the one asked (PAUSE_TOL_S). -> [per pause]."""
    wav = Path(tmp) / "_pause_check.wav"
    clean.clean(mp3, wav)
    x = clean.decode(wav)
    snd = Sound(x, clean.SR)
    clicks = clean.clicks(x)
    done, bad, out = 0.0, [], []
    new_words = shifted(words, cuts, "start", "end")
    brs = breaths.detect(wav, new_words)
    for c in cuts:
        moved = round(new_words[c["index"]]["start"] - words[c["index"]]["start"], 3)
        if abs(moved - (done + c["added_s"])) > 2e-3:            # Fable's S1: the word list moved with the sound
            bad.append(f"{c['word']!r} moved {moved} s in the word list, not {done + c['added_s']:.3f} s")
        a0, a1 = c["at_s"] + done, c["at_s"] + done + c["added_s"]
        if not snd.quiet(a0 + QUIET_S, a1 - QUIET_S):
            bad.append(f"the silence before {c['word']!r} ({a0:.3f} to {a1:.3f} s) has sound in it")
        near = [k for k in clicks if abs(k[0] - a0) <= CLICK_NEAR_S or abs(k[0] - a1) <= CLICK_NEAR_S]
        if near:
            bad.append(f"a click near a joint before {c['word']!r}: {near}")
        off, _, on = measure(snd, brs, wav, new_words, c["index"])
        want_on = c["onset_s"] + done + c["added_s"]
        if abs(on - want_on) > MP3_SLACK_S:
            bad.append(f"{c['word']!r} starts at {on:.3f} s in the new clip, not {want_on:.3f} s")
        pause = round(on - off, 4)
        # the previous word's end, earlier on the new clip than on the voiced one: the cleaning took its tail (the
        # samples before the joint are the voiced clip's own); then the pause asked is the rest, within the grace
        tail = round(c["sound_end_s"] + done - off, 4) if c.get("sound_end_s") is not None else 0.0
        tail_ok = (PAUSE_TOL_S < tail <= TAIL_GRACE_S and abs(pause - tail - c["pause_s"]) <= PAUSE_TOL_S
                   and pause <= MAX_PAUSE_S)
        if abs(pause - c["pause_s"]) > PAUSE_TOL_S and not tail_ok:
            bad.append(f"the pause before {c['word']!r} measures {pause} s, not {c['pause_s']} s")
        out.append({"word": c["word"], "pause_measured_s": pause, "onset_s": round(on, 4),
                    **({"tail_cleaned_s": tail} if tail_ok and abs(pause - c["pause_s"]) > PAUSE_TOL_S else {})})
        done += c["added_s"]
    breaths._FEAT.pop(str(wav), None)
    if bad:
        raise SystemExit("pauses: the new clip fails its check: " + "; ".join(bad))
    return out


def _probe(mp3):
    s = json.loads(subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries", "stream=sample_rate,bit_rate",
                                   "-of", "json", str(mp3)], capture_output=True, text=True, check=True).stdout)
    s = s["streams"][0]
    return int(s["sample_rate"]), int(s["bit_rate"])


def apply(job, words_from, cache):
    """The build's hook: job (build's {n, sp, key, meta, tm}) -> the same job on the paused clip ({key, meta, tm}
    replaced, "paused" set to what lines.json records). The voiced clip stays in the cache as it was."""
    pauses = job["n"]["pauses"]
    base = job["key"]
    key = paused_key(base, pauses)
    cache = Path(cache)
    mp3, meta_p, side_p = cache / f"{key}.mp3", cache / f"{key}.json", timing.side_path(key, cache)
    if mp3.exists() and meta_p.exists():
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        pf = meta.get("paused_from") or {}
        # Fable's S2: tied to the voiced clip's bytes, not only its key: a clip voiced again under the same key
        # (build --force) makes a new paused clip
        ok = (pf.get("key") == base and pf.get("base_sha256") == sha256(cache / f"{base}.mp3")
              and pf.get("spec") == spec_of(pauses))
        if ok and words_from == "aligner":
            d = json.loads(side_p.read_text(encoding="utf-8")) if side_p.exists() else {}
            ok = d.get("fields") == timing.fields(key, job["sp"], cache) and job["n"]["text"] in (d.get("displays") or {})
        if ok:
            cuts = meta["paused_from"]["pauses"]
            words = shifted(job["tm"]["words"], cuts, "start", "end")
            job.update(key=key, meta=meta, tm={**job["tm"], "words": words, "length_s": meta["length_s"]},
                       paused=[{k: c[k] for k in ("word", "nth", "pause_s", "was_s", "added_s", "at_s")} for c in cuts])
            job["state"] += f", paused (cached {key})"
            return job
    src = cache / f"{base}.mp3"
    old = job["meta"]
    eng = old.get("words") or []
    same = [w["word"] for w in eng] == [w["word"] for w in job["tm"]["words"]]
    also = [eng] if eng and same and eng is not job["tm"]["words"] else []
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cuts = plan(src, job["tm"]["words"], pauses, tmp, also=also)
        sr, bitrate = _probe(src)
        y, _ = splice(clean.decode(src, sr), sr, cuts)
        encode(y, sr, bitrate, mp3, tmp)
        try:
            got = check(mp3, job["tm"]["words"], cuts, tmp)
        except SystemExit:
            mp3.unlink(missing_ok=True)
            raise
    from pipeline.narration.build import mp3_length
    for ws in also:                                            # Fable's S1: the engine's word list moved too
        new = shifted(ws, cuts, "start", "end")
        done = 0.0
        for c in cuts:
            done += c["added_s"]
            if abs(new[c["index"]]["start"] - ws[c["index"]]["start"] - done) > 2e-3:
                mp3.unlink(missing_ok=True)
                raise SystemExit(f"pauses: the engine's {c['word']!r} didn't move with the silence")
    bnd = []                                                   # the engine's [text, start, end] boundaries
    for t, a, z in old.get("boundaries") or []:
        d = sum(c["added_s"] for c in cuts if a >= c["at_s"] - 1e-9)
        bnd.append([t, round(a + d, 3), round(z + d, 3)])
    meta = {k: v for k, v in old.items() if k not in ("cut_from", "grafted_from")}
    meta.update({"key": key, "length_s": mp3_length(mp3), "boundaries": bnd,
                 "words": shifted(old.get("words") or [], cuts, "start", "end"),
                 "paused_from": {"key": base, "base_sha256": sha256(src), "spec": spec_of(pauses),
                                 "pauses": [{**c, **g} for c, g in zip(cuts, got)],
                                 # the voiced clip's own provenance, for the record only: the paused clip is its own
                                 # clip (pipeline.edit.avatar.cuts reads no cut_from on it), so no render of the
                                 # voiced or uncut clip is taken for it (its lips would run through the silence)
                                 **({"base_cut_from": old["cut_from"]} if old.get("cut_from") else {}),
                                 **({"base_grafted_from": old["grafted_from"]} if old.get("grafted_from") else {})}})
    meta_p.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    words = shifted(job["tm"]["words"], cuts, "start", "end")
    if words_from == "aligner":
        d = timing._read(base, cache)
        if not d:
            raise SystemExit(f"pauses: {timing.side_path(base, cache)} is missing: the voiced clip isn't aligned")
        side = {"key": key, "fields": timing.fields(key, job["sp"], cache),
                "spoken_words": shifted(d["spoken_words"], cuts, "start", "end"),
                "displays": {t: shifted(ws, cuts, "start", "end") for t, ws in (d.get("displays") or {}).items()},
                "paused_from": base}
        side["displays"][job["n"]["text"]] = words
        side_p.write_text(json.dumps(side, indent=1, ensure_ascii=False), encoding="utf-8")
    job.update(key=key, meta=meta, tm={**job["tm"], "words": words, "length_s": meta["length_s"]},
               paused=[{k: c[k] for k in ("word", "nth", "pause_s", "was_s", "added_s", "at_s")} for c in cuts])
    job["state"] += ", paused (" + ", ".join(f"{c['added_s']:+.2f} s before {c['word']!r}" for c in cuts) + ")"
    return job
