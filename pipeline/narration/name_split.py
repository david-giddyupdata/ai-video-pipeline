"""W41's one-word part (job Q1): a name that is one word on screen, heard as two words with a gap between them.

W41 (VIDEO_RULES Part 1): "A name on screen is voiced as one name ... no pause inside a name (... "sumOver": each one
name) ... measured on the voice file"; its tail: "to build for a one-word name voiced as two ("sumOver" said "sum
over")". R653's name_gap (pipeline.edit.checks_r643) measures the gap between two words of a name of several words on
screen; this measures inside a name of one word on screen, the same way and against the same house value (NAME_GAP_S,
0.15 s). It lists, never stops. R680 (a dispatcher decision of 2026-12-05, not objected to): a one-word name voiced as
two words or more is listed with no gap over the limit too (David's note 85 heard 22's "sum over" as two words at
0.04 s); one voiced as one word (spoken "sumover", or joined by a hyphen) is listed only for a gap over the limit.

What is looked at: each word of a line's display text that is one name on screen (no space, hyphen, slash or digit,
three letters or more, not an abbreviation in capitals: an abbreviation is said letter by letter, W41's other half) and
that the spoken text voices
- as two words or more ("ifelse" said "if else", "PopTotal" "pop total", "visualDimensions" "visual dimensions",
  "PRE_FILTER" "pre-filter"), or
- as one word when the name is code-shaped (camelCase, a Pascal compound, a name with an underscore: "sumOver" voiced
  "sumover", which a voice may still split) or the voice's spelling joins pieces with a hyphen ("ifelse" voiced
  "if-else").
The display word is matched to the spoken words letter by letter (the display and spoken texts' letters aligned, so a
respelling the pronunciation file makes, "sumOver at" -> "sumover, at", can't pull in the next word); a word whose
letters don't all match (a number said in words, an abbreviation respelled) isn't measured.

How it is measured, on the voice itself (U2's measure, research/qs2027/U2/scripts/name_gaps.py, which found the
ifelse, PopTotal and PopPercent gaps David heard on 22): the clip in 10 ms frames; its speech level the 90th
percentile of the frames over -60 dB; a frame is quiet QUIET_UNDER_DB (30 dB) under that level; the gap is the longest
run of quiet frames between the name's first sound and its last, inside the aligner's times for its first and last
spoken words. As played (plan_findings), the frames are the parts the edit plays, with any beat it puts between two
parts inside the name counted as quiet, and a stretch it cuts left out. Word times: the forced aligner's cached
alignment (audio_cache/<key>.aligned.json, R227); a clip without one, or with one made from other audio, isn't
measured (nothing is aligned or voiced here, nothing is paid for).

Measured 2026-12-05. U2's figures for 22 (ifelse 0.35 s, PopTotal 0.19, PopPercent 0.18) were the pause after the name:
it read the engine's word times, whose end of "else." runs into the next sentence. Inside the names, on the aligner's
times: ifelse 0.16 s on its mp3 (0.15 on round 9's played WAV), PopTotal 0.08 to 0.12, PopPercent 0.05 to 0.11, the
recap's "sum over" 0.04 (David's note 85 heard "two words with a break" there: a split this measure doesn't see as
silence). 22's rounds 9 to 12 as played: 45 to 54 names a round, none over. The 31 qs27 videos' lines: 302 names, 3
over (2b drill p1.14 ifelse 0.16, 2b param_cf p4.04 ProfitThresholdControl 0.18, 3d rank_running p1.06b PopRank 0.20).

    measure(display, spoken, spoken_words, x, sr, parts=None)   [measurement dicts], every candidate, gap or not
    clip(key, display=None, audio=None, cache=CACHE)            measure() on a cached clip (its mp3 by default)
    plan_findings(run, plan, by_id=None, cache=CACHE)           findings for the line check's voice group, as played:
        finding("name_split", "W41 listed" | "W41 waived", t, what, ...): a step's "lint": {"W41": "<why>"} waives
    python -m pipeline.narration.name_split <exercise> [--all]  every line in its lines.json, measured on the cache
"""
import difflib
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

from pipeline.config import ROOT

