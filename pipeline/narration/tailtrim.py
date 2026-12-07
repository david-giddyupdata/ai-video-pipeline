"""R536: the silence a tail tag leaves, trimmed. A clip voiced with a trailing `[short pause]` (engines.ElevenLabs'
tail_tag) ends its last word whole, then holds a pause (proposal B, 2026-11-09: 0.29 to 0.57 s; 03-C's "taxi out" then
a voiced onset 0.57 s in, cut off by the file's end). The plan times a line by its clip's length (clean.py never changes
it), so the pause is capped at KEEP_S, about the untagged clips' own median (120 Eleven v4 clips in audio_cache: 0.26 s;
p75 0.43), and anything after it (an onset, an inhale) goes with the cut.

The pause is found on the audio, not from the engine's times: v4's alignment stretches the last word's end to the file's
end (1,188 clips: the engine's last end 0 to 0.08 s past the file), and the tagged "out" sounded 0.13 s past its end
time. From the last word's start (the engine's start times hold), the first run of SILENCE_MIN_S under the clip's speech
level less tailcut.GAP_BELOW_DB is the pause (a stop's closure inside the word is at most tailcut.CLOSURE_MAX_S, under
SILENCE_MIN_S). The MP3 is cut by stream copy (`-c copy`, no re-encode), so the clip's start and its word times are
the engine's to the sample; the cut lands on the next frame boundary (26 ms at 44.1 kHz) at or after the cut point, in
the silence. The clip as returned is kept beside the cache (RAW_DIR, paid for).

    python -m pipeline.narration.tailtrim <clip.mp3> <last word start s>     # where it would cut; writes nothing
"""
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

from pipeline.narration import tailcut

KEEP_S = 0.30            # the pause kept after the last word (untagged v4 clips: median 0.26 s, p75 0.43)
SILENCE_MIN_S = 0.15     # the pause: at least this long under the threshold (a closure is at most 0.10 s)
STRAY_MAX_S = 0.15       # ... with at most this much sound after it (a stray onset or inhale, clean.BURST_MAX_S);
                         # more is the word going on (a pause inside the last token: a number or term read in parts)
MIN_CUT_S = 0.05         # trim only when it removes at least this much (less isn't worth a new file)
RAW_DIR = "tail_raw"     # under the cache: each trimmed clip as the engine returned it, <key>.mp3


def pause_start(x, sr, from_s):
    """The start (s) of the first run of SILENCE_MIN_S or longer under the clip's speech less GAP_BELOW_DB, at or after
    from_s, with no more than STRAY_MAX_S of sound after it to the file's end; None when there is none (the clip runs
    to its end: a cut or run-on line, S12's to report). Without the second condition a pause inside the last token
    was taken for its end, and a cut past KEEP_S dropped the token's second part unheard (Fable's R108 review)."""
    k, k20, n = max(1, int(round(sr * tailcut.WIN_S))), max(1, int(round(sr * tailcut.SPEECH_WIN_S))), len(x)
    if n < 10 * k20:
        return None
    speech = float(np.percentile([tailcut._db(x[i:i + k20]) for i in range(0, n - k20 + 1, k20)], 90))
    thr, need = speech - tailcut.GAP_BELOW_DB, int(round(SILENCE_MIN_S / tailcut.WIN_S))
    i0 = max(0, int(from_s * sr) // k * k)
    quiet = [tailcut._db(x[i:i + k]) < thr for i in range(i0, n - k + 1, k)]
    loud_after = np.cumsum([not q for q in quiet][::-1])[::-1]          # windows of sound from j to the end
    run = 0
    for j, q in enumerate(quiet):
        run = run + 1 if q else 0
        if run >= need and loud_after[j] * k / sr <= STRAY_MAX_S + 1e-9:
            return round((i0 + (j + 1 - run) * k) / sr, 4)
    return None


def plan(x, sr, last_word_start_s):
    """{"pause_s": where the pause starts or None, "cut_s": the cut point or None (no trim), "length_s"}."""
    length = len(x) / sr
    p = pause_start(x, sr, last_word_start_s)
    cut = None if p is None or p + KEEP_S > length - MIN_CUT_S else round(p + KEEP_S, 4)
    return {"pause_s": p, "cut_s": cut, "length_s": round(length, 4)}


def trim(mp3, last_word_start_s, raw_dir=None):
    """Trims mp3 in place (plan()'s cut, by stream copy), the original kept as raw_dir/<name>. Returns plan()'s dict
    plus "trimmed" (bool) and "raw" (the kept original's path, when trimmed)."""
    from pipeline.config import tool
    mp3 = Path(mp3)
    x, sr = tailcut.samples(mp3)
    out = plan(x, sr, last_word_start_s)
    out["trimmed"] = False
    if out["cut_s"] is None:
        return out
    raw = Path(raw_dir or mp3.parent / RAW_DIR) / mp3.name
    raw.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(mp3, raw)
    tmp = mp3.with_name(mp3.stem + ".trim.mp3")
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(raw), "-t", f"{out['cut_s']:.4f}", "-c", "copy",
                    "-map_metadata", "-1", str(tmp)], check=True)
    tmp.replace(mp3)
    out.update(trimmed=True, raw=str(raw))
    return out


if __name__ == "__main__":
    xs, s = tailcut.samples(sys.argv[1])
    print(plan(xs, s, float(sys.argv[2])))
