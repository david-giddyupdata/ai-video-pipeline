"""R395: a HeyGen outro's closing sentences taken from another video's outro, voice and picture, nothing voiced or
rendered again (David, 2026-11-03: Redshift's and Athena's outros say "consider bringing me in ... the courses I teach and
the services I offer"; the later outros say "consider bringing David in ... David's courses and services").

    python -m pipeline.edit.graft_outro <avatar steps file> runs/<run_id> <donor avatar steps file> runs/<donor run_id>
        "<first words>" [--apply] [--allow-model]

--allow-model (R397, Section A only so far): lets the two clips differ in the voice model, and only there. A clip voiced
before R260 (multilingual v2) has no voice_settings, use_pvc_as_ivc, seed or tag in its key; a v4 clip has them, so with
the switch those four may be unset on one side (they come with the model), while engine, voice and output_format, and
any field both clips set, must still match. Every difference let through is printed and goes in the report
("model_differs") and in the grafted clip's "grafted_from". Without the switch nothing changes: any difference stops.
David's approval by ear of the joined span is the authority for using it (Section A: AUDIO_TEST_A_outro_grafted_v2_to_v4).

The outro line keeps its own words up to <first words> (the call to action's first sentence, "If you enjoyed this
video"); from there on it says the donor outro's words, as the donor's clip and render have them. Both lines must be
voiced on the same engine settings (voice, model, seed, tag: the key fields but the text's), and both outros registered
from the HeyGen web app (pipeline.edit.avatar webapp), so the person, look and framing are the same.

The joint sits in the pause before <first words> in both clips (measured as pipeline.narration.cut_span measures: a
10 ms window over cut_head's ONSET_DB, never a logged word end): LEAD_S before the next word's onset, silent QUIET_S
each side in both clips, and on a frame of both renders, so the voice and the picture cut at the same instant. The
donor's side moves by at most half a frame to land on its frame: the pause changes by that much. The donor's speech is
brought to the host's loudness (its LUFS against the host's, both over the line's voiced part in the uploads) when they
differ by more than GAIN_TOL_DB, and refused past GAIN_MAX_DB.

What it writes (with --apply; without, it only reports):
  * audio_cache/<new key>.mp3, .json and .aligned.json: the grafted clip under the key pipeline.narration.build gives
    the new text, the host's words and alignment to the joint and the donor's after it, shifted ("grafted_from" names
    both clips and the joint); a run-on ellipsis either clip was voiced with is kept, and its twin key written, as
    cut_span does; the steps file's outro text; lines.json, by the build run with the engine unable to reach ElevenLabs;
  * runs/<run>/avatar/graft_outro_rN/ (a new N each time): the upload (the host's to the joint, the donor's after it),
    the render (VP9 with alpha, the host's frames, a DISSOLVE_S cross-dissolve centred on the joint, the donor's frames),
    a copy of the host's render plan with the outro's line key and length the new ones, and an upload manifest naming
    them; then registers the render as the stage's outro (pipeline.edit.avatar.register_webapp: its own checks, the
    record replaced moving to renders_alpha_history).
The stage's own move to full frame before the call to action ("cta_move_s") runs over the joint in the house design,
so the dissolve happens while the avatar moves. Everything is made before anything is committed (the clip in a temp
folder, measured again after encoding; the render's folder), and on any failure, the registration's included, the steps
file, lines.json, the cache, avatar.json, graphics/ and the render's folder are put back as they were (Fable's M2).
A second graft of the same text (the same key, another clip) stops unless --again, once the first's render, upload and
transcode have been moved aside (Fable's M1); register_webapp also refuses a grafted upload whose joint isn't the
cache's. The donor needs room for R363's outro label: about 8.72 s from "subscribe" to "Visit" (GOTCHAS).
"""
import json
import shutil
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np

from pipeline.config import EXERCISES, ROOT, tool
from pipeline.edit import loudness as ldn
from pipeline.edit import sentences
from pipeline.narration import breaths, build, clean, engines, phonemes, timing
from pipeline.narration.cut_head import ONSET_DB
from pipeline.narration.cut_span import (CLICK_NEAR_S, MP3_SLACK_S, QUIET_S, XFADE_S, Sound, encode, ellipsis_stops,
                                         locate, pending, silent_engine, to_spoken, twin_files, twin_key, word_onset)
from pipeline.narration.respell import load_terms

