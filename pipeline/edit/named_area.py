"""What a line is about, as an area: the on-screen boxes of the terms each narration line names (loop build 2).

For every narration line, the terms it names (checks.line_terms: its step's labels, quoted words, capitalised runs),
the numbers it says (a value read off the screen) and the words its step's `reads` lists are found by Windows OCR on
the recording itself (raw.mp4, upscaled 2x, no render, no camera), at the term's word (+0.3 s, as check_named reads)
and at its sentence's last 0.3 s (a tooltip or window that opens partway). Each hit is kept in recording pixels, so a
re-plan whose camera moves reuses it; the OCR is cached per take by source time (quantised to QUANT_S), so a warm
re-plan runs no ffmpeg and no OCR.

Three users:
- the planner's keep_clear (`subjects_for`): a caption keeps off what its line names while the sentence plays (hard:
  R182 and C2 say a caption never covers what its line is about; the boxes are words, so a hard one rarely blocks every
  spot, and where it does R557's split takes over, plan.split_blocked);
- `check_caption_named` (C2): a cue over a named term during its sentence is a stop naming a clear spot, or, where no
  spot is clear, R557's split;
- `check_named_size` (K7 named): a term that must be read is at least READ_FLOOR_PX tall at the framing of its word.

Which named terms must be read (the rule chosen from the blind reviews' K7/K11 stops on 05-D, written in DONE):
  1. a number the line says ("7 nulls", "0.162419", "3000"): a value read off the screen;
  2. a term quoted in the line, or one a reading verb leads into ("is", "reads", "named", "called", "set to");
  3. the step's own label when the step clicks or drags it (the click target the viewer must follow), or when a
     pointing word in the line picks it out ("this field", "that pill").
A capitalised term named in passing (a pane, a menu named as a place) is measured and listed under READ_AIM_PX, never
a stop. A term on screen in more than MAX_HITS places is skipped (OCR can't tell which one the line means).

The cache: tests and the build keep it under research/loop_speed/build2/scratch/ocr_cache/; production keeps it in
the run's own folder, runs/<run>/named_ocr/<run>_ocr.json (written by the precheck and the planner, never by a
reviewer), the way changes.npz is kept there.
"""
import json
import math
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from pipeline.config import tool
from pipeline.edit import camera as cam
from pipeline.edit import sentences
from pipeline.narration import timing

QUANT_S = 0.2                # source seconds: a frame read at s stands for s +- 0.1 (the cache's key)
UPSCALE = 2                  # Windows OCR reads 11-13 px interface text far better at 2x (boxes divided back)
MAX_HITS = 3                 # a term on screen in more places than this is ambiguous: skipped
NAME_LEAD_S = 0.3            # as checks.NAME_LEAD_S
KEEP_PAD = 16                # px (output) round a named box in the planner's keep-out, as keep_clear's other boxes
COVER_SAMPLES = 2            # a cue over a term at this many 0.2 s samples in a row covers it (as checks_r52x)
MIN_SRC_PX = 5               # an OCR box under this tall in the recording is noise
NUMBER = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?%?)(?![\w])")
YEAR = re.compile(r"(?:19|20)\d\d")   # a year said ("in 2020") is a date, not a value read off the screen
PLACE_AFTER = re.compile(r"^\s+(?:dialog|window|page|wizard|editor)\b", re.I)   # "an Open dialog": the place is
# named, and the word itself may be any button on it (01-A: the dialog's Open button under the caption)
READ_REGION = re.compile(r"\b(?:equation|formula|tooltip)\b[^.;]*?\b(?:says|shows|reads|gives)\b"
                         r"|\b(?:says|shows|reads|gives)\b[^.;]*?\b(?:equation|formula)\b", re.I)
VALUE_WORD = re.compile(r"\d\.\d{2,}")   # what such a line reads: a decimal with two or more places ("0.162419")
OPENS = re.compile(r"\b(?:opens?|appears?|pops? up|drops? down|comes? up)\b", re.I)
LABEL_FLOOR = 14             # px: a click target's label or a term a reading verb leads into (K7, R198's 14 px)
PRODUCT = {"tableau", "tableau desktop", "tableau public", "excel", "microsoft"}   # the product's own name
READ_LEAD = re.compile(r"\b(?:is|are|reads|read|named|called|set to|says|shows)\s+(?:the\s+)?[\"“]?$", re.I)


