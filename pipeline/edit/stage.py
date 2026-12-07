"""The avatar's stage (R205 to R209): the intro and outro as transparent Remotion clips (AvatarStage), and a review
project in Premiere of their variants, for David to judge.

    python -m pipeline.edit.stage runs/<run_id> <avatar steps file> <approved review folder> [--out=stage_review_r1]
                                  [--no-render] [--no-build]

Reads the transparent avatar renders (avatar/avatar.json "graphics_alpha", pipeline.edit.avatar main_alpha), the
lines' word timings (audio_cache/<key>.json) and the steps file's "stage" block (the card's rows, each on its word in
the intro and ticking on its word in the recap; the moves; the variants). Every time is worked out on the stage clip:
  * the intro clip starts PAD_S - OPEN_HEAD_S into its render, nudged so the approved sequence, nested at a whole
    frame, plays its first line exactly where the avatar speaks it (R205); the clip's checkerboard (R206) gives way
    to the card grown full screen, then to the "Part 1" ChapterCard drawn as the approved sequence's own (the same
    layer from its cards.json), which takes over beneath it once both are settled; the avatar leaves after the
    carried sentence, one way per variant;
  * the outro clip starts PAD_S - RECAP_HEAD_S into its render (a render that carries the box's last stay, R297:
    where the main body is then, outro_trim), fades in over the approved sequence's last
    OUTRO_FADE_S (the dissolve, baked in), its voice 0.2 s after (R100); the recap card ticks; then the subscribe
    card (R209, one look per variant) and David's url.mov write-on, and the hard cut to the logo (R96).
Each clip is rendered once up to where its variants differ, then a tail per variant (remotion/scripts/stage.mjs).
The voices are the uploaded audio through the round's loudness chain, at the clip level that puts them at the
narration's level in Premiere's mix (as pipeline.edit.ppro.final does).

The review project is a copy of the approved one (R61, R104: the approved project is never opened): one short
sequence per variant, the approved sequence nested on V1 for the stretch around the join (aidvStageReview), the
stage on V2, the avatar's voice on A3, its sound cues on "Stage sounds" (R158, R137), the captions on top (the
avatar's lines, and a copy of each approved caption the avatar would cover), the logo outro after the outro.
"""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from pipeline.config import ROOT, tool
from pipeline.edit import cta as ctas
from pipeline.edit import loudness as ldn
from pipeline.edit import premiere as pr
from pipeline.edit.avatar import CACHE, OPEN_HEAD_S, PAD_S, RECAP_HEAD_S, RECAP_TAIL_S
from pipeline.edit.ppro import final, titles
from pipeline.edit.ppro.bridge import call, start
from pipeline.edit.ppro.project import BINS
from pipeline.narration import timing

REMOTION = ROOT / "remotion"
OUTRO_FADE_S = 0.8              # the outro fades in over the approved sequence's last 0.8 s (R100's dissolve)
INTRO_NEST_S = 12.0             # how much of the approved sequence an intro sequence shows after the join
OUTRO_NEST_S = 10.0             # and an outro sequence before it
CARD_BOX = {"x": 720, "y": 60, "w": 1104, "h": 750}        # the right two thirds, above the captions (y 870, G15)
# R532 ("use the space", G36) and G28 on the quick design's roadmap and recap card (AvatarStage.tsx RoadCard): its rows
# scaled up to what the card's width allows (k, at most ROAD_K_MAX, never under the house sizes) and its panel fitted
# to them, top at CARD_BOX's; the outro's card holds the take's finished chart instead (quick.outro_picture, rows at
# the house sizes): layout "C" in CARD_BOX, under the rows; "B" in a card down to y 1020 (title-safe, G15), the
# captions while he's in the left third moved up over his head (upper left). RoadCard's own sizes, mirrored here:
ROAD_K_MAX = 1.25
ROAD_PAD_Y, ROAD_PAD_X, ROAD_BORDER = 34, 48, 2
ROAD_ROW_H, ROAD_PART_GAP = {0: 88, 1: 70}, 10
ROAD_CHIP, ROAD_TICKBOX, ROAD_GAP, ROAD_INDENT = 72, 50, 22, 86
ROAD_SLACK = 12                 # a row fits with this much to spare (Chromium shapes a few px wider than PIL: textfit)
CARD_B_H = 960                  # layout B's card: y 60 to 1020
PIC_GAP_TOP, PIC_GAP_BOTTOM = 24, 30    # the picture's room under the rows and above the card's bottom edge
PIC_MIN_H = 150                 # a picture squeezed under this is too small to say anything: the steps file is wrong
UPPER_LEFT = {"x": 96, "chars": 20, "lines": 4}   # layout B's caption over his head: title-safe x, from the card's top
# R612 (G22, X7; job FD of research/reviews/david_20261116, David on 03-B's FM1: "our avatar may need to go to the lower
# left-hand corner immediately ... The closed caption is located in the upper left-hand corner, and then that should
# allow us more space to enlarge the size of our animation to fill up the right-hand portion of the screen"): the
# intro's side layout, a video's own choice (the steps file's stage.quick.intro_layout "side"; absent, the plan is
# what it always was). The avatar starts in the left third (no full frame, no move), the captions sit upper left from
# the first frame (UPPER_LEFT, as layout B's), and the opening's frames piece is drawn enlarged in this box, the right
# side (layout B's card's): scaled about its place to fill it (side_item), after the series card has gone (R294)
SIDE_ART_BOX = {"x": 720, "y": 60, "w": 1104, "h": CARD_B_H}
SUB_BOX = {"x": 720, "y": 300, "w": 1104, "h": 300}
URL_BOX = {"x": 800, "y": 330, "w": 960, "h": 230}
CHECK_STILLS = 8                # stills per clip for the checks and the visual review
CHUNK_FRAMES = 300              # a longer clip renders in parts of this many frames, joined after (render())
URL_WIDTH = 1280                # url.mov's 4K write-on, scaled for the stage (it shows about 1,150 px wide)
URL_BRIGHTNESS = 0.6            # its strokes darkened to reach 7:1 on the cream panel (median 8.7:1; 4.4:1 as made)
SCRATCH = Path("G:/aidv_scratch/remotion_tmp")      # Remotion's temp copies (David's wipeable SD card), else C:
# The box design (round 5; the steps file's stage "design": "box"; R220, R222, R224, R225, R228): full frame on B1,
# then the ep04 oval (pipeline.edit.pip's geometry) with the Brand Stage teal inside, B1 staying behind as the stage.
B1 = ROOT / "research" / "backgrounds" / "stage_r2" / "stage_gpt25_a.png"    # R225, 2560 x 1440 (cover-cropped)
BOX_MOVE_S = 0.6                # the shrink into the oval and the growth back: linear, as David's ep04
SIGN_BOX = (150, 80, 570, 580)  # B1's neon sign (and its cable) on the 1920 x 1080 stage: the oval keeps off it
URL_BOX_FULL = {"x": 1130, "y": 190, "w": 694, "h": 180}    # the write-on beside the full-frame avatar's head
FULL_SHIFT_X = -100             # and the avatar moved left that far at full frame, for room (the visual review, r5)
CREAM = (248, 246, 243)         # R228: the write-on recoloured cream (the tokens' cream), with no panel (R212)
# The Quick Series design (round 6; the steps file's stage "design": "quick"; R231, R232): the cityscape held still
# behind the transparent avatar; full frame, the left third beside the card, the picture-in-picture oval (at the spot
# pipeline.edit.pip's placement hands over at); the call to action is David's own QuickArch03 footage, placed by
# research/backgrounds/refs_ep03/ep03_cta.json.
CTA = ROOT / "research" / "backgrounds" / "refs_ep03" / "ep03_cta.json"
CTA_TRACK = "Call to action (QuickArch03)"
STILL_TRACK = "Avatar box (still)"
CLEAR_PX = 12                   # room kept between a caption and the avatar (pipeline.edit.pip's CLEAR_PX)
REACH_ALPHA = 64                # the avatar's reach: its pixels of alpha this or more (as pip's DRAWN_ALPHA)
SMALL_WORDS = {"a", "an", "the", "to", "and", "or", "of", "in", "on", "at", "for", "with", "by", "from", "as", "so",
               "its", "your", "my", "our", "their"}   # never the last word of a caption split (phrase_cues)
MOTION_S, ROW_IN_S = 0.5, 0.4   # the card's slide in (tokens motion.baseS) and a row's rise (AvatarStage RoadCard)
# The final's layers (layers_quick; David's qs1b notes A.2: "Layered in Premiere, not burned in")
SERIES_COMPOSITION = "SeriesCard"   # the series card's own composition (R243), rendered alone over its span
HANDOVER_SCRIM = 0.5            # ChapterCard's scrim fades in from nothing over this share of its inS (ChapterCard.tsx)
LAYER_PLACES = ("full", "left")    # the avatar's poses a picture with keys can hold (the oval's are renders)


def norm(w):
    return re.sub(r"[^a-z0-9']", "", w.lower())


ARTICLES = {"a", "an", "the"}   # C5: no caption line ends on one (02-C's "region and airline. A", 2026-11-07)


def _balanced_c5(words, k):
    """plan._balanced (k lines, the longest as short as possible) with no line but the last ending on an article."""
    n = len(words)
    if n < k:
        return None
    width = lambda i, j: sum(len(w) for w in words[i:j]) + (j - i - 1)
    memo = {}

    def go(i, k):
        if (i, k) not in memo:
            if k == 1:
                memo[(i, k)] = (width(i, n), [n])
            else:
                best = None
                for j in range(i + 1, n - k + 2):
                    if norm(words[j - 1]) in ARTICLES:
                        continue
                    sub = go(j, k - 1)
                    if sub is not None and (best is None or max(width(i, j), sub[0]) < best[0]):
                        best = (max(width(i, j), sub[0]), [j] + sub[1])
                memo[(i, k)] = best
        return memo[(i, k)]

    got = go(0, k)
    if got is None:
        return None
    out, i = [], 0
    for j in got[1]:
        out.append(" ".join(words[i:j]))
        i = j
    return out


def wrap_c5(text, width, max_lines=2, hard=False):
    """plan._wrap (the fewest lines up to max_lines whose most even split fits width, else the most even split into
    max_lines) with no line ending on "a", "an" or "the" (C5): the article goes down with its noun. Where no split
    can keep that, plan._wrap's own. hard (a spot whose width is a wall, layout B's upper left): where no C5 split
    fits the width but plan._wrap's does, plan._wrap's (C7 before C5)."""
    from pipeline.edit.plan import _wrap
    text = " ".join(text.split())
    if len(text) <= width or max_lines < 2:
        return text
    words, best = text.split(" "), None
    for k in range(2, max_lines + 1):
        lines = _balanced_c5(words, k)
        if lines and max(map(len, lines)) <= width:
            return "\n".join(lines)
        if lines and (best is None or max(map(len, lines)) < max(map(len, best))):
            best = lines
    if hard:
        plain = _wrap(text, width, max_lines)
        if max(map(len, plain.split("\n"))) <= width:
            return plain
    return "\n".join(best) if best else _wrap(text, width, max_lines)


def wrap_fits(text, lim):
    """The text wrapped as a cue in the spot lim (wrap_c5, C5 kept) stays inside its width and lines."""
    t = wrap_c5(text, lim["max_chars"], lim["max_lines"]).split("\n")
    return len(t) <= lim["max_lines"] and max(map(len, t)) <= lim["max_chars"]


def article_lead(words, off, t):
    """C5: a caption split at t (clip seconds; a word's clip time is off + its start) that would leave "a", "an" or
    "the" at the end of the cue before it moves back to the article's start, so the article goes with its noun."""
    k = next((i for i, w in enumerate(words) if off + w["start"] >= t - 0.002), None)   # (the cut is t - 0.001)
    if not k:
        return t
    j = k
    while j > 0 and norm(words[j - 1]["word"]) in ARTICLES:
        j -= 1
    return off + words[j]["start"] if j < k else t


def road_k(rows_spec, w=None, h=None):
    """R532 (G36), G28: the roadmap card's scale, its rows as large as the card's width allows (Segoe UI Semibold at
    60 px for a part, Segoe UI at 56 for a step, as RoadCard draws them, measured with PIL as textfit does) and its
    height (CARD_BOX's 750 px, above the caption row at 870: a long roadmap, Section B Athena's nine rows, scaled by its
    width alone ran to y 964; Fable's R108 review), at most ROAD_K_MAX and never under the house sizes (where those
    are taller than the card, the panel is: Athena's 776 px ends at y 836, clear of the caption row)."""
    from PIL import ImageFont
    from pipeline.edit import textfit
    w, h = w or CARD_BOX["w"], h or CARD_BOX["h"]
    head = ImageFont.truetype(textfit.FONTS["heading"], 60)
    body = ImageFont.truetype(textfit.FONTS["body"], 56)
    widest = max((ROAD_CHIP + ROAD_GAP + head.getlength(r["text"])) if r["level"] == 0 else
                 (ROAD_INDENT + ROAD_TICKBOX + ROAD_GAP + body.getlength(r["text"])) for r in rows_spec)
    room = w - 2 * ROAD_PAD_X - 2 * ROAD_BORDER - ROAD_SLACK
    k = round(min(ROAD_K_MAX, room / widest), 3)
    k_h = math.floor((h - 2 * ROAD_BORDER - 2 * ROAD_PAD_Y) / road_rows_h(rows_spec, 1.0) * 1000) / 1000
    return max(1.0, min(k, k_h))


def road_rows_h(rows_spec, k=1.0):
    """The rows' height in RoadCard at scale k (a part's row and its gap above it after the first, a step's row)."""
    return sum(ROAD_ROW_H[r["level"]] * k + (ROAD_PART_GAP * k if r["level"] == 0 and i else 0)
               for i, r in enumerate(rows_spec))


def road_box(rows_spec, k):
    """G28: the card's panel fitted to its rows at scale k, at CARD_BOX's place and width."""
    return {**CARD_BOX, "h": math.ceil(2 * ROAD_BORDER + 2 * ROAD_PAD_Y + road_rows_h(rows_spec, k))}


def last_frame_png(video, dst):
    """The video's last decoded frame as a PNG (made once, and again when the video is newer: a take joined again);
    without the video, the PNG made before, else a stop that names it (Fable's R108 review)."""
    video, dst = Path(video), Path(dst)
    if not video.exists():
        if dst.exists():
            return dst
        raise SystemExit(f"{video} is missing: stage.quick.outro_picture is cut from the take's last frame")
    if not dst.exists() or dst.stat().st_mtime < video.stat().st_mtime:
        dst.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-sseof", "-1", "-i", str(video), "-update", "1",
                        "-frames:v", "1", str(dst)], check=True)
    return dst


def outro_picture(run_dir, qs, rows_spec, pub):
    """R532 (David's outro picture, 2026-11-07: "It all has to do with how we're utilizing our space"): the take's
    finished chart in the recap card, from the steps file's quick.outro_picture {"layout": "B" | "C", "crop": [x0, y0,
    x1, y1] on the take's last frame (raw.mp4), or on its frame at "frame_s" seconds when given, "why"}. The crop in the stage's public folder (made once, named by its
    run and crop), and where it draws: fitted, proportions kept (G4), as large as the card's free area under the rows
    allows (F1: scale 1.0 by construction), centred there. None when the steps file names none."""
    op = qs.get("outro_picture")
    if not op:
        return None
    lay = op.get("layout")
    if lay not in ("B", "C"):
        raise SystemExit(f"stage.quick.outro_picture's layout is {lay!r}: \"B\" or \"C\"")
    x0, y0, x1, y1 = [int(v) for v in op["crop"]]
    if not (x1 > x0 and y1 > y0):
        raise SystemExit(f"stage.quick.outro_picture's crop {op['crop']} is empty")
    if x0 < 0 or y0 < 0:                # PIL pads a crop outside the frame with black (Fable's R108 review)
        raise SystemExit(f"stage.quick.outro_picture's crop {op['crop']} starts off the take's frame")
    from PIL import Image
    run_dir = Path(run_dir)
    if op.get("frame_s") is not None:   # 05-C r2 (blind review): the last frame had one mark selected, a line faded
        fs = float(op["frame_s"])
        end = run_dir / "stills" / f"take_frame_{fs:.2f}.png"
        if not end.exists() or end.stat().st_mtime < (run_dir / "raw.mp4").stat().st_mtime:
            subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{fs:.3f}", "-i", str(run_dir / "raw.mp4"),
                            "-frames:v", "1", str(end)], check=True)
    else:
        end = last_frame_png(run_dir / "raw.mp4", run_dir / "stills" / "take_last_frame.png")
    tag = f"_{float(op['frame_s']):.2f}s" if op.get("frame_s") is not None else ""
    src = Path(pub) / f"outro_picture_{run_dir.name}{tag}_{x0}_{y0}_{x1}_{y1}.png"
    if not src.exists() or src.stat().st_mtime < end.stat().st_mtime:
        with Image.open(end) as im:
            if x1 > im.width or y1 > im.height:
                raise SystemExit(f"stage.quick.outro_picture's crop {op['crop']} runs off the take's "
                                 f"{im.width}x{im.height} frame")
            im.convert("RGB").crop((x0, y0, x1, y1)).save(src)
    box = {**CARD_BOX, "h": CARD_B_H} if lay == "B" else dict(CARD_BOX)
    rows_end = box["y"] + ROAD_BORDER + ROAD_PAD_Y + road_rows_h(rows_spec, 1.0)
    free = (box["x"] + ROAD_BORDER + ROAD_PAD_X, math.ceil(rows_end + PIC_GAP_TOP),
            box["x"] + box["w"] - ROAD_BORDER - ROAD_PAD_X, box["y"] + box["h"] - ROAD_BORDER - PIC_GAP_BOTTOM)
    pw, ph = x1 - x0, y1 - y0
    s = min((free[2] - free[0]) / pw, (free[3] - free[1]) / ph)
    w, h = math.floor(pw * s), math.floor(ph * s)
    if h < PIC_MIN_H:
        raise SystemExit(f"the outro's picture would draw {w}x{h} px in layout {lay} (under {PIC_MIN_H} px tall): "
                         "the other layout, or a crop shaped to the card's free area")
    px, py = free[0] + (free[2] - free[0] - w) // 2, free[1] + (free[3] - free[1] - h) // 2
    return {"layout": lay, "card_box": box, "src": src.name, "crop": [x0, y0, x1, y1], "free": list(free),
            "box": {"x": px, "y": py, "w": w, "h": h}, "scale": round(s, 3),
            "share": round(w * h / ((box["w"] - 2 * ROAD_PAD_X) * (box["h"] - 2 * ROAD_PAD_Y)), 3),
            "caption": {**UPPER_LEFT, **(op.get("caption") or {})} if lay == "B" else None}


def words_of(line):
    """A lines.json entry's words and starts, with the word times it was built with (R227)."""
    return [(norm(w["word"]), w["start"]) for w in timing.of(line)["words"]]


def at_word(words, spec):
    """A word's start in its line: spec {"word", "nth"?, "after"?}, the nth match (1 by default) at or after the
    first match of "after"."""
    w, nth, i0 = norm(spec["word"]), spec.get("nth", 1), 0
    if spec.get("after"):
        i0 = next(i for i, (x, _) in enumerate(words) if x == norm(spec["after"]))
    hits = [t for x, t in words[i0:] if x == w]
    if len(hits) < nth:
        raise SystemExit(f"no word {spec} in the line")
    return hits[nth - 1]


def word_hooks(doc, graphics):
    """Every word hook the planners resolve on a line, [(path, spec)], spec as at_word takes it: "opening" on the
    intro, "recap" on the outro, for this steps file's design ("quick": plan_quick; any other: plan_stage). The
    planners take their specs from this list by path, so a new hook is a new entry here, and
    pipeline.narration.cut_span checks this same list when it cuts words from a line. A path under "fixed." (a word
    this code names) or "cta." (the call to action's file, CTA) isn't in the steps file: no nth can be set on it. Any
    other graphics has no hooks."""
    st = doc.get("stage") or {}
    quick, box = st.get("design") == "quick", st.get("design") == "box"
    rows, q, o, r = st.get("card") or [], st.get("quick") or {}, st.get("opening") or {}, st.get("recap") or {}
    out = []
    if graphics == "opening":
        out += [(f"card[{i}]", x) for i, x in enumerate(rows)]
        if quick:
            out.append(("quick.left_move", q.get("left_move")))
            for i, a in enumerate(q.get("asides") or []):
                out += [(f"quick.asides[{i}]", a), (f"quick.asides[{i}].until", a.get("until"))]
                if a.get("caption_side_until"):            # R332: the words whose captions go to the side end here
                    out.append((f"quick.asides[{i}].caption_side_until", a["caption_side_until"]))
                if isinstance(a.get("lands_on"), list):    # R396: the word each of folder_files' sheets lands on (the
                                                           # same paths as lands_on_checks', which the planner reads)
                    out += [(f"quick.asides[{i}].lands_on[{j}]", x) for j, x in enumerate(a["lands_on"])]
                elif a.get("lands_on"):                    # R395: the word folder_files' last sheet lands on
                    out.append((f"quick.asides[{i}].lands_on", a["lands_on"]))
                for j, x in enumerate(a.get("beats_on") or []):   # R490: a BEAT_PIECES piece's moments, each on its
                    out.append((f"quick.asides[{i}].beats_on[{j}]", x))   # own word (its "dt" after the word's start)
        else:
            out.append(("opening.shrink", o.get("shrink")) if box else ("opening.move_left", o.get("move_left")))
    elif graphics == "recap":
        out += [(f"card[{i}].tick", x.get("tick")) for i, x in enumerate(rows)]
        out += [("recap.card_on", r.get("card_on")), ("recap.subscribe", r.get("subscribe"))]
        if quick:
            cta = json.loads(CTA.read_text(encoding="utf-8"))
            if q.get("subscribe"):                         # R242, R243: the Remotion animation's own hooks
                out += [("fixed.subscribe", {"word": "subscribe"}), ("fixed.thumbs", {"word": "thumbs"})]
            else:
                out.append(("cta.subscribe", {"word": cta["subscribe"]["anchor_word"]}))
            out.append(("cta.url", {"word": cta["url"]["anchor_word"]}))
            for i, a in enumerate(q.get("outro_asides") or []):   # R363: the label again, on the line naming David
                out.append((f"quick.outro_asides[{i}]", a))
        else:
            sub = r.get("subscribe") or {}
            out += [("recap.subscribe.bell", sub.get("bell")), ("recap.subscribe.thumb", sub.get("thumb")),
                    ("recap.url", r.get("url"))]
    return [(path, spec) for path, spec in out if isinstance(spec, dict) and spec.get("word")]


def clips_current(log, lines):
    """Refuses an avatar graphic made from another clip than its line's now (a line voiced again or cut since, R320,
    R324): the stage would play the old words, from the render's own upload (voice()), under captions, card rows and
    hooks timed on the new clip, with no error (Fable's H1; pipeline.edit.ppro.final has the same check). A head cut
    a render serves has its graphic's audio_key already rewritten to the line's (avatar.main_alpha); a clip's twin is
    the same clip (avatar.same_clip, Fable's L-B)."""
    from pipeline.edit import avatar
    for seq in ("opening", "recap"):
        g = log[seq]
        now = lines[g["line_id"]]["key"]
        if not avatar.same_clip(g["audio_key"], now):
            raise SystemExit(f"avatar.json's {seq} graphic ({g['file']}) was made from {g['audio_key']}, not "
                             f"{g['line_id']}'s clip now ({now}): the stage would play the old words under the new "
                             "captions and hooks. Make it again: python -m pipeline.edit.still_avatar register "
                             "<avatar steps.json> <run> for the still, or a new render (pipeline.edit.avatar)")


def quoted_words(doc):
    """The words the quick design's markers quote (R106), from the steps file, its lines and the call to action's
    file, so another exercise's markers name what its video says: the intro's last sentence ("closing"), the recap's
    sentence that opens on the card's word ("recap"), the call to action's word ("subscribe") and the url's anchor
    word ("url"), and the word the avatar moves to the left third on ("left"). Section A's: "So, let's get
    started.", "Let's recap.", "If", "Visit", "So"."""
    lines = json.loads((ROOT / "exercises" / doc["exercise"] / "lines.json").read_text(encoding="utf-8"))
    lines = lines.get("lines", lines)
    text = {s.get("graphics"): lines[s["narration"]["line_id"]]["text"] for s in doc["steps"]}
    sentences = lambda t: re.split(r"(?<=[.!?])\s+", t.strip())
    r = doc["stage"]["recap"]
    card = norm(r["card_on"]["word"])
    return {"closing": sentences(text["opening"])[-1],
            "recap": next((s for s in sentences(text["recap"]) if norm(s.split()[0]) == card), r["card_on"]["word"]),
            "subscribe": r["subscribe"]["word"],
            "url": json.loads(CTA.read_text(encoding="utf-8"))["url"]["anchor_word"],
            "left": doc["stage"]["quick"]["left_move"]["word"]}


def nest_card(approved_dir):
    """The approved sequence's first chapter card, as its review built it (cards.json), so the stage draws the same."""
    for c in json.loads((approved_dir / "cards.json").read_text(encoding="utf-8")):
        if c["layer"].get("layout") == "chapter_card":
            return c["layer"]
    raise SystemExit(f"no chapter card in {approved_dir / 'cards.json'}")


def url_box(path):
    """Where url.mov's writing sits in its own frame at its widest (its last frames), and the frame's size."""
    import numpy as np
    from pipeline.edit import alpha
    v = next(x for x in alpha.probe(path)["streams"] if x.get("width"))
    w, h = v["width"], v["height"]
    dur = float(alpha.probe(path)["format"]["duration"])
    a = alpha.rgba(path, max(0.0, dur - 0.5))[..., 3]
    ys, xs = np.nonzero(a > 16)
    return {"x": int(xs.min()), "y": int(ys.min()), "w": int(xs.max() - xs.min() + 1),
            "h": int(ys.max() - ys.min() + 1)}, w, h


def small(src, dst, width=None):
    """src as a small WebM with alpha in the stage's public folder (alpha.to_webm), made once."""
    from pipeline.edit import alpha
    if not dst.exists():
        alpha.to_webm(src, dst, width)
    return dst


def backdrop(pub, W, H):
    """The box design's pictures in the stage's public folder: B1 (R225) for the full frame and the stage behind the
    cards, the Brand Stage teal (R224) inside the oval; each cover-cropped to the frame, made once, named by its
    source's name, size and time (a new background or teal gets a new file)."""
    import hashlib
    from PIL import Image
    from pipeline.edit import pip
    tag = lambda q: hashlib.sha256(f"{q.name}|{q.stat().st_size}|{q.stat().st_mtime_ns}".encode()).hexdigest()[:8]
    names = {"full": f"stage_b1_{W}x{H}_{tag(B1)}.png", "inside": f"stage_teal_{W}x{H}_{tag(pip.TEAL)}.png"}
    for key, src in (("full", B1), ("inside", pip.TEAL)):
        if not (pub / names[key]).exists():
            pip.cover(Image.open(src).convert("RGB"), W, H).save(pub / names[key])
    return names


def person_x(render, times=(0.1, 0.4, 0.7)):
    """The person's centre in a transparent render's frame: the median x of the head (the top two fifths' opaque
    pixels) over a few frames (times: fractions of its length), so the oval centres on the face
    (pipeline.edit.pip.avatar_still's measure)."""
    import numpy as np
    from pipeline.edit import alpha
    xs, dur = [], float(alpha.probe(render)["format"]["duration"])
    for t in times:
        f = alpha.rgba(render, t * dur)
        xs.append(np.nonzero(f[: f.shape[0] * 2 // 5, :, 3] > 128)[1])
    xs = np.concatenate(xs)
    if not len(xs):
        raise SystemExit(f"no person found in {render}")
    return float(np.median(xs))


def box_spot(avoid, W, H):
    """The first of ep04's spots (pipeline.edit.pip.HOME: bottom right first) whose oval keeps clear of every box in
    avoid ({x, y, w, h}) and of B1's sign."""
    from pipeline.edit import pip
    boxes = [(b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]) for b in avoid] + [SIGN_BOX]
    for k in pip.HOME:
        if not any(pip.touches(pip.corners(W, H)[k], b) for b in boxes):
            return k
    raise SystemExit(f"no spot for the oval clear of {boxes}")


def box_props(render, avoid, stage_bg, W, H):
    """AvatarStage's box (AvatarBox): ep04's oval at the spot box_spot finds, centred on the person."""
    from pipeline.edit import pip
    spot = box_spot(avoid, W, H)
    cx, cy = pip.corners(W, H)[spot]
    return {"spot": spot, "cx": cx, "cy": cy, "personX": person_x(render), "scale": pip.SCALE, "w": pip.OVAL_W,
            "h": pip.OVAL_H, "featherPx": pip.FEATHER_PX, "full": stage_bg["full"], "inside": stage_bg["inside"]}


def recolour(src, dst, rgb):
    """A transparent WebM with every pixel's colour set to rgb, its alpha kept (R228: url.mov's write-on in cream),
    made once."""
    from pipeline.edit import alpha
    if not dst.exists():
        part = dst.with_name("_part_" + dst.name)
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", *alpha._decoder(src), "-i", str(src), "-vf",
                        f"format=rgba,lutrgb=r={rgb[0]}:g={rgb[1]}:b={rgb[2]}", "-an", "-c:v", "libvpx-vp9",
                        "-pix_fmt", "yuva420p", "-crf", "18", "-b:v", "0", "-auto-alt-ref", "0", "-row-mt", "1",
                        "-deadline", "good", "-cpu-used", "2", "-f", "webm", str(part)], check=True)
        part.replace(dst)
    return dst


def plan_stage(run_dir, doc, plan, approved_dir, pub):
    """Both clips' props (common and per-variant tails) and where they sit; all times in seconds on each clip."""
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    lines = json.loads((ROOT / "exercises" / doc["exercise"] / "lines.json").read_text(encoding="utf-8"))
    log = json.loads((run_dir / "avatar" / "avatar.json").read_text(encoding="utf-8"))["graphics_alpha"]
    clips_current(log, lines)
    st, rows_spec = doc["stage"], doc["stage"]["card"]
    hk, hk2 = dict(word_hooks(doc, "opening")), dict(word_hooks(doc, "recap"))
    base = {"fps": fps, "width": W, "height": H}

    # the intro
    g = log["opening"]
    g = {**g, **timing.provenance_for(lines, g["line_id"], g["audio_key"])}   # R227: captions take the line's times
    words = words_of(lines[g["line_id"]])
    first = min(n["start"] for n in plan["narration"])      # the approved sequence's first line, into the sequence
    c = g.get("carry")
    if not c:
        raise SystemExit("the intro render carries no line (the steps file's carry_into, R205): render it again")
    nest_at = round((c["at_s"] - first - (g["voice_at_s"] - OPEN_HEAD_S)) * fps)   # whole frames on the timeline
    trim = c["at_s"] - first - nest_at / fps                # the render's time at the clip's start
    tau = lambda t: g["voice_at_s"] + t - trim              # a word's time in the line -> the clip
    o = st["opening"]
    box = st.get("design") == "box"                         # round 5's box, else R208's left third
    if box and o["exits"] != ["dissolve"]:                  # the box leaves only by exit C (R215)
        raise SystemExit(f"the box design's intro exits by the dissolve alone, not {o['exits']}")
    mv = hk["opening.shrink"] if box else hk["opening.move_left"]
    move_at = tau(at_word(words, mv)) - mv["dur_s"]
    ex = o["expand"]
    card_l = nest_card(approved_dir)
    inS = json.loads((REMOTION / "src" / "overlays" / "tokens.json").read_text(encoding="utf-8"))[
        "motion"]["composition"]["chapterCard"]["inS"]       # ChapterCard's entrance
    # The Part 1 card enters exactly with the approved sequence's own (its t0 there, with its whoosh, R158): the
    # roadmap card holds through "So, let's get started." and grows to the full frame in the pause, ending then.
    card_in = nest_at / fps + card_l["t0"]
    exp_at = card_in - ex["dur_s"]
    chapter = {"t0": card_in, "kicker": card_l.get("kicker", ""), "title": card_l["title"],
               "variant": card_l["variant"], "until": card_in + inS + 0.2}
    rows = [{"text": r["text"], "level": r["level"], "at": tau(at_word(words, hk[f"card[{i}]"]))}
            for i, r in enumerate(rows_spec)]
    said = c["at_s"] + c["cut_s"] - trim                    # the carried sentence's end
    exit_at = nest_at / fps + card_l["t1"] - card_l.get("exit_s", 0.6)   # with the Part 1 card's own fade (the review)
    last_word = tau(timing.of(lines[g["line_id"]])["words"][-1]["end"])
    hold = 2.0 + 0.3 * max(0, len(rows_spec[-1]["text"].split()) - 5)        # T7: the last row stays up to be read
    for ok, what in ((exp_at >= rows[-1]["at"] + hold, f"the card grows {exp_at - rows[-1]['at']:.2f} s after its last "
                      f"row, under T7's {hold:.1f} s"),
                     (exp_at >= last_word, f"the card grows at {exp_at:.2f} s, before the intro's last word ends "
                      f"({last_word:.2f} s)"),
                     (exit_at >= move_at + mv["dur_s"], "the avatar's exit starts before its move has ended")):
        if not ok:
            raise SystemExit(f"the intro's timing: {what}")
    dur = round((max(exit_at + o["exit_s"], said) + 0.1) * fps + 0.5 - 1e-6)            # ceil, free of float noise
    intro = {**base, "durationInFrames": dur,
             "avatar": {"src": small(run_dir / g["file"], pub / (Path(g["file"]).stem + ".webm")).name,
                        "trimBeforeS": trim,
                        "start": "full", "moves": [{"at": move_at, "dur": mv["dur_s"], "to": "left"}]},
             "checkerUntil": exp_at + ex["dur_s"],
             "card": {"t0": move_at + mv["dur_s"], "t1": chapter["until"] + 1, "outS": 0.5, "box": CARD_BOX, "rows": rows,
                      "variant": card_l["variant"], "expand": {"at": exp_at, "dur": ex["dur_s"]}},
             "chapter": chapter}
    if box:                                                 # full frame on B1, shrinking into the oval on "So"
        stage_bg = backdrop(pub, W, H)
        intro.pop("checkerUntil")
        intro["backdrop"] = {"src": stage_bg["full"], "until": exp_at + ex["dur_s"]}
        intro["avatar"]["box"] = box_props(run_dir / g["file"], [CARD_BOX], stage_bg, W, H)
        intro["avatar"]["moves"] = [{"at": move_at, "dur": mv["dur_s"], "to": "box"}]
    split_i = round(exit_at * fps)
    intro_sounds = [[move_at + mv["dur_s"], "pop"]] + [[r["at"], "tick"] for r in rows]     # R158; the Part 1 card's
                                                                         # whoosh is the approved sequence's own
    intro_tails = {e: {**intro, "avatar": {**intro["avatar"], "exit": {"style": e, "at": exit_at, "dur": o["exit_s"]}}}
                   for e in o["exits"]}

    res = {"fps": fps, "intro": intro, "intro_tails": intro_tails, "intro_split": split_i, "nest_at": nest_at,
           "intro_trim_s": trim, "intro_render": g, "first_line_s": first, "intro_sounds": intro_sounds,
           "times": {"intro_move": move_at, "intro_expand": exp_at, "intro_carry": c["at_s"] - trim,
                     "intro_exit": exit_at}}
    if "recap" not in log:                                 # its render isn't there yet: the intro alone
        return res

    # the outro
    g2 = log["recap"]
    g2 = {**g2, **timing.provenance_for(lines, g2["line_id"], g2["audio_key"])}
    words2 = words_of(lines[g2["line_id"]])
    if g2.get("carry_out"):
        raise SystemExit("an outro render that carries the box's last stay (R297) needs the quick design's stage")
    trim2 = PAD_S - RECAP_HEAD_S
    tau2 = lambda t: g2["voice_at_s"] + t - trim2
    r2 = st["recap"]
    card2 = tau2(at_word(words2, hk2["recap.card_on"]))    # the recap card on "Let's recap." (R80)
    sub = hk2["recap.subscribe"]
    sub_at = tau2(at_word(words2, sub))
    rows2 = [{"text": r["text"], "level": r["level"], "at": card2 + 0.5,       # once the panel is opaque (G7)
              "tick": tau2(at_word(words2, hk2[f"card[{i}].tick"]))} for i, r in enumerate(rows_spec)]
    end2 = g2["voice_at_s"] - trim2 + g2["voice_s"] + RECAP_TAIL_S
    u = hk2["recap.url"]
    url_web = small(Path(u["file"]), pub / (Path(u["file"]).stem + f"_{URL_WIDTH}.webm"), URL_WIDTH)
    ub, uw, uh = url_box(url_web)
    outro = {**base, "durationInFrames": round(end2 * fps), "fadeInS": OUTRO_FADE_S, "checkerUntil": end2 + 1,
             "avatar": {"src": small(run_dir / g2["file"], pub / (Path(g2["file"]).stem + ".webm")).name,
                        "trimBeforeS": trim2, "start": r2.get("start", "left"), "moves": []},
             "card": {"t0": card2, "t1": sub_at, "outS": 0.5, "box": CARD_BOX, "rows": rows2,
                      "variant": card_l["variant"]},
             "url": {"src": url_web.name,
                     "t0": tau2(at_word(words2, u)), "t1": end2, "fadeOutS": u["fade_out_s"], "box": URL_BOX,
                     "srcBox": ub, "srcW": uw, "srcH": uh, "panel": True, "brightness": URL_BRIGHTNESS}}
    card_sub = lambda lk: {"t0": sub_at, "t1": sub_at + sub["length_s"], "look": lk,
                           "bell": tau2(at_word(words2, hk2["recap.subscribe.bell"])),
                           "thumb": tau2(at_word(words2, hk2["recap.subscribe.thumb"])),
                           "box": SUB_BOX}
    if box:                  # in the oval beside the cards on B1; the write-on cream with no panel (R212, R228); the
        stage_bg = backdrop(pub, W, H)                     # endings differ from the growth back, just before "Visit"
        cream = recolour(url_web, pub / (url_web.stem + "_cream.webm"), CREAM)
        outro.pop("checkerUntil")
        outro["backdrop"] = {"src": stage_bg["full"], "until": end2 + 1}
        outro["avatar"].update({"start": "box", "box": box_props(run_dir / g2["file"], [CARD_BOX, SUB_BOX, URL_BOX],
                                                                 stage_bg, W, H)})
        outro["url"] = {**outro["url"], "src": cream.name, "panel": False}
        outro["url"].pop("brightness")
        outro["subscribe"] = card_sub(r2.get("look", "brand"))              # R211: the brand look alone
        grow_at = outro["url"]["t0"] - BOX_MOVE_S                            # full frame by "Visit"
        if grow_at < outro["subscribe"]["t1"]:
            raise SystemExit(f"the outro grows back at {grow_at:.2f} s, before the subscribe card has gone")
        endings = {"oval": {}, "full": {"avatar": {**outro["avatar"], "moves": [{"at": grow_at, "dur": BOX_MOVE_S,
                                                                                 "to": "full"}],
                                                   "box": {**outro["avatar"]["box"], "fullShiftX": FULL_SHIFT_X}},
                                        "url": {**outro["url"], "box": URL_BOX_FULL}}}
        outro_tails = {e: {**outro, **endings[e]} for e in r2["endings"]}
        split2 = round(grow_at * fps) - 6                  # a little before the growth, which the tails carry
        st0 = outro["subscribe"]
        res["times"]["outro_grow"] = grow_at
    else:
        outro_tails = {lk: {**outro, "subscribe": card_sub(lk)} for lk in r2["looks"]}
        split2 = round(sub_at * fps) - 6                   # a little before the card, which the tails carry
        st0 = outro_tails[r2["looks"][0]]["subscribe"]
    res["outro_sounds"] = ([[card2, "pop"]] + [[r["tick"], "tick"] for r in rows2]
                           + [[sub_at, "pop"], [st0["bell"], "click"], [st0["thumb"], "click"], [outro["url"]["t0"], "pop"]])
    res.update({"outro": outro, "outro_tails": outro_tails, "outro_split": split2, "outro_render": g2})
    res["times"].update({"outro_card": card2, "outro_subscribe": sub_at, "outro_url": outro["url"]["t0"],
                         "outro_end": end2})
    return res


# ------------------------------------------------------------------------------------------- the Quick Series design
def room_file(pub, W, H):
    """R232: the cityscape cover-scaled to the frame in the stage's public folder, named by its source's name, size and
    time, made once."""
    import hashlib
    from PIL import Image
    from pipeline.edit import pip
    s = pip.CITY.stat()
    name = f"stage_city_{W}x{H}_{hashlib.sha256(f'{pip.CITY.name}|{s.st_size}|{s.st_mtime_ns}'.encode()).hexdigest()[:8]}.png"
    if not (pub / name).exists():
        pip.cover(Image.open(pip.CITY).convert("RGB"), W, H).save(pub / name)
    return name


def screen_clip_file(pub, clip):
    """A screen_clip's .mp4 in the stage's public folder, named by its source's name, size and time as room_file's
    picture is, so a clip cut again under the same name is copied again, and no other file's name can stand in for
    it (Fable, R108). Its name there."""
    import hashlib
    s = clip.stat()
    name = f"clip_{clip.stem}_{hashlib.sha256(f'{clip.name}|{s.st_size}|{s.st_mtime_ns}'.encode()).hexdigest()[:8]}.mp4"
    if not (pub / name).exists():
        shutil.copy2(clip, pub / name)
    return name


def opening_art_file(pub, name):
    """A piece of the opening's art in the render's public folder (R318); its name there. R490: a folder (a piece's
    Blender frames) is copied whole, every time, so a re-render in the motion library drops into the next FULL build.
    Not into a span round: what tells it the stage changed is the props (final_quick.jobs_of), and they carry the
    folder's name, not what is in it, so frames rendered again under the same name are reused as "nothing changed"
    (Fable 5.2's review of 2026-11-10, 4). A piece rendered again takes a new folder name (l1 -> l1b, s1b -> s2)."""
    if (OPENING_ART_DIR / name).is_dir():
        shutil.copytree(OPENING_ART_DIR / name, pub / name, dirs_exist_ok=True)
        return name
    if not (pub / name).exists():
        shutil.copy2(OPENING_ART_DIR / name, pub / name)
    return name


LABEL_PULSE_S = 1.25                # OpeningArt's AvatarLabel: its rise (0.3 s), one period (0.8 s), its exit (0.15 s)
LABEL_MIN_S = 1.2                   # the floor for a squeezed label: a pulse whose glow ends 0.05 s early (its exit is
                                    # timed from its end, OpeningArt.tsx, so only the glow shortens; Themes round 2's
                                    # clone outro left 1.22 s, a frame under a whole pulse; Claude's call, R438)


GLANCE_STAGGER_S, GLANCE_GLOW_S = 0.06, 0.5   # GlanceTable.tsx: the cells' fills apart, each one's glow (R414)
BARS_MORPH_S, BARS_GROWN_S = 0.5, 0.75       # BarsTable.tsx (R447): the bars into rows (MORPH_S); the bars grown by
                                              # (0.15 s plus their 0.6 s growth)
BARS_TALL_H, BARS_HEAD_H, BARS_ROW_H, BARS_ROW_GAP = 282, 48, 80, 10   # BarsTable.tsx: the tallest bar with its
                                              # names (BAR_MAX_H 200 + the name band), HEAD_H, ROW_H, ROW_GAP
GLANCE_PAD, GLANCE_GAP, GLANCE_CHECK_LABEL_W, GLANCE_CHECK_CELL_W = 24, 6, 70, 126   # GlanceTable.tsx's PAD, the gap
                                              # between cells, and check mode's columns (R431's bigger check)


def glance_check_w(years):
    """R431: the least panel width a check-mode glance table needs: its padding both sides, the label column, and each
    year's cell (the last without its gap). Four years: 616."""
    return 2 * GLANCE_PAD + GLANCE_CHECK_LABEL_W + years * GLANCE_CHECK_CELL_W - GLANCE_GAP


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def art_min_s(a, art):
    """OPENING_ART's min_s, or (R396) for a piece its steps entry times, the same sum from the entry's own times: the
    motion's end (folder_files: its last landing or the flap shut, whichever is later; quill_scroll: its last line's
    end), T7's read (READ_S) and the exit."""
    up = lambda x: math.ceil(round(x * 100, 6)) / 100
    if a.get("art") == "folder_files" and (a.get("lands_s") or a.get("close_s") is not None):
        close, lands = a.get("close_s", FOLDER_CLOSE_S), a.get("lands_s") or [FOLDER_LAST_LAND_S]
        return up(max(close + FOLDER_SHUT_S, lands[-1]) + READ_S + ASIDE_OUT_S)
    if a.get("art") == "quill_scroll" and a.get("lines_s"):
        return up(a["lines_s"][-1][1] + READ_S + ASIDE_OUT_S)
    if a.get("art") == "tilt_chart" and a.get("draw_s"):      # R397: its own drawing
        return up(a["draw_s"][1] + READ_S + ASIDE_OUT_S)
    if a.get("art") == "glance_table" and a.get("fill_s") is not None:   # R414: its last cell's fill and glow
        n = sum(1 for _, vs in a.get("table") or [] for v in vs if _num(v) is not None and _num(v) <= 0)
        return up(a["fill_s"] + max(0, n - 1) * GLANCE_STAGGER_S + GLANCE_GLOW_S + READ_S + ASIDE_OUT_S)
    if a.get("art") == "bars_table" and a.get("table_s") is not None:   # R447: the bars become the rows
        return up(a["table_s"] + BARS_MORPH_S + READ_S + ASIDE_OUT_S)
    if a.get("art") == "field_chips" and a.get("chips_s"):    # R397: its own moments
        return up(a["chips_s"][-1] + CHIPS_DONE_S + READ_S + ASIDE_OUT_S)
    if a.get("art") in BEAT_PIECES and beats_of(a):          # R490: its last beat's part whole, T7's read, the exit
        return up(beats_of(a)[-1] + BEAT_PIECES[a["art"]]["done_s"] + beat_read_s(a) + ASIDE_OUT_S)
    return art["min_s"]


def beat_read_s(a):
    """R490: a BEAT_PIECES piece's read after its last part is whole: T7's READ_S, or a steps entry's own "read_s" under
    it only with "read_why" naming the approval (as span_splice's short_read, R185's approved exceptions)."""
    r = a.get("read_s", READ_S)
    if r < READ_S - 1e-9 and not a.get("read_why"):
        raise SystemExit(f"the {a.get('art')} read_s {r} is under T7's {READ_S} s: give read_why (whose approval)")
    if r <= 0:
        raise SystemExit(f"the {a.get('art')} read_s {r}: over 0")
    return r


def beats_of(a):
    """R490: a BEAT_PIECES aside's beats in seconds from its t0: the plan's own (resolved from "beats_on", "_beats"),
    or an item's already resolved "beats" (span_splice rebuilds items from a job)."""
    return a.get("_beats") or a.get("beats") or []


def beat_times(a, part):
    """R490: a BEAT_PIECES piece's beats, checked against its spec: as many as it has, in order, each no earlier than
    its least time from the piece's t0 ("min_s": a clip's own lead, as the plug's click 0.7 s into its clip) and no
    closer to the one before than its least gap ("gap_s")."""
    spec, bs = BEAT_PIECES[a["art"]], beats_of(a)
    if len(bs) != len(spec["beats"]):
        raise SystemExit(f"the {part}'s {a['art']} needs {len(spec['beats'])} beats_on words "
                         f"({', '.join(spec['beats'])}), not {len(bs)}")
    for j, (b, lo) in enumerate(zip(bs, spec["min_s"])):
        if b < lo - 1e-3:
            raise SystemExit(f"the {part}'s {a['art']} beat {spec['beats'][j]!r} comes {b:.2f} s after the piece starts, "
                             f"under its {lo} s (a larger lead_s, or a later word)")
    for j in range(1, len(bs)):
        if bs[j] - bs[j - 1] < spec["gap_s"][j - 1] - 1e-3:
            raise SystemExit(f"the {part}'s {a['art']} beat {spec['beats'][j]!r} comes {bs[j] - bs[j - 1]:.2f} s after "
                             f"{spec['beats'][j - 1]!r}, under its {spec['gap_s'][j - 1]} s")
    return [round(b, 4) for b in bs]


def folder_times(a, part):
    """R396: folder_files timed by its steps entry, in seconds from its word: "lands_s" (each sheet's landing, 1 to
    FOLDER_SHEETS_MAX, in order), "open_s" and "close_s" (the flap's): the item's lands, openS and closeS
    (OpeningArt.tsx). Only what the entry gives is set: without them the piece is Athena's, as before."""
    lands = a.get("lands_s")
    open_, close = a.get("open_s", FOLDER_OPEN_S), a.get("close_s", FOLDER_CLOSE_S)
    first_ok = POP_S + FOLDER_FLIGHT_S                # a sheet flies once the pop is over (Fable's L3)
    if lands is not None and not (1 <= len(lands) <= FOLDER_SHEETS_MAX and lands[0] >= first_ok - 1e-9
                                  and all(x < y for x, y in zip(lands, lands[1:]))):
        raise SystemExit(f"the {part}'s folder_files lands_s {lands}: 1 to {FOLDER_SHEETS_MAX} landings in order, the "
                         f"first at least {first_ok:.2f} s after its word (the pop's {POP_S} s, then a sheet's "
                         f"{FOLDER_FLIGHT_S} s flight)")
    first, last = (lands or FOLDER_LANDS_S)[0], (lands or FOLDER_LANDS_S)[-1]
    if not 0 <= open_ < close or close < last:
        raise SystemExit(f"the {part}'s folder_files opens at {open_} s and shuts at {close} s: it must open first and "
                         f"shut no earlier than the last sheet lands ({last} s)")
    if open_ + FOLDER_FLAP_S > first - FOLDER_DROP_S + 1e-9:     # the flap is drawn over the sheets (Fable's M2)
        raise SystemExit(f"the {part}'s folder_files flap is open at {open_ + FOLDER_FLAP_S:.2f} s, after the first "
                         f"sheet starts its drop into the pocket ({first - FOLDER_DROP_S:.2f} s): an earlier open_s")
    out = {"lands": [round(x, 4) for x in lands]} if lands is not None else {}
    out.update({k: a[n] for k, n in (("openS", "open_s"), ("closeS", "close_s")) if a.get(n) is not None})
    return out


def quill_lines(a, part):
    """R396: quill_scroll's lines, each one's writing span [from, to] in seconds from its word ("lines_s"), in order and
    not overlapping (QuillScroll.tsx's QUILL_LINES_S when the entry gives none)."""
    lines = a["lines_s"]
    flat = [x for ab in lines for x in ab]
    if not (1 <= len(lines) <= QUILL_LINES_MAX and all(len(ab) == 2 for ab in lines) and flat[0] >= 0
            and all(x < y for x, y in zip(flat, flat[1:]))):
        raise SystemExit(f"the {part}'s quill_scroll lines_s {lines}: 1 to {QUILL_LINES_MAX} [from, to] spans in order, "
                         "none overlapping (more lines run into each other, Fable's L4)")
    return [[round(x, 4), round(y, 4)] for x, y in lines]


def piece_times(a, key, n, part):
    """R397: a piece's own moments in seconds from its word (tilt_chart's "draw_s", field_chips' "chips_s"): n of
    them, from 0 on, each after the one before."""
    ts = a[key]
    if not (len(ts) == n and ts[0] >= 0 and all(x < y for x, y in zip(ts, ts[1:]))):
        raise SystemExit(f"the {part}'s {a['art']} {key} {ts}: {n} seconds from its word, from 0 on, in order")
    return [round(x, 4) for x in ts]


def split_cue(kind):
    """A cue's event name and its gain: "whoosh@-6" is the whoosh 6 dB under its own level (Fable's M1); "pop" is 0."""
    base, _, g = str(kind).partition("@")
    return base, float(g) if g else 0.0


def cue_kind(base, gain_db=0.0):
    """The event name of a cue at a gain (split_cue's inverse)."""
    return f"{base}@{gain_db:g}" if gain_db else base


def sound_path(kind, sounds):
    """A stage cue's file: one of the made-in-code sounds (sounds: final_quick.sounds_for's), or (R396) a .wav in the
    motion library's sounds folder (SOUND_LIB: the Sounds bin and CATALOG.md's rows; Fable's M1) a steps file names. A
    gain after "@" (split_cue) doesn't change the file."""
    base, _ = split_cue(kind)
    if base in sounds:
        return sounds[base]
    p = SOUND_LIB / base
    if p.suffix.lower() == ".wav" and p.is_file() and p.parent == SOUND_LIB:
        return p
    raise SystemExit(f"the stage's sound {base!r} is neither a made-in-code cue ({sorted(sounds)}) nor a .wav in "
                     f"{SOUND_LIB}")


def quill_key(lines, size):
    """A quill_scroll's own key, from its lines and size: its scratch is named scratch_<key>... (research/overlay_build/
    qs1bs3/opening_r6/scratch.py), so a scratch made for other lines is refused (Fable's L6)."""
    norm = [[round(float(x), 4), round(float(y), 4)] for x, y in lines]
    return hashlib.sha1(json.dumps({"lines": norm, "size": size}, sort_keys=True).encode()).hexdigest()[:8]


def aside_sounds(a, t0, t1, part):
    """R396: an aside's own sound cues besides its "sound" at its word: "sounds", [[seconds from its word, sound], ...]
    or [s, sound, gain dB] (a house cue under its own level, Fable's M1); a sound is a stage cue (STAGE_SOUNDS) or a
    .wav in SOUND_LIB (sound_path), and ends before the piece's exit (a file by its length, Fable's L2). A
    quill_scroll's scratch_* file must carry the quill's quill_key (Fable's L6). Returns them on the stage's clock."""
    out, shown = [], t1 - t0 - ASIDE_OUT_S
    for c in a["sounds"]:
        dt, k, gain = (list(c) + [0.0])[:3]
        if isinstance(dt, dict):                  # R490: {"beat": j, "dt": x}, x after the piece's beat j (beats_of)
            bs = beats_of(a)
            if not (isinstance(dt.get("beat"), int) and 0 <= dt["beat"] < len(bs)):
                raise SystemExit(f"the {part}'s {a.get('art')} sound {k!r} names beat {dt.get('beat')!r}: it has "
                                 f"{len(bs)} beats")
            dt = bs[dt["beat"]] + dt.get("dt", 0.0)
        p = sound_path(k, dict.fromkeys(STAGE_SOUNDS))
        end = dt + (0.0 if p is None else media_s(p))
        if not (0 <= dt and end <= shown + 1e-6):
            raise SystemExit(f"the {part}'s {a.get('art') or a.get('icon')} sound {k!r} at {dt} s from its word runs "
                             f"to {end:.2f} s: it must end by {shown:.2f} s, before the piece's exit")
        if a.get("art") == "quill_scroll" and Path(k).stem.startswith("scratch_"):
            key = quill_key(a.get("lines_s") or QUILL_LINES_S, OPENING_ART["quill_scroll"]["size"])
            if not Path(k).stem.startswith(f"scratch_{key}"):
                raise SystemExit(f"the {part}'s quill_scroll scratch {k!r} wasn't made for its lines (key {key}): "
                                 "make it again (research/overlay_build/qs1bs3/opening_r6/scratch.py)")
        out.append([round(t0 + dt, 4), cue_kind(k, gain)])
    return out


def file_cues(sp, sounds):
    """{name: path}: the .wav cues a plan's steps file named (R396), for sp["sound_files"], which the mix check
    measures each cue against (Fable's M1)."""
    out = {}
    for t, k in list(sp.get("intro_sounds") or []) + list(sp.get("outro_sounds") or []):
        base, _ = split_cue(k)
        if base not in sounds:
            out[base] = str(sound_path(base, sounds))
    return out


def cue_s(kind, sound_files):
    """A cue's length in seconds, from its file (0.5 s when the file isn't known)."""
    f = sound_files.get(split_cue(kind)[0])
    return media_s(f) if f and Path(f).exists() else 0.5


def aside_cue_levels(path, at, cues, sound_files, sr=48000, fps=None):
    """R396 (Fable's M1): the intro asides' cues as the final plays them (path: a WAV of the stage's cues alone, starting
    at `at`) against the same cues summed from their own files at their gains (each side at the file's level, as a
    centred mono cue with final.PREMIERE_MONO_DB plays): every momentary window (400 ms) where the files' sum is heard
    within CUE_MATCH_LU of it, and each cue's own level (its file at its gain, alone). [cues: (t, kind) on the same
    clock as at; fps: each cue on its whole frame, as place_sounds places it (13.9867 s plays at 14.0 s at 30 fps).]"""
    import wave
    import numpy as np

    def mono(f):
        with wave.open(str(f)) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64) / 32768
            return x.reshape(-1, w.getnchannels())[:, 0], w.getframerate()
    with wave.open(str(path)) as w:
        n = w.getnframes()
    pred, own = np.zeros(n), {}
    for t, k in cues:
        base, g = split_cue(k)
        x, r = mono(sound_files[base])
        if r != sr:
            raise SystemExit(f"{sound_files[base]} is {r} Hz, not {sr}")
        x = x * 10 ** (g / 20)
        tf = round(t * fps) / fps if fps else t          # place_sounds' own frame (Fable's M1 fix, on r6's stem)
        i = int(round((tf - at) * sr))
        j0, j1 = max(0, i), min(n, i + len(x))
        if j1 > j0:
            pred[j0:j1] += x[j0 - i:j1 - i]
        own.setdefault(k, None)
    tmp = Path(path).with_name(Path(path).stem + "_predicted.wav")
    with wave.open(str(tmp), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(np.repeat(pred[:, None], 2, axis=1), -1, 1) * 32767).astype("<i2").tobytes())
    for k in own:
        base, g = split_cue(k)
        own[k] = round(max(v for _, v in ldn.momentary(sound_files[base])) + final.PREMIERE_MONO_DB + g, 1)
    got, want = dict(ldn.momentary(path)), dict(ldn.momentary(tmp))
    diffs = [(round(at + t, 2), round(got[t] - v, 1)) for t, v in want.items() if t in got and v > CUE_HEARD_LUFS + 15]
    worst = max(diffs, key=lambda d: abs(d[1])) if diffs else None
    return {"cues": [[round(t, 3), k] for t, k in cues], "own_lufs": own, "windows": len(diffs),
            "worst_window": worst, "ok": bool(diffs) and abs(worst[1]) <= CUE_MATCH_LU}


def aside_min_s(a, art):
    """The least time an art piece is up: OPENING_ART's (its whole motion; art_min_s for one its steps entry times), or
    the steps entry's own "min_s" for a label squeezed by its neighbours (Row Level's clone outro left R363's label
    1.38 s between the subscribe animation and the web address: two pulses, not four; David's call in the round's
    review), never under LABEL_MIN_S (one pulse, its glow a frame or so short)."""
    if a.get("min_s") is None:
        return art_min_s(a, art)
    if a.get("art") != "avatar_label" or a["min_s"] < LABEL_MIN_S:
        raise SystemExit(f"{a.get('art')}'s min_s {a['min_s']}: only the label may show less than its whole motion, "
                         f"and never under {LABEL_MIN_S} s (one pulse is {LABEL_PULSE_S} s)")
    return min(a["min_s"], art["min_s"])


def art_files(a, art, part="intro"):
    """An art piece's files for the aside's panel: OPENING_ART's "files", or its "files_light" where the steps entry
    asks for the light panel ("variant": "light", the style file's cream) and the piece has frames rendered for it
    (R541: 04-A's line, whose marks are light on the dark panel and dark on the light one). A piece timed by beats
    (BEAT_PIECES: a panel of rendered frames or clips) with no light set stops: its picture is made for the dark panel
    and would be drawn dark under an item that says light, or vanish on cream."""
    if a.get("variant", "dark") != "light":
        return art["files"]
    if art.get("files_light"):
        return art["files_light"]
    if a.get("art") in BEAT_PIECES:
        raise SystemExit(f"the {part}'s {a['art']} has nothing made for the light panel (OPENING_ART's "
                         "\"files_light\"): drop the entry's \"variant\": \"light\", or render it")
    return art["files"]


FRAMES_DATA = {"tj_line_l1": "tj_intros_r4.json", "tj_area_a1": "tj_intros_r4.json", "tj_flight_a1": "tj_intros_r4.json", "tj_flight_b1": "tj_intros_r4.json", "tj_flight_c1": "tj_intros_r4.json", "tj_flight_d1": "tj_intros_r4.json", "tj_season_s1": "tj_intros_r4.json", "tj_three_bk1": "tj_intros_r4.json", "tj_three_ak1": "tj_intros_r4.json", "tj_three_e1": "tj_intros_r4.json", "tj_treemap_f1": "tj_intros_r4.json", "tj_three_g1": "tj_intros_r4.json", "tj_three_h1": "tj_intros_r4.json", "tj_three_j1": "tj_intros_r4.json", "tj_three_ck1": "tj_intros_r4.json", "tj_three_tn1": "tj_intros_r4.json", "tj_three_rk1": "tj_intros_r4.json", "tj_three_cf1": "tj_intros_r4.json", "tj_three_cu1": "tj_intros_r4.json", "tj_three_cu3": "tj_intros_r4.json", "tj_three_cf3": "tj_intros_r4.json", "tj_three_gr1": "tj_intros_r4.json", "tj_three_cx1": "tj_intros_r4.json", "tj_three_cx4": "tj_intros_r4.json", "tj_three_ma1": "tj_intros_r4.json", "tj_three_rp1": "tj_intros_r4.json", "tj_three_lx1": "tj_intros_r4.json", "tj_three_fm1": "tj_intros_r4.json", "tj_three_fd1": "tj_intros_r4.json", "tj_three_xt1": "tj_intros_r4.json", "tj_three_un1": "tj_intros_r4.json", "tj_three_rl1": "tj_intros_r4.json", "tj_three_jn1": "tj_intros_r4.json", "tj_three_bl1": "tj_intros_r4.json", "tj_three_hx1": "tj_intros_r4.json", "tj_three_bg1": "tj_intros_r4.json", "tj_three_pa1": "tj_intros_r4.json", "tj_three_sa1": "tj_intros_r4.json", "tj_three_nv1": "tj_intros_r4.json", "qs_three_sm1": "tj_intros_r4.json", "qs_three_fc1": "tj_intros_r4.json", "qs_three_sk1": "tj_intros_r4.json", "qs_three_cb1": "tj_intros_r4.json", "qs_three_br1": "tj_intros_r4.json", "qs_three_hm1": "tj_intros_r4.json", "qs_three_pb1": "tj_intros_r4.json", "qs_three_cd1": "tj_intros_r4.json", "qs_three_sp1": "tj_intros_r4.json", "qs_three_pf1": "tj_intros_r4.json", "qs_three_wf1": "tj_intros_r4.json", "qs_three_dt1": "tj_intros_r4.json", "qs_three_ms1": "tj_intros_r4.json", "qs_three_nd1": "tj_intros_r4.json", "qs_three_tm1": "tj_intros_r4.json", "qs_three_pi1": "tj_intros_r4.json", "qs_three_mp1": "tj_intros_r4.json", "qs_three_ul1": "tj_intros_r4.json", "qs_three_bu1": "tj_intros_r4.json", "qs_three_bb1": "tj_intros_r4.json", "qs_three_la1": "tj_intros_r4.json", "qs_three_lw1": "tj_intros_r4.json", "qs_three_jo1": "tj_intros_r4.json", "qs_three_pv1": "tj_intros_r4.json", "qs_three_ag1": "tj_intros_r4.json", "qs_three_sq1": "tj_intros_r4.json", "qs_three_en1": "tj_intros_r4.json", "qs_three_sc1": "tj_intros_r4.json", "qs_three_rr1": "tj_intros_r4.json", "qs_three_pg1": "tj_intros_r4.json", "qs_three_cp1": "tj_intros_r4.json", "qs_three_th1": "tj_intros_r4.json", "qs_blender_mp1b": "tj_intros_r4.json", "qs_blender_mp1c": "tj_intros_r4.json"}
# the pieces whose frames Remotion plays by a data entry (remotion/src/overlays/data/<file>: the entry whose "frames"
# is the folder gives the prefix and the segments); frames_whole checks them before anything renders


def frames_whole(a, files, part="intro"):
    """A FRAMES_DATA piece's frames, checked before the plan goes on (Fable 5.2's review of 2026-11-10, 3: a set still
    rendering, or one the data file doesn't know, used to fail inside Remotion, after the stage plan and the render
    lock): the folder is in the motion library, the data file has the entry for it with as many segments as the piece
    has beats, running on from frame 1, and the folder holds every frame of them, none empty (a set rendered in two
    runs can have its tail before its middle: the second review, 3)."""
    name = FRAMES_DATA.get(a.get("art"))
    if not name or "frames" not in files:
        return
    folder, data_p = OPENING_ART_DIR / files["frames"], REMOTION / "src" / "overlays" / "data" / name
    why = None
    if not folder.is_dir():
        why = f"{folder} is not a folder in the motion library"
    elif not data_p.is_file():
        why = f"its data file {data_p} is missing"
    else:
        data = json.loads(data_p.read_text(encoding="utf-8"))
        e = next((v for v in data.values() if isinstance(v, dict) and v.get("frames") == files["frames"]), None)
        if e is None:
            why = f"{data_p.name} has no entry whose \"frames\" is {files['frames']}"
        else:
            segs = sorted(e["segments"].values())
            if len(segs) != len(BEAT_PIECES[a["art"]]["beats"]):
                why = f"its entry in {data_p.name} has {len(segs)} segments, the piece {len(BEAT_PIECES[a['art']]['beats'])} beats"
            elif segs[0][0] != 1 or any(y[0] != x[1] + 1 for x, y in zip(segs, segs[1:])):
                why = f"its entry's segments in {data_p.name} don't run on from frame 1 ({segs})"
            else:
                gone = [j for j in range(1, segs[-1][1] + 1)
                        if not ((f := folder / f"{e['prefix']}_f{j:03d}.png").is_file() and f.stat().st_size)]
                if gone:
                    why = (f"{folder} lacks {len(gone)} of its {segs[-1][1]} frames, the first "
                           f"{e['prefix']}_f{gone[0]:03d}.png (still rendering?)")
    if why:
        raise SystemExit(f"the {part}'s {a['art']} can't play its frames: {why}")


def aside_item(a, t0, t1, pub, part="intro"):
    """An opening aside as the stage draws it: an icon's pop-up, or with "art" a richer piece (OPENING_ART), its files put
    in the render's public folder; "icon" names it in words, and an art piece needs none. Its "box" is what it draws
    over, settled (check_c7_quick). part names it in the messages: the intro's, or the outro's label (R363)."""
    art = OPENING_ART.get(a["art"]) if a.get("art") else None
    name = a.get("icon") or a.get("art")
    item = {"icon": name, "t0": round(t0, 4), "t1": round(t1, 4), "outS": ASIDE_OUT_S, "size": ASIDE_SIZE_PX,
            "variant": a.get("variant", "dark"), "sound": a.get("sound", "pop")}
    if art:
        need = aside_min_s(a, art)
        if t1 - t0 < need:
            raise SystemExit(f"the {part}'s {a['art']} would show {t1 - t0:.2f} s, under the {need} s its motion "
                             "takes: a later until word, or a longer dur_s")
        files = art_files(a, art, part)
        frames_whole(a, files, part)
        item.update({k: v for k, v in art.items() if k not in ("files", "files_light", "reach", "min_s")}, art=a["art"],
                    files={k: opening_art_file(pub, f) for k, f in files.items()})
        item.update({k: a[k] for k in ("rows", "op", "split", "fontPx") if a.get(k) is not None})   # R362: a reused
                                                  # piece's own values (OpeningArt's rows_panel)
        if a["art"] == "folder_files":            # R396: its own sheets and flap
            item.update(folder_times(a, part))
        if a["art"] == "quill_scroll" and a.get("lines_s"):   # R396: its own lines
            item["lines"] = quill_lines(a, part)
        if a["art"] == "tilt_chart" and a.get("draw_s") is not None:     # R397: its own drawing
            item["drawS"] = piece_times(a, "draw_s", 2, part)
        if a["art"] == "field_chips" and a.get("chips_s") is not None:   # R397: its own moments
            item["chips"] = piece_times(a, "chips_s", 6, part)
        if a["art"] in BEAT_PIECES:               # R490: its moments, each on its own word (beats_on), and its words
            item["beats"] = beat_times(a, part)
            item.update({k: a[k] for k in ("name", "tag") if a.get(k) is not None})
        if a["art"] == "logo_card":               # R395: the logo is the video's own, from the motion library
            if not (a.get("logo") and (OPENING_ART_DIR / a["logo"]).is_file()):
                raise SystemExit(f"the {part}'s logo_card needs its logo, a picture in {OPENING_ART_DIR}: "
                                 f"{a.get('logo')!r}")
            item["files"] = {"logo": opening_art_file(pub, a["logo"])}
            from PIL import Image                 # its shape kept (Fable's L2): a wider logo isn't squeezed
            with Image.open(OPENING_ART_DIR / a["logo"]) as im:
                item["h"] = round(item["w"] * im.height / im.width)
        if a["art"] in ("plane_fly", "blender_charts"):   # R394: its clip plays from its word; shown longer, it would
            clip_s, shown = media_s(OPENING_ART_DIR / art["files"]["clip"]), t1 - t0 - ASIDE_OUT_S   # end early (R403)
            if clip_s < shown - 1e-3:
                raise SystemExit(f"the {part}'s {a['art']} clip runs {clip_s:.2f} s, under the {shown:.2f} s it's "
                                 "shown: an earlier until word, or a longer clip")
        if a["art"] == "screen_clip":             # the clip and its panel's size are the video's own
            clip = ROOT / (a.get("clip") or "")
            if not (a.get("clip") and clip.is_file()):
                raise SystemExit(f"the {part}'s screen_clip needs its clip (an .mp4, from {ROOT}): {a.get('clip')!r}")
            if not (a.get("w") and a.get("h")):
                raise SystemExit(f"the {part}'s screen_clip needs w and h, its panel's size")
            # it plays from its word to its fade; shorter, it would freeze on its last frame with no check seeing it, and
            # a re-voice moves the word while the clip keeps its length (Fable, R108)
            shown = t1 - t0 - ASIDE_OUT_S
            if media_s(clip) < shown - 1e-3:
                raise SystemExit(f"the {part}'s screen_clip {clip.name} runs {media_s(clip):.2f} s, under the "
                                 f"{shown:.2f} s it's shown: cut it again for this timing, or hold its last frame")
            item.update(files={"clip": screen_clip_file(pub, clip)}, w=a["w"], h=a["h"])
        elif a["art"] == "glance_table":          # R414: its table, its fill and its panel are the video's own
            miss = [k for k in ("years", "table", "fill_s", "w", "h") if a.get(k) is None]
            if miss:
                raise SystemExit(f"the {part}'s glance_table needs " + ", ".join(miss))
            if any(len(vs) != len(a["years"]) for _, vs in a["table"]):
                raise SystemExit(f"the {part}'s glance_table has a row without one value for each of its years")
            bad = [v for _, vs in a["table"] for v in vs if _num(v) is None]   # Fable's L2: the piece and
            if bad:                                                            # art_min_s count alike
                raise SystemExit(f"the {part}'s glance_table values must be plain decimals: {bad}")
            if a.get("mark", "fill") not in ("fill", "check"):   # R427 (Icon): a blue check beside each value instead of the fill
                raise SystemExit(f"the {part}'s glance_table mark must be 'fill' or 'check', not {a.get('mark')!r}")
            long_ = [v for _, vs in a["table"] for v in vs if len(v) > 5]
            if a.get("mark") == "check" and long_:             # Fable's M1 (R108, 2026-11-04): a 6-character value runs under
                raise SystemExit(f"the {part}'s glance_table values with a check must be 5 characters at most: {long_}")   # its check
            long_names = [n for n, _ in a["table"] if len(n) > 4]
            if a.get("mark") == "check" and long_names:        # Fable's L1 (R108 on R431): check mode's 70 px label column
                raise SystemExit(f"the {part}'s glance_table row names with a check must be 4 characters at most: "   # holds
                                 f"{long_names}")              # 4 characters of 28 px Courier (67 px)
            need_w = glance_check_w(len(a["years"]))
            if a.get("mark") == "check" and a["w"] < need_w:   # R431: the bigger check's columns (GlanceTable.tsx's
                raise SystemExit(f"the {part}'s glance_table with a check needs w of at least {need_w} for "   # CHECK_LABEL_W,
                                 f"{len(a['years'])} years, not {a['w']}")                                       # CHECK_CELL_W)
            off = [t for t, cue in a.get("sounds") or [] if cue == "tick" and abs(t - a["fill_s"]) > 0.01]
            if off:                                            # Fable's L3: the tick sounds as the cells fill or check (Icon's
                raise SystemExit(f"the {part}'s glance_table tick is at {off}, not its fill_s {a['fill_s']}")   # round 2)
            item.update(years=a["years"], table=a["table"], fillS=a["fill_s"], w=a["w"], h=a["h"])
            if a.get("mark"):                                  # Fable's L5: written only when given, so Background's plan is unchanged
                item["mark"] = a["mark"]
        elif a["art"] == "bars_table":            # R447: its bars, its rows and its panel are the video's own
            miss = [k for k in ("rows", "table_s", "w", "h") if a.get(k) is None]
            if miss:
                raise SystemExit(f"the {part}'s bars_table needs " + ", ".join(miss))
            rows = a["rows"]
            ok = lambda r: (len(r) == 2 and all(isinstance(x, str) for x in r)        # Fable's M1 (R108): a number
                            and _num(r[1].replace(",", "")) is not None               # would crash the component and
                            and math.isfinite(_num(r[1].replace(",", "")))            # lose its commas; L1: zero,
                            and _num(r[1].replace(",", "")) > 0)                      # negative, nan, inf
            if not (2 <= len(rows) <= 3) or not all(ok(r) for r in rows):
                raise SystemExit(f"the {part}'s bars_table rows must be two or three [name, number string] pairs, "
                                 f"each number over 0: {rows}")
            if a["table_s"] < BARS_GROWN_S:
                raise SystemExit(f"the {part}'s bars_table turns into its table at {a['table_s']} s, before its bars "
                                 f"have grown ({BARS_GROWN_S} s)")
            need_h = max(BARS_TALL_H, BARS_HEAD_H + len(rows) * BARS_ROW_H + (len(rows) - 1) * BARS_ROW_GAP + 32)
            if a["h"] < need_h:                        # Fable's L2: the tallest bar and its names, or the table, fit
                raise SystemExit(f"the {part}'s bars_table at h {a['h']} is too short: it needs {need_h} px")
            off = [t for t, cue in a.get("sounds") or [] if cue == "whoosh" and abs(t - a["table_s"]) > 0.01]
            if off:                                    # Fable's L3: the whoosh sounds as the bars become the rows
                raise SystemExit(f"the {part}'s bars_table whoosh is at {off}, not its table_s {a['table_s']}")
            item.update(tableS=a["table_s"], w=a["w"], h=a["h"])
        elif a["art"] == "term_card":             # R406: its words and its fitted panel are the video's own
            miss = [k for k in ("term", "meaning", "w") if not a.get(k)]
            if miss or not isinstance(a["w"], (int, float)):
                raise SystemExit(f"the {part}'s term_card needs " + (", ".join(miss) if miss else "w as a number")
                                 + " (its words, and its panel's width, fitted to them: R409)")
            from pipeline.edit import textfit     # R409 (Fable's M3): measured, never a hand-set height
            w_fit = textfit.fitted(a["term"], a["meaning"], a["w"] - textfit.INNER, bool(a.get("data")))
            if w_fit < a["w"]:                    # R451: a hand-set w is the most it may take; the panel is fitted
                print(f"  the {part}'s term_card w {a['w']} -> {w_fit}: fitted to its balanced lines (R451)")   # to
                a = {**a, "w": w_fit}             # its balanced lines (Fable's R108 review of R451, R3: soft, as the
            try:                                  # finished videos' hand-set cards were fitted to greedy lines)
                fit = textfit.panel(a["term"], a["meaning"], a["w"], bool(a.get("data")))
            except ValueError as e:
                raise SystemExit(f"the {part}'s term_card: {e}")
            if a.get("h") is not None and a["h"] < fit["h"]:
                raise SystemExit(f"the {part}'s term_card at h {a['h']} is shorter than its panel ({fit['h']} px)")
            item.update(term=a["term"], meaning=a["meaning"], w=a["w"], h=fit["h"], data=bool(a.get("data")))
        elif a["art"] == "pivot_lock" and (a.get("h") is not None or a.get("w") is not None):   # Fable's L2: its
            raise SystemExit(f"the {part}'s pivot_lock is drawn at its own 500 x 410 (its reach): no w or h")  # size
        elif a.get("h") is not None:              # a panel of fewer rows, shorter (never taller: the checks read
            if "h" not in art:                    # OPENING_ART's reach, which stays its full size)
                raise SystemExit(f"the {part}'s {a['art']} has no height to set (h is for a panel)")
            need = ROWS_PAD_PX + ROW_PX * len(a.get("rows") or [])   # OpeningArt's RowsPanel: its rows, 70 px each, in
            if a["h"] < need:                                        # 20 px padding; a shorter panel clips the last
                raise SystemExit(f"the {part}'s {a['art']} at h {a['h']} clips its rows: they need {need} px")
            item["h"] = min(a["h"], art["h"])
    if a.get("sounds"):                           # R396: cues of its own after its word (each sheet's whoosh)
        item["sounds"] = aside_sounds(a, t0, t1, part)
    if a.get("place"):
        item.update(cx=a["place"][0], cy=a["place"][1])
    elif not art:
        item.update(zip(("cx", "cy"), ASIDE_PLACES[a["side"]]))
    if art:
        if "cx" not in item:
            raise SystemExit(f"the {part}'s {a['art']} needs a place in the steps file")
        r = art["reach"] or (-item["w"] / 2, -item["h"] / 2, item["w"] / 2, item["h"] / 2)
        item["box"] = [item["cx"] + r[0], item["cy"] + r[1], item["cx"] + r[2], item["cy"] + r[3]]
    return item


def intro_layout(qs):
    """R612: True when the video's intro takes the side layout (stage.quick.intro_layout "side"); absent, False (the
    intro as it always was); anything else stops (a typo isn't the default, silently)."""
    lay = qs.get("intro_layout")
    if lay not in (None, "side"):
        raise SystemExit(f"stage.quick intro_layout is {lay!r}: \"side\" (R612: the avatar in the left third from the "
                         "first frame, the captions upper left, the art enlarged on the right), or leave it out")
    return lay == "side"


def side_item(item, art, s, left_x, W, H):
    """R612: an intro aside's item (aside_item's) as the side layout draws it. The label (drawn on him, "over_avatar")
    goes through the left third's pose (quick_pose's map: scale s about the frame's bottom centre, moved left_x), so
    it sits on the same spot of his shirt, at his size. A frames piece (FRAMES_DATA: PanelRender's panel) is scaled
    about its place by "k", the most that fits its settled box (OPENING_ART's reach) in SIDE_ART_BOX, and centred
    there; its "box" is that box as drawn, for the checks. Any other piece stops: nothing else is drawn to scale."""
    r = art["reach"] if art else None
    if item.get("over_avatar"):
        cx, cy = W / 2 + (item["cx"] - W / 2) * s + left_x, H - (H - item["cy"]) * s
        w, h = round(item["w"] * s), round(item["h"] * s)
        return {**item, "cx": round(cx, 1), "cy": round(cy, 1), "w": w, "h": h,
                "box": [round(cx - w / 2, 1), round(cy - h / 2, 1), round(cx + w / 2, 1), round(cy + h / 2, 1)]}
    if item.get("art") not in FRAMES_DATA or not r:
        raise SystemExit(f"the intro's side layout (R612) enlarges a frames piece (one of FRAMES_DATA's) on the right "
                         f"side: {item.get('art') or item.get('icon')!r} isn't one")
    b = SIDE_ART_BOX
    k = min(b["w"] / (r[2] - r[0]), b["h"] / (r[3] - r[1]))
    cx = b["x"] + b["w"] / 2 - (r[0] + r[2]) / 2 * k
    cy = b["y"] + b["h"] / 2 - (r[1] + r[3]) / 2 * k
    return {**item, "cx": round(cx, 1), "cy": round(cy, 1), "k": round(k, 4),
            "box": [round(cx + r[0] * k, 1), round(cy + r[1] * k, 1), round(cx + r[2] * k, 1), round(cy + r[3] * k, 1)]}


def avatar_still_file(run_dir, pub, W, H):
    """R245, R252: when the run's intro and outro are both the registered still (pipeline.edit.still_avatar), the
    still's own PNG in the stage's public folder (named by its source's name, size and time, made once): the final's
    avatar layer, and the picture its two moves into and out of the oval are rendered from (AvatarStage draws a .png
    src as a picture), so the layer and the moves show the same pixels. None for a render."""
    import hashlib
    from PIL import Image
    ra = json.loads((run_dir / "avatar" / "avatar.json").read_text(encoding="utf-8")).get("renders_alpha") or {}
    if any((ra.get(k) or {}).get("source") != "still" for k in ("opening", "recap")):
        return None
    pngs = {Path((ra[k].get("still") or {}).get("png") or "") for k in ("opening", "recap")}
    if len(pngs) != 1 or not next(iter(pngs)).is_file():
        raise SystemExit(f"the intro's and outro's stills aren't one picture on disk: {sorted(map(str, pngs))}")
    src = next(iter(pngs))
    with Image.open(src) as im:
        if im.size != (W, H) or im.mode != "RGBA":
            raise SystemExit(f"{src} is {im.size} {im.mode}, not a frame-sized RGBA picture")
    s = src.stat()
    name = f"avatar_still_{hashlib.sha256(f'{src.name}|{s.st_size}|{s.st_mtime_ns}'.encode()).hexdigest()[:8]}.png"
    if not (pub / name).exists():
        shutil.copy2(src, pub / name)
    return name


def media_s(path):
    """A media file's duration in seconds (its container's)."""
    return float(json.loads(subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of",
                                            "json", str(path)], capture_output=True, text=True,
                                           check=True).stdout)["format"]["duration"])


def alpha_union(path, t0, t1, q=4, rate=2.0):
    """Where a transparent clip draws (alpha REACH_ALPHA or more) at any of its frames from t0 to t1 s of its file,
    sampled rate times a second: a boolean mask at 1/q of its frame size, and q."""
    import numpy as np
    from pipeline.edit import alpha
    v = next(x for x in alpha.probe(path)["streams"] if x.get("width"))
    w, h = v["width"] // q, v["height"] // q
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", *alpha._decoder(path), "-ss", f"{max(0.0, t0):.4f}", "-i",
                          str(path), "-t", f"{max(0.05, t1 - t0):.4f}", "-vf", f"fps={rate},scale={w}:{h}", "-pix_fmt",
                          "rgba", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    n = len(raw) // (w * h * 4)
    if not n:
        raise SystemExit(f"no frames read from {path} ({t0:.2f} to {t1:.2f} s)")
    fr = np.frombuffer(raw[:n * w * h * 4], np.uint8).reshape(n, h, w, 4)[..., 3] >= REACH_ALPHA
    return fr.any(axis=0), q


def mask_box(mask, q):
    """A union mask's box in its frame's px: (x0, y0, x1, y1)."""
    import numpy as np
    ys, xs = np.nonzero(mask)
    return (int(xs.min()) * q, int(ys.min()) * q, (int(xs.max()) + 1) * q, (int(ys.max()) + 1) * q)


def quick_pose(qk, place, W, H):
    """AvatarStage's quickPose: a pose's maps (k, tx, ty: x' = k x + tx) from the render's frame to the stage, for the
    avatar and the room, and its window (x0, y0, x1, y1, rx, ry)."""
    if place == "box":
        b = qk["box"]
        m = (b["scale"], b["cx"] - b["personX"] * b["scale"], b["cy"] - H / 2 * b["scale"])
        return {"avatar": m, "room": m, "win": (b["cx"] - b["w"] / 2, b["cy"] - b["h"] / 2, b["cx"] + b["w"] / 2,
                                                b["cy"] + b["h"] / 2, b["w"] / 2, b["h"] / 2)}
    if place == "left":
        s = qk["leftScale"]
        return {"avatar": (s, W / 2 * (1 - s) + qk["leftX"], H * (1 - s)), "room": (1, 0, 0),
                "win": (0, 0, qk["leftW"], H, 0, 0)}
    return {"avatar": (1, 0, 0), "room": (1, 0, 0), "win": (0, 0, W, H, 0, 0)}


def quick_state(avatar, t):
    """AvatarStage's quickState: (from, to, p) at clip time t; settled when from == to."""
    frm = avatar["start"]
    for m in sorted(avatar["moves"], key=lambda m: m["at"]):
        if t < m["at"]:
            break
        # a move has ended by its end less 1 µs, as stretch() reads it: float noise isn't a move (Table Calculations round
        # 3's clone intro: "We'll" on the move's end frame, 22.0667 s, read p 0.9999999999999964 and stopped the final)
        if m["dur"] > 0 and t < m["at"] + m["dur"] - 1e-6:
            return frm, m["to"], min(1.0, max(0.0, (t - m["at"]) / m["dur"]))
        frm = m["to"]
    return frm, frm, 1.0


def to_src(m, box):
    """A stage box (x0, y0, x1, y1) in the render's own px under the map m (k, tx, ty)."""
    k, tx, ty = m
    return ((box[0] - tx) / k, (box[1] - ty) / k, (box[2] - tx) / k, (box[3] - ty) / k)


def mask_hits(mask, q, box):
    """Whether a union mask (1/q px) has any pixel inside box (its frame's px)."""
    h, w = mask.shape
    x0, y0 = max(0, int(box[0] // q)), max(0, int(box[1] // q))
    x1, y1 = min(w, int(math.ceil(box[2] / q))), min(h, int(math.ceil(box[3] / q)))
    return x1 > x0 and y1 > y0 and bool(mask[y0:y1, x0:x1].any())


SOUNDED_DB = -40.0               # under the line's speech level: silence, as breaths.beat_point's quiet_db


def last_sound_end(run_dir, plan):
    """Where the approved sequence's last spoken sound ends, in its seconds: in the clip the edit plays (the plan's
    "src", after the loudness pass: Fable, round 7), the end of the last frame from the last word's start louder than
    SOUNDED_DB under the clip's speech (breaths' frames and speech level), through the line's parts. Measured in the
    audio: ElevenLabs logs a word's end late (GOTCHAS)."""
    import numpy as np
    from pipeline.narration import breaths
    n = max(plan["narration"], key=lambda x: x["start"])
    w = timing.of(n)["words"][-1]
    src = run_dir / n["src"]
    feat = breaths._features_of(src)
    rel = feat[:, 0] - breaths.speech_level(feat)
    t = (np.arange(len(feat)) * breaths.HOP + breaths.WIN / 2) / breaths.SR
    loud = np.flatnonzero((t >= w["start"]) & (rel > SOUNDED_DB))
    if not len(loud):
        raise SystemExit(f"no sound found after {w['word']!r} in {n['line_id']} ({src.name})")
    end = float(t[loud[-1]] + breaths.WIN / 2 / breaths.SR)
    part = next((p for p in n["parts"] if p["in"] - 1e-6 <= end <= p["out"] + 1e-6), None)
    if part is None:
        raise SystemExit(f"{n['line_id']}: its last sound ({end:.2f} s into its clip) isn't in any of its parts")
    return part["at"] + end - part["in"]


def outro_still_clear(run_dir, approved_dir, plan, pipd, spot, f0, f1, said_end):
    """R235's still at the outro's spot from approved frame f0 to f1, against everything pipeline.edit.pip keeps the
    box off (blocked_frames: captions, overlays, marks, click targets, named things, the keep-clear list, the address
    bar at full frame, the pointer), leaving out only the camera's framing of the last line ("the whole of ...", its
    step's), which has sounded by f0: a whole runs to its clip's logged end, the silent tail after its last word. pip's
    caches are read from a temporary copy (the review folder is David's: never written). Returns [(frame, what)] where
    the spot is taken."""
    import tempfile
    from pipeline.edit import pip
    spans = json.loads((pipd / "pip_spans.json").read_text(encoding="utf-8"))
    extra = pip.keep_clear((spans.get("keep_clear") or {}).get("file"), approved_dir)
    fps, orig = plan["fps"], pip.src_obstacles
    if f0 / fps < said_end:
        raise SystemExit("the outro's still would start before the main body's last word has sounded")
    step = max(plan["narration"], key=lambda x: x["start"])["step"]
    mine = {(int(round(w["t0"] * fps)), f"the whole of {w['what']}") for w in plan.get("wholes") or []
            if w.get("step") == step}                 # the last line's own framing (Fable, round 7: not every whole)

    def src_obstacles(plan_, fps_, starts=()):
        return [o for o in orig(plan_, fps_, starts) if (o[0], o[3]) not in mine]
    with tempfile.TemporaryDirectory() as d:
        for name in ("overlay_hits.json", "named_boxes.json", "busy.npz"):
            if (pipd / name).exists():
                shutil.copy2(pipd / name, Path(d) / name)
        pip.src_obstacles = src_obstacles
        try:
            blocked, why, _ = pip.blocked_frames(run_dir, approved_dir, plan, Path(d), f"{plan['run_id']} full",
                                                 spans["frames"], extra)
        finally:
            pip.src_obstacles = orig
    i = pip.HOME.index(spot)
    return [(fr, why[i].get(fr, "?")) for fr in range(f0, f1) if blocked[i, fr]]


def series_setup(ser):
    """The steps file's quick.series -> (the intro's series layer, the final's series_render). Its design: SeriesCard,
    or another composition taking the same layer (quick.series.composition and layer.variant, e.g. OpeningCard's
    copperTide), checked against the known designs (cta.series_choice stops on anything else, naming it). The layer
    names a design other than SeriesCard, so AvatarStage (the stage's stills, --flat), the checks and markers that time
    it (cta.series_shown, series_settled) and the final's series layer (layers_quick: the composition alone) all take
    the same card."""
    comp, extra = ctas.series_choice(ser)
    layer = ctas.series_layer(ser["title"], ser["lines"], ser.get("t0_s"), comp, extra)
    return layer, {"id": comp, "layer": layer}


def laid_out_carry(g, doc, lines, plan):
    """R205 with R565 (job FC1, J2 01-A 2026-11-19): the carry an intro render would have had, for a render planned
    without one. A placement with no oval at the main body's first frame (R565) gives the intro's render no stay to
    carry (pip_render.plan_renders: carry None), so its upload is the line padded alone (PAD_S, the line, PAD_S) and
    nothing of the main body's first sentence is in it; but the stage still places the main body against the intro by
    where that sentence starts in the render (carry.at_s: nest_at, trim) and runs the clip to its end (carry.cut_s).
    Both come from the layout the still's registration and a carrying upload use (avatar.padded): the sentence starts
    the steps file's carry_into gap (R82, gap_between_lines + pause_at_part_boundary, as register does) after the line's
    clip ends (voice_at_s + voice_s), and its cut is found in its own audio (avatar.carry_part), so the main body's first
    line lands where a carrying render would have put it. Marked laid_out: the render holds silence there (the stage
    reads the intro's voice only up to at_s, and the avatar has faded out by then, plan_quick checks it)."""
    from pipeline.edit import avatar
    import tempfile
    step = next((st for st in doc["steps"] if st.get("graphics") == "opening"), None)
    ci = (step or {}).get("carry_into")
    if not ci:
        raise SystemExit("the intro render carries no line and the steps file's opening has no carry_into (R205): "
                         "nothing places the main body against it")
    pace = plan["settings"]["pacing"]
    gap = round(pace["gap_between_lines"] + pace["pause_at_part_boundary"], 3)     # R82, as register and graphics_now
    key = lines[ci["line_id"]]["key"]
    with tempfile.TemporaryDirectory() as td:
        _, cut = avatar.carry_part(key, ci["until_word"], Path(td) / "carry.wav", timing.provenance(lines[ci["line_id"]]))
    return {"key": key, "line_id": ci["line_id"], "until_word": ci["until_word"], "gap_s": gap, "cut_s": cut,
            "at_s": round(g["voice_at_s"] + g["voice_s"] + gap, 4), "laid_out": True}


def laid_out_short(g, c, trim, fade_at, fps):
    """Job FC1: for an intro render with a laid-out carry (laid_out_carry), why it can't serve, or None: the avatar's
    fade out (R565, from fade_at on the clip, FADE_S) must end a frame inside the render (its last drawn frame, at
    opacity near 0, still asks the render for one: Fable's R108 review), and so must the intro's voice, which the final
    reads up to carry.at_s (final_quick's voices, stage.voice)."""
    from pipeline.edit import pip
    gone, said = trim + fade_at + pip.FADE_S, c["at_s"] - 0.02
    if gone > g["length_s"] - 1 / fps + 1e-6 or said > g["length_s"] + 1e-6:
        return (f"the intro render ({g['length_s']:.2f} s, no carried line) ends before the avatar has faded out "
                f"({gone:.2f} s) or the voice is read ({said:.2f} s): render it again with the carry (R205)")
    return None


def plan_quick(run_dir, doc, plan, approved_dir, pub, pipd, dry=None):
    """Round 6 (R231, R232), all times in seconds on each clip:
      * intro: full frame on the cityscape; on "So" (the roadmap card's word) the avatar slides left and shrinks into
        the left third, the card unchanged on the right (the move ends as the word starts, the card sliding in from
        it); after "So, let's get started." the card grows into the Part 1 card while the avatar zooms down from the
        left third straight into the oval at the placement's first spot (pip_spans.json "handover"), over the card, no
        dissolve; the oval speaks the main body's first sentence (R205) and goes on as the box when the clip ends;
      * outro: the stage fades in over the approved sequence's last OUTRO_FADE_S (R100's dissolve) with the avatar in
        the oval at the outro's spot; once the sequence's last caption has gone the oval grows back, the cityscape
        filling the frame and the avatar landing in the left third, before "Let's recap." brings the recap card; in
        the pause before the call to action the card fades as the avatar returns to full frame (QuickArch03: full frame
        for it); David's own subscribe animation and url footage (ep03_cta.json) are Premiere clips above the stage,
        placed against our words by ep03's offsets; then the hard cut to the logo outro (R96).
    One left-third pose serves both clips: scaled by the steps file's quick.left_scale about the frame's bottom centre,
    its reach (every frame of both left-third stretches) card_gap_px left of the card.
    dry (R366's precheck, precheck_quick): no placement, approved round or render yet. A dict with "graphics" (the
    intro's and outro's records, as avatar.json's graphics_alpha), "N" (the plan's frames), "chapter" (the opening
    chapter card, as cards.json's layer), "caption_ends" (the captions' end frames) and "notes" (a list): every check
    that needs none of those runs as it does for the final; the ones that do are named in notes, and approved_dir and
    pipd may be None. The plan it returns is for the checks, not for a render."""
    from pipeline.edit import pip
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    lines = json.loads((ROOT / "exercises" / doc["exercise"] / "lines.json").read_text(encoding="utf-8"))
    log = (dry["graphics"] if dry else
           json.loads((run_dir / "avatar" / "avatar.json").read_text(encoding="utf-8"))["graphics_alpha"])
    clips_current(log, lines)
    skip = (lambda what: dry["notes"].append(f"left to the placement or the renders: {what}")) if dry else None
    st, rows_spec, qs = doc["stage"], doc["stage"]["card"], doc["stage"]["quick"]
    hk, hk2 = dict(word_hooks(doc, "opening")), dict(word_hooks(doc, "recap"))
    if dry:                                                 # R366's precheck: no placement or approved round yet
        spans = pjob = None
        dno = dry.get("no_oval") or {}                      # loop build 5f (Fable's finding 3 on 5d): the corner
        hand, N = {"intro_spot": None if dno.get("intro") else "bl",      # precheck's answer, so an end with no
                   "outro_spot": None if dno.get("outro") else "br",      # corner plans the no-oval path, as the
                   "box_up_at_end": None}, dry["N"]                       # stage will
    else:
        spans = json.loads((pipd / "pip_spans.json").read_text(encoding="utf-8"))
        pjob = json.loads((pipd / "pip_job.json").read_text(encoding="utf-8"))
        if spans["box"]["spots"] != {k: list(v) for k, v in pip.corners(W, H).items()}:
            raise SystemExit(f"{pipd}: its spots aren't pipeline.edit.pip's now; run the placement again")
        hand, N = spans["handover"], spans["frames"]
        if final.nest_frames(approved_dir, f"{plan['run_id']} full") != N:
            raise SystemExit(f"{pipd} was placed on a sequence of {N} frames, not the approved one")
        if (hand.get("intro_spot") is None or hand.get("outro_spot") is None) and not pip.no_oval_ok():
            raise SystemExit(f"{pipd} was placed with no oval at the "
                             + " and ".join(k for k in ("intro", "outro") if hand.get(f"{k}_spot") is None)
                             + " (R565, loop build 5d): the stage hands over without one only with AIDV_M07_CHECKS=1")
    # R565 (loop build 5d): a null spot is a hand-over without an oval: the intro's avatar fades out where it would
    # zoom down (FADE_S, as a stay ends) and the main body starts voice only; the outro's stage (the cityscape, the
    # avatar in the left third) fades in over FADE_S, ending on the main body's last frame, instead of growing out of
    # the oval
    no_in, no_out = hand.get("intro_spot") is None, hand.get("outro_spot") is None
    room = room_file(pub, W, H)
    # checkerUntil 0: Remotion merges the composition's defaultProps (STAGE_SAMPLE: a checkerboard for 2 s) into these
    base = {"fps": fps, "width": W, "height": H, "checkerUntil": 0}

    # the intro's timing, as round 5's (plan_stage)
    g = log["opening"]
    g = {**g, **timing.provenance_for(lines, g["line_id"], g["audio_key"])}
    words = words_of(lines[g["line_id"]])
    first = min(n["start"] for n in plan["narration"])
    c = g.get("carry")
    if not c and no_in:                                     # R565 with R205 (job FC1): no oval, so nothing of the
        c = laid_out_carry(g, doc, lines, plan)             # main body is seen in the render; placed by its layout
        g = {**g, "carry": c}
    if not c:
        raise SystemExit("the intro render carries no line (the steps file's carry_into, R205): render it again")
    # the clip starts OPEN_HEAD_S before the line's clip in the render: PAD_S, or later where the line was shortened
    # at its start (R234: avatar.json's voice_at_s takes the cut, so the clip opens in the pause before "In"); a render
    # that opens its mouth earlier records its own lead (open_head_s: Avatar V's, so the video opens on a closed mouth)
    nest_at = round((c["at_s"] - first - (g["voice_at_s"] - g.get("open_head_s", OPEN_HEAD_S))) * fps)
    trim = c["at_s"] - first - nest_at / fps
    tau = lambda t: g["voice_at_s"] + t - trim
    o = st["opening"]
    mv, ex = hk["quick.left_move"], o["expand"]             # round 4's move_left is 0.7 s: it would start inside "map"
    # the move to the left third fits the pause before its word in whole frames (none of a word under it, no caption
    # up while it moves): it ends on the frame the word starts in, and starts after the word before ends, shortening
    # from dur_s only as the pause needs (min_s, 0.4 s unless the steps file sets a shorter one for a voice whose pause
    # is shorter: Athena's 0.3, the rebuild; whole frames, so a 0.3 s floor and a 9-frame pause pass)
    so_t = tau(at_word(words, mv))
    end_f = math.floor(so_t * fps + 1e-6)
    prev = max(tau(w["end"]) for w in timing.of(lines[g["line_id"]])["words"] if tau(w["start"]) < so_t - 1e-6)
    start_f = max(end_f - round(mv["dur_s"] * fps), math.ceil(prev * fps - 1e-6))
    min_s = mv.get("min_s") or 0.4
    if min_s <= 0:
        raise SystemExit(f"left_move.min_s is {min_s}: the move needs a floor above 0")
    if end_f - start_f < math.ceil(min_s * fps - 1e-6):
        raise SystemExit(f"the pause before \"{mv['word']}\" holds only {(end_f - start_f) / fps:.2f} s for the move "
                         f"(left_move.min_s {min_s})")
    move_at, mv_s = start_f / fps, (end_f - start_f) / fps
    card_l = dry["chapter"] if dry else nest_card(approved_dir)
    inS = json.loads((REMOTION / "src" / "overlays" / "tokens.json").read_text(encoding="utf-8"))[
        "motion"]["composition"]["chapterCard"]["inS"]
    card_in = nest_at / fps + card_l["t0"]
    exp_at = card_in - ex["dur_s"]
    chapter = {"t0": card_in, "kicker": card_l.get("kicker", ""), "title": card_l["title"],
               "variant": card_l["variant"], "until": card_in + inS + 0.2}
    rows = [{"text": r["text"], "level": r["level"], "at": tau(at_word(words, hk[f"card[{i}]"]))}
            for i, r in enumerate(rows_spec)]
    said = c["at_s"] + c["cut_s"] - trim
    last_word = tau(timing.of(lines[g["line_id"]])["words"][-1]["end"])
    hold = 2.0 + 0.3 * max(0, len(rows_spec[-1]["text"].split()) - 5)
    for ok, what in ((exp_at >= rows[-1]["at"] + hold, f"the card grows {exp_at - rows[-1]['at']:.2f} s after its last "
                      f"row, under T7's {hold:.1f} s"),
                     (exp_at >= last_word - 1e-3, f"the zoom-down starts at {exp_at:.2f} s, before the intro's last word "
                      f"ends ({last_word:.2f} s)"),
                     (move_at >= 0, "the move to the left third starts before the clip")):
        if not ok:
            raise SystemExit(f"the intro's timing: {what}")
    dur = round((said + 0.1) * fps + 0.5 - 1e-6)
    s0 = spans["spans"][0] if spans else None           # the box goes on from the oval: up at frame 0 at the intro's
    if s0 is None and not no_in:                        # (the dry plan with no intro oval: nothing carried, 5f)
        skip("the box's first stay carrying the intro's oval past the clip's end")
    elif s0 is None:
        pass
    elif no_in:                                         # R565: no oval; the main body starts voice only
        if s0["spot"] != "hidden":
            raise SystemExit(f"the placement has no oval at the first frame, but the box's first span is {s0}")
    elif not (s0["spot"] == hand["intro_spot"] and s0["f0"] == 0 and s0["f1"] >= dur - nest_at):    # spot, and still
        raise SystemExit(f"the box's first stay ({s0}) doesn't carry the intro's oval past the clip's end")  # there
    # R237: an intro render whose upload carries the main body through the box's first stay (pip_render's plan; the
    # web-app render, avatar.register_webapp: carry.box_until_main_s) plays the whole stay: the clip runs to the stay's
    # end and the oval fades out there with the box's own fade, as the first main-body render fades in elsewhere
    exit_ = None
    if c.get("box_until_main_s") is not None and no_in:
        raise SystemExit("the intro render carries the box's first stay (R237), but the placement has no oval at the "
                         "first frame (R565): register the intro again without the carry through the stay")
    if c.get("box_until_main_s") is not None and s0 is None:
        skip("the intro render's carry through the box's first stay (R237)")
    elif c.get("box_until_main_s") is not None:
        if abs(c["main_from_s"] - first) > 0.5 / fps:    # the render's carried audio starts at the main body's first
            raise SystemExit(f"the intro render's carry starts at {c['main_from_s']} s of the main body, its first "
                             f"line at {first} s")
        if c["box_until_main_s"] * fps < s0["f1"] - 0.5:
            raise SystemExit(f"the intro render carries the box to {c['box_until_main_s']} s, its first stay runs to "
                             f"{s0['f1'] / fps:.3f} s")
        dur = nest_at + s0["f1"]
        if trim + dur / fps > g["length_s"] + 1e-6:
            raise SystemExit(f"the intro render ({g['length_s']:.2f} s) ends before the box's first stay does")
        fade = round(pip.FADE_S * fps)
        exit_ = {"style": "dissolve", "at": (dur - fade) / fps, "dur": fade / fps}

    # the outro's timing
    g2 = log["recap"]
    g2 = {**g2, **timing.provenance_for(lines, g2["line_id"], g2["audio_key"])}
    wl2 = timing.of(lines[g2["line_id"]])["words"]
    words2 = words_of(lines[g2["line_id"]])
    if g2.get("carry_out") and spans is None:
        skip("the outro render's carry from the box's last stay (R297)")
    elif g2.get("carry_out") and no_out:
        raise SystemExit("the outro render carries the box's last stay (R297), but the placement has no oval in the "
                         "outro (R565): register the outro again without the carry")
    elif g2.get("carry_out"):                               # R297: it opens on the box's last stay, which must be
        co, sl = g2["carry_out"], spans["spans"][-1]          # the placement's, up to the main body's end
        if not hand["box_up_at_end"] or abs(co["box_from_main_s"] * fps - sl["f0"]) > 0.5 or                 abs(co["until_main_s"] * fps - N) > 0.5:
            raise SystemExit(f"the outro render carries the main body from {co['box_from_main_s']} to "
                             f"{co['until_main_s']} s; the box's last stay is {sl['spot']} {sl['f0']} to {sl['f1']}")
    trim2 = outro_trim(g2, N, fps)
    tau2 = lambda t: g2["voice_at_s"] + t - trim2
    r2 = st["recap"]
    # job FA (02-E, David 2026-11-16: "an audio blip just before Let's recap"): card_on's optional "dt" (s) moves the
    # recap card and its pop off the aligner's word start, where that start is late on the voice's first sound (02-E's
    # "Let's" 0.1 s after it, so the pop fell inside the word; FA/pop_vs_onset.py measures every final's)
    card2 = tau2(at_word(words2, hk2["recap.card_on"]) + float((hk2["recap.card_on"] or {}).get("dt") or 0.0))
    end2 = g2["voice_at_s"] - trim2 + g2["voice_s"] + RECAP_TAIL_S
    cap_ends = dry["caption_ends"] if dry else [cu["end_frame"] for cu in json.loads(
        (approved_dir / "caption_titles.json").read_text(encoding="utf-8"))["cues"]]
    o0 = N - round(OUTRO_FADE_S * fps)                      # the approved sequence's frame where the outro starts
    last_cap = max([0.0] + [(e - o0) / fps for e in cap_ends if e > o0])
    grow_at = max(qs["outro_grow_from_s"], last_cap)        # it fades in as it grows (ep03), once the caption has gone
    grow_s = OUTRO_FADE_S - grow_at                         # the cityscape full by the sequence's last frame
    if no_out:                                              # R565: no oval to grow; the stage fades in over FADE_S,
        grow_at, grow_s = OUTRO_FADE_S - pip.FADE_S, pip.FADE_S   # whole by the main body's last frame. The body's
        # captions play inside the nested sequence, under the stage (check_outro_still, final_remotion), so the fade
        # waits for the last one to end, as the oval's growth does (loop build 5f, Fable's finding 2 on 5d)
        if last_cap > grow_at + 1e-6:
            raise SystemExit(f"the outro's stage would fade in at {grow_at:.2f} s (no oval, R565), before the main "
                             f"body's last caption ends ({last_cap:.2f} s): it would dissolve under the cityscape "
                             "mid-cue; end the last caption earlier")
    elif grow_s < qs["outro_grow_min_s"]:
        raise SystemExit(f"the outro's oval would grow in {grow_s:.2f} s (the last caption ends {last_cap:.2f} s in)")
    # R235: the avatar is there as the main body ends. The oval (a still of the outro render's first frame as the
    # stage draws it, R229, so the moving avatar takes over without a jump) fades in at the outro's spot on the first
    # whole frame after the main body's last word has sounded (measured in its audio: the oval never covers what the
    # last sentence is about while it is said), at least lead_s[0] and at most lead_s[1] before the growth
    lo, hi = qs["outro_oval_lead_s"]
    said_abs = last_sound_end(run_dir, plan)
    said_end = said_abs - o0 / fps                          # stage seconds
    still_t0 = max(math.ceil(said_end * fps - 1e-6) / fps, round((grow_at - hi) * fps) / fps)
    if no_out:                                              # R565: no oval's still; the stage only fades in once the
        if said_end > grow_at + 1e-6:                       # last word has sounded
            raise SystemExit(f"the outro's stage would fade in at {grow_at:.2f} s, before the main body's last word "
                             f"ends ({said_end:.2f} s): it would cover the screen while the last sentence is said")
    elif grow_at - still_t0 < lo - 1e-6:
        raise SystemExit(f"the main body's last word ends {grow_at - said_end:.2f} s before the outro's growth, under "
                         f"the oval's {lo} s lead: it would cover the screen while the last sentence is said")
    if no_out:                                              # (R565: no oval's still to place; loop build 5f)
        pass
    elif still_t0 > -pip.FADE_S and dry:                    # a stop unless the placement keeps the box up at the end
        dry["notes"].append(f"the oval's still would start {still_t0:.2f} s into the stage clip: a stop unless the "
                            "placement leaves the box up at the main body's end")
    elif still_t0 > -pip.FADE_S and not hand["box_up_at_end"]:
        raise SystemExit(f"the oval's still would start {still_t0:.2f} s into the stage clip; it fades in before it")
    # pip cleared the outro's spot only for its last OUTRO_S (Fable, round 7): the still's earlier frames are checked
    # here against everything the placement keeps the box off
    if dry and not no_out:
        skip("the outro's oval against what the placement keeps clear (outro_still_clear)")
    taken = [] if (dry or hand["box_up_at_end"] or no_out) else outro_still_clear(
        run_dir, approved_dir, plan, pipd, hand["outro_spot"], o0 + round(still_t0 * fps), o0 + round(grow_at * fps),
        said_abs)
    if taken:
        raise SystemExit(f"the outro's oval would cover {taken[0][1]} at the {hand['outro_spot']} spot (approved frame "
                         f"{taken[0][0]}, {len(taken)} frames): a shorter lead (quick.outro_oval_lead_s)")
    cta_at = tau2(at_word(words2, hk2["recap.subscribe"]))  # "If": the call to action
    full_end = math.floor((cta_at - qs["cta_lead_s"]) * fps + 1e-6) / fps            # a whole frame
    full_at = full_end - qs["cta_move_s"]
    before = max(tau2(w["end"]) for w in wl2 if tau2(w["start"]) < cta_at - 1e-6)
    if full_at < before - 1e-3 or card2 < OUTRO_FADE_S:   # (a millisecond: Redshift's web-app outro, the word
        # ending on the move's own frame, read 0.07 ms late from avatar.json's 4-decimal times, 2026-10-29)
        raise SystemExit(f"the outro's timing: the move to full frame ({full_at:.2f} s) starts before the word ahead of "
                         f"the call to action ends ({before:.2f} s), or the card comes before the stage is in")
    rows2 = [{"text": r["text"], "level": r["level"], "at": card2 + 0.5,
              "tick": tau2(at_word(words2, hk2[f"card[{i}].tick"]))} for i, r in enumerate(rows_spec)]
    cta = json.loads(CTA.read_text(encoding="utf-8"))
    sub, url = cta["subscribe"], cta["url"]
    anim = qs.get("subscribe")                              # R242, R243: the Remotion subscribe animation (the
    if anim:                                                # steps file's quick.subscribe), drawn by the stage on
        layer = ctas.subscribe_layer(anim["variant"], anim["text"],    # round 7's hooks, "subscribe" and "thumbs"
                                     {k: tau2(at_word(words2, hk2[f"fixed.{k}"])) for k in ("subscribe", "thumbs")})
        sub_t0, sub_s = layer["t0"], layer["t1"] - layer["t0"]
        sub = {"remotion": anim["variant"], "composition": ctas.COMPOSITIONS[anim["variant"]], "layer": layer,
               "sounds_s": {k: round(t - sub_t0, 4) for t, k in ctas.subscribe_moments(layer)}}
    else:                                                   # R232's original, a Premiere clip placed as QuickArch03
        sub_t0 = tau2(at_word(words2, hk2["cta.subscribe"])) + sub["start_after_word_s"]
        sub_s = media_s(sub["file"])
    url_t0 = tau2(at_word(words2, hk2["cta.url"])) + url["start_after_word_s"]
    url_media_s = media_s(url["file"])
    if sub_t0 < full_end or end2 - url_t0 > url_media_s - url["in_s"] or url_t0 < sub_t0 + sub_s:
        raise SystemExit(f"the call to action's timing: subscribe {sub_t0:.2f} s (full frame by {full_end:.2f}), url "
                         f"{url_t0:.2f} to {end2:.2f} s ({url_media_s:.1f} s of footage)")

    # X10 (R501, David 2026-11-06 on Pivot's 00:31): the avatar's face never jumps on a held shot. A render's one-frame
    # snap in a silence (face_jumps) shortly before the zoom into the oval starts the zoom earlier, its end kept on the
    # Part 1 card (the card's growth with it); one within COVER_LEAD_S of any move's start is under way with it; one in
    # the oval, the face at a third of its size, is listed; any other at full frame or in the left third stops, unless
    # the steps file's stage.face_jumps_ok names it ({"clip", "render_s", "why"}: David's call). Only the zoom is moved:
    # the outro's move to full frame keeps cta_move_s (span_splice and the call to action's timing count on it)
    from pipeline.edit import face_jumps as fj
    exp_s = ex["dur_s"]
    face = {"covered": [], "listed": [], "waived": [], "unused_waivers": []}
    if dry:
        skip("the renders' face jumps (X10, R501: measured on the renders)")
    else:
        def measured(reg):
            if reg.get("source") == "still" or reg.get("engine") == "still":   # a held still: nothing moves
                return []
            return fj.jumps(run_dir / reg["file"], run_dir / "avatar" / "face_jumps")

        got = fj.judge({"intro": measured(g), "outro": measured(g2)},
                       {"trim": trim, "move_at": move_at, "move_s": mv_s, "zoom_at": exp_at, "zoom_s": exp_s,
                        "card_in": card_in, "end": dur / fps,
                        "earliest": max(last_word, rows[-1]["at"] + hold)},   # as the checks above: after the last
                       {"trim": trim2, "grow_at": grow_at, "grow_s": grow_s,     # word and T7's hold
                        "full_at": full_at, "full_s": qs["cta_move_s"], "end": end2},
                       doc["stage"].get("face_jumps_ok") or [], fps)
        if got["stops"]:
            raise SystemExit(fj.stop_text(got["stops"]))
        (exp_at, exp_s), face = got["zoom"], got["face"]

    # the left third: one pose for both clips, measured on every frame of both left-third stretches
    s = qs["left_scale"]
    side_l = intro_layout(qs)                               # R612: the intro's side layout (off unless the video asks)
    if dry:                                                 # the reach is measured on the renders: none yet
        rend_i, rend_o = pub / (Path(g["file"]).stem + ".webm"), pub / (Path(g2["file"]).stem + ".webm")
        x0 = x1 = W / 2
        left_x = (CARD_BOX["x"] - qs["card_gap_px"]) - W / 2
        skip("the left third's reach and margin (measured on the renders)")
    else:
        rend_i, rend_o = small(run_dir / g["file"], pub / (Path(g["file"]).stem + ".webm")), \
            small(run_dir / g2["file"], pub / (Path(g2["file"]).stem + ".webm"))
        m_i, q = alpha_union(rend_i, (0.0 if side_l else move_at) + trim, exp_at + exp_s + trim)   # (R612: from 0)
        m_o, _ = alpha_union(rend_o, grow_at + trim2, full_end + trim2)
        x0 = min(mask_box(m_i, q)[0], mask_box(m_o, q)[0])
        x1 = max(mask_box(m_i, q)[2], mask_box(m_o, q)[2])
        left_x = (CARD_BOX["x"] - qs["card_gap_px"]) - W / 2 - (x1 - W / 2) * s
        if W / 2 + (x0 - W / 2) * s + left_x < qs["left_margin_min_px"]:
            raise SystemExit(f"at {s} the avatar's reach runs past the frame's left edge: a smaller left_scale")

    def box_x(reg):
        """Where the oval centres the person (R299: never a jump at a hand-over). On the still (still_avatar's
        registration) the still's centre, as the box's still pictures are cut; on a real render that render's own
        person (person_x), which pip_render.oval_clips also cuts the outro's carried last stay at."""
        if reg.get("source") == "still" or reg.get("engine") == "still":   # (an API render has no source: its own)
            return pjob["still"]["person_x"]
        return round(person_x(run_dir / reg["file"]), 1)

    def quick(render, spot, person_x):
        cx, cy = pip.corners(W, H)[spot]
        return {"room": room, "leftScale": s, "leftX": round(left_x, 2), "leftW": CARD_BOX["x"] - qs["card_gap_px"] // 2,
                "box": {"cx": cx, "cy": cy, "personX": person_x, "scale": pip.SCALE, "w": pip.OVAL_W, "h": pip.OVAL_H,
                        "featherPx": pip.FEATHER_PX, "full": room, "inside": room}}

    # R532 (G36), G28: the roadmap card's rows as large as its width allows and its panel fitted to them; the recap
    # card the same, or (quick.outro_picture) the take's finished chart under its rows at the house sizes
    road_s = road_k(rows_spec)
    road = road_box(rows_spec, road_s)
    opic = outro_picture(run_dir, qs, rows_spec, pub)
    card2_box, card2_k = (opic["card_box"], 1.0) if opic else (road, road_s)
    if no_in:                                               # R565: the avatar leaves as a stay ends, where the
        exit_ = {"style": "dissolve", "at": exp_at, "dur": pip.FADE_S}   # zoom-down would start (FADE_S)
        if c.get("laid_out"):                               # (job FC1) the render holds the line padded alone (the
            short = laid_out_short(g, c, trim, exp_at, fps)  # precheck too: the record is the registered render's)
            if short:
                raise SystemExit(short)
    intro = {**base, "durationInFrames": dur, "design": "quick",
             # R612's side layout: in the left third from the first frame, so no move there (the roadmap card still
             # comes in on the move's word, move_at + mv_s, and times.intro_move stays that moment for the readers)
             "avatar": {"src": rend_i.name, "trimBeforeS": trim, "start": "left" if side_l else "full",
                        "moves": ([] if side_l else [{"at": move_at, "dur": mv_s, "to": "left"}])
                        + ([] if no_in else [{"at": exp_at, "dur": exp_s, "to": "box"}]),
                        **({"exit": exit_} if exit_ else {}),
                        # the oval centres on the person as the box does, so the two meet at the hand-over (with no
                        # oval, R565, the box's numbers are unused: HOME's first spot stands in)
                        "quick": quick(rend_i, hand["intro_spot"] or pip.HOME[0], 0 if dry else box_x(g))},
             "backdrop": {"src": room, "until": exp_at + exp_s},
             "card": {"t0": move_at + mv_s, "t1": chapter["until"] + 1, "outS": 0.5, "box": road, "k": road_s,
                      "rows": rows, "variant": card_l["variant"], "expand": {"at": exp_at, "dur": exp_s}},
             "chapter": chapter}
    # R242, R243: the "Amazon Quick Series" card in the intro's first seconds (the steps file's quick.series), drawn
    # by the stage over the avatar; gone before the avatar moves to the left third
    ser = qs.get("series")
    intro_cue, ser_render = [], None
    if ser:
        intro["series"], ser_render = series_setup(ser)
        if ctas.series_shown(intro["series"])[1] > move_at:
            raise SystemExit(f"the series card shows until {ctas.series_shown(intro['series'])[1]:.2f} s, into the "
                             f"move to the left third ({move_at:.2f} s)")
        intro_cue = [[t, k] for t, k in ctas.series_moments(intro["series"])]
    # R294 (David's I1, Redshift round 1): the opening stretch's pop-ups beside him at full frame, each on a word its
    # line names (the steps file's quick.asides: icon, word, until, side), gone before he moves to the left third and
    # after the series card has gone (R500: or, for a piece David passed in its idea video, "series_why", while the
    # card is up and 48 px clear of it, clear_of_series); each pops with its sound
    # R318, R332: an aside with "art" is a richer piece (OPENING_ART, AvatarStage's OpeningArt), with a sound of its own
    # ("sound", null for none); "caption_side_until" sends the captions from its word to that word to the side (R332)
    asides, shown = [], []
    icons = (REMOTION / "src" / "overlays" / "vendor" / "tabler" / "icons.ts").read_text(encoding="utf-8")
    for i, a in enumerate(qs.get("asides") or []):
        art = OPENING_ART.get(a["art"]) if a.get("art") else None
        if a.get("art") and art is None:
            raise SystemExit(f"the intro's aside art {a['art']!r} isn't one of {sorted(OPENING_ART)}")
        if not art and f'"{a["icon"]}":' not in icons:   # Remotion would fail on it mid-render (Fable's review)
            raise SystemExit(f"the intro's aside icon {a['icon']!r} isn't one of the vendored Tabler icons")
        lead = a.get("lead_s", 0.0)               # R490: a piece whose motion starts before its word (the plug's clip
        if not 0 <= lead <= LEAD_MAX_S:          # 0.64 s before "connection" clicks on it), its word its anchor
            raise SystemExit(f"the intro's {a.get('art') or a.get('icon')} lead_s {lead}: 0 to {LEAD_MAX_S} s")
        t0 = tau(at_word(words, hk[f"quick.asides[{i}]"])) - lead
        t1 = (tau(at_word(words, hk[f"quick.asides[{i}].until"])) + a.get("hold_s", ASIDE_HOLD_S)
              if a.get("until") else t0 + a.get("dur_s", 4.0))
        # R603 (job FA, 01-A's TN1, David 2026-11-16: "its exit may overlap the presenter's move"): "exit_over_move"
        # lets the piece's exit run during the move to the left third, ending as the move ends, so a finished piece
        # whose last words run up to the move stays up longer; opt-in per aside, nothing else changes
        cap = move_at + mv_s if a.get("exit_over_move") else move_at - ASIDE_CLEAR_S
        t1 = min(t1, cap)
        gone = ctas.series_shown(intro["series"])[1] if intro.get("series") else 0.0
        early = t0 < gone and clear_of_series(a, intro.get("series"))   # R500: an approved piece beside the card
        if t1 - t0 < ASIDE_MIN_S or (t0 < gone and not early):
            raise SystemExit(f"the intro's aside on {a['word']!r} would show {t0:.2f} to {t1:.2f} s (the series card "
                             f"gone at {gone:.2f} s, the move to the left third at {move_at:.2f} s)")
        if a.get("beats_on"):                     # R490: each beat on its own word, in seconds from t0 (beat_times)
            a = {**a, "_beats": [tau(at_word(words, hk[f"quick.asides[{i}].beats_on[{j}]"])) + x.get("dt", 0.0) - t0
                                 for j, x in enumerate(a["beats_on"])]}
        if a.get("art") in BEAT_PIECES:           # G29 (R490): the move waits for the piece, never cuts it short
            need = aside_min_s(a, OPENING_ART[a["art"]])
            if t1 - t0 < need - 1e-6:
                raise SystemExit(f"the intro's {a['art']} needs {need:.2f} s up (its last beat's part whole at "
                                 f"{t0 + beats_of(a)[-1] + BEAT_PIECES[a['art']]['done_s']:.2f} s, a {beat_read_s(a)} s read "
                                 f"and the {ASIDE_OUT_S} s exit), but the move to the left third at {move_at:.2f} s "
                                 f"leaves it {t1 - t0:.2f} s: the move must start at {t0 + need + ASIDE_CLEAR_S:.2f} s "
                                 f"or later, {t0 + need + ASIDE_CLEAR_S - move_at:.2f} s more pause before its word "
                                 "(G29)")
        item = aside_item(a, t0, t1, pub)
        if side_l:                                # R612: the label on his shirt in the left third, the frames piece
            if a.get("caption_side_until"):       # enlarged on the right side; the captions are upper left throughout
                raise SystemExit(f"the intro's side layout (R612) keeps the captions upper left: {a.get('art')!r} "
                                 "can't send them to the side (caption_side_until)")
            item = side_item(item, art, s, left_x, W, H)
        if a.get("caption_side_until"):
            item["caption_side"] = [round(t0, 4), round(tau(at_word(words, hk[f"quick.asides[{i}].caption_side_until"])), 4)]
        for path, spec, land in lands_on_checks(a, i):   # R395 (Fable's M2): the sheets land at fixed seconds from the
            gap = tau(at_word(words, hk[path])) - t0           # word; a re-voice would move "files" (R396: each sheet's)
            if abs(gap - land) > FOLDER_LAND_TOL_S:
                raise SystemExit(f"the intro's {a['art']} lands a sheet {land} s after {a['word']!r}, but "
                                 f"{spec.get('word')!r} comes {gap:.2f} s after it: another word for the piece, or move "
                                 "the drops (the entry's lands_s, or OpeningArt.tsx FOLDER_LANDS_S)")
        asides.append(item)
        if not item.get("over_avatar"):           # R615: every piece but the label drawn on him, against its words
            shown.append({"name": a.get("art") or a.get("icon"), "t0": t0, "t1": t1, "box": item.get("box"),
                          "until_at": (tau(at_word(words, hk[f"quick.asides[{i}].until"])) if a.get("until") else None),
                          "why": a.get(EXIT_EARLY_WHY), "capped": t1 >= cap - 1e-6,
                          # G29: where a picture that changes in place starts to change (R447's bars into the table)
                          "first_change_s": a.get("table_s") if a.get("art") == "bars_table" else None})
    popup_span_notes(shown, dry)                  # G29 (R412): each opening pop-up up 3 s, listed (before R615's
    from pipeline.edit.checks import passed_video  # stop, so a precheck that stops there still lists them)
    art_exit_stop(shown, [{**w, "start": tau(w["start"]), "end": tau(w["end"])}
                          for w in timing.of(lines[g["line_id"]])["words"]], so_t, prev, mv, dry,
                  passed=isinstance(plan, dict) and bool(passed_video(plan)))
    on_him = [a for a in asides if a.get("over_avatar")] if dry and side_l else []
    if on_him:                                    # R612: in the side layout the label's place is his left-third pose's,
        skip("the side layout's label against the art (its place is the left third's, measured on the renders)")
    clash = asides_clash([a for a in asides if a not in on_him])   # which the dry plan only stands in for
    if clash:
        raise SystemExit(f"the intro's asides {clash}: two pieces drawn over each other (a later word or a shorter "
                         "hold for the first; a piece that hands over to the next in its place takes hold_s 0)")
    if asides:
        intro["asides"] = asides
        intro_cue += [[a["t0"], a["sound"]] for a in asides if a["sound"]]
        intro_cue += [list(c) for a in asides for c in a.get("sounds") or []]      # R396: an aside's own cues
    # the outro: the oval fades in over the main body (the box's own fade) and grows to fill the frame over it, as
    # David's ep03 mask does, landing him in the left third; the still cityscape takes over as it lands (R100: the
    # voice 0.2 s after the main body's last frame)
    outro = {**base, "durationInFrames": round(end2 * fps), "design": "quick",       # no fade: the oval's still has
             "fadeInS": pip.FADE_S if no_out else 0,          # faded in before the clip (R235), or the box is up;
             "fadeInAt": grow_at if no_out else 0,            # R565 (no oval): the whole stage fades in over FADE_S
             "avatar": {"src": rend_o.name, "trimBeforeS": trim2, "start": "left" if no_out else "box",
                        "moves": ([] if no_out else [{"at": grow_at, "dur": grow_s, "to": "left", "wide": True}])
                        + [{"at": full_at, "dur": qs["cta_move_s"], "to": "full"}],
                        # centred as the box is, so the room inside meets it exactly at a hand-over (R299)
                        "quick": quick(rend_o, hand["outro_spot"] or pip.HOME[0], 0 if dry else box_x(g2))},
             "backdrop": {"src": room, "from": grow_at if no_out else OUTRO_FADE_S, "until": end2 + 1},
             "card": {"t0": card2, "t1": full_at, "outS": qs["cta_card_out_s"], "box": card2_box, "k": card2_k,
                      "rows": rows2, "variant": card_l["variant"],
                      **({"picture": {"src": opic["src"], "box": opic["box"]}} if opic else {})}}
    if anim:
        outro["subscribeAnim"] = sub["layer"]
    # R363: the "Avatar David" label flashes again in the outro, where the intro had it on his shirt, on the line that
    # names him: only the label (it's drawn on him), with him at full frame, once the subscribe animation has gone from
    # over the shirt (Fable, R108: its pill spans y 772 to 900), and gone before the web address writes on
    if anim:                                                # SubscribeCta.tsx: the brand pill has faded by t1 - 0.2
        sub_gone = sub["layer"]["t1"] - (SUB_BRAND_GONE_S if sub["layer"]["variant"] == "brand" else 0.0)
    else:
        sub_gone = sub_t0 + sub_s
    oas = []
    for i, a in enumerate(qs.get("outro_asides") or []):
        art = OPENING_ART.get(a.get("art") or "")
        if not (art and art.get("over_avatar")):
            raise SystemExit(f"the outro's aside {a.get('art') or a.get('icon')!r} isn't the label: only the label is "
                             "drawn in the outro (R363)")
        t0 = max(tau2(at_word(words2, hk2[f"quick.outro_asides[{i}]"])), sub_gone)
        t1 = min(t0 + a.get("dur_s", 4.0), url_t0 - ASIDE_CLEAR_S)   # aside_item stops one under the label's min_s
        need = aside_min_s(a, art)
        if t0 < full_end or t1 - t0 < need:
            raise SystemExit(f"the outro's label would show {t0:.2f} to {t1:.2f} s, its motion needs {need} s: "
                             f"after he's back at full frame ({full_end:.2f} s), its word "
                             f"({tau2(at_word(words2, hk2[f'quick.outro_asides[{i}]'])):.2f} s) and the subscribe "
                             f"animation's end ({sub_gone:.2f} s), and gone before the web address ({url_t0:.2f} s), R363")
        oas.append(aside_item(a, t0, t1, pub, "outro"))
    if oas:
        outro["asides"] = oas
    f = lambda t: round(t * fps)
    ser_l = intro.get("series")
    ser_tr = [list(ctas.series_shown(ser_l)[:1]) + [ctas.series_settled(ser_l)[0]],
              [ctas.series_settled(ser_l)[1], ctas.series_shown(ser_l)[1]]] if ser_l else []
    ser_f = [f(ctas.series_settled(ser_l)[0] + 0.1), f(ser_l["t0"] + 3.0)] if ser_l else []
    sub_f = ([f(sub["layer"]["bell"]) + 2, f(sub["layer"]["thumb"]) + 14, f(sub_t0 + 5.0)] if anim else [])
    return {"fps": fps, "design": "quick", "intro": intro, "intro_tails": {"quick": intro},
            "avatar_still": None if dry else avatar_still_file(run_dir, pub, W, H), "series_render": ser_render,
            "intro_split": f(exp_at) - 6, "nest_at": nest_at, "intro_trim_s": trim, "intro_render": g,
            "intro_carries_first_stay": bool(exit_) and not no_in, "face_jumps": face,   # X10 (R501)
            "outro_picture": opic, "road": {"k": road_s, "box": road},      # R532: the card's measures
            "first_line_s": first, "intro_sounds": intro_cue + [[move_at + mv_s, "pop"]] + [[r["at"], "tick"] for r in rows],
            "outro": outro, "outro_tails": {"quick": outro}, "outro_split": f(full_at) - 6, "outro_render": g2,
            "outro_trim_s": trim2,
            # R235: the subscribe animation's whoosh, bell and R137 click on its own moments (ep03_cta.json sounds_s)
            "outro_sounds": [[card2, "pop"]] + [[r["tick"], "tick"] for r in rows2]
            + [[a["t0"], a["sound"]] for a in outro.get("asides") or [] if a["sound"]]   # R363 (Fable, R108)
            + [list(c) for a in outro.get("asides") or [] for c in a.get("sounds") or []]   # R396
            + [[sub_t0 + t, k] for k, t in sorted(sub.get("sounds_s", {}).items(), key=lambda kv: kv[1])],
            **({"intro_layout": "side"} if side_l else {}),  # R612 (only then: every other plan is written as before)
            **({"no_oval": {"intro": no_in, "outro": no_out}} if no_in or no_out else {}),   # R565 (loop build
            # 5d): faded, not the oval (only then: a plan with both ovals is written as before)
            "outro_still": None if (hand["box_up_at_end"] or no_out) else {    # (the box is there already)
                "t0": still_t0, "fade_s": pip.FADE_S, "said_end": said_end, "lead_s": grow_at - still_t0},
            "cta": {"subscribe": ({"t0": sub_t0, "s": sub_s, **sub} if anim else
                                  {"file": sub["file"], "t0": sub_t0, "s": sub_s, "alpha": sub["alpha"],
                                   "sounds_s": sub.get("sounds_s", {})}),
                    "url": {"file": url["file"], "t0": url_t0, "t1": end2, "in_s": url["in_s"],
                            "motion": url["motion"], "fade_out_s": url["fade_out_s"], "alpha": url["alpha"]}},
            "pip": {"dir": str(pipd) if pipd else None, "handover": hand, "frames": N},
            "left": {"scale": s, "x": round(left_x, 2), "reach_x": [x0, x1],    # his widest reach on the stage
                     "reach_px": [round(W / 2 + (x0 - W / 2) * s + left_x, 1), round(W / 2 + (x1 - W / 2) * s + left_x, 1)]},
            "times": {"intro_move": move_at, "intro_expand": exp_at, "intro_carry": c["at_s"] - trim,
                      "intro_end": dur / fps, **({"intro_box_out": exit_["at"]} if exit_ and not no_in else {}),
                      **({"intro_fade_out": exit_["at"]} if no_in else {}),
                      **({"outro_fade_in": grow_at} if no_out else {}),
                      "outro_oval_in": None if no_out else still_t0, "outro_grow": grow_at, "outro_card": card2,
                      "outro_full": full_at,
                      "outro_cta": cta_at, "outro_subscribe": sub_t0, "outro_url": url_t0, "outro_end": end2,
                      "outro_visit": url_t0 - url["start_after_word_s"], "outro_cta_full": full_end,
                      **({"intro_series_in": ser_l["t0"], "intro_series_gone": ctas.series_shown(ser_l)[1]}
                         if ser_l else {}),
                      **({"outro_bell": sub["layer"]["bell"], "outro_thumb": sub["layer"]["thumb"],
                          "outro_subscribe_end": sub["layer"]["t1"]} if anim else {})},
            # what moves or fades on purpose (the still checks skip text there: a fading word measures low)
            "transients": {"intro": [[move_at, move_at + mv_s + MOTION_S], [exp_at, chapter["until"] + 0.3]]
                           + [[r["at"], r["at"] + ROW_IN_S] for r in rows] + ser_tr
                           + ([[exit_["at"], dur / fps]] if exit_ else []),
                           "outro": [[0, OUTRO_FADE_S], [card2, card2 + MOTION_S + ROW_IN_S],
                                     [full_at - qs["cta_card_out_s"], full_end + 0.05]]},
            "check_frames": {"intro": ser_f + [f(move_at) + 9, f(move_at + mv_s) + 20, f(exp_at) + 6,
                                               f(exp_at) + 12, f(exp_at + exp_s) + 3, f(card_in) + 40,
                                               nest_at + 50]
                             # (R237's carried stay; not R565's fade out, whose s0 is voice only, or none in the
                             # dry plan: loop build 5f)
                             + ([nest_at + s0["f1"] // 2, dur - 20, dur - 4] if exit_ and not no_in else []),
                             "outro": [3, f(grow_at) + 4, f(OUTRO_FADE_S) + 2, f(card2) + 25, f(full_at) + 8,
                                       f(full_end) + 6, f(sub_t0) + 60, f(url_t0) + 90] + sub_f}}


def graphics_now(run_dir, doc, plan, lines, tmp, notes):
    """The intro's and outro's records for the precheck: avatar.json's (graphics_alpha) where they were made from the
    line's clip now; otherwise the still's timing worked out as pipeline.edit.still_avatar.register works it (the
    line padded, carrying its next line), in memory, its upload in tmp, avatar.json untouched (a round's chain
    registers the still later, R245; a HeyGen round renders again)."""
    from pipeline.edit import avatar, still_avatar
    p = run_dir / "avatar" / "avatar.json"
    log = dict((json.loads(p.read_text(encoding="utf-8")).get("graphics_alpha") or {}) if p.exists() else {})
    pace = plan["settings"]["pacing"]
    gap = round(pace["gap_between_lines"] + pace["pause_at_part_boundary"], 3)      # R82, as register
    for step in doc["steps"]:
        seq = step.get("graphics")
        if seq not in ("opening", "recap"):
            continue
        line = lines[step["narration"]["line_id"]]
        if seq in log and avatar.same_clip(log[seq]["audio_key"], line["key"]):
            continue
        c = step.get("carry_into")
        carry = (lines[c["line_id"]]["key"], c["until_word"], gap) if c else None
        up = Path(tmp) / f"_precheck_{seq}.wav"
        _, parts = avatar.padded(avatar.CACHE / f"{line['key']}.mp3", up, carry,
                                 timing.provenance(lines[c["line_id"]]) if c else None)
        if carry:
            parts["carry"]["line_id"] = c["line_id"]
        g = {"line_id": step["narration"]["line_id"], "audio_key": line["key"], "voice_at_s": parts["voice_at_s"],
             "voice_s": parts["voice_s"], "pad_s": avatar.PAD_S, "source": "still", "engine": "still",
             "file": f"graphics/{seq}_precheck.webm", "length_s": still_avatar.wav_s(up)}
        if parts.get("carry"):
            g["carry"] = parts["carry"]
        g.update(timing.provenance_for(lines, g["line_id"], g["audio_key"]))
        log[seq] = g
        notes.append(f"the {seq} graphic's record is from another clip or missing: checked on the still's timing "
                     "(register the still, or render again, before the final)")
    return log


def hook_case_notes(doc, lines):
    """A word hook whose word, as the steps file spells it, first appears in its line later than the match at_word
    takes (it matches without case): Conditional Formatting's label on "Color" landed on the first sentence's
    "color" (INTERVENTIONS D9). Listed, with the nth that would take the spelled word."""
    out = []
    for seq in ("opening", "recap"):
        step = next((s for s in doc["steps"] if s.get("graphics") == seq), None)
        if not step:
            continue
        ws = [w["word"] for w in timing.of(lines[step["narration"]["line_id"]])["words"]]
        bare = lambda w: re.sub(r"[^A-Za-z0-9']", "", w)
        for path, spec in word_hooks(doc, seq):
            if spec.get("after") or spec.get("nth", 1) != 1:
                continue
            want = bare(spec["word"])
            hits = [i for i, w in enumerate(ws) if norm(w) == norm(want)]
            exact = [i for i, w in enumerate(ws) if bare(w) == want]
            if hits and exact and exact[0] != hits[0]:
                out.append(f"the {seq} hook {path} on {spec['word']!r} takes {ws[hits[0]]!r} (word {hits[0] + 1}); "
                           f"the word as spelled is word {exact[0] + 1}: nth {hits.index(exact[0]) + 1} would take it")
    return out


def precheck_quick(run_dir, doc, plan, chapter, caption_ends, tmp, named=None, cards=()):
    """R366: the quick stage's checks before the layers, the overlay round, the placement and any render, so a final
    no longer stops on them after 25 minutes of rendering (INTERVENTIONS B4, D8, D9, D17): plan_quick in its dry mode
    (the move's floor, every hook, the intro's and outro's timing, the series card, the asides and their clashes, the
    label, the call to action), R294's still stretches (W7), and the hooks whose spelled word comes later than the one
    they take. chapter: the opening chapter card (the precheck's time_cards layer); caption_ends: the captions' end
    frames; tmp: a scratch folder (the stage's assets are copied there, not into the run's stage_public).
    Returns {"stop": the first stop or None, "still": R294's findings, "notes": [...], "times": the stage's times}.
    R565 (loop build 5b; the switch, pipeline.edit.m07, on): "corners" is pip.precheck_corners' result (named: the
    precheck's named boxes): a moment the oval needs a corner none keeps clear (the body's first frame, the outro's
    oval) is the stop if nothing stopped first; the voice-only stretches it can't fill are notes, with the tracker's
    line. Its "no_oval" ends (loop build 5f) are planned without the oval there (dry["no_oval"]): the oval's stops are
    skipped there and the no-oval path's own are tried."""
    run_dir, tmp = Path(run_dir), Path(tmp)
    corners = None
    from pipeline.edit import m07
    if m07.on():
        from pipeline.edit import pip
        corners = pip.precheck_corners(plan, ROOT / "exercises" / doc["exercise"], named or (), cards=cards)
    if (doc.get("stage") or {}).get("design") != "quick":
        return {"stop": None, "still": [], "notes": ["not the quick design: no stage precheck"], "times": None}
    if chapter is None:
        return {"stop": "no chapter card in the manifest: the stage's Part 1 hand-over has nothing to land on",
                "still": [], "notes": [], "times": None}
    lines = json.loads((ROOT / "exercises" / doc["exercise"] / "lines.json").read_text(encoding="utf-8"))
    notes = hook_case_notes(doc, lines)
    dry = {"N": plan["durationInFrames"], "chapter": chapter, "caption_ends": list(caption_ends), "notes": notes,
           # loop build 5f (Fable's finding 3 on 5d): an end the corner precheck finds no corner at is planned with no
           # oval there, as the placement and the stage will (pip.placement's null spot, plan_quick's no-oval path)
           "no_oval": dict((corners or {}).get("no_oval") or {})}
    try:
        dry["graphics"] = graphics_now(run_dir, doc, plan, lines, tmp, notes)
        sp = plan_quick(run_dir, doc, plan, None, tmp, None, dry=dry)
    except SystemExit as e:
        return {"stop": str(e), "still": [], "notes": notes + _corner_notes(corners, first_too=True), "times": None,
                "corners": corners}
    return {"stop": (corners or {}).get("stops", [None])[0] if corners and corners["stops"] else None,
            "still": check_intro_still(sp), "notes": notes + _corner_notes(corners), "times": sp["times"],
            "corners": corners}


def _corner_notes(corners, first_too=False):
    """R565: the corner precheck's further stops (first_too: its first as well, when the stage stopped first) and its
    listed stretches, and the tracker's line, as notes."""
    if not corners:
        return []
    return (corners["stops"][0 if first_too else 1:] + corners["listed"]
            + ([f"tracker (X6, R565): {corners['tracker']}"] if corners["tracker"] else []))


def outro_trim(g2, N, fps):
    """The outro render's second at the stage's start (the approved sequence's frame N less OUTRO_FADE_S): PAD_S less
    RECAP_HEAD_S; for a render that opens on the main body's end (R297, its carry_out), the main-body second there less
    the carried audio's first, its line still RECAP_HEAD_S into the outro (checked, to a frame)."""
    c = g2.get("carry_out")
    if not c:
        return PAD_S - RECAP_HEAD_S
    trim = (N - round(OUTRO_FADE_S * fps)) / fps - c["main_from_s"]
    if abs(g2["voice_at_s"] - trim - RECAP_HEAD_S) > 1.0 / fps:
        raise SystemExit(f"the outro render's line starts {g2['voice_at_s'] - trim:.3f} s into the outro, not "
                         f"{RECAP_HEAD_S} (its upload's gap isn't pip_render.OUTRO_GAP_S?)")
    return trim


def voice(run_dir, g, trim, until, plan, out, tag):
    """The avatar's own voice for a clip: its uploaded audio from trim to until (render time), through the round's
    loudness chain (R177), as a mono file; and its clip level. A mono clip in this XML plays at its file's LUFS in
    Premiere's mix, 3 dB under the narration inside the nested sequence (the mix check measured -14.4 against -11.4,
    stage_review_r2; GOTCHAS), so the level adds final.PREMIERE_MONO_DB as pipeline.edit.ppro.final does. An outro
    render that opens on the main body's end (R297, carry_out) has the main body's own narration until it ends: muted,
    as the main body plays it already."""
    ld, lk = plan["settings"]["loudness"], plan["loudness"]
    up = run_dir / "avatar" / json.loads((run_dir / "avatar" / "avatar.json").read_text(encoding="utf-8"))[
        "renders_alpha"][tag]["upload"]
    dst = out / f"voice_{tag}.wav"
    c = g.get("carry_out")
    mute = (c["until_main_s"] - c["main_from_s"]) - trim if c else 0.0
    af = (f"volume=0:enable='lt(t,{mute:.4f})'," if mute > 0 else "") + ldn.chain(ld, lk["makeup_db"]) +         ",aresample=48000"
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{trim:.4f}", "-i", str(up), "-t",
                    f"{until - trim:.4f}", "-af", af, "-ac", "1", "-c:a", "pcm_s16le", str(dst)], check=True)
    return dst, round(lk["voice_lufs_after"] + final.PREMIERE_MONO_DB - ldn.measure([dst])[0], 1)


def audio_clip(track, ids, files, name, start, path, fps, gain_db):
    """A mono WAV on a sound track, as pipeline.edit.premiere places the narration, at gain_db."""
    n = pr.probe_frames(path, fps, whole=True)
    c = pr.clipitem(track, ids, name, start, start + n, 0, n, n, fps, premiereChannelType="mono")
    c.remove(c.find("alphatype"))
    files.el(c, path, frames=n, audio={"rate": 48000, "channels": 1})
    st = pr.sub(c, "sourcetrack")
    pr.sub(st, "mediatype", "audio")
    pr.sub(st, "trackindex", 1)
    if gain_db:
        e = pr.sub(pr.sub(c, "filter"), "effect")
        for tag, v in (("name", "Audio Levels"), ("effectid", "audiolevels"), ("effectcategory", "audiolevels"),
                       ("effecttype", "audiolevels"), ("mediatype", "audio")):
            pr.sub(e, tag, v)
        prm = pr.sub(e, "parameter", authoringApp="PremierePro")
        for tag, v in (("parameterid", "level"), ("name", "Level"), ("valuemin", 0), ("valuemax", 3.98109),
                       ("value", f"{10 ** (gain_db / 20):.5f}")):
            pr.sub(prm, tag, v)
    return c


def meets_stage(sp):
    """Where a registered still (pipeline.edit.still_avatar, R245) meets the stage's own oval at the same corner, so
    the box there shows the stage's picture of it rather than pip's corner picture (the stage draws the oval in
    Remotion, about a fifth softer than pip's Lanczos picture: a one-frame step at the hand-over on a picture that
    doesn't move, 2c's review): "intro", the box's first stay after an intro clip that doesn't carry it; "outro", a
    last stay up at the main body's end (pip's box_up_at_end), which the outro clip takes over. {"intro": bool,
    "outro": bool}; a render (moving) needs neither."""
    still = lambda key: (sp.get(key) or {}).get("source") == "still"
    return {"intro": still("intro_render") and not sp.get("intro_carries_first_stay")
            and not (sp.get("no_oval") or {}).get("intro"),                 # R565 (loop build 5d): no oval to meet
            "outro": still("outro_render") and bool(((sp.get("pip") or {}).get("handover") or {}).get("box_up_at_end"))}


def avatar_drawn(clip, t):
    """False where the stage clip draws no avatar at t: before its whole-stage fade in starts (fadeInS, fadeInAt: the
    outro with no oval, R565) or once its exit has ended (the intro with no oval; R237's carried stay)."""
    av = clip.get("avatar") or {}
    if clip.get("fadeInS") and t < (clip.get("fadeInAt") or 0.0) - 1e-6:
        return False
    ex = av.get("exit")
    return not (ex and t >= ex["at"] + ex["dur"] - 1e-6)


def first_frame(t, fps):
    """The first frame at or after t s on a clip (its frame k shows t = k / fps)."""
    return math.ceil(t * fps - 1e-6)


def avatar_affine(clip, t):
    """AvatarStage's avatar map at clip time t (quickPose, mixed through a move as mixPose): (k, tx, ty)."""
    av, W, H = clip["avatar"], clip["width"], clip["height"]
    frm, to, p = quick_state(av, t)
    a, b = (quick_pose(av["quick"], x, W, H)["avatar"] for x in (frm, to))
    return tuple(u + (v - u) * p for u, v in zip(a, b))


def pose_keys(clip, a, b):
    """The avatar's picture held from frame a to b - 1 of a stage clip, as linear keys [(frame, k, tx, ty)]: one at
    a, the frames either side of each move's start and end, one at b - 1. Linear between them is the plan's own path
    (each move is linear in time; Premiere's Scale and Center keys are linear), at every frame; only moves between
    full frame and the left third may fall inside."""
    fps, av, ks = clip["fps"], clip["avatar"], {a, b - 1}
    for m in av["moves"]:
        k0, k1 = first_frame(m["at"], fps), first_frame(m["at"] + m["dur"], fps)
        if k1 <= a or k0 >= b:
            continue
        frm = quick_state(av, (k0 - 1) / fps)[0] if k0 > 0 else av["start"]
        if m["to"] not in LAYER_PLACES or frm not in LAYER_PLACES:
            raise SystemExit(f"a move to {m['to']} at {m['at']:.2f} s falls inside the avatar's picture ({a} to {b})")
        ks |= {k for k in (k0 - 1, k0, k1 - 1, k1) if a <= k < b}
    return [(k, *avatar_affine(clip, k / fps)) for k in sorted(ks)]


def keyed_affine(keys, k):
    """A picture's map at frame k between its linear keys (held before the first and after the last, as Premiere)."""
    if k <= keys[0][0]:
        return keys[0][1:]
    for x, y in zip(keys, keys[1:]):
        if k <= y[0]:
            u = (k - x[0]) / (y[0] - x[0])
            return tuple(p + (q - p) * u for p, q in zip(x[1:], y[1:]))
    return keys[-1][1:]


CHAPTER_TSX = REMOTION / "src" / "overlays" / "ChapterCard.tsx"


def handover_scrim_s():
    """Seconds from the nest's Part 1 card's start until it covers the screen, where the hand-over ends (layers_quick):
    ChapterCard.tsx's scrim, prog(a, 0, inS * HANDOVER_SCRIM), at tokens' scrimOpacity. Stops when either has changed:
    a card that never covers the screen, or a fade of another length, would show the recording through it as the
    hand-over ends (Fable, R108 review of the layers, L7)."""
    tok = json.loads((REMOTION / "src" / "overlays" / "tokens.json").read_text(encoding="utf-8"))
    if tok["color"].get("scrimOpacity") != 1:
        raise SystemExit(f"tokens.json's scrimOpacity is {tok['color'].get('scrimOpacity')}: the Part 1 card never "
                         "covers the screen, so the stage's hand-over can't end on it (build the final --flat)")
    m = re.search(r"const scrim = prog\(a, 0, inS \* ([0-9.]+)\)", CHAPTER_TSX.read_text(encoding="utf-8"))
    if not m or float(m.group(1)) != HANDOVER_SCRIM:
        raise SystemExit(f"{CHAPTER_TSX.name}'s scrim isn't prog(a, 0, inS * {HANDOVER_SCRIM}) any more: set "
                         "stage.HANDOVER_SCRIM to its share of inS (or build the final --flat)")
    return tok["motion"]["composition"]["chapterCard"]["inS"] * HANDOVER_SCRIM


def handover_card(sp, approved_dir):
    """The approved round's card the stage's Part 1 hand-over ends on (layers_quick): the one starting at the stage's
    chapter (cards.json, nest seconds), which must be a chapter_card (an opaque scrim once in, handover_scrim_s; another
    layout, a see-through one, would show the recording as the hand-over ends: Fable, R108 review of the layers, L7).
    Returns its layer; stops otherwise."""
    fps, ch = sp["fps"], sp["intro"]["chapter"]
    t0 = ch["t0"] - sp["nest_at"] / fps
    cards = json.loads((approved_dir / "cards.json").read_text(encoding="utf-8"))
    at = [c["layer"] for c in cards if abs(c["layer"]["t0"] - t0) < 0.5 / fps]
    if len(at) != 1 or at[0].get("layout") != "chapter_card":
        raise SystemExit(f"the approved round's card at {t0:.3f} s ({approved_dir / 'cards.json'}) is "
                         f"{[c.get('layout') for c in at] or 'none'}, not one chapter_card: the stage's Part 1 "
                         "hand-over ends on it (build the final --flat)")
    return at[0]


ASIDE_PLACES = {"left": (300, 430), "right": (1620, 430)}   # R294: a pop-up's centre beside him at full frame (frame
                                                            # px; he fills about x 580 to 1380, the captions y 900 on)
ASIDE_SIZE_PX = 280                 # its plate's height (its width 1.18 of it)
ASIDE_HOLD_S = 1.0                  # it holds this long past its until word's start
ASIDE_OUT_S = 0.4                   # its way out
ASIDE_MIN_S = 1.5                   # shorter than this it can't be seen: the steps file is wrong
ASIDE_CLEAR_S = 0.1                 # gone this long before he moves to the left third
LEAD_MAX_S = 1.0                    # R490: an aside's lead_s, its start before its word, at most
ROW_PX, ROWS_PAD_PX = 70, 40        # OpeningArt.tsx's RowsPanel: each row's height, and the panel's padding top and bottom
SUB_BRAND_GONE_S = 0.2              # SubscribeCta.tsx's brand pill: shrunk and faded by its t1 - 0.2 (R363's label waits)
OPENING_ART_DIR = Path("D:/Videos/Global Assets/motion-library/art/opening")   # CATALOG.md
FOLDER_LAST_LAND_S = 2.47           # OpeningArt.tsx's FOLDER_LANDS_S[-1]: folder_files' last sheet, after its word
FOLDER_LAND_TOL_S = 0.15            # ... within this of its "lands_on" word (Fable's M2)
FOLDER_OPEN_S, FOLDER_CLOSE_S = 0.57, 2.72   # OpeningArt.tsx's: its flap opens and shuts, after its word
FOLDER_FLIGHT_S = 0.62              # ... a sheet's flight from above the frame
FOLDER_SHUT_S = 0.54                # ... the flap's 0.4 s close and its bump (0.32 s on, 0.22 s): shut this long after
FOLDER_SHEETS_MAX = 4               # ... its FOLDER_SLOTS: 1 to 4 sheets (R396)
READ_S = 2.0                        # T7: an overlay's last part up this long before its exit (art_min_s)
STAGE_SOUNDS = ("pop", "tick", "whoosh", "bell", "roll", "storm", "click")   # final_quick.sounds_for's cues
SOUND_LIB = Path("D:/Videos/Global Assets/motion-library/sounds")   # tools/overlay_sounds.py's OUT (CATALOG.md)
QUILL_REACH = (-190, -265, 255, 142)   # quill_scroll at size 380: the scroll and the quill leaning past its top and
                                      # right roll, settled (measured on its frames: x -188 to 254, y -262 to 140)
FOLDER_LANDS_S = [1.55, 1.99, 2.47]  # OpeningArt.tsx's: folder_files' sheets, when its entry gives none
FOLDER_FLAP_S = 0.45                # ... its flap's opening from open_s (Fable's M2)
FOLDER_DROP_S = 0.2                 # ... a sheet's last, straight drop into the pocket: the flap must be open by then
POP_S = 0.76                        # the pop (tokens.json motion.pop.durationS): a sheet flies after it (Fable's L3)
QUILL_LINES_S = [[0.18, 1.08], [1.23, 2.08], [2.23, 3.08], [3.23, 3.83]]   # QuillScroll.tsx's, when its entry gives none
QUILL_LINES_MAX = 6                 # QuillScroll's scrollLayout runs more lines into each other (Fable's L4)


def clear_of_series(a, series):
    """R500 (G1, R498): an intro aside may start while the series card is still up only when its steps entry gives
    "series_why" (whose approval: G1's preview, which David passed with its panel in at 3.6 s beside the card) and
    its settled box (OPENING_ART's reach about its place) is clear of the series card's box with SERIES_CLEAR_PX to
    spare; R294's order (pop-ups after the series card) holds for every other aside."""
    art = OPENING_ART.get(a.get("art") or "")
    if not (a.get("series_why") and str(a["series_why"]).strip() and art and art.get("reach") and series
            and series.get("box")):
        return False
    cx, cy = a.get("place") or (art["cx"], art["cy"])
    r, b = art["reach"], series["box"]
    return (cx + r[2] + SERIES_CLEAR_PX <= b["x"] or cx + r[0] - SERIES_CLEAR_PX >= b["x"] + b["w"]
            or cy + r[3] + SERIES_CLEAR_PX <= b["y"] or cy + r[1] - SERIES_CLEAR_PX >= b["y"] + b["h"])


SERIES_CLEAR_PX = 48                # R500: an early aside's box this far from the series card's, at least


def asides_clash(items):
    """R403 (Fable's M1 on Level-Aware round 3): the first two planned asides that would be drawn over each other, their
    boxes overlapping while both are up, in words; "" when none. Abutting (one's t1 the other's t0, as pivot_lock hands
    over to blender_charts on "any") passes. Only pieces with a box (OPENING_ART's) are compared; every stage plan built
    before it (208 intros and outros, 2026-11-03) passes."""
    ov = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            if a.get("box") and b.get("box") and ov(a["box"], b["box"]) and a["t0"] < b["t1"] and b["t0"] < a["t1"]:
                return (f"{a.get('art') or a.get('icon')} ({a['t0']:.2f} to {a['t1']:.2f} s) and "
                        f"{b.get('art') or b.get('icon')} ({b['t0']:.2f} to {b['t1']:.2f} s)")
    return ""


ART_AFTER_S = 0.5                   # R615 (David, 2026-11-18: "an intro art animation needs to stay on the screen a half
                                    # second beyond the last word"; 04-C's RL1 left on "needs", before "both", at 0:16.7):
                                    # an opening piece starts to leave this long after the last word it shows, at least
ART_HANDOVER_S = 0.5                # R615: the next piece takes its place within this of its end: a hand-over, not an
                                    # exit (Level-Aware's term card to its rows panel on "level", hold_s 0)
EXIT_EARLY_WHY = "exit_early_why"   # an aside's waiver for R615: the reason, in David's words
ART_PAUSE_SPARE_S = 0.3             # R615's stop names a pause this much over the least that passes: the voiced gap comes
                                    # out about 0.1 s under its pause_s, the rest is margin (the fix round's pauses left
                                    # each intro's art 0.62 to 0.75 s after its last word, R615_INTROS.md)


def art_exits(pieces, words, land_at):
    """R615 (opening art stays up at least 0.5 s after the last word of the sentence it shows): each opening piece's
    exit against the words over it. All times in one clock (the stage clip's seconds, or the line's own).

    pieces: [{"name", "t0", "t1" (as planned: its exit runs the ASIDE_OUT_S before t1), "until_at" (the start of its
    "until" word, None when it has none), "box" (what it draws over, or None), "why" (its "exit_early_why")}], every
    aside but one drawn on the presenter (the label is about him, not about a sentence). words: the intro line's timed
    words ({"word", "start", "end"}). land_at: the start of the word the move to the left third lands on.

    The last word a piece shows is the last one that starts before its "until" word (the steps file's own statement
    of where its words end), or before the word the move lands on when that comes first (no piece outlasts the move);
    one with no "until" shows whatever is being said when it starts to leave, so it passes only in a pause that
    long: give it an until word. Its exit starts ART_AFTER_S or more after that word ends. A piece whose place the next takes (their boxes overlap, the next up within ART_HANDOVER_S
    of its end) hands over: the art changes, nothing leaves, and it is not measured against the words. A piece with
    a reason in "exit_early_why" is let through (a call of David's on one video, recorded where it is made).

    Returns one dict a piece, in order: {"name", "exit_at", "last" (the word, None when no word comes before),
    "last_end", "margin_s" (exit_at - last_end), "state": "ok", "short" (the rule broken), "handover" or "waived"}.
    Found on the seven intros of 2026-11-18 as David saw them (research/tj2_04_fix/R615_INTROS.md: RL1 0.50 s
    before "both" ended) and passed by all seven as fixed (tests/test_stage_art_exit_r615.py)."""
    over = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    out = []
    for p in pieces:
        exit_at = p["t1"] - ASIDE_OUT_S
        cut = min(land_at, exit_at if p.get("until_at") is None else p["until_at"])
        last = max((w for w in words if w["start"] < cut - 1e-6), key=lambda w: w["start"], default=None)
        margin = exit_at - last["end"] if last else None
        handed = any(o is not p and p.get("box") and o.get("box") and over(p["box"], o["box"])
                     and p["t1"] - ASIDE_OUT_S - 1e-6 <= o["t0"] <= p["t1"] + ART_HANDOVER_S for o in pieces)
        state = ("ok" if last is None or margin >= ART_AFTER_S - 1e-6 else
                 "handover" if handed else "waived" if p.get("why") else "short")
        out.append({"name": p["name"], "exit_at": round(exit_at, 4), "last": last["word"] if last else None,
                    "last_end": round(last["end"], 4) if last else None,
                    "margin_s": round(margin, 4) if last else None, "state": state})
    return out


def art_exit_stop(shown, words, land_at, prev_end, mv, dry=None, passed=False):
    """R615 in the stage's plan (plan_quick, so the precheck's dry plan and the build both): art_exits' "short" pieces
    stop it, each with what would fix it. shown: art_exits' pieces, each with "capped" (its end is the move's, not its
    own until word's); prev_end: the end of the word before the one the move lands on (mv: the steps file's
    left_move). With the switch off (pipeline.edit.m07: the videos made before module 07, whose intros are paid
    renders) nothing stops: each is a note in the precheck (dry["notes"]) and a printed line in the build. A waived
    piece is always a note, with its reason. On a video David passed (passed: checks.passed_video of the main body's
    plan) a short piece is a note too, "R615 approved listed" (R108 review B2a, M3: a global rule reaching back into an
    intro he passed is his call, not the stage's)."""
    from pipeline.edit import m07
    stops, notes = [], []
    for p, x in zip(shown, art_exits(shown, words, land_at)):    # in order: two pieces may share a name (review A)
        if x["state"] not in ("short", "waived"):
            continue
        gap = land_at - prev_end
        need = ART_AFTER_S - x["margin_s"]
        what = (f"the intro's {x['name']} starts to leave at {x['exit_at']:.2f} s, "
                + (f"{-x['margin_s']:.2f} s before" if x["margin_s"] < 0 else f"only {x['margin_s']:.2f} s after")
                + f" its last word \"{x['last']}\" ends ({x['last_end']:.2f} s)")
        if x["state"] == "waived":
            notes.append(f"R615 waived: {what}: {p['why']}")
            continue
        fix = (f"it leaves ahead of the move to the left third, so the pause before \"{mv['word']}\" ({gap:.2f} s now) "
               f"must be {gap + need:.2f} s or more: set the intro line's pauses (word \"{mv['word']}\""
               + (f", nth {mv['nth']}" if mv.get("nth") else "") + f", pause_s {math.ceil((gap + need + ART_PAUSE_SPARE_S) * 10 - 1e-6) / 10:.1f}"
               "), then voice the intro again (cached, nothing paid) and "
               "register its avatar clip again" if p["capped"] else
               "give it an until word (the word after the last one it shows)" if p["until_at"] is None else
               f"a later until word, or {need:.2f} s more hold_s")
        stops.append(f"{what}. Opening art stays up at least {ART_AFTER_S} s after the last word it shows (R615): {fix}; "
                     f"a piece David passed as it is takes \"{EXIT_EARLY_WHY}\" with his reason")
    if stops and m07.on() and not passed:
        raise SystemExit("; ".join(stops))
    head = ("R615 approved listed, a video David passed" if passed else
            "R615 listed, not a stop without AIDV_M07_CHECKS=1")
    for n in notes + [f"{head}: {s}" for s in stops]:
        dry["notes"].append(n) if dry else print(f"  note: {n}")


POPUP_MIN_S = 3.0                   # G29 (R412, David 2026-11-04 on Conditional Formatting: Background round 2: "It needs
                                    # to be at least 3 seconds"): an opening pop-up is up this long before it starts to leave
FIRST_STATE_MIN_S = 1.5             # G29's house row: a picture that changes in place holds its first state this long
                                    # (Claude's starting value; Table's bars, the first case: table_s 1.92 from their entrance)


def popup_spans(pieces):
    """G29 (R412; the 3 s spans): each opening pop-up's time up, from its entrance (t0) to the start of its exit (t1 less
    ASIDE_OUT_S), against POPUP_MIN_S. A piece whose place the next takes (art_exits' hand-over: their boxes overlap,
    the next up from the start of its exit to ART_HANDOVER_S past its end) is one pop-up with it, a picture that changes
    in place: its span runs from the first piece's entrance to the last one's exit, and its first state (the first piece,
    up to the next one's entrance) holds at least FIRST_STATE_MIN_S. A piece with its own change ("first_change_s", in
    seconds from its t0: bars_table's table_s, where its bars start to turn into the table) holds its first state that
    long too. Pieces timed by beats (BEAT_PIECES) build up beat by beat; which beat replaces the picture isn't in their
    data, so their first state is left to the review. All times in one clock (the stage clip's seconds).

    pieces: art_exits' pieces ({"name", "t0", "t1", "box"}, every aside but the label drawn on the presenter), each with
    an optional "first_change_s". Returns one dict a pop-up, in order: {"names", "t0", "exit_at", "up_s", "first_s"
    (its first state's span, None when it doesn't change in place), "short": [the G29 spans it falls short of]}."""
    over = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]
    order = sorted(pieces, key=lambda p: p["t0"])
    taken, out = set(), []
    for i, p in enumerate(order):
        if i in taken:
            continue
        chain, cur = [p], p
        for j in range(i + 1, len(order)):
            o = order[j]
            if j not in taken and cur.get("box") and o.get("box") and over(cur["box"], o["box"]) \
                    and cur["t1"] - ASIDE_OUT_S - 1e-6 <= o["t0"] <= cur["t1"] + ART_HANDOVER_S:
                chain.append(o)
                taken.add(j)
                cur = o
        exit_at = chain[-1]["t1"] - ASIDE_OUT_S
        firsts = ([chain[1]["t0"] - p["t0"]] if len(chain) > 1 else []) + \
                 ([p["first_change_s"]] if p.get("first_change_s") is not None else [])
        first = min(firsts) if firsts else None
        up = exit_at - p["t0"]
        short = []
        if up < POPUP_MIN_S - 1e-6:
            short.append(f"up {up:.2f} s, under {POPUP_MIN_S:.0f} s")
        if first is not None and first < FIRST_STATE_MIN_S - 1e-6:
            short.append(f"its first state held {first:.2f} s, under {FIRST_STATE_MIN_S} s")
        out.append({"names": [c["name"] for c in chain], "t0": round(p["t0"], 4), "exit_at": round(exit_at, 4),
                    "up_s": round(up, 4), "first_s": None if first is None else round(first, 4), "short": short})
    return out


def popup_span_notes(shown, dry=None):
    """G29's 3 s spans in the stage's plan (plan_quick: the precheck's dry plan, as notes, and the build, printed): each
    pop-up popup_spans finds short, a listing ("G29 listed"), never a stop (the book's row names no stop for the 3 s
    spans). Returns the lines."""
    lines = []
    for s in popup_spans(shown):
        if not s["short"]:
            continue
        names = " handing over to ".join(s["names"])
        lines.append(f"G29 listed: the intro's {names} comes in at {s['t0']:.2f} s and starts to leave at "
                     f"{s['exit_at']:.2f} s: {'; '.join(s['short'])}. Every opening pop-up stays up at least "
                     f"{POPUP_MIN_S:.0f} s before it starts to leave, a picture that changes in place holding its first "
                     f"state at least {FIRST_STATE_MIN_S} s (R412): an earlier word for it, a later until word or more "
                     "hold_s, or the move after it waits (a longer pause before its word)")
    for n in lines:
        dry["notes"].append(n) if dry else print(f"  note: {n}")
    return lines


def lands_on_checks(a, i):
    """[(word hook path, its spec, the landing it must be near)]: folder_files' "lands_on", one word (R395: the last
    sheet's, against the last landing) or a list (R396: one word for each sheet, against its own landing). The paths
    are word_hooks' own (its lands_on entries): the planner looks them up there (Fable's L7)."""
    lo, lands = a.get("lands_on"), a.get("lands_s") or [FOLDER_LAST_LAND_S]
    if isinstance(lo, list):
        if len(lo) != len(lands):
            raise SystemExit(f"the intro's {a.get('art')} has {len(lands)} landings and {len(lo)} lands_on words")
        return [(f"quick.asides[{i}].lands_on[{j}]", x, lands[j]) for j, x in enumerate(lo)]
    return [(f"quick.asides[{i}].lands_on", lo, lands[-1])] if lo else []
# R318, R332: the pieces AvatarStage's OpeningArt draws: place, size, what they draw over settled ("reach": x0, y0, x1,
# y1 about the centre, the rain's fall too), the least it can be up ("min_s": its motion played out: the roll and glint,
# the storm clearing, the label's four pulses). The label's place is the data's, on the presenter's shirt.
OPENING_ART = {
    "db_glossy": {"cx": 300, "cy": 430, "size": 300, "reach": (-130, -160, 130, 160), "min_s": 1.8,
                  "files": {"db": "opening_db_glossy.png", "bands": "opening_db_glossy_bands.png"}},
    # R394 (Redshift's weather and flights): the same cloud snowing (the flakes fall to 280 px under its centre), and a
    # keyed clip of a plane flying in, 440 px wide (its 880 x 268 frame), settled at the left icon's height
    "cloud_snow": {"cx": 1620, "cy": 360, "size": 340, "reach": (-175, -155, 175, 280), "min_s": 3.9,
                   "files": {"cloud": "opening_cloud.png", "storm": "opening_cloud_storm.png"}},
    "plane_fly": {"cx": 330, "cy": 400, "size": 440, "reach": (-220, -67, 220, 67), "min_s": 2.0,
                  "files": {"clip": "opening_plane_fly.webm"}},
    # R395 (Athena): the drawn folder the documents drop into (380 x 289; the flap shut by 3.3 s, then T7's 2 s read and
    # the exit; the sheets fly in from above the frame over the top left, outside "reach", which is the settled folder),
    # and a vendor's logo on its white card (its rise 0.5 s, the read and the exit; the steps entry names the picture in
    # this folder, "logo", and its height follows the picture's own shape at this width)
    "folder_files": {"cx": 300, "cy": 450, "size": 380, "reach": (-190, -145, 190, 145), "min_s": 5.7, "files": {}},
    "logo_card": {"cx": 1620, "cy": 400, "size": 0, "w": 325, "h": 229, "reach": (-177, -129, 177, 129), "min_s": 2.9,
                  "files": {}},
    # R396 (S3's "A manifest"): the drawn scroll, 380 x 327, the quill alone writing on it (QuillScroll.tsx; the quill
    # leans up and right of its nib, past the scroll's top, inside "reach"); min_s: QUILL_LINES_S's last line ends at
    # 3.83 s, then T7's 2 s and the exit (a steps entry's own "lines_s" gets art_min_s's same sum)
    "quill_scroll": {"cx": 1560, "cy": 400, "size": 380, "reach": QUILL_REACH, "min_s": 6.23, "files": {}},
    "cloud_storm": {"cx": 1620, "cy": 360, "size": 340, "reach": (-175, -155, 175, 290), "min_s": 3.9,
                    "files": {"cloud": "opening_cloud.png", "storm": "opening_cloud_storm.png",
                              "bolt": "opening_cloud_bolt.png"}},
    "avatar_label": {"size": 0, "w": 330, "h": 164, "outS": 0.15, "reach": (-165, -82, 165, 82), "min_s": 2.8,
                     "over_avatar": True,
                     "files": {"label": "avatar_david_label.png"}},
    # R335 (the Row vs Aggregate opening, route B of research/overlay_build/qs1crowagg/brainstorm_r1): the Abacus papers
    # fly in and land beside him, a green tick written on the right answer and a red X slammed onto the wrong one; then
    # the small code panels of rows divided one by one and of rows sorted into groups. Reach: the sheet (about 324 by
    # 428 px at size 512, turned 5 degrees) with its mark; min_s: the landing and the mark, the rows, the groups' last line
    "paper_right": {"cx": 1620, "cy": 430, "size": 512, "reach": (-200, -240, 230, 300), "min_s": 1.6,
                    "files": {"paper": "opening_paper_right.png", "mark": "opening_check.png"}},
    "paper_wrong": {"cx": 300, "cy": 430, "size": 512, "reach": (-230, -240, 230, 300), "min_s": 1.8,
                    "files": {"paper": "opening_paper_wrong.png", "mark": "opening_x.png"}},
    "rows_panel": {"cx": 290, "cy": 430, "size": 0, "w": 500, "h": 400, "reach": (-250, -200, 250, 200), "min_s": 3.4,
                   "files": {}},
    "groups_panel": {"cx": 1630, "cy": 415, "size": 0, "w": 500, "h": 370, "reach": (-250, -185, 250, 185), "min_s": 5.34,
                     "files": {}},
    # David's Table Calculations round 2 note (00:19): a few seconds of the video's own screen in the house panel, the
    # body's drill-down cut and cropped beforehand from a caption-free render. Its steps entry gives "clip" (an .mp4,
    # from the AIDrivenVideo folder), "w" and "h" (the panel) and "place"; its reach is the panel, and min_s its least
    # time up (the clip itself is cut to the aside's time)
    "screen_clip": {"size": 0, "reach": None, "min_s": 2.5, "files": {}},
    # R406 (Conditional Formatting: Background round 1, 00:10): the body's term chip as an opening pop-up on the
    # term's word (TermCard.tsx): its steps entry gives "term", "meaning", "w" and "place" ("data" for a term that is
    # data, R143). R409: the panel is w wide and its text wraps at w - 52 (16 + 32 px of padding, two 2 px rules);
    # aside_item measures it (pipeline.edit.textfit), stops on a panel that leaves more than 30 px empty, and sets h to
    # the panel's own height; its reach is the panel. min_s: its 0.3 s way in, T7's read (READ_S 2.0) and the way out
    # (ASIDE_OUT_S 0.4)
    "term_card": {"size": 0, "reach": None, "min_s": 2.7, "files": {}},
    # R414 (Conditional Formatting: Background's opening picture, idea 1): the dark panel with the video's own table, its
    # cells of 0 or less filling blue in turn (GlanceTable.tsx); its steps entry gives "years", "table" ([name, [values]]
    # rows), "fill_s" (seconds from its word to the first fill), "w", "h", "place" and optionally "mark": "check" (R427:
    # a blue check at each cell's left instead of the fill, values of 5 characters at most); its reach is the panel; min_s
    # (art_min_s from its own fill_s): the last cell's fill and glow, T7's read (READ_S) and the way out
    "glance_table": {"size": 0, "reach": None, "min_s": 3.4, "files": {}},
    # R447 (Table's opening picture, idea 1): two near-equal bars (the video's own values) turn into two table rows with
    # the exact numbers (BarsTable.tsx); its steps entry gives "rows" ([name, number] pairs, the first the tallest),
    # "table_s" (seconds from its word to the morph), "w", "h" and "place"; its reach is the panel; min_s (art_min_s
    # from table_s): the morph, T7's read (READ_S) and the way out
    "bars_table": {"size": 0, "reach": None, "min_s": 3.65, "files": {}},
    # R397 (Section A, idea 2 of research/overlay_build/qs1a_open/intro_ideas_r1): the line chart tilted flat
    # (TiltChart.tsx, its width "size"; "draw_s" its line's drawing [from, to] from its word, TILT_DRAW_S when
    # absent), and Quick Sight's Abc field chips (FieldChips.tsx, the panel 410 x 338 at its full height;
    # "chips_s" its six moments from its word, CHIPS_AT_S when absent). Their reach is the tilted chart's and the
    # grown panel's with their shadows; min_s their whole motion, T7's read (READ_S) and the exit (art_min_s)
    "tilt_chart": {"cx": 330, "cy": 400, "size": 400, "reach": (-225, -180, 225, 200), "min_s": 5.4, "files": {}},
    "field_chips": {"cx": 1615, "cy": 400, "size": 0, "reach": (-205, -150, 205, 205), "min_s": 7.55,
                    "files": {}},
    # R403, R405 (Level-Aware, David's pick: research/overlay_build/qs1clac/brainstorm_r1/ideas_r1/IDEA_1_3_combined_r1.mp4):
    # one pop-up in two parts, in the same place, the second cutting in on the first (PivotCharts.tsx). pivot_lock: the
    # pivot table's panel (500 x 410) and its padlock past the top right corner with its shadow; outS 0, so the stage
    # cuts it at its until word (its steps entry's hold_s 0), as the draft did; min_s its pop and the lock's arrival
    # (0.55 s) and a second's look: T7's read (READ_S) is the charts', which carry the same pop-up on. blender_charts:
    # the 3D charts' film, 540 x 432 with its shadow; min_s the draft's own time up (2.79 s from "any" to the end of
    # its fade, which David passed, R405): the fourth chart up at frame 31 (1.03 s), about 1.4 s's look, the exit.
    # That is under T7's 2 s read (READ_S): the move to the left third follows (Level-Aware round 3's review file
    # puts it to him). Its clip holds its last frame to 10 s, and plays from its word (checked as plane_fly's)
    "pivot_lock": {"cx": 300, "cy": 430, "size": 0, "w": 500, "h": 410, "outS": 0, "reach": (-250, -253, 284, 213),
                   "min_s": 1.55, "files": {}},
    "blender_charts": {"cx": 300, "cy": 430, "size": 540, "reach": (-284, -230, 284, 240), "min_s": 2.8,
                       "files": {"clip": "opening_blender_charts.webm"}},
    # R490 (Tableau Journey 1's intros, David's picks of research/overlay_build/tj1_intros' previews; TjIntros.tsx).
    # Each is drawn at its preview's own place on the frame (cx, cy: the centre of what it covers settled, "reach"
    # measured on the previews: A's checks/clearance.json, B's board and docked pills, C's chip, pin and tag, D's
    # README), moved by a steps "place". Its moments are BEAT_PIECES' beats, each on its own word ("beats_on"); its
    # Blender frames are folders under OPENING_ART_DIR. min_s here is only a floor: art_min_s counts from its beats.
    #   tj_connect_sources  A1 (01-A Connect): a plug clicks into a socket with a spark on "connection", the socket rises,
    #                       a spreadsheet page, the glossy database (R362) and a server tower each pop in on their word,
    #                       joined to the socket by glowing lines
    #   tj_bar_pills        B1 (01-B Bar Chart): a green SUM(Flights) pill and a blue Reporting Airline pill fly in, a 3D
    #                       board unfolds under them, the pills snap together and gold bars slide out of the axis
    #   tj_map_chip         C2 (01-C Map): a grey Data-pane chip "Abc Dest State Name"; a Blender map pin drops onto it,
    #                       the Abc turns into Tableau's globe and a "Geographic role" tag comes in ("name", "tag")
    #   tj_dash_snap        D2D1 (01-D Dashboard): the map and bars sheets fly in and lock into a tilted house frame,
    #                       a drawn pointer clicks Texas (the map lights it), the bars shrink to Texas and re-sort, the
    #                       pointer clicks the top bar and the map morphs to that airline's flights, with filter tags
    "tj_connect_sources": {"cx": 396, "cy": 382, "size": 0, "reach": (-296, -310, 296, 310), "min_s": 3.0,
                           "files": {"plug": "tj1_intro_a1/plug", "sheet": "tj1_intro_a1/sheet",
                                     "server": "tj1_intro_a1/server", "db": "opening_db_glossy.png",
                                     "bands": "opening_db_glossy_bands.png"}},
    "tj_bar_pills": {"cx": 383, "cy": 386, "size": 0, "reach": (-307, -286, 307, 286), "min_s": 3.0,
                     "files": {"bars": "tj1_intro_b1/b1_slide"}},
    "tj_map_chip": {"cx": 385, "cy": 361, "size": 0, "reach": (-285, -264, 285, 264), "min_s": 3.0,
                    "files": {"pin": "tj1_intro_c2/pin"}},
    "tj_dash_snap": {"cx": 386, "cy": 406, "size": 0, "reach": (-290, -306, 290, 306), "min_s": 3.0,
                     "files": {"map": "tj1_intro_d2d1/dmap", "bars": "tj1_intro_d2d1/dbars"}},
    # P1 (Pivot Table's intro, David's pick 2026-11-06: research/overlay_build/qs1adpivot/intro_ideas_r1; PivotSplit.tsx):
    # the house dark panel; Texas's row (4,047,320) as glossy Blender tiles slides in, cracks into six on "split", the
    # six rise into bars by year's flights with the years under them (beat "rise"), and a gold trend line with Section
    # A's green arrowhead draws over their tops (beat "trend"). Every number and year is Remotion's (the data font at
    # 27 px); its reach is the panel with its shadow; its Blender frames are folders under OPENING_ART_DIR
    "pivot_split": {"cx": 390, "cy": 420, "size": 0, "reach": (-310, -236, 310, 244), "min_s": 3.0,
                    "files": {"row": "qs1adpivot_p1/row", "split": "qs1adpivot_p1/split",
                              "rise": "qs1adpivot_p1/rise"}},
    # R496 (02-B Table, idea E1; TjIntroE1.tsx): the house dark panel (x 100 to 690, y 160 to 590) as a window onto a 3D
    # map that drills down: the gold lower-48 tile, Dest Region's three slabs, Central's 19 states, a pin on Dallas,
    # rolled up and dipped again, with house chips naming each level; reach: the preview's measured x 98 to 705, y 160
    # to 615 (its README), the panel's shadow included
    "tj_drill_e1": {"cx": 402, "cy": 388, "size": 0, "reach": (-304, -228, 304, 228), "min_s": 3.0,
                    "files": {"frames": "tj1_intro_e1/e1"}},
    # R498 (02-A Groups, idea G1; TjIntroG1.tsx): the house dark panel (x 100 to 690, y 150 to 610) holding the lower 48
    # as 3D state tiles: grey, tilting in; West, Central and East rising in 02-A's colours; a paperclip landing across
    # the three; a "Dest Region" pill (a steps "name") dropping in under the map; reach: the preview's measured x 98 to
    # 705, y 150 to 634 (its README), the panel's shadow included
    "tj_regions_g1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                      "files": {"frames": "tj1_intro_g1/g1"}},
    # the 2026-11-07 batch (blender-B, TjIntrosR2B.tsx; research/overlay_build/tj1_intros/R2B/README.md): G1's house
    # dark panel and place (x 100 to 690, y 150 to 610), so G1's measured reach. 02-D D1: the lower 48 in this map's
    # three region colours tilting in, a glass sheet of the airports' circles (sized by flights) dropping over it, then
    # settling onto it as one map, with the two layers' pills ("Dest Region", "Dest"; a steps "name" and "tag"). The
    # 2026-11-09 batch (David's review, R532/G36): the map and the glass layer fill the card, the camera higher and
    # longer (d2b; R3/blender/d02_layers_big.py); the first frames stay in d2
    "tj_layers_d1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj1_intro_02d_d1/d2b"}},
    # 03-D D1: West's average as one gold bar breaking into its 91 cities as beads, the box of the middle half and the
    # whiskers rising round them ("name" the region's pill, "tag" the cities' note). 03-A I1: a small glossy airliner
    # taxis out, takes off, lands and taxis in on a 3D apron, then two bars, Taxi In and Taxi Out, side by side. The
    # 2026-11-09 batch (David's review, R532/R533): 03-D zoomed to the whiskers' range, no axis numbers, the box and
    # thicker whiskers in orange with a dark keyline, the beads down the card (d3b, R3/blender/d03_box_zoom.py; its
    # own entry in Remotion's tj_intros_r2b.json, no ticks); the first frames stay in d3
    "tj_box_d1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                  "files": {"frames": "tj1_intro_03d_d1/d3b"}},
    "tj_taxi_i1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                   "files": {"frames": "tj1_intro_03a_i1/a3"}},
    # 2026-11-07 batch, blender-A (research/overlay_build/tj1_intros/R2A/; TjIntrosR2A.tsx). tj_grid_h1: 02-C's H1, the
    # house dark panel (x 100 to 690, y 140 to 630) holding a 4 x 5 grid of glossy tiles (the video's AVG(Dep Delay)
    # by region and airline) that drop in grey, take Tableau's reversed Orange-Blue Diverging in a wave, brighten
    # their numbers, and lift B6's row inside a gold ring; reach: the panel with its shadow (x 90 to 716, y 136 to 662)
    "tj_grid_h1": {"cx": 403, "cy": 399, "size": 0, "reach": (-313, -263, 313, 263), "min_s": 3.0,
                   "files": {"frames": "tj1_intro_h1/h1"}},
    # tj_barinbar_bb (blender-A): 03-B's H1, the house dark panel (x 100 to 690, y 140 to 640) holding B1's glossy
    # bars in the video's colours: four Taxi Out bars, four thin Taxi In bars under them, each Taxi In bar rising into
    # its Taxi Out bar, the eight rows closing to four, then the panel shrinking to the four rows and the legend
    # ("saves room"); reach: the full panel with its shadow (x 90 to 716, y 136 to 672), before its shrink
    "tj_barinbar_bb": {"cx": 403, "cy": 404, "size": 0, "reach": (-313, -268, 313, 268), "min_s": 3.0,
                       "files": {"frames": "tj1_intro_bb/bb"}},
    # tj_bullets_k1 (blender-A): 03-C's K1, the house dark panel (x 100 to 690, y 140 to 630) holding five gray bars
    # (five real cities' AVG(Taxi Out)) that take a dark line each (AVG(Taxi In)), open into side-by-side pairs (a
    # ghost Taxi In bar under each) and close back into the five bullets, the panel settling; reach: the panel with
    # its shadow (x 90 to 716, y 136 to 662). The 2026-11-09 batch (David's review, R533/G37): the lines in the house
    # orange with a dark keyline, the ghost bars orange (k1o; R3/blender/k1_orange.py); the dark-line frames stay in k1
    "tj_bullets_k1": {"cx": 403, "cy": 399, "size": 0, "reach": (-313, -263, 313, 263), "min_s": 3.0,
                      "files": {"frames": "tj1_intro_k1/k1o"}},
    # The build of David's 14:08 review (2026-11-09; research/overlay_build/tj1_intros/R4/, TjIntrosR4.tsx): module 04's
    # pieces in G1's house dark panel and place (x 100 to 690, y 150 to 610), so G1's measured reach. tj_line_l1: 04-A's
    # L1, a glossy line drawing itself over a floor of 56 month tiles (the video's SUM(Flights), Jan 2020 to Aug 2024),
    # an amber glow down the spring 2020 drop, a glint along it, then one unbroken green line over the months snapped
    # into five blue year blocks, with the "Continuous" and "Discrete" pills and the years (R4/blender/l1_line.py).
    # David's review of 2026-11-10 (R541, R542, R543; research/overlay_build/tj1_intros/R5/l1b/): l1b, the same piece
    # and beats seen straight on over a flat strip of month tiles, the line thin (about 6.5 px) and drawn point to
    # point with sharp corners as Tableau draws it, the spring 2020 fall red, green only on "continuous"; "files_light"
    # the same frames rendered for the style file's cream panel (a steps entry's "variant": "light", art_files). The
    # tilted, smoothed l1 frames stay in the library (CATALOG.md)
    "tj_line_l1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                   "files": {"frames": "tj1_intro_04a_l1/l1b"},
                   "files_light": {"frames": "tj1_intro_04a_l1/l1b_light"}},
    # tj_area_a1: 04-B's A1, a tangle of 53 thin glossy state lines (the video's SUM(Flights) by state and month)
    # settling into stacked layers A to Z, sorted with the busiest at the bottom, Texas, California and Florida
    # keylined and tagged, the "Stacked area" pill (R4/blender/a1_area.py)
    "tj_area_a1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                   "files": {"frames": "tj1_intro_04b_a1/a1"}},
    # tj_flight_a1: 05-A's A1 (R6/blender/a1_flight.py, 2026-11-10), twelve boarding-pass cards (one flight each, its
    # distance and a stub printed 1) that split into two lanes: the left divides each by its 1, lights copper and
    # stacks into one tall total; the right pours into a Distance and a Flights tray that merge into one glowing
    # "866 mi per flight" token, a check on it. It takes the left panel where the term card sat; its two lane pills
    # ("Row-level", "Aggregate") carry the card's words (G27)
    "tj_flight_a1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj1_intro_05a_a1/a1"}},
    # tj_flight_b1: 05-B's B1 (R6/blender/b1_flight.py, 2026-11-11; David's pick in research/reviews/tj105b_round1/
    # INTRO_IDEAS_r1.md), A1's boarding-pass cards as its pair: twelve stream into a deck over a three-way switch, drop
    # one at a time into the Long, Medium and Short lanes by their distance (the copper tags its words), light one at a
    # time, and fall into three bars of January 1's counts (5,476, 6,282, 5,507). It takes the left panel where the term
    # card sat; the "Row-level" pill carries the card's words (G27)
    "tj_flight_b1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj1_intro_05b_b1/b1"}},
    # tj_flight_c1: 05-C's C1 (R6/blender/c1_stacks.py, 2026-11-11; David's pick in research/reviews/tj105c_round1/
    # INTRO_IDEAS_r1.md), A1's and B1's boarding-pass cards as the module's set: a CANCELLED card (its stamp dotted) and
    # a DELAYED one (its stamp copper) deal thin cards into one pile a day, January 13 to 17 (cancelled left, delayed
    # right, each on its own ruler: 3,000 and 7,000); the two January 15 piles hop and glow; the sets slide together
    # onto one timeline, a ruler each side, a solid line over the delayed piles' tops and a dotted one over the
    # cancelled, the piles fading under them. It takes the left panel where the term card sat; the "Dual axis" pill
    # carries the card's words (G27)
    "tj_flight_c1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj1_intro_05c_c1/c1"}},
    # tj_flight_d1: 05-D's D1 (R6/blender/d1_scatter.py, 2026-11-11; David's pick in research/reviews/tj105d_round1/
    # INTRO_IDEAS_r1.md), the module's boarding-pass cards once more: three cards an airport gather into six small
    # stacks on a copper floor rule (SAN, MIA, LAX, CLT, DEN, DFW, their codes on the cards); each slides right to its
    # delayed flights and rises by its cancelled flights (January 2024, zero-origin scales), folds into a glowing ring,
    # and the least-squares line draws through the rings. It takes the left panel where the term card sat; the
    # "Scatterplot" pill carries the card's words (G27)
    "tj_flight_d1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj1_intro_05d_d1/d1"}},
    # tj_three_bk1: 07-B's B-K1 in three.js (R576, David 2026-11-14; job I's frames, research/overlay_build/
    # tj1_r14_intros/three/, wired by job B of research/tj1_r14): three card screens (a map of three regions, state
    # tiles, a band chart) on the house dark panel; a copper cursor drops on "interactive", taps East on "responds" and
    # copper wires light to the other two, the "Dashboard action" pill on "actions", the tiles not in East fold away
    # and the bands thin on "filter", the TX tile flips to a link card on "open". Its words are in its frames
    # (TjIntrosR4.tsx's TjThreeFrames); it takes the left panel where the term card sat, its pill carrying the card's
    # words (G27); reach as module 05's panel pieces
    "tj_three_bk1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj1_intro_07b_bk1t/bk1t"}},
    # tj_three_ak1: 07-A's A-K1 in three.js (R576, David 2026-11-14; job I's frames, wired by job A of
    # research/tj1_r14): three chart cards (the map, the treemap, the area chart) fly in and settle into a dashboard
    # on "three", thin grey borders trace round them and the top bar drops in with "Flight Distribution" and a slider
    # on "clean", a copper outline glows round the map and treemap on "containers" (the house "Container" pill drawn by
    # TjThreeFrames from the data), moves to the top bar on "row" and grows round the whole column on "column"
    # (job FC, David's review of 2026-11-16: "the orange outlines ... are hard to see on the dark brown": re-rendered
    # with the outline a flat cream line on an ink casing, 12.8:1 on the brown where the copper's core measured 5.9:1,
    # under a new folder name so the round takes the new frames; tj1_intro_07a_ak1t/ak1t stays, R154)
    "tj_three_ak1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj1_intro_07a_ak1b/ak1bt"}},
    # job W of research/tj1_r14 (R575, R576, David 2026-11-14): the other six picks wired into their intros, each in the
    # left panel where G27's term card sat, its pill carrying the card's words (G27), reach as module 05's panel pieces.
    # tj_three_e1: 06-A's E1 in three.js (research/overlay_build/tj106_intros/three/): cards stack into one column (the
    # whole), fan into four region piles at their real heights, curl into a pie; each slice's share on "sized"
    "tj_three_e1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                    "files": {"frames": "tj1_intro_06a_e1t/e1t"}},
    # tj_treemap_f1: 06-B's F1 in Blender EEVEE tuned (tj106_intros/blender/f1_treemap.py, eevee_tune.py): cards settle
    # into a slab that cracks into four regions, then state tiles; Texas, California and Florida lift. Its region tags,
    # flights tags and "Treemap" pill are drawn by TjIntrosR4.tsx's TjTreemapF1 (the render has the plates' names only)
    "tj_treemap_f1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                      "files": {"frames": "tj1_intro_06b_f1/f1_eevee_tuned"}},
    # tj_three_g1: 06-C's G1 in three.js (tj106_intros/three/): cards gather into a disc that breaks into airport
    # tokens, which pack like Tableau's bubbles; ATL lifts with "5.04%"
    "tj_three_g1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                    "files": {"frames": "tj1_intro_06c_g1t/g1t"}},
    # tj_three_h1: 06-D's H1 in three.js (job I's, tj1_r14_intros/three/): airport codes peel off the flight cards,
    # grow to their share (no floor, R480) and settle into the cloud; "ATL 5.04%" on "sized"
    "tj_three_h1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                    "files": {"frames": "tj1_intro_06d_h1t/h1t"}},
    # tj_three_j1: 06-E's J1 in three.js (job I's): cards stamped with real average delays scatter, the "Histogram"
    # pill, 15-minute slots, the cards pile into bars at their real shares, the bins' labels
    "tj_three_j1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                    "files": {"frames": "tj1_intro_06e_j1t/j1t"}},
    # tj_three_ck1: 07-C's C-K1 in three.js (job I's): a fanned deck of four chart cards steps through like slides; the
    # COVID dip card lifts, the weekly tab, the "Story point" pill beside the "COVID Dip" caption
    "tj_three_ck1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj1_intro_07c_ck1t/ck1t"}},
    # tj_three_tn1: Journey 2 01-A's TN1 in three.js (job P of research/tj2; wired by V01A): boarding-pass cards rank
    # into the top ten, the "Select Top N" slider chip, Central's two left (DFW, ORD), the "Context filter" ring
    "tj_three_tn1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_01a_tn1/tn1t"}},
    # tj_three_rk1: Journey 2 01-B's RK1 in three.js (job P of research/tj2; wired by V01B): flight cards sort into the
    # four region lanes, copper rank numbers stamp each lane, the lanes re-sort with bars to scale, the Top N cut line
    "tj_three_rk1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_01b_rk1/rk1t"}},
    # tj_three_cf1: Journey 2 01-C's CF1 in three.js (job P of research/tj2; wired by V01C): five delay cards with
    # their total minutes to scale, copper numbers 1 to 5, a CASE track to a table card, the switch at 1 then 3 and 2
    "tj_three_cf1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_01c_cf1/cf1t"}},
    # tj_three_cu1: Journey 2 02-A's CU1 in three.js (job P of research/tj2; wired by V02A): one grid of sales tiles
    # (17 sub-categories by 2023 to 2026), a row, the 2023 column, then Furniture's 2023 pane lit to 100%, Compute Using
    "tj_three_cu1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_02a_cu1/cu1t"}},
    # tj_three_cu3: 02-A's CU3 "arrows across a table" (job P's alternate; David's pick in his review of 2026-11-16, in
    # CU1's place; wired by job FB): Furniture's sub-categories by 2023 to 2026 in a small text table, the cells turning
    # to Table (across), Table (down) and Pane (down) shares with a copper arrow or box and "100%", the Compute Using pill
    "tj_three_cu3": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_02a_cu3/cu3t"}},
    # tj_three_cf3: 01-C's CF3 "five rails into one" (job P's alternate; David's pick in his review of 2026-11-16, in
    # CF1's place; wired by job FB): five rails, one per delay field, numbered 1 to 5; the Selected Delay junction; a
    # train runs rail 1 (Weather Delay), the points switch to 3 (Late Aircraft Delay)
    # FB round 9 (the blind review of 2026-11-16): the frames re-timed, cf3u (CF3b.tsx): rails on "choose", the
    # labels from "weather" to "security", a pulse on "five"; cf3t (final 8's) stays in the library
    "tj_three_cf3": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_01c_cf3b/cf3u"}},
    # tj_three_gr1: Journey 2 02-B's GR1 in three.js (job P of research/tj2; wired by V02B): quarter bars to scale,
    # a year-over-year arc (+157%), a quarter-before arc (+82%), the Quick table calculation pill. Job FE (David's
    # review of 2026-11-16, 02-B notes 2 and 3, R612): the frames are GR1b's (gr1bt: 12 bars, 2020 to 2022 only,
    # spread out, no 'Jul-Aug' chip, larger year labels and percentages); gr1t (19 bars to 2024 Q3) stays in the library
    # FE round 7 (the blind review of 2026-11-16): the labels larger again, gr1bu; gr1bt (final 6's) stays in the library
    "tj_three_gr1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_02b_gr1b/gr1bu"}},
    # tj_three_cx1: Journey 2 02-C's CX1 in three.js (job P of research/tj2; wired by V02C): 91 day bars to scale
    # (1 January to 31 March 2024), a copper reference line, a slider chip under the axis, the line riding the handle
    # to 29 January
    "tj_three_cx1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_02c_cx1/cx1t"}},
    # tj_three_cx4: Journey 2 02-C's CX4 in three.js (job F2 of research/tj2; R579, R580: David's call on the blind
    # review's triage #1): the chart the video ends with, a line through 91 days to scale (1 January to 31 March
    # 2024), ONE copper reference line, a slider chip under the axis, the line riding the handle to 29 January. In
    # CX1's place in 02-C's intro; CX1 (day bars, a copper stub at the card's edge) stays wired, unpicked
    "tj_three_cx4": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_02c_cx4/cx4t"}},
    # tj_three_ma1: Journey 2 02-D's MA1 in three.js (job P of research/tj2; wired by V02D): the 91 day bars to scale,
    # a copper moving-average line over them, a seven-day bracket on 15 January, the line easing from the window at 1
    # to 3, the bracket's arms opening three days each side, a slider chip 'MovAvg Win (Days)' at 3
    "tj_three_ma1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_02d_ma1/ma1t"}},
    # tj_three_rp1: Journey 2 02-E's RP1 in three.js (job P of research/tj2; wired by V02E): the quarter's day slabs
    # stacking as a staircase (the running total), two chips 'Running Total' then 'Percent of Total', the staircase
    # finishing at 31 March, an axis from 0 to 100% with a chip on 29 January reading 71.08%
    "tj_three_rp1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_02e_rp1/rp1t"}},
    # tj_three_lx1: Journey 2 03-A's LX1 in three.js (job S3 of research/tj2; wired by V03A): four terraces (Region,
    # State, City, Airport) with the video's numbers, a blue bar at the view's level, a copper bar for the
    # expression's level; FIXED [Dest Region] lifts it to the region, EXCLUDE [Dest] brings it down to the city
    # FB 2026-11-16 (David's review: the bottom step flickered): the frames re-rendered without the z-fight between the
    # Airport step's top and the plate's (LX1.tsx's LIFT), under a new folder name (opening_art_file: a re-render takes
    # one); the flickering set stays in tj2_03a_lx1/lx1t
    "tj_three_lx1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_03a_lx1b/lx1bt"}},
    # tj_three_fm1: Journey 2 03-B's FM1 in three.js (job S3 of research/tj2; wired by V03B): five states' Flights
    # (each a stack of five years) beside their Flights Per Airport; the 2022 slabs leave and only Flights falls,
    # then the filter moves ahead of FIXED (context) and the averages fall too
    # (job FD, David's review of 2026-11-16: re-rendered with the sum's label kept to the last frame, the order on a
    # row of its own, under a new folder name so a span round takes the new frames; tj2_03b_fm1/fm1t stays, R154)
    "tj_three_fm1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_03b_fm1b/fm1bt"}},
    # tj_three_fd1: Journey 2 03-C's FD1 in three.js (job S3 of research/tj2; wired by V03C): five planes as columns
    # of their flights, then the video's chart (planes by flights made, the tallest copper), two planes dropping into
    # their columns, the FIXED formula, and the counts becoming the chart's headers
    "tj_three_fd1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_03c_fd1/fd1t"}},
    # tj_three_xt1: Journey 2 04-A's XT1 in three.js (job V04A of research/tj2): a card for the text file, then a
    # grid of 28 days by two airports (DFW behind, IAH in front), each tile rising to its day's cancelled flights,
    # the days 14 to 18 February turning copper under a chip
    "tj_three_xt1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_04a_xt1/xt1t"}},
    # tj_three_un1: Journey 2 04-B's UN1 in three.js (job G04's art helper of research/tj2_04; wired by V04B): two
    # piles of 28 row slabs, one a sheet, the chips DFW and IAH, IAH's rows landing on DFW's (one pile of 56), then
    # the pile dealt out into the video's table, each tile as tall as its day's low temperature
    "tj_three_un1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_04b_un1/un1t"}},
    # tj_three_rl1: Journey 2 04-C's RL1 in three.js (job G04's art helper of research/tj2_04; wired by V04C): the
    # flights table's card with a pile of rows a day, the weather table's card with one, a copper noodle between
    # them, the two field pairs above it, then 15 February at DFW lit on both and the two values side by side
    "tj_three_rl1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_04c_rl1/rl1t"}},
    # tj_three_jn1: Journey 2 04-D's JN1 in three.js (job G04's art helper of research/tj2_04; wired by V04D): the
    # flights table's card with 15 February's 12 rows at DFW, the weather card's one row (TMIN 4), a copy of it on every
    # flights row, the 12 copies lit as the total counts up by fours to SUM(TMIN) 48
    "tj_three_jn1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_04d_jn1/jn1t"}},
    # tj_three_bl1: Journey 2 04-E's BL1 in three.js (job G04's art helper of research/tj2_04; wired by V04E): the
    # flights and weather cards apart, 15 February at DFW lit on both, each source's own result on its own tile
    # (Cancelled 452, TMIN 4), then the sheet between them and two chain links (Flight Date = DATE, Iata = IATA)
    "tj_three_bl1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_04e_bl1/bl1t"}},
    # tj_three_hx1: Journey 2 05-A's HX1 in three.js (job G05's art helper of research/tj2_04; wired by V05A): the
    # states rise in their real outlines (Alaska at its true size), morph into the class's equal hexagons, take
    # SUM(Flights)'s blue, then Rhode Island and Alaska lift with their chips: the same hexagon now
    "tj_three_hx1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_05a_hx1/hx1t_v2"}},
    # tj_three_bg1: Journey 2 05-B's BG1 in three.js (job G05's art helper of research/tj2_04; wired by V05B): the
    # class's plane prints onto a plate, 13 dots land at their Point X and Point Y, grow into circles sized and
    # coloured by Issue Count (9.6K and 1.1K chips), then the picture washes out under them
    "tj_three_bg1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_05b_bg1/bg1t_v2"}},
    # tj_three_pa1: Journey 2 06-A's PA1 in three.js (job G06's art helper of research/tj2_06; wired by V06A): the
    # five years' bars grow, a click splits 2023 into its quarters, the gold pill 'Parameter = 2023' turns over to
    # 2020 on a second click, 2023 closes and 2020 opens
    "tj_three_pa1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_06a_pa1/pa1t"}},
    # tj_three_sa1: Journey 2 06-B's SA1 in three.js (job G06's art helper of research/tj2_06; wired by V06B): the
    # region map and the five years' bars, Central In; each bar splits by the set (Out grey, In blue); the pointer
    # hovers East and every bar's In part grows to East's flights
    "tj_three_sa1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_06b_sa1/sa1t"}},
    # tj_three_nv1: Journey 2 06-C's NV1 in three.js (job G06's art helper of research/tj2_06; wired by V06C): the
    # Flight Summary card, Central's tooltip with its states' bars and the 'Central Details' link; the link clicked,
    # Flight Details slides in (filtered to Central, the back button top right); the button clicked, back again
    "tj_three_nv1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj2_06c_nv1/nv1t"}},
    # qs_three_sm1: Quick Sight 2027 Journey 1 N01 Small Multiples's SM1 in three.js (job P1 of research/qs2027; wired
    # by N01, drawn for the side layout, R612, R635): the whole country's flights by month as one line under the
    # 'Whole country' pill; the plate parts into four region plates on one 0 to 300K axis, Other a flat thread; each
    # axis rescales to its own top and Other's line rises into its shape (its 25K note outlined)
    "qs_three_sm1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_01_sm1/sm1t"}},
    # qs_three_fc1: Quick Sight 2027 Journey 1 N02 Filters and Controls's FC1 in three.js (job P1 of research/qs2027;
    # wired by N02, drawn for the side layout, R612, R635): one sheet plate (the bar chart by region over the line
    # chart) with a control reading All and the pill 'Flights 20.8M'; the control turns to Texas (2.2M, one bar), then
    # Houston (508K); the pointer rests on the control and clicks
    "qs_three_fc1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_02_fc1/fc1t"}},
    # qs_three_sk1: Quick Sight 2027 Journey 1 N03 Sankey Diagram's SK1 in three.js (job P1 of research/qs2027; wired
    # by N03, drawn for the side layout, R612, R635): the airlines' column grows with the pill '37,882 flights', grey
    # bands sweep to the airports' column, chips name the airlines and airports, and the WN to DAL band turns copper
    "qs_three_sk1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_03_sk1/sk1t"}},
    # qs_three_cb1: Quick Sight 2027 Journey 1 N04 Combo Chart's CB1 in three.js (job P1 of research/qs2027; wired by
    # N04, drawn for the side layout, R612, R635): bars rise on a millions axis, the rate on that same axis lies flat
    # along the bottom, it is drawn again as a line, and the line gets its own axis on the right
    "qs_three_cb1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_04_cb1/cb1t"}},
    # qs_three_br1: Quick Sight 2027 Journey 1 N05 Clustered, Stacked and 100% Stacked Bars's BR1 in three.js (job P1
    # of research/qs2027; wired by N05, drawn for the side layout, R612, R635): twelve months' bars rise, split into
    # clustered pairs, stack, then stretch to 100% with August's share named (frames: N05's render in the take's colors)
    "qs_three_br1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_05_br1/br1t_take"}},
    # qs_three_hm1: Quick Sight 2027 Journey 1 N06 Heat Map's HM1 in three.js (job P1 of research/qs2027; wired by
    # N06, drawn for the side layout, R612, R635): a grid of numbers turns into shades, light for low, dark for
    # high, and a frame traces 2020 and East's and Central's 2025 (frames: N06's render in the take's purple)
    "qs_three_hm1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_06_hm1/hm1t_take"}},
    # qs_three_pb1: Quick Sight 2027 Journey 1 N07 Publish and Share a Dashboard's PB1 in three.js (job P1 of
    # research/qs2027; wired by N07, drawn for the side layout, R612, R635): a copy of the analysis lifts into a
    # dashboard's frame, readers come up, the author's edit stays on the analysis until Publish sends a new copy
    "qs_three_pb1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_07_pb1/pb1t"}},
    # qs_three_cd1: Quick Sight 2027 Journey 2 N08 Connect the Flights Dataset's CD1 in three.js (job P2 of
    # research/qs2027; wired by N08, drawn for the side layout, R612, R635): a workbook, a dataset and an empty
    # chart; the dataset card fills the gap, and its flight_date chip turns from Text to Date
    "qs_three_cd1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_08_cd1/cd1t_v2"}},
    # qs_three_sp1: Quick Sight 2027 Journey 2 N09 Chart Spotlight: Sparklines's SP1 in three.js (job P2 of
    # research/qs2027; wired by N09, drawn for the side layout, R612, R635): a table of the four regions' totals,
    # then a sparkline in every row, rings on each line's 2020 low
    "qs_three_sp1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_09_sp1/sp1t"}},
    # qs_three_pf1: Quick Sight 2027 Journey 2 N10 Parameters: Conditional Formatting's PF1 in three.js (job P2 of
    # research/qs2027; wired by N10, drawn for the side layout, R612, R635): a Profit column, then a slider over it,
    # its knob gliding to 18,000 while Fasteners and Labels turn orange
    "qs_three_pf1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_10_pf1/pf1t"}},
    # qs_three_wf1: Quick Sight 2027 Journey 2 N11 Chart Spotlight: Waterfall Chart's WF1 in three.js (job P2 of
    # research/qs2027; wired by N11, drawn for the side layout, R612, R635): the Total bar alone, then the sixteen
    # gains climbing from zero, the orange Tables loss stepping down, and the Total brightening at the end
    "qs_three_wf1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_11_wf1/wf1t"}},
    # qs_three_dt1: Quick Sight 2027 Journey 2 N14 Parameters: Navigation and Drill-Through's DT1 in three.js (job
    # P2 of research/qs2027; wired by N14, drawn for the side layout, R612, R635): the High Level donut and the Details
    # rows, the CatParam pill holding +All, a click on Technology that the pill carries across, and the Details rows
    # filtered to Technology's four sub-categories
    "qs_three_dt1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_14_dt1/dt1t"}},
    # qs_three_ms1: Quick Sight 2027 Journey 2 N12 Parameters: Measure Switching's MS1 in three.js (job P2 of
    # research/qs2027; wired by N12, drawn for the side layout, R612, R635): three bar charts (Sales, Profit,
    # Quantity) draw together into one with a Select Measure control; Profit, then Quantity picked, the bars and the
    # title's word following
    "qs_three_ms1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_12_ms1/ms1t"}},
    # qs_three_nd1: Quick Sight 2027 Journey 2 N16 Parameters: Navigating Between Dashboards's ND1 in three.js (job
    # P2 of research/qs2027; wired by N16, drawn for the side layout, R612, R635): two plates, Category Overview's
    # three bars and Category Detail's 17 rows; a click on Office Supplies, a copper link carrying its pill across,
    # and the detail rows filtered to Office Supplies' nine
    "qs_three_nd1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_16_nd1/nd1t"}},
    # qs_three_tm1: Quick Sight 2027 Journey 2 N13 Chart Spotlight: Tree Map's TM1 in three.js (job P2 of
    # research/qs2027; wired by N13, drawn for the side layout, R612, R635): one whole, split into the video's 17
    # boxes at their true areas (sales by sub-category), then coloured by profit on the product's one-blue scale
    "qs_three_tm1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_13_tm1/tm1t"}},
    # qs_three_pi1: Quick Sight 2027 Journey 2 N15 Chart Spotlight: Pie Chart's PI1 in three.js (job P2 of
    # research/qs2027; wired by N15, drawn for the side layout, R612, R635): the donut's hole fills, then the two
    # close slices (Furniture, Office Supplies) become two bars at their true heights
    "qs_three_pi1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_15_pi1/pi1t"}},
    # qs_three_mp1: Quick Sight 2027 Journey 2 N17 Chart Spotlight: Filled Map's MP1 in three.js (job P2 of
    # research/qs2027; wired by N17, drawn for the side layout, R612, R635): a small table plate with the Furniture
    # pill, a map plate whose three countries shade in Quick Sight's blue ramp with a legend to 742K, then a copper
    # link turns the pill to Technology and the countries re-shade (legend 836K)
    "qs_three_mp1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_17_mp1/mp1t"}},
    # qs_blender_mp1b: Quick Sight 2027 Journey 2 N17 Chart Spotlight: Filled Map's MP1b (job L3 of research/qs2027,
    # David's note 21, R659): MP1 frame for frame, rendered in Blender with the countries' real outlines (Census
    # cb_2023 20m, Natural Earth 50m); the chips and pills in its frames (wired by job L1)
    "qs_blender_mp1b": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                        "files": {"frames": "qs27_17_mp1b/mp1bt"}},
    # qs_blender_mp1c: N17 Filled Map's MP1c (job U3 of research/qs2027, David's note 49): MP1b frame for frame
    # with the contiguous United States only (no Alaska, no Hawaii); France and Australia unchanged
    "qs_blender_mp1c": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                        "files": {"frames": "qs27_17_mp1c/mp1ct"}},
    # qs_three_ul1: Quick Sight 2027 Journey 2 N18 URL Navigation Actions' UL1 in three.js (job P2 of
    # research/qs2027; wired by N18, drawn for the side layout, R612, R635): the nine bars, a click on Technology's
    # Consumer bar opens a menu whose two slots take the bar's category and segment, then the dashboard opens with
    # all three categories and the chip 'No filter passed'
    "qs_three_ul1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_18_ul1/ul1t"}},
    # qs_three_bu1: Quick Sight 2027 Journey 2 N19 Highcharts: Bullet Chart's BU1 in three.js (job P2 of
    # research/qs2027; wired by N19, drawn for the side layout, R612, R635): six empty region tracks, bars of coal
    # consumption grow, dark production markers drop on, then the bars take the code's colours (orange above
    # production, light blue below)
    "qs_three_bu1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_19_bu1/bu1t"}},
    # qs_three_bb1: Quick Sight 2027 Journey 2 N20 Highcharts: Bar-in-Bar Chart's BB1 in three.js (job P2 of
    # research/qs2027; wired by N20, drawn for the side layout, R612, R635): six empty region rows and the legend, the
    # wide light blue consumption bars grow, the narrow dark gray production bars grow inside them, then Asia's and
    # Oceana's rows outlined
    "qs_three_bb1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_20_bb1/bb1t"}},
    # qs_three_la1: Quick Sight 2027 Journey 2 N21 LAC-A: Aggregate at the Customer Level's LA1 in three.js (job P2
    # of research/qs2027; wired by N21, drawn for the side layout, R612, R635): the region totals, a disc for about
    # every 50 customers, each disc's stack of one customer's sales, then the per-customer average at each row's end
    "qs_three_la1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_21_la1/la1t"}},
    # qs_three_lw1: Quick Sight 2027 Journey 2 N22 LAC-W: Dynamic Percent of Population's LW1 in three.js (job P2
    # of research/qs2027; wired by N22, drawn for the side layout, R612, R635): the whole that shrinks under the part
    # (India's slice of the world's bar; a filter fades the bar to Asia's length and the share doubles; the fix)
    "qs_three_lw1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_22_lw1/lw1t"}},
    # qs_three_jo1: Quick Sight 2027 Journey 3 N23 Joins in Depth's JO1 in three.js (job P3 of research/qs2027;
    # wired by N23, drawn for the side layout, R612, R635): two tables, one key, and the count (an airport's two rows
    # double its flights, the count rolls up by 41,483, and back once the old row goes)
    "qs_three_jo1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_23_jo1/jo1t"}},
    # qs_three_pv1: Quick Sight 2027 Journey 3 N24 Pivot and Unpivot's PV1 in three.js (job P3 of research/qs2027;
    # wired by N24, drawn for the side layout, R612, R635): the wide grid folds into two columns, and the chart draws
    "qs_three_pv1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_24_pv1/pv1t"}},
    # qs_three_ag1: Quick Sight 2027 Journey 3 N25 Aggregate in Data Preparation's AG1 in three.js (job P3 of
    # research/qs2027; wired by N25, drawn for the side layout, R612, R635): half a million dots become 434 tiles
    "qs_three_ag1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_25_ag1/ag1t"}},
    # qs_three_sq1: Quick Sight 2027 Journey 3 N26 Custom SQL vs. Visual Data Preparation's SQ1 in three.js (job P3
    # of research/qs2027; wired by N26, drawn for the side layout, R612, R635): the steps fold into one SQL box
    "qs_three_sq1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_26_sq1/sq1t"}},
    # qs_three_en1: Quick Sight 2027 Journey 3 N27 Enrich a Dataset's EN1 in three.js (job P3 of research/qs2027;
    # wired by N27, drawn for the side layout, R612, R635): one column gains its context
    "qs_three_en1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_27_en1/en1t"}},
    # qs_three_sc1: Quick Sight 2027 Journey 3 N28 Row-level and Column-level Security's SC1 in three.js (job P3 of
    # research/qs2027; wired by N28, drawn for the side layout, R612, R635): one table, a rule, a locked column
    "qs_three_sc1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_28_sc1/sc1t"}},
    # qs_three_rr1: Quick Sight 2027 Journey 3 N29 Ranking and Running Totals' RR1 in three.js (job P3 of
    # research/qs2027; wired by N29, drawn for the side layout, R612, R635): the pivot fills its rank and running total
    "qs_three_rr1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_29_rr1/rr1t"}},
    # qs_three_pg1: Quick Sight 2027 Journey 3 N30 PRE_FILTER and PRE_AGG's PG1 in three.js (job P3 of research/qs2027;
    # wired by N30, drawn for the side layout, R612, R635): the order above the Product Table, a West filter
    "qs_three_pg1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_30_pg1/pg1t"}},
    # qs_three_cp1: Quick Sight 2027 Journey 3 N31 Capstone's CP1 in three.js (job P3 of research/qs2027; wired by
    # N31, drawn for the side layout, R612, R635): the West's dashboard fills in, three other regions' pages behind
    "qs_three_cp1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_31_cp1/cp1t"}},
    # qs_three_th1: Quick Sight 2027 Journey 1 06a Themes' TH1 in three.js (job E3's art helper of research/qs2027,
    # R642; drawn for the quick layout's left panel beside the reused HeyGen intro, as 07-B's bk1t): a theme card
    # (Colors: the six Flight Pastels swatches; Fonts: Aa) whose colours East's six bars take on "every"
    "qs_three_th1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "qs27_06a_th1/th1t"}},
    # tj_season_s1: 04-C's S1, a ribbon of 36 month tiles (2021 to 2023 in the video's year colours) breaking into
    # twelve month columns that grow into stacked bars of AVG(Weather Delay), a storm over July, sorted tallest
    # first, the "Seasonality" pill; s1b: dark keylines between each bar's years (G37); s1 without them, kept
    # (R4/blender/s1_season.py). David's review of 2026-11-10 (R541, R542, R544; research/overlay_build/tj1_intros/
    # R5/s2/): s2, the same piece and beats seen straight on with bevelled bars, and in place of the storm four season
    # pictures made in Blender (a snowflake, a flower, a sun, a leaf) that pop in over their months on "seasonality",
    # an underline in each season's colour under its months' initials, and ride with the bars as they sort (the sun
    # over the three tallest). The tilted s1 and s1b frames stay in the library (CATALOG.md)
    "tj_season_s1": {"cx": 402, "cy": 392, "size": 0, "reach": (-304, -242, 304, 242), "min_s": 3.0,
                     "files": {"frames": "tj1_intro_04c_s1/s2"}},
}
# R490: the pieces timed by beats, each on its own word (a steps entry's "beats_on", in this order), checked by
# beat_times: "min_s" each beat's least time from the piece's start (its t0, its word less lead_s), "gap_s" the least
# time from the beat before; "done_s" from the last beat to its last part whole (art_min_s adds T7's read and the exit).
# The times inside each piece (TjIntros.tsx) are the previews' own, measured from these beats.
BEAT_PIECES = {
    # the click: the plug clip's frame 22 (0.7 s into its clip, which starts at t0); the rise on "to (data)"; the
    # page, the database and the server each on its word; the server's lights on 0.27 s after it rises in
    "tj_connect_sources": {"beats": ["click", "rise", "file", "database", "server"], "min_s": [0.7, 0, 0, 0, 0],
                           "gap_s": [0.3, 0.55, 0.5, 0.5], "done_s": 0.3},
    # t0 the green pill (on "measure"); the blue pill on "dimension"; the snap on "split": the board's clip starts
    # 0.64 s before it, so its bars slide out of the axis on the snap (clip frame 20) and are out 0.66 s later
    "tj_bar_pills": {"beats": ["blue pill", "snap"], "min_s": [0.3, 0.64], "gap_s": [0.4], "done_s": 0.7},
    # t0 the chip (on "knows"); the pin lands on "places" (it falls for 0.3 s before); the globe 0.08 s and the tag
    # 0.33 s after it lands, the tag in by 0.68 s
    "tj_map_chip": {"beats": ["pin lands"], "min_s": [0.6], "gap_s": [], "done_s": 0.7},
    # t0 the sheets' flight (0.5 s); the lock on "dashboard"; the Texas click on "click" (the pointer 0.55 s before);
    # the shrink on "filter" (the re-sort 0.47 s after it, 0.8 s long); the bar's click on "explore" (the pointer
    # leaves Texas 0.75 s before), the map's morph 0.1 s after it (0.73 s), the airline's tag in by 0.85 s
    "tj_dash_snap": {"beats": ["lock", "click", "filter", "explore"], "min_s": [0.5, 1.0, 1.4, 2.6],
                     "gap_s": [0.6, 0.6, 1.3], "done_s": 0.85},
    # pivot_split (P1): t0 the panel and the row's slide (whole by 0.75 s); the crack on "split" (its clip 0.5 s); the
    # rise on "year" (six bars 0.05 s apart, 0.6 s in all, their values and years with them); the trend line from
    # 0.2 s before "see", drawn in 0.6 s, its arrowhead whole 0.15 s later
    "pivot_split": {"beats": ["split", "rise", "trend"], "min_s": [0.75, 0, 0], "gap_s": [0.6, 0.75],
                    "done_s": 0.75},
    # R496: t0 the panel (0.45 s in); each beat a render segment's start, just before its word (TjIntroE1.tsx): the
    # tile's drop (14 frames), the region slabs (18), Central's states (18), the pin (20), the roll-up (22), the dip
    # (16 frames: the finished picture whole 0.5 s after its beat, the Texas and Dallas chips back by 0.53 s)
    "tj_drill_e1": {"beats": ["levels", "region", "state", "city", "big questions", "small ones"],
                    "min_s": [0.4, 0, 0, 0, 0, 0], "gap_s": [0.45, 0.6, 0.55, 0.65, 0.7], "done_s": 0.55},
    # R498: t0 the panel (0.4 s in); each beat a render segment's start just before its word, and the pill's drop
    # (TjIntroG1.tsx): the tilt (18 frames), West, Central and East rising (10 frames each), the paperclip (18 frames,
    # still 0.57 s after its beat), the pill (lands 0.24 s after its beat, squashed by 0.4 s)
    "tj_regions_g1": {"beats": ["three regions", "West", "Central", "East", "a group", "makes one"],
                      "min_s": [0.35, 0, 0, 0, 0, 0], "gap_s": [0.55, 0.3, 0.3, 0.3, 0.2], "done_s": 0.4},
    # 02-D D1 (blender-B): t0 the panel (0.4 s in); the tilt (18 frames) on "level", the glass layer's drop (18
    # frames) on "layer", held apart at least 0.2 s, the stack (20 frames) on "layers"; the pills' row whole 0.65 s
    # after it (TjIntrosR2B.tsx)
    "tj_layers_d1": {"beats": ["tilt", "drop", "stack"], "min_s": [0.2, 0, 0], "gap_s": [0.6, 0.8], "done_s": 0.67},
    # 03-D D1: the bar's slide (18 frames) on "average", the break and roll-out (36) on "spread", the box (18) on
    # "middle", the whiskers and caps (20) on "whiskers", whole 0.65 s after it
    "tj_box_d1": {"beats": ["rise", "spread", "box", "whiskers"], "min_s": [0.2, 0, 0, 0], "gap_s": [0.6, 1.2, 0.6],
                  "done_s": 0.65},
    # 03-A I1: frame 1 (the plane at its gate) from t0; the taxi out (36 frames) on "taxiing", the take-off (36) on
    # "takeoff", the approach, touch-down (its 27th frame, on "landing") and the taxi in (72) from 0.9 s before
    # "landing", the bars (24) on "Side (by side)", the Taxi Out bar's glow (15) on "longer"
    "tj_taxi_i1": {"beats": ["taxi", "takeoff", "landing", "bars", "longer"], "min_s": [0.2, 0, 0, 0, 0],
                   "gap_s": [1.2, 1.2, 2.4, 0.8], "done_s": 0.5},
    # tj_grid_h1 (blender-A): t0 the panel (0.4 s in); the tiles' drop on "colors" (18 frames, the last tile down
    # 0.53 s after its beat), the colour wave on "value" (16 frames: done 0.43 s after), the numbers' brightening on
    # "numbers" (0.4 s), B6's lift and gold ring on "pattern" (whole 0.4 s after its beat)
    "tj_grid_h1": {"beats": ["colors", "value", "numbers", "pattern"], "min_s": [0.3, 0, 0, 0],
                   "gap_s": [0.6, 0.45, 0.35], "done_s": 0.45},
    # tj_barinbar_bb (blender-A): t0 the panel (0.4 s in); render segments of 14 frames on "bar-in-bar" (the Taxi Out
    # bars), "one" (the Taxi In bars), "inside" (each rises in), "single" (eight rows close to four); the panel's
    # 0.45 s shrink on "saves"
    "tj_barinbar_bb": {"beats": ["bar-in-bar", "one", "inside", "single", "saves"], "min_s": [0.35, 0, 0, 0, 0],
                       "gap_s": [0.5, 0.5, 0.5, 0.47], "done_s": 0.45},
    # tj_bullets_k1 (blender-A): t0 the panel (0.4 s in); render segments on "bullet chart" (16 frames, the bars),
    # "short line" (16, the lines drop on), "two bars" (18, the pairs open), "so" (the chart stays clean: 16 frames,
    # the bullets clean 0.43 s after its beat, done_s; the panel's 1.5 % settle runs 0.25 s from there: no new part)
    "tj_bullets_k1": {"beats": ["bullet chart", "short line", "two bars", "so"], "min_s": [0.35, 0, 0, 0],
                      "gap_s": [0.55, 0.55, 0.6], "done_s": 0.45},
    # tj_line_l1 (04-A L1, R4): t0 the panel and the floor of months (0.4 s in); the draw (36 frames: the line whole 1.1
    # s after its beat) on "shows" ("it shows growth"), the amber glow down the drop (18) on "falls", the glint (18) on
    # "trend", the pull back and the green (24; still 0.63 s after its beat) on "continuous", the blocks (24; whole
    # 0.57 s after) and the "Discrete" pill (in by 0.75 s) on "discrete". L1b (the 2026-11-10 review) keeps the five
    # segments and their frame counts: the fall turns red on "falls", no pull back (the view never moves)
    "tj_line_l1": {"beats": ["draw", "fall", "trend", "continuous", "discrete"], "min_s": [0.25, 0, 0, 0, 0],
                   "gap_s": [1.15, 0.6, 0.6, 0.65], "done_s": 0.75},
    # tj_area_a1 (04-B A1, R4): t0 the empty panel (0.4 s in); the tangle (36 frames: every line in by 1.0 s) on
    # "into" ("tangles into a mess"), the stack (30; whole 0.9 s after, the pill in by 0.8 s) on "stacked", the
    # sort (30; whole 0.9 s after) on "sort", the big three's keylines (15; whole 0.33 s after) and tags (in by 0.4 s)
    # from 0.35 s before "busiest"
    "tj_area_a1": {"beats": ["tangle", "stack", "sort", "bottom"], "min_s": [0.2, 0, 0, 0],
                   "gap_s": [1.0, 0.9, 0.9], "done_s": 0.45},
    # tj_flight_a1 (05-A A1, R6): t0 the empty panel (0.4 s in); the split (33 frames: every card in its lane by 1.1 s,
    # the left lane's copper by then) on "row-level", the work (30; whole 1.0 s after: the left stack, the right
    # pour) from just before "The", the merge (30; the token in by 1.0 s, its words by 0.75 s) from just before
    # "aggregate", the check (15; whole 0.5 s after) on "right"
    "tj_flight_a1": {"beats": ["split", "work", "merge", "check"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.15, 1.05, 1.0], "done_s": 0.5},
    # tj_flight_b1 (05-B B1, R6): t0 the empty panel (0.4 s in); the switch (30 frames: the deck whole by 0.93 s, the
    # switch drawn by 0.87 s) on "sort", the lanes (82; the last card in its lane 2.7 s after, each lane's tag in as
    # its first card passes the switch) on "long", the light (54; the last card lit 1.67 s after, the "Row-level" pill
    # in by 0.4 s) on "row-level", the bars (20; whole 0.6 s after, the counts in by 0.6 s) just before "split"
    "tj_flight_b1": {"beats": ["switch", "lanes", "light", "bars"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [0.95, 2.75, 1.7], "done_s": 0.6},
    # tj_flight_c1 (05-C C1, R6): t0 the empty panel (0.4 s in); the split (60 frames: both cards in by 0.3 s, the last
    # pile whole by 1.6 s, held to 2.0 s) on "delayed", the worst (24; the January 15 piles' hop over by 0.55 s, their
    # glow up by 0.3 s, the dates in by 0.45 s) on "worst", the share (50; the cards gone by 0.33 s, the merge whole by
    # 0.6 s, the rulers by 0.9 s, both lines drawn and the piles faded by 1.3 s, the rulers' numbers and the "Dual
    # axis" pill in by 1.1 s) on "share"
    "tj_flight_c1": {"beats": ["split", "worst", "share"], "min_s": [0.4, 0, 0],
                     "gap_s": [2.0, 0.8], "done_s": 1.35},
    # tj_flight_d1 (05-D D1, R6): t0 the empty panel (0.4 s in); the gather (54 frames: the floor rule drawn by 0.47 s,
    # the last card in its stack by 1.37 s) on "airports", the across (22; the stacks at their delays by 0.6 s) on
    # "across", the up (22; the stacks at their cancellations and the left rule drawn by 0.6 s) on "up", the mark (30;
    # the cards folded and the rings whole by 0.57 s, the codes in by 0.75 s) on "mark", the together (36; the line
    # drawn by 0.8 s, the "Scatterplot" pill in by 0.8 s) on "together"
    "tj_flight_d1": {"beats": ["gather", "across", "up", "mark", "together"], "min_s": [0.4, 0, 0, 0, 0],
                     "gap_s": [1.4, 0.65, 0.65, 0.8], "done_s": 0.85},
    # tj_three_bk1 (07-B B-K1 in three.js, R576): t0 the empty panel (0.4 s in); the cursor (54 frames) on
    # "interactive", the tap and wires (48) on "responds", the pill (30) on "actions", the filter (45) on "filter", the
    # link card's flip (60) on "open"; each segment's whole length as its gap (job I's fits: every gap in the voiced
    # intro is longer, research/overlay_build/tj1_r14_intros/data/beats_r14.json)
    "tj_three_bk1": {"beats": ["interactive", "responds", "actions", "filter", "open"], "min_s": [0.4, 0, 0, 0, 0],
                     "gap_s": [1.8, 1.6, 1.0, 1.5], "done_s": 2.0},
    # tj_three_ak1 (07-A A-K1 in three.js, R576): the cards (60 frames) on "three", the borders and the bar (60) on
    # "clean", the outline round the row (40) on "containers", to the bar (20) on "row", round the column (40) on
    # "column"; each segment's whole length as its gap (job I's fits: beats_r14.json, row to column 0.72 s for 0.67)
    "tj_three_ak1": {"beats": ["three", "clean", "containers", "row", "column"], "min_s": [0.4, 0, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.33, 0.67], "done_s": 1.35},
    # job W of research/tj1_r14 (R576): the first segment plays from the piece's start (its first beats_on word less
    # lead_s: "dt" -0.4 on that word, so min_s 0), as job I's and module 06's previews David picked from played it;
    # each gap_s the segment's whole length, done_s the last segment's (F1's: the flights tags are in 1.13 s, inside it)
    # The first gap has 0.08 to 0.16 s to spare on tonight's voice ("which" to "biggest" 1.68 s for G1's 1.6): the
    # 0.4 s head start makes it fit. A re-voice that stops it can't take a pause (mid-sentence, R502): raise the first
    # dt and lead_s together (to LEAD_MAX_S), or let gap_s[0] be shorter than the segment (its last frames hold)
    "tj_three_e1": {"beats": ["gather", "split", "pie", "sized"], "min_s": [0.0, 0, 0, 0],
                    "gap_s": [1.73, 1.2, 1.5], "done_s": 1.8},
    "tj_treemap_f1": {"beats": ["gather", "split", "treemap", "sized"], "min_s": [0.0, 0, 0, 0],
                      "gap_s": [1.6, 1.2, 1.6], "done_s": 1.6},
    "tj_three_g1": {"beats": ["gather", "break", "pack", "sized"], "min_s": [0.0, 0, 0, 0],
                    "gap_s": [1.6, 1.33, 1.5], "done_s": 1.67},
    "tj_three_h1": {"beats": ["fan", "peel", "cloud", "sized"], "min_s": [0.0, 0, 0, 0],
                    "gap_s": [1.6, 1.8, 1.8], "done_s": 1.2},
    "tj_three_j1": {"beats": ["scatter", "term", "ranges", "bars", "bins"], "min_s": [0.0, 0, 0, 0, 0],
                    "gap_s": [1.8, 1.0, 1.6, 2.2], "done_s": 1.2},
    "tj_three_ck1": {"beats": ["story", "step", "click", "weekly", "point"], "min_s": [0.0, 0, 0, 0, 0],
                     "gap_s": [1.6, 2.2, 1.6, 1.2], "done_s": 1.6},
    "tj_three_tn1": {"beats": ["top", "parameter", "choose", "region", "context"], "min_s": [0.0, 0, 0, 0, 0],
                     "gap_s": [2.0, 1.4, 2.0, 2.0], "done_s": 2.0},
    "tj_three_rk1": {"beats": ["region", "rank", "busiest", "keeps"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 2.0], "done_s": 1.95},
    "tj_three_cf1": {"beats": ["choose", "number", "calculated", "any"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 0.8, 2.0], "done_s": 2.0},
    "tj_three_cu1": {"beats": ["table", "row", "column", "category", "compute"], "min_s": [0.4, 0, 0, 0, 0],
                     "gap_s": [2.0, 0.93, 1.2, 0.6], "done_s": 2.0},
    "tj_three_cu3": {"beats": ["table", "row", "column", "category", "compute"], "min_s": [0.4, 0, 0, 0, 0],
                     "gap_s": [2.0, 0.93, 1.2, 0.6], "done_s": 2.0},
    "tj_three_cf3": {"beats": ["choose", "weather", "five", "number", "calculated", "any"],
                     "min_s": [0.4, 0, 0, 0, 0, 0], "gap_s": [2.0, 1.2, 0.8, 0.8, 2.0], "done_s": 2.0},
    "tj_three_gr1": {"beats": ["quarter", "year", "before", "quick"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.37], "done_s": 2.0},
    "tj_three_cx1": {"beats": ["day", "reference", "slider", "moves"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 2.0], "done_s": 2.0},
    "tj_three_cx4": {"beats": ["day", "reference", "slider", "moves"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 2.0], "done_s": 2.0},
    "tj_three_ma1": {"beats": ["average", "window", "smooths", "either", "parameter"], "min_s": [0.4, 0, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 2.0, 1.2], "done_s": 2.0},
    "tj_three_rp1": {"beats": ["running", "two", "adds", "share"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.37, 2.0, 2.0], "done_s": 2.0},
    "tj_three_lx1": {"beats": ["level", "differ", "fixed", "region", "exclude"], "min_s": [0.4, 0, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.67, 2.0], "done_s": 2.0},
    "tj_three_fm1": {"beats": ["average", "fixed", "before", "column", "context"], "min_s": [0.4, 0, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 2.0, 2.0], "done_s": 1.95},
    "tj_three_fd1": {"beats": ["count", "chart", "each", "fixed", "dimension"], "min_s": [0.4, 0, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 2.0, 2.0], "done_s": 2.0},
    "tj_three_xt1": {"beats": ["file", "table", "airports"], "min_s": [0.4, 0, 0],
                     "gap_s": [2.0, 2.0], "done_s": 2.0},
    # tj_three_un1 (04-B UN1, WIRING.md): each segment's whole length as its gap (25, 24 and 60 frames at 30 fps)
    "tj_three_un1": {"beats": ["sheets", "airports", "stack", "table"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [0.83, 0.8, 2.0], "done_s": 1.5},
    # tj_three_rl1 (04-C RL1, WIRING.md): each segment's whole length as its gap (24, 24, 30 and 24 frames at 30 fps)
    "tj_three_rl1": {"beats": ["flights", "weather", "noodle", "fields", "combine"], "min_s": [0.4, 0, 0, 0, 0],
                     "gap_s": [0.8, 0.8, 1.0, 0.8], "done_s": 1.2},
    # tj_three_jn1 (04-D JN1, WIRING.md): each segment's whole length as its gap (40, 48 and 42 frames at 30 fps)
    "tj_three_jn1": {"beats": ["tables", "rows", "sum"], "min_s": [0.4, 0, 0],
                     "gap_s": [1.33, 1.6], "done_s": 1.4},
    # tj_three_bl1 (04-E BL1, WIRING.md): each segment's whole length as its gap (30, 24 and 34 frames at 30 fps)
    "tj_three_bl1": {"beats": ["sources", "own", "match"], "min_s": [0.4, 0, 0],
                     "gap_s": [1.0, 0.8], "done_s": 1.15},
    # tj_three_hx1 (05-A HX1, WIRING.md): each segment's whole length as its gap (30, 42, 30 and 24 frames at 30 fps)
    "tj_three_hx1": {"beats": ["states", "hexes", "flights", "names"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.0, 1.4, 1.0], "done_s": 0.8},
    # tj_three_bg1 (05-B BG1, WIRING.md): each segment's whole length as its gap (30, 18, 40 and 20 frames at 30 fps)
    "tj_three_bg1": {"beats": ["picture", "marks", "size", "washout"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.0, 0.6, 1.33], "done_s": 0.7},
    # tj_three_pa1 (06-A PA1, WIRING.md): each segment's whole length as its gap (36, 48 and 60 frames at 30 fps)
    "tj_three_pa1": {"beats": ["bars", "open", "move"], "min_s": [0.4, 0, 0],
                     "gap_s": [1.2, 1.6], "done_s": 2.0},
    # tj_three_sa1 (06-B SA1, WIRING.md): each segment's whole length as its gap (54, 36 and 54 frames at 30 fps)
    "tj_three_sa1": {"beats": ["set", "colour", "hover"], "min_s": [0.4, 0, 0],
                     "gap_s": [1.8, 1.2], "done_s": 1.8},
    # tj_three_nv1 (06-C NV1, WIRING.md): each segment's whole length as its gap (45, 48 and 45 frames at 30 fps)
    "tj_three_nv1": {"beats": ["tooltip", "details", "back"], "min_s": [0.4, 0, 0],
                     "gap_s": [1.5, 1.6], "done_s": 1.5},
    # qs_three_sm1 (Quick Sight 2027 N01 SM1, WIRING.md): each segment's whole length as its gap (60 frames each at
    # 30 fps)
    "qs_three_sm1": {"beats": ["line", "split", "own"], "min_s": [0.4, 0, 0],
                     "gap_s": [2.0, 2.0], "done_s": 2.0},
    # qs_three_fc1 (Quick Sight 2027 N02 FC1, WIRING.md): each segment's whole length as its gap (sheet 60, state
    # 28, city 28, reader 32 frames at 30 fps)
    "qs_three_fc1": {"beats": ["sheet", "state", "city", "reader"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 0.93, 0.93], "done_s": 1.1},
    # qs_three_sk1 (Quick Sight 2027 N03 SK1, WIRING.md): each segment's whole length as its gap (total 50, flow 60,
    # airline 50, airport 41 frames at 30 fps)
    "qs_three_sk1": {"beats": ["total", "flow", "airline", "airport"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.67, 2.0, 1.67], "done_s": 1.4},
    # qs_three_cb1 (Quick Sight 2027 N04 CB1, WIRING.md): each segment's whole length as its gap (bars 60, flat 60,
    # line 36, own 49 frames at 30 fps)
    "qs_three_cb1": {"beats": ["bars", "flat", "line", "own"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.2], "done_s": 1.65},
    # qs_three_br1 (Quick Sight 2027 N05 BR1, WIRING.md): each segment's whole length as its gap (bars 60, clustered
    # 49, stacked 60, shares 41 frames at 30 fps)
    "qs_three_br1": {"beats": ["bars", "clustered", "stacked", "shares"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 1.63, 2.0], "done_s": 1.4},
    # qs_three_hm1 (Quick Sight 2027 N06 HM1, WIRING.md): each segment's whole length as its gap (cells 36,
    # light 25, dark 60, patterns 60 frames at 30 fps)
    "qs_three_hm1": {"beats": ["cells", "light", "dark", "patterns"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.2, 0.83, 2.0], "done_s": 2.0},
    # qs_three_pb1 (Quick Sight 2027 N07 PB1, WIRING.md): each segment's whole length as its gap (copy 50,
    # people 58, changes 33, publish 41 frames at 30 fps)
    "qs_three_pb1": {"beats": ["copy", "people", "changes", "publish"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.67, 1.93, 1.1], "done_s": 1.4},
    # qs_three_cd1 (Quick Sight 2027 N08 CD1, WIRING.md): each segment's whole length as its gap (gap 60,
    # dataset 60, text 49, date 60 frames at 30 fps)
    "qs_three_cd1": {"beats": ["gap", "dataset", "text", "date"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.63], "done_s": 2.0},
    # qs_three_sp1 (Quick Sight 2027 N09 SP1, WIRING.md): each segment's whole length as its gap (totals, spark,
    # rows, drop: 60 frames each at 30 fps)
    "qs_three_sp1": {"beats": ["totals", "spark", "rows", "drop"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 2.0], "done_s": 2.0},
    # qs_three_pf1 (Quick Sight 2027 N10 PF1, WIRING.md): each segment's whole length as its gap (table, slider,
    # move: 60 frames each at 30 fps)
    "qs_three_pf1": {"beats": ["table", "slider", "move"], "min_s": [0.4, 0, 0],
                     "gap_s": [2.0, 2.0], "done_s": 2.0},
    # qs_three_wf1 (Quick Sight 2027 N11 WF1, WIRING.md): each segment's whole length as its gap (total 60, steps
    # 60, loss 41, final 60 frames at 30 fps)
    "qs_three_wf1": {"beats": ["total", "steps", "loss", "final"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.37], "done_s": 2.0},
    # qs_three_dt1 (Quick Sight 2027 N14 DT1, WIRING.md): each segment's whole length as its gap (sheets 58,
    # carry 60, clicked 60, filter 60 frames at 30 fps)
    "qs_three_dt1": {"beats": ["sheets", "carry", "clicked", "filter"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.93, 2.0, 2.0], "done_s": 2.0},
    # qs_three_ms1 (Quick Sight 2027 N12 MS1, WIRING.md): each segment's whole length as its gap (three 60, one 60,
    # picks 53, follow 60 frames at 30 fps)
    "qs_three_ms1": {"beats": ["three", "one", "picks", "follow"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.77], "done_s": 2.0},
    # qs_three_nd1 (Quick Sight 2027 N16 ND1, WIRING.md): each segment's whole length as its gap (two, click,
    # carry, filtered: 60 frames each at 30 fps)
    "qs_three_nd1": {"beats": ["two", "click", "carry", "filtered"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 2.0], "done_s": 2.0},
    # qs_three_tm1 (Quick Sight 2027 N13 TM1, WIRING.md): each segment's whole length as its gap (whole 60, size
    # 53, color 58, measures 60 frames at 30 fps)
    "qs_three_tm1": {"beats": ["whole", "size", "color", "measures"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 1.77, 1.93], "done_s": 2.0},
    # qs_three_pi1 (Quick Sight 2027 N15 PI1, WIRING.md): each segment's whole length as its gap (donut 60, pie
    # 41, close 60, bars 60 frames at 30 fps)
    "qs_three_pi1": {"beats": ["donut", "pie", "close", "bars"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 1.37, 2.0], "done_s": 2.0},
    # qs_three_mp1 (Quick Sight 2027 N17 MP1, WIRING.md): each segment's whole length as its gap (table 60, map
    # 58, shade 60, follow 60 frames at 30 fps)
    "qs_three_mp1": {"beats": ["table", "map", "shade", "follow"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 1.93, 2.0], "done_s": 2.0},
    # qs_blender_mp1b (N17 MP1b, job L3; wired by job L1): MP1's segments exactly (table 60, map 58, shade 60, follow
    # 60 frames)
    "qs_blender_mp1b": {"beats": ["table", "map", "shade", "follow"], "min_s": [0.4, 0, 0, 0],
                        "gap_s": [2.0, 1.93, 2.0], "done_s": 2.0},
    # qs_blender_mp1c (N17 MP1c, job U3): MP1b's segments exactly (table 60, map 58, shade 60, follow 60 frames)
    "qs_blender_mp1c": {"beats": ["table", "map", "shade", "follow"], "min_s": [0.4, 0, 0, 0],
                        "gap_s": [2.0, 1.93, 2.0], "done_s": 2.0},
    # qs_three_ul1 (Quick Sight 2027 N18 UL1, WIRING.md): each segment's whole length as its gap (chart 60, link
    # 60, name 41, open 60 frames at 30 fps)
    "qs_three_ul1": {"beats": ["chart", "link", "name", "open"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.37], "done_s": 2.0},
    # qs_three_bu1 (Quick Sight 2027 N19 BU1, WIRING.md): each segment's whole length as its gap (frame 60, bar
    # 60, marker 58, color 60 frames at 30 fps)
    "qs_three_bu1": {"beats": ["frame", "bar", "marker", "color"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.93], "done_s": 2.0},
    # qs_three_bb1 (Quick Sight 2027 N20 BB1, WIRING.md): each segment's whole length as its gap (two 60, wide
    # 60, narrow 49, glance 60 frames at 30 fps)
    "qs_three_bb1": {"beats": ["two", "wide", "narrow", "glance"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.63], "done_s": 2.0},
    # qs_three_la1 (Quick Sight 2027 N21 LA1, WIRING.md): each segment's whole length as its gap (totals 60, many
    # 60, each 50, average 60 frames at 30 fps)
    "qs_three_la1": {"beats": ["totals", "many", "each", "average"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.67], "done_s": 2.0},
    # qs_three_lw1 (Quick Sight 2027 N22 LW1, WIRING.md): each segment's whole length as its gap (part 60, shrink
    # 60, doubles 49, fix 60 frames at 30 fps)
    "qs_three_lw1": {"beats": ["part", "shrink", "doubles", "fix"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.63], "done_s": 2.0},
    # qs_three_jo1 (Quick Sight 2027 N23 JO1, WIRING.md): each segment's whole length as its gap (tables, twice,
    # count, fixed: 60 frames each at 30 fps)
    "qs_three_jo1": {"beats": ["tables", "twice", "count", "fixed"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 2.0], "done_s": 2.0},
    # qs_three_pv1 (Quick Sight 2027 N24 PV1, WIRING.md): each segment's whole length as its gap (wide 58 frames,
    # slots, fold, lines 60 each at 30 fps)
    "qs_three_pv1": {"beats": ["wide", "slots", "fold", "lines"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.93, 2.0, 2.0], "done_s": 2.0},
    # qs_three_ag1 (Quick Sight 2027 N25 AG1, WIRING.md): each segment's whole length as its gap (flights, tiles,
    # gone 60 frames each at 30 fps)
    "qs_three_ag1": {"beats": ["flights", "tiles", "gone"], "min_s": [0.4, 0, 0],
                     "gap_s": [2.0, 2.0], "done_s": 2.0},
    # qs_three_sq1 (Quick Sight 2027 N26 SQ1, WIRING.md): each segment's whole length as its gap (chain 49 frames,
    # fold, real, single 60 each at 30 fps)
    "qs_three_sq1": {"beats": ["chain", "fold", "real", "single"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.63, 2.0, 2.0], "done_s": 2.0},
    # qs_three_en1 (Quick Sight 2027 N27 EN1, WIRING.md): each segment's whole length as its gap (bare, doubt 60
    # frames, card 45, folder 60 at 30 fps)
    "qs_three_en1": {"beats": ["bare", "doubt", "card", "folder"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 1.5], "done_s": 2.0},
    # qs_three_sc1 (Quick Sight 2027 N28 SC1, WIRING.md): each segment's whole length as its gap (table 60 frames,
    # rows 36, column 60 at 30 fps)
    "qs_three_sc1": {"beats": ["table", "rows", "column"], "min_s": [0.4, 0, 0],
                     "gap_s": [2.0, 1.2], "done_s": 2.0},
    # qs_three_rr1 (Quick Sight 2027 N29 RR1, WIRING.md): each segment's whole length as its gap (60 frames each at
    # 30 fps)
    "qs_three_rr1": {"beats": ["rows", "top", "running", "share"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [2.0, 2.0, 2.0], "done_s": 2.0},
    # qs_three_pg1 (Quick Sight 2027 N30 PG1, WIRING.md): each segment's whole length as its gap (49, 60 and 60
    # frames at 30 fps)
    "qs_three_pg1": {"beats": ["order", "before", "agg", "west"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [1.63, 2.0, 2.0], "done_s": 2.0},
    # qs_three_cp1 (Quick Sight 2027 N31 CP1, WIRING.md): each segment's whole length as its gap (28, 60 and 60
    # frames at 30 fps)
    "qs_three_cp1": {"beats": ["kpi", "charts", "orders", "west"], "min_s": [0.4, 0, 0, 0],
                     "gap_s": [0.93, 2.0, 2.0], "done_s": 2.0},
    # qs_three_th1 (Quick Sight 2027 06a TH1, job E3): each segment's whole length as its gap (theme 52, fonts 53
    # frames at 30 fps), every's 30 frames as done_s
    "qs_three_th1": {"beats": ["theme", "fonts", "every"], "min_s": [0.4, 0, 0],
                     "gap_s": [1.73, 1.77], "done_s": 1.0},
    # tj_season_s1 (04-C S1, R4): t0 the panel and the ribbon with its years (0.4 s in); the split (30 frames: every
    # tile in its column by 0.97 s, the initials in by 1.2 s) on "twelve", the bars (24) on "Bars", the storm (24:
    # the cloud in by 0.4 s, the strikes 0.3 to 0.53 s after, the pill in by 0.75 s) on "seasonality", the sort
    # (24; whole 0.67 s after) from 0.4 s before "once" ("at a glance once they're sorted by size"). S2 (the 2026-11-10
    # review) keeps the four segments and their frame counts; its third, "seasons" (S1's storm), is the four season
    # pictures popping in 4 frames apart (the last whole 0.6 s after the beat), the pill in by 0.75 s as before
    "tj_season_s1": {"beats": ["split", "bars", "seasons", "sort"], "min_s": [0.5, 0, 0, 0],
                     "gap_s": [1.0, 0.8, 0.8], "done_s": 0.7},
}
CHIPS_DONE_S = 0.75                # field_chips: its last strike drawn this long after its last moment
                                   # (FieldChips.tsx: CHIPS_STRIKE_S[1] 0.5 + the strike's 0.25 s)
STILL_MAX_S = 10.0                  # R294 (W7): the intro's longest stretch with nothing new arriving ("about 10 s")


def intro_arrivals(sp):
    """[(stage seconds, what)]: everything that arrives on the quick intro's screen, in order (R294's "new"): its
    first frame, the series card, each aside's pop-up, each move of the avatar (to the left third; the card's growth
    and the zoom-down into the oval), the roadmap card and each of its rows, and the Part 1 card, where the main body
    takes over. A thing leaving isn't new."""
    i = sp["intro"]
    out = [(0.0, "the intro's first frame")]
    if i.get("series"):
        out.append((ctas.series_shown(i["series"])[0], "the series card"))
    out += [(a["t0"], f"the {a['icon']} pop-up") for a in i.get("asides") or []]
    out += [(a["t0"] + b, f"the {a['icon']}'s beat {j + 1}") for a in i.get("asides") or []   # R496: a beat
            for j, b in enumerate(a.get("beats") or [])]          # piece's beats each put a new picture up (W7)
    moves = {"left": "the move to the left third", "box": "the card's growth and the zoom-down into the oval"}
    out += [(m["at"], moves.get(m["to"], f"the move to {m['to']}")) for m in i["avatar"].get("moves") or []]
    if i.get("card"):
        out.append((i["card"]["t0"], "the roadmap card"))
        out += [(r["at"], f"the row \"{r['text']}\"") for r in i["card"].get("rows") or []]
    if i.get("chapter"):
        out.append((i["chapter"]["t0"], "the Part 1 card"))
    return sorted(out, key=lambda a: a[0])


def check_intro_still(sp, max_s=STILL_MAX_S):
    """R294, VIDEO_RULES W7 (David's I1, Redshift round 1: 00:00 to 00:15 held the full-frame avatar with only the
    series card in its first seconds, before the plane and cloud asides): no stretch of the quick intro, from its
    first frame to the Part 1 card, runs over max_s with nothing new arriving on screen. The fix is a pop-up on what
    the line names there (the steps file's stage.quick.asides). Returns findings, times on the final (the intro is its
    first clip)."""
    if sp.get("design") != "quick":
        return []
    arr = intro_arrivals(sp)
    return [{"t": round(t0, 2), "until": round(t1, 2), "what": f"the intro holds {t1 - t0:.1f} s with nothing new on "
             f"screen, from {a} at {t0:.1f} s to {b} at {t1:.1f} s (R294: over {max_s:.0f} s; a pop-up on what the line "
             "names there, stage.quick.asides)"}
            for (t0, a), (t1, b) in zip(arr, arr[1:]) if t1 - t0 > max_s + 1e-6]


def still_gate(sp, out, allow=None):
    """main's R294 stop (W7, R312 item 8), before any render: check_intro_still's findings into out/check_still.json,
    and True (stop) when there are any, unless `allow` gives why they may stand (--allow-still="<why>", Fable's M3:
    David's call for a video he has already approved whose intro has no pop-ups, Athena's and S3's, so an unrelated
    re-run of its stage, a caption fix or a new outro, isn't blocked until its steps file gets asides). Allowed, each
    finding keeps {"allowed": {why, on}} in check_still.json (as clipwords' accept does) and the stage plan gets a
    note (sp["notes"], written to out/stage_plan.json), so the waiver is read wherever the round is; with nothing to
    allow, nothing is recorded. A reason that is only spaces is refused."""
    found = check_intro_still(sp)
    if allow is not None and not allow.strip():
        raise SystemExit("--allow-still needs a reason: --allow-still=\"<why the still intro stands>\"")
    if found and allow is not None:
        from datetime import date
        on = date.today().isoformat()
        found = [{**f, "allowed": {"why": allow.strip(), "on": on}} for f in found]
        sp.setdefault("notes", []).append({"check": "W7 (R294)", "allowed": allow.strip(), "on": on,
                                           "findings": [f["what"] for f in found]})
        (out / "stage_plan.json").write_text(json.dumps(sp, indent=1), encoding="utf-8")
    (out / "check_still.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
    print(f"W7 (the intro's still stretches, R294): {len(found)} finding(s)"
          + (f", allowed: {allow.strip()}" if found and allow is not None else ""))
    for f in found:
        print("  " + f["what"])
    return bool(found) and allow is None


def layers_quick(sp, png=True):
    """The Quick Series stage as the final's layers, each on its own track (David's qs1b notes A.2: "Layered in
    Premiere, not burned in. I want to move things around."), in frames of its own stage clip (the intro's from the
    final's first frame, the outro's from where it starts): [{key, kind, track, a, b (end exclusive), src, what,
    file?, in?, keys?}]. src "png": a picture in the stage's public folder, held (the avatar's with keys,
    pose_keys); "render": Remotion's frames a to b - 1 of the layer alone (render_jobs, clips/<key>.mov); "clip": a
    clip rendered already (the subscribe animation alone, alone_job), its frame "in" at a.
      * the cityscape (R232), its picture, while the stage draws it;
      * the roadmap card from its slide-in through its growth (one animation: it can't be split) to where the nest's
        own Part 1 card starts (SU01, inside the approved sequence: R195); then the hand-over, the grown card with the
        stage's copy of that card, only until the nest's card is opaque: its scrim fades in from nothing over
        HANDOVER_SCRIM of its inS, so without it the recording shows through for those frames (the copy was up 1.2 s
        before, to the card's settled frame); the recap card over its span;
      * the avatar: the registered still (R245, R252) and png, its picture with linear Scale and Center keys for the
        moves between full frame and the left third, and the two moves into and out of the oval as short renders
        (the soft window changes shape there, which no Premiere mask does: R232's look); else (a HeyGen render, or
        png False) one render of him alone per clip, his oval in it (R237's carried stay too);
      * the series card (R243), its own composition (series_render) over its span;
      * the opening's asides (R294, R318) behind him on the cards track, and any drawn on him (R332's label: "over_avatar")
        above him, on the series card's track;
      * the subscribe animation (R243), its render alone, on its frames.
    The box's stays are the final's own (pipeline.edit.ppro.final_quick): with the picture, from the zoom-down's end
    and until the outro's growth starts."""
    fps, i, o = sp["fps"], sp["intro"], sp["outro"]
    fr = lambda t: first_frame(t, fps)
    n_i, n_o = i["durationInFrames"], o["durationInFrames"]
    still = bool(sp.get("avatar_still")) and png
    out = []

    def lay(key, kind, track, a, b, src, what, **x):
        if not 0 <= a < b <= (n_i if kind == "intro" else n_o):
            raise SystemExit(f"the stage's {key} layer would run {a} to {b}, outside its clip")
        out.append({"key": key, "kind": kind, "track": track, "a": a, "b": b, "src": src, "what": what, **x})

    lay("intro_city", "intro", "city", 0, min(n_i, fr(i["backdrop"]["until"])), "png", "the cityscape",
        file=i["backdrop"]["src"])
    ch, c = i["chapter"], i["card"]
    c1 = round(ch["t0"] * fps)                          # where the stage's copy starts (its Sequence): the nest's own
    lay("intro_card", "intro", "cards", fr(c["t0"]), c1, "render", "the roadmap card and its growth")
    lay("intro_handover", "intro", "cards", c1, min(c1 + fr(handover_scrim_s()), round(ch["until"] * fps)), "render",
        "the Part 1 hand-over (the stage's copy until the nest's own card is opaque)")
    av = i["avatar"]
    no_in, no_out = ((sp.get("no_oval") or {}).get(k) for k in ("intro", "outro"))
    if still and no_in:                                 # R565 (loop build 5d): no oval; the picture to the fade, the
        ex = av.get("exit")                             # fade out (FADE_S) a render of him alone
        if not ex or any(m["to"] == "box" for m in av["moves"]):
            raise SystemExit("the intro has no oval (R565) but its avatar has no exit fade, or a zoom into the box")
        x0, x1 = fr(ex["at"]), fr(ex["at"] + ex["dur"])
        if any(m["at"] + m["dur"] > ex["at"] for m in av["moves"]):
            raise SystemExit("the intro's avatar moves after its fade out starts")
        lay("intro_avatar", "intro", "avatar", 0, x0, "png", "the avatar (full frame, then the left third)",
            file=sp["avatar_still"], keys=pose_keys(i, 0, x0))
        lay("intro_fade", "intro", "avatar", x0, x1, "render", "the avatar fading out (no oval, R565)")
    elif still:
        if av.get("exit"):
            raise SystemExit("the intro's avatar has an exit: a render's (R237), not the still's")
        z = next(m for m in av["moves"] if m["to"] == "box")
        z0, z1 = fr(z["at"]), fr(z["at"] + z["dur"])
        if any(m["at"] > z["at"] for m in av["moves"]):
            raise SystemExit("the intro's avatar moves after its zoom-down into the oval")
        lay("intro_avatar", "intro", "avatar", 0, z0, "png", "the avatar (full frame, then the left third)",
            file=sp["avatar_still"], keys=pose_keys(i, 0, z0))
        lay("intro_zoom", "intro", "avatar", z0, z1, "render", "the zoom-down into the oval")
    else:
        lay("intro_avatar", "intro", "avatar", 0, n_i, "render", "the avatar")
    if sp.get("series_render"):
        s = sp["series_render"]["layer"]
        lay("intro_series", "intro", "series", fr(s["t0"]), min(n_i, fr(s["t1"])), "render", "the series card")
    beside = [a for a in i.get("asides") or [] if not a.get("over_avatar")]
    if beside:                                          # R294: before the roadmap card on the same track
        lay("intro_asides", "intro", "cards", fr(min(a["t0"] for a in beside)),
            min(n_i, fr(max(a["t1"] for a in beside)) + 1), "render", "the opening's pop-ups (R294)")
    over = [a for a in i.get("asides") or [] if a.get("over_avatar")]
    if over:                                            # R332: on his shirt, so above him (the series card has gone)
        lay("intro_label", "intro", "series", fr(min(a["t0"] for a in over)),
            min(n_i, fr(max(a["t1"] for a in over)) + 1), "render", "the avatar label (R332)")
    av = o["avatar"]
    in0, in1 = fr(o.get("fadeInAt") or 0.0), fr((o.get("fadeInAt") or 0.0) + (o.get("fadeInS") or 0.0))
    if no_out and not (o.get("fadeInS") and av["start"] == "left"):
        raise SystemExit("the outro has no oval (R565) but its stage doesn't fade in with him in the left third")
    if still and no_out:                                # R565 (loop build 5d): no oval to grow out of; the stage
        lay("outro_in", "outro", "avatar", in0, in1, "render", "the avatar fading in (no oval, R565)")   # fades in
        lay("outro_avatar", "outro", "avatar", in1, n_o, "png", "the avatar (the left third, then full frame)",
            file=sp["avatar_still"], keys=pose_keys(o, in1, n_o))
    elif still:
        g = min(av["moves"], key=lambda m: m["at"])
        if av["start"] != "box" or g["to"] == "box":
            raise SystemExit("the outro doesn't open on the oval growing out of it (R235)")
        g0, g1 = fr(g["at"]), fr(g["at"] + g["dur"])
        lay("outro_grow", "outro", "avatar", g0, g1, "render", "the oval growing into the left third")
        lay("outro_avatar", "outro", "avatar", g1, n_o, "png", "the avatar (the left third, then full frame)",
            file=sp["avatar_still"], keys=pose_keys(o, g1, n_o))
    else:
        lay("outro_avatar", "outro", "avatar", 0, n_o, "render", "the avatar")
    if no_out:                                          # R565: the cityscape fades in with him (a render), then held
        lay("outro_city_in", "outro", "city", in0, in1, "render", "the cityscape fading in (no oval, R565)")
    lay("outro_city", "outro", "city", in1 if no_out else fr(o["backdrop"].get("from", 0.0)), n_o, "png",
        "the cityscape", file=o["backdrop"]["src"])
    oc = o["card"]
    lay("outro_card", "outro", "cards", fr(oc["t0"]), min(n_o, fr(oc["t1"])), "render", "the recap card")
    over_o = [a for a in o.get("asides") or [] if a.get("over_avatar")]
    if over_o:                                          # R363: the label again, on him, above him (no series card)
        lay("outro_label", "outro", "series", fr(min(a["t0"] for a in over_o)),
            min(n_o, fr(max(a["t1"] for a in over_o)) + 1), "render", "the avatar label again (R363)")
    s = (sp.get("cta") or {}).get("subscribe") or {}
    if "layer" in s:                                    # its frames on the alone clip (subscribe_alone_check's)
        L = s["layer"]
        d = round((ALONE_PRE_S - L["t0"]) * fps)        # alone_job's shift: its frame j is the outro's frame j - d
        k0, k1 = math.floor(L["t0"] * fps + d + 1e-6), math.floor(L["t1"] * fps + d + 1e-6) + 1
        lay("subscribe", "outro", "subscribe", k0 - d, k1 - d, "clip", "the subscribe animation",
            file="subscribe_alone.mov", **{"in": k0})
    return out


def layer_props(sp, l):
    """A layer's Remotion job: (composition id, props): the stage clip's props with only the layer's piece in
    (AvatarStage), or the series card's own composition."""
    if l["key"] == "intro_series":
        r = sp["series_render"]
        return r["id"], {"durationInFrames": l["b"], "fps": sp["fps"], "width": sp["intro"]["width"],
                         "height": sp["intro"]["height"], "layer": r["layer"]}
    clip = sp[l["kind"]]
    base = {k: v for k, v in clip.items() if k in ("durationInFrames", "fps", "width", "height", "design",
                                                   "checkerUntil", "fadeInS", "fadeInAt")}
    if l["key"] == "outro_city_in":                     # R565 (loop build 5d): the cityscape alone, fading in
        return "AvatarStage", {**base, "avatar": None, "backdrop": clip["backdrop"]}
    if l["key"] == "intro_asides":                      # R294: the pop-ups alone
        return "AvatarStage", {**base, "avatar": None, "asides": [a for a in clip["asides"] if not a.get("over_avatar")]}
    if l["key"] in ("intro_label", "outro_label"):      # R332, R363: what's drawn on him, alone
        return "AvatarStage", {**base, "avatar": None, "asides": [a for a in clip["asides"] if a.get("over_avatar")]}
    if l["track"] == "avatar":
        return "AvatarStage", {**base, "avatar": {**clip["avatar"], **({"src": sp["avatar_still"]}
                                                                       if sp.get("avatar_still") else {})}}
    if l["track"] == "cards":                           # (avatar None: defaultProps would draw STAGE_SAMPLE's)
        return "AvatarStage", {**base, "avatar": None, "card": clip["card"],
                               **({"chapter": clip["chapter"]} if "chapter" in clip else {})}
    raise SystemExit(f"no render for the {l['key']} layer")


def layer_state(layers, sp, kind, k):
    """quick_state as the final's layers have it at frame k of the stage clip kind (layers_quick): on the avatar's
    picture, from its keys (settled where they rest on full frame or the left third, moving between); elsewhere (a
    render of the plan's own drawing, or the box) the plan's."""
    fps = sp["fps"]
    pic = next((l for l in layers if l["kind"] == kind and l["track"] == "avatar" and l["src"] == "png"
                and l["a"] <= k < l["b"]), None)
    if pic is None:
        return quick_state(sp[kind]["avatar"], k / fps)
    clip = sp[kind]
    poses = {x: quick_pose(clip["avatar"]["quick"], x, clip["width"], clip["height"])["avatar"] for x in LAYER_PLACES}
    at = lambda f: next((x for x, m in poses.items() if all(abs(u - v) < 1e-6 for u, v in zip(keyed_affine(
        pic["keys"], f), m))), None)
    here = at(k)
    if here:
        return here, here, 1.0
    ks = [f for f, *_ in pic["keys"]]
    prev = max((f for f in ks if f < k and at(f)), default=None)
    nxt = min((f for f in ks if f > k and at(f)), default=None)
    if prev is None or nxt is None:
        raise SystemExit(f"the {pic['key']} layer's keys rest on no pose around frame {k}")
    s0, s1, sk = keyed_affine(pic["keys"], prev)[0], keyed_affine(pic["keys"], nxt)[0], keyed_affine(pic["keys"], k)[0]
    return at(prev), at(nxt), (sk - s0) / (s1 - s0) if s1 != s0 else 0.0


def layers_agree(layers, sp):
    """The final's layers against the stage plan, frame by frame (the checks that read the plan, check_c7_quick's,
    then describe the layers): the avatar's picture where the plan has it, within half a pixel at the frame's corners;
    each render's frames the plan's; nothing of the plan's stage drawn by no layer. Findings."""
    out = []
    for l in layers:
        clip = sp[l["kind"]]
        if l["src"] == "png" and l.get("keys"):
            def err(k):
                got, want = keyed_affine(l["keys"], k), avatar_affine(clip, k / sp["fps"])
                return max(abs(got[0] - want[0]) * x + abs(got[1 + j] - want[1 + j])
                           for j, x in ((0, clip["width"]), (1, clip["height"])))
            worst = max(range(l["a"], l["b"]), key=err)
            if err(worst) > 0.5:
                out.append({"sequence": l["kind"], "t": round(worst / sp["fps"], 2), "what": f"the {l['key']} layer "
                            f"places the avatar {err(worst):.1f} px from the stage plan at frame {worst}"})
    for kind in ("intro", "outro"):                    # the avatar's track covers the clip but for the box's frames
        n, mine = sp[kind]["durationInFrames"], sorted((l["a"], l["b"]) for l in layers
                                                       if l["kind"] == kind and l["track"] == "avatar")
        for (a0, b0), (a1, b1) in zip(mine, mine[1:]):
            if b0 != a1:
                out.append({"sequence": kind, "t": round(b0 / sp["fps"], 2), "what": f"the avatar's layers leave "
                            f"frames {b0} to {a1} to nothing or draw them twice"})
        rest = [k for k in range(n) if not any(a <= k < b for a, b in mine)
                and avatar_drawn(sp[kind], k / sp["fps"])]      # (R565: before the fade in, after the exit)
        moving = [k for k in rest if quick_state(sp[kind]["avatar"], k / sp["fps"])[:2] != ("box", "box")]
        if moving:
            out.append({"sequence": kind, "t": round(moving[0] / sp["fps"], 2), "what": f"the plan's avatar is out of "
                        f"the oval at frame {moving[0]}, where no avatar layer draws him (the box only holds the oval)"})
    return out


def render_jobs(sp, out, only=None, stills_only=False, layered=False, png=True):
    """render's jobs, a long clip split in parts: (the jobs as stage.mjs gets them, {clip key: its parts}). layered
    (the final's layers, layers_quick): the four stage clips' stills alone (the checks, and tools/remotion_ctas.py,
    read the stage as a whole there), and a clip per rendered layer."""
    jobs = []

    def job(key, props, a, b, stills):
        clip = None if stills_only or layered else {"a": a, "b": b, "out": str(out / "clips" / f"{key}.mov")}
        jobs.append({"key": key, "props": props, "clip": clip,
                     "stills": [{"frame": f, "out": str(out / "stills" / f"{key}_{f:05d}.png")} for f in stills]})

    def picks(a, b, extra=()):
        n = max(2, CHECK_STILLS)
        return sorted({*(round(a + (b - a) * i / (n - 1)) for i in range(n)), *(f for f in extra if a <= f <= b)})

    fps, T = sp["fps"], sp["times"]
    f = lambda s: round(s * fps)
    i_end = sp["intro"]["durationInFrames"] - 1
    cf = sp.get("check_frames") or {}                 # the quick design names its own (mid-move, settled, ...)
    job("intro_common", sp["intro"], 0, sp["intro_split"] - 1,
        picks(0, sp["intro_split"] - 1, cf.get("intro") or [f(T["intro_move"]) + 9, f(T["intro_move"]) + 25,
                                                            f(T["intro_expand"]) + 30, f(T["intro_expand"]) + 75,
                                                            sp["nest_at"] + 50]))   # +9: mid-move
    for k, p in sp["intro_tails"].items():
        job(f"intro_{k}", p, sp["intro_split"], i_end, picks(sp["intro_split"], i_end, cf.get("intro", ())))
    if "outro" not in sp:
        o_end = None
    else:
        o_end = sp["outro"]["durationInFrames"] - 1
    if o_end is not None:
        job("outro_common", sp["outro"], 0, sp["outro_split"] - 1,
            picks(0, sp["outro_split"] - 1, cf.get("outro") or [f(T["outro_card"]) + 25, f(T["outro_subscribe"]) + 20]))
        grow = [f(T["outro_grow"]) + 9, f(T["outro_grow"]) + 25] if "outro_grow" in T else []   # mid-growth, after
        for k, p in sp["outro_tails"].items():
            job(f"outro_{k}", p, sp["outro_split"], o_end,
                picks(sp["outro_split"], o_end, cf.get("outro") or [f(T["outro_subscribe"]) + 20,
                                                                    f(T["outro_url"]) + 90, *grow]))
        # (layered, a still avatar's ovals from its picture, as its layers and moves: layer_props)
        pic = lambda c: ({**c, "avatar": {**c["avatar"], "src": sp["avatar_still"]}}
                         if layered and sp.get("avatar_still") else c)
        if sp.get("outro_still") or meets_stage(sp)["outro"]:   # R235: the oval's still, the outro clip's own
            jobs.append({"key": "outro_oval_still", "props": pic(sp["outro"]), "clip": None,   # first frame
                         "stills": [{"frame": 0, "out": str(out / "clips" / "outro_oval_still.png")}]})
        if meets_stage(sp)["intro"]:                  # the intro clip's last frame, for the box after it
            jobs.append({"key": "intro_oval_still", "props": pic(sp["intro"]), "clip": None,
                         "stills": [{"frame": sp["intro"]["durationInFrames"] - 1,
                                     "out": str(out / "clips" / "intro_oval_still.png")}]})
        al = alone_job(sp, out)
        if al:
            jobs.append(al)
    if layered and not stills_only:                   # each rendered layer of the final, its own frames only
        for l in layers_quick(sp, png):
            if l["src"] == "render":
                cid, props = layer_props(sp, l)
                jobs.append({"key": l["key"], "id": cid, "props": props, "stills": [],
                             "clip": {"a": l["a"], "b": l["b"] - 1, "out": str(out / "clips" / f"{l['key']}.mov")}})
    if only:
        jobs = [j for j in jobs if j["key"] in only]
    # A long clip renders in parts of CHUNK_FRAMES, each its own renderMedia call with fresh browser tabs, joined
    # after: round 5's 1,470-frame stage clips stopped twice on a tab's font load that never settled (GOTCHAS), the
    # 205-frame tails never did. A part that fails is tried again once.
    parts, split = {}, []
    for j in jobs:
        c = j["clip"]
        if not c or c["b"] - c["a"] + 1 <= CHUNK_FRAMES:
            split.append(j)
            continue
        d = out / "clips" / "_parts"
        cuts = list(range(c["a"], c["b"] + 1, CHUNK_FRAMES))
        parts[j["key"]] = []
        for i, a in enumerate(cuts):
            p = {"key": f"{j['key']}#{i}", "props": j["props"], "stills": j["stills"] if i == 0 else [],
                 "clip": {"a": a, "b": min(c["b"], a + CHUNK_FRAMES - 1), "out": str(d / f"{j['key']}_{i:02d}.mov")},
                 **({"id": j["id"]} if "id" in j else {})}       # (a part renders its job's composition)
            parts[j["key"]].append(p)
            split.append(p)
    return split, parts


def render(sp, pub, out, only=None, stills_only=False, layered=False, png=True):
    """The clips: each one's common part and its variants' tails, ProRes 4444 with alpha, and check stills; layered,
    the final's layers instead of the clips (render_jobs). The jobs go to out/stage_jobs.json
    (out/stage_jobs_only.json for a run of some of them, so the whole list stays: Remotion previews and checks read
    it, tools/remotion_ctas.py)."""
    split, parts = render_jobs(sp, out, only, stills_only, layered, png)
    env = dict(os.environ)
    if Path(SCRATCH.anchor).exists():                 # the renders' temp copies go to the scratch drive (G:)
        SCRATCH.mkdir(parents=True, exist_ok=True)
        env.update(TEMP=str(SCRATCH), TMP=str(SCRATCH))

    def run(js, tag):
        jp = out / f"stage_jobs{tag}.json"
        jp.write_text(json.dumps({"jobs": js}, indent=1), encoding="utf-8")
        r = subprocess.run(["node", "scripts/stage.mjs", str(jp), str(pub)], cwd=REMOTION, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=env)
        got = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
        return got, ([{"key": "node", "error": r.stderr[-2000:]}] if r.returncode else [])

    res, err = run(split, "_only" if only else "")
    done = {x["key"] for x in res if x.get("ok")}
    again = [j for j in split if j["key"] not in done]   # failed, or no answer at all (node stopped mid-run)
    if again:                                         # once more, in fresh tabs
        res2, err2 = run(again, "_retry")
        err += err2
        res = [x for x in res if x.get("ok")] + res2
        got = {x["key"] for x in res}
        res += [{"key": j["key"], "ok": False, "error": "no result from the renderer"} for j in again
                if j["key"] not in got]
    for key, ps in parts.items():                     # join a clip's parts once every part is there
        if all(any(x["key"] == p["key"] and x.get("ok") for x in res) for p in ps):
            lst = out / "clips" / "_parts" / f"{key}.txt"
            lst.write_text("".join(f"file '{Path(p['clip']['out']).as_posix()}'\n" for p in ps), encoding="utf-8")
            dst = out / "clips" / f"{key}.mov"
            j = subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                                "-c", "copy", str(dst)], capture_output=True, text=True)
            if j.returncode:
                res.append({"key": key, "ok": False, "error": f"joining the parts: {j.stderr[-500:]}"})
                continue
            want = ps[-1]["clip"]["b"] - ps[0]["clip"]["a"] + 1
            n = final.video_frames(dst, ps[0]["props"]["fps"])
            res.append({"key": key, "ok": n == want, **({} if n == want else {"error": f"joined {n} frames, not {want}"})})
            if n == want:                             # the parts' disk back (ProRes 4444 with B1: about 2 MB a frame)
                for p in ps:
                    Path(p["clip"]["out"]).unlink(missing_ok=True)
                lst.unlink(missing_ok=True)
    return res, [x for x in res if not x.get("ok")] + err


ALONE_PRE_S = 1.0                # the subscribe animation alone starts this long before its t0 (and runs this long
                                 # past its t1), so a stray pixel outside its span shows (subscribe_alone_check)


def alone_job(sp, out):
    """R243: the stage's subscribe animation rendered alone (its own composition, transparent ProRes), its clock
    shifted so its t0 falls ALONE_PRE_S in: where it draws (check_c7_quick's box for the captions), its text's alpha
    for the checks, and that it draws nothing before t0 or after t1. None for R232's original clip."""
    s = (sp.get("cta") or {}).get("subscribe") or {}
    if "layer" not in s:
        return None
    L, fps, o = s["layer"], sp["fps"], sp["outro"]
    d = round((ALONE_PRE_S - L["t0"]) * fps) / fps           # whole frames, so its frames sit on the stage's (Fable)
    layer = {**L, **{k: L[k] + d for k in ("t0", "bell", "thumb", "t1")}}
    n = round((layer["t1"] + ALONE_PRE_S) * fps)
    return {"key": "subscribe_alone", "id": s["composition"], "stills": [],
            "props": {"durationInFrames": n, "fps": fps, "width": o["width"], "height": o["height"], "layer": layer},
            "clip": {"a": 0, "b": n - 1, "out": str(out / "clips" / "subscribe_alone.mov")}}


def alone_path(sp, out):
    """The subscribe animation alone (alone_job's clip) and the stage time of its first frame, or None. out: the
    folder holding clips/ (a stage review or a final), or the clips folder itself."""
    s = (sp.get("cta") or {}).get("subscribe") or {}
    p = Path(out) / "clips" / "subscribe_alone.mov"
    if not p.exists() and (Path(out) / "subscribe_alone.mov").exists():
        p = Path(out) / "subscribe_alone.mov"
    if "layer" not in s or not p.exists():
        return None
    return p, -round((ALONE_PRE_S - s["layer"]["t0"]) * sp["fps"]) / sp["fps"]     # (alone_job's shift)


def subscribe_alone_check(sp, out):
    """R243: the subscribe animation draws nothing before its t0 or after its t1 (the stage carries it through the
    whole outro, so a stray pixel there would sit over the avatar). Findings."""
    from pipeline.edit import checks
    got = alone_path(sp, out)
    if not got:
        return []
    path, at = got
    L, found, fps = sp["cta"]["subscribe"]["layer"], [], sp["fps"]
    k0 = math.floor((L["t0"] - at) * fps + 1e-6)       # the alone clip's frame t0 falls in (drawn from t0 on)
    k1 = math.floor((L["t1"] - at) * fps + 1e-6) + 1   # its first frame after t1
    for a, b, what in ((0.0, (k0 + 0.5) / fps, "before"),          # through frame k0, the edge frames included
                       ((k1 - 0.5) / fps, media_s(path) - 0.01, "after")):    # (Fable, final_r4)
        m, q = alpha_union(path, a, b, rate=sp["fps"])
        if m.any():
            found.append(checks.finding("stray", "R243", at + a, f"the subscribe animation draws {what} its span "
                                        f"(at {mask_box(m, q)})"))
    return found


def in_outro_picture(f, sp, pad=2):
    """A contrast finding on a word wholly inside the recap card's picture (quick.outro_picture, R539: the take's
    finished chart cropped from its last frame): the word is Tableau's own (its grey axis labels, 5.3 to 5.7:1), not
    the stage's text, which is what G6's 7:1 is for. v04b's 04-B r3 final, 2026-11-09: 72 of its 73 contrast
    findings. Exempted as the avatar's shirt logo is: listed apart in checks.json, never dropped."""
    pic = (((sp.get("outro") or {}).get("card") or {}).get("picture") or {}).get("box")
    b = f.get("box")
    if not pic or not b or f.get("check") != "contrast" or not f.get("still", "").startswith("outro"):
        return False
    x0, y0, x1, y1 = pic["x"] - pad, pic["y"] - pad, pic["x"] + pic["w"] + pad, pic["y"] + pic["h"] + pad
    return x0 <= b[0] and y0 <= b[1] and b[2] <= x1 and b[3] <= y1


def outside_outro_picture(words, stem, sp, pad=2):
    """The OCR words of a still but those wholly inside the recap card's picture (R539): R187's alignment is for the
    stage's own text; Tableau's labels in the take's picture neither align with the card's rows nor are the stage's to
    align (v04c's 04-C r3 final, 2026-11-09: 18 of its 24 alignment findings, some pairing the card's title with the
    picture's axis numbers). words: (text, x, y, w, h)."""
    pic = (((sp.get("outro") or {}).get("card") or {}).get("picture") or {}).get("box")
    if not pic or not stem.startswith("outro") or not words:
        return words
    x0, y0, x1, y1 = pic["x"] - pad, pic["y"] - pad, pic["x"] + pic["w"] + pad, pic["y"] + pic["h"] + pad
    return [w for w in words if not (x0 <= w[1] and y0 <= w[2] and w[1] + w[3] <= x1 and w[2] + w[4] <= y1)]


def check_stills(out):
    """The rulebook's measured checks (G6 and G7: R179's 7:1 and nothing see-through behind text; R187's alignment) on
    every stage still: each still is its own alpha, and its composite is the still over mid grey (the checkerboard,
    where the clip draws it, is part of the still). One OCR pass for all of them. Findings in out/checks.json."""
    from PIL import Image
    from pipeline.edit import checks
    pairs = []
    for p in sorted((out / "stills").glob("*.png")):
        im = Image.open(p).convert("RGBA")
        flat = Image.new("RGBA", im.size, (128, 128, 128, 255))
        flat.alpha_composite(im)
        comp = out / "stills_flat" / p.name
        comp.parent.mkdir(exist_ok=True)
        flat.convert("RGB").save(comp)
        pairs.append((p, comp))
    ocr = checks.ocr_many([c for _, c in pairs])
    sp = json.loads((out / "stage_plan.json").read_text(encoding="utf-8"))
    exit_f = round(sp["times"].get("intro_exit", 1e9) * sp["fps"])    # the quick design has no exit
    found, skipped = [], []
    for p, comp in pairs:
        words, label = ocr.get(str(comp), []), f"{p.stem}: "
        t = int(p.stem.split("_")[-1]) / sp["fps"]
        if any(a - 1e-6 <= t <= b for a, b in (sp.get("transients") or {}).get(p.stem.split("_")[0], [])):
            skipped.append(p.name)                     # mid-move or mid-fade by design: the visual review sees it
            continue
        alone = (p.stem.startswith("intro_") and not p.stem.startswith("intro_common")
                 and int(p.stem.split("_")[-1]) >= exit_f)   # the avatar alone, dissolving by design (exit C)
        for f in (checks.text_contrast(comp, p, label=label, words=words)
                  + ([] if alone else checks.see_through(p, label=label))
                  + checks.alignment(comp, p, label=label, words=outside_outro_picture(words, p.stem, sp))):
            found.append({**f, "still": p.name})
    # a word OCR finds inside the avatar's own picture is the avatar's (the GiddyUp Data logo on his shirt, which OCR
    # reads on the Avatar V and IV renders as "09" or "Ut?"): G6 exempts the logo, and nothing of the stage is there
    # (Fable, final_r5). The avatar's alpha through its pose, as rim_scores reads it.
    pub = out.parent / "stage_public"
    if sp.get("design") == "quick" and pub.exists():
        mine = []
        for f in found:
            b, still = f.get("box"), f.get("still", "")
            kind = still.split("_")[0]
            if not b or kind not in ("intro", "outro"):
                continue
            a, _ = avatar_alpha(sp, kind, int(still.rsplit(".", 1)[0].split("_")[-1]) / sp["fps"], pub)
            if a is not None and a[b[1]:b[3], b[0]:b[2]].min() >= 245:     # the word's box wholly on him
                mine.append(f)
        found = [f for f in found if f not in mine]
        avatar_words = [{**f, "exempt": "the avatar's own picture (his shirt's logo): G6 exempts the logo"} for f in mine]
    else:
        avatar_words = []
    found += url_contrast(out) + oval_alone(out, sp) + subscribe_alone_check(sp, out)
    # G6 exempts the subscribe animation's "Thanks for Watching!" (R235): its words' findings are listed apart
    sub = (sp.get("cta") or {}).get("subscribe") or {}
    tb = ctas.TEXT_BOX

    def thanks(f):
        if "layer" not in sub or not f.get("still", "").startswith("outro") or not f.get("box"):
            return False
        t, b = int(f["still"].rsplit(".", 1)[0].split("_")[-1]) / sp["fps"], f["box"]
        return (sub["layer"]["t0"] <= t <= sub["layer"]["t1"] and b[0] < tb[2] and tb[0] < b[2] and b[1] < tb[3]
                and tb[1] < b[3])
    exempt = [{**f, "exempt": "R235: \"Thanks for Watching!\" keeps its own colours (G6)"} for f in found
              if thanks(f)] + avatar_words
    found = [f for f in found if not thanks(f)]
    exempt += [{**f, "exempt": "the take's own picture in the recap card (R539): Tableau's text, judged in the body; "
                               "G6 is the stage's own text"} for f in found if in_outro_picture(f, sp)]
    found = [f for f in found if not in_outro_picture(f, sp)]
    (out / "checks.json").write_text(json.dumps({"stills": len(pairs), "findings": found, "exempt": exempt,
                                                 "skipped_transient": skipped}, indent=1), encoding="utf-8")
    return len(pairs), found


RIM_DARK_LV = 20                 # a rim pixel this many levels darker than both sides of the edge is a dark outline


def avatar_alpha(sp, kind, t, pub):
    """The avatar's alpha on the stage at clip time t (the clip "intro" or "outro"), carried through its pose from the
    render's own frame (the source frame Remotion shows: trimBefore is whole frames; Fable, r5), and the pose; (None,
    pose) while it moves or fades out (no settled pose)."""
    import cv2
    import numpy as np
    from pipeline.edit import alpha
    fps, W, H = sp["fps"], sp["intro"]["width"], sp["intro"]["height"]
    av = sp[kind]["avatar"]
    frm, to, _ = quick_state(av, t)
    if frm != to or (av.get("exit") and t >= av["exit"]["at"]):
        return None, None
    k, tx, ty = quick_pose(av["quick"], frm, W, H)["avatar"]
    a = alpha.rgba(pub / av["src"], (round(t * fps) + round(av["trimBeforeS"] * fps)) / fps + 1e-3)[..., 3]
    return cv2.warpAffine(a, np.float32([[k, 0, tx], [0, k, ty]]), (W, H), flags=cv2.INTER_LINEAR, borderValue=0), frm


def rim_scores(out, pub):
    """The avatar's edge on the stage's own stills (R207, R244): in each still where the avatar is settled (full frame,
    the left third, the oval), the band where its alpha is partial, carried through the pose from the render's own
    alpha at that moment, and in it the pixels darker by RIM_DARK_LV than both the subject just inside and the stage
    just outside (each carried in from its side): a dark outline that neither side explains (a web-app render's edge
    colour left premultiplied makes one, GOTCHAS). Returns [{still, pose, rim_px, dark_px}], for one round against
    another."""
    import numpy as np
    from PIL import Image
    from pipeline.edit import alpha
    sp = json.loads((out / "stage_plan.json").read_text(encoding="utf-8"))
    fps, W, H = sp["fps"], sp["intro"]["width"], sp["intro"]["height"]
    w = np.array([0.2126, 0.7152, 0.0722], np.float32)
    res = []
    for p in sorted((out / "stills").glob("*.png")):
        kind = p.stem.split("_")[0]
        if kind not in ("intro", "outro"):
            continue
        av, t = sp[kind]["avatar"], int(p.stem.split("_")[-1]) / fps
        a, frm = avatar_alpha(sp, kind, t, pub)
        if a is None:
            continue                                    # mid-move or fading: not a settled pose
        comp = np.asarray(Image.open(p).convert("RGB"), np.float32) @ w
        part = (a > 25) & (a < 230)
        if frm == "box":                                # inside the oval only (its feathered edge isn't the avatar's)
            b = av["quick"]["box"]
            yy, xx = np.mgrid[0:H, 0:W]
            part &= ((xx - b["cx"]) / (b["w"] / 2 - 6)) ** 2 + ((yy - b["cy"]) / (b["h"] / 2 - 6)) ** 2 < 1
        if not part.any():
            continue
        ys, xs = np.nonzero(part)
        y0, y1, x0, x1 = max(0, ys.min() - 12), ys.max() + 13, max(0, xs.min() - 12), xs.max() + 13
        L, A_ = comp[y0:y1, x0:x1], a[y0:y1, x0:x1]
        inside = alpha._extend(L[..., None], A_ >= 245, 10)[..., 0]
        outside = alpha._extend(L[..., None], A_ <= 5, 10)[..., 0]
        pt = part[y0:y1, x0:x1]
        dark = pt & (L < np.minimum(inside, outside) - RIM_DARK_LV)
        res.append({"still": p.name, "pose": frm, "rim_px": int(pt.sum()), "dark_px": int(dark.sum())})
    return res


def oval_alone(out, sp):
    """The quick design's stills where the stage draws the oval and nothing else (the intro once its Part 1 card has
    gone, the outro before its oval grows): every pixel outside the oval's box (plus the feather) is fully
    transparent, so the main body shows untouched around it (a checkerboard left in by the composition's default props
    was the case that prompted this, round 6)."""
    import numpy as np
    from PIL import Image
    from pipeline.edit import checks
    if sp.get("design") != "quick":
        return []
    fps, found = sp["fps"], []
    spans = {"intro": (sp["intro"]["chapter"]["until"] + 0.05, sp["intro"]["durationInFrames"] / fps),
             "outro": (0.0, sp["times"]["outro_grow"])}
    for p in sorted((out / "stills").glob("*.png")):
        kind, t = p.stem.split("_")[0], int(p.stem.split("_")[-1]) / fps
        a, b = spans[kind]
        if not a <= t < b:
            continue
        bx = sp[kind]["avatar"]["quick"]["box"]
        al = np.asarray(Image.open(p).convert("RGBA"))[..., 3].copy()
        x0, y0 = int(bx["cx"] - bx["w"] / 2 - 4), int(bx["cy"] - bx["h"] / 2 - 4)
        al[max(0, y0):y0 + int(bx["h"]) + 9, max(0, x0):x0 + int(bx["w"]) + 9] = 0
        if al.max() > 0:
            ys, xs = np.nonzero(al)
            found.append(checks.finding("stray", "R232", t, f"{p.stem}: {len(xs)} px drawn outside the oval while it is "
                                        f"alone (around x {int(np.median(xs))}, y {int(np.median(ys))})", still=p.name))
    return found


def url_contrast(out):
    """G6 for what OCR can't read: url.mov's handwriting, measured by its pixels, in each outro still where the
    writing is complete and not yet fading. On the cream panel (round 4): the strokes (pixels in the url box clearly
    darker than the panel), their median against the panel (the visual review measured 4.4:1 before the write-on was
    darkened). With no panel (R212, R228: the strokes cream over B1): in each eighth of the box across, the strokes
    (pixels within 24 of cream) against the median of everything else there, the worst eighth reported, since B1's
    lights sit behind the right end."""
    import numpy as np
    from PIL import Image
    from pipeline.edit import checks
    sp = json.loads((out / "stage_plan.json").read_text(encoding="utf-8"))
    if "outro" not in sp or sp.get("design") == "quick":   # quick: the url is David's footage in Premiere, exempt (G6)
        return []
    fps, Y = sp["fps"], np.array([0.2126, 0.7152, 0.0722], np.float32)
    cream = np.array(CREAM, np.float32)
    found = []
    for p in sorted((out / "stills").glob("outro_*.png")):
        key, t = p.stem.split("_")[1], int(p.stem.split("_")[-1]) / fps
        u = (sp["outro_tails"].get(key) or sp["outro"])["url"]
        if not u["t0"] + 3.0 <= t <= u["t1"] - u["fadeOutS"] - 0.1:      # written out, not yet fading
            continue
        x, y, w, h = (u["box"][k] for k in ("x", "y", "w", "h"))
        px = np.asarray(Image.open(p).convert("RGB"), np.float32)[y:y + h, x:x + w]
        if u.get("panel", True):
            flat = px.reshape(-1, 3)
            ink = flat[flat @ Y < 0.8 * float(cream @ Y)]
            if len(ink) < 200:
                continue
            r, what = checks.ratio(ink[np.argsort(ink @ Y)[len(ink) // 2]], cream), "(median) against its panel"
        else:
            near = (np.abs(px - cream) <= 24).all(axis=2)
            rs = []
            for i in range(8):
                a, b = w * i // 8, w * (i + 1) // 8
                ink, ground = px[:, a:b][near[:, a:b]], px[:, a:b][~near[:, a:b]]
                if len(ink) >= 50 and len(ground) >= 50:
                    rs.append(checks.ratio(np.median(ink, axis=0), np.median(ground, axis=0)))
            if not rs:
                continue
            r, what = min(rs), f"(worst eighth of {len(rs)}) against B1 behind it"
        if r < checks.MIN_RATIO:
            found.append(checks.finding("contrast", "R179", t, f"{p.stem}: the url write-on's strokes are {r:.2f}:1 "
                                        f"{what}, under 7:1", ratio=round(r, 2), still=p.name))
    return found


def video_clip(track, ids, files, name, start, path, n, fps, W, H):
    c = pr.clipitem(track, ids, name, start, start + n, 0, n, n, fps, alpha="straight")
    files.el(c, path, frames=n, w=W, h=H)
    return c


def place_sounds(seq, ids, files, events, offset_s, sounds, fps):
    """R158: the stage's sound cues on "Stage sounds" tracks (a new lane where two would overlap), each a mono clip
    (the made-in-code sounds at the approved sequence's level) with final.PREMIERE_MONO_DB, as the voice gets."""
    lanes = []
    for t, kind in sorted(events):
        path = sound_path(kind, sounds)               # R396: or a .wav a steps file names, at its gain (split_cue)
        n = pr.probe_frames(path, fps, whole=True) or 1
        a = round((offset_s + t) * fps)
        lane = next((ln for ln in lanes if ln["end"] <= a), None)
        if lane is None:
            lane = {"end": 0, "tr": seq.track("audio", "Stage sounds" + (f" {len(lanes) + 1}" if lanes else ""))}
            lanes.append(lane)
        base, gain = split_cue(kind)
        audio_clip(lane["tr"], ids, files, kind if base in sounds else cue_kind(Path(base).stem, gain), a, path, fps,
                   final.PREMIERE_MONO_DB + gain)
        lane["end"] = a + n


def review_xml(sp, out, run, logo, gains, voices, clips=None, sounds=None):
    """One short sequence per variant: V1 left empty where the approved sequence goes (aidvStageReview nests it), the
    stage on V2, the voice on A3, the logo outro after the outro. Returns the XML and the jobs' placements."""
    fps, W, H = sp["fps"], sp["intro"]["width"], sp["intro"]["height"]
    root = ET.Element("xmeml", version="4")
    ids, files = pr.Ids(), pr.Files(fps)
    nf = lambda p: final.video_frames(p, fps)
    seqs, places = [], []
    names = {"slide": "slides aside", "corner": "shrinks to a corner", "dissolve": "dissolves",
             "red": "YouTube red", "brand": "brand colours"}
    box = "box" in sp["intro"]["avatar"]                   # round 5's box design
    spot = {"br": "bottom right", "bl": "bottom left", "tr": "top right", "tl": "top left"}
    endings = {"oval": "Outro 1: ends in the oval", "full": "Outro 2: grows back to full frame for the last line"}
    clips = clips or out / "clips"
    common_i, common_o = clips / "intro_common.mov", clips / "outro_common.mov"
    for k, letter in zip(sp["intro_tails"], "ABC"):
        name = (f"Intro {letter}: the avatar {names[k]}" if not box else
                "Intro: full frame, then the oval" + (f" ({letter})" if len(sp["intro_tails"]) > 1 else ""))
        n_c, n_t = nf(common_i), nf(clips / f"intro_{k}.mov")
        nest_n = round(INTRO_NEST_S * fps)
        total = max(n_c + n_t, sp["nest_at"] + nest_n)
        s = pr.Seq(name, f"sequence-intro-{k}", fps, W, H, total)
        v1, v2 = s.track("video", "Approved sequence"), s.track("video", "Avatar stage")
        s.track("video", titles.TRACK)                     # the captions, above the avatar (stage_titles)
        a1, a2, a3 = (s.track("audio", "Approved sequence"), s.track("audio", "Logo outro right"),
                      s.track("audio", "Avatar voice"))
        video_clip(v2, ids, files, "stage intro", 0, common_i, n_c, fps, W, H)
        video_clip(v2, ids, files, f"stage intro {k}", n_c, clips / f"intro_{k}.mov", n_t, fps, W, H)
        audio_clip(a3, ids, files, "avatar voice", 0, voices["opening"], fps, gains["opening"])
        if sounds:
            place_sounds(s, ids, files, sp["intro_sounds"], 0.0, sounds, fps)
        pr.close_tracks(s)
        root.append(s.el)
        T = sp["times"]
        first = ([{"t": 0.0, "name": "Stage check", "comment": "Full frame on your stage background (B1, the white "
                   "neon sign upper left); captions bottom centre."},
                  {"t": T["intro_move"], "name": "Stage check", "comment": "Before \"So\": the frame shrinks in 0.6 s "
                   f"(linear) into the oval at the {spot[sp['intro']['avatar']['box']['spot']]}, the teal fading in "
                   "behind you; the roadmap card slides in on \"So\", each row on its word."}] if box else
                 [{"t": T["intro_move"], "name": "Stage check", "comment": "The avatar moves to the left third as the "
                   "roadmap card slides in (R208); each row lands on its word (R80)."}])
        places.append({"name": name, "kind": "intro", "variant": k, "stage_at": 0, "frames": total,
                       "at_frame": sp["nest_at"],
                       "in_frame": 0, "out_frame": nest_n, "markers": first + [
            {"t": T["intro_expand"], "name": "Stage check", "comment": "\"So, let's get started.\": the card grows to "
             "the full frame and becomes the Part 1 card."},
            {"t": sp["nest_at"] / fps, "name": "Stage check", "comment": "Your approved sequence starts here, under the "
             "stage; the avatar speaks its first sentence (R205)."},
            {"t": T["intro_exit"], "name": "Stage check", "comment": f"The {'oval' if box else 'avatar'} {names[k]} "
             "at the sentence's end, with the Part 1 card's fade."}]})
    for k, num in zip(sp["outro_tails"], "12"):
        name = endings[k] if box else f"Outro {num}: the subscribe card in {names[k]}"
        n_c, n_t = nf(common_o), nf(clips / f"outro_{k}.mov")
        nest_n = round(OUTRO_NEST_S * fps)
        at = nest_n - round(OUTRO_FADE_S * fps)            # the stage fades in over the approved sequence's last 0.8 s
        lg = nf(logo)
        total = at + n_c + n_t + lg
        s = pr.Seq(name, f"sequence-outro-{k}", fps, W, H, total)
        v1, v2 = s.track("video", "Approved sequence and logo"), s.track("video", "Avatar stage")
        s.track("video", titles.TRACK)
        a1, a2, a3 = (s.track("audio", "Approved sequence and logo"), s.track("audio", "Logo outro right"),
                      s.track("audio", "Avatar voice"))
        video_clip(v2, ids, files, "stage outro", at, common_o, n_c, fps, W, H)
        video_clip(v2, ids, files, f"stage outro {k}", at + n_c, clips / f"outro_{k}.mov", n_t, fps, W, H)
        t3 = at + n_c + n_t
        final.media_clip(v1, ids, files, "logo outro", t3, t3 + lg, 0, lg, logo, lg, fps, W, H, True)
        final.media_clip(a1, ids, files, "logo outro", t3, t3 + lg, 0, lg, logo, lg, fps, W, H, False, pan=-1)
        final.media_clip(a2, ids, files, "logo outro right", t3, t3 + lg, 0, lg, logo, lg, fps, W, H, False,
                         channel=2, pan=1)
        audio_clip(a3, ids, files, "avatar voice", at, voices["recap"], fps, gains["recap"])
        if sounds:
            place_sounds(s, ids, files, sp["outro_sounds"], at / fps, sounds, fps)
        pr.close_tracks(s)
        root.append(s.el)
        T, a = sp["times"], at / fps
        places.append({"name": name, "kind": "outro", "variant": k, "stage_at": at, "frames": t3, "at_frame": 0,
                       "in_frame": None,
                       "out_frame": None, "nest_tail": nest_n, "v1_clips": 1,
                       "markers": [
            {"t": a, "name": "Stage check", "comment": "The outro fades in over your approved sequence's last 0.8 s."},
            {"t": a + T["outro_card"], "name": "Stage check", "comment": "\"Let's recap.\": the recap card; each row "
             "ticks on its word."},
            {"t": a + T["outro_subscribe"], "name": "Stage check", "comment": "The subscribe card in "
             f"{names[sp['outro_tails'][k]['subscribe']['look']]}."},
            *([{"t": a + T["outro_grow"], "name": "Stage check", "comment": "Before \"Visit\": the oval grows back to "
                "full frame in 0.6 s, the teal giving way to your stage background."}] if box and k == "full" else []),
            {"t": a + T["outro_url"], "name": "Stage check", "comment": "Your url.mov write-on on \"Visit\"" +
             (", cream, with no panel." if box else ".")},
            {"t": t3 / fps, "name": "Stage check", "comment": "Hard cut to the logo outro."}]})
    ET.indent(root, "\t")
    xml = out / f"{run}_stage_review.xml"
    xml.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + ET.tostring(root, encoding="unicode")
                   + "\n", encoding="utf-8")
    return xml, places


def caption_group(ws, display, at, pl):
    """The planner's cues for these words (pipeline.edit.plan.captions, at seconds on the sequence, pl its limits); a
    last cue of one word (the outro's "virtually.", left alone by the split at a move) is avoided by breaking the last
    two cues' words at the comma nearest their middle."""
    from pipeline.edit.plan import _end_char, captions
    part = captions(ws, display, at, pl)
    if len(part) >= 2 and len(part[-1]["text"].split()) == 1:
        k0 = next(i for i, w in enumerate(ws) if round(at + w["start"], 3) >= part[-2]["start"] - 1e-6)
        tail = ws[k0:]
        commas = [i for i, w in enumerate(tail[:-1])     # (never a thousands comma: plan.is_stop, Fable late M1; "5%," too)
                  if "," in display[w["char"][1]:_end_char(display, w["char"][1])]]
        if commas:
            m = min(commas, key=lambda i: abs(i + 1 - len(tail) / 2)) + 1
            a_, b_ = captions(tail[:m], display, at, pl), captions(tail[m:], display, at, pl)
            a_[-1]["end"] = min(a_[-1]["end"], b_[0]["start"])
            part = part[:-2] + a_ + b_
    return part


def phrase_cues(ws, display, at, lim):
    """Cues for these timed words (as plan.captions makes them: start at a cue's first word, end at the next cue's
    first word, the last lingering linger_s) broken at phrases, as David's own Quick Series captions are: the words
    are cut after every comma, colon, semicolon and sentence end; a phrase longer than a cue (max_chars x max_lines) is
    split into the fewest near-even parts at word boundaries; then phrases join while they fit a cue, never across a
    sentence end once the cue holds min_chars_to_break. Each cue's text wrapped to the spot's width and lines.
    Inside one respelled block (plan.same_block: a name voiced as one, its words all timed as the whole) no phrase
    ends: not at its sentence stop ("B. Dashboard Actions"), and not at a comma, colon or semicolon in it either
    ("Atlanta, ATL"), which this cut alone looks at (plan.captions and sentences.breaks cut at sentence ends only)."""
    from pipeline.edit.plan import _balanced, _end_char, _start_char, _wrap, breakable, nearest_breakable, same_block
    cap = lim["max_chars"] * lim["max_lines"]
    text_of = lambda g: display[_start_char(display, g[0]["char"][0]):_end_char(display, g[-1]["char"][1])].strip()
    # the punctuation after a group's last word, closing quotes and brackets included (",\"" ends a phrase too); never
    # a thousands comma ("600,000": plan.is_stop through _end_char, Fable's late review M1)
    stop = lambda g: display[g[-1]["char"][1]:_end_char(display, g[-1]["char"][1])]
    phrases, cur = [], []
    for i, w in enumerate(ws):
        cur.append(w)
        # no phrase ends inside one respelled block (plan.same_block, FABLE_B's S2): "the sheet, B. Dashboard
        # Actions." cut after "B." ended that cue at the block's start (the name's first part up only before it is
        # said) and opened the next with "Dashboard Actions."; plan.captions and sentences.breaks hold the same
        if any(ch in ",;:.?!" for ch in stop([w])) and not same_block(w, ws[i + 1] if i + 1 < len(ws) else None):
            phrases.append(cur)
            cur = []
    if cur:
        phrases.append(cur)
    parts = []
    for ph in phrases:
        n = math.ceil(len(text_of(ph)) / cap)
        lines = _balanced([w["word"] for w in ph], n) if n > 1 else None
        if not lines:
            parts.append(ph)
            continue
        cuts, k = [], 0
        for line in lines[:-1]:                         # the balanced lines' word counts, mapped back to the words
            k += len(line.split(" "))
            cuts.append(k)
        for i, c in enumerate(cuts):                    # a part never ends on a small word ("...to see the"): it takes
            lo = cuts[i - 1] if i else 0                # the words that complete it ("...to see the courses") where
            hi = cuts[i + 1] if i + 1 < len(cuts) else len(ph)    # they fit a cue, else gives the small word away
            f = c
            while f < hi - 1 and norm(ph[f - 1]["word"]) in SMALL_WORDS and len(text_of(ph[lo:f + 1])) <= cap:
                f += 1
            if norm(ph[f - 1]["word"]) not in SMALL_WORDS:
                cuts[i] = f
                continue
            while c - 1 > lo and norm(ph[c - 1]["word"]) in SMALL_WORDS and len(text_of(ph[c - 1:hi])) <= cap:
                c -= 1
            cuts[i] = c
        cuts = sorted({c if breakable(display, ph, c) else nearest_breakable(display, ph, c) for c in cuts})
        for a_, b_ in zip([0] + cuts, cuts + [len(ph)]):   # (no cut inside a number its thousands comma split)
            if b_ > a_:
                parts.append(ph[a_:b_])
    hard = lim.get("hard", False)                       # R532 layout B's upper left: the card's edge is its width, so
    fits = lambda g: len(text_of(g)) <= cap and (not hard or wrap_fits(text_of(g), lim))   # a cue must wrap inside

    def split_fit(p):                                   # ... a part that doesn't, halved at its most even break (an
        if len(p) < 2 or fits(p):                       # article staying with its noun) until each does
            return [p]
        c = len(_balanced([w["word"] for w in p], 2)[0].split(" "))
        while c > 1 and norm(p[c - 1]["word"]) in ARTICLES:
            c -= 1
        c = c if breakable(display, p, c) else nearest_breakable(display, p, c)
        return split_fit(p[:c]) + split_fit(p[c:])

    if hard:
        parts = [q for p_ in parts for q in split_fit(p_)]
    groups = []
    for p_ in parts:
        g = groups[-1] if groups else None
        if (g and fits(g + p_)
                and not (any(ch in ".?!" for ch in stop(g)) and len(text_of(g)) >= lim["min_chars_to_break"]
                         and not same_block(g[-1], p_[0]))):      # (a stop inside a block is no sentence end, S2)
            groups[-1] = g + p_
        else:
            groups.append(p_)
    out = []
    for i, g in enumerate(groups):
        t1 = at + (groups[i + 1][0]["start"] if i + 1 < len(groups) else g[-1]["end"] + lim["linger_s"])
        out.append({"start": round(at + g[0]["start"], 3), "end": round(t1, 3),
                    "text": wrap_c5(text_of(g), lim["max_chars"], lim["max_lines"], hard)})    # C5
    return out


def stage_titles(place, sp, plan, run_dir, approved_dir, out):
    """R102, R126: a review sequence's caption titles, as the final has them: the avatar's own line, cue by cue (the
    planner's captions of its words, merged as pipeline.edit.ppro.final merges them), and, in an intro, a copy of each
    of the approved sequence's caption titles that starts while the avatar is still on screen: the same .mogrt at the
    same frames, on the Caption titles track above the avatar, which would otherwise cover part of it (the nested
    sequence's own captions sit under the stage). Returns the job aidvCaptionTitles reads."""
    fps, W, H = sp["fps"], sp["intro"]["width"], sp["intro"]["height"]
    pl = plan["settings"]["captions"]
    g = sp["intro_render"] if place["kind"] == "intro" else sp["outro_render"]
    trim = sp["intro_trim_s"] if place["kind"] == "intro" else sp.get("outro_trim_s", PAD_S - RECAP_HEAD_S)
    meta = timing.of(g)                                        # R227: the line's own word times
    at = place["stage_at"] / fps + g["voice_at_s"] - trim
    # The box design: no caption is up while the box shrinks or grows (C7, R213: the visual review of round 5 found
    # one across each move). The words are captioned in groups split at each move, which falls in a pause; the cue
    # before a move ends as the move starts.
    av = sp[f"{place['kind']}_tails"][place["variant"]]["avatar"]
    cuts = sorted(place["stage_at"] / fps + m["at"] for m in av["moves"]) if "box" in av else []
    url = sp[f"{place['kind']}_tails"][place["variant"]].get("url")
    if "box" in av and url:                            # and the call to action's caption starts with "Visit", as the
        cuts = sorted(cuts + [place["stage_at"] / fps + url["t0"] - 0.01])     # write-on does (not mid-cue)
    groups, rest = [], list(meta["words"])
    for t in cuts:
        cut = split_inside(rest, at, t)
        if cut:                                        # a move or the write-on falls in a pause, never mid-word
            raise SystemExit(f"{place['name']}: a caption split at {t:.2f} s falls inside \"{cut[0]}\"")
        k = next((i for i, w in enumerate(rest) if at + w["start"] >= t), len(rest))
        groups.append((rest[:k], t))
        rest = rest[k:]
    groups.append((rest, None))
    display = meta["display_text"]
    cues = []
    for ws, t in groups:
        part = caption_group(ws, display, at, pl) if ws else []
        if part and t is not None:
            part[-1]["end"] = round(min(part[-1]["end"], t), 3)
        cues += part
    cues = final.merge_orphans(cues)
    tag = re.sub(r"[^A-Za-z0-9]+", "_", place["name"].split(":")[0]).strip("_")
    made = titles.build(out / "titles" / tag, cues, lambda c, bw, bh: pr.caption_place(c, pl, W, H, bw, bh), W, H,
                        fps, place["name"], place["frames"], size_px=pl["titles"].get("size_px", titles.SIZE_PX),
                        box_hex=pl["titles"].get("box_color"))
    job = json.loads((out / "titles" / tag / "caption_titles.json").read_text(encoding="utf-8"))
    if place["kind"] == "intro":
        gone = round(sp["times"]["intro_exit"] * fps) + round(0.7 * fps)       # the avatar is off the screen by then
        nest = json.loads((approved_dir / "caption_titles.json").read_text(encoding="utf-8"))["cues"]
        for c in nest:
            a = c["start_frame"] + place["at_frame"] - place["in_frame"]
            if a < gone and c["start_frame"] >= place["in_frame"]:
                job["cues"].append({**c, "start_frame": a, "end_frame": c["end_frame"] + place["at_frame"]
                                    - place["in_frame"], "copied_from": "the approved sequence"})
    job["cues"].sort(key=lambda c: c["start_frame"])
    for x, y in zip(job["cues"], job["cues"][1:]):
        if x["end_frame"] > y["start_frame"]:
            raise SystemExit(f"{place['name']}: caption {x['text']!r} overlaps the next ({y['text']!r})")
    return job


def box_state(avatar, t):
    """The box design's p at clip time t, as AvatarStage's BoxAvatar computes it: 0 full frame, 1 in the oval."""
    p = 1.0 if avatar["start"] == "box" else 0.0
    for m in avatar["moves"]:
        u = min(1.0, max(0.0, (t - m["at"]) / m["dur"])) if m["dur"] > 0 else float(t >= m["at"])
        if m["dur"] > 0 and t >= m["at"] + m["dur"] - 1e-6:
            u = 1.0                    # ended, as quick_state reads it: float noise on the end frame (Fable, R108)
        p += ((1.0 if m["to"] == "box" else 0.0) - p) * u
    return p


def check_c7(places, sp):
    """VIDEO_RULES C7 and R213, measured on a box design's review sequences: while the avatar sits in the oval, no
    caption title's box comes near it (pipeline.edit.pip.touches, CLEAR_PX); while it is full frame, every caption
    starting then sits bottom centre; while it shrinks or grows, no caption is up. Every frame of each cue. Returns
    findings."""
    from pipeline.edit import pip
    fps, W, H = sp["fps"], sp["intro"]["width"], sp["intro"]["height"]
    out = []
    for pl in places:
        key = "intro" if pl["kind"] == "intro" else "outro"
        av = sp[f"{key}_tails"][pl["variant"]]["avatar"]
        if "box" not in av:
            continue
        centre = (av["box"]["cx"], av["box"]["cy"])
        gone = av["exit"]["at"] + av["exit"]["dur"] if av.get("exit") else 1e9
        for c in pl["titles"]["cues"]:
            x, y, w, h = c["box"]
            f = c["start_frame"]
            while f < c["end_frame"]:
                t = (f - pl["stage_at"]) / fps
                if 0 <= t < gone:
                    p = box_state(av, t)
                    if p >= 1.0 and pip.touches(centre, (x, y, x + w, y + h)):
                        out.append({"sequence": pl["name"], "t": round(f / fps, 2), "what": f"the caption "
                                    f"\"{c['text'][:40]}\" comes within {pip.CLEAR_PX} px of the oval"})
                        break
                    if p < 1.0 and f == c["start_frame"] and not (abs(x + w / 2 - W / 2) < 40 and y > 0.76 * H):
                        out.append({"sequence": pl["name"], "t": round(f / fps, 2), "what": f"the caption "
                                    f"\"{c['text'][:40]}\" isn't bottom centre while the avatar is full frame"})
                        break
                    if 0.05 < p < 0.95:                # the box shrinking or growing sweeps over the caption band
                        # (a cue may come or go on a move's first or last frame: its words end or start the move)
                        out.append({"sequence": pl["name"], "t": round(f / fps, 2), "what": f"the caption "
                                    f"\"{c['text'][:40]}\" is up while the box moves"})
                        break
                f += 1                                 # every frame: a 0.6 s move is 18 frames
    return out


SPLIT_EDGE_S = 0.002                # a split this close to a word's end is before it, not inside


def split_inside(words, at, t):
    """The words a caption split at t s would cut in two (their times + at). A split within SPLIT_EDGE_S of a word's end
    counts as after it: Redshift's web-app outro read "data" 0.07 ms past its move (avatar.json's 4-decimal times,
    2026-10-29), and the clone runs words together, so R332's side cut 1 ms before "calculation" fell 1 ms before the
    end of "row-level" that touches it (Row Level round 4, 2026-11-02)."""
    return [w["word"] for w in words if at + w["start"] < t < at + w["end"] - SPLIT_EDGE_S]


MID_BAND = (380, 700)            # R554: the rows a middle-side caption (up to 3 lines, centred on H / 2) can take


CARD_GAP_PX = 16                 # build 4a: a clear-side caption's gap above or below the series card
CLEAR_TOP_PX = 60                # and no nearer the frame's top or bottom than this


def cue_height(text, size_px=None):
    """Build 4a: a caption title's height before it is built, from its lines and the title size (05-C r5's built
    titles at 48 px: 68, 126, 192 and 249 px for 1 to 4 lines; this gives 71, 132, 193 and 254, a few px over)."""
    z = size_px or titles.SIZE_PX
    return len(str(text).splitlines() or [""]) * 1.27 * z + 0.2 * z


def clear_top(clip, t0, t1, W, H, lr, bh):
    """Build 4a, item 4 (05-C r5's intro, 00:02.6 to 00:09.6: the series card on the right, an aside on the left, so
    two cues went over his shirt): the top of a full-frame caption bh px tall on side lr from clip time t0 to t1,
    judged by the cue's own rows, not MID_BAND: centred on H / 2; above the series card (or below it) when the card is
    up on that side then and the centred cue would come within CARD_GAP_PX of it; None when it can't clear the card."""
    y = H / 2 - bh / 2
    ser = clip.get("series")
    if not ser or lr not in ("left", "right"):
        return y
    k0, k1 = ctas.series_shown(ser)
    b = ser["box"]
    on = "right" if b["x"] + b["w"] / 2 >= W / 2 else "left"
    if on != lr or not (k0 < t1 and t0 < k1) or not (b["y"] - CARD_GAP_PX < y + bh and y < b["y"] + b["h"] + CARD_GAP_PX):
        return y
    if b["y"] - CARD_GAP_PX - bh >= CLEAR_TOP_PX:
        return b["y"] - CARD_GAP_PX - bh
    if b["y"] + b["h"] + CARD_GAP_PX + bh <= H - CLEAR_TOP_PX:
        return b["y"] + b["h"] + CARD_GAP_PX
    return None


def on_frames(s, fps):
    """A cue's time s as its caption title draws it: on the frame titles.build puts it on (round(s * fps)), so the
    placement (assign_clear_sides, clear_top, clear_retry) judges a cue on the same times check_c7_quick reads from the
    titles job (start_frame, end_frame). fps None leaves s as it is. J2 02-B (job HG3): a cue whose unrounded end fell
    just past a term card's start (13.2706 s) went over the shirt; on frames it ends 13.2667 s (frame 398 is the first
    it isn't on; the card's first is 399), the right side is clear, and the check stopped on the shirt."""
    return s if fps is None else round(s * fps) / fps


def clear_busy(clip, t0, t1, W, bh=None, H=None, fps=None):
    """R554: the sides ("left", "right") an aside or the series card takes from clip time t0 to t1 while the avatar is
    full frame. The card: with bh and H (the cue's height and the frame's, build 4a) only where the cue can't clear it
    on that side (clear_top); without, where it crosses the middle band (MID_BAND, as before). fps (job HG3): t0 and t1
    are a cue's frames (on_frames), t1 the first it isn't on, and an aside takes the side only on a frame both draw
    (it draws from the first frame at or after its t0), as check_c7_quick's aside check counts them; the series card
    is still judged continuously on those times (both sides call this, so they agree; it leans to busy)."""
    busy = set()
    for a in clip.get("asides") or []:
        meets = a["t0"] < t1 if fps is None else a["t0"] <= t1 - 1 / fps + 1e-6   # its first frame by the cue's last
        if a.get("box") and meets and t0 < a["t1"]:
            busy.add("right" if (a["box"][0] + a["box"][2]) / 2 >= W / 2 else "left")
    ser = clip.get("series")
    if ser:
        k0, k1 = ctas.series_shown(ser)
        b = ser["box"]
        on = "right" if b["x"] + b["w"] / 2 >= W / 2 else "left"
        if bh is not None and H is not None:
            if clear_top(clip, t0, t1, W, H, on, bh) is None:
                busy.add(on)
        elif k0 < t1 and t0 < k1 and b["y"] < MID_BAND[1] and MID_BAND[0] < b["y"] + b["h"]:   # a card across the
            busy.add(on)                                                    # middle band takes that side's spot
    return busy


def full_clear_side(clip, t0, t1, W, qs, bh=None, H=None, fps=None):
    """R554, C7 (loop build 3): the side a caption takes while the avatar is full frame, from clip time t0 to t1:
    the middle left, as the call to action's (qs full_caption_side "right" for the right), unless a piece beside him
    (an aside) or the series card is up on that half then; then the other side; None when both are taken (the caption
    goes over his shirt, R554's last resort)."""
    first = qs.get("full_caption_side", "left")
    if first not in ("left", "right"):
        raise SystemExit(f"stage.quick full_caption_side is {first!r}: \"left\" or \"right\"")
    busy = clear_busy(clip, t0, t1, W, bh, H, fps)
    for lr in (first, "right" if first == "left" else "left"):
        if lr not in busy:
            return lr
    return None


def clear_place(side_lr, qs, W, H, bw, bh, top=None):
    """R554: a full-frame caption's top left on its clear side, middle left at the call to action's x, or mirrored
    to the right; top (clear_top's, build 4a) above or below the series card, else centred on H / 2."""
    y = H / 2 - bh / 2 if top is None else top
    if side_lr == "right":
        return W - qs["cta_caption_x"] - bw, y
    return qs["cta_caption_x"], y


def caption_limits(pl, qs):
    """The stage captions' wrap per spot (C3): bottom, right (under the card), the call to action, the label's side
    captions, R554's clear side at full frame (the side captions' width, hard: 18 x 4 kept them 12 px off him), and
    the shirt, R554's last resort, wrapped as the old bottom caption was (two wide lines, loop build 3b)."""
    limits = {"bottom": pl, "right": {**pl, "max_chars": pl["off_centre_max_chars"],
                                      "max_lines": pl["off_centre_max_lines"]},
              "cta": {**pl, "max_chars": qs["cta_caption_chars"], "max_lines": 3},
              "side": {**pl, "max_chars": qs.get("side_caption_chars", qs["cta_caption_chars"]),
                       "max_lines": qs.get("side_caption_lines", 3)},     # C3's narrower side wraps
              "clear": {**pl, "max_chars": qs.get("full_caption_chars", qs.get("side_caption_chars",
                                                                                qs["cta_caption_chars"])),
                        "max_lines": qs.get("full_caption_lines", qs.get("side_caption_lines", 3)), "hard": True}}
    limits["shirt"] = {**pl, "max_lines": 2}
    return limits


def full_frame_hits(mask, q, pose_map, cb, spot):
    """R554, C7: what a caption box cb (x0, y0, x1, y1, stage px) meets of the avatar at full frame, from his reach
    (a union mask at 1/q of the render's px, mapped by pose_map): "avatar" when it comes within CLEAR_PX of him (a
    caption on the shirt, the last resort, is allowed there), "face" when it meets the top two fifths of him (X10's
    face, never allowed). The one measure for check_c7_quick and the placement's retry."""
    out = set()
    grow = (cb[0] - CLEAR_PX, cb[1] - CLEAR_PX, cb[2] + CLEAR_PX, cb[3] + CLEAR_PX)
    if spot != "shirt" and mask_hits(mask, q, to_src(pose_map, grow)):
        out.add("avatar")
    fx0, fy0, fx1, fy1 = mask_box(mask, q)
    face = (fx0, fy0, fx1, fy0 + 0.4 * (fy1 - fy0))
    src = to_src(pose_map, cb)
    if (src[0] < face[2] and face[0] < src[2] and src[1] < face[3] and face[1] < src[3]
            and mask_hits(mask, q, (max(src[0], face[0]), max(src[1], face[1]), min(src[2], face[2]),
                                    min(src[3], face[3])))):
        out.add("face")
    return out


def quick_stretch(av, t):
    """The settled stretch around clip time t: (start, end) between the avatar's moves."""
    ends = sorted([0.0] + [m["at"] + m["dur"] for m in av["moves"] if m["at"] + m["dur"] <= t + 1e-6])
    starts = sorted([m["at"] for m in av["moves"] if m["at"] > t] + [float("inf")])
    return ends[-1], starts[0]


def clear_retry(sp, kind, a0, job_cues, cues, pub, W, H, fps, force, reach=None):
    """R554 (loop build 3b): each full-frame cue on its clear side that the measure (full_frame_hits on the
    avatar's reach over the cue) finds touching him or his face moves: to the other side when nothing is up there,
    else to the shirt; a shirt cue stays (check_c7_quick stops it if it meets the face). Returns {cue start: side or
    "shirt"} for the cues to move."""
    clip, av = sp[kind], sp[kind]["avatar"]
    qk, n = av["quick"], clip["durationInFrames"] / fps
    reach = {} if reach is None else reach
    moved = {}
    for c in cues:
        if c.get("spot") != "clear":
            continue
        jc = next((j for j in job_cues if j["text"] == c["text"] and j["start_frame"] == round(c["start"] * fps)), None)
        if not jc or not jc.get("box"):                       # Fable's N7: said, not skipped silently
            print(f"stage: clear_retry: the cue {c['text']!r} at {c['start']:.2f}s has no "
                  f"{'box in' if jc else 'title in'} the titles job, so the measure can't place it here "
                  f"(check_c7_quick reads its box and stops it there)")
            continue
        t0, t1 = on_frames(c["start"], fps) - a0, on_frames(c["end"], fps) - a0   # the check's times (on_frames)
        if t1 <= 0 or t0 >= n:
            continue
        a, b = quick_stretch(av, max(0.0, t0))
        lo, hi = max(a, t0, 0.0), min(b, t1, n)
        key = (round(lo, 3), round(hi, 3))
        if key not in reach:
            reach[key] = alpha_union(pub / av["src"], lo + av["trimBeforeS"], hi + av["trimBeforeS"])
        mask, q = reach[key]
        x, y, w, h = jc["box"]
        if not full_frame_hits(mask, q, quick_pose(qk, "full", W, H)["avatar"], (x, y, x + w, y + h), "clear"):
            continue
        k = round(c["start"], 3)
        other = "right" if c.get("side_lr") == "left" else "left"
        tried = force.get(k)
        moved[k] = (other if tried is None and other not in clear_busy(clip, t0, t1, W, h, H, fps) else "shirt")
    return moved


def stage_titles_quick(place, sp, plan, approved_dir, out, qs, pub=None):
    """R102, R126 and the caption rules for the Quick Series design (R213, C3, C7): the avatar's own line, cue by cue,
    split at every move (no caption is up while he moves) and at "Visit" (the url's caption starts with it), each group
    placed for the pose it plays in: full frame, bottom centre over the shirt (R213); in the left third, under the card
    in the right two thirds, wrapped to the planner's off-centre width (C3's house default); the call to action, middle
    left as QuickArch03 has it, wrapped to qs cta_caption_chars so it keeps clear of the face (C3: the subscribe
    animation and the url hold the bottom of the frame); the label's side captions (R332) middle left too, or middle
    right with qs side_caption_side "right" (R406: across from a term card on the left; a piece on the right half
    while they're up stops). Full frame (R554): the clear side, one side for a whole sentence where nothing beside
    him takes it, cue by cue where something does; with pub (the stage's public folder, the avatar's render), a cue
    the measure finds on him or his face moves to the other side, then over the shirt (clear_retry, loop build 3b).
    In an intro, a copy of each approved caption title that starts
    while the stage clip is up (its Part 1 card would cover the nested sequence's own). Returns aidvCaptionTitles' job,
    each cue with its "spot"."""
    fps, W, H = sp["fps"], sp["intro"]["width"], sp["intro"]["height"]
    pl = plan["settings"]["captions"]
    kind = place["kind"]
    g = sp[f"{kind}_render"]
    trim = sp["intro_trim_s"] if kind == "intro" else sp.get("outro_trim_s", PAD_S - RECAP_HEAD_S)
    meta = timing.of(g)
    a0 = place["stage_at"] / fps
    at = a0 + g["voice_at_s"] - trim
    av, T = sp[kind]["avatar"], sp["times"]
    # R332: while the avatar label is on his shirt the captions from its word to the data's word sit to the side; each
    # end is a cue's edge (a caption never jumps mid-cue)
    sides = [a["caption_side"] for a in sp[kind].get("asides") or [] if a.get("caption_side")]
    if len(sides) > 1:
        raise SystemExit(f"{place['name']}: two asides send the captions to the side; one span is supported")
    side = sides[0] if sides else None
    if side:                                                  # C5: neither end leaves "A" ending the cue before
        side = [article_lead(meta["words"], at - a0, side[0]), article_lead(meta["words"], at - a0, side[1])]
    if qs.get("side_caption_side") not in (None, "left", "right"):   # Fable's L1: a typo isn't the left, silently
        raise SystemExit(f"stage.quick side_caption_side is {qs['side_caption_side']!r}: \"left\" or \"right\"")
    if side and qs.get("side_caption_side") == "right":   # Fable's L6: the right side is free of pieces while it's used
        for a in sp[kind].get("asides") or []:
            if a.get("box") and a["box"][0] >= W / 2 and a["t0"] < side[1] and side[0] < a["t1"]:   # in the right half
                raise SystemExit(f"{place['name']}: the side captions are on the right ({side[0]:.2f} to {side[1]:.2f} s) "
                                 f"while {a.get('icon')!r} is up there ({a['t0']:.2f} to {a['t1']:.2f} s)")
    cuts = sorted({a0 + m["at"] for m in av["moves"]} | ({a0 + T["outro_visit"] - 0.01} if kind == "outro" else set())
                  | ({a0 + side[0] - 0.001, a0 + side[1] - 0.001} if side else set()))
    groups, rest = [], list(meta["words"])
    for t in cuts:
        cut = split_inside(rest, at, t)
        if cut:
            raise SystemExit(f"{place['name']}: a caption split at {t:.2f} s falls inside \"{cut[0]}\"")
        k = next((i for i, w in enumerate(rest) if at + w["start"] >= t), len(rest))
        groups.append((rest[:k], t))
        rest = rest[k:]
    groups.append((rest, None))
    display = meta["display_text"]
    cta_from = T["outro_full"] + qs["cta_move_s"] if kind == "outro" else float("inf")
    limits = caption_limits(pl, qs)
    opic = sp.get("outro_picture") if kind == "outro" else None
    up = (opic or {}).get("caption")                          # R532 layout B: over his head while he's beside the card
    if kind == "intro" and sp.get("intro_layout") == "side":  # R612: the intro's side layout, the same spot from its
        up = dict(UPPER_LEFT)                                 # first frame (he starts in the left third)
    if up:
        limits["upper_left"] = {**pl, "max_chars": up["chars"], "max_lines": up["lines"], "hard": True}
    force, reach = {}, {}                                     # R554: cues the measure moved (clear_retry)
    for attempt in range(3):
        job, cues = _titles_once(place, sp, qs, kind, groups, at, a0, display, cta_from, side, up, limits, pl, W, H,
                                 fps, out, force)
        if pub is None:
            break
        moved = clear_retry(sp, kind, a0, job["cues"], cues, Path(pub), W, H, fps, force, reach)
        if not moved:
            break
        force.update(moved)
    return _titles_finish(place, sp, approved_dir, job, kind, fps)


def sentence_end(text):
    """A cue ends its sentence: . ? or ! last, or before a closing quote or bracket ('said "stop."', '(see it.)')."""
    return text.rstrip().rstrip("\"')]}”’»").endswith((".", "?", "!"))


def assign_clear_sides(cues, clip, a0, W, qs, force, limits, fps=None):
    """R554 (loop build 3b): each full-frame cue's clear side, in place. One side for a whole sentence (cues up to
    one ending in . ? or !) where nothing beside him takes it for the sentence's length (no left-right-left inside a
    sentence), else cue by cue (full_clear_side); force ({cue start: "left", "right" or "shirt"}, clear_retry's)
    wins. A cue with no side left goes over the shirt, wrapped as the old bottom caption (limits["shirt"]). fps: each
    cue judged on its frames (on_frames), as check_c7_quick judges it; None, on its unrounded times (old callers)."""
    sent = []                                                 # R554: one side for a whole sentence where it can
    H, size = clip.get("height"), (limits["clear"].get("titles") or {}).get("size_px")   # build 4a: judged by each cue's own rows
    bh_ = lambda xs: max(cue_height(x["text"], size) for x in xs) if H else None
    for k, c in enumerate(cues):
        if c["spot"] == "clear":
            sent.append(c)
        if sent and (c["spot"] != "clear" or sentence_end(c["text"]) or k == len(cues) - 1):
            t0, t1 = on_frames(sent[0]["start"], fps) - a0, on_frames(sent[-1]["end"], fps) - a0
            whole = full_clear_side(clip, t0, t1, W, qs, bh_(sent), H, fps)
            moved = {force[r] for r in (round(x["start"], 3) for x in sent) if force.get(r) in ("left", "right")}
            if len(moved) == 1 and next(iter(moved)) not in clear_busy(clip, t0, t1, W, bh_(sent), H, fps):
                whole = next(iter(moved))                     # Fable's N5: the retry moves the whole sentence
            for x in sent:
                lr = whole or full_clear_side(clip, on_frames(x["start"], fps) - a0, on_frames(x["end"], fps) - a0, W,
                                              qs, bh_([x]), H, fps)
                measured = force.get(round(x["start"], 3)) == "shirt"
                lr = force.get(round(x["start"], 3), lr)      # a cue the retry moved goes where it said
                if lr in ("left", "right"):
                    x["side_lr"] = lr
                else:
                    x["spot"] = "shirt"                       # both sides taken, or the measure found him there
                    x["shirt_why"] = "measured" if measured else "both sides taken"   # build 4a: for check_c7_quick
                    x.pop("side_lr", None)
                    lm = limits["shirt"]
                    x["text"] = wrap_c5(" ".join(x["text"].split()), lm["max_chars"], lm["max_lines"])
            sent = []


def _titles_once(place, sp, qs, kind, groups, at, a0, display, cta_from, side, up, limits, pl, W, H, fps, out, force):
    """stage_titles_quick's cues and titles for one placement (force: {cue start: "left", "right" or "shirt"}, the
    measure's moves). Returns (job, cues)."""
    av = sp[kind]["avatar"]
    cues = []
    for ws, t in groups:
        if not ws:
            continue
        tc_ = at + ws[0]["start"] - a0                        # the group's first word, on the clip
        frm, to, p = quick_state(av, tc_)
        if frm != to:
            raise SystemExit(f"{place['name']}: the words from \"{ws[0]['word']}\" start while the avatar moves")
        spot = "cta" if tc_ >= cta_from - 1e-6 else (("upper_left" if up else "right") if frm == "left" else "bottom")
        if side and side[0] - 0.02 <= tc_ < side[1] - 0.02:
            spot = "side"
        if spot == "bottom" and frm == "full":                # R554, C7: full frame, the clear side, not his shirt
            spot = "clear"                                    # (each cue's side below, by what's up beside him)
        part = phrase_cues(ws, display, at, limits[spot])     # broken at phrases, wrapped to the spot (C3)
        if part and t is not None:
            part[-1]["end"] = round(min(part[-1]["end"], t), 3)
        for c in part:
            c["spot"] = spot
        cues += part
    assign_clear_sides(cues, sp[kind], a0, W, qs, force, limits, fps=fps)
    merged, k = [], 0                                         # a one-word cue joins the one before (final's
    while k < len(cues):                                      # merge_orphans), within its spot and at its width
        j = k
        while j < len(cues) and (cues[j]["spot"], cues[j].get("side_lr")) == (cues[k]["spot"], cues[k].get("side_lr")):
            j += 1
        merged += final.merge_orphans(cues[k:j], width=limits[cues[k]["spot"]]["max_chars"])
        k = j
    cues = merged
    for c in cues:                                            # C5 again where a merge re-wrapped (plan._wrap)
        if any(norm(ln.split()[-1]) in ARTICLES for ln in c["text"].splitlines()[:-1] if ln.split()):
            lm = limits[c["spot"]]
            c["text"] = wrap_c5(c["text"], lm["max_chars"], lm["max_lines"], lm.get("hard", False))

    def place_at(c, bw, bh):
        if c["spot"] == "right":                              # centred under the card, on the caption row
            return CARD_BOX["x"] + CARD_BOX["w"] / 2 - bw / 2, H - pl["margin_bottom_px"] - bh
        if c["spot"] == "upper_left":                         # R532 layout B: over his head, level with the card
            return up["x"], sp[kind]["card"]["box"]["y"]
        if c["spot"] == "side" and qs.get("side_caption_side") == "right":   # R406: across from a term card on
            return W - qs["cta_caption_x"] - bw, H / 2 - bh / 2              # the left, mirrored to the right
        if c["spot"] == "clear":                              # R554: the clear side at full frame, clear of the
            return clear_place(c.get("side_lr"), qs, W, H, bw, bh,   # series card by its own rows (build 4a)
                               clear_top(sp[kind], on_frames(c["start"], fps) - a0, on_frames(c["end"], fps) - a0, W, H,
                                         c.get("side_lr"), bh))
        if c["spot"] in ("cta", "side"):             # Premiere's middle-left spot (the planner's margin)
            return qs["cta_caption_x"], H / 2 - bh / 2
        return pr.caption_place(c, pl, W, H, bw, bh)

    tag = place.get("titles_tag") or re.sub(r"[^A-Za-z0-9]+", "_", place["name"].split(":")[0]).strip("_")
    titles.build(out / "titles" / tag, cues, place_at, W, H, fps, place["name"], place["frames"],
                 size_px=pl["titles"].get("size_px", titles.SIZE_PX), box_hex=pl["titles"].get("box_color"))
    job = json.loads((out / "titles" / tag / "caption_titles.json").read_text(encoding="utf-8"))
    for jc in job["cues"]:
        c = next(c for c in cues if c["text"] == jc["text"] and round(c["start"] * fps) == jc["start_frame"])
        jc["spot"] = c["spot"]
        if c.get("side_lr"):
            jc["side_lr"] = c["side_lr"]
        if c.get("shirt_why"):
            jc["shirt_why"] = c["shirt_why"]
    return job, cues


def _titles_finish(place, sp, approved_dir, job, kind, fps):
    """stage_titles_quick's end: the intro's copies of the approved captions, the cues in order, no overlap."""
    if kind == "intro":
        # copies only while the stage's cards cover the nest (the Part 1 card, to chapter.until): after that the
        # stage draws the oval alone, which keeps off captions, and an intro clip carrying the box's first stay would
        # otherwise duplicate 14 s of David's editable titles (Fable, final_r5). The final's layers (place
        # "cover_until", layers_quick's hand-over end) cover it a shorter while: each copy ends there, the nest's own
        # title, the same words in the same box, going on under it (the copy that hid edits to it for 4 s, r0.md)
        gone = place["stage_at"] + min(sp["intro"]["durationInFrames"], round(sp["intro"]["chapter"]["until"] * fps))
        trim = place.get("cover_until")
        gone = gone if trim is None else trim
        for c in json.loads((approved_dir / "caption_titles.json").read_text(encoding="utf-8"))["cues"]:
            a = c["start_frame"] + place["at_frame"] - place["in_frame"]
            if a < gone and c["start_frame"] >= place["in_frame"]:
                e = c["end_frame"] + place["at_frame"] - place["in_frame"]
                job["cues"].append({**c, "start_frame": a, "end_frame": e if trim is None else min(e, trim),
                                    "copied_from": "the approved sequence", "spot": "bottom"})
    job["cues"].sort(key=lambda c: c["start_frame"])
    for x, y in zip(job["cues"], job["cues"][1:]):
        if x["end_frame"] > y["start_frame"]:
            raise SystemExit(f"{place['name']}: caption {x['text']!r} overlaps the next ({y['text']!r})")
    return job


def cta_boxes(sp, W, H, out=None):
    """Where the call to action draws on the frame: the subscribe animation's union over its length (R232's original
    clip is frame-sized, default Motion; R243's Remotion animation from its render alone, alone_job, in out/clips) and
    url.mov's writing at its widest under its Motion (position, scale; anchor at its centre, as Premiere's). Each (x0,
    y0, x1, y1)."""
    s, u = sp["cta"]["subscribe"], sp["cta"]["url"]
    if "file" in s:
        m, q = alpha_union(Path(s["file"]), 0.0, s["s"])
    else:
        got = alone_path(sp, out) if out else None
        if not got:
            raise SystemExit("the subscribe animation alone (clips/subscribe_alone.mov) isn't rendered: render the "
                             "stage first (its subscribe_alone job)")
        m, q = alpha_union(got[0], 0.0, media_s(got[0]))
    ub, uw, uh = url_box(Path(u["file"]))
    k = u["motion"]["scale"] / 100
    cx, cy = u["motion"]["position"][0] * W, u["motion"]["position"][1] * H
    return {"subscribe": mask_box(m, q),
            "url": (cx + (ub["x"] - uw / 2) * k, cy + (ub["y"] - uh / 2) * k, cx + (ub["x"] + ub["w"] - uw / 2) * k,
                    cy + (ub["y"] + ub["h"] - uh / 2) * k)}


def check_c7_quick(places, sp, pub, folder=None, layers=None):
    """VIDEO_RULES C7 (R213), C2/G13 and R232 measured on the Quick Series design's review sequences, every third
    frame of each cue on the stage clip: no caption up while the avatar moves; in the oval, none within CLEAR_PX of it
    (pipeline.edit.pip.touches); in the left third, none within CLEAR_PX of the avatar's reach (its alpha over that
    stretch, through the pose) and the avatar's reach clear of the card; full frame, bottom centre over the shirt
    (R213), or in the call to action middle left clear of his reach; none on David's call-to-action footage while it
    plays. layers (the final's, layers_quick): the stage as they place it: the avatar's pose from its picture's keys
    (layer_state), the series card over its layer's frames, and the layers checked against the plan frame by frame
    (layers_agree), so the plan's moves are theirs. Returns findings and the measures."""
    from pipeline.edit import pip
    fps, W, H = sp["fps"], sp["intro"]["width"], sp["intro"]["height"]
    out, reach = [], {}
    cta = cta_boxes(sp, W, H, folder)
    grow = lambda b, d: (b[0] - d, b[1] - d, b[2] + d, b[3] + d)
    ser = sp["intro"].get("series")                     # R243: the series card, while it draws anything
    ser_box = (ser["box"]["x"], ser["box"]["y"], ser["box"]["x"] + ser["box"]["w"],
               ser["box"]["y"] + ser["box"]["h"]) if ser else None
    ser_span = ctas.series_shown(ser) if ser else None
    state = lambda kind, t: quick_state(sp[kind]["avatar"], t)
    if layers is not None:
        out += layers_agree(layers, sp)
        state = lambda kind, t: layer_state(layers, sp, kind, round(t * fps))
        sl = next((l for l in layers if l["key"] == "intro_series"), None)
        if ser and sl is None:
            out.append({"sequence": "intro", "t": 0.0, "what": "the plan's series card is on no layer"})
        elif sl:                                       # its layer's frames (the card's own drawn span inside them)
            a, b = sl["a"] / fps, sl["b"] / fps
            ser_span = ((max(a, ser_span[0]), min(b, ser_span[1]))
                        if (sp.get("series_render") or {}).get("id", SERIES_COMPOSITION) == SERIES_COMPOSITION else (a, b))
    overlap = lambda a, b: a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

    stretch = quick_stretch

    def union(kind, a, b):
        av = sp[kind]["avatar"]
        key = (kind, round(a, 3), round(b, 3))
        if key not in reach:
            reach[key] = alpha_union(pub / av["src"], a + av["trimBeforeS"], min(b, sp[kind]["durationInFrames"] / fps)
                                     + av["trimBeforeS"])
        return reach[key]

    measured = {"cta_boxes": {k: [round(v) for v in b] for k, b in cta.items()}}
    for kind in ("intro", "outro"):                    # the avatar beside the card, never on it
        av, qk = sp[kind]["avatar"], sp[kind]["avatar"]["quick"]
        start = ([{"at": sp[kind].get("fadeInAt") or 0.0, "dur": 0.0, "to": "left"}]   # R565 (loop build 5d): an
                 if av["start"] == "left" else [])     # outro with no oval starts in the left third, as it fades in
        for m in start + av["moves"]:
            if m["to"] != "left":
                continue
            a, b = m["at"] + m["dur"], stretch(av, m["at"] + m["dur"] + 0.01)[1]
            mask, q = union(kind, a, b)
            pose = quick_pose(qk, "left", W, H)["avatar"]
            cb2 = sp[kind].get("card", {}).get("box") or CARD_BOX    # R532: layout B's taller card counts too
            card = grow((min(CARD_BOX["x"], cb2["x"]), min(CARD_BOX["y"], cb2["y"]),
                         max(CARD_BOX["x"] + CARD_BOX["w"], cb2["x"] + cb2["w"]),
                         max(CARD_BOX["y"] + CARD_BOX["h"], cb2["y"] + cb2["h"])), CLEAR_PX)
            bx = mask_box(mask, q)
            right = pose[0] * bx[2] + pose[1]
            measured[f"{kind}_left_reach_right_px"] = round(right, 1)
            if mask_hits(mask, q, to_src(pose, card)):
                out.append({"sequence": kind, "t": round(a, 2), "what": f"in the left third the avatar comes within "
                            f"{CLEAR_PX} px of the card (his reach ends at x {right:.0f})"})
    for pl_ in places:
        kind = pl_["kind"]
        clip, av = sp[kind], sp[kind]["avatar"]
        qk, a0, n = av["quick"], pl_["stage_at"] / fps, clip["durationInFrames"] / fps
        centre = (qk["box"]["cx"], qk["box"]["cy"])
        for c in pl_["titles"]["cues"]:
            x, y, w, h = c["box"]
            cb = (x, y, x + w, y + h)
            t0, t1 = c["start_frame"] / fps - a0, c["end_frame"] / fps - a0
            say = lambda what: out.append({"sequence": pl_["name"], "t": round(c["start_frame"] / fps, 2),
                                           "what": f"the caption \"{c['text'][:40]}\" {what}"})
            if kind == "outro":                        # David's footage while it plays (C6 keeps captions on top;
                sub_ = sp["cta"]["subscribe"]          # they mustn't sit on it)
                for key, k0, k1 in (("subscribe", sub_["t0"], sub_["t0"] + sub_["s"]),   # (its span: any version)
                                    ("url", sp["cta"]["url"]["t0"], sp["cta"]["url"]["t1"])):
                    if t0 < k1 and k0 < t1 and overlap(grow(cb, CLEAR_PX), cta[key]):
                        say(f"sits on the {key} footage")
            if kind == "intro" and ser_box:            # the series card's box: no caption within CLEAR_PX of it
                k0, k1 = ser_span
                if t0 < k1 and k0 < t1 and overlap(grow(cb, CLEAR_PX), ser_box):
                    say(f"comes within {CLEAR_PX} px of the series card")
            cbx = clip.get("card", {}).get("box") or CARD_BOX              # the card as drawn (R532: fitted, or B's)
            card = (cbx["x"], cbx["y"], cbx["x"] + cbx["w"], cbx["y"] + cbx["h"])
            if c.get("spot") in ("right", "upper_left") and overlap(grow(cb, CLEAR_PX), card):   # clear of the card
                say(f"comes within {CLEAR_PX} px of the card")
            for a_ in clip.get("asides") or []:        # R318, R332: an opening piece, while it draws: by frames (a cue's
                # end frame is the first it isn't on, and a piece draws from the first frame at or after its t0)
                if (a_.get("box") and t0 < a_["t1"] and a_["t0"] <= t1 - 1 / fps + 1e-6
                        and overlap(grow(cb, CLEAR_PX), a_["box"])):
                    say(f"comes within {CLEAR_PX} px of the {a_['icon']} piece")
            if t1 <= 0 or t0 >= n:
                continue
            for m in av["moves"]:                      # a cue may end or start on a move's first or last frame
                if t0 < m["at"] + m["dur"] - 1.5 / fps and t1 > m["at"] + 1.5 / fps:
                    say(f"is up while the avatar moves to {m['to']}")
                    break
            done = set()
            for f in range(c["start_frame"], c["end_frame"], 3):
                t = f / fps - a0
                if not 0 <= t < n or not avatar_drawn(clip, t):   # R565 (loop build 5d): none to keep clear once
                    continue                                       # he has faded out, or before the stage fades in
                frm, to, p = state(kind, t)
                if frm != to or frm in done:
                    continue
                done.add(frm)
                if frm == "box":
                    if pip.touches(centre, cb):
                        say(f"comes within {pip.CLEAR_PX} px of the oval")
                elif frm == "left" or c.get("spot") in ("cta", "side", "clear"):
                    a, b = stretch(av, t)
                    mask, q = union(kind, max(a, t0), min(b, t1))
                    if mask_hits(mask, q, to_src(quick_pose(qk, frm, W, H)["avatar"], grow(cb, CLEAR_PX))):
                        say(f"comes within {CLEAR_PX} px of the avatar ({'left third' if frm == 'left' else 'full'})")
                if frm == "full":                      # R554, C7: full frame, over the shirt only as the last
                    a, b = stretch(av, t)              # resort; never the face (the top two fifths, X10's)
                    mask, q = union(kind, max(a, t0), min(b, t1))
                    hits = full_frame_hits(mask, q, quick_pose(qk, frm, W, H)["avatar"], cb,
                                           "shirt" if c.get("spot") == "shirt" else "clear")
                    if "avatar" in hits and c.get("spot") not in ("cta", "side", "clear"):
                        say("sits on the avatar while it is full frame (R554, C7: the clear side)")
                    free = ({"left", "right"} - clear_busy(clip, t0, t1, W, cue_height("\n".join(["x"] * 4), 48), H, fps)
                            if c.get("spot") == "shirt" and c.get("shirt_why") != "measured" else set())
                    if free and "avatar" in full_frame_hits(mask, q, quick_pose(qk, frm, W, H)["avatar"], cb,
                                                            "clear"):   # build 4a: on his body at full frame
                        say(f"sits on the avatar's body at full frame though the {' and '.join(sorted(free))} "
                            f"side was clear for a 4-line cue (R554, C7: the shirt only where space requires)")
                    if "face" in hits:
                        say("meets the avatar's face (R554, C7: never the face)")
    return out, measured


def check_outro_still(places, sp, approved_dir):
    """VIDEO_RULES C7 for R235's oval over the main body's end: no caption title of the approved sequence (they play
    under the stage, inside the nest) comes within pip.CLEAR_PX of the oval from the still's first frame to the
    growth's start. Returns findings."""
    from pipeline.edit import pip
    ost, fps = sp.get("outro_still"), sp["fps"]
    if not ost:
        return []
    pl = next(p for p in places if p["kind"] == "outro")
    qk = sp["outro"]["avatar"]["quick"]["box"]
    a0 = pl["stage_at"] + round(ost["t0"] * fps)            # the outro sequence's frames
    a1 = pl["stage_at"] + round(sp["times"]["outro_grow"] * fps)
    out = []
    for c in json.loads((approved_dir / "caption_titles.json").read_text(encoding="utf-8"))["cues"]:
        s, e = (c[k] - pl["in_frame"] + pl["at_frame"] for k in ("start_frame", "end_frame"))
        x, y, w, h = c["box"]
        if s < a1 and a0 < e and pip.touches((qk["cx"], qk["cy"]), (x, y, x + w, y + h)):
            out.append({"sequence": pl["name"], "t": round(max(s, a0) / fps, 2), "what": f"the approved caption "
                        f"\"{c['text'][:40]}\" comes within {pip.CLEAR_PX} px of the outro's oval (R235)"})
    return out


def review_xml_quick(sp, out, run, logo, gains, voices, approved_n, clips=None, sounds=None, said=None):
    """The Quick Series design's review: "Intro: ..." and "Outro: ..." sequences, V1 left empty for the approved
    sequence (aidvStageReview nests it), the stage on V2, the picture-in-picture box's still (pipeline.edit.pip's spans
    and corner pictures) on its own track where the box is up in the stretch of the approved sequence shown, David's
    call-to-action footage (the outro) on a track above, the captions on top (C6). Motion for url.mov is set in
    Premiere after the import (aidvClipMotion), from the returned placements' "motion". said: the words its markers
    quote (quoted_words)."""
    from pipeline.edit import pip
    if said is None:
        raise SystemExit("review_xml_quick needs the words its markers quote (stage.quoted_words(doc))")
    fps, W, H = sp["fps"], sp["intro"]["width"], sp["intro"]["height"]
    root = ET.Element("xmeml", version="4")
    ids, files = pr.Ids(), pr.Files(fps)
    nf = lambda p: final.video_frames(p, fps)
    clips = clips or out / "clips"
    pipd = Path(sp["pip"]["dir"])
    spans = json.loads((pipd / "pip_spans.json").read_text(encoding="utf-8"))["spans"]
    pngs = json.loads((pipd / "pip_job.json").read_text(encoding="utf-8"))["pngs"]
    fade, T, f = round(pip.FADE_S * fps), sp["times"], lambda s: round(s * fps)
    spot = pip.SPOT_NAMES

    def stills(track, offset, lo, hi, first_png=None):
        """The box's still where its spans fall in [lo, hi) of this sequence (approved frame + offset); a piece cut by
        lo or hi has no fade there (the stage's own oval carries on, or the sequence ends). first_png: the first
        span's piece cut by lo shows it (meets_stage's intro picture, so the hand-over doesn't snap)."""
        got, s_in = [], int(3600 * fps)
        for s in spans:
            if s["spot"] == "hidden":
                continue
            a, b = max(s["f0"] + offset, lo), min(s["f1"] + offset, hi)
            if b <= a:
                continue
            fin = a == s["f0"] + offset and s["f0"] > 0
            fout = b == s["f1"] + offset and s["f1"] < approved_n and b < hi
            c = pr.clipitem(track, ids, f"avatar box {s['spot']}", a, b, s_in, s_in + b - a, 12 * s_in, fps,
                            alpha="straight")
            png = first_png if (first_png and s is spans[0] and a == lo) else Path(pngs[s["spot"]])
            files.el(c, png, frames=12 * s_in, w=W, h=H)
            pr.motion(c)
            k = ([(s_in, 0.0), (s_in + fade, 100.0)] if fin else [(s_in, 100.0)])
            k += ([(s_in + b - a - fade, 100.0), (s_in + b - a, 0.0)] if fout else [(s_in + b - a, 100.0)])
            pr.opacity(c, k)
            got.append((a, b, s["spot"]))
        return got

    places = []
    # the intro
    name = "Intro: full frame, the left third, then the oval"
    common_i, tail_i = clips / "intro_common.mov", clips / "intro_quick.mov"
    n_c, n_t = nf(common_i), nf(tail_i)
    nest_n = round(INTRO_NEST_S * fps)
    total = max(n_c + n_t, sp["nest_at"] + nest_n)
    s = pr.Seq(name, "sequence-intro-quick", fps, W, H, total)
    s.track("video", "Approved sequence")
    v2, v3 = s.track("video", "Avatar stage"), s.track("video", STILL_TRACK)
    s.track("video", titles.TRACK)
    s.track("audio", "Approved sequence")
    s.track("audio", "Logo outro right")
    a3 = s.track("audio", "Avatar voice")
    video_clip(v2, ids, files, "stage intro", 0, common_i, n_c, fps, W, H)
    video_clip(v2, ids, files, "stage intro (zoom-down and oval)", n_c, tail_i, n_t, fps, W, H)
    ipng = clips / "intro_oval_still.png" if meets_stage(sp)["intro"] else None
    if ipng and not ipng.exists():
        raise SystemExit(f"{ipng} is missing: render the stage again (its intro_oval_still job)")
    box_i = stills(v3, sp["nest_at"], n_c + n_t, total, ipng)
    audio_clip(a3, ids, files, "avatar voice", 0, voices["opening"], fps, gains["opening"])
    if sounds:
        place_sounds(s, ids, files, sp["intro_sounds"], 0.0, sounds, fps)
    pr.close_tracks(s)
    root.append(s.el)
    hs = spot.get(sp["pip"]["handover"]["intro_spot"])   # None: no oval (R565, loop build 5d)
    zoom = next((m for m in sp["intro"]["avatar"]["moves"] if m["to"] == "box"), None)
    marks = [{"t": 0.0, "comment": "Full frame on the cityscape, as in your Quick Series; captions bottom centre."},
             {"t": T["intro_move"], "comment": f"Before \"{said['left']}\": you slide left and shrink into the left "
              "third "
              f"({sp['intro']['avatar']['moves'][0]['dur']:.2f} s) as "
              "the roadmap card, unchanged, slides in on the right; each row on its word; captions under the card."},
             {"t": T["intro_expand"], "comment": f"After \"{said['closing']}\": the card grows into the Part 1 card "
              + (f"while you zoom down from the left third straight into the oval at the {hs} "
                 f"({zoom['dur']:.1f} s, linear), over the card: no dissolve, no gap." if zoom else
                 f"while you fade out ({pip.FADE_S:g} s): no corner is clear, so no oval (R565).")},
             {"t": sp["nest_at"] / fps, "comment": "Your approved sequence starts under the stage; "
              + ("the oval speaks its first sentence." if zoom else "its first sentence is voice only (no oval).")},
             {"t": (n_c + n_t) / fps, "comment": "The intro's clip ends and the box goes on at the same spot (a still "
              "of you stands in for the later Avatar IV video)."}]
    places.append({"name": name, "kind": "intro", "variant": "quick", "stage_at": 0, "frames": total,
                   "at_frame": sp["nest_at"], "in_frame": 0, "out_frame": nest_n, "box_stills": box_i,
                   "markers": [{**m, "name": "Stage check"} for m in marks]})
    # the outro
    name = "Outro: the oval, the left third, then the call to action"
    common_o, tail_o = clips / "outro_common.mov", clips / "outro_quick.mov"
    n_c, n_t = nf(common_o), nf(tail_o)
    nest_n = round(OUTRO_NEST_S * fps)
    at = nest_n - round(OUTRO_FADE_S * fps)
    lg = nf(logo)
    t3 = at + n_c + n_t
    total = t3 + lg
    s = pr.Seq(name, "sequence-outro-quick", fps, W, H, total)
    v1 = s.track("video", "Approved sequence and logo")
    v2, v3, v4 = s.track("video", "Avatar stage"), s.track("video", STILL_TRACK), s.track("video", CTA_TRACK)
    s.track("video", titles.TRACK)
    a1, a2, a3 = (s.track("audio", "Approved sequence and logo"), s.track("audio", "Logo outro right"),
                  s.track("audio", "Avatar voice"))
    video_clip(v2, ids, files, "stage outro (the oval, the left third)", at, common_o, n_c, fps, W, H)
    video_clip(v2, ids, files, "stage outro (full frame)", at + n_c, tail_o, n_t, fps, W, H)
    box_o = stills(v3, nest_n - approved_n, 0, at + round(OUTRO_FADE_S * fps))
    ost = sp.get("outro_still")
    if ost:                                           # R235: the oval up as the main body ends, its still fading in,
        png = clips / "outro_oval_still.png"           # until the stage clip (the same frame, moving) takes over
        if not png.exists():
            raise SystemExit(f"{png} is missing: render the stage again (its outro_oval_still job)")
        a_, s_in = at + f(ost["t0"]), int(3600 * fps)
        c = pr.clipitem(v3, ids, "avatar oval (outro, still)", a_, at, s_in, s_in + at - a_, 12 * s_in, fps,
                        alpha="straight")
        files.el(c, png, frames=12 * s_in, w=W, h=H)
        pr.motion(c)
        pr.opacity(c, [(s_in, 0.0), (s_in + f(ost["fade_s"]), 100.0), (s_in + at - a_, 100.0)])
        box_o.append((a_, at, sp["pip"]["handover"]["outro_spot"]))
    cs, cu = sp["cta"]["subscribe"], sp["cta"]["url"]
    if "file" in cs:                                  # R232's original clip (R243's Remotion animation is the stage's)
        sa, sn = at + f(cs["t0"]), f(cs["s"])
        c = pr.clipitem(v4, ids, Path(cs["file"]).name, sa, sa + sn, 0, sn, sn, fps,
                        alpha={"premultiplied": "black"}.get(cs["alpha"], cs["alpha"]))
        files.el(c, Path(cs["file"]), frames=sn, w=W, h=H)
    ua = at + f(cu["t0"])
    un, um = t3 - ua, f(media_s(cu["file"]) - cu["in_s"])
    if un > um:
        raise SystemExit(f"url.mov holds {um} frames from its in point; the outro needs {un}")
    c = pr.clipitem(v4, ids, Path(cu["file"]).name, ua, t3, f(cu["in_s"]), f(cu["in_s"]) + un, um, fps,
                    alpha=cu["alpha"])
    files.el(c, Path(cu["file"]), frames=um, w=3840, h=2160)
    i0, kf = f(cu["in_s"]), max(1, f(cu["fade_out_s"]))
    pr.opacity(c, [(i0, 100.0), (i0 + un - kf, 100.0), (i0 + un, 0.0)])   # ep03's fade into the hard cut
    final.media_clip(v1, ids, files, "logo outro", t3, t3 + lg, 0, lg, logo, lg, fps, W, H, True)
    final.media_clip(a1, ids, files, "logo outro", t3, t3 + lg, 0, lg, logo, lg, fps, W, H, False, pan=-1)
    final.media_clip(a2, ids, files, "logo outro right", t3, t3 + lg, 0, lg, logo, lg, fps, W, H, False, channel=2,
                     pan=1)
    audio_clip(a3, ids, files, "avatar voice", at, voices["recap"], fps, gains["recap"])
    if sounds:
        place_sounds(s, ids, files, sp["outro_sounds"], at / fps, sounds, fps)
    pr.close_tracks(s)
    root.append(s.el)
    a, os_ = at / fps, spot.get(sp["pip"]["handover"]["outro_spot"])   # None: no oval (R565, loop build 5d)
    oc = sp["outro"]["card"]
    snd = cs.get("sounds_s", {})
    marks = ([{"t": a + ost["t0"], "comment": f"As your sequence's last word ends, the oval fades in at the {os_} "
               f"({ost['fade_s']:.1f} s): you are there as the screen recording finishes, a still of the outro's own "
               "first frame for now (the Avatar IV test phase)."},
              {"t": a, "comment": "The moving avatar takes over in the oval from that same frame (no jump)."}]
             if ost else [{"t": a, "comment": "Your approved sequence's last 0.8 s, its last caption still up."}]) + [
             {"t": a + T["outro_grow"], "comment": f"The oval grows until the cityscape fills the frame "
              f"({OUTRO_FADE_S - T['outro_grow']:.1f} s, as your QuickArch03 outro's mask does), once the last "
              "caption has gone; you land in the left third." if os_ else f"No corner is clear, so no oval (R565): "
              f"the stage fades in ({pip.FADE_S:g} s), you in the left third."},
             {"t": a + T["outro_card"], "comment": f"\"{said['recap']}\": the recap card, unchanged, on the right; each row "
              "ticks on its word; captions under the card."},
             {"t": a + oc["t1"] - oc["outS"], "comment": f"Before \"{said['subscribe']}\": the card fades out ({oc['outS']:.1f} s), then "
              f"you return to full frame ({T['outro_cta_full'] - T['outro_full']:.1f} s), as in QuickArch03."},
             {"t": a + cs["t0"], "comment": (f"The subscribe animation, rebuilt in Remotion ({cs['remotion']} "
              "colours, R243), lower left as QuickArch03's original, starting 1.32 s before \"subscribe\"; captions "
              "middle left." if "remotion" in cs else "Your own subscribe animation from QuickArch03, placed as "
              "there (full frame, lower left), starting 1.32 s before \"subscribe\" as in QuickArch03; captions "
              "middle left, as there.") + (" Its sounds: a whoosh as it enters, a bell as the bell is clicked, our "
                                          "click as the thumb is clicked." if snd else "")},
             *([{"t": a + cs["t0"] + snd["bell"], "comment": "The hand clicks the bell: the bell sound."}]
               if "bell" in snd else []),
             *([{"t": a + cs["t0"] + snd["click"], "comment": "The hand clicks the thumb: our mouse click (R137)."}]
               if "click" in snd else []),
             {"t": a + cu["t0"], "comment": "Your own url footage from QuickArch03, placed as there (Position 0.530, "
              f"0.801; Scale 45%), its ink starting on \"{said['url']}\", fading over its last 0.13 s into the cut."},
             {"t": t3 / fps, "comment": "Hard cut to the logo outro."}]
    places.append({"name": name, "kind": "outro", "variant": "quick", "stage_at": at, "frames": t3, "at_frame": 0,
                   "in_frame": approved_n - nest_n, "out_frame": approved_n, "v1_clips": 1, "box_stills": box_o,
                   "motion": [{"track": CTA_TRACK, "start_frame": ua, "position": cu["motion"]["position"],
                               "scale": cu["motion"]["scale"], "clip": Path(cu["file"]).name}],
                   "markers": [{**m, "name": "Stage check"} for m in marks]})
    ET.indent(root, "\t")
    xml = out / f"{run}_stage_review.xml"
    xml.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + ET.tostring(root, encoding="unicode")
                   + "\n", encoding="utf-8")
    return xml, places


CUE_SOLO_MUTE = (0, 1, 2)        # the review's audio tracks muted to hear the stage's cues alone: the approved sequence
                                  # (and logo), the logo's right channel, the avatar's voice (review_xml_quick's order)
CUE_MATCH_LU = 2.0                # R235: the bell within this of the card's pop, as heard in Premiere's mix; and each
                                  # cue within this of its own file's level plus its clip gain (final.PREMIERE_MONO_DB)
CUE_HEARD_LUFS = -60.0            # a cue under this wasn't heard (a muted lane exports as -120.7: Fable, round 7)
CUE_PREROLL_S = 0.5               # ebur128's first windows are not full ones (400 ms)
# A cue's window: the bell's 1.3 s ring overlaps the thumb's click 0.97 s later, so the outro gets a "Stage sounds 2"
# lane (place_sounds); its click is measured with the bell's tail under it.


def cue_levels(path, at, cues, span_s=0.6):
    """Each cue's level in a WAV of the cues alone: the most of the momentary loudness windows ending within span_s
    (the bell's ring: 1.0 s) after the cue's time; at is the WAV's start on the same clock. [(kind, t, LUFS)]."""
    m = ldn.momentary(path)
    out = []
    for t, kind in cues:
        w = 1.0 if kind == "bell" else span_s
        vals = [v for tt, v in m if t - at < tt <= t - at + w]
        out.append((kind, round(t, 3), max(vals) if vals else None))
    return out


def mix_check(job, sp, out):
    """R177 and R204 in the mix Premiere itself renders (as pipeline.edit.ppro.final.mix_check): in one intro and one
    outro sequence, spans of the avatar's voice, the approved sequence beside it and the logo outro, exported as WAV
    and measured. R235: the stage's cues alone (CUE_SOLO_MUTE's tracks muted for the export) across the recap card's
    pop and first ticks and across the subscribe animation, each cue's momentary loudness, the bell within
    CUE_MATCH_LU of the pop; and the call to action with everything playing, for its true peak. The project is opened
    only when none is (R104) and closed unsaved."""
    fps, T = sp["fps"], sp["times"]
    seqs = {p["name"]: p for p in job["sequences"]}
    intro = next(n for n in seqs if n.startswith("Intro"))
    outro = next(n for n in seqs if n.startswith("Outro"))
    na = sp["nest_at"] / fps
    a = round(OUTRO_NEST_S * fps - OUTRO_FADE_S * fps) / fps          # where the outro stage starts
    end_o = a + sp["outro"]["durationInFrames"] / fps
    spans = {intro: {"voice": (2.0, T["intro_carry"] - 1.0), "approved": (na + 0.5, na + INTRO_NEST_S - 0.5)},
             outro: {"approved": (0.5, a - 0.2), "voice": (a + 1.5, end_o - 0.5),
                     "logo": (end_o, end_o + sp.get("logo_s", 7.2))}}
    cues = sorted((a + t, k) for t, k in sp["outro_sounds"])
    card = [c for c in cues if c[1] in ("pop", "tick")][:4]            # the card's pop and its first three ticks
    sub0 = a + sp["cta"]["subscribe"]["t0"]
    cta = [c for c in cues if sub0 - 1e-6 <= c[0] <= sub0 + sp["cta"]["subscribe"]["s"]]
    solo = {}
    if cta:
        solo = {"cues_card": (card[0][0] - CUE_PREROLL_S, card[-1][0] + 1.0),
                "cues_cta": (cta[0][0] - CUE_PREROLL_S, cta[-1][0] + 1.3)}
        spans[outro].update(solo)
        spans[outro]["cta_full_mix"] = (cta[0][0] - CUE_PREROLL_S, cta[-1][0] + 1.3)
    d = (out / "mix_check").resolve()
    d.mkdir(exist_ok=True)
    plan = {s: {k: [x, y, str(d / f"{s[:7].replace(' ', '_')}_{k}.wav"), list(CUE_SOLO_MUTE) if k in solo else []]
                for k, (x, y) in v.items()} for s, v in spans.items()}
    for v in plan.values():
        for x in v.values():
            Path(x[2]).unlink(missing_ok=True)
    code = """(function () {
      if (app.projects.numProjects > 0) { throw new Error("a project is open in Premiere (" + app.projects[0].path + ")"); }
      if (!app.openDocument(%s)) { throw new Error("Premiere wouldn't open the project"); }
      var r = {}, plan = %s, s, k, j;
      try {
        for (s in plan) {
          if (!plan.hasOwnProperty(s)) { continue; }
          var q = aidvFindSequence(s);
          app.project.openSequence(q.sequenceID);
          for (k in plan[s]) {
            if (!plan[s].hasOwnProperty(k)) { continue; }
            var mute = plan[s][k][3];
            for (j = 0; j < mute.length; j++) { q.audioTracks[mute[j]].setMute(1); }
            q.setInPoint(plan[s][k][0]);
            q.setOutPoint(plan[s][k][1]);
            r[s + " " + k] = q.exportAsMediaDirect(plan[s][k][2], %s, 1);
            for (j = 0; j < mute.length; j++) { q.audioTracks[mute[j]].setMute(0); }
          }
        }
      } finally {
        for (var i = app.projects.numProjects - 1; i >= 0; i--) {
          if (app.projects[i].path === %s) { app.projects[i].closeDocument(false, false); }
        }
      }
      return r;
    })()""" % (json.dumps(job["prproj"]), json.dumps(plan), json.dumps(final.WAV_PRESET), json.dumps(job["prproj"]))
    said = call(code, timeout=900)
    got = {}
    for s, v in plan.items():
        for k, (_, _, f, _) in v.items():
            if not Path(f).exists():
                raise SystemExit(f"Premiere exported no WAV for {s} {k} (it answered {said})")
            got[f"{s} | {k}"] = dict(zip(("lufs", "true_peak_dbtp"), ldn.measure([f])))
    diffs = {"intro_voice_vs_approved": round(got[f"{intro} | voice"]["lufs"] - got[f"{intro} | approved"]["lufs"], 1),
             "outro_voice_vs_approved": round(got[f"{outro} | voice"]["lufs"] - got[f"{outro} | approved"]["lufs"], 1),
             "logo_vs_outro_voice": round(got[f"{outro} | logo"]["lufs"] - got[f"{outro} | voice"]["lufs"], 1)}
    hot = [k for k, v in got.items() if v["true_peak_dbtp"] > final.MIX_MAX_PEAK_DBTP]
    levels, cue_ok = {}, True
    if solo:                                         # each cue as Premiere plays it, the voice and the nest muted
        levels = {"card": cue_levels(plan[outro]["cues_card"][2], solo["cues_card"][0], card),
                  "cta": cue_levels(plan[outro]["cues_cta"][2], solo["cues_cta"][0], cta)}
        pop = next((v for k, _, v in levels["card"] if k == "pop"), None)
        bell = next((v for k, _, v in levels["cta"] if k == "bell"), None)
        if not sp.get("sound_files"):
            raise SystemExit("stage_plan.json names no sound files (made before round 7): build the review again")
        # each cue's own level as Premiere plays it: its file's, plus the clip gain every cue lane has (a mono clip
        # plays at its file's LUFS in Premiere's mix; the cues carry final.PREMIERE_MONO_DB, as the voice: Fable, r7)
        own = {k: max(v for _, v in ldn.momentary(f)) + final.PREMIERE_MONO_DB for k, f in sp["sound_files"].items()}
        levels["files"] = own                         # each sound's own level, as its file plays alone
        heard = [(k, v) for x in ("card", "cta") for k, _, v in levels[x]]
        off = [(k, round(v - own[k], 1)) for k, v in heard if v is not None and k in own
               and abs(v - own[k]) > CUE_MATCH_LU and k != "click"]          # (the click has the bell's tail under it)
        levels["off_own_level"] = off
        cue_ok = (all(v is not None and v > CUE_HEARD_LUFS for _, v in heard) and not off
                  and (bell is not None and pop is not None and abs(bell - pop) <= CUE_MATCH_LU))
        diffs["bell_vs_card_pop"] = round(bell - pop, 1) if bell is not None and pop is not None else None
    res = {"spans_s": spans, "measured": got, "difference_db": diffs, "peaks_over": hot, "cue_levels_lufs": levels,
           "ok": all(abs(v) <= final.MIX_MAX_DIFF_DB for k, v in diffs.items() if k != "bell_vs_card_pop")
           and not hot and cue_ok}
    (d / "mix_check.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run_dir")
    ap.add_argument("steps")
    ap.add_argument("approved_dir")
    ap.add_argument("--out", default="stage_review_r1")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--no-build", action="store_true")
    ap.add_argument("--only", default="", help="render only these jobs (comma-separated keys)")
    ap.add_argument("--stills-only", action="store_true", help="the check stills, no clips")
    ap.add_argument("--mix-check", action="store_true", help="only the mix check, on the folder's built project")
    ap.add_argument("--clips", default=None, help="use the stage clips already rendered in this folder")
    ap.add_argument("--no-premiere", action="store_true", help="everything for the review but Premiere's build")
    ap.add_argument("--build-only", action="store_true", help="Premiere's build from the folder's stage_job.json")
    ap.add_argument("--pip", default=None, help="design quick: the picture-in-picture review folder (in the run) whose "
                    "placement the intro hands over to and the outro takes over from (pip_spans.json's handover)")
    ap.add_argument("--allow-still", default=None, metavar="WHY", help="go on past R294's still-intro stop (W7), "
                    "recording why in check_still.json and the stage plan's notes: David's call, for a video he has "
                    "approved whose intro has no pop-ups")
    a = ap.parse_args(argv)
    run_dir, approved_dir = Path(a.run_dir).resolve(), Path(a.approved_dir).resolve()
    out = run_dir / a.out
    pub = run_dir / "stage_public"
    out.mkdir(parents=True, exist_ok=True)
    pub.mkdir(exist_ok=True)
    plan = json.loads((run_dir / "edit_plan.json").read_text(encoding="utf-8"))
    doc = json.loads(Path(a.steps).read_text(encoding="utf-8"))
    if a.build_only:                                   # Premiere's part alone, into a copy never built or saved
        from pipeline.edit import pip
        c7 = out / "check_c7.json"
        if not c7.exists() or json.loads(c7.read_text(encoding="utf-8")):
            raise SystemExit(f"{c7}: missing or with findings; prepare again (--no-premiere) and fix them first")
        (approved,) = list(approved_dir.glob("*_full.prproj"))
        return pip.build(json.loads((out / "stage_job.json").read_text(encoding="utf-8")), approved)
    if a.mix_check:
        job = json.loads((out / "stage_job.json").read_text(encoding="utf-8"))
        sp = json.loads((out / "stage_plan.json").read_text(encoding="utf-8"))
        print(json.dumps(start(), ensure_ascii=False))
        res = mix_check(job, sp, out)
        print(json.dumps(res, indent=1))
        return 0 if res["ok"] else 1
    quick = doc["stage"].get("design") == "quick"         # round 6 (R231, R232)
    if quick:
        if not a.pip:
            raise SystemExit("the quick design needs --pip=<picture-in-picture review folder>")
        sp = plan_quick(run_dir, doc, plan, approved_dir, pub, (run_dir / a.pip).resolve())
    else:
        sp = plan_stage(run_dir, doc, plan, approved_dir, pub)
    (out / "stage_plan.json").write_text(json.dumps(sp, indent=1), encoding="utf-8")
    print(json.dumps(sp["times"], indent=1), "nest at frame", sp["nest_at"])
    if still_gate(sp, out, a.allow_still):             # R294, W7 (R312 item 8): a still intro stops before any render,
        return 1                                       # unless --allow-still says why it stands (Fable's M3)
    if not a.no_render:
        res, bad = render(sp, pub, out, [k for k in a.only.split(",") if k] or None, a.stills_only)
        print(json.dumps(res, indent=1))
        if bad:
            print(json.dumps(bad, indent=1))
            return 1
        n, found = check_stills(out)                     # the measured checks on every still (G6, G7, R187)
        print(f"{n} stills checked: {len(found)} finding(s) in {out / 'checks.json'}")
        for f in found:
            print("  " + f.get("what", ""))
    if a.no_build or a.stills_only:
        return 0
    run = plan["run_id"]
    if "outro" not in sp:
        raise SystemExit("the outro's transparent render isn't there yet (pipeline.edit.avatar): no review to build")
    voices, gains = {}, {}
    for tag, key, until in (("opening", "intro", sp["intro_render"]["carry"]["at_s"] - 0.02),
                            ("recap", "outro", None)):
        g = sp[f"{key}_render"]
        trim = sp["intro_trim_s"] if tag == "opening" else sp.get("outro_trim_s", PAD_S - RECAP_HEAD_S)
        end = until if until else g["voice_at_s"] + g["voice_s"] + RECAP_TAIL_S
        voices[tag], gains[tag] = voice(run_dir, g, trim, end, plan, out, tag)
    from pipeline.edit.ppro import logo as logo_mod      # the last final's logo outro, or made for a run with none
    logo = logo_mod.media(run_dir, plan)                 # (R96, R204; GAPS_PLAN 3)
    sp["logo_s"] = final.video_frames(logo, sp["fps"]) / sp["fps"]
    (out / "stage_plan.json").write_text(json.dumps(sp, indent=1), encoding="utf-8")
    import importlib.util                              # the overlay sounds, made in code (tools/overlay_sounds.py)
    spec = importlib.util.spec_from_file_location("overlay_sounds", ROOT / "tools" / "overlay_sounds.py")
    snd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(snd)
    peak = (plan.get("click_sound") or {}).get("peak_dbfs") or -24.0 + plan["loudness"]["effects_gain_db"]
    sounds = {k: Path(snd.write(k, peak)) for k in ("pop", "tick", "whoosh", "bell", "roll", "storm")}   # R158; R235; R318
    sounds["click"] = run_dir / plan["click_sound"]["src"]   # R137's click, as on every demonstrated click
    sp["sound_files"] = {k: str(v) for k, v in sounds.items()}   # the mix check measures each against its file
    sp["sound_files"].update(file_cues(sp, sounds))             # R396: a steps file's own .wav cues (Fable's M1)
    (out / "stage_plan.json").write_text(json.dumps(sp, indent=1), encoding="utf-8")
    nest_n = final.nest_frames(approved_dir, f"{run} full")
    clips = Path(a.clips).resolve() if a.clips else None
    xml, places = (review_xml_quick(sp, out, run, logo, gains, voices, nest_n, clips, sounds, quoted_words(doc)) if quick else
                   review_xml(sp, out, run, logo, gains, voices, clips, sounds))
    (approved,) = list(approved_dir.glob("*_full.prproj"))
    prproj = out / f"{run}_stage_review.prproj"
    if prproj.exists():
        raise SystemExit(f"{prproj} exists (David's?); not overwriting it: use a new --out")
    for p in places:                                   # an outro shows the approved sequence's last OUTRO_NEST_S
        if p["in_frame"] is None:
            p["in_frame"], p["out_frame"] = nest_n - p.pop("nest_tail"), nest_n
        p["titles"] = (stage_titles_quick(p, sp, plan, approved_dir, out, doc["stage"]["quick"]) if quick else
                       stage_titles(p, sp, plan, run_dir, approved_dir, out))
    bins = BINS if not quick else {**BINS, "media": (
        [{"bin": "Avatar box", "match": r"[\\/]intro_oval_still\.png$"}] if meets_stage(sp)["intro"] else []) + [
        {"bin": "Avatar box", "match": r"[\\/]pip_oval_[^\\/]+\.png$|[\\/]outro_oval_still\.png$"},
        {"bin": "Call to action (QuickArch03)", "match": r"SubscribesV2\.mov$|[\\/]url\.mov$"}] + BINS["media"]}
    job = {"prproj": str(prproj.resolve()), "xml": str(xml.resolve()), "nest": f"{run} full", "fps": sp["fps"],
           "nest_frames": nest_n, "sequences": places, "bins": bins}
    (out / "stage_job.json").write_text(json.dumps(job, indent=1, ensure_ascii=False), encoding="utf-8")
    if quick:                                          # VIDEO_RULES C7, R213, C2/G13: captions, the avatar, the oval,
        c7, measured = check_c7_quick(places, sp, pub, clips or out)   # the card and the call to action (the
                                                       # subscribe animation alone from the clips used: --clips too)
        c7 += check_outro_still(places, sp, approved_dir)   # R235: the oval over the main body's last seconds
        (out / "check_c7_measures.json").write_text(json.dumps(measured, indent=1), encoding="utf-8")
    else:
        c7 = check_c7(places, sp)                      # VIDEO_RULES C7, R213: captions and the oval
    (out / "check_c7.json").write_text(json.dumps(c7, indent=1), encoding="utf-8")
    print(f"C7 (captions and the oval): {len(c7)} finding(s)")
    for f in c7:
        print("  " + f["what"])
    if a.no_premiere or c7:                            # a caption on the oval is fixed before David sees it
        return 1 if c7 else 0
    shutil.copy2(approved, prproj)
    print(json.dumps(start(), ensure_ascii=False))
    r = call(f"aidvStageReview({json.dumps(job, ensure_ascii=False)})", timeout=900, reload=True)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r.get("saved") and not r.get("problems") else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
