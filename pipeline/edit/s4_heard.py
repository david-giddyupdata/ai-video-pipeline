"""S4's heard silence (R25, R82, R473; loop build 4a, from Fable's two stops on 05-C r5): from one line's last word to
the next line's first, at or over the ceiling (house 2 s), is dead air. Measured twice:

- plan_findings(plan): on the plan's own word timing (plan.heard_silences), for the round's precheck. A step made
  silent leaves its gap in the next plan, so the precheck re-checks the silence it leaves before anything renders.
- check_mp4(mp4, events, plan, fps): on the final's own sound (the MP4 that ships), from the intro's first word to
  the outro's last. A short sound that isn't voice (a click, a power-up, a pop, a whoosh: the final's own sound
  events shorter than SFX_MAX_S) doesn't split a gap: 05-C r5 03:41.3's 2.45 s was split by the Path click, and
  01:39.4's power-ups sat in the last second of a 5.2 s gap. Where such a sound plays over a voice clip that is
  speaking (its own file's level, placed as the event plays it: a chapter card's whoosh on its line's first word),
  the sound stays: masking it there read 2.2 to 2.4 s at the passed videos' chapter cards. A long sound that isn't
  voice (a music bed) isn't masked: it counts as sound, so the measure errs towards no stop there.

The final's measure stops at the ceiling plus STOP_TOL_S and lists from the ceiling up: word timing and levels differ
by up to that much on the same gap (the planner's 1.95 s gaps measure 1.99 to 2.06 on 05-C r5's sound). Levels are
RMS in HOP_S windows of the sound mixed to mono at SR; a window over SOUND_DB is sound."""
import json
import subprocess
import wave
from pathlib import Path

import numpy as np

SR = 16000
HOP_S = 0.01
SOUND_DB = -50.0       # 05-C r5: voice -30 to -9 dBFS; a word's decay -50 to -30; clean silence under -70
SFX_MAX_S = 1.5        # a non-voice sound event this short is masked (the logo outro's music, 7 s, is not)
SFX_PAD_S = 0.05       # each masked event's span widened this much each side (the sound's decay, the frame rounding)
JOIN_S = 0.15          # a quiet stretch shorter than this inside sound doesn't end it (between words)
MIN_SOUND_S = 0.06     # a run of sound shorter than this (what's left of a click past its mask) doesn't count
CEILING_S = 2.0        # S4's house ceiling (pacing.max_silence_s); the plan's own value is used where it has one
STOP_TOL_S = 0.15      # the final's measure stops at ceiling + this; from the ceiling up to it, listed (see above)


def ceiling_of(plan):
    return float((((plan or {}).get("settings") or {}).get("pacing") or {}).get("max_silence_s", CEILING_S))


def tc(t):
    t = round(float(t), 1)
    return f"{int(t // 60):02d}:{t % 60:04.1f}"


# ------------------------------------------------------------------------------------------------ on the plan
def plan_findings(plan):
    """[(gap, last word's end, the line before's step, the next line's step, the next line's first words)]: every
    heard silence in the plan at or over its ceiling (body time)."""
    from pipeline.edit.plan import heard_silences
    narration = plan.get("narration") or []
    prev = {id(n2): n1 for n1, n2 in zip(narration, narration[1:])}
    out = []
    for gap, said, n2 in heard_silences(narration, ceiling_of(plan)):
        n1 = prev.get(id(n2)) or {}
        out.append((gap, said, n1.get("step"), n2.get("step"), " ".join((n2.get("display_text") or "").split()[:4])))
    return out