class OcrCache:
    """OCR words of the recording's frames, by quantised source time, in recording px: {key: [(t, x, y, w, h)]}.
    Build 2c (Fable 2b #7): the cache holds the recording it was read from (VIDEO_KEY: raw.mp4's size and mtime); a
    rewritten raw.mp4 (s1_report rerun, s1 --resume) starts it afresh. A cache from before 2c (no VIDEO_KEY) is kept
    only when written after raw.mp4 was. A write that fails is said (stats["write_error"]), never swallowed."""

    VIDEO_KEY = "_video"

    def __init__(self, run, cache_dir, video="raw.mp4"):
        self.run, self.video = Path(run), video
        self.path = Path(cache_dir) / f"{Path(run).name}_ocr.json"
        self.stats = {"hit": 0, "read": 0}
        try:
            st = (self.run / video).stat()
            self.sig = f"{st.st_size}:{st.st_mtime_ns}"
        except OSError:
            st, self.sig = None, None
        data = {}
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}
        had = data.pop(self.VIDEO_KEY, None)
        if had != self.sig and not (had is None and st is not None and self.path.exists()
                                    and self.path.stat().st_mtime_ns > st.st_mtime_ns):
            if data:
                self.stats["stale"] = len(data)           # another recording's frames: read again
            data = {}
        self.data = data

    @staticmethod
    def key(s):
        return f"{round(s / QUANT_S) * QUANT_S:.1f}"

    def words(self, src_times):
        """{key: words} for every source time, reading only the keys not cached (one ffmpeg per frame, one OCR call)."""
        want = sorted({self.key(s) for s in src_times})
        miss = [k for k in want if k not in self.data]
        self.stats["hit"] += len(want) - len(miss)
        if miss:
            from pipeline.edit import linecheck as lc
            tmp = Path(tempfile.mkdtemp(prefix="named_ocr_"))
            try:
                for i, k in enumerate(miss):
                    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", k, "-i", str(self.run / self.video),
                                    "-frames:v", "1", "-vf", f"scale=iw*{UPSCALE}:ih*{UPSCALE}:flags=lanczos",
                                    str(tmp / f"k{i:04d}.png")], check=True)
                got = lc.ocr(tmp)
                for i, k in enumerate(miss):
                    self.data[k] = [(w[0], w[1] / UPSCALE, w[2] / UPSCALE, w[3] / UPSCALE, w[4] / UPSCALE)
                                    for w in got.get(f"k{i:04d}.png", [])]
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
            self.stats["read"] += len(miss)
            self.save()
        return {k: self.data[k] for k in want}

    def save(self):
        """Write the cache through a temp file of this process's own (two processes on one run never share one)."""
        import os
        import uuid
        tmpf = self.path.with_name(f"{self.path.stem}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmpf.write_text(json.dumps({**self.data, self.VIDEO_KEY: self.sig}), encoding="utf-8")
            tmpf.replace(self.path)
        except OSError as e:                              # said in the plan's notes (plan.named_subjects)
            self.stats["write_error"] = f"{type(e).__name__}: {str(e)[-120:]}"
            try:
                tmpf.unlink()
            except OSError:
                pass


def cache_dir(run_dir):
    """Where a take's OCR cache lives: AIDV_NAMED_OCR_CACHE (tests, the build, plan-try: scratch) or the run's own
    named_ocr/ folder (production)."""
    import os
    env = os.environ.get("AIDV_NAMED_OCR_CACHE")
    return Path(env) if env else Path(run_dir) / "named_ocr"


def src_at(segs, t):
    seg = segs[0]
    for s in segs:
        if s["t"] <= t:
            seg = s
    return seg["src_t"] if seg["type"] == "hold" else seg["src_in"] + (t - seg["t"]) * seg["speed"]


def must_read(term, kind, sent, off, step):
    """The rule above: True when a viewer must be able to read the term (a K7 named stop under the floor)."""
    if kind in ("number", "reads", "quoted"):
        return True
    if READ_LEAD.search(sent[:off]):
        return True
    from pipeline.edit import checks as ck
    act = (step.get("action") or {}).get("type")
    labels = (step.get("narration") or {}).get("labels") or []
    if kind == "label" and act in ("click", "drag", "double_click", "right_click") and term == (labels[0] if labels
                                                                                                  else None):
        return True
    if kind == "label" and any(m.start() <= off <= m.end() + 2 for m in ck.POINTING.finditer(sent)):
        return True
    return False


def line_jobs(narration, by_id, ignore=()):
    """[{step, term, kind, t, s0, s1, sent, off, read}] for every mention of a named term, number or `reads` word."""
    from pipeline.edit import checks as ck
    ign = {x.lower() for x in ignore} | ck.NAMED_IGNORE | PRODUCT
    jobs = []
    for n in narration:
        meta = timing.of(n)
        text, ws = meta["display_text"], meta["words"]
        if not ws:
            continue
        parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n.get("audio_s", n.get("length", 0))}]
        at = lambda o, parts=parts, n=n: next((p["at"] + o - p["in"] for p in reversed(parts) if p["in"] <= o + 1e-6),
                                              n["start"] + o)
        cuts = [b["after"] for b in sentences.breaks(text, ws)] + [len(ws) - 1]
        spans, a = [], 0
        for z in cuts:
            if z < a:
                continue
            spans.append((ws[a]["char"][0], ws[z]["char"][1], at(ws[a]["start"]), at(ws[z]["end"])))
            a = z + 1
        step = by_id.get(n["step"]) or {}
        labels = (step.get("narration") or {}).get("labels") or []
        terms = {t: ("label" if t in labels else "quoted" if re.search(r"[\"“]" + re.escape(t), text) else "term")
                 for t in ck.line_terms(text, labels)}
        for t in list(terms):                         # a word inside a longer named term is that term
            if terms[t] == "term" and any(t != o and t.lower() in o.lower() for o in terms):
                terms.pop(t)
        for m in NUMBER.finditer(text):
            v = m.group(1).rstrip(",")
            if YEAR.fullmatch(v):
                continue
            if sum(ch.isdigit() for ch in v) >= 1 and not any(v in t for t in terms):
                terms.setdefault(v, "number")
        for r in step.get("reads") or []:
            terms.setdefault(r, "reads")
        for sp in spans:                              # "The equation says ...": the values it reads off the screen
            # a video's named_ignore can name this job too (stage 3 job A: 05-A p2.16's "Tableau shows it because
            # the formula already adds up" reads no values; READ_REGION matched it and measured the table's decimals)
            if READ_REGION.search(text[sp[0]:sp[1] + 1]) and "the values the line reads" not in ign:
                jobs.append({"step": n["step"], "term": "the values the line reads", "kind": "region",
                             "t": round((sp[2] + sp[3]) / 2, 2), "s0": round(sp[2], 2), "s1": round(sp[3], 2),
                             "l0": round(n["start"], 2), "l1": round(n["start"] + n.get("length", 0), 2),
                             "sent": text[sp[0]:sp[1] + 1], "off": 0, "read": True})
        for term, kind in terms.items():
            if term.lower() in ign:
                continue
            pat = re.escape(term) if kind != "reads" else re.escape(term.split()[0])
            for mm in re.finditer(r"(?<!\w)" + pat + r"(?!\w)", text):
                w = next((x for x in ws if x["char"][0] <= mm.start() < x["char"][1] + 1), None)
                sp = next((s for s in spans if s[0] <= mm.start() <= s[1]), spans[-1])
                if w is None:
                    continue
                sent, off = text[sp[0]:sp[1] + 1], mm.start() - sp[0]
                if kind in ("term", "label") and PLACE_AFTER.match(text[mm.end():]):
                    continue                          # "an Open dialog": the dialog is the subject (wholes, results)
                jobs.append({"step": n["step"], "term": term, "kind": kind, "t": round(at(w["start"]) + NAME_LEAD_S, 2),
                             "s0": round(sp[2], 2), "s1": round(sp[3], 2), "sent": sent, "off": off,
                             "l0": round(n["start"], 2), "l1": round(n["start"] + n.get("length", 0), 2),
                             "read": must_read(term, kind, sent, off, step)})
            if kind == "reads" and not any(j["term"] == term and j["step"] == n["step"] for j in jobs):
                s0, s1 = n["start"], n["start"] + n.get("length", 0)   # a `reads` word the line doesn't say
                jobs.append({"step": n["step"], "term": term, "kind": kind, "t": round((s0 + s1) / 2, 2),
                             "s0": s0, "s1": s1, "l0": s0, "l1": s1, "sent": "", "off": 0, "read": True})
    return jobs


