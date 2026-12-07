"""R320: words cut out of a voiced line after its first word (a sentence from its middle, or its end), nothing voiced
again.

    python -m pipeline.narration.cut_span <steps file> <line_id or step id> "<words to remove>" [--apply]

pipeline.narration.cut_head (R234) shortens a line at its start; this removes a span after the line's first word,
from the middle ("... by month. It's the extra-credit exercise in our section on data sources. Your data ..." ->
"... by month. Your data ...") or from the end ("and type Postgres. It's short for PostgreSQL." -> "and type
Postgres."). The words are the display text's, as the steps file has them; the spoken text (respellings, label pauses,
a run-on's ellipsis) follows by the build's own text path. A span at the line's start is cut_head's.

Where the clip is cut, all measured in the audio, never at a logged word end (ElevenLabs logs ends late, GOTCHAS), on
the cleaned clip as every reader hears it (pipeline.narration.clean), sound being cut_head's measure (a 10 ms window
over ONSET_DB) in 1 ms steps:
  * the silence after the last word kept before the span (breaths.beat_point), and the first removed word's onset
    after it, past any breath in the pause (breaths.detect): P, the voice's own pause there, is that onset less the
    kept word's last sound;
  * a middle cut: the next kept word's onset, found the same way after the span's last word. The clip loses D = that
    onset less the first removed word's onset, so the two kept words meet across exactly P, whatever the pause before
    the next kept word was (the voice's own sentence pause at the first cut: the rhythm holds);
  * a tail cut: the clip's own tail (its silence after its last sound, measured as cut_head measures its lead). The
    clip loses D = its last sound's end less the kept word's last sound, so it ends that tail after the kept word.
The joint is one point A in the first pause, followed by the audio from A + D: the point where both sides are silent
(every window within QUIET_S of it under ONSET_DB, on each side) and the louder of the two is quietest; a tail cut's A
also comes before any sound after the kept word (a clip doesn't end on an inhale). An equal-power crossfade of XFADE_S
there joins silence to silence. A span with no such point (the voice runs from a kept word into the span, or out of it
into the next) is refused: a cut there would be heard. A breath in the first pause stays only when the joint falls
after it.

Checked before anything is written: every other line of the steps file is as lines.json has it, its clip cached
(pending: else the embedded build would voice it, or carry a pending edit into lines.json); the shortened spoken text
is the old one less exactly the span's spoken text (no respelling or label pause moved); the build's display words
from the shifted engine boundaries, and from the shifted alignment, are the shifted words; no sentence end of the new
line would fail the build's run-on check (it would voice the line again), each one's margin over that floor printed,
a thin one warned about; every word hook of the line (pipeline.edit.stage.word_hooks, the list its planners resolve;
a step's marks, cue and click words) still lands on the same word, or its nth or occurrence is fixed when only an
earlier match was cut; a hook whose own word is cut, or one outside the steps file whose match moved, stops the tool.
After encoding (joint_check): the clip decodes within MAX_ALIGN_MS of what
was spliced; on the splice, the pause (or tail) is the one kept; on the MP3, the joint is silent, no click
(clean.clicks) is near it, and nothing sounds after it before the next kept word (or at all, after a tail cut).

What it writes (with --apply; without, it only reports):
  * audio_cache/<new key>.mp3 and .json: the cut clip under the key pipeline.narration.build gives the new text (its
    first key for it, before any run-on ellipsis: an ellipsis the old clip was voiced with stays in the audio, its
    pause intact), so the build finds it cached and never calls the engine; the meta's word times and boundaries are
    the old ones, the removed words dropped and the later ones shifted by D. "cut_from" names the clip it came from:
    {key, kind ("middle" or "tail"), cut_at_s (A), resume_at_s (A + D, in the old clip), removed_s (D), ...}. It has
    no "at_s": that is a head cut's (cut_head), which a render of the uncut clip serves by starting later; a span cut
    can't be served by that render, and pipeline.edit.avatar refuses one (cuts, span_refused);
  * when the old clip was voiced with a run-on's ellipsis the new text keeps, the same clip under the key of the text
    with that ellipsis too, with its own meta and alignment (write_twin, "twin_of"): the pause there sits near the
    build's floor, so a new alignment (a new aligner, a lost side file) could send the build on to its ellipsis key,
    which would otherwise be voiced, billed (Fable's M2). Only the ellipses the old clip has are covered; for any
    other sentence end the build warns and keeps a cut clip (its "cut_from"), voicing nothing;
  * audio_cache/<new key>.aligned.json, for a line timed by the aligner (R227): the old alignment shifted the same
    way, made for the new clip (its SHA-256, the new spoken text), so the build aligns nothing again;
  * the steps file: the line's narration text (only that, as cut_head), and any hook's fixed nth or occurrence;
  * lines.json, by pipeline.narration.build itself, run with the engine unable to reach ElevenLabs (it raises if
    called). It derives every line, so what else it changed (marks moved in the steps file since the last build) is
    printed as a note; then every line's clip must be cached (0 lines would be voiced, pending).
All or nothing: on any failure the steps file, lines.json and the cache are put back as they were.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from pipeline.config import EXERCISES, tool
from pipeline.edit import sentences
from pipeline.narration import breaths, build, clean, engines, phonemes, timing
from pipeline.narration.cut_head import MAX_ALIGN_MS, ONSET_DB, WIN_S
from pipeline.narration.respell import load_terms

STEP_S = 0.001            # the measure's step (cut_head's onset steps 5 ms; a pause kept to the millisecond needs 1)
QUIET_S = 0.01            # the joint: silent this long on each side of it, in both pauses
XFADE_S = 0.004           # the equal-power crossfade at the joint (silence into silence: it only keeps it smooth)
BREATH_SLACK_S = 0.03     # a sound this soon before a detected breath's start is that breath (its frames are 30 ms)
JOINT_RISE_DB = 3.0       # the joint, cut, is at most this much over the louder of its two sides as they were
PAUSE_TOL_S = 0.005       # the pause measured on the splice is the kept one within this (1 ms steps; the splice is
                          # measured through 16-bit samples and a resample to 48 kHz, the old clip from its MP3: 2 ms)
MP3_SLACK_S = 0.015       # the next kept word's onset in the MP3 against the old MP3's (an MP3 granule is 13 ms)
CLICK_NEAR_S = 0.02       # no click (clean.clicks) this near the joint
THIN_MARGIN_S = 0.08      # a sentence end this near the build's run-on floor is warned about (the aligner's step)


# --- the audio -----------------------------------------------------------------------------------------------------
class Sound:
    """cut_head's measure of sound on samples x: a WIN_S window whose RMS is over ONSET_DB, in STEP_S steps."""

    def __init__(self, x, sr):
        self.x, self.sr, self.n = np.asarray(x, np.float64), sr, int(WIN_S * sr)
        step = max(1, int(round(STEP_S * sr)))
        c = np.concatenate([[0.0], np.cumsum(self.x ** 2)])
        self.starts = np.arange(0, max(0, len(self.x) - self.n + 1), step)
        rms = np.sqrt(np.maximum(c[self.starts + self.n] - c[self.starts], 0.0) / self.n)
        self.loud = 20 * np.log10(rms + 1e-12) > ONSET_DB
        self.length = len(self.x) / sr

    def first(self, t):
        """The start of the first window from t that is sound (s), or None."""
        i = np.nonzero(self.loud & (self.starts >= int(round(t * self.sr))))[0]
        return round(float(self.starts[i[0]]) / self.sr, 4) if len(i) else None

    def last_end(self, t):
        """The end of the last window ending by t that is sound (s), or None."""
        i = np.nonzero(self.loud & (self.starts + self.n <= int(round(t * self.sr))))[0]
        return round(float(self.starts[i[-1]] + self.n) / self.sr, 4) if len(i) else None

    def quiet(self, t0, t1):
        """True when [t0, t1] holds at least one window and none is sound."""
        m = (self.starts >= int(round(t0 * self.sr))) & (self.starts + self.n <= int(round(t1 * self.sr)))
        return bool(m.any()) and not bool(self.loud[m].any())

    def level(self, t, half):
        """RMS dBFS over [t - half, t + half]."""
        a, b = max(0, int(round((t - half) * self.sr))), min(len(self.x), int(round((t + half) * self.sr)))
        seg = self.x[a:b]
        return round(float(20 * np.log10(np.sqrt(np.mean(seg ** 2)) + 1e-12)), 1) if len(seg) else 0.0


