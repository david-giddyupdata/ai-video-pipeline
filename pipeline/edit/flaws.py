"""Recording flaws the edit would show (X1, P9; R173; R267 round 2, docs/ROUND2_qs1b.md fix H), measured on the
recording as the plan plays it. Run by `pipeline.edit.checks` (--only=flaws), so by the line check too.

  typed   P9  at the end of each typing step, its field read (OCR) against the text typed: a field that scrolled or
              clipped it fails (round 1: S3's tab name reading "Union" for S3Union, Athena's ".thena")
  errors  X1  error words (ERROR_WORDS) that appear after an action in what the edit shows, inside the camera's view,
              and weren't on screen before it (round 1: S3's "Column not found" / "Unknown" flash at save)

The pictures read are the frames the plan shows (its segments: a cut or a step's `drop` leaves frames out), each with
the plate of every correction (R173, `runs/<id>/corrections.json` through plan.correction_spans) that covers that edit
frame pasted in its box, as Premiere and the proxy draw it. So a flaw a correction covers, or the cut leaves out,
passes, and a plate that doesn't read right fails.
"""
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from pipeline.class_values import PREFIX as MANUAL
from pipeline.config import tool
from pipeline.edit import camera as cam
from pipeline.edit import checks as ck

ERROR_WORDS = ("not found", "unknown", "error", "failed")   # what reads as a failure on screen (S3 8's flash)
AFTER_S = 4.0                 # an action's result is watched this long (S3 8's flash came 1.8 s after Save & publish)
TYPED_HOLD_S = 8.0            # a typed field is read until the next action, at most this long after the typing
TYPED_EVERY_S = 1.0           # and every this many seconds of it that the edit shows
MIN_TYPED_CHARS = 3           # shorter text isn't checked: OCR misses lone digits in small boxes (GOTCHAS, Marks)
MAX_TYPED_CHARS = 60          # longer or multi-line text (a prompt) is P9's overlay's business, not a field's
CHANGED = 24                  # grey levels: a pixel the typing changed (as check_flicker)
NEW_PX = 40                   # an error word within this of the same word before the action isn't new
KEY_DIFF = 0.8                # mean grey difference (1/4 size) that makes a new picture to read after an action
FIELD_PAD = 8                 # px around a typed field's box when it is read
CHAR_W = 0.75                 # and to the right, the typed text's width at most (this much of the field's height a
                              # character), so a correction that shows the whole name is read whole
UPSCALE = 3                   # a field's crop is read at this scale (Quick Sight's 9 to 10 px text)


# ------------------------------------------------------------------------------------------------ the edit's frames
def shown_frames(plan):
    """{edit frame: source frame} as the renderers place the plan's segments (Fable, round 7; plan.correction_spans):
    a clip from round(t * fps), its media from round(src_in * fps) at its speed; a freeze holds its src_t's frame."""
    fps, out = plan["fps"], {}
    for s in plan["segments"]:
        n_a, n_b = round(s["t"] * fps), round((s["t"] + s["dur"]) * fps)
        if s["type"] == "clip":
            i0, sp = round(s["src_in"] * fps), s["speed"]
            for n in range(n_a, n_b):
                out[n] = i0 + int((n - n_a) * sp + 1e-9)
        elif s.get("src_t") is not None:
            for n in range(n_a, n_b):
                out[n] = round(s["src_t"] * fps)
    return out


def covering(plan, n):
    """The plan's corrections (R173) drawn at edit frame n: their edit frames [a, b), else their seconds (EditPass's
    own fallback)."""
    fps = plan["fps"]
    return [c for c in plan.get("corrections") or []
            if (c.get("frames") or (round(c["t0"] * fps), round(c["t1"] * fps)))[0] <= n
            < (c.get("frames") or (round(c["t0"] * fps), round(c["t1"] * fps)))[1]]