def areas(run, narration, segs, by_id, cache_dir, ignore=(), cache=None):
    """Each mention with its boxes in recording px and their heights: [job + {boxes: [(x0, y0, x1, y1)], at: [t]}].
    Two frames a mention: its word and its sentence's last 0.3 s."""
    from pipeline.edit import checks as ck
    jobs = line_jobs(narration, by_id, ignore)
    cache = cache or OcrCache(run, cache_dir)
    for j in jobs:
        j["at"] = sorted({j["t"], round(max(j["t"], j["s1"] - 0.3), 2)})
        j["src"] = [src_at(segs, t) for t in j["at"]]
    got = cache.words([s for j in jobs for s in j["src"]])
    out = []
    for j in jobs:
        boxes = []
        for t, s in zip(j["at"], j["src"]):
            if j["kind"] == "region":                 # the decimals on screen while the line reads them
                hs = [(w[1], w[2], w[1] + w[3], w[2] + w[4]) for w in got[OcrCache.key(s)] if VALUE_WORD.search(w[0])]
                boxes += [(t, tuple(round(v, 1) for v in h)) for h in hs if h[3] - h[1] >= MIN_SRC_PX]
                continue
            hs = [h for h in ck.find_on_screen(j["term"], got[OcrCache.key(s)]) if h[3] - h[1] >= MIN_SRC_PX]
            if hs and len(hs) <= MAX_HITS:
                boxes += [(t, tuple(round(v, 1) for v in h)) for h in hs]
        if boxes:
            out.append(dict(j, boxes=boxes))
    return out, cache