def word_onset(snd, t, brs):
    """The first sound from t that isn't a breath (brs: breaths.detect's): (seconds or None, the breaths passed)."""
    on, passed = snd.first(t), []
    while on is not None:
        b = next((b for b in brs if b["t0"] - BREATH_SLACK_S <= on < b["t1"] and b not in passed), None)
        if b is None:
            break
        passed.append(b)
        on = snd.first(b["t1"])
    return on, passed


def plan_cut(x, sr, words, i0, i1, brs, beat):
    """Where to cut x (the cleaned clip's samples) to remove words[i0:i1] (the line's timed display words; i0 >= 1,
    i1 == len(words) for a tail cut). beat(t_from, t_to): breaths.beat_point on that clip. -> {kind, cut_at_s (A),
    removed_s (D), resume_at_s (A + D), the measures}; SystemExit when the span isn't bounded by silence."""
    if not 1 <= i0 < i1 <= len(words):
        raise SystemExit("the span must come after the line's first word (a cut at the start is cut_head's)")
    snd, tail = Sound(x, sr), i1 == len(words)
    prev, first = words[i0 - 1], words[i0]
    q1 = beat(prev["start"], first["start"])
    if q1 is None:
        raise SystemExit(f"no silence found after {prev['word']!r}, the last word kept before the cut")
    off1 = snd.last_end(q1)
    on1, br1 = word_onset(snd, q1, brs)
    if off1 is None or on1 is None:
        raise SystemExit(f"no sound found before or after the silence after {prev['word']!r}")
    m = {"kind": "tail" if tail else "middle", "silence_from_s": q1, "kept_sound_end_s": off1,
         "removed_onset_s": on1, "pause_s": round(on1 - off1, 4),
         "breaths_in_pause": [[b["t0"], b["t1"]] for b in br1]}
    if tail:
        end = snd.last_end(snd.length)
        d = end - off1
        lo2, hi2 = end + QUIET_S, snd.length - QUIET_S
        hi1 = (snd.first(q1) or on1) - QUIET_S          # before any sound after the kept word, a breath's too
        m.update({"last_sound_end_s": end, "tail_s": round(snd.length - end, 4)})
    else:
        last, nxt = words[i1 - 1], words[i1]
        q2 = beat(last["start"], nxt["start"])
        if q2 is None:
            raise SystemExit(f"no silence found after {last['word']!r}, the span's last word")
        off2 = snd.last_end(q2)
        on2, br2 = word_onset(snd, q2, brs)
        if off2 is None or on2 is None:
            raise SystemExit(f"no sound found around the silence after {last['word']!r}")
        d = on2 - on1
        lo2, hi2 = max(q2, off2 + QUIET_S), on2 - QUIET_S   # past the span's last sound: none of it is kept
        hi1 = on1 - QUIET_S
        m.update({"span_silence_from_s": q2, "span_sound_end_s": off2, "next_onset_s": on2,
                  "next_pause_s": round(on2 - off2, 4), "breaths_before_next": [[b["t0"], b["t1"]] for b in br2]})
    best = None
    for a in np.arange(max(q1, off1 + QUIET_S), hi1 + 1e-9, STEP_S):
        a = round(float(a), 4)
        b = round(a + d, 4)
        if not lo2 - 1e-9 <= b <= hi2 + 1e-9:
            continue
        if not (snd.quiet(a - QUIET_S, a + QUIET_S) and snd.quiet(b - QUIET_S, b + QUIET_S)):
            continue
        sides = (snd.level(a, QUIET_S), snd.level(b, QUIET_S))
        if best is None or max(sides) < max(best[2]) - 1e-9:
            best = (a, b, sides)
    if best is None:
        raise SystemExit(f"no point where both sides of a {m['kind']} cut are silent ({QUIET_S * 1000:.0f} ms under "
                         f"{ONSET_DB:.0f} dBFS each side): the voice runs into or out of the span; a cut would be "
                         f"heard ({json.dumps(m)})")
    a, b, sides = best
    m.update({"cut_at_s": a, "resume_at_s": b, "removed_s": round(d, 4), "joint_sides_dbfs": list(sides)})
    return m


