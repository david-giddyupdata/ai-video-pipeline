"""S12's tail check (R415; David 2026-11-07 on Tableau Bullet's 03:17, "taxi out" loses its "t"): a voiced clip that
the engine returned already cut off at its own end. S12's plan check (pipeline.edit.checks.check_voice_cut) compares
the plan with the clip's length, so it can't see a clip that is cut in itself; this reads the clip's last 300 ms in
5 ms windows aligned to its last sample (no listening). Levels are against the clip's own speech (the 90th percentile
of its 20 ms windows), so a loudness-matched copy (the run's .ld WAV) measures as its cache MP3 does.

A gap is GAP_RUN windows or more in a row under the speech less GAP_BELOW_DB. The verdicts:
  - "cut_word" (a finding): the last gap is a stop's closure (at most CLOSURE_MAX_S long, speech before it), it ends
    inside the file's last RETURN_WITHIN_S, a sound comes back after it (its peak within AUDIBLE_DB of the speech) and
    the file's last END_S is still within STILL_DB of that peak: the release of the line's last consonant is stopped,
    not finished. Bullet's clip: speech -20.6 dB, the "t"'s closure at -59 to -68 dB for 50 ms, its burst -39 dB for
    the last 40 ms, the file's end -47 dB.
  - "runs_on" (a finding): no gap in the last LOOK_S, or a closure-length gap with over RETURN_WITHIN_S of sound after
    it, and the file's end within RUN_ON_DB of the speech: the voice is still speaking when the file stops.
  - "cut_breath" (listed, not a finding): the gap is the clip's own trailing silence (longer than CLOSURE_MAX_S; v4 pads
    most clips with 100 to 500 ms at about -86 dB), and a new sound starts in it (within AUDIBLE_DB of the speech) and
    the file stops on it: the line's words are whole, but a sound after them is cut off: a third of the cache's (32 of
    96) a voiced onset (the next line's first sound, from request stitching), the rest noise (an inhale). The played
    WAV's clean.stray_burst silences most (71 of 96); proposal B (2026-11-09) found a trailing [short pause] can end
    the same way.
  - "ok": the clip ends in a gap, or its last sound has died away by more than STILL_DB.

Calibrated 2026-11-09 (research/reviews/tj1_david_20261107b/batch/checks/PROGRESS.md) on the 1,509 ElevenLabs
clips in audio_cache and the nine Tableau videos of that day: 03-C's "taxi out" is found, with two others like it.
A clip found cut is voiced again with another seed (the fixed seed repeats the cut); during the batch of 2026-11-09
the build only reports (REPORT_ONLY), as David asked (nothing re-voiced automatically).

Known limit (Fable's R108 review, 2026-11-09): calibrated on unvoiced stops ("t"), whose closure falls 38 to 47 dB
under the speech. A voiced stop ("d", "b", "g") keeps a murmur 20 to 30 dB under it, so no gap is found and a cut
"d" reads "ok"; a closure over CLOSURE_MAX_S reads "cut_breath" (listed). A clean tail report is weaker than it reads
for lines ending on a voiced stop; R536's trailing tag prevents the cut on new lines instead.

    python -m pipeline.narration.tailcut <clip.mp3|wav> [...]      # each clip's verdict and its last 80 ms
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

WIN_S = 0.005            # the end's windows (5 ms, aligned to the file's last sample)
LOOK_S = 0.30            # how much of the end is read
SPEECH_WIN_S = 0.02      # the clip's speech level: the 90th percentile of its 20 ms windows
GAP_BELOW_DB = 38.0      # a gap: windows under the speech less this (Bullet's closure 38 to 47 dB under) ...
GAP_RUN = 3              # ... at least this many in a row (15 ms)
CLOSURE_MAX_S = 0.10     # a gap this long or shorter, with speech before it, is a stop's closure (Bullet's 50 ms,
                         # 02-C's "highlighted" 60, 02-D's "yet" 55); longer is the clip's trailing silence (350+)
RETURN_WITHIN_S = 0.10   # cut_word: the closure ends inside the file's last 100 ms
AUDIBLE_DB = 30.0        # the sound after the gap peaks within this of the speech (Bullet's "t": 18.5 dB under)
END_S = 0.015            # the file's end: its last 15 ms
STILL_DB = 10.0          # the end within this of the returning sound's peak: stopped, not died away (Bullet's 7.7 dB;
                         # released "d"s that decayed measured 12 to 16 dB under their peak)
RUN_ON_DB = 15.0         # runs_on: the end within this of the speech
FINDINGS = ("cut_word", "runs_on")   # the verdicts S12 reports as a cut line; cut_breath is listed beside them
REPORT_ONLY = True       # the batch of 2026-11-09: the build reports a cut clip and voices nothing again (BATCH_PLAN)
RETRIES = 2              # outside REPORT_ONLY: a cut clip is voiced again with up to this many other seeds


def retry_seeds(seed):
    """The seeds a cut clip is voiced again with, in order: the next ones after the voice's own (deterministic, so a
    later build finds the retry in the cache and pays nothing again)."""
    return [(int(seed) + i) % 4294967296 for i in range(1, RETRIES + 1)]


def _db(a):
    return float(20 * np.log10(max(float(np.sqrt(np.mean(a ** 2))), 1e-9))) if len(a) else -180.0


def samples(path, sr=44100):
    """A clip's samples (mono float) and rate, any format ffmpeg reads; a PCM WAV without ffmpeg."""
    p = Path(path)
    if p.suffix.lower() == ".wav":
        import wave
        try:
            with wave.open(str(p)) as w:
                n, ch, sw, rate = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
                raw = w.readframes(n)
            dt = {1: np.uint8, 2: np.int16, 4: np.int32}[sw]
            x = np.frombuffer(raw, dtype=dt).astype(np.float64)
            x = (x - 128.0) / 128.0 if sw == 1 else x / float(np.iinfo(dt).max)
            return x.reshape(-1, ch).mean(axis=1), rate
        except (wave.Error, KeyError):                # a float or extensible WAV: ffmpeg reads it
            pass
    from pipeline.config import tool
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(p), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64), sr