def subjects_for(items, pad=0):
    """The planner's keep_clear subjects: (t0, t1, recording box) for the whole line each term is named in (hard;
    R182 keeps a line's target and marks clear for the whole line, and 05-B r2's stop was the cue after the
    sentence naming "Row Level", over that title while the same line went on about its rows)."""
    seen, out = set(), []
    for it in items:
        for _, b in it["boxes"]:
            k = (it["l0"], it["l1"], b)
            if k not in seen:
                seen.add(k)
                out.append((it["l0"], it["l1"], (b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad)))
    return out


# --------------------------------------------------------------------------------------------- the checks
def _finding(check, rule, t, what, **more):
    from pipeline.edit.checks import finding
    return finding(check, rule, t, what, **more)


def check_caption_named(plan, items, run=None):
    """C2 (R182, R557): a cue over a term its line names, while that line plays, sampled every 0.2 s
    through the camera (COVER_SAMPLES in a row). A stop naming a clear spot (checks_r52x's spots: the planner's nine,
    three and four lines at the sides, clear of the planner's own keep-out and of every named term), or, where none
    is clear, R557's split: two shorter cues on two lines each. Build 2c (Fable 2b #6, #8, #14): sampled as the
    planner reads the view (plan.check_times: at rest, and a long move's middle); the free spot by the planner's
    measure with the run's blank test (planner_clear(plan, run)); the split named only where the planner's own halves
    (plan.split_cut, half_spots: SPLIT_MIN_S, two lines) each find a clear spot, and then listed, not a stop (the
    planner splits by itself; a round file has no key for it)."""
    from pipeline.edit.checks import cue_box, tc
    from pipeline.edit.checks_r52x import caption_spots_r521, planner_clear
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    settings = plan["settings"]["captions"]
    style = dict(settings, **plan["captions"].get("style", {}))
    lines = [(n["start"], n["start"] + n["length"], n["step"]) for n in plan["narration"]]
    ov = lambda a, b: min(a[2], b[2]) - max(a[0], b[0]) > 0 and min(a[3], b[3]) - max(a[1], b[1]) > 0
    scr = lambda t, b: (*cam.to_screen(keys, t, (b[0], b[1]), W, H), *cam.to_screen(keys, t, (b[2], b[3]), W, H))
    inview = lambda b: b[2] > 0 and b[0] < W and b[3] > 0 and b[1] < H
    from pipeline.edit import plan as planner
    try:
        ok_for = planner_clear(plan, run)
    except Exception:
        ok_for = lambda c: (lambda sp: True)
    out = []
    for c in plan["captions"]["cues"]:
        steps = {s for l0, l1, s in lines if l0 < c["end"] and c["start"] < l1}
        mine = [it for it in items if it["step"] in steps and it["l0"] < c["end"] and c["start"] < it["l1"]]
        if not mine:
            continue
        ts_c = planner.check_times(keys, c["start"], c["end"], 0.2)

        def covers(cb, first_only=True, ts=ts_c):
            hits = []
            for it in mine:
                for _, b in it["boxes"]:
                    run_ = 0
                    for t, tv, seen in ts:            # tv: the view at rest; seen: a long move's middle
                        if not it["l0"] <= t <= it["l1"]:
                            run_ = run_ if seen else 0
                            continue
                        sb = scr(tv, b)
                        if inview(sb) and ov(cb, sb):
                            run_ += 1
                            if run_ >= COVER_SAMPLES or seen:
                                hits.append((it, t if seen else t - 0.2 * (COVER_SAMPLES - 1), sb))
                                break
                        elif not seen:
                            run_ = 0
                    if hits and first_only:
                        return hits
            return hits
        cb = cue_box(c, style)
        hits = covers(cb)
        if not hits:
            continue
        it, t, sb = hits[0]
        if c.get("caption_override"):
            out.append(_finding("named_area", "C2 named listed", t, f"the caption \"{' '.join(c['text'].split())[:50]}\""
                                f" ({c['pos']['where']}, {tc(c['start'])}, David's own corner) covers \"{it['term']}\","
                                f" which {it['step']} names (R521)", cue_start=c["start"], step=it["step"],
                                term=it["term"]))
            continue
        ok = ok_for(c)
        free = None
        for sp in caption_spots_r521(c["text"], settings, (W, H)):
            if sp[0] == c["pos"]["where"] and sp[5] == c["text"]:
                continue
            if ok(sp) and not covers((sp[1], sp[2], sp[1] + sp[3], sp[2] + sp[4])):
                free = f"{sp[0]} ({sp[5].count(chr(10)) + 1} lines)"
                break
        flat = " ".join(c["text"].split())
        split = None
        if not free:                                  # R557 as the planner splits (Fable 2b #8): its own halves,
            got = []                                  # each on two lines and SPLIT_MIN_S long, each with a spot
            for txt, h0, h1 in planner.split_cut(c) or ():   # clear of the term and by the planner's measure
                h = dict(c, text=txt, start=h0, end=h1)
                ok_h = ok_for(h)
                hts = planner.check_times(keys, h0, h1, 0.2)
                sp = next((sp for sp in planner.half_spots(txt, settings, (W, H))
                           if ok_h(sp) and not covers((sp[1], sp[2], sp[1] + sp[3], sp[2] + sp[4]), ts=hts)), None)
                if not sp:
                    got = None
                    break
                got.append(f'"{txt[:40]}" {sp[0]}')
            split = ("split the line's caption in two cues of two lines each (R557): " + ", then ".join(got)
                     if got else None)
        if not free:                                  # nowhere clear: listed, naming the split where the planner's
            out.append(_finding("named_area", "C2 named listed", t, f"the caption \"{flat[:50]}\" "   # would clear
                                f"({c['pos']['where']}, {tc(c['start'])}) covers \"{it['term']}\", which "   # it (R521's
                                f"{it['step']} names; no spot clears it" + (f"; {split}" if split else   # partial cover)
                                                                           " and no R557 split does"),
                                cue_start=c["start"], step=it["step"], term=it["term"], split=split))
            continue
        out.append(_finding("named_area", "C2 named", t, f"the caption \"{flat[:50]}\" "
                            f"({c['pos']['where']}, {tc(c['start'])}) covers \"{it['term']}\", which {it['step']} "
                            f"names, at {tuple(round(v) for v in sb)}; clear: {free}",
                            cue_start=c["start"], step=it["step"], term=it["term"], free=free, fix=free))
    return out