CACHE = ROOT / "audio_cache"
FRAME_S = 0.01               # 10 ms frames
LEVEL_FLOOR_DB = -60.0       # frames over this make the clip's speech level ...
LEVEL_PCT = 90               # ... its 90th percentile
QUIET_UNDER_DB = 30.0        # a frame this far under the level is quiet (U2's measure)
CODE = re.compile(r"(?:[a-z]+(?:[A-Z][a-z0-9]*)+|[A-Z][a-z]+(?:[A-Z][a-z0-9]*)+|[A-Za-z]+(?:_[A-Za-z0-9]+)+)")
EDGE = "\"'“”‘’()[]{}<>,.;:!?*"


def limit():
    """The house value: R653's NAME_GAP_S (one value for a gap inside a name, of one word or several)."""
    from pipeline.edit.checks_r643 import NAME_GAP_S
    return NAME_GAP_S


# --------------------------------------------------------------------------------------------- which words
def _letters(text):
    return [(c.lower(), i) for i, c in enumerate(text) if c.isalpha()]


def names(display, spoken, spoken_words):
    """[(name, display char span, [spoken word dicts])] for each display word that is one name on screen and is voiced
    as two spoken words or more, or as one when it is code-shaped (the module's doc)."""
    dl, sl = _letters(display), _letters(spoken)
    sm = difflib.SequenceMatcher(None, [c for c, _ in dl], [c for c, _ in sl], autojunk=False)
    to_spoken = {}
    for a, b, size in sm.get_matching_blocks():
        for k in range(size):
            to_spoken[dl[a + k][1]] = sl[b + k][1]
    out = []
    for m in re.finditer(r"\S+", display):
        tok, c0 = m.group(0), m.start()
        lead = len(tok) - len(tok.lstrip(EDGE))
        tok = tok.strip(EDGE)
        if tok.endswith(("'s", "’s")):
            tok = tok[:-2]
        c0 += lead
        if len(tok) < 3 or not re.fullmatch(r"[A-Za-z_]+", tok) or (tok.isupper() and "_" not in tok):
            continue
        idx = [c0 + i for i, c in enumerate(tok) if c.isalpha()]
        if not all(i in to_spoken for i in idx):
            continue                                  # not every letter voiced as written: not measured
        s0, s1 = min(to_spoken[i] for i in idx), max(to_spoken[i] for i in idx) + 1
        if sum(c.isalpha() for c in spoken[s0:s1]) != len(idx):
            continue                                  # its letters scattered ("Superstore2. That's" said "two That's")
        ws = [w for w in spoken_words if w.get("char") and w["char"][0] < s1 and w["char"][1] > s0]
        if len(ws) >= 2 or (len(ws) == 1 and (CODE.fullmatch(tok) or re.search(r"[-_]", ws[0]["word"]))):
            out.append((tok, (c0, c0 + len(tok)), ws))
    return out


# --------------------------------------------------------------------------------------------- the sound
def samples(path):
    """A voice file as mono float samples and their rate: a WAV read as it is, anything else through ffmpeg at 16 kHz."""
    import numpy as np
    path = Path(path)
    if path.suffix.lower() == ".wav":
        import wave
        with wave.open(str(path)) as w:
            n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
            raw = w.readframes(n)
        dt = {1: np.uint8, 2: np.int16, 4: np.int32}[sw]
        x = np.frombuffer(raw, dtype=dt).astype(np.float64)
        x = (x - 128.0) / 128.0 if sw == 1 else x / float(np.iinfo(dt).max)
        return x.reshape(-1, ch).mean(axis=1), sr
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).astype(np.float64), 16000


def frames_db(x, sr):
    """The level of each 10 ms frame from the clip's start, in dB."""
    import numpy as np
    k = int(round(FRAME_S * sr))
    n = len(x) // k
    if n == 0:
        return np.zeros(0)
    seg = x[:n * k].reshape(n, k)
    return 20 * np.log10(np.sqrt((seg ** 2).mean(axis=1)) + 1e-9)


def quiet_frames(db):
    """Each frame quiet or not: QUIET_UNDER_DB under the clip's speech level."""
    import numpy as np
    loud = db[db > LEVEL_FLOOR_DB]
    level = float(np.percentile(loud, LEVEL_PCT)) if len(loud) else -20.0
    return db < level - QUIET_UNDER_DB