def splice(x, a, d, xfade):
    """x without samples [a, a + d), joined by an equal-power crossfade of xfade samples centred on the joint."""
    h = xfade // 2
    if a - h < 0 or a + d + h > len(x):
        raise ValueError("the joint's crossfade runs off the clip")
    th = np.linspace(0, np.pi / 2, 2 * h)
    mix = x[a - h:a + h] * np.cos(th) + x[a + d - h:a + d + h] * np.sin(th)
    return np.concatenate([x[:a - h], mix, x[a + d + h:]]).astype(np.float32)


def encode(y, sr, bitrate, dst, tmp):
    """y (float samples at sr) -> dst as mono MP3 at the source's rate and bitrate; the decoded file's lag against y
    in samples (the encoder's delay is in its header, so it is 0 or within MAX_ALIGN_MS: else refused)."""
    wav = tmp / "_cut.wav"
    clean.write_wav(wav, y, sr)
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(wav), "-ar", str(sr), "-ac", "1", "-c:a",
                    "libmp3lame", "-b:a", str(bitrate), "-f", "mp3", str(dst)], check=True)
    z = clean.decode(dst, sr)
    n = min(len(y), len(z), sr * 5)                       # the first 5 s: an MP3 stream can't shift mid-stream (the
    k = int(0.01 * sr)                                    # length check below covers its end), so a late joint's fine
    xc = [float(np.dot(y[k:n - k], z[k + j:n - k + j])) for j in range(-k, k + 1)]
    lag = int(np.argmax(xc)) - k
    if abs(lag) > MAX_ALIGN_MS / 1000 * sr or abs(len(z) - len(y)) > MAX_ALIGN_MS / 1000 * sr:
        raise SystemExit(f"the cut clip decodes {lag} samples off, {len(z) - len(y)} samples long, against what "
                         "was spliced")
    return lag


def _measured(path, tmp, cut, words):
    """A clip cleaned as the edit plays it: (samples, Sound, the pause after the kept word or the tail, the next kept
    word's onset (middle) or the last sound's end (tail))."""
    wav = tmp / "_check.wav"
    clean.clean(path, wav)
    x = clean.decode(wav)
    snd = Sound(x, clean.SR)
    if cut["kind"] == "middle":
        at, _ = word_onset(snd, cut["silence_from_s"], breaths.detect(wav, words))
        pause = round(at - cut["kept_sound_end_s"], 4) if at is not None else None
    else:
        at = snd.last_end(snd.length)
        pause = round(snd.length - at, 4) if at is not None else None
    return x, snd, pause, at


def joint_check(mp3, spliced, cut, tmp, words):
    """The cut, checked twice. On the spliced samples (before encoding; encode() proves the MP3 sits on them to
    MAX_ALIGN_MS): the pause after the kept word is the one kept (middle: the old pause at the first cut; tail: the
    clip's own tail), and a tail cut's last sound is the kept word's. On the MP3, cleaned as the edit plays it: the
    joint is silent, no click is near it, and nothing sounds after it before the next kept word (middle: its onset
    within MP3_SLACK_S of the old MP3's less the removed time, like against like) or at all (tail). The MP3's own
    threshold crossings are reported, not checked
    to the millisecond: 128 kb/s re-encoding moves a word's slow decay around ONSET_DB by about 1 dB (p1.07's
    "Postgress.": its last sound measured 23 ms earlier). -> dict; SystemExit on any failure."""
    _, _, pause_s, at_s = _measured(spliced, tmp, cut, words)
    x, snd, pause_m, at_m = _measured(mp3, tmp, cut, words)
    a = cut["cut_at_s"]
    lv = snd.level(a, QUIET_S / 2)
    near = [c for c in clean.clicks(x) if abs(c[0] - a) <= CLICK_NEAR_S]
    want = cut["pause_s"] if cut["kind"] == "middle" else cut["tail_s"]
    out = {"joint_dbfs": lv, "clicks_near_joint": near, "pause_after_s": pause_s, "pause_after_mp3_s": pause_m}
    bad = []
    if lv > ONSET_DB or lv > max(cut["joint_sides_dbfs"]) + JOINT_RISE_DB:
        bad.append(f"the joint measures {lv} dBFS (its sides {cut['joint_sides_dbfs']})")
    if near:
        bad.append(f"a click near the joint: {near}")
    if pause_s is None or abs(pause_s - want) > PAUSE_TOL_S:
        bad.append(f"the {'pause' if cut['kind'] == 'middle' else 'tail'} kept is {pause_s} s, not {want} s")
    if cut["kind"] == "middle":
        want_m = round(cut["next_onset_s"] - cut["removed_s"], 4)
        if at_m is None or abs(at_m - want_m) > MP3_SLACK_S:
            bad.append(f"the next kept word starts at {at_m} s in the MP3, not {want_m} s: something sounds between "
                       "the joint and it")
    else:
        if at_s is None or abs(at_s - cut["kept_sound_end_s"]) > PAUSE_TOL_S:
            bad.append(f"the cut's last sound ends at {at_s} s, not the kept word's {cut['kept_sound_end_s']} s")
        after = snd.first(a + QUIET_S)
        if after is not None:
            bad.append(f"the MP3 sounds at {after} s, after the joint: part of the span is left")
    if bad:
        raise SystemExit("the cut clip fails its check: " + "; ".join(bad))
    return out