def check_caption_opens(plan):
    """C2 (R477's read-ahead, R557; 05-D r5 03:31: a bottom-left caption over the Trend Lines Options window as it
    opened, the right third empty): a cue over what its own line says opens ("the window opens", "a menu appears"),
    the regions the planner recorded changing under it (caption_keep_out.changes), by more than OPENS_SHARE of the
    cue or of the region, through the camera. A stop naming a clear spot (clear of that region too), else R557's
    split where the line has a natural break, else listed."""
    from pipeline.edit.checks import cue_box, tc
    from pipeline.edit.checks_r52x import caption_spots_r521, planner_clear
    from pipeline.edit.plan import SPLIT_AT, SPLIT_MIN_CHARS, changes_for   # build 2d: a half's by its cue
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    settings = plan["settings"]["captions"]
    style = dict(settings, **plan["captions"].get("style", {}))
    changes = {}
    for c0, c1, t_, b, share in (plan.get("caption_keep_out") or {}).get("changes") or []:
        changes.setdefault((round(c0, 3), round(c1, 3)), []).append((t_, b))
    says = {}
    for n in plan["narration"]:
        try:
            says[n["step"]] = (n["start"], n["start"] + n["length"], bool(OPENS.search(timing.of(n)["display_text"])))
        except Exception:
            pass
    scr = lambda t, b: (*cam.to_screen(keys, t, (b[0], b[1]), W, H), *cam.to_screen(keys, t, (b[2], b[3]), W, H))
    inter = lambda a, b: max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    area = lambda a: max(1.0, (a[2] - a[0]) * (a[3] - a[1]))
    try:
        ok_for = planner_clear(plan)
    except Exception:
        ok_for = lambda c: (lambda sp: True)
    out = []
    for c in plan["captions"]["cues"]:
        if not any(l0 < c["end"] and c["start"] < l1 and o for l0, l1, o in says.values()):
            continue
        ts = lambda t_: (max(c["start"], t_), (c["start"] + c["end"]) / 2, c["end"] - 0.05)   # the camera may move
        regs = [scr(t, b) for t_, b in changes_for(changes, c["start"], c["end"]) for t in ts(t_)
                if t >= t_]                                   # (05-D r5: zoomed onto the window after it opened)
        cb = cue_box(c, style)
        hit = next((r for r in regs if inter(cb, r) > OPENS_SHARE * min(area(cb), area(r))), None)
        if hit is None:
            continue
        flat = " ".join(c["text"].split())
        if c.get("caption_override"):
            out.append(_finding("named_area", "C2 opens listed", c["start"], f"the caption \"{flat[:50]}\" "
                                f"({c['pos']['where']}, {tc(c['start'])}, David's own corner) is over what its line "
                                "says opens", cue_start=c["start"]))
            continue
        ok, free = ok_for(c), None
        for sp in caption_spots_r521(c["text"], settings, (W, H)):
            bx = (sp[1], sp[2], sp[1] + sp[3], sp[2] + sp[4])
            if (sp[0], sp[5]) != (c["pos"]["where"], c["text"]) and ok(sp) and not any(
                    inter(bx, r) > 0 for r in regs):
                free = f"{sp[0]} ({sp[5].count(chr(10)) + 1} lines)"
                break
        cuts = [m for m in SPLIT_AT.finditer(flat) if SPLIT_MIN_CHARS <= m.start() and len(flat) - m.end() >= SPLIT_MIN_CHARS]
        can_split = False
        if cuts and not free:                         # R557 only where each two-line half fits clear of the region
            m = min(cuts, key=lambda m_: abs(m_.start() - len(flat) / 2))
            halves = (flat[:m.start() + 1].strip(), flat[m.end():].strip())
            fits = lambda txt: any(not any(inter((sp[1], sp[2], sp[1] + sp[3], sp[2] + sp[4]), r) > 0 for r in regs)
                                   for sp in caption_spots_r521(txt, dict(settings, max_chars=math.ceil(len(txt) / 2) + 2,
                                                                          off_centre_max_chars=math.ceil(len(txt) / 2) + 2,
                                                                          off_centre_max_lines=2), (W, H)))
            can_split = all(fits(h) for h in halves)
        rule = "C2 opens" if free or can_split else "C2 opens listed"
        fix = free or ("split the line's caption in two cues of two lines each (R557)" if can_split else None)
        out.append(_finding("named_area", rule, c["start"], f"the caption \"{flat[:50]}\" ({c['pos']['where']}, "
                            f"{tc(c['start'])}) covers what its line says opens, at {tuple(round(v) for v in hit)}; "
                            + (f"clear: {free}" if free else fix or "no spot clears it and no natural break"),
                            cue_start=c["start"], free=free, fix=fix))
    return out