def _played(t0, t1, parts):
    """[(clip time a, clip time b, edit time at a)] of [t0, t1) as the edit plays it, in edit order; without parts, the
    clip as it is."""
    if not parts:
        return [(t0, t1, t0)]
    out = []
    for p in sorted(parts, key=lambda p: p["at"]):
        a, b = max(t0, p["in"]), min(t1, p["out"])
        if b > a:
            out.append((a, b, p["at"] + a - p["in"]))
    return out


def longest_quiet(quiet, t0, t1, parts=None):
    """(gap s, edit time it starts, clip time it starts) inside [t0, t1): the longest run of quiet frames between the
    first loud frame and the last, as played (a beat the edit puts between two parts counts as quiet, a cut stretch
    isn't heard). (0.0, None, None) when nothing of it is played."""
    seq = []                                          # (quiet?, edit time, clip time) per frame, in edit order
    end_at = None
    for a, b, at in _played(t0, t1, parts):
        if end_at is not None and at - end_at >= FRAME_S:                  # a beat put in between two parts
            seq += [(True, end_at + k * FRAME_S, None) for k in range(int(round((at - end_at) / FRAME_S)))]
        f0, f1 = int(a / FRAME_S + 1e-6), min(len(quiet), int(b / FRAME_S + 1e-6))
        seq += [(bool(quiet[f]), at + (f * FRAME_S - a), f * FRAME_S) for f in range(f0, f1)]
        end_at = at + (b - a)
    loud = [i for i, s in enumerate(seq) if not s[0]]
    if not loud:
        return 0.0, None, None
    best, best_i, run = 0, None, 0
    for i in range(loud[0], loud[-1] + 1):
        run = run + 1 if seq[i][0] else 0
        if run > best:
            best, best_i = run, i - run + 1
    if best_i is None:
        return 0.0, seq[loud[0]][1], seq[loud[0]][2]
    return round(best * FRAME_S, 3), seq[best_i][1], seq[best_i][2]


def measure(display, spoken, spoken_words, x, sr, parts=None):
    """[{"name", "spoken", "words": [(word, start, end)], "gap_s", "t": edit time of the gap (clip time without
    parts), "clip_s"}] for every one-word name voiced in pieces, gap or not (the module's doc)."""
    quiet = quiet_frames(frames_db(x, sr))
    out = []
    for name, (c0, c1), ws in names(display, spoken, spoken_words):
        t0, t1 = ws[0]["start"], ws[-1]["end"]
        if t1 <= t0:
            continue
        gap, at, clip_t = longest_quiet(quiet, t0, t1, parts)
        if at is None and gap == 0.0 and not _played(t0, t1, parts):
            continue                                  # the edit doesn't play it
        out.append({"name": name, "spoken": " ".join(w["word"] for w in ws), "words": [(w["word"], w["start"],
                    w["end"]) for w in ws], "gap_s": gap, "t": at, "clip_s": clip_t})
    return out


# --------------------------------------------------------------------------------------------- the cache
def alignment(key, cache=CACHE):
    """(spoken text, spoken words) from the clip's cached alignment, or None: none cached, or one made from other audio
    than the clip's mp3 now (its SHA-256 differs)."""
    p = Path(cache) / f"{key}.aligned.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    mp3 = Path(cache) / f"{key}.mp3"
    sha = (d.get("fields") or {}).get("audio_sha256")
    if mp3.exists() and sha and hashlib.sha256(mp3.read_bytes()).hexdigest() != sha:
        return None
    spoken = (d.get("fields") or {}).get("spoken_text")
    return (spoken, d.get("spoken_words") or []) if spoken else None


def clip(key, display=None, audio=None, cache=CACHE):
    """measure() on a cached clip: its display text (the meta's unless given), its alignment, its mp3 (or `audio`).
    None when it can't be measured (no alignment, or a stale one)."""
    al = alignment(key, cache)
    if al is None:
        return None
    if display is None:
        display = json.loads((Path(cache) / f"{key}.json").read_text(encoding="utf-8"))["display_text"]
    x, sr = samples(audio or Path(cache) / f"{key}.mp3")
    return measure(display, al[0], al[1], x, sr)