LEAD_S = 0.25             # the joint, this long before the next word's onset (mid-pause: the stage's 0.4 s move to full
                          # frame ends 0.05 s before it, so a dissolve centred here runs inside the move)
LEAD_RANGE_S = 0.12       # ... or as near it as this either way, where both clips are silent and both renders on a frame
DISSOLVE_S = 0.32         # the picture's cross-dissolve, centred on the joint (8 frames at HeyGen's 25 fps)
GAIN_TOL_DB = 0.5         # the donor's speech brought to the host's loudness when they differ by more than this
GAIN_MAX_DB = 3.0         # ... and refused past this: a different recording chain, not a level
SAME_FIELDS = ("engine", "voice", "model", "output_format", "voice_settings", "use_pvc_as_ivc", "seed", "tag")
MODEL_FIELD = "model"     # --allow-model: the one field that may differ outright ...
MODEL_SETTINGS = ("voice_settings", "use_pvc_as_ivc", "seed", "tag")   # ... and these, only where one clip has none


def settings_check(kh, kd, allow_model=False):
    """The two clips' key fields (SAME_FIELDS of each) against each other: None when they're the same; with
    allow_model and only the model differing (and MODEL_SETTINGS set on one side only), what differs, as
    {field: [host, donor]}; any other difference stops."""
    if kh == kd:
        return None
    diff = {k: [kh.get(k), kd.get(k)] for k in SAME_FIELDS if kh.get(k) != kd.get(k)}
    let = allow_model and MODEL_FIELD in diff and all(
        k == MODEL_FIELD or (k in MODEL_SETTINGS and None in v) for k, v in diff.items())
    if not let:
        hint = " (--allow-model lets only the model, and the settings that come with it, differ)" \
            if MODEL_FIELD in diff and not allow_model else ""
        raise SystemExit(f"the two clips weren't voiced on the same settings: {kh} against {kd}{hint}")
    return diff
PEAK_MAX = 0.99           # the donor's speech, after its gain, under this (16-bit writing clips above 1.0)
FLOOR_MAX_DBFS = -70.0    # the two clips' levels at the joint: a step between them is refused when the louder is over
FLOOR_STEP_DB = 6.0       # ... this and they differ by more than this (a floor change, heard in the pause)


def side(steps_path, run_dir):
    """One outro: its steps file, line, clip, timed words and registered render."""
    doc = json.loads(Path(steps_path).read_text(encoding="utf-8"))
    ex = EXERCISES / doc["exercise"]
    lines = json.loads((ex / doc.get("lines_file", "lines.json")).read_text(encoding="utf-8"))
    voice = json.loads((ex / doc.get("voice_file", "voice.json")).read_text(encoding="utf-8"))
    step = next(s for s in doc["steps"] if s.get("graphics") == "recap")
    lid = step["narration"]["line_id"]
    old = lines[lid]
    if step["narration"]["text"] != old["text"] or step["narration"].get("spoken"):
        raise SystemExit(f"{steps_path}: the outro's text isn't lines.json's (or has its own spoken text): build first")
    meta = json.loads((build.CACHE / f"{old['key']}.json").read_text(encoding="utf-8"))
    if meta["key_fields"]["spoken_text"] != old["spoken"]:
        raise SystemExit(f"{steps_path}: the clip's spoken text isn't lines.json's: build first")
    wf = timing.source(voice)
    if (old.get("words_from") or "engine") != wf:
        raise SystemExit(f"{steps_path}: lines.json's outro was timed by {old.get('words_from')}, the voice file says {wf}")
    rec = json.loads((Path(run_dir) / "avatar" / "avatar.json").read_text(encoding="utf-8"))["renders_alpha"]["recap"]
    if rec.get("source") != "webapp" or rec.get("audio_key") != old["key"]:
        raise SystemExit(f"{run_dir}: the registered outro isn't a web-app render of the outro line as it is now")
    return {"steps": Path(steps_path), "doc": doc, "ex": ex, "lines": lines, "voice": voice, "step": step, "lid": lid,
            "old": old, "meta": meta, "wf": wf, "run": Path(run_dir).resolve(), "rec": rec,
            "words": timing.meta(old["key"], wf, old["text"], cache=build.CACHE)["words"],
            "render": (Path(run_dir) / "avatar" / rec["file"]).resolve(),
            "upload": (Path(run_dir) / "avatar" / rec["upload"]).resolve(), "vat": rec["voice_at_s"]}