OPENS_SHARE = 0.25           # C2 opens: the cue covers this share of itself or of the region that opened


def zoom_to_pass(src_h, floor, level=None, cap=2.6):
    """The least camera zoom (to 0.05) at which a term src_h recording px tall is floor px on screen; None past cap."""
    z = math.ceil(floor / max(src_h, 0.1) * 20 - 1e-9) / 20
    return round(max(z, 1.0), 2) if z <= cap else None


STATUS_DOCS = ("docs/VIDEO_STATUS.md", "docs/VIDEO_STATUS_TABLEAU.md")
RUN_NAME = re.compile(r"\b[a-z0-9]+_\d{8}_[a-z0-9_]*?take\d+\b")   # a take's run folder (tj105a_20261111_full_take02)
NOT_YET = re.compile(r"\bround\b|\bof\s+\d|\bpending\b|\bpartly\b", re.I)   # build 4a: words a pass doesn't have
APPROVED = ("**Complete", "**Passed")                 # a tracker row's status cell, as David's pass is written there
EX_NAME = re.compile(r"exercises/([A-Za-z0-9_]+)")   # an exercise folder a row's first cell names


def patch_takes(masters, exercises=None):
    """R680, job Q3 item 6: the takes of the patches declared for these exercises. A patch folder's video.json says
    which video it patches (`patch_of`, a folder under exercises/) and holds its take (`run`); a patched video's
    passed row names its master take and the patch's. A patch of itself, or a `run` that isn't a take's name, gives
    nothing."""
    root = Path(exercises) if exercises else Path(__file__).resolve().parents[2] / "exercises"
    out = set()
    for vj in sorted(root.glob("*/video.json")):
        try:
            j = json.loads(vj.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        of, run = (j.get("patch_of"), j.get("run")) if isinstance(j, dict) else (None, None)
        if (isinstance(of, str) and of.strip() in masters and of.strip() != vj.parent.name
                and isinstance(run, str) and RUN_NAME.fullmatch(run.strip())):
            out.add(run.strip())
    return out


def own_takes(masters, exercises=None):
    """Job Q3 (the R108 review's F3): the takes these exercises' own video.json files name (`run`, a take's name), the
    patches among them (a video.json with `patch_of`) left out."""
    root = Path(exercises) if exercises else Path(__file__).resolve().parents[2] / "exercises"
    out = set()
    for m in masters:
        try:
            j = json.loads((root / m / "video.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        run = j.get("run") if isinstance(j, dict) and not j.get("patch_of") else None
        if isinstance(run, str) and RUN_NAME.fullmatch(run.strip()):
            out.add(run.strip())
    return out


def approved_run(run, docs=None, exercises=None):
    """Loop build 2d (Fable 2c #4): David approved this run's video: a row of the trackers (docs/VIDEO_STATUS.md,
    docs/VIDEO_STATUS_TABLEAU.md; R471) names the run's folder (its final's or review file's path) and its status cell,
    the third, starts **Complete or **Passed (both trackers write a pass that way: "**Complete** (R535 ...)",
    "**Passed whole** (R545 ...)"). A video on a new take is not approved until its row names that take. A tracker
    that can't be read: not approved (the stop stands).
    R680 (job Q3 item 6): a patched video's passed row names its master take and the takes of the patches declared
    for it (`patch_takes` of the exercises its first cell names): each of those takes is approved, so long as at most
    one take on the row is not a declared patch's (build 4a's row naming two takes of one video still approves
    neither), and, where the master's own video.json names its take, that one is it (`own_takes`). `exercises`: the
    folder of exercise folders (tests).
    Job Q3: the run's name must stand in the row as a name of its own, not inside a longer word, and in a row that
    names no take (RUN_NAME) only as a run folder in a path (`runs/<name>`, `runs\\<name>`): such a row once approved
    any name it merely contained ("t", "run": the r366 tests' made-up run read as passed).
    """
    name = Path(run).name
    if not name:
        return False
    whole = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])")
    folder = re.compile(r"(?<![A-Za-z0-9_])runs[\\/]" + re.escape(name) + r"(?![A-Za-z0-9_])")   # not reruns/, _runs/
    root = Path(__file__).resolve().parents[2]
    for d in docs or [root / x for x in STATUS_DOCS]:
        try:
            text = Path(d).read_text(encoding="utf-8")
        except OSError:
            continue
        for line in text.splitlines():
            if not line.startswith("|") or not whole.search(line):
                continue
            cells = [x.strip() for x in line.strip().strip("|").split("|")]
            runs = set(RUN_NAME.findall(line))            # build 4a (2d's note 3): a row naming two takes approves
            bold = cells[2].split("**")[1] if len(cells) > 2 and cells[2].count("**") >= 2 else ""   # neither, and a
            if not (len(cells) > 2 and cells[2].startswith(APPROVED)   # "**Passed round 2 of 3**" is not a pass
                    and not NOT_YET.search(bold)):
                continue
            if runs == {name} or (not runs and folder.search(line)):   # a row naming no take: the run's folder
                return True                                             # in a path (runs/<name>), as documented
            if name in runs:                               # R680: a master take with its declared patches' takes
                masters = set(EX_NAME.findall(cells[0]))
                others = runs - patch_takes(masters, exercises)
                own = own_takes(masters, exercises)
                if len(others) <= 1 and (not own or others <= own):
                    return True
    return False


def check_named_size(plan, items, floor=20, aim=26, approved=False):
    """K7 named (K7, K11; R336's floor): every term a line names that must be read (must_read above) is at least
    `floor` px tall in the output at the framing of its word: its OCR box height in the recording times the camera's
    zoom then. A stop names the step, the term, its height and the zoom that would pass. A term under `floor` that
    needn't be read, or a must-read one under `aim`, is listed. Judged at its tallest frame (its word, its sentence's
    end): a window that opens partway is read where it is open. One finding per step and term."""
    from pipeline.edit.checks import tc
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    level = (plan["settings"].get("zoom") or {}).get("level") or 1.35
    best = {}
    for it in items:
        for t, b in it["boxes"]:
            k = cam.cam_at(keys, t, W, H)[0] if keys else 1.0
            if not (b[2] > 0 and b[0] < 99999):
                continue
            sx0, sy0 = cam.to_screen(keys, t, (b[0], b[1]), W, H) if keys else (b[0], b[1])
            sx1, sy1 = cam.to_screen(keys, t, (b[2], b[3]), W, H) if keys else (b[2], b[3])
            if not (sx1 > 0 and sx0 < W and sy1 > 0 and sy0 < H):
                continue                              # out of view at that framing: not judged here
            h = (b[3] - b[1]) * k
            key = (it["step"], it["term"])
            if key not in best or h > best[key][0]:
                best[key] = (h, t, k, b[3] - b[1], it)
    out = []
    from pipeline.edit import m07
    from pipeline.edit import zoom
    r565 = m07.on()                                   # R565 (loop build 5c, 5b's hand-off): one 20 px floor, labels too
    recs = plan.get("named_zoom") if zoom.b5c_on() else None
    for (step, term), (h, t, k, src_h, it) in sorted(best.items(), key=lambda kv: kv[1][1]):
        fl = floor if r565 or it["kind"] in ("number", "reads", "quoted", "region") else min(floor, LABEL_FLOOR)   # K11 for a value
        h = round(h, 1)                               # 19.96 px is 20 (OCR boxes are whole recording px x zoom)
        if h >= aim - 0.5 or (not it["read"] and h >= floor - 0.5) or (it["read"] and fl < floor and h >= floor - 0.5):
            continue
        z = zoom_to_pass(src_h, fl if h < fl - 0.5 else (floor if h < floor - 0.5 else aim), level)
        stop = it["read"] and h < fl - 0.5
        passed = stop and approved                    # build 2d (Fable 2c #4): text David passed at this size is
        stop = stop and not approved                  # listed on his approved video (approved_run), a stop elsewhere
        split = None                                  # R565 (loop build 5c): what the planner can't reach is listed
        if stop and recs is not None and it["kind"] != "region":   # (pipeline.edit.zoom.named_beats' records)
            rec = zoom.named_split(recs, step, term, t)
            split = (("the planner's OCR found no box for it at its word" if rec is None else rec.get("why"))
                     if (rec is None and not zoom.b5c_on()) or (rec is not None and rec.get("result") in (
                         "whole", "unreachable")) else None)   # loop build 5e (finding 4): a read term unfound,
            #                                                    or held by another beat's shot, stops
            stop = split is None
        rule = "K7 named" if stop else ("K7 named aim" if it["read"] and h >= floor - 0.5 else "K7 named listed")
        out.append(_finding("named_area", rule, t, f"{step} names \"{term}\" ({it['kind']}), {h:.0f} px tall at "
                            f"{k:.2f}x ({tc(t)}): under the {fl if stop else floor if h < floor - 0.5 else aim} px "
                            + ("floor" if stop or h < floor - 0.5 else "aim") + (f"; a zoom of {z:.2f}x would pass" if z else
                                                                   "; no zoom up to 2.6x passes: a closer framing")
                            + ("" if it["read"] else " (named in passing: listed)")
                            + (f" (listed, R565: {split})" if split else "")
                            + (" (listed: David approved this video's final, docs/VIDEO_STATUS*.md)" if passed else ""),
                            step=step, term=term, px=round(h, 1), zoom=k, fix=(f"zoom {z:.2f}x" if z else None),
                            stop=stop))
    return out


def run_checks(run, plan, by_id, cache_dir, floor=20, aim=26):
    """Both checks on a built plan (the precheck's and the line check's entry): (findings, items, cache stats)."""
    ignore = (plan["settings"].get("checks") or {}).get("named_ignore", [])
    items, cache = areas(run, plan["narration"], plan["segments"], by_id, cache_dir, ignore)
    return (check_caption_named(plan, items, run) + check_caption_opens(plan)
            + check_named_size(plan, items, floor, aim, approved=approved_run(run)),   # build 2d (Fable 2c #4)
            items, cache.stats)


def is_stop(f):
    return f.get("stop", True) and not f["rule"].endswith((" listed", " aim"))


def precheck_lints(run, plan, doc):
    """The precheck's entries (tools/overlay_review.py precheck; round_lints' shape: kind, rule, tc, step, what, fix,
    stop), so the round file carries each with its fix (a clear spot, a split, a zoom). Never stops the precheck
    itself on a fault of its own: a "not run" entry is listed."""
    try:
        found, _, st = run_checks(run, plan, {s["id"]: s for s in doc["steps"]}, cache_dir(run))
    except Exception as e:
        return [{"kind": "named_area", "rule": "C2/K7 named not run", "tc": None, "step": None,
                 "what": f"named-area checks not run: {type(e).__name__}: {str(e)[-200:]}", "fix": None, "stop": False}]
    return [{"kind": "named_area", "rule": f["rule"], "tc": f.get("tc"), "step": f.get("step"), "what": f["what"],
             "fix": f.get("fix"),
             "stop": is_stop(f)} for f in found]