# --------------------------------------------------------------------------------------------- the line check
def said_as_meant(m):
    """R683 (David, 2026-12-05: "We can loosen that"): two kinds of one-word name are voiced in pieces by design, so
    R680's no-gap listing skips them: a name with an underscore, said as its words ("airport_code" "airport code",
    "PRE_AGG" "pre agg"), and a lowercase abbreviation spelled letter by letter, one spoken word a letter ("https",
    "txt"). A gap over NAME_GAP_S inside either is still listed (W41 as before)."""
    name = m["name"]
    if "_" in name:
        return True
    return name.islower() and len(m["words"]) == sum(c.isalpha() for c in name)


def plan_findings(run, plan, by_id=None, cache=CACHE):
    """W41's one-word part for the line check's voice group: each narration entry of an edit plan measured on the voice
    the plan plays (run/<src>, else the cached mp3), as played; a gap over NAME_GAP_S is listed at its edit time, and
    so is a name voiced as two words or more with no gap over it (R680). A step's "lint": {"W41": "<why>"} waives it
    (listed as "W41 waived"). Entries with no alignment are skipped."""
    from pipeline.edit.checks import finding
    lim, by_id, out = limit(), by_id or {}, []
    for n in plan.get("narration") or []:
        key = n.get("key") or n.get("audio_key")
        al = alignment(key, cache) if key else None
        if al is None:
            continue
        display = n.get("display_text")
        if display is None:
            meta = Path(cache) / f"{key}.json"
            display = json.loads(meta.read_text(encoding="utf-8")).get("display_text") if meta.exists() else None
        if not display:
            continue
        src = Path(run) / n["src"] if n.get("src") else None
        audio = src if src is not None and src.exists() else Path(cache) / f"{key}.mp3"
        if not audio.exists():
            continue
        x, sr = samples(audio)
        st = by_id.get(n.get("step")) or {}
        why = (st.get("lint") or {}).get("W41")
        for m in measure(display, al[0], al[1], x, sr, n.get("parts")):
            two = len(m["words"]) >= 2 and not said_as_meant(m)   # R680 (dispatcher, not objected to): voiced as
            if m["t"] is None or (m["gap_s"] <= lim and not two):   # two words is listed with no gap at all (note
                continue                              # 85's "sum over", 0.04 s); R683: not the two kinds said so by design
            if m["gap_s"] > lim:
                what = (f"{n.get('step')}: \"{m['name']}\" is one word on screen but is heard as \"{m['spoken']}\", "
                        f"with {m['gap_s']:.2f} s of silence inside it: W41, a one-word name is voiced as one name, no "
                        f"pause inside (over {lim} s); voice it again (one spelling for the voice), or cut the gap")
            else:
                what = (f"{n.get('step')}: \"{m['name']}\" is one word on screen but is voiced as {len(m['words'])} "
                        f"words, \"{m['spoken']}\" ({m['gap_s']:.2f} s of silence inside it, not over {lim} s): W41, a "
                        "one-word name is voiced as one name (R680: listed with no gap too, as David's note 85 heard "
                        "\"sum over\"); give the voice one spelling for it (a hyphen joins the words) and voice it again")
            what += f" (waived: {why})" if why else ""
            out.append(finding("name_split", "W41 waived" if why else "W41 listed", m["t"], what, step=n.get("step"),
                               name=m["name"], spoken=m["spoken"], gap_s=m["gap_s"], clip_s=m["clip_s"]))
    return out


# --------------------------------------------------------------------------------------------- by hand
def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    lines = json.loads((ROOT / "exercises" / args[0] / "lines.json").read_text(encoding="utf-8"))
    lim, over, unmeasured = limit(), 0, 0
    for lid, ln in lines.items():
        res = clip(ln["key"], ln.get("text")) if ln.get("key") else None
        if res is None:
            unmeasured += 1
            continue
        for m in res:
            hit = m["gap_s"] > lim
            over += hit
            if hit or "--all" in argv:
                print(f"  {'OVER' if hit else 'ok  '} {lid} {ln['key']} {m['name']!r} heard {m['spoken']!r}: "
                      f"{m['gap_s']:.2f} s at {m['clip_s']} s in the clip")
    print(f"{args[0]}: {over} over {lim} s; {unmeasured} line(s) not measured (no alignment, or a stale one)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