def at_word(s, first):
    """The display position of first in the line and the index of the word starting there."""
    text = s["old"]["text"]
    if text.count(first) != 1:
        raise SystemExit(f"{first!r} is in {s['lid']} {text.count(first)} times, not once")
    p = text.find(first)
    i = next((k for k, w in enumerate(s["words"]) if w["char"][0] == p), None)
    if not p or i is None or i == 0:
        raise SystemExit(f"{first!r} doesn't start a word after {s['lid']}'s first")
    return p, i


def measure(s, i, tmp):
    """The pause before word i in the cleaned clip: (Sound, the last sound's end before it, its onset, the breaths in
    it as [t0, t1])."""
    wav = tmp / f"_{s['lid']}.wav"
    clean.clean(build.CACHE / f"{s['old']['key']}.mp3", wav)
    snd = Sound(clean.decode(wav), clean.SR)
    w = s["words"]
    q = breaths.beat_point(wav, w[i - 1]["start"], w[i]["start"])
    if q is None:
        raise SystemExit(f"{s['lid']}: no silence before {w[i]['word']!r}")
    off, (on, brs) = snd.last_end(q), word_onset(snd, q, breaths.detect(wav, w))
    breaths._FEAT.pop(str(wav), None)
    if off is None or on is None:
        raise SystemExit(f"{s['lid']}: no sound around the pause before {w[i]['word']!r}")
    return snd, off, on, [[b["t0"], b["t1"]] for b in brs]


def joint(h, d, sh, sd, off_h, on_h, off_d, on_d, fps):
    """(a_h, a_d): the joint in each clip, each on a frame of its render, silent each side in both."""
    best = None
    for k in range(int(np.ceil((h["vat"] + on_h - LEAD_S - LEAD_RANGE_S) * fps)),
                   int(np.floor((h["vat"] + on_h - LEAD_S + LEAD_RANGE_S) * fps)) + 1):
        a_h = k / fps - h["vat"]
        kd = round((d["vat"] + on_d - (on_h - a_h)) * fps)
        a_d = kd / fps - d["vat"]
        if not (off_h + QUIET_S <= a_h <= on_h - QUIET_S and off_d + QUIET_S <= a_d <= on_d - QUIET_S):
            continue
        if not (sh.quiet(a_h - QUIET_S, a_h + QUIET_S) and sd.quiet(a_d - QUIET_S, a_d + QUIET_S)):
            continue
        score = abs((on_h - a_h) - LEAD_S) + abs((on_d - a_d) - (on_h - a_h))
        if best is None or score < best[0]:
            best = (score, round(a_h, 4), round(a_d, 4), k, kd)
    if best is None:
        raise SystemExit(f"no joint silent in both clips and on a frame of both renders near {LEAD_S} s before the "
                         f"next word (host pause {off_h}-{on_h}, donor {off_d}-{on_d})")
    return best[1:]


def write_twin(key2, fields2, voiced, key, meta, aligned, cache):
    """cut_span.write_twin for a grafted clip: the clip and its meta under key2 (the text with its run-on ellipses),
    "grafted_from" marking it the twin; the aligned words placed in that text."""
    shutil.copyfile(cache / f"{key}.mp3", cache / f"{key2}.mp3")
    meta2 = {**meta, "key": key2, "key_fields": fields2, "grafted_from": {**meta["grafted_from"], "twin_of": key}}
    (cache / f"{key2}.json").write_text(json.dumps(meta2, indent=2, ensure_ascii=False), encoding="utf-8")
    if aligned is not None:
        pos = locate([w["word"] for w in aligned], voiced)
        if None in pos:
            raise SystemExit("an aligned word isn't in the spoken text with its ellipses")
        words = [dict(w, char=[q, q + len(w["word"])]) for w, q in zip(aligned, pos)]
        timing.side_path(key2, cache).write_text(json.dumps(
            {"key": key2, "fields": timing.fields(key2, voiced, cache), "spoken_words": words, "displays": {},
             "grafted_from": [meta["grafted_from"]["key"], meta["grafted_from"]["donor_key"]]}, indent=1,
            ensure_ascii=False), encoding="utf-8")


def graft(x, a, y, b, xfade):
    """x[:a] then y[b:], an equal-power crossfade of xfade samples centred on the joint."""
    hf = xfade // 2
    if a - hf < 0 or a + hf > len(x) or b - hf < 0 or b + hf > len(y):
        raise ValueError("the joint's crossfade runs off a clip")
    th = np.linspace(0, np.pi / 2, 2 * hf)
    mix = x[a - hf:a + hf] * np.cos(th) + y[b - hf:b + hf] * np.sin(th)
    return np.concatenate([x[:a - hf], mix, y[b + hf:]]).astype(np.float32)