# --- the text ------------------------------------------------------------------------------------------------------
def cut_text(text, span):
    """(new text, (s0, s1) the span, (d0, d1) the display range removed with its space, tail?)."""
    span = span.strip()
    if not span or text.count(span) != 1:
        raise SystemExit(f"{span!r} is in the line {text.count(span) if span else 0} times, not once")
    s0 = text.find(span)
    s1 = s0 + len(span)
    if s0 == 0 or not text[:s0].strip():
        raise SystemExit("the span starts the line: that is a head cut (python -m pipeline.narration.cut_head)")
    if not text[s0 - 1].isspace() or (s1 < len(text) and not text[s1].isspace()):
        raise SystemExit(f"{span!r} doesn't start and end at word boundaries")
    tail = not text[s1:].strip()
    if tail:
        d0, d1 = len(text[:s0].rstrip()), len(text)
    else:
        d0, d1 = s0, len(text) - len(text[s1:].lstrip())
    return text[:d0] + text[d1:], (s0, s1), (d0, d1), tail


def to_spoken(pieces, d):
    """A display boundary -> its spoken position (pieces: respell's map). Never inside a respelled term."""
    for ds, de, ss, se, rs in pieces:
        if d == ds:
            return ss
        if ds < d < de:
            if rs:
                raise SystemExit(f"the span's edge at {d} falls inside a respelled term")
            return ss + d - ds
    if pieces and d == pieces[-1][1]:
        return pieces[-1][3]
    raise SystemExit(f"display position {d} is outside the line's map")


def ellipsis_stops(base, pieces, voiced):
    """The display positions of the full stops the build turned into ellipses (a run-on, R31): voiced is
    build.with_ellipses(base, pieces, stops). SystemExit when voiced isn't base plus such ellipses."""
    i = j = 0
    at = []
    while i < len(base) and j < len(voiced):
        if base[i] != voiced[j]:
            break
        if base[i] == "." and voiced[j:j + 3] == "..." and base[i:i + 3] != "...":
            at.append(i)
            i, j = i + 1, j + 3
        else:
            i, j = i + 1, j + 1
    stops = []
    for p in at:
        piece = next((q for q in pieces if q[2] <= p < q[3] and not q[4]), None)
        if piece is None:
            break
        stops.append(piece[0] + p - piece[2])
    if i != len(base) or j != len(voiced) or len(stops) != len(at) or \
            build.with_ellipses(base, pieces, stops)[0] != voiced:
        raise SystemExit("the line's spoken text isn't the build's text path (plus a run-on's ellipses): build first")
    return stops


def locate(texts, spoken):
    """Each text's start in spoken, found in order as build.display_words finds a boundary's (None: not found)."""
    out, pos = [], 0
    for t in texts:
        i = spoken.find(t, pos)
        out.append(None if i < 0 else i)
        if i >= 0:
            pos = i + len(t)
    return out


def shift_times(keep_before, keep_after, d, start, end, limit=None):
    """Time-shifted copies: the items kept before the cut as they are, those after it d earlier; a kept word's logged
    end that runs past the first later word's new start (a late end, GOTCHAS), or past limit (a tail cut: the new
    clip's length), is cut back to it. -> (items, clamped)."""
    after = [dict(it, **{start: round(it[start] - d, 3), end: round(it[end] - d, 3)}) for it in keep_after]
    before = [dict(it) for it in keep_before]
    clamped = 0
    lim = after[0][start] if after else limit
    if lim is not None:
        for it in before:
            if it[end] > lim:
                it[end], clamped = lim, clamped + 1
            if it[start] > lim:
                it[start] = lim
    return before + after, clamped


# --- the hooks -----------------------------------------------------------------------------------------------------
def _stage_hit(words, spec, norm):
    """stage.at_word's match as an index into words (normalised): (index or None, the anchor's index or None)."""
    i0 = 0
    if spec.get("after"):
        i0 = next((i for i, x in enumerate(words) if x == norm(spec["after"])), None)
        if i0 is None:
            return None, None
    hits = [i for i in range(i0, len(words)) if words[i] == norm(spec["word"])]
    nth = spec.get("nth", 1)
    return (hits[nth - 1] if len(hits) >= nth else None), i0


def _phrase_at(text, phrase, occurrence=1):
    """pipeline.edit.marks' match: the display position of the nth find of phrase, or None."""
    pos = -1
    for _ in range(occurrence):
        pos = text.find(phrase, pos + 1)
        if pos < 0:
            return None
    return pos