def grab(video, ks, fps, scale=1, gray=False):
    """{source frame: array} for the frames ks, at 1/scale size (RGB, or grey). One ffmpeg call per cluster of frames
    within 1 s of each other: an accurate seek half a frame before the first (each frame's time is k/fps to the ms,
    so k/fps itself can land on k + 1), then frames picked by number."""
    ks = sorted(set(ks))
    W, H, ch = 1920 // scale, 1080 // scale, 1 if gray else 3
    out, groups = {}, []
    for k in ks:
        if groups and k - groups[-1][-1] <= fps:
            groups[-1].append(k)
        else:
            groups.append([k])
    for g in groups:
        k0, runs_ = g[0], []
        for k in g:                                   # runs of frames: between() terms (a long eq() sum fails)
            if runs_ and k == runs_[-1][1] + 1:
                runs_[-1][1] = k
            else:
                runs_.append([k, k])
        pick = "+".join(f"between(n,{a - k0},{b - k0})" for a, b in runs_)
        vf = f"select='{pick}',scale={W}:{H}" + (",format=gray" if gray else "")
        raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{max(0.0, (k0 - 0.5) / fps):.4f}", "-i", str(video),
                              "-vf", vf, "-fps_mode", "passthrough", "-frames:v", str(len(g)), "-f", "rawvideo",
                              "-pix_fmt", "gray" if gray else "rgb24", "-"], capture_output=True, check=True).stdout
        a = np.frombuffer(raw, np.uint8)
        a = a[:len(a) // (W * H * ch) * W * H * ch].reshape((-1, H, W) if gray else (-1, H, W, 3))
        out.update(zip(g, a))
    return out


def picture(run, plan, n, frame):
    """What the edit shows at frame n before the camera: the source frame with each covering correction's plate in its
    box (R173)."""
    from PIL import Image
    im = Image.fromarray(frame)
    for c in covering(plan, n):
        x0, y0, x1, y1 = (int(round(v)) for v in c["box"])
        im.paste(Image.open(run / c["plate"]).convert("RGB").crop((x0, y0, x1, y1)), (x0, y0))
    return im


def in_view(plan, n, box):
    """A source-px box overlaps the camera's view at edit frame n."""
    W, H, t = plan["width"], plan["height"], n / plan["fps"]
    (x0, y0), (x1, y1) = (cam.to_screen(plan["camera"], t, p, W, H) for p in ((box[0], box[1]), (box[2], box[3])))
    return x1 > 0 and x0 < W and y1 > 0 and y0 < H


def _events(run):
    cal = json.loads((run / "calibration.json").read_text(encoding="utf-8"))
    lines = (run / "runlog.jsonl").read_text(encoding="utf-8").splitlines()
    head = json.loads(lines[0])
    evs = [json.loads(l) for l in lines[1:] if l.strip()]
    for e in evs:                                     # the run log's clock to the recording's (as check_flicker)
        e["src"] = cal["offset_s"] + cal["scale"] * e["t_mono"]
    return head, evs


# --------------------------------------------------------------------------------------------- reading the text
def _canon(s):
    """Letters and digits only, lower case, OCR's usual confusions folded (0/o, 1/l/i, 5/s, 8/b)."""
    return re.sub(r"[^a-z0-9]", "", s.lower()).translate(str.maketrans("01i58", "ollsb"))


def reads_whole(typed, words):
    """P9: the OCR words (text, x, y, w, h) read the typed text whole: all of it, in order, nothing cut at either end
    ("Union" for S3Union, "thena" for Athena fail). One misread letter is allowed inside text of 8 or more."""
    want, got = _canon(typed), _canon("".join(w[0] or "" for w in words))   # a word OCR read as nothing: None (N18)
    if not want or want in got:
        return bool(want)
    if len(want) < 8:
        return False
    return any(got[i] == want[0] and got[i + len(want) - 1] == want[-1]
               and sum(a != b for a, b in zip(got[i:i + len(want)], want)) <= 1
               for i in range(len(got) - len(want) + 1))


def error_hits(words):
    """[(phrase, box)]: ERROR_WORDS in OCR words (text, x, y, w, h) in reading order; a two-word phrase from two
    neighbouring words on one row."""
    out = []
    for i, w in enumerate(words):
        for ph in ERROR_WORDS:
            parts = ph.split()
            run_ = words[i:i + len(parts)]
            if len(run_) < len(parts) or any(abs(r[2] - w[2]) > max(6, w[4] / 2) for r in run_):
                continue
            if all(re.fullmatch(r"\W*" + p + r"s?\W*", r[0].lower()) for p, r in zip(parts, run_)):
                out.append((ph, (min(r[1] for r in run_), min(r[2] for r in run_),
                                 max(r[1] + r[3] for r in run_), max(r[2] + r[4] for r in run_))))
    return out


def _second(pngs):
    """{png: OCR words} from RapidOCR (R227, pipeline.ml.ocr.second_read), for the images Windows OCR didn't read
    whole."""
    from pipeline.ml import ocr as ml_ocr
    r2 = ml_ocr.second_read(pngs)
    return {str(p): ml_ocr.words_of(r2.get(str(Path(p).resolve()), [])) for p in pngs}


# -------------------------------------------------------------------------------------------------- typed fields
def field_box(fr, scale=2):
    """A typing step's field from its grey frames (1/scale size): where the typing changed the picture, the rows of
    the first change (the first letter, or the selection it replaced) widened by every change on those rows, so a list
    that filters below a search box is left out. Source px (x0, y0, x1, y1), or None."""
    ch = np.abs(np.diff(fr.astype(np.int16), axis=0)) > CHANGED
    first = next((c for c in ch if c.any()), None)
    if first is None:
        return None
    ys = np.nonzero(first.any(axis=1))[0]
    y0, y1 = max(0, ys.min() - 3), ys.max() + 4
    band = ch[:, y0:y1].any(axis=0)
    yy, xs = np.nonzero(band)
    return (int(xs.min()) * scale, int(y0 + yy.min()) * scale, (int(xs.max()) + 1) * scale, (int(y0 + yy.max()) + 1) * scale)


def typing_steps(run, by_id):
    """[{step, text, t0, t1, until}] in source seconds: each typing step's text (the run's variables filled in, as
    the runner types it), its typing, and the next action of another step (what ends the field's state)."""
    head, evs = _events(run)
    var = head.get("variables") or {}
    acts = sorted((e["src"], e["step_id"]) for e in evs if e.get("phase") == "action")
    spans = {}
    for e in evs:
        if e.get("phase") in ("type_start", "type_end"):
            spans.setdefault(e["step_id"], {})[e["phase"]] = e["src"]
    out = []
    for sid, sp in spans.items():
        a = (by_id.get(sid) or {}).get("action") or {}
        text = a.get("text") or ""
        for k, v in var.items():
            text = text.replace("{" + k + "}", v)
        if "type_start" not in sp or "type_end" not in sp or MANUAL in text:
            continue                                  # R251: a value read from the manual is never resolved here
        nxt = next((t for t, s in acts if t > sp["type_end"] and s != sid), sp["type_end"] + TYPED_HOLD_S)
        out.append({"step": sid, "text": text, "t0": sp["type_start"], "t1": sp["type_end"],
                    "until": min(nxt, sp["type_end"] + TYPED_HOLD_S)})
    return sorted(out, key=lambda s: s["t0"])


def check_typed(run, plan, by_id, work, second_reader=True):
    """P9 (R267 round 2, S3 11, Athena 16): each typing step's field, read in what the edit shows from the end of the
    typing until the next action (the first frame, then every TYPED_EVERY_S, and the last), corrections pasted in.
    Text that doesn't read whole fails: the field scrolled or clipped it."""
    from PIL import Image
    fps, video = plan["fps"], run / plan["video"]
    shown = shown_frames(plan)
    by_src = {}
    for n, k in sorted(shown.items()):
        by_src.setdefault(k, []).append(n)
    jobs = []
    for st in typing_steps(run, by_id):
        text = st["text"]
        if "\n" in text or not MIN_TYPED_CHARS <= len(text) <= MAX_TYPED_CHARS:
            continue
        ka, kb = round(st["t0"] * fps) - 3, round(st["t1"] * fps) + 3
        g = grab(video, range(ka, kb + 1), fps, scale=2, gray=True)
        box = field_box(np.stack([g[k] for k in sorted(g)]))
        if box is None:
            continue
        k_end, k_until = round(st["t1"] * fps) + 2, round(st["until"] * fps) - 1
        ns = sorted(n for k in range(k_end, k_until + 1) for n in by_src.get(k, []))
        if not ns:
            continue                                  # the edit shows nothing of the field after the typing
        pick, last = [], None
        for n in ns:                                  # the first frame, every TYPED_EVERY_S of edit time, the last
            if last is None or n - last >= TYPED_EVERY_S * fps:
                pick.append(n)
                last = n
        if pick[-1] != ns[-1]:
            pick.append(ns[-1])
        jobs.append((st, box, pick))
    frames = grab(video, [shown[n] for _, _, p in jobs for n in p], fps)
    pngs, meta = [], []
    for st, box, pick in jobs:
        x1 = max(box[2], box[0] + round(len(st["text"]) * CHAR_W * (box[3] - box[1])))   # where the whole text ends
        x0, y0, x1, y1 = box[0] - FIELD_PAD, box[1] - FIELD_PAD, x1 + FIELD_PAD, box[3] + FIELD_PAD
        for n in pick:
            crop = picture(run, plan, n, frames[shown[n]]).crop((max(0, x0), max(0, y0), x1, y1))
            p = work / f"typed_{st['step']}_{n:06d}.png"
            crop.resize((crop.width * UPSCALE, crop.height * UPSCALE), Image.LANCZOS).save(p)
            pngs.append(p)
            meta.append((st, box, n, p))
    words = ck.ocr_many(pngs)
    again = [p for st, _, _, p in meta if not reads_whole(st["text"], words.get(str(p), []))]
    if second_reader and again:                       # R227: RapidOCR where Windows OCR didn't read it whole; either
        for p, ws in _second(again).items():          # reading it whole passes
            words[p] = list(words.get(p, [])) + ws
    out, done = [], set()
    for st, box, n, p in meta:
        ws = words.get(str(p), [])
        if st["step"] in done or reads_whole(st["text"], ws):
            continue
        done.add(st["step"])
        read = " ".join(w[0] for w in ws if w[0]) or "nothing"
        mine = [(m, p2) for s2, _, m, p2 in meta if s2 is st]
        bad = [m for m, p2 in mine if not reads_whole(st["text"], words.get(str(p2), []))]
        out.append(ck.finding("flaws", "P9", n / fps, f"{st['step']}: the field reads \"{read}\" after the typing, not "
                           f"\"{st['text']}\" (scrolled or clipped), in {len(bad)} of {len(mine)} reading(s) to "
                           f"{ck.tc(bad[-1] / fps, fps)}: show the whole text (a correction, R173, or an overlay, P9)",
                           step=st["step"], box_src=list(box), src_frames=[shown[m] for m in bad], read=read))
    return out


# ------------------------------------------------------------------------------------------------- error words
def check_errors(run, plan, work, after_s=AFTER_S):
    """X1 (R267 round 2, S3 8): after each action, every new picture the edit shows (until the next action, at most
    after_s), corrections pasted in, read for ERROR_WORDS that weren't on screen just before the action, inside the
    camera's view."""
    fps, video = plan["fps"], run / plan["video"]
    _, evs = _events(run)
    acts = sorted((e["src"], e["step_id"]) for e in evs if e.get("phase") == "action")
    shown = shown_frames(plan)
    by_src = {}
    for n, k in sorted(shown.items()):
        by_src.setdefault(k, []).append(n)
    jobs = []                                         # (step, baseline frame, [(edit frame, source frame)])
    for i, (a, sid) in enumerate(acts):
        end = min(a + after_s, acts[i + 1][0] if i + 1 < len(acts) else a + after_s)
        ka, kb = round(a * fps), round(end * fps)
        ks = [k for k in range(ka, kb + 1) if k in by_src]
        if not ks:
            continue
        g = grab(video, ks, fps, scale=4, gray=True)
        keys, last, j = [], None, 0
        while j < len(ks):                            # each new picture, once it has settled (a fade read half-done
            k = ks[j]                                 # misreads)
            if last is None or np.abs(g[k].astype(np.int16) - g[last]).mean() > KEY_DIFF:
                last = next((m for m in ks[j:j + 6] if m + 1 in g
                             and np.abs(g[m + 1].astype(np.int16) - g[m]).mean() < 0.3), k)
                keys.append((by_src[last][0], last))
                j = ks.index(last)
            j += 1
        jobs.append((sid, ka - 1, keys))
    frames = grab(video, [b for _, b, _ in jobs] + [k for _, _, ks in jobs for _, k in ks], fps)
    from PIL import Image
    pngs, meta = [], []
    for sid, base, keys in jobs:
        p = work / f"err_{sid}_base_{base:06d}.png"
        Image.fromarray(frames[base]).save(p)
        pngs.append(p)
        for n, k in keys:
            q = work / f"err_{sid}_{n:06d}.png"
            picture(run, plan, n, frames[k]).save(q)
            pngs.append(q)
            meta.append((sid, p, n, k, q))
    words = ck.ocr_many(pngs)
    hits = {}
    for sid, p, n, k, q in meta:
        before = error_hits(words.get(str(p), []))
        new = [(ph, b) for ph, b in error_hits(words.get(str(q), []))
               if in_view(plan, n, b) and not any(ph == ph0 and abs(b[0] - b0[0]) <= NEW_PX and abs(b[1] - b0[1]) <= NEW_PX
                                                   for ph0, b0 in before)]
        if new:
            hits.setdefault(sid, []).append((n, k, new))
    out = []
    for sid, hs in hits.items():
        n, k, new = hs[0]
        count = {}
        for ph, _ in new:
            count[ph] = count.get(ph, 0) + 1
        what = ", ".join(f"\"{ph}\"" + (f" ({c}x)" if c > 1 else "") for ph, c in count.items())
        x0, y0 = min(b[0] for _, b in new), min(b[1] for _, b in new)
        x1, y1 = max(b[2] for _, b in new), max(b[3] for _, b in new)
        out.append(ck.finding("flaws", "X1", n / fps, f"{sid}: {what} appear after its action in what the edit shows "
                           f"(raw frame {k}, in {len(hs)} picture(s) to {ck.tc(hs[-1][0] / fps, fps)}), and weren't on "
                           "screen before it: cover them with a correction (R173) or cut them", step=sid,
                           box_src=[x0, y0, x1, y1], src_frames=[h[1] for h in hs]))
    return out


def check(run, plan, by_id, work=None, second_reader=True):
    """Both checks. work: emptied, then keeps the pictures read (typed_<step>_<edit frame>.png, err_<step>_*.png), a
    temporary folder if None. second_reader False, or the plan's settings "checks": {"second_reader": false}: Windows
    OCR alone (as check_named)."""
    run = Path(run)
    second_reader = second_reader and (plan["settings"].get("checks") or {}).get("second_reader", True)
    if work is None:
        with tempfile.TemporaryDirectory() as tmp:
            return check(run, plan, by_id, Path(tmp), second_reader)
    work = Path(work)
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    return check_typed(run, plan, by_id, work, second_reader) + check_errors(run, plan, work)