def joint_check(mp3, tmp, a, want_pause, kept_end, words):
    """The grafted clip measured again, cleaned as the edit plays it (cut_span.joint_check's measures; Fable's L1): the
    pause across the joint is the one planned (to an MP3 granule), the joint is silent, no click is near it."""
    wav = tmp / "_graft_check.wav"
    clean.clean(mp3, wav)
    x = clean.decode(wav)
    snd = Sound(x, clean.SR)
    on, _ = word_onset(snd, a, breaths.detect(wav, words))
    breaths._FEAT.pop(str(wav), None)
    pause = round(on - kept_end, 4) if on is not None else None
    lv = snd.level(a, QUIET_S / 2)
    near = [c for c in clean.clicks(x) if abs(c[0] - a) <= CLICK_NEAR_S]
    bad = ([f"the pause across the joint is {pause} s, not {want_pause} s"]
           if pause is None or abs(pause - want_pause) > MP3_SLACK_S else []) \
        + ([f"the joint measures {lv} dBFS"] if lv > ONSET_DB else []) + ([f"a click near the joint: {near}"] if near else [])
    if bad:
        raise SystemExit("the grafted clip fails its check: " + "; ".join(bad))
    return {"pause_mp3_s": pause, "joint_dbfs": lv, "clicks_near_joint": near}