def measure(x, sr):
    """The clip's end: {"verdict", "speech_db", "end_db", "env" (the last LOOK_S in WIN_S windows, oldest first), and
    for a gap "gap_ms" (its length), "after_ms" (the sound after it), "gap_db", "peak_db"}."""
    k, k20, n = max(1, int(round(sr * WIN_S))), max(1, int(round(sr * SPEECH_WIN_S))), len(x)
    if n < 10 * k20:
        return {"verdict": "ok", "why": "too short to measure"}
    w20 = [_db(x[i:i + k20]) for i in range(0, n - k20 + 1, k20)]
    speech = float(np.percentile(w20, 90))
    m = min(int(round(LOOK_S / WIN_S)), n // k)
    env = [_db(x[max(0, n - (j + 1) * k):n - j * k]) for j in range(m)][::-1]
    end = _db(x[-max(1, int(round(sr * END_S))):])
    out = {"verdict": "ok", "speech_db": round(speech, 1), "end_db": round(end, 1), "env": [round(v, 1) for v in env]}
    thr, last = speech - GAP_BELOW_DB, len(env) - 1
    gap_end = gap_len = None
    i = last
    while i >= 0:                                     # the latest run of GAP_RUN or more windows under thr
        if env[i] < thr:
            j = i
            while j >= 0 and env[j] < thr:
                j -= 1
            if i - j >= GAP_RUN:
                gap_end, gap_len = i, i - j
                break
            i = j
        else:
            i -= 1
    if gap_end is None:                               # no gap in the whole look: speech into the end?
        if end >= speech - RUN_ON_DB:
            out["verdict"] = "runs_on"
        return out
    if gap_end == last:                               # the file ends in a gap
        return out
    after = env[gap_end + 1:]
    peak = max(after)
    whole = gap_end - gap_len < 0                     # the gap runs past the look's start: silence, not a closure
    out.update(gap_ms=round(gap_len * WIN_S * 1000), after_ms=round(len(after) * WIN_S * 1000),
               gap_db=round(float(np.mean(env[gap_end - gap_len + 1:gap_end + 1])), 1), peak_db=round(peak, 1))
    if peak < speech - AUDIBLE_DB or end < peak - STILL_DB:
        return out                                    # nothing audible came back, or it died away
    closure = not whole and gap_len * WIN_S <= CLOSURE_MAX_S + 1e-9
    if closure and len(after) * WIN_S <= RETURN_WITHIN_S + 1e-9:
        out["verdict"] = "cut_word"
    elif closure:
        out["verdict"] = "runs_on" if end >= speech - RUN_ON_DB else "ok"
    else:
        out["verdict"] = "cut_breath"
    return out


def check(path):
    """measure() of a clip file."""
    x, sr = samples(path)
    return measure(x, sr)


def describe(r):
    """One line for a verdict."""
    v = r["verdict"]
    if v == "cut_word":
        return (f"its last word is cut: after a {r['gap_ms']} ms closure ({r['gap_db']:.0f} dB) its release comes back "
                f"({r['peak_db']:.0f} dB, the speech {r['speech_db']:.0f}) and the file stops on it {r['after_ms']} ms "
                f"later ({r['end_db']:.0f} dB in its last {END_S * 1000:.0f} ms)")
    if v == "runs_on":
        return (f"its last word is cut: the voice is still at {r['end_db']:.0f} dB (the speech {r['speech_db']:.0f}) "
                f"in the file's last {END_S * 1000:.0f} ms")
    if v == "cut_breath":
        return (f"a sound starts {r['gap_ms']}+ ms into its trailing silence ({r['peak_db']:.0f} dB, the speech "
                f"{r['speech_db']:.0f}) and the file stops on it {r['after_ms']} ms later: an onset or an inhale cut off "
                "(the words are whole; clean.stray_burst silences most in the played WAV)")
    return "ends cleanly"


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    for a in sys.argv[1:]:
        r = check(a)
        print(f"{Path(a).name}: {r['verdict']}  {describe(r)}")
        print("   last 80 ms:", " ".join(f"{v:.0f}" for v in r.get("env", [])[-16:]))