def _with_at_word(node, path):
    """Every dict with an "at_word" under node (a step without its narration), with its path."""
    if isinstance(node, dict):
        if "at_word" in node:
            yield path, node
        for k, v in node.items():
            if k != "narration":
                yield from _with_at_word(v, f"{path}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _with_at_word(v, f"{path}[{i}]")


def check_hooks(doc, step, old_text, new_text, old_words, new_words, i0, i1, s0, s1, dmap):
    """Every word hook on the line, before and after the cut: ([(path, what, fix)], notes) where fix is a callable
    that applies an nth or occurrence fix to doc (None: nothing to fix) and notes are hooks that don't resolve on the
    line as it is; SystemExit for a hook whose own word is cut or whose match moved in a way an nth can't fix. dmap: an
    old display position -> its new one."""
    from pipeline.edit.stage import norm, word_hooks
    found, bad, notes = [], [], []
    n_cut = i1 - i0
    widx = lambda i: i if i < i0 else i - n_cut
    ow, nw = [norm(w["word"]) for w in old_words], [norm(w["word"]) for w in new_words]
    variables = doc.get("variables", {})                  # as the build matches a mark's phrases
    sub = lambda t: re.sub(r"\{(\w+)\}", lambda m: variables.get(m.group(1), m.group(0)), t)
    for path, spec in word_hooks(doc, step.get("graphics")):
        oi, oa = _stage_hit(ow, spec, norm)
        if oi is None:
            notes.append(f"{path} {spec} doesn't resolve on the line as it is")
            continue
        if i0 <= oi < i1:
            bad.append(f"{path} {spec}: its word is cut")
            continue
        ni, na = _stage_hit(nw, spec, norm)
        if ni == widx(oi):
            found.append((path, f"{spec['word']!r} still word {ni}", None))
            continue
        if spec.get("after") and (oa is None or i0 <= oa < i1 or na != widx(oa)):
            bad.append(f"{path} {spec}: its 'after' word {spec['after']!r} moved")
            continue
        if path.startswith(("fixed.", "cta.")):           # not in the steps file: no nth to set
            bad.append(f"{path} {spec}: its match is now another word, and it isn't in the steps file (stage.py, or "
                       "the call to action's file): re-point it there")
            continue
        hits = [i for i in range((na or 0), len(nw)) if nw[i] == norm(spec["word"])]
        nth = hits.index(widx(oi)) + 1

        def fix(spec=spec, nth=nth):
            spec["nth"] = nth
        found.append((path, f"{spec['word']!r}: nth {spec.get('nth', 1)} -> {nth} (an earlier match was cut)", fix))
    n = step.get("narration", {})
    for k in ("cue_word", "click_word"):
        w = n.get(k)
        if not w:
            continue
        oi = build.word_index(old_text, old_words, w)
        if oi is None:
            continue
        if i0 <= oi < i1:
            bad.append(f"narration.{k} {w!r}: its word is cut")
        elif build.word_index(new_text, new_words, w) != widx(oi):
            bad.append(f"narration.{k} {w!r}: its first match is now another word (it has no nth): re-point it")
        else:
            found.append((f"narration.{k}", f"{w!r} still word {widx(oi)}", None))
    for path, h in _with_at_word(step, f"steps[{step.get('id')}]"):
        occ, phrase = h.get("occurrence", 1), sub(h["at_word"])
        op = _phrase_at(old_text, phrase, occ)
        if op is None:
            notes.append(f"{path}.at_word {phrase!r} isn't in the line as it is")
            continue
        if s0 <= op < s1:
            bad.append(f"{path}.at_word {h['at_word']!r}: its words are cut")
            continue
        want = dmap(op)
        np_ = _phrase_at(new_text, phrase, occ)
        if np_ != want:
            starts = [m.start() for m in re.finditer(re.escape(phrase), new_text)]
            if want not in starts:
                bad.append(f"{path}.at_word {h['at_word']!r}: not found where it was")
                continue
            o2 = starts.index(want) + 1

            def fix(h=h, o2=o2):
                h["occurrence"] = o2
            found.append((f"{path}.at_word", f"{h['at_word']!r}: occurrence {occ} -> {o2}", fix))
        else:
            found.append((f"{path}.at_word", f"{h['at_word']!r} still at {want}", None))
        if h.get("until_word"):
            until = sub(h["until_word"])
            ou = old_text.find(until, op)
            nu = new_text.find(until, want)
            if ou >= 0 and (s0 <= ou < s1 or nu != dmap(ou)):
                bad.append(f"{path}.until_word {h['until_word']!r}: its match moved or is cut")
    if bad:
        raise SystemExit("word hooks the cut breaks (re-point them, then cut):\n  " + "\n  ".join(bad))
    return found, notes


def stale_names(step, old_text, new_text):
    """Labels and not_pointed waivers that name words the line no longer says (reported: the tool changes only the
    text)."""
    n = step.get("narration", {})
    out = [f"narration.labels {lb!r}" for lb in n.get("labels") or [] if lb in old_text and lb not in new_text]
    out += [f"not_pointed {k!r}" for k in step.get("not_pointed") or {} if k in old_text and k not in new_text]
    return out


def overlays_on(ex, line_id):
    """The exercise's overlays (overlays_review.json) keyed on the line: their words are checked by its
    make_overlays.py, not here."""
    p = ex / "overlays_review.json"
    if not p.exists():
        return []
    ovs = json.loads(p.read_text(encoding="utf-8")).get("overlays") or []
    return [o.get("id", "?") for o in ovs if line_id in (o.get("line"), o.get("until_line"))]


def generators(steps_path):
    """make_*.py scripts beside the steps file that write it (a re-run would put the old text back)."""
    writes = lambda ln: steps_path.name in ln and re.search(r"write_text|\.write\(|open\(.*['\"]w", ln)
    return [p.name for p in steps_path.parent.glob("make_*.py")
            if any(writes(ln) for ln in p.read_text(encoding="utf-8", errors="replace").splitlines())]


# --- the run -------------------------------------------------------------------------------------------------------
def pending(doc, voice, engine, terms, forms, lines, cache, skip=None):
    """The clone lines (but skip) that a build would voice, or take into lines.json as an edit no build has seen:
    ([(line id, why)], how many lines). The build's first key for each line, as its --estimate takes it; no engine
    call."""
    nars, spoken = build.spoken_lines(doc, voice, terms)
    out = []
    for n, (sp, pieces, tighten) in zip(nars, spoken):
        if n["line_id"] == skip:
            continue
        key = build.cache_key(engine, sp, tighten, voice_text=build.sent_text(engine, sp, pieces, forms)[0])[0]
        if not ((cache / f"{key}.mp3").exists() and (cache / f"{key}.json").exists()):
            out.append((n["line_id"], "its clip isn't cached: it would be voiced"))
        elif (lines.get(n["line_id"]) or {}).get("text") != n["text"]:
            out.append((n["line_id"], "its text isn't lines.json's"))
    return out, len(nars)


def twin_key(engine, forms, voiced, pieces, tighten):
    """(key, key fields) of the line's text with its ellipses, as the build's second pass keys it."""
    return build.cache_key(engine, voiced, tighten, voice_text=build.sent_text(engine, voiced, pieces, forms)[0])


def twin_files(key, cache):
    return [cache / f"{key}.mp3", cache / f"{key}.json", timing.side_path(key, cache), cache / f"{key}.words.json"]


def write_twin(key2, fields2, voiced, key, meta, aligned, cache):
    """The cut clip (key, its meta) under key2, the text with the old clip's ellipses (Fable's M2): the meta's boundaries
    and words are already in that text (cut_span checks them against it); aligned: the clip's aligned spoken words,
    placed in that text, its side file made for that key, or None for an engine-timed line. The verdict (clipwords) is
    made by the build that lands on it. Nothing is voiced."""
    shutil.copyfile(cache / f"{key}.mp3", cache / f"{key2}.mp3")
    meta2 = {**meta, "key": key2, "key_fields": fields2, "cut_from": {**meta["cut_from"], "twin_of": key}}
    (cache / f"{key2}.json").write_text(json.dumps(meta2, indent=2, ensure_ascii=False), encoding="utf-8")
    if aligned is not None:
        pos = locate([w["word"] for w in aligned], voiced)
        if None in pos:
            raise SystemExit("an aligned word isn't in the spoken text with its ellipses")
        words = [dict(w, char=[q, q + len(w["word"])]) for w, q in zip(aligned, pos)]
        timing.side_path(key2, cache).write_text(json.dumps(
            {"key": key2, "fields": timing.fields(key2, voiced, cache), "spoken_words": words, "displays": {},
             "cut_from": meta["cut_from"]["key"]}, indent=1, ensure_ascii=False), encoding="utf-8")


def silent_engine(orig_make):
    """engines.make for the build: the engine, unable to voice or to reach ElevenLabs at all."""
    def no_call(*a, **k):
        raise RuntimeError("cut_span: the build tried to voice a line or call the engine; nothing may be voiced (R320)")

    def make(v):
        e = orig_make(v)
        e.synth = no_call
        if hasattr(e, "account"):
            e.account = lambda *a, **k: None
        return e
    return make


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 3:
        print(__doc__)
        return 2
    steps_path, line_id, span = Path(args[0]), args[1], args[2]
    apply = "--apply" in argv
    cache = build.CACHE
    doc = json.loads(steps_path.read_text(encoding="utf-8"))
    ex = EXERCISES / doc["exercise"]
    lines_path = ex / doc.get("lines_file", "lines.json")
    lines = json.loads(lines_path.read_text(encoding="utf-8"))
    voice = json.loads((ex / doc.get("voice_file", "voice.json")).read_text(encoding="utf-8"))
    step = next((s for s in doc["steps"] if s.get("narration", {}).get("line_id") == line_id), None) or \
        next((s for s in doc["steps"] if s.get("id") == line_id and s.get("narration")), None)
    if step is None:
        raise SystemExit(f"no step of {steps_path.name} voices {line_id!r}")
    line_id = step["narration"]["line_id"]
    old = lines[line_id]
    words_from = timing.source(voice)
    if (old.get("words_from") or "engine") != words_from:
        raise SystemExit(f"lines.json's {line_id} was timed by {old.get('words_from') or 'the engine'}, the voice "
                         f"file says {words_from}: build first")
    meta = json.loads((cache / f"{old['key']}.json").read_text(encoding="utf-8"))
    if meta.get("cut_from"):
        raise SystemExit(f"{line_id} is already a cut clip ({meta['cut_from']}); cut from a voiced clip")
    if meta.get("paused_from"):                       # R490 (Fable's S3 on pipeline.narration.pauses)
        raise SystemExit(f"{line_id} is a paused clip (pipeline.narration.pauses): take the line's \"pauses\" off, "
                         "build, cut, put them back and build again")
    if step["narration"]["text"] != old["text"] or step["narration"].get("spoken"):
        raise SystemExit("the steps file's text isn't lines.json's (or has its own spoken text): build first")
    if meta["key_fields"]["spoken_text"] != old["spoken"]:
        raise SystemExit("the clip's spoken text isn't lines.json's: build first")
    text = old["text"]
    new_text, (s0, s1), (d0, d1), tail = cut_text(text, span)
    dmap = lambda c: c if c < d0 else c - (d1 - d0)

    # the spoken side: the build's text path for both texts, the old run-on ellipses carried over
    engine = engines.make(voice)
    own = doc.get("pronunciation_file", "pronunciation.json")
    terms = load_terms(doc["exercise"], engine.name, own)
    forms = phonemes.load(EXERCISES, doc["exercise"], engine.name, own)
    others, _ = pending(doc, voice, engine, terms, forms, lines, cache, skip=line_id)
    if others:
        raise SystemExit("other lines of the steps file aren't built, so the cut's build would voice them or carry "
                         "their edits into lines.json: build first\n  "
                         + "\n  ".join(f"{k}: {why}" for k, why in others))
    sp_o, pc_o, _, _, _ = build.line_key(doc, voice, engine, terms, forms, step["narration"])
    stops = ellipsis_stops(sp_o, pc_o, old["spoken"])
    voiced_o, vpc_o = build.with_ellipses(sp_o, pc_o, stops)
    sp_n, pc_n, tighten_n, key, fields = build.line_key(doc, voice, engine, terms, forms,
                                                        dict(step["narration"], text=new_text))
    stops_n = [dmap(d) for d in stops if not d0 <= d < d1]
    voiced_n, vpc_n = build.with_ellipses(sp_n, pc_n, stops_n)
    c0, c1 = to_spoken(vpc_o, d0), to_spoken(vpc_o, d1)
    if voiced_o[:c0] + voiced_o[c1:] != voiced_n:
        raise SystemExit("the shortened spoken text isn't the old one less the span's (a respelling or a label "
                         f"pause moved): {voiced_o[c0:c1]!r} removed gives {voiced_o[:c0] + voiced_o[c1:]!r}, the "
                         f"build says {voiced_n!r}")

    # the line's timed words (as every reader takes them) and the span's words
    tm = timing.meta(old["key"], words_from, text, cache=cache)
    words = tm["words"]
    inside = [i for i, w in enumerate(words) if w["char"][0] < s1 and w["char"][1] > s0]
    if not inside or any(not (s0 <= words[i]["char"][0] and words[i]["char"][1] <= s1) for i in inside):
        raise SystemExit(f"{span!r} doesn't hold whole display words")
    i0, i1 = inside[0], inside[-1] + 1

    tmpd = Path(tempfile.mkdtemp(prefix="cut_span_"))
    try:
        wav = tmpd / "_old.wav"
        clean.clean(cache / f"{old['key']}.mp3", wav)
        x48 = clean.decode(wav)
        brs = breaths.detect(wav, words)
        cut = plan_cut(x48, clean.SR, words, i0, i1, brs, lambda a, b: breaths.beat_point(wav, a, b))
        breaths._FEAT.pop(str(wav), None)
        probe = json.loads(subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries",
                                           "stream=sample_rate,bit_rate", "-of", "json",
                                           str(cache / f"{old['key']}.mp3")], capture_output=True, text=True,
                                          check=True).stdout)["streams"][0]
        sr, bitrate = int(probe["sample_rate"]), int(probe["bit_rate"])
        raw_x = clean.decode(cache / f"{old['key']}.mp3", sr)
        a_n, d_n = int(round(cut["cut_at_s"] * sr)), int(round(cut["removed_s"] * sr))
        d = d_n / sr                                           # the shift, exact to the clip's samples
        cut_at = a_n / sr
        limit = round((len(raw_x) - d_n) / sr, 3) if tail else None   # a tail cut's kept word ends with the clip (L3)

        # the meta: the engine's boundaries and words, and the aligner's words, shifted
        bnd = meta["boundaries"]
        at = locate([b[0] for b in bnd], voiced_o)
        if None in at:
            raise SystemExit("an engine boundary isn't in the clip's spoken text: cut it by hand")
        side = lambda a, z: "before" if z <= c0 else "after" if a >= c1 else "cut" if c0 <= a and z <= c1 else "x"
        kinds = [side(a, a + len(b[0])) for a, b in zip(at, bnd)]
        if "x" in kinds:
            raise SystemExit("an engine boundary straddles the span's edge")
        as_d = lambda b: {"t": b[0], "a": b[1], "z": b[2]}
        new_b, clamped_b = shift_times([as_d(b) for b, k in zip(bnd, kinds) if k == "before"],
                                       [as_d(b) for b, k in zip(bnd, kinds) if k == "after"], d, "a", "z", limit)
        new_b = [[b["t"], b["a"], b["z"]] for b in new_b]

        def shifted_display(ws):
            keep_b = [dict(w) for w in ws[:i0]]
            keep_a = [dict(w, char=[dmap(w["char"][0]), dmap(w["char"][1])]) for w in ws[i1:]]
            return shift_times(keep_b, keep_a, d, "start", "end", limit)
        if [(w["word"], w["char"]) for w in meta["words"]] != [(w["word"], w["char"]) for w in words]:
            raise SystemExit("the engine's display words and the aligner's aren't the same words: cut it by hand")
        eng_words, clamped_e = shifted_display(meta["words"])
        got = build.display_words(new_text, voiced_n, vpc_n, new_b)
        if got != eng_words:
            raise SystemExit("the build's display words from the shifted boundaries differ from the shifted words")
        new_words, aligned_n, clamped_a = eng_words, None, 0
        if words_from == "aligner":
            from pipeline.ml import align
            sw = timing._read(old["key"], cache)["spoken_words"]
            sk = [side(w["char"][0], w["char"][1]) for w in sw]
            if "x" in sk:
                raise SystemExit("an aligned word straddles the span's edge")
            sw_n, clamped_a = shift_times([w for w, k in zip(sw, sk) if k == "before"],
                                          [w for w, k in zip(sw, sk) if k == "after"], d, "start", "end", limit)
            pos = locate([w["word"] for w in sw_n], sp_n)       # their places in the new key's spoken text
            if None in pos:
                raise SystemExit("an aligned word isn't in the new spoken text")
            aligned_n = [dict(w, char=[p, p + len(w["word"])]) for w, p in zip(sw_n, pos)]
            new_words, _ = shifted_display(words)
            if build.display_words(new_text, sp_n, pc_n, align.as_boundaries(aligned_n)) != new_words:
                raise SystemExit("the build's display words from the shifted alignment differ from the shifted words")
        # the build's run-on check on the new words: a short sentence end would be voiced again with an ellipsis
        floor = timing.pause_min(voice, words_from)
        ends = sentences.breaks(new_text, new_words)
        short = [b for b in ends if b["pause_s"] < floor]
        if short:
            raise SystemExit(f"the build would voice the line again: sentence ends under its run-on floor {short}")
        stop_at = lambda b: (new_words[b["after"]]["char"][1]
                             + re.search(r"[.?!]", new_text[new_words[b["after"]]["char"][1]:]).start())
        margins = [{"sentence_ends": b["before_text"][-30:], "pause_s": b["pause_s"], "floor_s": floor,
                    "margin_s": round(b["pause_s"] - floor, 3), "has_ellipsis": stop_at(b) in stops_n} for b in ends]
        key2, fields2 = twin_key(engine, forms, voiced_n, vpc_n, tighten_n)
        twin = key2 != key
        thin = [m for m in margins if m["margin_s"] < THIN_MARGIN_S]
        hooks, hook_notes = check_hooks(doc, step, text, new_text, words, new_words, i0, i1, s0, s1, dmap)
        report = {"line_id": line_id, "old_key": old["key"], "new_key": key, **cut, "cut_at_s": round(cut_at, 5),
                  "removed_s": round(d, 5), "resume_at_s": round(cut_at + d, 5), "old_length_s": old["length_s"],
                  "new_length_s_expected": round((len(raw_x) - d_n) / sr, 3),
                  "removed_text": text[s0:s1], "removed_spoken": voiced_o[c0:c1], "new_text": new_text,
                  "new_spoken": sp_n, "voiced_spoken": voiced_n if twin else None,
                  "ellipsis_key": key2 if twin else None, "sentence_end_margins": margins,
                  "words_from": words_from, "words_removed": [w["word"] for w in words[i0:i1]],
                  "ends_clamped": {"engine_words": clamped_e, "boundaries": clamped_b, "aligned": clamped_a},
                  "hooks": [f"{p}: {w}" for p, w, _ in hooks],
                  "warnings": [f"{s} names words the line no longer says" for s in stale_names(step, text, new_text)]
                  + [f"{g} writes {steps_path.name}: change the line there too, or a re-run puts the old text back"
                     for g in generators(steps_path)]
                  + [f"overlay {o} is keyed on this line: check its words (make_overlays.py)"
                     for o in overlays_on(ex, line_id)]
                  + [f"sentence end {m['sentence_ends']!r} is only {m['margin_s']} s over the run-on floor: a new "
                     "alignment could put it under, and the build would look for the clip with an ellipsis there: "
                     + ("the old clip has that ellipsis, so its key is written too; nothing would be voiced"
                        if m["has_ellipsis"] else "there is none, so the build would warn and keep the clip")
                     for m in thin] + hook_notes}
        print(json.dumps(report, indent=1, ensure_ascii=False))
        if not apply:
            return 0

        # --- apply: all or nothing ---
        raw0 = steps_path.read_text(encoding="utf-8")
        was = json.dumps(text, ensure_ascii=False)
        if raw0.count(was) != 1:
            raise SystemExit(f"the line's text is in {steps_path} {raw0.count(was)} times, not once")
        step["narration"]["text"] = new_text
        fixes = [f for _, _, f in hooks if f]
        for f in fixes:
            f()
        if fixes:                                            # the whole file, in its own layout, when it round-trips
            indent = next((k for k in (1, 2, 4) if json.dumps(json.loads(raw0), indent=k, ensure_ascii=False)
                           + ("\n" if raw0.endswith("\n") else "") == raw0), None)
            if indent is None:
                raise SystemExit(f"{steps_path} isn't laid out as json.dumps writes it: fix the hooks by hand")
            raw = json.dumps(doc, indent=indent, ensure_ascii=False) + ("\n" if raw0.endswith("\n") else "")
        else:
            raw = raw0.replace(was, json.dumps(new_text, ensure_ascii=False))
        if json.loads(raw) != doc:
            raise SystemExit("rewriting the steps file changed more than the text and the hooks")
        mp3, side_p = cache / f"{key}.mp3", cache / f"{key}.json"
        made = twin_files(key, cache) + (twin_files(key2, cache) if twin else [])
        if any(p.exists() for p in made if p.name.split(".", 1)[1] != "words.json"):
            raise SystemExit(f"{mp3} or its ellipsis key's clip, meta or alignment exists already")
        lines_raw = lines_path.read_text(encoding="utf-8")
        orig_make = engines.make
        try:
            y = splice(raw_x, a_n, d_n, int(round(XFADE_S * sr)))
            lag = encode(y, sr, bitrate, mp3, tmpd)
            checked = joint_check(mp3, tmpd / "_cut.wav", {**cut, "cut_at_s": cut_at, "removed_s": d}, tmpd, new_words)
            new_meta = {"key": key, "key_fields": fields, "context": meta.get("context"), "display_text": new_text,
                        "length_s": build.mp3_length(mp3), "boundaries": new_b, "words": eng_words,
                        "cut_from": {"key": old["key"], "kind": cut["kind"], "cut_at_s": round(cut_at, 5),
                                     "resume_at_s": round(cut_at + d, 5), "removed_s": round(d, 5),
                                     "removed_text": text[s0:s1], "says": voiced_n,     # as voiced (its ellipses)
                                     "why": f"R320: {text[s0:s1]!r} cut from the voiced line, nothing voiced again",
                                     **{k: v for k, v in cut.items() if k not in ("kind", "cut_at_s", "resume_at_s",
                                                                                  "removed_s")},
                                     **checked, "decoded_lag_samples": lag}}
            side_p.write_text(json.dumps(new_meta, indent=2, ensure_ascii=False), encoding="utf-8")
            if aligned_n is not None:
                timing.side_path(key, cache).write_text(json.dumps(
                    {"key": key, "fields": timing.fields(key, sp_n, cache), "spoken_words": aligned_n,
                     "displays": {}, "cut_from": old["key"]}, indent=1, ensure_ascii=False), encoding="utf-8")
            if twin:
                write_twin(key2, fields2, voiced_n, key, new_meta, aligned_n, cache)
            steps_path.write_text(raw, encoding="utf-8")
            engines.make = silent_engine(orig_make)
            try:
                out = build.build(str(steps_path))           # lines.json, written only at its end
                if out[line_id]["key"] != key:
                    raise SystemExit(f"lines.json's {line_id} has key {out[line_id]['key']}, not {key}")
                left, n_lines = pending(doc, voice, engine, terms, forms, out, cache)
                if left:
                    raise SystemExit(f"lines the build left unbuilt: {left}")
            finally:
                engines.make = orig_make
        except BaseException:
            steps_path.write_text(raw0, encoding="utf-8")
            lines_path.write_text(lines_raw, encoding="utf-8")
            for p in made:
                p.unlink(missing_ok=True)
            print("cut_span: failed; the steps file, lines.json and the cache are as they were")
            raise
        print(f"0 of {n_lines} lines would be voiced")
        for k, v in out.items():                             # the build derives every line (Fable's L1)
            was_ = lines.get(k)
            if k != line_id and was_ != v:
                what = sorted(f for f in set(v) | set(was_ or {}) if (was_ or {}).get(f) != v.get(f))
                print(f"NOTE the build also changed {k} in lines.json: {', '.join(what)}")
        print(json.dumps({"written": str(mp3), "ellipsis_key": key2 if twin else None, **checked,
                          "decoded_lag_samples": lag}, indent=1))
        print(f"{line_id}: {old['key']} -> {key}, {new_meta['length_s']:.3f} s (was {old['length_s']:.3f} s)"
              + (f"; hooks fixed: {len(fixes)}" if fixes else ""))
        return 0
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main(sys.argv[1:]))