def lufs(samples, sr, tmp, name):
    p = tmp / f"_{name}.wav"
    clean.write_wav(p, samples, sr)
    return ldn.measure([p])[0]


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 5:
        print(__doc__)
        return 2
    apply = "--apply" in argv
    h, d = side(args[0], args[1]), side(args[2], args[3])
    first = args[4]
    kh = {k: h["meta"]["key_fields"].get(k) for k in SAME_FIELDS}
    kd = {k: d["meta"]["key_fields"].get(k) for k in SAME_FIELDS}
    model_differs = settings_check(kh, kd, "--allow-model" in argv)
    if model_differs:
        print(f"graft_outro: --allow-model: the clips differ in the voice model, let through: "
              f"{json.dumps(model_differs, ensure_ascii=False)} (R397: David's approval by ear is the authority)")
    if (h["rec"].get("engine"), h["rec"].get("look")) != (d["rec"].get("engine"), d["rec"].get("look")):
        raise SystemExit("the two outros weren't rendered on the same HeyGen engine and look")
    s_h, i_h = at_word(h, first)
    s_d, i_d = at_word(d, first)
    text_h, text_d = h["old"]["text"], d["old"]["text"]
    new_text = text_h[:s_h] + text_d[s_d:]
    if new_text == text_h:
        raise SystemExit("the donor's closing sentences are the host's already")
    dd = s_h - s_d                                      # the donor's display positions, moved into the new text

    # the spoken side: the build's text path on the new text, each side's run-on ellipses kept
    cache, doc = build.CACHE, h["doc"]
    engine = engines.make(h["voice"])
    own = doc.get("pronunciation_file", "pronunciation.json")
    terms = load_terms(doc["exercise"], engine.name, own)
    forms = phonemes.load(EXERCISES, doc["exercise"], engine.name, own)
    others, _ = pending(doc, h["voice"], engine, terms, forms, h["lines"], cache, skip=h["lid"])
    if others:
        raise SystemExit("other lines of the steps file aren't built: build first\n  "
                         + "\n  ".join(f"{k}: {why}" for k, why in others))
    sp_h, pc_h, _, _, _ = build.line_key(doc, h["voice"], engine, terms, forms, h["step"]["narration"])
    st_h = ellipsis_stops(sp_h, pc_h, h["old"]["spoken"])
    vo_h, vpc_h = build.with_ellipses(sp_h, pc_h, st_h)
    d_eng = engines.make(d["voice"])
    d_own = d["doc"].get("pronunciation_file", "pronunciation.json")
    d_terms = load_terms(d["doc"]["exercise"], d_eng.name, d_own)
    d_forms = phonemes.load(EXERCISES, d["doc"]["exercise"], d_eng.name, d_own)
    sp_d, pc_d, _, _, _ = build.line_key(d["doc"], d["voice"], d_eng, d_terms, d_forms, d["step"]["narration"])
    st_d = ellipsis_stops(sp_d, pc_d, d["old"]["spoken"])
    vo_d, vpc_d = build.with_ellipses(sp_d, pc_d, st_d)
    sp_n, pc_n, tighten_n, key, fields = build.line_key(doc, h["voice"], engine, terms, forms,
                                                        dict(h["step"]["narration"], text=new_text))
    st_n = [p for p in st_h if p < s_h] + [p + dd for p in st_d if p >= s_d]
    vo_n, vpc_n = build.with_ellipses(sp_n, pc_n, st_n)
    c_h, c_d = to_spoken(vpc_h, s_h), to_spoken(vpc_d, s_d)
    if vo_h[:c_h] + vo_d[c_d:] != vo_n:
        raise SystemExit(f"the new spoken text isn't the host's to the joint and the donor's after it: "
                         f"{vo_h[:c_h] + vo_d[c_d:]!r} against the build's {vo_n!r}")
    p_h, p_d = to_spoken(pc_h, s_h), to_spoken(pc_d, s_d)   # the same edges in the texts without ellipses
    if sp_h[:p_h] + sp_d[p_d:] != sp_n:
        raise SystemExit("the new spoken text (no ellipses) isn't the two sides joined")

    tmpd = Path(tempfile.mkdtemp(prefix="graft_outro_"))
    try:
        fps_h, fps_d = float(Fraction(str(h["rec"]["fps"]))), float(Fraction(str(d["rec"]["fps"])))
        if abs(fps_h - fps_d) > 1e-6:
            raise SystemExit(f"the renders run at {fps_h} and {fps_d} fps")
        snd_h, off_h, on_h, br_h = measure(h, i_h, tmpd)
        snd_d, off_d, on_d, br_d = measure(d, i_d, tmpd)
        a_h, a_d, k_h, k_d = joint(h, d, snd_h, snd_d, off_h, on_h, off_d, on_d, fps_h)
        shift = round(a_h - a_d, 5)                      # a donor time, in the new clip
        probe = lambda p: json.loads(subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries",
                                                     "stream=sample_rate,bit_rate", "-of", "json", str(p)],
                                                    capture_output=True, text=True, check=True).stdout)["streams"][0]
        ph, pdn = probe(cache / f"{h['old']['key']}.mp3"), probe(cache / f"{d['old']['key']}.mp3")
        sr, bitrate = int(ph["sample_rate"]), int(ph["bit_rate"])
        if int(pdn["sample_rate"]) != sr:
            raise SystemExit("the two clips' sample rates differ")
        x_h, x_d = clean.decode(cache / f"{h['old']['key']}.mp3", sr), clean.decode(cache / f"{d['old']['key']}.mp3", sr)

        # the uploads (what the final plays): the voiced parts' loudness, and the donor's gain to the host's
        ups = {}
        for nm, s in (("h", h), ("d", d)):
            u = clean.decode(s["upload"], 48000)
            ups[nm] = u
        T_h, T_d = k_h / fps_h, k_d / fps_h
        l_h = lufs(ups["h"][int(round(h["vat"] * 48000)):int(round(T_h * 48000))], 48000, tmpd, "uh")
        end_d = d["vat"] + d["old"]["length_s"]
        l_d = lufs(ups["d"][int(round(T_d * 48000)):int(round(end_d * 48000))], 48000, tmpd, "ud")
        gain_db = round(l_h - l_d, 2) if abs(l_h - l_d) > GAIN_TOL_DB else 0.0
        if abs(gain_db) > GAIN_MAX_DB:
            raise SystemExit(f"the donor's speech is {l_d} LUFS against the host's {l_h}: past {GAIN_MAX_DB} dB")
        g = 10 ** (gain_db / 20)
        peak = max(float(np.max(np.abs(ups["d"]))), float(np.max(np.abs(x_d)))) * g
        if peak > PEAK_MAX:                              # 16-bit writing would clip it (Fable's L4)
            raise SystemExit(f"the donor's speech at {gain_db:+} dB peaks at {peak:.3f}: it would clip")

        # the words: the host's to the joint, the donor's after it (display positions and times moved)
        def joined(hw, dw, cpos_h, cpos_d, cdelta, t0, t1):
            before = [dict(w) for w in hw if w["char"][1] <= cpos_h]
            after = [dict(w, char=[w["char"][0] + cdelta, w["char"][1] + cdelta],
                          **{t0: round(w[t0] + shift, 3), t1: round(w[t1] + shift, 3)})
                     for w in dw if w["char"][0] >= cpos_d]
            if after:
                for w in before:
                    w[t1] = min(w[t1], after[0][t0])     # a late logged end, cut back to the next word's start
            return before + after
        new_words = joined(h["words"], d["words"], s_h, s_d, dd, "start", "end")
        eng_words = joined(h["meta"]["words"], d["meta"]["words"], s_h, s_d, dd, "start", "end")
        if [(w["word"], w["char"]) for w in new_words] != [(w["word"], w["char"]) for w in eng_words]:
            raise SystemExit("the engine's display words and the aligner's aren't the same words")
        as_d = lambda b: {"t": b[0], "a": b[1], "z": b[2]}
        bh = [as_d(b) for b in h["meta"]["boundaries"]]
        bd = [as_d(b) for b in d["meta"]["boundaries"]]
        at_h, at_d = locate([b["t"] for b in bh], vo_h), locate([b["t"] for b in bd], vo_d)
        if None in at_h or None in at_d:
            raise SystemExit("an engine boundary isn't in its clip's spoken text")
        if any(p < c_h < p + len(b["t"]) for b, p in zip(bh, at_h)) or \
                any(p < c_d < p + len(b["t"]) for b, p in zip(bd, at_d)):
            raise SystemExit("an engine boundary straddles the joint")
        nb = ([[b["t"], b["a"], b["z"]] for b, p in zip(bh, at_h) if p + len(b["t"]) <= c_h]
              + [[b["t"], round(b["a"] + shift, 3), round(b["z"] + shift, 3)] for b, p in zip(bd, at_d) if p >= c_d])
        if build.display_words(new_text, vo_n, vpc_n, nb) != eng_words:
            raise SystemExit("the build's display words from the joined boundaries differ from the joined words")
        aligned_n = None
        if h["wf"] == "aligner":
            from pipeline.ml import align
            sw_h, sw_d = timing._read(h["old"]["key"], cache)["spoken_words"], timing._read(d["old"]["key"], cache)["spoken_words"]
            sw = ([dict(w) for w in sw_h if w["char"][1] <= p_h]
                  + [dict(w, start=round(w["start"] + shift, 3), end=round(w["end"] + shift, 3))
                     for w in sw_d if w["char"][0] >= p_d])
            pos = locate([w["word"] for w in sw], sp_n)
            if None in pos:
                raise SystemExit("an aligned word isn't in the new spoken text")
            aligned_n = [dict(w, char=[q, q + len(w["word"])]) for w, q in zip(sw, pos)]
            if build.display_words(new_text, sp_n, pc_n, align.as_boundaries(aligned_n)) != new_words:
                raise SystemExit("the build's display words from the joined alignment differ from the joined words")
        floor = timing.pause_min(h["voice"], h["wf"])
        short = [b for b in sentences.breaks(new_text, new_words) if b["pause_s"] < floor]
        if short:
            raise SystemExit(f"the build would voice the line again: sentence ends under its run-on floor {short}")
        key2, fields2 = twin_key(engine, forms, vo_n, vpc_n, tighten_n)
        twin = key2 != key

        n_len = round((len(x_h[:int(round(a_h * sr))]) + len(x_d) - int(round(a_d * sr))) / sr, 3)
        report = {"host": h["lid"], "donor": d["lid"], "old_key": h["old"]["key"], "donor_key": d["old"]["key"],
                  "new_key": key, "new_text": new_text, "host_pause_s": [off_h, on_h], "donor_pause_s": [off_d, on_d],
                  "joint_host_s": a_h, "joint_donor_s": a_d, "render_frames": [k_h, k_d],
                  "pause_s": round((a_h - off_h) + (on_d - a_d), 4), "was_pause_s": round(on_h - off_h, 4),
                  "donor_gain_db": gain_db, "lufs_host_donor": [l_h, l_d], "new_length_s": n_len,
                  "old_length_s": h["old"]["length_s"], "ellipsis_key": key2 if twin else None,
                  "breaths_in_pauses": {"host": br_h, "donor": br_d},
                  "joint_dbfs_host_donor": [snd_h.level(a_h, QUIET_S), snd_d.level(a_d, QUIET_S)]}
        if model_differs:                                # only with --allow-model (the default report is unchanged)
            report["model_differs"] = model_differs
        print(json.dumps(report, indent=1, ensure_ascii=False))
        lv_h, lv_d = report["joint_dbfs_host_donor"]
        if max(lv_h, lv_d) > FLOOR_MAX_DBFS and abs(lv_h - lv_d) > FLOOR_STEP_DB:   # Fable's L1: a step in the floor
            raise SystemExit(f"the two clips' floors at the joint differ by {abs(lv_h - lv_d):.1f} dB: it would be heard")
        if not apply:
            return 0

        # --- apply: everything made first (the clip in the temp folder, the render's folder), then the cache, the steps
        # file and lines.json, then the registration; any failure puts all of it back (Fable's M2) ---
        raw0 = h["steps"].read_text(encoding="utf-8")
        was = json.dumps(text_h, ensure_ascii=False)
        if raw0.count(was) != 1:
            raise SystemExit(f"the outro's text is in {h['steps']} {raw0.count(was)} times, not once")
        raw = raw0.replace(was, json.dumps(new_text, ensure_ascii=False))
        lines_path = h["ex"] / doc.get("lines_file", "lines.json")
        lines_raw = lines_path.read_text(encoding="utf-8")
        mp3 = cache / f"{key}.mp3"
        made = twin_files(key, cache) + (twin_files(key2, cache) if twin else [])
        if any(p.exists() for p in made if p.name.split(".", 1)[1] != "words.json"):
            raise SystemExit(f"{mp3} or its ellipsis key's files exist already: an earlier graft of this text is in "
                             "the cache (undo it first: GOTCHAS, 'Rebuilding a pruned run, and grafting an outro')")
        adir = h["run"] / "avatar"
        prior = [p.parent.parent.name for p in sorted(adir.glob("graft_outro_r*/upload/manifest.json"))
                 if (json.loads(p.read_text(encoding="utf-8")).get("grafted") or {}).get("new_key") == key]
        if prior and "--again" not in argv:            # Fable's M1: one key, two different clips
            raise SystemExit(f"{', '.join(prior)} grafted this text already: its render, upload and graphics/ .mov "
                             "are another clip under the same key. Move them aside, then run again with --again")
        n = 1
        while (adir / f"graft_outro_r{n}").exists():
            n += 1
        gdir = adir / f"graft_outro_r{n}"
        av_path, gr = adir / "avatar.json", h["run"] / "graphics"
        av_raw = av_path.read_text(encoding="utf-8")
        gr_before = set(gr.glob("*")) if gr.exists() else set()
        orig_make = engines.make
        webm, up_path = gdir / "outro_graft.webm", gdir / "upload" / "outro_upload.wav"
        try:
            (gdir / "upload").mkdir(parents=True)
            tmp_mp3 = tmpd / f"{key}.mp3"
            y = graft(x_h, int(round(a_h * sr)), x_d * g, int(round(a_d * sr)), int(round(XFADE_S * sr)))
            lag = encode(y, sr, bitrate, tmp_mp3, tmpd)
            length_s = build.mp3_length(tmp_mp3)
            checked = joint_check(tmp_mp3, tmpd, a_h, report["pause_s"], off_h, new_words)
            up = graft(ups["h"], int(round(T_h * 48000)), ups["d"] * g, int(round(T_d * 48000)),
                       int(round(XFADE_S * 48000)))
            expected = int(round(T_h * 48000)) + len(ups["d"]) - int(round(T_d * 48000))
            if abs(len(up) - expected) > 25:
                raise SystemExit(f"the grafted upload is {len(up)} samples, not the {expected} its parts add up to")
            clean.write_wav(up_path, up, 48000)
            half = DISSOLVE_S / 2
            vf = (f"[0:v]trim=end={T_h + half:.4f},setpts=PTS-STARTPTS,format=yuva420p[a];"
                  f"[1:v]trim=start={T_d - half:.4f},setpts=PTS-STARTPTS,format=yuva420p[b];"
                  f"[a][b]xfade=transition=fade:duration={DISSOLVE_S}:offset={T_h - half:.4f},format=yuva420p[v]")
            subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-c:v", "libvpx-vp9", "-i", str(h["render"]),
                            "-c:v", "libvpx-vp9", "-i", str(d["render"]), "-filter_complex", vf, "-map", "[v]", "-an",
                            "-c:v", "libvpx-vp9", "-pix_fmt", "yuva420p", "-crf", "16", "-b:v", "0", "-auto-alt-ref",
                            "0", "-row-mt", "1", "-deadline", "good", "-cpu-used", "2", "-r", str(fps_h), str(webm)],
                           check=True)
            plan_src = Path(h["rec"]["plan"])
            rplan = json.loads(plan_src.read_text(encoding="utf-8"))
            line_part = next(q for q in rplan["outro"]["parts"] if q.get("line_id") == h["lid"])
            line_part.update(key=key, s=round(length_s, 3))
            rplan["outro"]["length_s"] = round(len(up) / 48000, 3)
            rplan["outro"]["grafted"] = {"from": str(plan_src), "donor_render": str(d["render"]), **report}
            plan_path = gdir / "avatar_plan.json"
            plan_path.write_text(json.dumps(rplan, indent=1), encoding="utf-8")
            man_src = json.loads((h["upload"].parent / "manifest.json").read_text(encoding="utf-8"))
            b0 = next(b for b in man_src["built"] if b["id"] == "outro")
            built = dict(b0, file=str(up_path.relative_to(ROOT)), samples=len(up), expected_samples=expected,
                         length_s=round(len(up) / 48000, 4), bytes=up_path.stat().st_size, voice_s=round(length_s, 3))
            (gdir / "upload" / "manifest.json").write_text(json.dumps(
                {"plan": str(plan_path), "handle_audio": man_src.get("handle_audio"), "built": [built],
                 "grafted": report}, indent=1), encoding="utf-8")

            shutil.copyfile(tmp_mp3, mp3)
            new_meta = {"key": key, "key_fields": fields, "context": h["meta"].get("context"), "display_text": new_text,
                        "length_s": length_s, "boundaries": nb, "words": eng_words,
                        "grafted_from": {"key": h["old"]["key"], "donor_key": d["old"]["key"],
                                         "donor_line": d["lid"], "cut_at_s": a_h, "donor_from_s": a_d,
                                         "shift_s": shift, "donor_gain_db": gain_db, "first_words": first,
                                         "why": "R395: the donor outro's closing sentences, nothing voiced again",
                                         "render": gdir.name, **checked, "decoded_lag_samples": lag,
                                         **({"model_differs": model_differs} if model_differs else {})}}
            (cache / f"{key}.json").write_text(json.dumps(new_meta, indent=2, ensure_ascii=False), encoding="utf-8")
            if aligned_n is not None:
                timing.side_path(key, cache).write_text(json.dumps(
                    {"key": key, "fields": timing.fields(key, sp_n, cache), "spoken_words": aligned_n,
                     "displays": {}, "grafted_from": [h["old"]["key"], d["old"]["key"]]}, indent=1,
                    ensure_ascii=False), encoding="utf-8")
            if twin:
                write_twin(key2, fields2, vo_n, key, new_meta, aligned_n, cache)
            h["steps"].write_text(raw, encoding="utf-8")
            engines.make = silent_engine(orig_make)
            try:
                out = build.build(str(h["steps"]))
                if out[h["lid"]]["key"] != key:
                    raise SystemExit(f"lines.json's {h['lid']} has key {out[h['lid']]['key']}, not {key}")
                doc_n = json.loads(raw)
                left, n_lines = pending(doc_n, h["voice"], engine, terms, forms, out, cache)
                if left:
                    raise SystemExit(f"lines the build left unbuilt: {left}")
            finally:
                engines.make = orig_make
            print(f"0 of {n_lines} lines would be voiced; {h['lid']}: {h['old']['key']} -> {key}, "
                  f"{length_s:.3f} s (was {h['old']['length_s']:.3f} s)")
            from pipeline.edit import avatar
            avatar.register_webapp(str(h["steps"]), str(h["run"]), "recap", str(webm), str(up_path),
                                   h["rec"]["engine"], notes=f"R395: grafted from {d['lid']}'s outro ({d['render']}) "
                                                             f"at {first!r}; {gdir.name}")
        except BaseException:
            h["steps"].write_text(raw0, encoding="utf-8")
            lines_path.write_text(lines_raw, encoding="utf-8")
            for p in made:
                p.unlink(missing_ok=True)
            av_path.write_text(av_raw, encoding="utf-8")
            for p in (set(gr.glob("*")) if gr.exists() else set()) - gr_before:
                p.unlink(missing_ok=True)
            shutil.rmtree(gdir, ignore_errors=True)
            print("graft_outro: failed; the steps file, lines.json, the cache, avatar.json, graphics/ and the render's "
                  "folder are as they were")
            raise
        print(json.dumps({"graft": str(gdir), "render": str(webm), "upload": str(up_path)}, indent=1))
        return 0
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main(sys.argv[1:]))