# ------------------------------------------------------------------------------------------------ on the sound
def levels(path, sr=SR, hop_s=HOP_S, ffmpeg=None):
    """dBFS of the file's sound mixed to mono, one value per hop_s (ffmpeg)."""
    if ffmpeg is None:
        from pipeline.config import tool
        ffmpeg = tool("ffmpeg")
    raw = subprocess.run([ffmpeg, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le",
                          "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    return _db(x, sr, hop_s)


def _db(x, sr, hop_s):
    hop = int(round(sr * hop_s))
    n = len(x) // hop
    r = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12)
    return 20 * np.log10(r)


_CLIP_DB = {}


def clip_db(path, hop_s=HOP_S):
    """A voice clip's own level, one value per hop_s (cached by path): a 16-bit PCM WAV read directly, else ffmpeg."""
    key = (str(path), hop_s)
    if key not in _CLIP_DB:
        try:
            with wave.open(str(path)) as w:
                sr, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
                raw = w.readframes(w.getnframes())
            if sw != 2:
                raise wave.Error("not 16-bit")
            x = np.frombuffer(raw, np.int16).astype(np.float64).reshape(-1, ch).mean(axis=1) / 32768.0
            _CLIP_DB[key] = _db(x, sr, hop_s)
        except (wave.Error, EOFError, ValueError):
            _CLIP_DB[key] = levels(path, hop_s=hop_s)
    return _CLIP_DB[key]


def voice_names(plan):
    """The names and file names a voice clip carries in the final's sound events: the plan's lines (line_id, step,
    its clip's file) and the avatar's own voice (named "avatar voice ...")."""
    names = set()
    for n in (plan or {}).get("narration") or []:
        for k in ("line_id", "step"):
            if n.get(k):
                names.add(n[k])
        if n.get("src"):
            names.add(Path(n["src"]).name)
    return names


def is_voice(ev, names):
    """A voice clip: the avatar's voice, a line of the plan, or any clip from a run's audio/ folder (where every
    voiced line lives, so a line the plan at hand doesn't list is never masked as a click)."""
    nm, f = ev.get("name") or "", Path(str(ev.get("file") or "").replace("\\", "/"))
    return nm.startswith("avatar voice") or nm in names or f.name in names or f.parent.name == "audio"


def sfx_spans(events, names, fps, sfx_max_s=SFX_MAX_S, pad_s=SFX_PAD_S):
    """The seconds each short non-voice sound event plays, padded: [(t0, t1)]."""
    out = []
    for ev in events or []:
        n_s = ev["n"] / fps
        if is_voice(ev, names) or n_s > sfx_max_s:
            continue
        t0 = ev["at"] / fps
        out.append((max(0.0, t0 - pad_s), t0 + n_s + pad_s))
    return sorted(out)


def voice_active(events, names, fps, length, hop_s=HOP_S, sound_db=SOUND_DB, read=None):
    """A bool per hop of the final: some voice clip is speaking there (its own file over sound_db, as the event
    places it: file time = in / fps + final time - at / fps). A clip that can't be read counts as speaking for its
    whole event (the safe side: no stop made by a mask)."""
    read = read or clip_db
    act = np.zeros(length, dtype=bool)
    for ev in events or []:
        if not is_voice(ev, names):
            continue
        a, n = int(round(ev["at"] / fps / hop_s)), int(round(ev["n"] / fps / hop_s))
        lo, hi = max(0, a), min(length, a + n)
        if hi <= lo:
            continue
        try:
            d = read(ev["file"])
        except Exception:                                  # noqa: BLE001
            act[lo:hi] = True
            continue
        i0 = int(round(ev.get("in", 0) / fps / hop_s)) + (lo - a)
        seg = np.asarray(d[max(0, i0):max(0, i0) + hi - lo]) > sound_db
        act[lo:lo + len(seg)] |= seg
    return act


def sound_runs(db, masks=(), hop_s=HOP_S, sound_db=SOUND_DB, join_s=JOIN_S, min_sound_s=MIN_SOUND_S, keep=None):
    """[(t0, t1)]: where the sound is over sound_db outside the masks (inside one only where `keep`, a bool per hop,
    holds: a voice speaking), quiet stretches under join_s joined, runs with under min_sound_s of sound dropped."""
    loud = np.asarray(db) > sound_db
    mask = np.zeros(len(loud), dtype=bool)
    for t0, t1 in masks:
        mask[max(0, int(t0 / hop_s)):max(0, int(np.ceil(t1 / hop_s)))] = True
    if keep is not None:
        k = np.zeros(len(loud), dtype=bool)
        k[:min(len(k), len(keep))] = np.asarray(keep, dtype=bool)[:len(k)]
        mask &= ~k
    loud &= ~mask
    idx = np.flatnonzero(loud)
    if not len(idx):
        return []
    runs, s, p, cnt = [], idx[0], idx[0], 1
    gap_n = int(round(join_s / hop_s))
    for i in idx[1:]:
        if i - p > gap_n:
            runs.append((s, p, cnt))
            s, cnt = i, 0
        p = i
        cnt += 1
    runs.append((s, p, cnt))
    least = int(round(min_sound_s / hop_s))
    return [(a * hop_s, (b + 1) * hop_s) for a, b, c in runs if c >= least]


def gaps(runs, ceiling):
    """[(gap, t0, t1)] between consecutive runs, at or over the ceiling."""
    return [(round(b0 - a1, 3), round(a1, 3), round(b0, 3)) for (a0, a1), (b0, b1) in zip(runs, runs[1:])
            if b0 - a1 >= ceiling - 1e-6]


def check_db(db, events, names, fps, ceiling=CEILING_S, hop_s=HOP_S, tol=STOP_TOL_S, read=None):
    """S4 on a final's levels (db, one per hop_s) with its sound events: {"ok", "gaps" (the stops), "listed" (at or
    over the ceiling, under ceiling + tol), "stops" (their words), "longest"}."""
    masks = sfx_spans(events, names, fps)
    keep = voice_active(events, names, fps, len(db), hop_s, read=read)
    runs = sound_runs(db, masks, hop_s=hop_s, keep=keep)
    over = gaps(runs, ceiling)
    row = lambda g, t0, t1: {"gap": float(g), "from": float(t0), "to": float(t1), "tc": tc(t0)}
    found = [x for x in over if x[0] >= ceiling + tol - 1e-6]
    listed = [x for x in over if x[0] < ceiling + tol - 1e-6]
    stops = [f"{tc(t0)} S4: {g:.2f} s of heard silence from {tc(t0)} to {tc(t1)} on the final's sound, over the "
             f"{ceiling:.1f} s ceiling (clicks and other short sounds don't split it); close it with narration or "
             "a shorter wait" for g, t0, t1 in found]
    return {"ok": not found, "ceiling": ceiling, "stop_at": round(ceiling + tol, 3), "sound_db": SOUND_DB,
            "masked_sounds": len(masks), "gaps": [row(*x) for x in found], "listed": [row(*x) for x in listed],
            "longest": float(max([b0 - a1 for (a0, a1), (b0, b1) in zip(runs, runs[1:])] or [0.0])),
            "stops": stops}


def check_mp4(mp4, events, plan, fps, ceiling=None, cache=None):
    """S4 on the final's own sound. events: the final's sound events (final_remotion's sound_events.json "final");
    plan: the body plan (its lines are voice, its pacing the ceiling). cache: an .npz of the levels, keyed to the
    MP4's size and modified time."""
    mp4 = Path(mp4)
    ceiling = ceiling_of(plan) if ceiling is None else ceiling
    key = np.array([mp4.stat().st_size, mp4.stat().st_mtime_ns], dtype=np.int64)
    db = None
    if cache is not None and Path(cache).exists():
        try:
            z = np.load(cache)
            if np.array_equal(z["key"], key):
                db = z["db"]
        except Exception:                                  # noqa: BLE001 (a bad cache is measured again)
            db = None
    if db is None:
        db = levels(mp4)
        if cache is not None:
            np.savez_compressed(cache, key=key, db=db)
    res = check_db(db, events, voice_names(plan), fps, ceiling)
    res["source"] = str(mp4)
    return res


def check_final_dir(out, mp4, plan, fps):
    """check_mp4 with the final folder's own sound_events.json (written by final_remotion.sound)."""
    out = Path(out)
    se = out / "sound_events.json"
    if not se.exists():
        return {"ok": True, "skipped": "no sound_events.json"}
    events = json.loads(se.read_text(encoding="utf-8")).get("final") or []
    return check_mp4(mp4, events, plan, fps, cache=out / "s4_levels.npz")
