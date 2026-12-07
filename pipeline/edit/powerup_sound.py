"""R555, VIDEO_RULES G40: the power-up sound on each growth of the editor's text, made in code as click_sound.py makes
the click (no sample library, nothing to license, nothing binary in git).

One short, soft, rising tone: a sine with a little second and third harmonic, gliding up an octave (C5 to C6) in
0.2 s, a soft attack, swelling slightly as it rises, then a quick decay; 0.3 s long (whole frames at 25, 30 and 60
fps), its loudest sample at the settings' peak, -30 dBFS: 6 dB under the click's peak (R137), because a 0.3 s tone carries
far more energy than a 0.2 s click (at the click's peak it measured 18 dB louder in 05-A's mix, about 6 dB under the
voice; at -30 it sits about 11 dB under the voice, 2026-11-11). Most of its energy is in its
first 0.2 s, so a press that follows fast may cut its tail (premiere.py trims it there) without an audible edge.
The same settings always make the same file; its name carries their hash, so a changed level never overwrites a file
an open project holds (GOTCHAS, Premiere round trip).

Where it plays (plan.py): at every step whose action is the zoom keys (Ctrl or Command with plus, = or NumpadAdd), or
any step marked "grows": true ("grows": false leaves one out), at the edit time of the key press. Settings key
`powerup_sound` (enabled by default; "enabled": false turns it off for a video), its keys as DEFAULTS below.

    python -m pipeline.edit.powerup_sound <out.wav> [--peak=-24]   # listen to it on its own
"""
import hashlib
import io
import json
import re
import sys
import wave
from pathlib import Path

import numpy as np

SR = 48000
DEFAULTS = {"peak_dbfs": -30.0, "f0_hz": 523.25, "f1_hz": 1046.5, "glide_s": 0.2, "length_s": 0.3,
            "attack_s": 0.012, "decay_s": 0.045, "swell": 0.3, "harm2": 0.22, "harm3": 0.08}
ZOOM_KEYS = re.compile(r"(?i)^(control|ctrl|meta|command|cmd)\+(numpadadd|equal|plus|add|=|\+)$")


def settings(cfg):
    """The defaults with the exercise's values over them, as floats (so -24 and -24.0 name one file)."""
    s = {**DEFAULTS, **{k: v for k, v in (cfg or {}).items() if k in DEFAULTS}}
    return {k: float(v) for k, v in s.items()}


def name(cfg):
    s = settings(cfg)
    return "powerup_" + hashlib.sha1(json.dumps(s, sort_keys=True).encode()).hexdigest()[:8] + ".wav"


def synth(cfg=None):
    s = settings(cfg)
    n = int(round(s["length_s"] * SR))
    t = np.arange(n) / SR
    g = s["glide_s"]
    ratio = s["f1_hz"] / s["f0_hz"]
    f = np.where(t < g, s["f0_hz"] * ratio ** (np.minimum(t, g) / g), s["f1_hz"])   # the rise, then the top note
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + s["harm2"] * np.sin(2 * ph) + s["harm3"] * np.sin(3 * ph)
    a = max(1, int(s["attack_s"] * SR))
    env = np.ones(n)
    env[:a] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a))                         # a soft start: no edge
    env *= np.where(t < g, 1 - s["swell"] + s["swell"] * np.minimum(t, g) / g, 1.0)  # it swells as it rises
    env *= np.where(t < g, 1.0, np.exp(-(t - g) / s["decay_s"]))                     # then dies away quickly
    fade = int(0.012 * SR)
    env[-fade:] *= np.linspace(1, 0, fade)
    x = tone * env
    return x * 10 ** (s["peak_dbfs"] / 20.0) / np.abs(x).max()


def write(path, cfg=None):
    """The sound as 16-bit mono 48 kHz WAV at path (made once; an existing file is left as it is)."""
    path = Path(path)
    if path.exists():
        return path
    x = synth(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()                                    # built in memory, written in one call: plan-try's Redirect
    with wave.open(buf, "wb") as w:                       # (tools/video_round.py) sends write_bytes to its scratch
        w.setnchannels(1)                                 # folder, where a temp file's rename slipped past it
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    path.write_bytes(buf.getvalue())
    return path


def peak_dbfs(path):
    with wave.open(str(path), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float) / 32768.0
    return 20 * np.log10(np.abs(x).max())


def grows(step):
    """Whether a step enlarges the editor's text: its own "grows" when set, else its action is the zoom keys."""
    if "grows" in step:
        return bool(step["grows"])
    act = step.get("action") or {}
    return act.get("type") == "key" and bool(ZOOM_KEYS.match(str(act.get("key") or "").replace(" ", "")))


def growths(steps, beats, to_edit, end):
    """[{step, t}]: the edit time of each growing step's key press (its logged act), in time order; a press the edit
    doesn't show is left out. beats: the run log's per-step times (plan.beats), to_edit: source -> edit seconds."""
    out = []
    for st in steps:
        if not grows(st):
            continue
        b = beats.get(st["id"]) or {}
        src = b.get("act", b.get("start"))
        t = to_edit(src) if src is not None else None
        if t is not None and 0 <= t < end:
            out.append({"step": st["id"], "t": round(t, 4)})
    return sorted(out, key=lambda e: e["t"])


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    cfg = {"peak_dbfs": float(opts["peak"])} if "peak" in opts else None
    p = Path(args[0]) if args else Path(name(cfg))
    if p.exists():
        p.unlink()
    write(p, cfg)
    print(f"{p}: {settings(cfg)['length_s'] * 1000:.0f} ms, peak {peak_dbfs(p):.1f} dBFS")
