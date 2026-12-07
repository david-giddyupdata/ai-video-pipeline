"""R321, VIDEO_RULES S11: the video ends in silence. The last TAIL_MS of a file's sound before its last frame, RMS
per channel, the louder judged against LIMIT_DBFS.

    python -m pipeline.edit.tail <video or audio file> [--ms=100] [--limit=-50]      # exit 1 when it fails

The window ends where the picture does (the video stream's end; an audio-only file's own end); sound missing from it
counts as silence. Measured 2026-10-30, the last 100 ms: David's published Quick Series ep04
(QuickSeries/04-Knowledge_Bases04_YouTube.mp4, "it fades out to infinity") -74.5 dBFS; the PostgreSQL
final_remotion_r3, whose logo music was cut while still playing, -36.4; the logo outro since R321
(premiere.logo_outro version 2) digital silence. -50 sits between them with over 13 dB to spare either side, 36 dB
under R177's -14 LUFS programme.
"""
import argparse
import json
import subprocess
import sys

import numpy as np

from pipeline.config import tool

TAIL_MS = 100
LIMIT_DBFS = -50.0
PROFILE_S = 1.0          # the report's decay: RMS per TAIL_MS window over this last stretch
FLOOR_DBFS = -120.0      # digital silence reports as this (as final_remotion.loudness reports -inf)
SR = 48000


def _db(x):
    return round(max(FLOOR_DBFS, 20 * float(np.log10(x))) if x > 0 else FLOOR_DBFS, 1)


def _streams(path):
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries", "stream=codec_type,duration,channels",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return json.loads(out).get("streams", [])


def ends_in_silence(path, ms=TAIL_MS, limit_dbfs=LIMIT_DBFS, profile_s=PROFILE_S):
    """{"ok", "rms_dbfs" (the louder channel over the last ms), "rms_by_channel", "peak_dbfs", "limit_dbfs",
    "window_ms", "end_s", "profile_dbfs": [[seconds before the end, rms dBFS], ...] the louder channel per ms window
    over the last profile_s, oldest first}; the module's docstring."""
    st = _streams(path)
    vid = [float(s["duration"]) for s in st if s.get("codec_type") == "video" and s.get("duration")]
    aud = [s for s in st if s.get("codec_type") == "audio"]
    if not aud:
        return {"ok": True, "file": str(path), "no_sound": True, "rms_dbfs": FLOOR_DBFS, "limit_dbfs": limit_dbfs,
                "window_ms": ms}
    ch = int(aud[0].get("channels") or 2)
    end = vid[0] if vid else float(aud[0]["duration"])
    span = max(profile_s, ms / 1000)
    start = max(0.0, end - span)
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{start:.6f}", "-i", str(path), "-vn", "-map", "0:a:0",
                          "-t", f"{end - start:.6f}", "-ac", str(ch), "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, ch).astype(np.float64)
    n = round((end - start) * SR)
    x = np.vstack([x[:n], np.zeros((max(0, n - len(x)), ch))])      # sound that stops early is silence
    w = round(ms / 1000 * SR)
    rms = lambda seg: np.sqrt(np.mean(seg ** 2, axis=0)) if len(seg) else np.zeros(ch)
    last = rms(x[-w:])
    profile = [[round((len(x) - i) / SR, 2), _db(rms(x[i:i + w]).max())]
               for i in range(len(x) - w * (len(x) // w), len(x), w)]
    level = _db(last.max())
    return {"ok": level < limit_dbfs, "file": str(path), "end_s": round(end, 4), "window_ms": ms,
            "limit_dbfs": limit_dbfs, "rms_dbfs": level, "rms_by_channel": [_db(v) for v in last],
            "peak_dbfs": _db(np.abs(x[-w:]).max()), "profile_dbfs": profile}


def line(v):
    """One line on the check (the console, COMPARE.md)."""
    if v.get("no_sound"):
        return "the file has no sound"
    return (f"the last {v['window_ms']} ms at {v['rms_dbfs']} dBFS RMS (limit {v['limit_dbfs']}): "
            + ("it ends in silence" if v["ok"] else "the sound still plays at the last frame (R321)"))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file")
    ap.add_argument("--ms", type=int, default=TAIL_MS)
    ap.add_argument("--limit", type=float, default=LIMIT_DBFS)
    a = ap.parse_args(argv)
    res = ends_in_silence(a.file, a.ms, a.limit)
    print(json.dumps(res, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
