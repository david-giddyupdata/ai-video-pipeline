"""The picture-in-picture box (R220, R222, R224, R231, R232; VIDEO_RULES X6, C7): where the avatar's oval sits through
the main body, written as data, and a Premiere review of it on a still picture of the avatar (R229).

    python -m pipeline.edit.pip runs/<run_id> <approved review folder> [--out=pip_review_r1] [--still-s=13.1]
                                [--no-build | --build-only]

The box is David's Quick Series ep04 oval (research/style_study/STYLE_PROFILE.md section 6, R222): the whole frame at
35% seen through a 288 x 375 px ellipse with a 3.5 px feather and no ring. ep04 centred it at (0.9266, 0.8236) of the
frame, which cut its edge off (R231); its spots now keep the oval EDGE_PX in from the frame's edges, bottom right and
the mirrored spots in the other corners. Inside it, the cityscape behind the avatar (R232, replacing R224's teal).

The hand-overs (R231): the intro's avatar zooms down into the oval over the main body's opening chapter card and goes
straight on as this box, so the box is up from the main body's first frame (no fade, no wait), at the spot the
placement picks there, and that card doesn't move it; at the end the outro's oval takes over at "outro_spot" (the
intro's spot when it is clear over the last OUTRO_S), where a box already up stays to the last frame. Both spots are
in pip_spans.json's "handover", which pipeline.edit.stage reads for the intro's zoom-down and the outro's growth.

Where it goes (place): at every frame of the approved sequence a corner is clear when the oval, grown by CLEAR_PX,
touches none of what matters at that frame (obstacles):
  * the caption titles' boxes (C7), from the review's caption_titles.json, checked against David's saved project
    first (titles.readback: a moved or retimed title stops the run);
  * the overlay cards, by the pixels each review clip draws inside each corner's grown oval (its alpha, sampled);
  * the plan's marks and highlights while drawn, each click target from the pointer's move to it until just after the
    click, the dialogs the camera frames whole (plan.wholes), and the drawn pointer where it stays POINTER_STAY_S or
    longer (a pointer passing through doesn't move the box, as it doesn't move a caption, C3): recording-px boxes,
    mapped to the frame through the camera (camera.cam_at) at every frame;
  * what each line names, where the screen shows it during its sentence (checks.check_named's OCR);
  * the browser's address bar while the camera is at full frame (K2), and the sequence's last OUTRO_S, where the
    final dissolves into the outro (at every spot but the outro's, where the outro's own oval takes over).
The box then (R224, X6; numbers proposed for David):
  * shows only at a corner clear for at least MIN_STAY_S, so it never flickers between spots; R665 (David,
    2026-12-04): a stay it fades into and out of shows at least R665_SHOWN_S (5 s) from mid-fade to mid-fade, so its
    span is at least 5.3 s (stay_floor_f; the intro's carried stay and the one into the outro keep MIN_STAY_S): R510's
    added stays keep to it; a stay R299's early fade-out would leave shorter keeps that end and starts earlier, ending
    later only by what starting earlier can't reach (R675 (2)); r665_fix lengthens anything shorter where its corner
    stays clear (starting earlier first, R675 (2)) or drops it, even past R510's minute, and check_spans and the
    stage's precheck (precheck_corners) stop on one;
  * moves only by a FADE_S fade out and a FADE_S fade in at the new corner, never a slide: a span ends on the frame
    its corner stops being clear, so the fade out is over before whatever needs the space arrives;
  * hides (voice only) while no corner is clear for MIN_STAY_S, and stays hidden at least MIN_HIDDEN_S;
  * picks, among the clear corners, the one clear longest (counted up to LONG_S), then the one with the least going
    on under it (busyness: the recording's edges inside the oval), then HOME's order (bottom right first, as ep04);
  * R493: the stays an Avatar IV render carries last about IV_STAY_MAX_S at most (iv_caps): the first ends then (or
    once the sentence the intro carries has been said) and the box is voice only until its next stay; a last stay up
    at the end starts that long before the end. Every other stay is as placed (--iv-cap=0: off, for a video whose
    renders were made before R493).
The spans ({"spot": "br"|"bl"|"tr"|"tl"|"hidden", "start", "end"}, seconds on the approved sequence, with why each
hide or move happened) are in <out>/pip_spans.json: the same data drives the real Avatar IV clips later
(pipeline.edit.pip_render: the segments, their credits and their upload audio).

A presence budget (--presence, a proposal for David, 2026-10-16 night: stretch the plan credits without Avatar III):
the box shows only around the moments that matter, the exercise's list (each part's start, a new idea or step the
narration introduces, direct address to the viewer, a part's recap; by tier), and is voice only through the hands-on
stretches between them; every rule above still holds, since the budget only adds frames the box stays off.

The review (R229, R195, R104): a copy of the approved review project in a new folder, one sequence with the approved
sequence nested untouched on V1 and the still oval above it, one frame-sized PNG per corner as still clips with
Opacity keyframes for the fades, so David can move or retime any of them; a "PiP check" marker at every move and hide.
--build-only retries Premiere's part from the folder's pip_job.json.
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
from urllib.parse import unquote

import numpy as np

from pipeline.config import ROOT, tool
from pipeline.edit import camera as cam

SCALE, OVAL_W, OVAL_H, FEATHER_PX = 0.35, 288, 375, 3.5     # R222: ep04's oval
EP04_X, EP04_Y = 0.9266, 0.8236                             # ep04's centre, bottom right, in frame fractions: its edge
                                                            # ran 3 px past the frame's right and bottom (R231)
EDGE_PX = 54                                                # R231: the oval's edge this far in from the frame's edges
                                                            # at every spot (5% of 1080, title-safe's top and bottom)
HOME = ("br", "bl", "tr", "tl")                             # preference when corners tie
FADE_S = 0.3                                                # R222, R224: out 0.3 s, a jump, in 0.3 s
MIN_STAY_S = 4.0                                            # proposed: the box stays at a spot at least this long
R665_SHOWN_S = 5.0                                          # R665 (David, 2026-12-04): a stay the oval fades into and
# out of shows at least this long counted as David counts, from mid-fade to mid-fade (his 4.4 s on 19's 4.7 s span), so
# its span is at least R665_SHOWN_S + FADE_S; else it is lengthened where its corner stays clear, or dropped, even past
# R510's minute (stay_floor_f)
MIN_HIDDEN_S = 2.0                                          # proposed: a voice-only stretch lasts at least this long
CLEAR_PX = 12                                               # room kept between the oval and what matters
LONG_S = 20.0                                               # a corner clear this long is as good as a longer one
OUTRO_S = 0.8                                               # the final's dissolve into the outro (ppro.final)
POINTER_SRC = (-4, -4, 26, 34)                              # the drawn pointer around its tip, recording px
POINTER_STAY_S = 0.6                                        # C3's house default (captions.cursor_stay_s)
RING_SRC = 44                                               # the click ring's radius, recording px, when the plan's
                                                            # cursor style names no ring_diameter_px (ClickRing's 88 px
                                                            # default); it is drawn inside the camera, so the plans' 65
                                                            # px ring is 88 px across at 1.35x (ring_radius)
CLICK_AFTER_S = 0.6                                         # a click target matters this long after the click
RING_S = 0.65                                               # a click's ring grows 0.35 s and fades 0.3 s (T8)
WALK_BACK_S = 3.0                                           # a stay ends at most this early to keep fades off marks
QUIET_HOLD_S = 0.1                                          # R299: a stay that hides after its last word starts its
                                                            # fade out this soon after the word ends (the avatar idles
                                                            # in silence and can look about to speak)
WORD_GAP_S = 0.25                                           # speech with gaps under this is one stretch (a sentence)
ONSET_S = 0.6                                               # R299: speech that only starts this close to a stay's end
                                                            # is a line the stay leaves before (its mouth moves first)
IV_STAY_MAX_S = 4.0                                         # R493 (house): a stay an Avatar IV render carries (the
                                                            # first, by the intro's; the last when up at the end, by the
                                                            # outro's) lasts at most about this long (iv_caps)
OPENING_CARD_MAX_S = 2.0                                     # the first chapter card counts as the opening one when it starts by then
ADDRESS_SRC = (0, 0, 1920, 96)                              # the browser's tab strip and address bar, recording px
FULL_FRAME_MAX = 1.02                                       # camera scales this close to 1 are full frame (K2)
BUSY_STEP_S = 0.5                                           # the busyness tie-break's sampling
SAMPLE_FPS = 5                                              # overlay clips' drawn pixels, sampled this often
DRAWN_ALPHA = 64                                            # what an overlay draws: alpha this or more (a card's soft
                                                            # shadow, alpha 36 at most, blocked the map's corner, r5)
LINE_LEAD_S = 6.0                                           # a mark matters from its sentence's start, at most this
                                                            # before it is drawn
OVERLAY_TRACK = "Review: picked"                            # the review's overlay tracks start so
STILL_S = 13.1                                              # the intro frame for the still: eyes open, mouth closed
TEAL = ROOT / "research" / "backgrounds" / "gen" / "s4_brand_stage_code.png"    # R224's teal (round 5's box)
CITY = Path(r"D:\Videos\Global Assets\OfficeZoom_0002.jpg")  # R232: the Quick Series cityscape, 1920 x 1080, the
                                                            # picture the HeyGen looks were recorded on
MARK_NAMES = {"rect": "an orange rectangle", "arrow": "an orange arrow", "highlight": "the highlighter's lit area"}
SPOT_NAMES = {"br": "bottom right", "bl": "bottom left", "tr": "top right", "tl": "top left"}
SEQ_NAME = "PiP review: the oval on a still"
MARKER = "PiP check"
PRESENCE_LEAD_S = 0.5                                       # proposed: a moment's window opens this before its first
                                                            # sentence, so the 0.3 s fade in can be over 0.2 s before
                                                            # it (when a corner is clear and no mark is being drawn)
PRESENCE_LINGER_S = 4.0                                     # proposed: and stays this long after its last one ends
PRESENCE_MERGE_S = 8.0                                      # proposed: moments closer than this share one stay, so
                                                            # the box never blinks out and back for a few seconds
BUDGET_WHY = "a hands-on stretch: voice only (the presence budget)"


def stay_floor_f(f0, f1, N, fps):
    """R665: the frames a shown stay [f0, f1) of an N-frame main body must last. One the oval fades into and out of:
    R665_SHOWN_S from mid-fade to mid-fade, so a span of R665_SHOWN_S + FADE_S (David, 19 at 3:17.3: "an avatar needs
    to display for at least five seconds"; he timed that stay 3:17.3 to 3:21.7, 4.4 s, on a span of 4.7 s: half of
    each fade counts). The intro's carried stay (from frame 0: the presenter has been on screen through the intro and
    zooms down into it, R231) and a stay that runs to the body's last frame (the outro's oval grows from it, R231) are
    part of a longer showing, and R493 caps both at about IV_STAY_MAX_S (4 s): they keep MIN_STAY_S."""
    if f0 <= 0 or f1 >= N:
        return round(MIN_STAY_S * fps)
    return round((R665_SHOWN_S + FADE_S) * fps)


def body_floor_s():
    """R665: a faded-in-and-out stay's least span in seconds (for messages)."""
    return R665_SHOWN_S + FADE_S


def r665_short(spans, fps, N=None):
    """R665: the shown stays shorter than their floor (stay_floor_f): [(span, floor frames)]."""
    N = spans[-1]["f1"] if N is None else N
    return [(s, stay_floor_f(s["f0"], s["f1"], N, fps)) for s in spans
            if s["spot"] != "hidden" and s["f1"] - s["f0"] < stay_floor_f(s["f0"], s["f1"], N, fps)]


def r665_line(s, fps, floor):
    """R665's words for a short stay."""
    return (f"R665: the oval at the {SPOT_NAMES.get(s['spot'], s['spot'])} {tc(s['f0'], fps)} to {tc(s['f1'], fps)} "
            f"stays {(s['f1'] - s['f0']) / fps:.2f} s, under its {floor / fps:.2f} s ({R665_SHOWN_S:g} s from "
            "mid-fade to mid-fade): lengthen it where its corner stays clear, or drop it")


def corners(W, H):
    """Each spot's oval centre in frame px: bottom right with the oval EDGE_PX in from the right and bottom edges
    (R231), and its mirrors (whole px, rounded inwards, so every edge keeps at least EDGE_PX)."""
    cx, cy = math.floor(W - EDGE_PX - OVAL_W / 2), math.floor(H - EDGE_PX - OVAL_H / 2)
    return {"br": (cx, cy), "bl": (W - cx, cy), "tr": (cx, H - cy), "tl": (W - cx, H - cy)}


def edge_room(W, H):
    """The least room between any spot's oval and the frame's edges, px (R231: at least EDGE_PX)."""
    return min(min(cx - OVAL_W / 2, W - cx - OVAL_W / 2, cy - OVAL_H / 2, H - cy - OVAL_H / 2)
               for cx, cy in corners(W, H).values())


def touches(centre, box, grow=CLEAR_PX):
    """Whether a box (x0, y0, x1, y1) comes within grow px of the oval centred at centre: the box's nearest point to
    the centre lies inside the ellipse grown by grow on both axes."""
    a, b = OVAL_W / 2 + grow, OVAL_H / 2 + grow
    px, py = min(max(centre[0], box[0]), box[2]), min(max(centre[1], box[1]), box[3])
    return ((px - centre[0]) / a) ** 2 + ((py - centre[1]) / b) ** 2 < 1.0


def short(text, n=48):
    """A caption's text on one line, cut at a word to about n characters."""
    t = text.replace("\n", " ")
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "..."


def tc(f, fps):
    f = int(round(f))
    return f"{f // (3600 * int(fps)):02d}:{f // (60 * int(fps)) % 60:02d}:{f // int(fps) % 60:02d}:{f % int(fps):02d}"


def geom_tag(W, H):
    """The oval's geometry and the sampling, for any cache that depends on where the ovals are."""
    return f"{SCALE}|{OVAL_W}x{OVAL_H}|{json.dumps(corners(W, H))}|{CLEAR_PX}|{W}x{H}|{SAMPLE_FPS}"


def plan_sig(plan, *more):
    """What a cache made from the plan depends on: its camera, cuts, narration, marks and pointer (and more)."""
    keys = ("camera", "segments", "narration", "marks", "cursor", "click_targets", "wholes", "captions")
    return hashlib.sha256(json.dumps([plan.get(k) for k in keys] + list(more), sort_keys=True,
                                     default=str).encode()).hexdigest()[:16]


# ------------------------------------------------------------------------------------------------- obstacles
def overlay_clips(approved_dir, nest):
    """The review's overlay clips on the nested sequence: [(name, start, end, in, out, path)] in frames."""
    (xml,) = [p for p in approved_dir.glob("*_full.xml") if p.name != "captions_full.xml"]
    for s in ET.parse(xml).getroot().iter("sequence"):
        if s.findtext("name") != nest:
            continue
        files, out = {}, []
        for t in s.find("media/video").findall("track"):
            for c in t.findall("clipitem"):
                f = c.find("file")
                if f is not None and f.findtext("pathurl"):
                    files[f.get("id")] = f.findtext("pathurl")
            if not (t.get("MZ.TrackName") or "").startswith(OVERLAY_TRACK):
                continue
            for c in t.findall("clipitem"):
                url = files.get(c.find("file").get("id"))
                path = Path(unquote(re.sub(r"^file://localhost/", "", url)))
                out.append((c.findtext("name"), *(int(c.findtext(k)) for k in ("start", "end", "in", "out")), path))
        return out
    raise SystemExit(f"no sequence {nest!r} in {xml}")


def oval_masks(W, H, q, grow):
    """Each spot's oval grown by grow px, as a boolean mask at 1/q of the frame's size."""
    w, h = W // q, H // q
    yy, xx = np.mgrid[0:h, 0:w]
    yy, xx = (yy + 0.5) * q, (xx + 0.5) * q
    return {k: ((xx - cx) / (OVAL_W / 2 + grow)) ** 2 + ((yy - cy) / (OVAL_H / 2 + grow)) ** 2 < 1
            for k, (cx, cy) in corners(W, H).items()}


def dim_floor():
    """R368: the alpha a dimmed card's own pixels reach over its full-frame dim (tokens color.dimOpacity, about 107):
    DRAWN_ALPHA of the card composited over the dim. The dim alone stays under it, so it blocks no spot (Fable's R108
    review, 2026-11-02: at DRAWN_ALPHA every spot read as covered and the oval went voice-only under each card)."""
    tok = json.loads((ROOT / "remotion" / "src" / "overlays" / "tokens.json").read_text(encoding="utf-8"))
    d = 255 * tok["color"]["dimOpacity"]
    return math.ceil(d + DRAWN_ALPHA * (255 - d) / 255)


def dimmed_pieces(approved_dir):
    """The piece ids whose card dims the screen (the review round's cards.json, layer `dim`; R368)."""
    p = approved_dir / "cards.json"
    cards = json.loads(p.read_text(encoding="utf-8")) if p.exists() else []
    return {c["layer"]["id"] for c in cards if (c.get("layer") or {}).get("dim")}


def drawn_hits(path, a, b, fps, W, H, floor=DRAWN_ALPHA):
    """Which spots a transparent clip draws inside, sampled SAMPLE_FPS times a second from frame a to b of its file:
    [(frame offset, [hit per HOME spot])]: any pixel of alpha `floor` (DRAWN_ALPHA; dim_floor() for a dimmed card) or more
    inside the spot's oval grown by CLEAR_PX (at a quarter of the size, the oval grown one more quarter pixel so nothing
    slips between samples)."""
    q = 4
    w, h = W // q, H // q
    from pipeline.edit import alpha
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", *alpha._decoder(path), "-ss", f"{a / fps:.4f}", "-i",
                          str(path), "-t", f"{(b - a) / fps:.4f}", "-vf", f"fps={SAMPLE_FPS},scale={w}:{h}", "-pix_fmt", "rgba",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    n = len(raw) // (w * h * 4)
    if n == 0:
        raise SystemExit(f"no frames read from {path} ({a}-{b})")
    fr = np.frombuffer(raw[:n * w * h * 4], np.uint8).reshape(n, h, w, 4)[..., 3] >= floor
    masks = oval_masks(W, H, q, CLEAR_PX + q)
    return [(round(i * fps / SAMPLE_FPS), [bool((fr[i] & masks[k]).any()) for k in HOME]) for i in range(n)]


def overlay_obstacles(approved_dir, nest, fps, W, H, cache, skip_starts=()):
    """The overlay cards: [(f0, f1, hits per spot, what)], each sample joined with the next (a moving piece is
    covered between samples). Cached in cache by clip (file, in, out, size, time). A clip starting at a frame in
    skip_starts isn't an obstacle (the opening chapter card, which the intro's oval sits over, R231)."""
    known = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    out = []
    clips = overlay_clips(approved_dir, nest)
    if clips and not (approved_dir / "cards.json").exists():   # R368: which cards dim is only there (Fable, R108)
        raise SystemExit(f"{approved_dir} has overlay clips but no cards.json: a copied or renamed review round?")
    dimmed = dimmed_pieces(approved_dir)
    for name, s, e, i, o, path in clips:
        if s in skip_starts:
            continue
        st = path.stat()
        floor = dim_floor() if name.split(" ")[0] in dimmed else DRAWN_ALPHA
        key = f"v4|{floor}|{geom_tag(W, H)}|{path}|{i}|{o}|{st.st_size}|{st.st_mtime_ns}"
        if key not in known:
            known[key] = drawn_hits(path, i, o, fps, W, H, floor)
        samples = known[key]
        label = re.sub(r"^[A-Z]+[0-9]+[a-z]? ", "", name)          # the review's piece id off its name
        for k, (off, hits) in enumerate(samples):
            nxt = samples[k + 1] if k + 1 < len(samples) else (e - s, [False] * len(HOME))
            both = [x or y for x, y in zip(hits, nxt[1])]
            if any(both):
                out.append((s + off, min(e, s + nxt[0] + 1), both, f"the overlay \"{label}\""))
    cache.write_text(json.dumps(known), encoding="utf-8")
    return out


def pointer_at(moves, t):
    """The drawn pointer's tip at edit time t (recording px): along a move (straight; the drawn one eases), else
    where the last move left it."""
    p = moves[0]["from"]
    for m in moves:
        if t < m["t0"]:
            break
        if t <= m["t1"]:
            u = (t - m["t0"]) / max(1e-6, m["t1"] - m["t0"])
            return m["from"]["x"] + (m["to"]["x"] - m["from"]["x"]) * u, m["from"]["y"] + (m["to"]["y"] - m["from"]["y"]) * u
        p = m["to"]
    return p["x"], p["y"]


def ring_radius(plan):
    """A click ring's outer radius in recording px: half the plan's cursor style ring_diameter_px (ClickRing's
    border-box, its stroke inside, drawn in source space inside the camera), else RING_SRC (Fable's L1, 2026-10-29:
    the old 26 px was the 65 px ring's screen size at 1.35x taken for its source size)."""
    d = ((plan.get("cursor") or {}).get("style") or {}).get("ring_diameter_px")
    return d / 2 if d else RING_SRC


def src_obstacles(plan, fps, cue_starts=()):
    """The plan's recording-px things: [(f0, f1, box, what)] (mapped through the camera per frame later). A click
    target matters from the start of the pointer's move to it (the step's last move with no gesture before the click,
    else its mark's approach, else 1 s before) until CLICK_AFTER_S after the click; a mark or a click target from the
    start of what is being said about it (said_from)."""
    f = lambda t: int(round(t * fps))
    lines = sorted((n["start"], n["step"]) for n in plan["narration"])
    cues = sorted(cue_starts)

    def said_from(step, t):
        """The start of what is said about a mark or click at t: the caption showing then, or the step's line if it
        started later (a line can hold an earlier sentence about something else: the visual review of round 5), at
        most LINE_LEAD_S before t, less the two fades, so the box is gone before the sentence about the thing begins
        (X6, G13), not only before its mark is drawn."""
        mine = [a for a, s_ in lines if s_ == step and a <= t + 1e-6]
        cue = [a for a in cues if a <= t + 1e-6]
        start = max(mine[-1] if mine else t - LINE_LEAD_S, cue[-1] if cue else t - LINE_LEAD_S)
        return max(min(start, t), t - LINE_LEAD_S) - 2 * FADE_S

    out = []
    for m in plan["marks"]["layers"]:
        a, c = m["from"], m["to"]
        pad = 22 if m["kind"] == "arrow" else 6
        box = [min(a["x"], c["x"]) - pad, min(a["y"], c["y"]) - pad, max(a["x"], c["x"]) + pad, max(a["y"], c["y"]) + pad]
        if m.get("ctrl"):                                 # a drag's curved arrow: its whole bow (plan.mark_extent)
            from pipeline.edit.plan import mark_extent
            x0, y0, x1, y1 = mark_extent(m)
            box = [x0 - pad, y0 - pad, x1 + pad, y1 + pad]
        out.append((f(said_from(m["step"], m["draw0"])), f(m["fade1"]) + 1, box, MARK_NAMES.get(m["kind"], "a mark")))
    targets = {c["step"]: c["box"] for c in plan.get("click_targets") or []}
    moves = sorted(plan["cursor"]["moves"], key=lambda m: m["t0"])
    for c in plan["cursor"]["clicks"]:
        mine = [m for m in moves if m["step"] == c["step"] and m["t0"] <= c["t"]]
        to = [m["t0"] for m in mine if not m.get("gesture")] or [m["t0"] for m in mine if m.get("gesture") == "approach"]
        t0 = min(to[-1] if to else c["t"] - 1.0, c["t"] - 0.3, said_from(c["step"], c["t"]))
        if c["step"] in targets:
            out.append((f(t0), f(c["t"] + CLICK_AFTER_S) + 1, list(targets[c["step"]]), "what the pointer clicks"))
        x, y, r = c["at"]["x"], c["at"]["y"], ring_radius(plan)
        out.append((f(c["t"]), f(c["t"] + RING_S) + 1, [x - r, y - r, x + r, y + r], "a click's ring"))
    from pipeline.edit import zoom as _z
    b5c = _z.b5c_on()
    for w in plan.get("wholes") or []:
        if b5c and (w.get("r565_t1") is not None or w.get("r565_box")):   # loop build 5c (5b review): a whole R565
            out.append((f(w["t0"]), f(w.get("r565_t1", w["t1"])) + 1,      # cut short or narrowed for small text is
                        list(w.get("dialog") or w.get("r565_box") or w["box"]),   # still what the line is about, to
                        f"the whole of {w['what']}"))                       # its own end, all of it
        elif w.get("framed", True):
            out.append((f(w["t0"]), f(w["t1"]) + 1, list(w.get("dialog", w["box"])),   # K14: the dialog, not
                        f"the whole of {w['what']}"))                                   # only the top it's framed by
    return out


def named_obstacles(run_dir, plan, out):
    """What each line names, where it is on screen while its sentence plays (checks.check_named: OCR at the word,
    every place the term shows): [(f0, f1, box, what)]. Cached in out/named_boxes.json with the plan's signature."""
    cache, sig = out / "named_boxes.json", plan_sig(plan)
    got = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    if not isinstance(got, dict) or got.get("sig") != sig:
        from pipeline.edit import checks
        _, nb = checks.check_named(run_dir, plan, run_dir / "checks")
        got = {"sig": sig, "boxes": [[a, b, list(c), d, e] for a, b, c, d, e in nb]}
        cache.write_text(json.dumps(got), encoding="utf-8")
    fps = plan["fps"]
    return [(int(round(a * fps)), int(round(b * fps)) + 1, c, f"\"{d}\" (named in the narration)")
            for a, b, c, d, e in got["boxes"]]


def src_time(plan, t):
    """The recording's time at edit time t (as linecheck.src_at)."""
    seg = plan["segments"][0]
    for s in plan["segments"]:
        if s["t"] <= t:
            seg = s
    return seg["src_t"] if seg["type"] == "hold" else seg["src_in"] + (t - seg["t"]) * seg["speed"]


def busyness(run_dir, plan, N, out, step_s=BUSY_STEP_S):
    """How much is going on under each spot's oval (mean edge strength of the recording through the camera, without
    the edit's layers), every step_s of the sequence: [len(HOME), N] per frame, held between samples. A tie-break
    between corners clear equally long, never a reason to cover something. Cached in out/busy.npz with the plan's
    signature."""
    v = (run_dir / plan["video"]).stat()
    cache, sig = out / "busy.npz", plan_sig(plan, step_s, N, geom_tag(plan["width"], plan["height"]), v.st_size,
                                            v.st_mtime_ns)
    if cache.exists():
        z = np.load(cache)
        if str(z["sig"]) == sig:
            return z["b"]
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    q, rate = 4, 2                                  # quarter size, two recording frames a second
    w, h = W // q, H // q
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(run_dir / plan["video"]), "-vf",
                          f"fps={rate},scale={w}:{h},format=gray", "-f", "rawvideo", "-"], capture_output=True,
                         check=True).stdout
    src = np.frombuffer(raw[:len(raw) // (w * h) * w * h], np.uint8).reshape(-1, h, w)
    from PIL import Image
    masks = oval_masks(W, H, q, 0)
    n = int(N / fps / step_s) + 1
    vals = np.zeros((len(HOME), n), np.float32)
    for i in range(n):
        t = i * step_s
        fr = src[min(len(src) - 1, int(round(src_time(plan, t) * rate)))]
        s, x, y = cam.cam_at(plan["camera"], t, W, H)
        box = tuple(round(v / q) for v in (x - W / 2 / s, y - H / 2 / s, x + W / 2 / s, y + H / 2 / s))
        view = np.asarray(Image.fromarray(fr).crop(box).resize((w, h), Image.BILINEAR), np.float32)
        g = np.zeros_like(view)
        g[:, 1:] += np.abs(np.diff(view, axis=1))
        g[1:, :] += np.abs(np.diff(view, axis=0))
        for j, k in enumerate(HOME):
            vals[j, i] = g[masks[k]].mean()
    b = vals[:, np.minimum(n - 1, (np.arange(N) / fps / step_s).astype(int))]
    np.savez(cache, b=b, sig=np.array(sig))
    return b


def opening_card(approved_dir):
    """The approved sequence's first chapter card (an overlay review's cards.json), or None."""
    cards = approved_dir / "cards.json"                # an overlay review's (overlays_review_rN)
    chapters = [c["layer"] for c in (json.loads(cards.read_text(encoding="utf-8")) if cards.exists() else [])
                if c["layer"].get("layout") == "chapter_card"]
    return min(chapters, key=lambda ly: ly["t0"]) if chapters else None


def opening_of(layers):
    """The opening chapter card among overlay layers (the first chapter_card by start, when it starts under
    OPENING_CARD_MAX_S), or None: the card the intro's oval lands on (R231)."""
    chapters = [ly for ly in layers if ly.get("layout") == "chapter_card" and ly.get("t0") is not None]
    card = min(chapters, key=lambda ly: ly["t0"]) if chapters else None
    return card if card is not None and card["t0"] < OPENING_CARD_MAX_S else None


def first_wait_s(card):
    """R565 (loop build 5f, Fable's finding 1 on 5d): with no intro oval, the box's first stay starts no earlier than
    this (seconds on the approved sequence): once the opening chapter card (card, opening_of's) has ended, plus a
    stay's fade, so the first stay never sits on it (the card is exempt from the corner measure only because the
    intro's oval lands on it); never under MIN_HIDDEN_S (the avatar has just faded out). No opening card: MIN_HIDDEN_S.
    A card with no end: MIN_HIDDEN_S after its start (build 5d's wait)."""
    if card is None or card.get("t0") is None or card["t0"] >= OPENING_CARD_MAX_S:
        return MIN_HIDDEN_S
    if card.get("t1") is None:
        return MIN_HIDDEN_S + card["t0"]
    return max(MIN_HIDDEN_S, card["t1"] + FADE_S)


def keep_clear(path, approved_dir=None):
    """What a line is about that the measured obstacles can't see (a chart's plotted line, a pane's icons: text OCR can
    read, marks and targets the plan has; these it doesn't): the exercise's list, each {"t0", "t1": seconds on the
    approved sequence (the sentence about it), "box_src": [x0, y0, x1, y1] in recording px, "what"}, from round 6's
    visual review. The box keeps clear from two fades before t0, so it is gone when the sentence starts."""
    if not path:
        return []
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if approved_dir is not None and doc.get("approved") not in (None, Path(approved_dir).name):
        raise SystemExit(f"{path} lists times on {doc['approved']}, not {Path(approved_dir).name} (Fable, round 6)")
    return doc["items"]


def blocked_frames(run_dir, approved_dir, plan, out, nest, N, extra=()):
    """blocked[c, f]: corner c (HOME's order) isn't clear at frame f; why[c][f]: the first thing in the way. The
    outro's last OUTRO_S isn't in it yet (outro_block, once the outro's spot is known). extra: keep_clear's items."""
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    C = corners(W, H)
    blocked = np.zeros((len(HOME), N), bool)
    why = [dict() for _ in HOME]
    cams = [cam.cam_at(plan["camera"], f / fps, W, H) for f in range(N)]
    frees = free_windows(extra, fps)

    def mark(f0, f1, box_at, what, free=None):
        for fr in range(max(0, f0), min(N, f1)):
            b = box_at(fr)
            for i, k in enumerate(HOME):
                if free and any(a <= fr < z for a, z in free.get(k, ())):
                    continue
                if touches(C[k], b):
                    blocked[i, fr] = True
                    why[i].setdefault(fr, what)

    def mapped(b):
        def at(fr):
            s, x, y = cams[fr]
            return ((b[0] - x) * s + W / 2, (b[1] - y) * s + H / 2, (b[2] - x) * s + W / 2, (b[3] - y) * s + H / 2)
        return at

    counts = {}
    caps = json.loads((approved_dir / "caption_titles.json").read_text(encoding="utf-8"))["cues"]
    for c in caps:
        x, y, w, h = c["box"]
        mark(c["start_frame"], c["end_frame"], lambda fr, b=(x, y, x + w, y + h): b,
             f"the caption \"{short(c['text'])}\"")
    counts["captions"] = len(caps)
    card = opening_card(approved_dir)                  # R231: the intro's oval sits over it and goes on as the box
    # the opening card: the first chapter card, on the main body's first line. Quick Sight's start by 0.5 s; a desktop
    # take's first line starts later (about 0.9 s, tj1a take02: the take's settle after the flash), so 2 s, not 1
    skip = {int(round(card["t0"] * fps))} if card is not None and card["t0"] < OPENING_CARD_MAX_S else set()
    ov = overlay_obstacles(approved_dir, nest, fps, W, H, out / "overlay_hits.json", skip)
    counts["opening chapter card exempt (frame)"] = sorted(skip)
    for f0, f1, hits, what in ov:
        for i, hit in enumerate(hits):
            if hit:
                for fr in range(max(0, f0), min(N, f1)):
                    blocked[i, fr] = True
                    why[i].setdefault(fr, what)
    counts["overlay stretches"] = len(ov)
    so = src_obstacles(plan, fps, [c["start_frame"] / fps for c in caps])
    for f0, f1, b, what in so:
        mark(f0, f1, mapped(b), what, frees if what.startswith(WHOLE_WHAT) else None)
    counts["marks, targets, dialogs"] = len(so)
    nb = named_obstacles(run_dir, plan, out)
    for f0, f1, b, what in nb:
        mark(f0, f1, lambda fr, b=b: b, what)
    counts["named things"] = len(nb)
    for k in extra:                                    # what the line is about that no measure sees (keep_clear)
        if k.get("free"):                              # F5: a corner a whole leaves free (free_windows), no box
            continue
        mark(int(round((k["t0"] - 2 * FADE_S) * fps)), int(round(k["t1"] * fps)) + 1, mapped(k["box_src"]), k["what"])
    counts["kept clear by the exercise's list"] = len(extra)
    full = [fr for fr in range(N) if cams[fr][0] <= FULL_FRAME_MAX]    # K2: at full frame the address matters
    for fr in full:
        mark(fr, fr + 1, mapped(ADDRESS_SRC), "the browser's address bar (full frame)")
    counts["full-frame frames"] = len(full)
    # the pointer: where it stays POINTER_STAY_S or more in a spot's oval (C3: a pointer passing through for a moment
    # doesn't move a caption; nor the box); the move to a click is covered by the click target above
    moves = sorted(plan["cursor"]["moves"], key=lambda m: m["t0"])
    hidden = [(h[0], h[1]) if isinstance(h, (list, tuple)) else (h["t0"], h["t1"])
              for h in plan["cursor"].get("hidden") or []]
    stay = round(((plan["settings"].get("captions") or {}).get("cursor_stay_s") or POINTER_STAY_S) * fps)
    near = np.zeros((len(HOME), N), bool)
    for fr in range(N if moves else 0):
        t = fr / fps
        if not any(a <= t < b for a, b in hidden):
            x, y = pointer_at(moves, t)
            b = mapped((x + POINTER_SRC[0], y + POINTER_SRC[1], x + POINTER_SRC[2], y + POINTER_SRC[3]))(fr)
            for i, k in enumerate(HOME):
                near[i, fr] = touches(C[k], b)
    for i in range(len(HOME)):
        fr = 0
        while fr < N:
            if not near[i, fr]:
                fr += 1
                continue
            e = fr
            while e < N and near[i, e]:
                e += 1
            if e - fr >= stay:
                for g in range(fr, e):
                    blocked[i, g] = True
                    why[i].setdefault(g, "the pointer")
            fr = e
    # R231 replaces round 5's wait after the intro's dissolve: the intro's oval goes straight on as the box (place's
    # up_at_start), and the opening chapter card under it is exempt above
    return blocked, why, counts


WHOLE_WHAT = "the whole of "            # src_obstacles' name for a framed whole


def free_windows(extra, fps):
    """F5 (2026-11-15): the keep-clear list's "free" items, {corner: [(f0, f1)]}. An item {"what", "free": "br", "t0",
    "t1"} (no box) says the corner shows nothing the lines there are about, though a framed whole covers it: inside
    t0 to t1 the whole (src_obstacles' "the whole of ...") doesn't block that corner; everything else still does
    (captions, marks, targets, rings, named things, overlays, other keep-clear boxes, the pointer). For a whole framed
    for its headers (K9: all three charts so the years and quarters show) whose far corner holds an unnamed part (02-B
    p2.01e: chart 3's 2024 bars, while the line reads chart 2), so the oval can come back within the minute (X6)."""
    out = {}
    for k in extra:
        if k.get("free"):
            if k["free"] not in HOME:
                raise SystemExit(f"keep-clear item {k.get('what', '?')!r}: \"free\" {k['free']!r} isn't one of {HOME}")
            out.setdefault(k["free"], []).append((int(round(k["t0"] * fps)), int(round(k["t1"] * fps)) + 1))
    return out


def outro_block(blocked, why, fps, prefer=()):
    """The outro's oval takes over in the main body's last OUTRO_S (R231, R232: it appears there and grows back into
    the stage): its spot is the first of prefer (the box's corner just before, then the intro's) clear then, else the
    first of HOME that is; every other corner is blocked for those frames ("the dissolve into the outro"), so a box
    elsewhere leaves before them and a box already at the outro's spot stays to the last frame. Returns the spot (None
    when no corner is clear)."""
    N = blocked.shape[1]
    a = N - round(OUTRO_S * fps)
    clear = [k for i, k in enumerate(HOME) if not blocked[i, a:N].any()]
    spot = next((k for k in prefer if k in clear), clear[0] if clear else None)
    for i, k in enumerate(HOME):
        if k != spot:
            blocked[i, a:N] = True
            for fr in range(a, N):
                why[i].setdefault(fr, "the dissolve into the outro")
    return spot


# ------------------------------------------------------------------------------------------------- presence budget
def join_unspaced(words, text):
    """The timed words as the text's whitespace splits it: build.display_words' WORD splits "600,000" into "600" and
    "000" (both timed 5.76 to 6.48, chars 63-66 and 67-70; the aligner itself had one word), and "3:30", "1,000-row"
    or "Q&A" the same way, while sentences() counts text.split() (Connect to PostgreSQL's p3.18 stopped the placement,
    2026-10-29; Fable's L1, L2). Words whose char spans have no whitespace between them become one, from the first's
    start to the last's end."""
    out = []
    for w in words:
        prev = out[-1] if out else None
        c, pc = w.get("char"), (prev or {}).get("char")
        if c and pc and c[0] >= pc[1] and not re.search(r"\s", text[pc[1]:c[0]]):
            out[-1] = {**prev, "word": text[pc[0]:c[1]], "start": min(prev["start"], w["start"]),
                       "end": max(prev["end"], w["end"]), "char": [pc[0], c[1]]}
        else:
            out.append(w)
    return out


def sentences(plan, lines, only=None):
    """Each narration line's sentences on the approved sequence: {line_id: [(text, t0, t1)]}, from its words as the
    plan's build timed them (timing.of: the aligner's where it ran, R227) mapped through the line's parts (a beat splits
    a line). A sentence ends at a word ending in . ? or ! (a word with no letters or digits, such as "&", has no
    timing). only: the line ids wanted (a line nobody asks for can't stop the run)."""
    from pipeline.narration import timing
    norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower())
    out = {}
    for n in plan["narration"]:
        if only is not None and n["line_id"] not in only:
            continue
        m = timing.of(n)
        text = m.get("display_text") or (lines.get(n["line_id"]) or {}).get("text") or ""
        words = join_unspaced(m["words"], text)
        toks = [t for t in text.split() if norm(t)]
        if len(toks) != len(words):
            raise SystemExit(f"{n['line_id']}: {len(toks)} words in its text, {len(words)} timed")

        def at(w, n=n):
            for p in n["parts"]:
                if p["in"] - 1e-3 <= w <= p["out"] + 1e-3:
                    return p["at"] + w - p["in"]
            p = min(n["parts"], key=lambda p: min(abs(w - p["in"]), abs(w - p["out"])))
            return p["at"] + min(max(w, p["in"]), p["out"]) - p["in"]

        sents, cur = [], []
        for t, w in zip(toks, words):
            cur.append((t, w))
            if re.search(r"[.?!][\"')\]]*$", t):
                sents.append(cur)
                cur = []
        if cur:
            sents.append(cur)
        out[n["line_id"]] = [(" ".join(t for t, _ in s), round(at(s[0][1]["start"]), 3), round(at(s[-1][1]["end"]), 3))
                             for s in sents]
    return out


def speech_frames(plan, N):
    """speech[f]: a word of the narration is being said on frame f of the approved sequence (every line's words as
    sentences() maps them through its parts; a word cut out by a beat's part boundary counts where it plays)."""
    from pipeline.narration import timing
    fps = plan["fps"]
    speech = np.zeros(N, bool)
    for n in plan["narration"]:
        for w in timing.of(n)["words"]:
            for p in n["parts"]:                          # the word's playing stretch in each part it falls in
                a, b = max(w["start"], p["in"]), min(w["end"], p["out"])
                if b > a:
                    f0 = int(math.floor((p["at"] + a - p["in"]) * fps))
                    f1 = int(math.ceil((p["at"] + b - p["in"]) * fps))
                    speech[max(0, f0):min(N, f1)] = True
    return speech


def quiet_tails(spans, speech, drawing, fps, hold_s=QUIET_HOLD_S, blocked=None, first_wait_f=None):
    """R299: a stay that hides after its last word ends sooner. The avatar idles in the silence and can look about to
    speak, so its fade out starts hold_s after the last word said in the stay (or as soon after as no drawing is under
    the fade, T8; or a little before, over the word's end, which David allows), never under its R665 floor
    (stay_floor_f). Where that end leaves the stay under its floor, R675 (2) (David, 2026-12-04: R665 against R299's
    fade before the idle mouth): with the corners given (blocked, first_wait_f, as r665_fix takes them) it keeps that
    end and starts earlier (r665_grow), ending later only by what starting earlier can't reach; where even that can't
    reach the floor, without the corners, or with a stay under its own floor across the voice only before it (r665_fix
    lengthens that one into the same stretch), the stay ends at its floor, past R299's fade (R299 gives way). Speech
    that only starts within ONSET_S of the stay's end, after a pause, doesn't count: the stay leaves before that line
    (the avatar's mouth moves ahead of its sound, so it would look about to speak as it fades). A stay still speaking
    at its last frame, one that moves to another corner (its fade meets the next one's) or runs to the main body's end
    (the outro's oval grows from it) keeps its end. Changes spans in place; returns what it changed."""
    fade, hold = round(FADE_S * fps), round(hold_s * fps)
    gap, onset = round(WORD_GAP_S * fps), round(ONSET_S * fps)
    fade_out_ok = lambda x: not drawing[max(0, x - fade):x].any()
    N = len(speech)
    done = []
    for k, (s, nxt) in enumerate(zip(spans, spans[1:])):
        if s["spot"] == "hidden" or nxt["spot"] != "hidden":
            continue
        f0, f1 = s["f0"], s["f1"]
        least = stay_floor_f(f0, f1, N, fps)            # R665: never under the stay's floor (R299 gives way)
        runs = []                                       # the stay's stretches of speech, [first, last] frame offsets
        for i in np.flatnonzero(speech[f0:f1]):
            if runs and i - runs[-1][1] <= gap:
                runs[-1][1] = int(i)
            else:
                runs.append([int(i), int(i)])
        if len(runs) > 1 and runs[-1][0] >= f1 - f0 - onset:
            runs.pop()                                  # a line that only starts as the stay ends
        if not runs or runs[-1][1] == f1 - f0 - 1:
            continue
        last = f0 + runs[-1][1] + 1                     # the frame after the stay's last spoken frame
        floor = (s.get("iv_cap") or {}).get("floor_f", 0)   # R493: a capped first stay outlasts the carried sentence
        end = lambda want, lo: next((x for x in range(want, lo - 1, -1) if fade_out_ok(x)),
                                    next((x for x in range(want + 1, f1) if fade_out_ok(x)), f1))
        g = None                                        # R675 (2): R299's end kept and the start earlier, where the
        r299 = max(last + hold + fade, floor)           # corner allows (else the floor's end, below)
        if blocked is not None and f0 > 0 and r299 < min(f0 + least, f1):
            e = end(r299, max(last, floor))
            pp = spans[k - 2] if k >= 2 else None       # (R108 review F1) a stay under its floor across the voice only
            short = (pp is not None and pp["spot"] != "hidden" and pp["f0"] > 0     # before it is r665_fix's to
                     and pp["f1"] - pp["f0"] < stay_floor_f(pp["f0"], pp["f1"], N, fps))   # lengthen into that
            if e - f0 < least and not short:            # stretch: this one leaves it alone (the floor's end, below)
                trial = [dict(x) for x in spans]
                trial[k]["f1"] = trial[k + 1]["f0"] = e
                got = r665_grow(trial, k, blocked, drawing, fps, first_wait_f)
                if got is not None and got[0] < f0 and got[1] < f1:
                    g, e = got
        if g is None:
            want = max(last + hold + fade, f0 + least, floor)
            if want >= f1:
                continue
            e = end(want, max(last, f0 + least, floor))
            if e >= f1:
                continue
        s["quiet_tail"] = {"was_f1": f1, "last_word_f": last, "held_s": round((e - fade - last) / fps, 3)}
        s["leaves_for"] = f"its last word, R299 (then {s.get('leaves_for', 'nothing')})"
        s["f1"] = nxt["f0"] = e
        row = {"spot": s["spot"], "f0": f0, "was_f1": f1, "f1": e, "last_word_f": last,
               "cut_s": round((f1 - e) / fps, 3)}
        if g is not None:                               # the voice only before it gives up the frames
            s["quiet_tail"]["was_f0"] = f0
            s["f0"] = spans[k - 1]["f1"] = g
            row.update(f0=g, was_f0=f0)
        done.append(row)
    return done


def presence(path, plan, lines, tiers, linger_s=PRESENCE_LINGER_S, approved_dir=None):
    """The moments that matter, from the exercise's list ({"moments": [{"line_id", "from": the first words of its first
    sentence, "to": of its last (default: the same one), "kind", "tier", "why"}]}, times on the approved sequence it
    names), as the windows the box may show in: [(f0, f1, what)], each from PRESENCE_LEAD_S before its first sentence
    to linger_s after its last, at least MIN_STAY_S and both fades long; windows closer than PRESENCE_MERGE_S joined.
    The first window starts at frame 0 (the intro's oval goes on as the box, R231): the list's first moment must start
    within LONG_S of it. Returns the windows and the moments resolved (their times, for the record)."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    if approved_dir is not None and doc.get("approved") not in (None, Path(approved_dir).name):
        raise SystemExit(f"{path} lists times on {doc['approved']}, not {Path(approved_dir).name}")
    fps, N = plan["fps"], plan["durationInFrames"]
    sents = sentences(plan, lines, {m["line_id"] for m in doc["moments"] if m["tier"] in tiers})
    flat = lambda t: re.sub(r"\W+", " ", t).lower().strip()        # quotes and brackets at either end don't count
    starts = lambda s, w: flat(s).startswith(flat(w))
    got = []
    for m in doc["moments"]:
        if m["tier"] not in tiers:
            continue
        ss = sents.get(m["line_id"])
        if ss is None:
            raise SystemExit(f"{path}: no line {m['line_id']} in the plan")
        i = next((k for k, s in enumerate(ss) if starts(s[0], m["from"])), None)
        j = next((k for k, s in enumerate(ss) if k >= (i or 0) and starts(s[0], m.get("to", m["from"]))), None)
        if i is None or j is None:
            raise SystemExit(f"{path}: {m['line_id']} has no sentence starting {m['from']!r}"
                             + (f" or {m['to']!r}" if m.get("to") else ""))
        t0, t1 = ss[i][1], ss[j][2]
        got.append({**m, "t0": t0, "t1": t1, "t0_tc": tc(t0 * fps, fps), "text": " ".join(s[0] for s in ss[i:j + 1])})
    if not got:
        raise SystemExit(f"{path}: no moments in tiers {sorted(tiers)}")
    got.sort(key=lambda m: m["t0"])
    least = round((MIN_STAY_S + 2 * FADE_S) * fps)
    wins = []
    for m in got:
        f0 = max(0, int(round((m["t0"] - PRESENCE_LEAD_S) * fps)))
        f1 = min(N, max(int(round((m["t1"] + linger_s) * fps)), f0 + least))
        what = f"{m['kind']}: \"{short(m['text'])}\""
        if wins and f0 - wins[-1][1] < round(PRESENCE_MERGE_S * fps):
            wins[-1] = (wins[-1][0], max(wins[-1][1], f1), wins[-1][2] + "; " + what)
        else:
            wins.append((f0, f1, what))
    if wins[0][0] > round(LONG_S * fps):
        raise SystemExit(f"{path}: the first moment starts at {tc(wins[0][0], fps)}, but the box is up from the main "
                         "body's first frame (R231): list the part's start")
    wins[0] = (0, max(wins[0][1], least), wins[0][2])
    return wins, got


def budget_mask(windows, N):
    """budget[c, f]: the presence budget keeps the box off frame f (outside every window), at every corner alike."""
    want = np.zeros(N, bool)
    for f0, f1, _ in windows:
        want[max(0, f0):min(N, f1)] = True
    return np.repeat(~want[None, :], len(HOME), axis=0)


def lift_fills(budget, spans):
    """R510: the budget lifted where fill_gaps put a stay (its "r510" key), at that stay's corner and frames, as
    fill_gaps lifts it in the placement, so a check that rebuilds the budget from the windows (final_quick's) doesn't
    read the stay as outside them (02-A round 3, 2026-11-06: the first video with a fill stopped its final there).
    budget changes in place and is returned."""
    for s in spans:
        if s.get("r510") and s["spot"] != "hidden":
            budget[HOME.index(s["spot"]), s["f0"]:s["f1"]] = False
    return budget


# ------------------------------------------------------------------------------------------------- placement
def drawing_frames(plan, N):
    """Frames while a mark is being drawn or a click's ring appears (T8: nothing arrives then), where no fade of the
    box may fall."""
    fps = plan["fps"]
    d = np.zeros(N, bool)
    spans = [(m["draw0"], m["draw1"]) for m in plan["marks"]["layers"]]
    spans += [(c["t"], c["t"] + RING_S) for c in plan["cursor"]["clicks"]]
    for a, b in spans:
        d[max(0, int(a * fps)):min(N, int(np.ceil(b * fps)) + 1)] = True
    return d


def no_oval_ok():
    """R565 (loop build 5d): where no corner is clear, the stage hands over without an oval (the intro's avatar fades
    out as a stay ends and the main body starts voice only; the outro's avatar fades in from nothing), so the placement
    goes on there instead of stopping. Only with the switch on (AIDV_M07_CHECKS=1, pipeline.edit.m07); off, it stops."""
    from pipeline.edit import m07
    return m07.on()


NO_OVAL_INTRO = ("R565: no corner is clear for MIN_STAY_S from the main body's first frame, so no oval: the intro's "
                 "avatar fades out (FADE_S) where it would zoom down, and the main body starts voice only")
NO_OVAL_OUTRO = ("R565: no corner is clear in the main body's last OUTRO_S, so no oval: the box (if up) leaves with its "
                 "fade before them, and the outro's stage (the cityscape, the avatar in the left third) fades in over "
                 "FADE_S")
TEST_NO_CORNERS = "AIDV_B5D_TEST_NO_CORNERS"     # build 5d's proof only (never a normal run): every corner blocked at
                                                 # the main body's first frame and in its last OUTRO_S


def test_no_corners(blocked, why, fps, out):
    """Build 5d's proof (TEST_NO_CORNERS=1): every corner blocked at frame 0 and in the last OUTRO_S, as a module 07
    whole dashboard would. Refused unless the switch is on and the output is a scratch folder (outside runs/, or one
    named _b5d_*), so it can't reach a real round. Changes blocked and why in place."""
    from pipeline.config import RUNS
    out = Path(out).resolve()
    if not no_oval_ok():
        raise SystemExit(f"{TEST_NO_CORNERS}=1 needs AIDV_M07_CHECKS=1 (the stage's hand-over without an oval)")
    if out.is_relative_to(RUNS.resolve()) and not out.name.startswith("_b5d_"):
        raise SystemExit(f"{TEST_NO_CORNERS}=1 writes only to a scratch folder (outside runs/ or named _b5d_*), not {out}")
    N = blocked.shape[1]
    for fr in [0, *range(N - round(OUTRO_S * fps), N)]:
        blocked[:, fr] = True
        for w in why:
            w[fr] = f"the test override ({TEST_NO_CORNERS}, build 5d's proof)"


def place(blocked, why, fps, busy=None, drawing=None, up_at_start=False, no_oval=False, first_wait_f=None):
    """The spans, as the module docstring says. blocked[c, f] in HOME's order; among corners clear at least
    MIN_STAY_S, the one clear longest (up to LONG_S), then the quietest over that stretch (busy[c, f]), then HOME's
    order. No fade falls on a frame of drawing (T8): a stay ends a little early, a return waits, if one would. Frames,
    end exclusive; a span that ends early keeps the frame its corner was needed at as "blocked_at". up_at_start: the
    box is already up at frame 0 (the intro's oval carried on, R231), at the corner picked there, with no fade in.
    no_oval (R565, loop build 5d, the switch on): where up_at_start finds no corner clear for MIN_STAY_S at frame 0,
    the box starts hidden instead of stopping (the intro's avatar fades out, no oval) and its first stay waits
    first_wait_f frames (default MIN_HIDDEN_S: the avatar has just left), then fades in as any stay does."""
    n_c, N = blocked.shape
    run = np.zeros((n_c, N + 1), int)                 # frames each corner stays clear from f on
    for f in range(N - 1, -1, -1):
        run[:, f] = np.where(blocked[:, f], 0, run[:, f + 1] + 1)
    stay, hide, long_ = round(MIN_STAY_S * fps), round(MIN_HIDDEN_S * fps), round(LONG_S * fps)
    fade = round(FADE_S * fps)
    csum = None if busy is None else np.concatenate([np.zeros((n_c, 1)), np.cumsum(busy, axis=1)], axis=1)
    drawing = np.zeros(N, bool) if drawing is None else drawing
    fade_in_ok = lambda x: not drawing[x:x + fade].any()
    fade_out_ok = lambda x: not drawing[max(0, x - fade):x].any()

    def cost(i, f):
        r = int(min(run[i, f], long_))
        quiet = 0.0 if csum is None else (csum[i, f + r] - csum[i, f]) / r
        return (-r, quiet, i)

    def need(i, f):                                     # R665: a stay faded in and out needs its floor (stay_floor_f)
        return stay_floor_f(f, f + int(run[i, f]), N, fps)

    def pick(f, but=None):
        ok = [i for i in range(n_c) if i != but and run[i, f] >= need(i, f)]
        return min(ok, key=lambda i: cost(i, f)) if ok else None

    def blocker(i, f):
        return why[i].get(f, "nothing (clear for less than the minimum stay)")

    spans, f, h0 = [], 0, 0
    carried = up_at_start
    wait0 = 0                                           # the first stay's earliest frame when the box starts hidden
    if carried and no_oval and pick(0) is None:         # R565: no oval at the first frame (loop build 5d)
        carried, wait0 = False, hide if first_wait_f is None else int(first_wait_f)
    while True:                                         # hidden from h0: wait for a corner clear long enough
        if carried:                                     # the intro's oval goes on as the box: up at frame 0, no fade
            carried, g, c = False, 0, pick(0)
            if c is None:
                raise SystemExit("no corner is clear for MIN_STAY_S from the main body's first frame, where the "
                                 "intro's oval goes on as the box (R231)")
        else:
            g = next((x for x in range(max(f, h0 + hide if h0 else wait0), N) if pick(x) is not None
                      and fade_in_ok(x)), None)
            if g is None:
                spans.append({"spot": "hidden", "f0": h0, "f1": N})
                return _explain(spans, blocker)
            if g > h0:
                spans.append({"spot": "hidden", "f0": h0, "f1": g})
            c = pick(g)
        while True:
            end = int(g + run[c, g])                  # the first frame the corner is needed
            e = end
            if end < N:                               # leave a little early rather than fade during a drawing; a
                ok = lambda x: fade_out_ok(x) and (fade_in_ok(x) or pick(x, but=c) is None)   # move needs both
                lo = max(g + stay_floor_f(g, end, N, fps), end - round(WALK_BACK_S * fps))   # fades clean, a hide
                # only its fade out; R665: never under the stay's floor
                e = next((x for x in range(end, lo - 1, -1) if ok(x)), end)
            spans.append({"spot": HOME[c], "f0": int(g), "f1": min(e, N), **({"blocked_at": end} if e < end else {})})
            if e >= N:
                return _explain(spans, blocker)
            c2 = pick(e, but=c) if fade_in_ok(e) else None
            if c2 is None:
                h0 = f = e
                break
            g, c = e, c2


def _explain(spans, blocker):
    """Each span's reason: why the box left its spot (what needed the space at the next frame), and for a hidden
    span what filled each corner as it started."""
    for i, s in enumerate(spans):
        if s["spot"] != "hidden" and i + 1 < len(spans):
            s["leaves_for"] = blocker(HOME.index(s["spot"]), s.get("blocked_at", s["f1"]))
        if s["spot"] == "hidden":
            s["corners"] = {k: blocker(j, s["f0"]) for j, k in enumerate(HOME)}
            prev = spans[i - 1] if i else {}
            if prev.get("blocked_at"):                # it left a little early, so no fade fell on a mark
                k = prev["spot"]
                s["corners"][k] = blocker(HOME.index(k), prev["blocked_at"]) + " (left early: a mark was being drawn)"
    return spans


IV_CAP_WHY = "R493: an Avatar IV render carries this stay, at most about {cap:g} s (then voice only)"
IV_CAP_HIDE = "R493: voice only, where the {which} stay's Avatar IV render would have carried the box on"


def iv_caps(spans, fps, drawing=None, said_f=0, cap_s=IV_STAY_MAX_S, outro_spot=None):
    """R493: the stays an Avatar IV render carries last about cap_s at most. The box's first stay, up at frame 0 (the
    intro's oval carried on, R231, so the intro's render carries it, R205), ends cap_s in, or later once the sentence
    the intro carries has been said (said_f: the main-body frame it ends; QUIET_HOLD_S and a fade after it, R299, or
    as early as QUIET_HOLD_S after it, the fade over its last word, to keep the fade off a drawing: pipeline.edit.stage
    wants the stay past it), never under MIN_STAY_S; it fades out as at any hide, and the box is voice only until the
    placement's next stay (Avatar III). A last stay, up at the main body's end (the outro's render
    carries it, R297), fades in at most cap_s before the end (never under MIN_STAY_S long), voice only before it from
    where the stay before it ended. A stay already that short keeps its place; so does one whose voice-only stretch
    would be under MIN_HIDDEN_S, or with no frame within WALK_BACK_S of the cap that keeps its fade off a drawing (T8):
    the rest of the placement's rules hold. One stay through the whole main body keeps both ends, voice only between.
    Spans is changed in place (the capped stays and the stretches made voice only say so, "iv_cap": a stay's has
    floor_f, the frame quiet_tails keeps the first stay to); returns what changed. outro_spot: a last stay elsewhere
    isn't the outro's (no cap). cap_s 0 or None: nothing (a video whose renders were made before R493)."""
    if not cap_s or not spans:
        return []
    N = spans[-1]["f1"]
    fade, least, hide, hold, walk = (round(x * fps) for x in (FADE_S, MIN_STAY_S, MIN_HIDDEN_S, QUIET_HOLD_S,
                                                                WALK_BACK_S))
    cap = round(cap_s * fps)
    drawing = np.zeros(N, bool) if drawing is None else drawing
    fade_in_ok = lambda x: not drawing[x:x + fade].any()
    fade_out_ok = lambda x: not drawing[max(0, x - fade):x].any()
    why = IV_CAP_WHY.format(cap=cap_s)
    floor = max(least, (said_f + hold) if said_f else 0)
    hid = lambda *which: {"hide_for": list(which), "why": IV_CAP_HIDE.format(which=" and ".join(which))}
    done = []

    def first_end(E, g):
        """The first stay's end, at most its own end E, a voice-only stretch of at least MIN_HIDDEN_S before g (the
        next stay's first frame; N: none); None to keep E."""
        lo = max(least, (said_f + hold) if said_f else 0)             # stage's floor: past the sentence + 0.1 s
        hi = min(E, g - hide) if g < N else E
        want = min(max(cap, lo, (said_f + hold + fade) if said_f else 0), hi)   # R299's end after the last word
        order = [*range(want, lo - 1, -1), *range(want + 1, min(hi, want + walk) + 1)]
        e = next((x for x in order if fade_out_ok(x)), None)
        return e if e is not None and e < E else None

    def last_start(F0, p):
        """The last stay's first frame, at least its own F0 and MIN_HIDDEN_S after p (where the stay before it ends;
        None: no stay before); None to keep F0."""
        lo = max(F0, p + hide) if p is not None else F0
        hi = N - least
        want = max(min(N - cap, hi), lo)
        order = [*range(want, hi + 1), *range(want - 1, max(lo, want - walk) - 1, -1)]
        s = next((x for x in order if fade_in_ok(x)), None)
        return s if s is not None and s > F0 else None

    first = spans[0]
    if first["spot"] != "hidden" and len(spans) == 1:          # one stay through the whole main body: both ends
        s = last_start(0, max(cap, least, (said_f + hold + fade) if said_f else 0))
        e = first_end(N, s) if s is not None else None
        if e is None:
            return []
        spans[:] = [{**first, "f1": e, "iv_cap": {"was_f1": N, "cap_s": cap_s, "floor_f": floor}, "leaves_for": why},
                    {"spot": "hidden", "f0": e, "f1": s, "iv_cap": hid("first", "last")},
                    {**first, "f0": s, "iv_cap": {"was_f0": 0, "cap_s": cap_s}}]
        done = [{"stay": "first", "spot": first["spot"], "was_f1": N, "f1": e},
                {"stay": "last", "spot": first["spot"], "was_f0": 0, "f0": s}]
    elif first["spot"] != "hidden" and first["f0"] == 0:        # the intro's render carries it (R205, R231)
        nxt = spans[1]
        E = first["f1"]
        e = first_end(E, nxt["f1"] if nxt["spot"] == "hidden" else E)
        if e is not None:
            was = {k: first.pop(k) for k in ("blocked_at", "leaves_for") if k in first}   # (kept for the record)
            first.update({"f1": e, "iv_cap": {"was_f1": E, "cap_s": cap_s, "floor_f": floor,
                                              **{f"was_{k}": v for k, v in was.items()}}, "leaves_for": why})
            if nxt["spot"] == "hidden":
                nxt.update({"f0": e, "iv_cap": hid("first")})
            else:
                spans.insert(1, {"spot": "hidden", "f0": e, "f1": E, "iv_cap": hid("first")})
            done.append({"stay": "first", "spot": first["spot"], "was_f1": E, "f1": e})
    last = spans[-1]                                  # up at the end: the outro's render carries it (R297)
    if (last["spot"] != "hidden" and last["f0"] > 0 and not last.get("iv_cap")
            and outro_spot in (None, last["spot"])):
        prev = spans[-2]
        F0 = last["f0"]
        p = (prev["f0"] if prev["f0"] > 0 else None) if prev["spot"] == "hidden" else F0
        s = last_start(F0, p)
        if s is not None:
            last.update({"f0": s, "iv_cap": {"was_f0": F0, "cap_s": cap_s}})
            if prev["spot"] == "hidden":
                prev.update({"f1": s, "iv_cap": hid(*(prev.get("iv_cap") or {}).get("hide_for", []), "last")})
            else:
                spans.insert(len(spans) - 1, {"spot": "hidden", "f0": F0, "f1": s, "iv_cap": hid("last")})
            done.append({"stay": "last", "spot": last["spot"], "was_f0": F0, "f0": s})
    for d in done:                                    # each stay's length before and after, for the record
        d.update({"cap_s": cap_s, "was_s": round((d["was_f1"] if d["stay"] == "first" else N - d["was_f0"]) / fps, 3),
                  "now_s": round((d["f1"] if d["stay"] == "first" else N - d["f0"]) / fps, 3)})
    return done


def carried_end_f(run_dir, plan):
    """R205: the main-body frame where the sentence the intro's render carries ends (the main body's first line's start
    plus the carry's cut, as pipeline.edit.stage measures it: the box's first stay must outlast it), from the run's
    avatar/avatar.json; None when the intro carries none or isn't registered yet."""
    p = Path(run_dir) / "avatar" / "avatar.json"
    if not p.exists():
        return None
    g = json.loads(p.read_text(encoding="utf-8")).get("graphics_alpha") or {}
    c = (g.get("opening") or {}).get("carry")
    if not c or c.get("cut_s") is None:
        return None
    first = min(n["start"] for n in plan["narration"])
    return int(math.ceil((first + c["cut_s"]) * plan["fps"] - 1e-6))


def rendered_carries(run_dir):
    """The run's intro and outro renders that carry the box's stays and aren't the still (R245): [(graphics, source)]
    for an opening with a carry, a recap with a carry_out, from avatar/avatar.json (Fable's S3: a finished video)."""
    p = Path(run_dir) / "avatar" / "avatar.json"
    g = (json.loads(p.read_text(encoding="utf-8")).get("graphics_alpha") or {}) if p.exists() else {}
    o, r = g.get("opening") or {}, g.get("recap") or {}
    out = [("opening", o.get("source"))] if o.get("carry") and o.get("source") != "still" else []
    return out + ([("recap", r.get("source"))] if r.get("carry_out") and r.get("source") != "still" else [])


def renders_cap(run_dir):
    """The cap the run's registered intro/outro renders were made with: (cap_s, plan path) from the render plan
    (pip_render's avatar_iv_plan.json in a pip_review folder) whose carries match the registered ones to a frame (the
    opening's box_until_main_s against the plan's carry box_f1, the recap's box_from_main_s against carry_out's
    box_f0); cap_s is that plan's totals.iv_cap.cap_s, 0.0 when it has none (made before R493). None when no plan
    matches (unknown). The Pivot session's find, 2026-11-06: renders made today with the cap were taken as made
    without it, so a re-placement came out uncapped and keep_rendered refused them."""
    run_dir = Path(run_dir)
    p = run_dir / "avatar" / "avatar.json"
    g = (json.loads(p.read_text(encoding="utf-8")).get("graphics_alpha") or {}) if p.exists() else {}
    o = ((g.get("opening") or {}).get("carry") or {}) if (g.get("opening") or {}).get("source") != "still" else {}
    r = ((g.get("recap") or {}).get("carry_out") or {}) if (g.get("recap") or {}).get("source") != "still" else {}
    want = [(o.get("box_until_main_s"), "carry", "box_f1"), (r.get("box_from_main_s"), "carry_out", "box_f0")]
    want = [w for w in want if w[0] is not None]
    if not want:
        return None
    plans = sorted(run_dir.glob("pip_review*/avatar_iv_plan.json"), key=lambda q: q.stat().st_mtime, reverse=True)
    for q in plans:
        try:
            d = json.loads(q.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        fps = d.get("fps") or 30.0
        if all((d.get(k) or {}).get(f) is not None and abs(d[k][f] / fps - s) <= 1.0 / fps + 1e-6 for s, k, f in want):
            return float(((d.get("totals") or {}).get("iv_cap") or {}).get("cap_s") or 0.0), q
    return None


def iv_cap_setting(run_dir, plan, given=None):
    """R493's cap for this run: (cap_s, said_f, note). given: --iv-cap as passed (None: not passed). A run whose intro
    or outro is already a render carrying the box's stays (rendered_carries) keeps the cap its renders were made with
    (renders_cap: from the matching render plan); renders whose plan isn't found are taken as made without it. Given
    a cap that differs from the renders', note says they must be made again. With the cap on, the sentence the intro
    carries must be known (carried_end_f; the stage's floor for the first stay): none stops."""
    done = rendered_carries(run_dir)
    note = None
    made = renders_cap(run_dir) if done else None
    made_cap = made[0] if made else 0.0
    if given is None:
        cap = made_cap if done else IV_STAY_MAX_S
        if done:
            note = (f"R493's cap is {'on' if cap else 'off'}, as this run's {' and '.join(k for k, _ in done)} "
                    f"({', '.join(sorted({str(v) for _, v in done}))}) were made "
                    + (f"with it ({made[1].parent.name}/{made[1].name})" if made and cap else
                       f"without it ({made[1].parent.name}/{made[1].name})" if made else
                       "without it (no render plan matches their carries)")
                    + ("" if cap else "; pass --iv-cap=4 to place for new renders"))
    else:
        cap = given
        if done and abs(cap - made_cap) > 1e-6:
            note = (f"R493's cap is {cap:g} s over renders made with {made_cap:g} s ({' and '.join(k for k, _ in done)}): "
                    "they must be rendered again from this placement's plan")
    said_f = carried_end_f(run_dir, plan)
    if cap and said_f is None:
        raise SystemExit("R493's cap needs the sentence the intro carries into the main body (R205: the box's first "
                         "stay must outlast it), and this run's avatar/avatar.json has no opening carry: register the "
                         "still (python -m pipeline.edit.still_avatar register <avatar steps.json> runs/<run_id>) or "
                         "the intro's render first, or pass --iv-cap=0 (an intro render planned with no carry, R565's placement "
                         "with no intro oval, is paid for: never register the still over it; job FC1)")
    return cap, said_f or 0, note


VOICE_ONLY_MAX_S = 60.0                                      # R510 (house): a voice-only stretch in the main body
# lasts at most about this long; the box comes back (in Avatar III) at the clearest spot within it
FILL_STAY_S = 6.0                                            # R510: the stay it adds lasts this long where clear
FILL_WHY = "R510: the presenter at least about once a minute (a stay added in a voice-only stretch)"


def fill_gaps(spans, raw, blocked, fps, busy=None, drawing=None, max_s=VOICE_ONLY_MAX_S, stay_s=FILL_STAY_S,
              first_wait_f=None):
    """R510 (David, Tableau round 3: "making sure that it's up at least once a minute seems ok"): each hidden span
    longer than max_s (the presence budget's, R493's cap's or a clear corner's lack alike) gets a stay of about
    stay_s where a corner is clear on screen (raw: blocked before the budget), at least MIN_STAY_S, with
    MIN_HIDDEN_S of voice only on each side and no fade on a drawing (T8); the spot leaving the longest voice-only
    stretch shortest, then the corner clear longest (to LONG_S), quietest, HOME's order. Repeated until none is
    over max_s or none can be placed. The budget is lifted where a stay goes (blocked[c, f0:f1] = raw's).
    spans changes in place; returns (added, warnings). first_wait_f (R565, loop build 5f, Fable's note 5 on 5d: no
    intro oval): a stay in the leading voice-only stretch (from frame 0) starts no earlier than this frame, the
    placement's own first-stay wait (first_wait_s), not MIN_HIDDEN_S from frame 0. A stay never goes where it would
    blink (check_spans' rule: out and back in at a corner clear all along): at the corner of the stay after the span
    with that corner clear between, or of the stay before likewise, unless the hide before it stays R493's (it keeps
    `iv_cap`, which check_spans exempts); a span whose only clear corner is skipped so is warned about as such (02-A,
    Journey 2, 2026-11-15: a fill at the close 2.3 s before the capped outro stay at the same corner stopped the
    chain; Fable's review M1, S1, S3)."""
    n_c, N = raw.shape
    run = np.zeros((n_c, N + 1), int)
    for f in range(N - 1, -1, -1):
        run[:, f] = np.where(raw[:, f], 0, run[:, f + 1] + 1)
    stay, want, hide = round(body_floor_s() * fps), round(stay_s * fps), round(MIN_HIDDEN_S * fps)   # R665: a fill
    fade, long_, gap = round(FADE_S * fps), round(LONG_S * fps), round(max_s * fps)    # fades in and out: its floor
    want = max(want, stay)
    drawing = np.zeros(N, bool) if drawing is None else drawing
    csum = None if busy is None else np.concatenate([np.zeros((n_c, 1)), np.cumsum(busy, axis=1)], axis=1)
    quiet = lambda i, g, e: 0.0 if csum is None else (csum[i, e] - csum[i, g]) / max(1, e - g)
    added, warns, tried = [], [], set()

    def best(h0, h1, before=None, after=None, capped=False):
        cands, skipped = [], []
        lo = max(h0 + hide, first_wait_f) if (h0 == 0 and first_wait_f) else h0 + hide
        for g in range(lo, h1 - hide - stay + 1, 3):
            if drawing[g:g + fade].any():
                continue
            for i in range(n_c):
                if run[i, g] < stay:
                    continue
                e = min(g + int(run[i, g]), g + want, h1 - hide)
                while e > g + stay and drawing[max(0, e - fade):e].any():
                    e -= 1
                if e - g < stay or drawing[max(0, e - fade):e].any():
                    continue
                if ((HOME[i] == before and not capped and not blocked[i, h0:g].any())   # a blink (check_spans) beside
                        or (HOME[i] == after and not blocked[i, e:h1].any())):   # the stay before (its hide not R493's,
                    skipped.append(HOME[i])                                      # which keeps iv_cap) or after, the
                    continue                                                     # corner clear between
                cands.append((max(g - h0, h1 - e), -min(int(run[i, g]), long_), quiet(i, g, e), i, g, e))
        return (min(cands) if cands else None), sorted(set(skipped))

    while True:
        long_hides = [(k, s) for k, s in enumerate(spans) if s["spot"] == "hidden" and s["f1"] - s["f0"] > gap
                      and (s["f0"], s["f1"]) not in tried]
        if not long_hides:
            return added, warns
        k, s = long_hides[0]
        side = lambda j: spans[j]["spot"] if 0 <= j < len(spans) and spans[j]["spot"] != "hidden" else None
        b, skipped = best(s["f0"], s["f1"], side(k - 1), side(k + 1), capped=bool(s.get("iv_cap")))
        if b is None:
            tried.add((s["f0"], s["f1"]))
            warns.append(f"R510: voice only for {(s['f1'] - s['f0']) / fps:.0f} s from {tc(s['f0'], fps)}: "
                         + (f"the only clear corner ({', '.join(SPOT_NAMES[x] for x in skipped)}) is the corner of the "
                            "stay beside it, clear all along: a stay there would blink" if skipped else
                            f"no corner is clear for {body_floor_s():g} s (R665: {R665_SHOWN_S:g} s mid-fade to mid-fade) with "
                            f"{MIN_HIDDEN_S:g} s of voice only on each side"))
            continue
        _, _, _, i, g, e = b
        new = {"spot": HOME[i], "f0": int(g), "f1": int(e), "r510": FILL_WHY}
        rest = {kk: v for kk, v in s.items() if kk not in ("f0", "f1", "iv_cap", "corners")}   # (Fable P3: the
        # second half isn't the capped stay's hide, and its corners are explained at its own start by no one)
        spans[k:k + 1] = [dict(s, f1=int(g)), new, dict(rest, f0=int(e), f1=s["f1"])]
        blocked[i, g:e] = raw[i, g:e]
        added.append({"spot": HOME[i], "f0": int(g), "f1": int(e), "start_tc": tc(g, fps), "end_tc": tc(e, fps)})


FIRST_STAY = "; the first stay "                  # R565's warning, then where its first stay fades in


def first_stay_said(spans, fps):
    """Where R565's warning says the first stay fades in, from the spans as they are: main says it again after
    quiet_tails and r665_fix, which can start that stay earlier (R675 (2); R108 review F5)."""
    nxt = next((s for s in spans if s["spot"] != "hidden"), None)
    return (f"fades in at the {SPOT_NAMES[nxt['spot']]} at {tc(nxt['f0'], fps)}" if nxt else
            "never comes (no corner clear for MIN_STAY_S anywhere)")


def refresh_fills(fills, spans, fps):
    """R510's added stays (fill_gaps' record) as the spans end: quiet_tails and r665_fix run after fill_gaps and can
    start one earlier, end it sooner or drop it (R675 (2); R108 review F5). Changes fills in place."""
    for a in fills:
        s = next((s for s in spans if s.get("r510") and s["spot"] == a["spot"] and s["f0"] < a["f1"]
                  and a["f0"] < s["f1"]), None)
        if s is None:
            a["dropped"] = R665_DROP_WHY
            continue
        a.update(f0=s["f0"], f1=s["f1"], start_tc=tc(s["f0"], fps), end_tc=tc(s["f1"], fps))


def placement(blocked, why, fps, busy=None, drawing=None, budget=None, said_f=0, iv_cap_s=IV_STAY_MAX_S, caps=None,
              max_voice_only_s=0.0, fills=None, no_oval=None, first_wait_s=None):
    """The spans with R231's hand-overs: the box is up from frame 0 at the corner picked there (the intro's oval lands
    on it); the outro's oval takes over in the last OUTRO_S at the corner the box is at just before (else the intro's)
    if clear then (outro_block). The outro's spot is chosen on what the screen shows, before any budget, so it always
    has one (its oval appears whether the box is up or not). budget[c, f]: frames a presence budget keeps the box off
    though nothing is in the way (budget_mask). blocked and why are changed in place (the outro's block, the budget).
    R493: then the stays the intro's and outro's Avatar IV renders carry are cut to about iv_cap_s (iv_caps; said_f:
    the main-body frame where the sentence the intro carries ends, R205); what they changed is added to the list caps
    when one is given. R510 (max_voice_only_s, 0: off): then each voice-only stretch longer than that gets a stay
    where a corner is clear (fill_gaps), added to the list fills when one is given. Returns (spans, intro_spot,
    outro_spot, warnings).
    R565 (loop build 5d; no_oval None: the switch, no_oval_ok): where no corner is clear at the first frame, intro_spot
    is None and the box starts voice only (place's no_oval; its first stay, and R510's fill in that leading stretch,
    wait first_wait_s, default MIN_HIDDEN_S; main passes first_wait_s(), the opening card's end plus a fade);
    where none is clear in the last OUTRO_S, outro_spot is None and every corner is kept clear there (the box leaves
    before them with its fade). The stage reads both as "no oval" (pipeline.edit.stage.plan_quick); a warning says
    each. Switch off: both stop, as before."""
    N = blocked.shape[1]
    no_oval = no_oval_ok() if no_oval is None else no_oval
    wait_f = None if first_wait_s is None else round(first_wait_s * fps)
    raw = blocked.copy()                                 # R510: what the screen blocks, before any budget
    raw_screen = raw.copy()                              # (5f: before the outro's block too, for note 6's warning)
    trial = place(blocked if budget is None else blocked | budget, why, fps, busy, drawing, up_at_start=True,
                  no_oval=no_oval, first_wait_f=wait_f)
    intro_spot = trial[0]["spot"] if trial[0]["spot"] != "hidden" else None
    pre = N - round(OUTRO_S * fps) - 1                   # a box already up there before the outro stays up (Fable,
    up = next((s["spot"] for s in trial if s["spot"] != "hidden" and s["f0"] <= pre < s["f1"]), None)   # round 6)
    outro_spot = outro_block(blocked, why, fps, prefer=[up, intro_spot])
    if outro_spot is None and not no_oval:
        raise SystemExit("no corner is clear in the main body's last OUTRO_S for the outro's oval (R231)")
    if budget is not None:
        for i in range(len(HOME)):
            for fr in np.flatnonzero(budget[i] & ~blocked[i]):
                why[i].setdefault(int(fr), BUDGET_WHY)
        blocked |= budget
    spans = place(blocked, why, fps, busy, drawing, up_at_start=True, no_oval=no_oval, first_wait_f=wait_f)
    final_up = next((s["spot"] for s in spans if s["spot"] != "hidden" and s["f0"] <= pre < s["f1"]), None)
    warnings = ([f"the box is at {final_up} just before the outro, the trial had {up}: the outro's spot ({outro_spot}) "
                 "came from the trial (Fable, round 6)"] if final_up != up and final_up is not None else [])
    if (spans[0]["spot"] if spans[0]["spot"] != "hidden" else None) != intro_spot:
        raise SystemExit(f"the box starts at {spans[0]['spot']}, not {intro_spot} (the outro's block moved it)")
    done = iv_caps(spans, fps, drawing, said_f, iv_cap_s, outro_spot)    # R493: the IV-carried stays, about 4 s
    if caps is not None:
        caps.extend(done)
    if max_voice_only_s:                                 # R510: the presenter at least about once a minute
        raw |= blocked & ~(budget if budget is not None else np.zeros_like(blocked))   # the outro's block too
        got, warns = fill_gaps(spans, raw, blocked, fps, busy, drawing, max_voice_only_s,
                               first_wait_f=wait_f if intro_spot is None else None)   # (5f: note 5)
        warnings += warns
        if fills is not None:
            fills.extend(got)
    if intro_spot is None:                               # R565 (loop build 5d): said, in the spans and the warnings
        spans[0]["no_oval"] = NO_OVAL_INTRO
        # loop build 5f (Fable's note 6 on 5d): presence() opens its first window at frame 0, at least MIN_STAY_S and
        # both fades long, so its budget alone can't leave frame 0 with no corner; were one ever to, say so
        stay_f = round(MIN_STAY_S * fps)
        by_budget = budget is not None and any(not raw_screen[i, :stay_f].any() for i in range(len(HOME)))
        warnings.append((NO_OVAL_INTRO.replace("no corner is clear", "the presence budget keeps every corner clear")
                         if by_budget else NO_OVAL_INTRO) + FIRST_STAY + first_stay_said(spans, fps))
    if outro_spot is None:
        spans[-1]["no_oval"] = NO_OVAL_OUTRO
        warnings.append(NO_OVAL_OUTRO)
    return spans, intro_spot, outro_spot, warnings


# --------------------------------------------------------------------------- R565: the oval's corner, in the precheck
def plan_blocked(plan, N, extra=(), named=(), cards=()):
    """blocked[c, f], why: blocked_frames' measure from the plan alone, before the layers and any render (R565's
    precheck, loop build 5b): the captions where the planner placed them (checks.cue_box), the marks, click targets,
    rings and wholes (src_obstacles), the named boxes (named: check_named's [(t0, t1, screen box, term, step)]), the
    exercise's keep-clear items (extra), the address bar at full frame, and the pointer where it stays. Not in it: the
    overlay cards unless given (cards: the overlay round's picked layers, timed, loop build 5c; without them a corner
    found clear here can still be taken by a card, which the oval scan reads after the render)."""
    from pipeline.edit import checks as ck
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    C = corners(W, H)
    blocked = np.zeros((len(HOME), N), bool)
    why = [dict() for _ in HOME]
    cams = [cam.cam_at(plan["camera"], f / fps, W, H) for f in range(N)]
    frees = free_windows(extra, fps)

    def mark(f0, f1, box_at, what, free=None):
        for fr in range(max(0, f0), min(N, f1)):
            b = box_at(fr)
            for i, k in enumerate(HOME):
                if free and any(a <= fr < z for a, z in free.get(k, ())):
                    continue
                if touches(C[k], b):
                    blocked[i, fr] = True
                    why[i].setdefault(fr, what)

    def mapped(b):
        def at(fr):
            s, x, y = cams[fr]
            return ((b[0] - x) * s + W / 2, (b[1] - y) * s + H / 2, (b[2] - x) * s + W / 2, (b[3] - y) * s + H / 2)
        return at

    style = dict(plan["settings"]["captions"], **(plan.get("captions") or {}).get("style", {}))
    cues = (plan.get("captions") or {}).get("cues") or []
    for c in cues:
        b = ck.cue_box(c, style)
        mark(int(round(c["start"] * fps)), int(round(c["end"] * fps)), lambda fr, b=b: b,
             f"the caption \"{short(c['text'])}\"")
    for f0, f1, b, what in src_obstacles(plan, fps, [c["start"] for c in cues]):
        mark(f0, f1, mapped(b), what, frees if what.startswith(WHOLE_WHAT) else None)
    for a, b_, box, term, _step in named or ():
        mark(int(round(a * fps)), int(round(b_ * fps)) + 1, lambda fr, box=box: box,
             f"\"{term}\" (named in the narration)")
    for k in extra:
        if k.get("free"):                                # F5: a corner a whole leaves free, no box (free_windows)
            continue
        mark(int(round((k["t0"] - 2 * FADE_S) * fps)), int(round(k["t1"] * fps)) + 1, mapped(k["box_src"]), k["what"])
    opening = opening_of(cards)            # loop build 5d (Fable's finding 1 on 5c): the opening chapter card is
    #                                         exempt, as blocked_frames exempts it (opening_card)
    for ly in cards:                                  # loop build 5c (5b review): the overlay round's picked cards,
        if ly.get("t0") is None or ly.get("t1") is None or ly is opening:   # where they sit on the screen
            continue                                  # (checks.overlay_screen_box)
        mark(int(round((ly["t0"] - 2 * FADE_S) * fps)), int(round(ly["t1"] * fps)) + 1,
             lambda fr, ly=ly: ck.overlay_screen_box(ly, plan, fr / fps), f"the overlay card {ly.get('id', '?')}")
    for fr in range(N):
        if cams[fr][0] <= FULL_FRAME_MAX:
            mark(fr, fr + 1, mapped(ADDRESS_SRC), "the browser's address bar (full frame)")
    moves = sorted(plan["cursor"]["moves"], key=lambda m: m["t0"])
    hidden = [(h[0], h[1]) if isinstance(h, (list, tuple)) else (h["t0"], h["t1"])
              for h in plan["cursor"].get("hidden") or []]
    stay = round(((plan["settings"].get("captions") or {}).get("cursor_stay_s") or POINTER_STAY_S) * fps)
    near = np.zeros((len(HOME), N), bool)
    for fr in range(N if moves else 0):
        t = fr / fps
        if not any(a <= t < b for a, b in hidden):
            x, y = pointer_at(moves, t)
            b = mapped((x + POINTER_SRC[0], y + POINTER_SRC[1], x + POINTER_SRC[2], y + POINTER_SRC[3]))(fr)
            for i, k in enumerate(HOME):
                near[i, fr] = touches(C[k], b)
    for i in range(len(HOME)):                           # as blocked_frames: a pointer passing by doesn't count
        fr = 0
        while fr < N:
            if not near[i, fr]:
                fr += 1
                continue
            e = fr
            while e < N and near[i, e]:
                e += 1
            if e - fr >= stay:
                for g in range(fr, e):
                    blocked[i, g] = True
                    why[i].setdefault(g, "the pointer")
            fr = e
    return blocked, why


MOVE_RING_SOLID = {"grey": (10, 5), "orange": (40, 3)}   # the final's scan's own solid test per colour: (tolerance in
                                                         # levels, block in px) (final_quick.scan's look, _solid)
MOVE_RING_STOP = ("orange",)  # R625 (A3): the colours that stop a stay over a camera move. Mark orange (a page's dot, a
                              # mark's stroke): every such frame in the finals on disk failed the scan, its recording
                              # unable to clear it mid-move (05-B final_remotion_r1: 10 frames, 01-B final_remotion_r1:
                              # 8, Themes final_remotion_r3: 10). Caption grey is listed: the mid-move frames on disk
                              # were a dialog's flat shade the scan cleared (Athena final_remotion_r4: 19)
MOVE_RING_STOP_PX = 100       # R625 (A3): and only over this many px in its worst frame (5 times the scan's flag, 20):
                              # the failed finals' worst frames held 679 (Themes r3), 1138 (05-B r1) and 1446 (01-B r1);
                              # Table Calcs' pip_review_r9 held 30 in two frames, which its final r9's scan never
                              # flagged (the export's blur mid-move thins a small dot)
RING_FLAG_PX = 20             # final_quick.RING_MIN_PX, the scan's flag (named here for the line's words)
NO_BODY_STAY = ("R625 (A3): no oval stay in the main body{only}: the final's mix check listens to one "
                "(final_quick.mix_spans) and crashed 04-C's final_remotion_r1 after its render; free a corner for "
                f"{MIN_STAY_S:g} s somewhere (pip_keep_clear.json's free windows, a presence moment, a whole off a corner)")


def camera_moves(keys):
    """The camera's moves: (t0, t1) in edit seconds for each two keys in a row whose views differ."""
    keys = sorted(keys or [], key=lambda k: k["t"])
    return [(a["t"], b["t"]) for a, b in zip(keys, keys[1:])
            if b["t"] > a["t"] and (a["s"], a["x"], a["y"]) != (b["s"], b["x"], b["y"])]


def body_stays(spans):
    """The stays in the main body: shown, and not the intro's carried first stay at frame 0 (R231)."""
    return [s for s in spans if s["spot"] != "hidden" and s["f0"] > 0]


def run_passed(run_dir, plan):
    """Whether David passed the plan's video (named_area.approved_run); a tracker that can't be read: not passed (the
    stop stands)."""
    from pipeline.edit import named_area
    try:
        return bool(named_area.approved_run(plan.get("run_id") or (Path(run_dir).name if run_dir else "")))
    except Exception:                                     # noqa: BLE001
        return False


def long_first_stay(spans, fps):
    """A first stay that runs on past the intro render's carry by a whole stay: it covers the body (the real placement
    cuts it there, iv_caps, and places the rest; with --iv-cap=0 it stays up), so the mix check has a stay."""
    first = spans[0] if spans and spans[0]["spot"] != "hidden" else None
    return first is not None and first["f1"] - first["f0"] >= round((IV_STAY_MAX_S + MIN_STAY_S) * fps)


def no_body_stay(spans, fps):
    """R625 (A3): NO_BODY_STAY's line when spans have no stay in the main body (04-C's round 1: one stay, the intro's
    carry to 00:00:04:06, then voice only for 379 s), else None."""
    if body_stays(spans):
        return None
    first = next((s for s in spans if s["spot"] != "hidden"), None)
    return NO_BODY_STAY.format(only=f" (only the intro's carried stay, to {tc(first['f1'], fps)})" if first else "")


def move_ring(run_dir, plan, spans, N):
    """R625 (A3; 05-B's final r1 failed its scan on a stay over a zoom): each stay at full opacity (its fades left out,
    as the final's scan reads it) against the camera's moves. At each frame inside a move: the ring the scan reads
    (final_quick._ring, RING_PX outside the oval) as the final shows it, from the run's recording through Premiere's
    keys (final_remotion.premiere_camera, what both finals play: 05-B's, 04-E's and Athena's exports matched it to 2 to
    3 levels a pixel mid-move, the plan's own keys only to 9) on Premiere's frames (premiere_segments), a highlight's
    dim applied (final_quick.Recording); and in it the scan's solid caption grey and mark orange (MOVE_RING_SOLID).
    More than final_quick.RING_MIN_PX of either is a frame the scan flags. It clears a still frame by the recording,
    but not mark orange mid-move (MOVE_RING_STOP).

    Returns (found, None): one entry per stay, move and colour with flagged frames, {"spot", "f0", "f1" (the stay's
    frames), "t0", "t1" (the move's seconds), "colour", "frames" (flagged), "first" (its first flagged frame), "px"
    (the most in a frame), "box_src" (the flagged pixels' bounds in recording px, for a keep-clear item)}; or ([], why)
    when it can't run (no recording)."""
    from pipeline.edit.ppro import final_quick as fq       # (it imports this module: here, not at the top)
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    fade = round(FADE_S * fps)
    moves = camera_moves(plan.get("camera"))
    todo = []
    for s in spans:
        if s["spot"] == "hidden":
            continue
        a = s["f0"] + (fade if s["f0"] > 0 else 0)
        b = s["f1"] - (fade if s["f1"] < N else 0)
        for t0, t1 in moves:                               # the frames strictly inside the move
            todo += [(f, s, t0, t1) for f in range(max(a, math.floor(t0 * fps) + 1), min(b, math.ceil(t1 * fps)))]
    if not todo:
        return [], None
    raw = Path(run_dir) / plan.get("video", "raw.mp4")
    if not raw.exists():
        return [], f"no recording at {raw}"
    rec = fq.Recording(plan, fq._raw_seq(raw, fps), 0, 0, N, fps, W, H)
    last = rec.raw.frames - 1
    ring = fq._ring()
    yy, xx = np.mgrid[0:ring.shape[0], 0:ring.shape[1]]
    rgb = {"grey": fq.CAPTION_GREY, "orange": fq.ACCENT}
    C = corners(W, H)
    found = {}
    for i in range(0, len(todo), fq.RING_DECODE_CHUNK):
        part = todo[i:i + fq.RING_DECODE_CHUNK]
        pics = rec.raw.frames_at([rec.src_frame(f) for f, _, _, _ in part])
        for f, s, t0, t1 in part:
            img = pics[min(max(rec.src_frame(f), 0), last)]
            cx, cy = C[s["spot"]]
            bx, by = cx - OVAL_W // 2 - fq.RING_PX, cy - OVAL_H // 2 - fq.RING_PX
            sc, x, y = cam.cam_at(rec.keys, f / fps, W, H)
            sx = np.clip(np.floor(x + (bx + xx + 0.5 - W / 2) / sc), 0, img.shape[1] - 1).astype(int)
            sy = np.clip(np.floor(y + (by + yy + 0.5 - H / 2) / sc), 0, img.shape[0] - 1).astype(int)
            band = np.clip(np.round(img[sy, sx] * rec._dimmed(f / fps, sx, sy)[..., None]), 0, 255).astype(np.uint8)
            for colour, (tol, k) in MOVE_RING_SOLID.items():
                m = fq._solid(band, rgb[colour], tol, k) & ring
                n = int(m.sum())
                if n <= fq.RING_MIN_PX:
                    continue
                g = found.setdefault((s["f0"], t0, colour), {
                    "spot": s["spot"], "f0": s["f0"], "f1": s["f1"], "t0": t0, "t1": t1, "colour": colour,
                    "frames": 0, "first": f, "px": 0, "box_src": [W * 10, H * 10, -1, -1]})
                g["frames"], g["px"] = g["frames"] + 1, max(g["px"], n)
                bs = g["box_src"]
                g["box_src"] = [min(bs[0], int(sx[m].min())), min(bs[1], int(sy[m].min())),
                                max(bs[2], int(sx[m].max()) + 1), max(bs[3], int(sy[m].max()) + 1)]
    return sorted(found.values(), key=lambda g: (g["f0"], g["t0"], g["colour"])), None


def move_ring_stops(g):
    """Whether a move_ring entry is one the final's scan fails: mark orange (MOVE_RING_STOP) over MOVE_RING_STOP_PX in
    its worst frame."""
    return g["colour"] in MOVE_RING_STOP and g["px"] > MOVE_RING_STOP_PX


def move_ring_line(g, fps):
    """One move_ring entry as the line a stop or the list shows, with the keep-clear item that keeps the box off it."""
    item = {"what": f"{'mark orange' if g['colour'] == 'orange' else 'caption grey'} under the oval's ring in the "
                    "camera's move", "box_src": g["box_src"], "t0": round(g["t0"], 3), "t1": round(g["t1"], 3)}
    what = ("mark orange (a dot or a stroke on the page)" if g["colour"] == "orange"
            else "caption grey (a shade or a dark fill)")
    if move_ring_stops(g):
        verdict = "the final's scan can't clear it while the picture moves (05-B's final r1); keep the box off the move, "
    elif g["colour"] in MOVE_RING_STOP:
        verdict = (f"under {MOVE_RING_STOP_PX} px a frame, which the export's blur mid-move takes under the scan's "
                   f"{RING_FLAG_PX} (listed); if the scan stops on it, ")
    else:
        verdict = "the scan has cleared such grey mid-move (listed); if it stops on it, "
    return (f"{tc(g['first'], fps)} R625 (A3): the oval's {SPOT_NAMES[g['spot']]} stay ({tc(g['f0'], fps)} to "
            f"{tc(g['f1'], fps)}) is up through the camera's move {tc(round(g['t0'] * fps), fps)} to "
            f"{tc(round(g['t1'] * fps), fps)}, and the recording puts the page's {what} under its ring "
            f"({g['frames']} frames, up to {g['px']} px): {verdict}e.g. pip_keep_clear.json's item {json.dumps(item)}")


def move_ring_problems(run_dir, plan, spans, N, warnings):
    """R625 (A3) in the placement (main): move_ring on the placed stays. Mark orange (MOVE_RING_STOP) is a problem,
    so the round stops here, before the final's render (05-B's final r1, $0.29 and a round); on a video David passed
    (named_area.approved_run) it is a warning, as the other R625 stops are listed there. Caption grey, and a test that
    can't run, are warnings."""
    fps = plan["fps"]
    passed = run_passed(run_dir, plan)
    moved, why_not = move_ring(run_dir, plan, spans, N)
    if why_not:
        warnings.append(f"R625 (A3) not run: the oval's stays against the camera's moves: {why_not}")
    bad = []
    for g in moved:
        line = move_ring_line(g, fps)
        if move_ring_stops(g) and not passed:
            bad.append(line)
        else:
            warnings.append(line + (" (a video David passed: listed)" if move_ring_stops(g) else ""))
    return bad


def precheck_corners(plan, ex_dir=None, named=(), max_s=VOICE_ONLY_MAX_S, cards=(), run_dir=None):
    """R565 and X6 (loop build 5b): before any render, from the plan alone (plan_blocked, with the exercise's
    pip_keep_clear.json), every moment the oval needs a corner that none keeps clear: {"stops", "listed", "tracker",
    "stays"}.
      - the main body's first frame (R231: the intro's oval lands on a corner there and stays MIN_STAY_S): with build
        5c on, listed with the tracker's line (loop build 5d: the stage hands over without an oval there, the intro's
        avatar fading out); else a stop, as pip.place stops with the switch off;
      - the outro's oval in the body's last OUTRO_S (R231, R232): the same (the outro's stage fades in from nothing);
    The overlay cards (cards) leave out the opening chapter card, as blocked_frames does (the intro's oval sits on it,
    R231; Fable's finding 1 on build 5c).
      - each voice-only stretch longer than max_s (R510's ceiling) where no corner stays clear for a body stay's
        floor (body_floor_s, R665's 5 s mid-fade to mid-fade: R510's gap fill finds no place, or r665_fix drops the
        one it placed and joins it to the voice only beside it; job U5's proposal, pinned by job V2): listed; per
        R565 no stay is placed there, never one moved onto content, and
        "tracker" is the one line for the video's tracker row (None when there is none).
    "no_oval" (loop build 5f): {"intro", "outro"}, True at an end no corner is clear at (the stage's dry plan takes
    them, stage.precheck_quick).
    R625 (A3): a placement with no stay in the main body (body_stays: only the intro's carried one, or none) is a
    stop, as the final's mix check can't run without one (04-C's round 1); "body_stays" counts them. With run_dir (the
    run, for its recording), the dry stays are tested against the camera's moves (move_ring) and listed: the stop is
    the placement's own (main), on the real stays, before any final. A plan without its frames (fps,
    durationInFrames) is not tested: listed as not run."""
    if not plan.get("fps") or not plan.get("durationInFrames"):   # (test_stage_precheck_r366: a plan of {})
        return {"stops": [], "listed": ["X6 (R565) not run: the plan has no frames (fps, durationInFrames)"],
                "tracker": None, "stays": 0, "body_stays": 0, "no_oval": {"intro": False, "outro": False}}
    fps, N = plan["fps"], int(plan["durationInFrames"])
    kc = Path(ex_dir) / "pip_keep_clear.json" if ex_dir else None
    extra = keep_clear(kc) if kc and kc.exists() else []
    blocked, why = plan_blocked(plan, N, extra, named, cards)   # cards: the picked overlay cards (loop build 5c)
    stay = round(MIN_STAY_S * fps)
    run = np.zeros((len(HOME), N + 1), int)
    for f in range(N - 1, -1, -1):
        run[:, f] = np.where(blocked[:, f], 0, run[:, f + 1] + 1)
    say = lambda i, f: why[i].get(f, f"clear for only {run[i, f] / fps:.1f} s")
    stops, listed, ends = [], [], []
    from pipeline.edit import zoom as _z
    soft = _z.b5c_on()                                # loop build 5c (R565, the dispatcher's reading: "no presenter
    first = bool(run[:, 0].max() >= stay)             # oval is placed"): the first frame and the outro are listed
    if not first:                                     # with the tracker's line, not stopped
        (listed if soft else stops).append(
            f"{tc(0, fps)} X6 (R231, R565): no corner stays clear for {MIN_STAY_S:g} s from the main body's "
            "first frame, where the intro's oval lands: "
            + "; ".join(f"{SPOT_NAMES[k]}: {say(i, 0)}" for i, k in enumerate(HOME))
            + (" (no oval there: the intro's avatar fades out where it would zoom down, and the main body starts "
               "voice only; loop build 5d)" if soft else
               " (keep one corner clear there: the first step's whole or box off a corner)"))
        ends.append("the first frame")
    a = N - round(OUTRO_S * fps)
    if not any(not blocked[i, a:N].any() for i in range(len(HOME))):
        firsts = {i: next(f for f in range(a, N) if blocked[i, f]) for i in range(len(HOME))}
        (listed if soft else stops).append(
            f"{tc(a, fps)} X6 (R231, R565): no corner is clear in the main body's last {OUTRO_S:g} s for the "
            "outro's oval: " + "; ".join(f"{SPOT_NAMES[k]}: {why[i].get(firsts[i], '?')}"
                                         for i, k in enumerate(HOME))
            + (" (no oval there: the box leaves before it with its fade, and the outro's stage fades in from "
               "nothing; loop build 5d)" if soft else
               " (keep one corner clear in the last line: a zoom none or its whole off a corner)"))
        ends.append(f"the outro's last {OUTRO_S:g} s")
    # loop build 5f (Fable's finding 3 on 5d): the ends with no corner, for the stage's dry plan (precheck_quick):
    # the placement gives a null spot there whenever the switch is on (no_oval_ok), listed or a stop alike
    no_oval = {"intro": "the first frame" in ends, "outro": f"the outro's last {OUTRO_S:g} s" in ends}
    drawing = drawing_frames(plan, N)
    try:
        # loop build 5f (finding 1 and note 5 on 5d): with no oval at the first frame (switch on), the first stay
        # waits as the placement's does (first_wait_s), in place and in R510's fill
        wait_f = round(first_wait_s(opening_of(cards)) * fps) if (soft and not first) else None
        spans = place(blocked.copy(), [dict(w) for w in why], fps, drawing=drawing,
                      up_at_start=first or wait_f is not None, no_oval=wait_f is not None, first_wait_f=wait_f)
    except SystemExit as e:                           # (first was checked above)
        return {"stops": stops + [str(e)], "listed": listed, "tracker": None, "stays": 0, "body_stays": 0,
                "no_oval": no_oval}
    fill_gaps(spans, blocked.copy(), blocked.copy(), fps, drawing=drawing, max_s=max_s, first_wait_f=wait_f)
    r665_fix(spans, blocked, drawing, fps, first_wait_f=wait_f)    # R665: as the placement does (its guard)
    for s, floor in r665_short(spans, fps, N):        # R665: a stay under its 5.3 s span stops (listed on a video
        line = f"{tc(s['f0'], fps)} X6 {r665_line(s, fps, floor)}"   # David passed, as R625's A3 is)
        if run_passed(run_dir, plan):
            listed.append(line + " (a video David passed: listed)")
        else:
            stops.append(line)
    # R625 (A3): the final's mix check needs a stay in the body. A first stay that runs on past the intro render's
    # carry by a whole stay counts: the real placement cuts it there (iv_caps) and places the rest (R510's fill, the
    # presence moments), where this dry one, without the cut, keeps it up
    none = None if long_first_stay(spans, fps) else no_body_stay(spans, fps)
    if none and run_passed(run_dir, plan):            # R108 review B2a, S1: listed on a video David passed
        listed.append(f"{tc(0, fps)} X6 {none} (a video David passed: listed)")
    elif none:
        stops.append(f"{tc(0, fps)} X6 {none}")
    if run_dir is not None:                           # R625 (A3): the dry stays over the camera's moves, listed
        moved, why_not = move_ring(run_dir, plan, spans, N)
        listed += [f"dry placement (the pip step stops on its own stays): {move_ring_line(g, fps)}" for g in moved]
        if why_not:
            listed.append(f"R625 (A3) not run: the oval's stays against the camera's moves: {why_not}")
    gaps = [s for s in spans if s["spot"] == "hidden" and (s["f1"] - s["f0"]) > round(max_s * fps)]
    for s in gaps:
        listed.append(f"{tc(s['f0'], fps)} X6 (R565, R665): voice only {(s['f1'] - s['f0']) / fps:.0f} s, to "
                      f"{tc(s['f1'], fps)}: no corner stays clear for {body_floor_s():g} s (R665: {R665_SHOWN_S:g} s "
                      f"mid-fade to mid-fade) with {MIN_HIDDEN_S:g} s of voice only on each side, so no oval is placed there (none "
                      "moved onto content, none shorter)")
    parts = [f"{tc(s['f0'], fps)[:8]} to {tc(s['f1'], fps)[:8]} ({(s['f1'] - s['f0']) / fps:.0f} s)" for s in gaps]
    parts += ends if soft else []
    instead = [w for w, e in (("the intro's avatar fades out instead of zooming down into it", "the first frame"),
                              ("the outro's stage fades in instead of growing out of it", f"the outro's last {OUTRO_S:g} s"))
               if soft and e in ends]                 # loop build 5d: what the stage does there instead
    tracker = ("X6 (R565): no oval " + ", ".join(parts) + f": no corner clear long enough (a stay {body_floor_s():g} s, the intro's and outro's oval {MIN_STAY_S:g} s)"
               + (f" ({'; '.join(instead)})" if instead else "")) if parts else None
    return {"stops": stops, "listed": listed, "tracker": tracker,
            "stays": sum(1 for s in spans if s["spot"] != "hidden"), "body_stays": len(body_stays(spans)),
            "no_oval": no_oval}


R665_DROP_WHY = "R665: voice only, where a stay could not last its floor (5 s mid-fade to mid-fade) with its corner clear"


def r665_grow(spans, k, blocked, drawing, fps, first_wait_f=None):
    """R665 with R675 (2)'s order, for the body stay spans[k] (a span on either side): (g, e), the first frame and the
    frame after the last of the least change that reaches its floor (stay_floor_f) with its corner clear (blocked[c, f]
    False): starting earlier first, ending later only by what starting earlier can't reach, then the least added; into
    the voice-only stretch on either side, which keeps MIN_HIDDEN_S (the leading one from frame 0 keeps first_wait_f,
    the placement's own first wait), never into another stay (a move: no earlier, no later), with no fade on a drawing
    (T8). None where it can't. Changes nothing (r665_fix and quiet_tails apply it)."""
    s = spans[k]
    N = spans[-1]["f1"]
    fade, hide = round(FADE_S * fps), round(MIN_HIDDEN_S * fps)
    drawing = np.zeros(N, bool) if drawing is None else drawing
    fade_in_ok = lambda x: x <= 0 or not drawing[x:x + fade].any()
    fade_out_ok = lambda x: x >= N or not drawing[max(0, x - fade):x].any()
    c = HOME.index(s["spot"])
    f0, f1 = s["f0"], s["f1"]
    prev, nxt = spans[k - 1], spans[k + 1]          # (a body stay has a span on either side)
    if prev["spot"] != "hidden":
        lo = f0                                     # a move: no earlier
    elif prev["f0"] == 0:                           # the leading voice-only stretch (R565): the first wait
        lo = min(f0, max(1, first_wait_f if first_wait_f is not None else hide))
    else:
        lo = min(f0, prev["f0"] + hide)
    hi = f1 if nxt["spot"] != "hidden" else max(f1, nxt["f1"] - hide)   # a move: no later
    a = f0                                          # the earliest frame the corner is clear back from f0
    while a > lo and not blocked[c, a - 1]:
        a -= 1
    b = f1                                          # the frame after the last clear one on from f1
    while b < hi and not blocked[c, b]:
        b += 1
    best = None
    for e in range(f1, b + 1):
        if not fade_out_ok(e):
            continue
        for g in range(f0, a - 1, -1):
            if e - g >= stay_floor_f(g, e, N, fps) and fade_in_ok(g):
                cand = (e - f1, e - g, e, g)        # R675 (2): the least ending later first (none where starting
                best = cand if best is None or cand < best else best   # earlier alone reaches the floor: R299,
                break                               # the oval leaves before the idle mouth), then the least added
    return None if best is None else (best[3], best[2])


def r665_fix(spans, blocked, drawing, fps, first_wait_f=None):
    """R665 (David, 2026-12-04: "We should not show the avatar if it can't display for at least five seconds. ... if it
    can display for five seconds, great, and I think it probably can if we bring it up earlier. We could also maybe hold
    it on the screen a little bit longer"): each shown stay shorter than its floor (stay_floor_f) is lengthened where its
    corner stays clear (blocked[c, f] False): it starts earlier first, and ends later only by what starting earlier
    can't reach (R675 (2), David 2026-12-04: R665's order against R299's fade before the idle mouth; was: the least
    frames added, ending later preferred), into the voice-only stretch beside it, which keeps MIN_HIDDEN_S (the leading one
    from frame 0 keeps first_wait_f, the placement's own first wait), never into another stay, with no fade on a drawing
    (T8; the search: r665_grow). A stay that can't is dropped: voice only there, even where that leaves the presenter
    away past R510's minute; a drop that would leave the box out and back in at a corner clear all along joins the
    stays on either side.
    place, fill_gaps and quiet_tails already keep to the floor, so this is the guard for anything else that shortens a
    stay. spans change in place; returns [{"spot", "did": "lengthened"|"dropped"|"joined", "was_f0", "was_f1", "f0",
    "f1"}]."""
    if not spans:
        return []
    N = spans[-1]["f1"]
    done = []
    k = 0
    while k < len(spans):
        s = spans[k]
        if (s["spot"] == "hidden" or s["f0"] <= 0 or s["f1"] >= N   # (the intro's carried stay and the one into
                or s["f1"] - s["f0"] >= stay_floor_f(s["f0"], s["f1"], N, fps)):   # the outro: check_spans' alone)
            k += 1
            continue
        f0, f1 = s["f0"], s["f1"]
        prev, nxt = spans[k - 1], spans[k + 1]          # (a body stay has a span on either side)
        best = r665_grow(spans, k, blocked, drawing, fps, first_wait_f)
        if best is not None:
            g, e = best
            s.update({"f0": g, "f1": e, "r665": {"was_f0": f0, "was_f1": f1, "did": "lengthened"}})
            prev["f1"] = g
            nxt["f0"] = e
            done.append({"spot": s["spot"], "did": "lengthened", "was_f0": f0, "was_f1": f1, "f0": g, "f1": e})
            k += 1
            continue
        hid = {"spot": "hidden", "f0": f0, "f1": f1, "r665": R665_DROP_WHY}
        group = [hid]                                   # the drop, joined with the voice-only stretches beside it
        j0, j1 = k, k + 1
        if prev["spot"] == "hidden":
            group.insert(0, prev)
            j0 = k - 1
        if nxt["spot"] == "hidden":
            group.append(nxt)
            j1 = k + 2
        merged = {**group[0], "f0": group[0]["f0"], "f1": group[-1]["f1"], "r665": R665_DROP_WHY}
        if any(h.get("iv_cap") for h in group) and not merged.get("iv_cap"):
            merged["iv_cap"] = next(h["iv_cap"] for h in group if h.get("iv_cap"))
        spans[j0:j1] = [merged]
        done.append({"spot": s["spot"], "did": "dropped", "was_f0": f0, "was_f1": f1, "f0": f0, "f1": f0})
        i = spans.index(merged)
        before = spans[i - 1] if i else None
        after = spans[i + 1] if i + 1 < len(spans) else None
        if (before and after and before["spot"] == after["spot"] != "hidden" and not merged.get("iv_cap")
                and not blocked[HOME.index(before["spot"]), merged["f0"]:merged["f1"]].any()):
            was = (before["f0"], before["f1"])          # a blink (check_spans): one stay through, its corner clear
            before["f1"] = after["f1"]
            for key in ("leaves_for", "blocked_at", "quiet_tail"):
                before.pop(key, None)
                if key in after:
                    before[key] = after[key]
            before["r665"] = {"was_f0": was[0], "was_f1": was[1], "did": "joined"}
            spans[i:i + 2] = []
            done.append({"spot": before["spot"], "did": "joined", "was_f0": was[0], "was_f1": was[1],
                         "f0": before["f0"], "f1": before["f1"]})
            k = max(0, i - 1)
        else:
            k = max(0, i - 1)
    return done


def summarize(spans, fps, N):
    shown = sum(s["f1"] - s["f0"] for s in spans if s["spot"] != "hidden")
    hides = [s for s in spans if s["spot"] == "hidden" and s["f0"] > 0 and s["f1"] < N]
    moves = sum(1 for a, b in zip(spans, spans[1:]) if a["spot"] != "hidden" and b["spot"] != "hidden")
    return {"shown_s": round(shown / fps, 1), "shown_pct": round(100 * shown / N, 1), "moves": moves,
            "hides": len(hides), "hidden_s": round((N - shown) / fps, 1),
            "by_spot_s": {k: round(sum(s["f1"] - s["f0"] for s in spans if s["spot"] == k) / fps, 1) for k in HOME},
            "longest_hidden_s": round(max([s["f1"] - s["f0"] for s in hides] or [0]) / fps, 1)}


def check_spans(spans, blocked, fps, N):
    """The placement's own rules, measured on its spans: no shown frame (fades included) on a blocked corner, each
    stay at least MIN_STAY_S and a stay faded in and out at least its R665 floor (stay_floor_f: 5 s mid-fade to
    mid-fade), each
    hide at least MIN_HIDDEN_S (but at the start and the end), spans tiling 0..N."""
    bad = []
    if spans[0]["f0"] != 0 or spans[-1]["f1"] != N or any(a["f1"] != b["f0"] for a, b in zip(spans, spans[1:])):
        bad.append("the spans don't tile the sequence")
    for s in spans:
        n = s["f1"] - s["f0"]
        if s["spot"] == "hidden":
            if 0 < s["f0"] and s["f1"] < N and n < round(MIN_HIDDEN_S * fps):
                bad.append(f"hidden {tc(s['f0'], fps)} for {n / fps:.2f} s, under {MIN_HIDDEN_S} s")
            continue
        if n < round(MIN_STAY_S * fps) and s["f1"] < N:
            bad.append(f"{s['spot']} at {tc(s['f0'], fps)} for {n / fps:.2f} s, under {MIN_STAY_S} s")
        elif n < stay_floor_f(s["f0"], s["f1"], N, fps):   # R665: a stay faded in and out, under its 5.3 s span
            bad.append(r665_line(s, fps, stay_floor_f(s["f0"], s["f1"], N, fps)))
        if blocked[HOME.index(s["spot"]), s["f0"]:s["f1"]].any():
            bad.append(f"{s['spot']} at {tc(s['f0'], fps)} covers something")
    for a, b in zip(spans, spans[1:]):
        if a["spot"] == b["spot"]:
            bad.append(f"two spans at {a['spot']} in a row at {tc(b['f0'], fps)}")
    for a, h, b in zip(spans, spans[1:], spans[2:]):      # a blink: out and back in at a corner clear all along
        if (h["spot"] == "hidden" and a["spot"] == b["spot"] != "hidden" and not h.get("iv_cap")   # (R493's: meant)
                and not blocked[HOME.index(a["spot"]), h["f0"]:h["f1"]].any()):
            bad.append(f"the box blinks at the {SPOT_NAMES[a['spot']]} at {tc(h['f0'], fps)}: clear all along")
    return bad


def fades(s, N):
    """Which fades a span has: none in at frame 0 (the intro's oval carried on) and none out at the last frame (the
    outro's oval takes over), R231."""
    return {"in": s["f0"] > 0, "out": s["f1"] < N}


def fade_clashes(spans, drawing, fps):
    """T8: the fades that fall on a frame where a mark is drawn or a click's ring appears (none where avoidable)."""
    fade, out, N = round(FADE_S * fps), [], len(drawing)
    for s in spans:
        if s["spot"] == "hidden":
            continue
        has = fades(s, N)
        for a, b, what in ((s["f0"], s["f0"] + fade, "fade in"), (s["f1"] - fade, s["f1"], "fade out")):
            if not has[what.split()[1]]:
                continue
            if drawing[max(0, a):b].any():
                out.append(f"{what} at the {SPOT_NAMES[s['spot']]} at {tc(a, fps)} while a mark is drawn")
    return out


# ------------------------------------------------------------------------------------------------- the still
def oval_rgba(frame_rgb, person_x):
    """The frame (H x W x 3) at 35%, cut to the feathered ellipse centred on the person: an RGBA PIL image, OVAL_W x
    OVAL_H (pip_ep04's oval)."""
    from PIL import Image
    H, W = frame_rgb.shape[:2]
    small = Image.fromarray(frame_rgb).resize((round(W * SCALE), round(H * SCALE)), Image.LANCZOS)
    x0 = min(max(0, round(person_x * SCALE - OVAL_W / 2)), small.width - OVAL_W)
    y0 = round((small.height - OVAL_H) / 2)
    face = small.crop((x0, y0, x0 + OVAL_W, y0 + OVAL_H)).convert("RGBA")
    face.putalpha(Image.fromarray(oval_alpha()))
    return face


def oval_alpha(q=4):
    """The oval's alpha, OVAL_W x OVAL_H: opaque inside, falling linearly to 0 at the ellipse over a band of about
    FEATHER_PX, exactly as the stage's settled oval (AvatarStage's radial gradient: stop at 1 - feather / sqrt(rx ry) of
    the radius), supersampled q x q. A blur inside a canvas the ellipse's own size cut its edge off flat at the four
    sides (round 6's visual review)."""
    rx, ry = OVAL_W / 2, OVAL_H / 2
    stop = 1 - FEATHER_PX / math.sqrt(rx * ry)
    yy, xx = np.mgrid[0:OVAL_H * q, 0:OVAL_W * q]
    rho = np.hypot(((xx + 0.5) / q - rx) / rx, ((yy + 0.5) / q - ry) / ry)
    a = np.clip((1 - rho) / (1 - stop), 0, 1)
    return np.round(255 * a.reshape(OVAL_H, q, OVAL_W, q).mean(axis=(1, 3))).astype(np.uint8)


def avatar_still(run_dir, t, bg_path=CITY):
    """The intro render's frame at t (avatar/avatar.json's transparent opening, R219's look) over bg_path (cover-
    cropped to the frame): (H x W x 3 uint8, the person's centre x, from the alpha of the head's rows, the render's
    file)."""
    from PIL import Image
    from pipeline.edit import alpha
    g = json.loads((run_dir / "avatar" / "avatar.json").read_text(encoding="utf-8"))["graphics_alpha"]["opening"]
    f = alpha.rgba(run_dir / g["file"], t)
    H, W = f.shape[:2]
    bg = np.asarray(cover(Image.open(bg_path).convert("RGB"), W, H), np.float32)
    a = f[..., 3:4].astype(np.float32) / 255
    comp = (f[..., :3].astype(np.float32) * a + bg * (1 - a)).round().astype(np.uint8)
    ys, xs = np.nonzero(f[: H * 2 // 5, :, 3] > 128)             # the head: the top two fifths of the frame
    if not len(xs):
        raise SystemExit(f"no person in {g['file']} at {t} s")
    return comp, float(np.median(xs)), g["file"]


def cover(im, W, H):
    """A picture scaled to cover W x H and centre-cropped (B1 is 2560 x 1440)."""
    from PIL import Image
    k = max(W / im.width, H / im.height)
    im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    x, y = (im.width - W) // 2, (im.height - H) // 2
    return im.crop((x, y, x + W, y + H))


def corner_pngs(oval, out, W, H):
    """One frame-sized transparent PNG per spot with the oval in place (frame-sized, so Premiere's placement can't
    drift: GOTCHAS, Premiere round trip). Named by spot and a hash of the oval, so a rebuild never overwrites a file
    an open project holds."""
    from PIL import Image
    tag = hashlib.sha256(oval.tobytes() + json.dumps([corners(W, H), geom_tag(W, H)]).encode()).hexdigest()[:8]
    paths = {}
    for k, (cx, cy) in corners(W, H).items():
        p = out / f"pip_oval_{k}_{tag}.png"
        if not p.exists():
            im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            x0, y0 = cx - OVAL_W // 2, cy - OVAL_H // 2
            sx, sy = max(0, -x0), max(0, -y0)                       # the part of the oval inside the frame
            crop = oval.crop((sx, sy, min(OVAL_W, W - x0), min(OVAL_H, H - y0)))
            im.alpha_composite(crop, (x0 + sx, y0 + sy))
            im.save(p)
        paths[k] = p
    return paths


# ------------------------------------------------------------------------------------------------- the review
def review_xml(spans, pngs, out, run, N, fps, W, H):
    """One sequence: V1 left empty for the approved sequence (aidvStageReview nests it), the oval's clips on V2 with
    their fades as Opacity keyframes (in the still's own frames, from its 1-hour in point, as premiere.py's stills),
    an empty Caption titles track (the build wants three), A1 for the nest's sound."""
    from pipeline.edit import premiere as pr
    from pipeline.edit.ppro import titles
    root = ET.Element("xmeml", version="4")
    ids, files = pr.Ids(), pr.Files(fps)
    s = pr.Seq(SEQ_NAME, "sequence-pip", fps, W, H, N)
    s.track("video", "Approved sequence")
    box = s.track("video", "Avatar box (still)")
    s.track("video", titles.TRACK)
    s.track("audio", "Approved sequence")
    still_in = int(3600 * fps)
    still_dur = 12 * still_in
    fade = round(FADE_S * fps)
    for sp in spans:
        if sp["spot"] == "hidden":
            continue
        a, b = sp["f0"], sp["f1"]
        c = pr.clipitem(box, ids, f"avatar {sp['spot']}", a, b, still_in, still_in + b - a, still_dur, fps,
                        alpha="straight")
        files.el(c, pngs[sp["spot"]], frames=still_dur, w=W, h=H)
        pr.motion(c)
        n, has = b - a, fades(sp, N)
        keys = ([(still_in, 0.0), (still_in + fade, 100.0)] if has["in"] else [(still_in, 100.0)])
        keys += ([(still_in + n - fade, 100.0), (still_in + n, 0.0)] if has["out"] else [(still_in + n, 100.0)])
        pr.opacity(c, keys)
    pr.close_tracks(s)
    root.append(s.el)
    ET.indent(root, "\t")
    xml = out / f"{run}_pip_review.xml"
    xml.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + ET.tostring(root, encoding="unicode")
                   + "\n", encoding="utf-8")
    return xml


def markers(spans, fps, N, no_oval_intro=False, no_oval_outro=False):
    """A "PiP check" marker at every move, hide and return (R106), with what happens and why; and at the two
    hand-overs (R231), or where either has no oval (R565, loop build 5d)."""
    out = []
    s0, s1 = spans[0], spans[-1]
    if no_oval_intro:
        out.append({"t": 0.0, "name": MARKER, "comment": "No oval here (R565: no corner is clear for "
                    f"{MIN_STAY_S:g} s): in the final, the intro's avatar fades out ({FADE_S:g} s) where it would zoom "
                    "down, and the main body starts voice only."})
    if s0["spot"] != "hidden" and s0["f0"] == 0:
        out.append({"t": 0.0, "name": MARKER, "comment": f"The box is already up at the {SPOT_NAMES[s0['spot']]}: in "
                    "the final, the intro's oval zooms down here over the Part 1 card and goes straight on as this "
                    "box (no fade, no wait)."})
    for a, b in zip(spans, spans[1:]):
        t = b["f0"] / fps
        if a["spot"] == "hidden":
            what = f"The box fades in at the {SPOT_NAMES[b['spot']]} (voice only before this)."
            if b.get("iv_cap") and b["f1"] == N:
                what = what[:-1] + (f", about {b['iv_cap']['cap_s']:g} s before the end at most: the outro's Avatar "
                                    "IV render carries this stay (R493).")
        elif b["spot"] == "hidden":
            until = (f"until {tc(b['f1'], fps)}" if b["f1"] < N else "to the end of the main body")
            what = (f"The box fades out at the {SPOT_NAMES[a['spot']]}: the intro's Avatar IV render carries its "
                    f"first stay about {a['iv_cap']['cap_s']:g} s at most (R493); voice only {until}."
                    if a.get("iv_cap") and a["f0"] == 0 else
                    f"The box fades out at the {SPOT_NAMES[a['spot']]}: a hands-on stretch, voice only {until} (the "
                    "presence budget)." if a.get("leaves_for") == BUDGET_WHY else
                    f"The box fades out at the {SPOT_NAMES[a['spot']]} to clear {a.get('leaves_for', '')}; "
                    f"voice only {until}, while no corner is clear for {MIN_STAY_S:g} s.")
            if "last" in (b.get("iv_cap") or {}).get("hide_for", []):       # the stretch a last stay's cap made
                what += " R493 keeps it voice only until then: the outro's Avatar IV render carries the last stay."
            t = (a["f1"] - round(FADE_S * fps)) / fps                # at the fade out's start
        else:
            what = (f"The box fades out at the {SPOT_NAMES[a['spot']]} to clear {a.get('leaves_for', '')}, and "
                    f"fades in at the {SPOT_NAMES[b['spot']]}.")
            t = (a["f1"] - round(FADE_S * fps)) / fps
        out.append({"t": round(t, 4), "name": MARKER, "comment": what})
    if no_oval_outro:
        out.append({"t": round((N - round(OUTRO_S * fps)) / fps, 4), "name": MARKER, "comment": "No oval into the "
                    f"outro (R565: no corner is clear in the last {OUTRO_S:g} s): the outro's stage fades in "
                    f"({FADE_S:g} s) from nothing, the avatar in the left third."})
    if s1["spot"] != "hidden" and s1["f1"] == N:
        out.append({"t": round((N - round(OUTRO_S * fps)) / fps, 4), "name": MARKER, "comment": "The box stays to "
                    f"the last frame at the {SPOT_NAMES[s1['spot']]}: in the final, the outro's oval takes over here "
                    "and grows back into the cityscape."})
    return out


def captions_as_built(approved_dir):
    """R60: David's saved project against the caption titles job; the placement reads the job, so it must still be
    what he has (pipeline.edit.ppro.titles.readback). Returns the changes, empty when none."""
    from pipeline.edit import prproj
    from pipeline.edit.ppro import titles
    job = json.loads((approved_dir / "caption_titles.json").read_text(encoding="utf-8"))
    (p,) = list(approved_dir.glob("*_full.prproj"))
    return titles.readback(prproj.Project(p), job)


def build(job, approved):
    """Premiere's part (aidvStageReview): into a copy of the approved project, made only now and only where nothing is
    (R104: never into a built or saved project)."""
    import filecmp
    from pipeline.edit.ppro.bridge import call, start
    prproj = Path(job["prproj"])
    if prproj.exists() and not filecmp.cmp(approved, prproj, shallow=False):
        raise SystemExit(f"{prproj} is no longer the approved project's copy (built or saved since): use a new --out")
    shutil.copy2(approved, prproj)
    print(json.dumps(start(), ensure_ascii=False))
    r = call(f"aidvStageReview({json.dumps(job, ensure_ascii=False)})", timeout=900, reload=True)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    (prproj.parent / "build_result.json").write_text(json.dumps(r, indent=1, ensure_ascii=False), encoding="utf-8")
    return 0 if r.get("saved") and not r.get("problems") else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run_dir")
    ap.add_argument("approved_dir")
    ap.add_argument("--out", default="pip_review_r1")
    ap.add_argument("--still-s", type=float, default=STILL_S)
    ap.add_argument("--keep-clear", default=None, help="the exercise's list of what the box keeps clear of that no "
                    "measure sees (keep_clear), e.g. exercises/<ex>/pip_keep_clear.json")
    ap.add_argument("--presence", default=None, help="a presence budget: the exercise's moments that matter (e.g. "
                    "exercises/<ex>/pip_presence.json); the box shows only around them, voice only elsewhere")
    ap.add_argument("--tiers", default="1", help="the presence list's tiers that count, e.g. 1 or 1,2")
    ap.add_argument("--linger", type=float, default=PRESENCE_LINGER_S, help="seconds the box stays after a moment")
    ap.add_argument("--iv-cap", type=float, default=None, help="R493: the seconds an Avatar IV render carries the "
                    f"box's first and last stays at most (default {IV_STAY_MAX_S:g}; off for a run whose intro or outro "
                    "is already rendered); 0: off")
    ap.add_argument("--max-voice-only", type=float, default=None, help="R510: the longest voice-only stretch in the "
                    f"main body before a stay is added where a corner is clear (default {VOICE_ONLY_MAX_S:g}; off for "
                    "a run whose intro or outro is already rendered); 0: off")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--no-build", action="store_true")
    g.add_argument("--build-only", action="store_true")
    a = ap.parse_args(argv)
    run_dir, approved_dir = Path(a.run_dir).resolve(), Path(a.approved_dir).resolve()
    out = run_dir / a.out
    out.mkdir(parents=True, exist_ok=True)
    # R277, R288: a Remotion-only round has no Premiere project (the overlay round's XML, no build), so nothing David
    # saved can differ from its caption job; the build into a copy of the project needs one
    approved = next(iter(approved_dir.glob("*_full.prproj")), None)
    if approved is None and not a.no_build:
        raise SystemExit(f"no *_full.prproj in {approved_dir}: a Remotion-only round runs with --no-build")
    if a.build_only:
        return build(json.loads((out / "pip_job.json").read_text(encoding="utf-8")), approved)
    plan = json.loads((run_dir / "edit_plan.json").read_text(encoding="utf-8"))
    fps, W, H, run = plan["fps"], plan["width"], plan["height"], plan["run_id"]
    from pipeline.edit.ppro import final
    nest = f"{run} full"
    N = final.nest_frames(approved_dir, nest)
    if N != plan["durationInFrames"]:
        raise SystemExit(f"the approved sequence is {N} frames, the plan {plan['durationInFrames']}: not its plan")
    changed = captions_as_built(approved_dir) if approved else []
    if changed:
        raise SystemExit(f"the approved project's caption titles differ from its job ({len(changed)} changes, first "
                         f"{changed[0]}): the placement would miss them")
    if edge_room(W, H) < EDGE_PX:
        raise SystemExit(f"the oval's spots keep {edge_room(W, H):.1f} px from the frame's edges, under {EDGE_PX}")
    extra = keep_clear(a.keep_clear, approved_dir)
    blocked, why, counts = blocked_frames(run_dir, approved_dir, plan, out, nest, N, extra)
    test = os.environ.get(TEST_NO_CORNERS) == "1"         # build 5d's proof only: refused outside a scratch folder
    if test:
        test_no_corners(blocked, why, fps, out)
        print(f"note: {TEST_NO_CORNERS}=1: every corner blocked at the first frame and in the last {OUTRO_S:g} s "
              "(a test placement, never a round's)")
    busy = busyness(run_dir, plan, N, out)
    drawing = drawing_frames(plan, N)
    budget, pres = None, None
    if a.presence:                                        # the box only around the moments that matter
        tiers = {int(t) for t in a.tiers.split(",")}
        lines = json.loads((Path(a.presence).parent / "lines.json").read_text(encoding="utf-8"))
        wins, moments = presence(a.presence, plan, lines, tiers, a.linger, approved_dir)
        budget = budget_mask(wins, N)
        pres = {"file": str(Path(a.presence).resolve()), "tiers": sorted(tiers), "lead_s": PRESENCE_LEAD_S,
                "linger_s": a.linger, "merge_s": PRESENCE_MERGE_S,
                "wanted_s": round(float((~budget[0]).sum()) / fps, 1),
                "wanted_pct": round(100 * float((~budget[0]).sum()) / N, 1),
                "windows": [{"f0": f0, "f1": f1, "start_tc": tc(f0, fps), "end_tc": tc(f1, fps), "for": w}
                            for f0, f1, w in wins], "moments": moments}
    # R231: the intro's oval lands where the box starts (the corner picked at frame 0); the outro's oval takes over in
    # the last OUTRO_S at that corner when it is clear then
    iv_cap, said_f, cap_note = iv_cap_setting(run_dir, plan, a.iv_cap)   # R493: the IV-carried stays about 4 s
    if cap_note:
        print(f"note: {cap_note}")
    caps = []
    gap_s = a.max_voice_only if a.max_voice_only is not None else (0.0 if rendered_carries(run_dir) else VOICE_ONLY_MAX_S)
    if a.max_voice_only is None and not gap_s:            # R510: a finished video's renders were placed without it
        print("note: R510's once-a-minute stays are off, as this run's intro or outro is already rendered; pass "
              f"--max-voice-only={VOICE_ONLY_MAX_S:g} to place for new renders")
    fills = []
    # R565: with no oval at the first frame, the first stay waits until the opening chapter card has ended, plus a
    # stay's fade (loop build 5f, Fable's finding 1 on 5d: 5d waited only MIN_HIDDEN_S after the card's start, so the
    # stay could fade in on the card, which is exempt from the corner measure only because the oval lands on it)
    wait_s = first_wait_s(opening_card(approved_dir))
    spans, intro_spot, outro_spot, warnings = placement(blocked, why, fps, busy, drawing, budget, said_f, iv_cap, caps,
                                                        gap_s, fills, first_wait_s=wait_s)
    wait_f = round(wait_s * fps) if intro_spot is None else None
    tails = quiet_tails(spans, speech_frames(plan, N), drawing, fps,      # R299: gone soon after its last word; where
                        blocked=blocked, first_wait_f=wait_f)             # that's short, the start earlier (R675 (2))
    r665 = r665_fix(spans, blocked, drawing, fps,         # R665: any stay still under its 5.3 s span, lengthened or
                    first_wait_f=wait_f)                  # dropped (the guard)
    refresh_fills(fills, spans, fps)                      # R510's stays and R565's first stay as they now are
    warnings[:] = [w.split(FIRST_STAY)[0] + FIRST_STAY + first_stay_said(spans, fps)    # (R108 review F5)
                   if w.startswith("R565: ") and FIRST_STAY in w else w for w in warnings]
    if r665:
        print("note: R665 " + ", ".join(f"{d['did']} the {SPOT_NAMES[d['spot']]} stay at {tc(d['was_f0'], fps)}"
                                        for d in r665))
    if fills:                                             # R510 (Fable P1: said, as it changes an older placement)
        print(f"note: R510 added {len(fills)} stay(s) where voice only ran past {gap_s:g} s: "
              + ", ".join(f"{a_['spot']} {a_['start_tc']}" + (" (then dropped, R665)" if "dropped" in a_ else "")
                          for a_ in fills) + " (--max-voice-only=0: off)")
    if gap_s:                                             # R510 measured on the final spans, R299's tails included
        for s_ in spans:                                  # (Fable P5)
            if s_["spot"] == "hidden" and (s_["f1"] - s_["f0"]) / fps > gap_s + 1.0:
                warnings.append(f"R510: voice only for {(s_['f1'] - s_['f0']) / fps:.0f} s from {tc(s_['f0'], fps)}, "
                                f"over {gap_s:g} s")
    for s in spans:                                      # how busy the screen is under each shown span (the record)
        if s["spot"] != "hidden":
            s["busy"] = round(float(busy[HOME.index(s["spot"]), s["f0"]:s["f1"]].mean()), 2)
    bad = check_spans(spans, blocked, fps, N)
    none = None if long_first_stay(spans, fps) else no_body_stay(spans, fps)   # R625 (A3): the final's mix check
    if none and run_passed(run_dir, plan):                # needs a stay in the body; listed on a video David passed
        warnings.append(none + " (a video David passed: listed)")   # (R108 review B2a, S1), as the move ring is
    elif none:
        bad.append(none)
    bad += move_ring_problems(run_dir, plan, spans, N, warnings)   # R625 (A3): the stays against the camera's moves
    floor = (spans[0].get("iv_cap") or {}).get("floor_f")              # R493 after R299's tails: past the sentence
    if floor and spans[0]["f1"] < floor:
        bad.append(f"the box's first stay ends at {tc(spans[0]['f1'], fps)}, before the sentence the intro carries "
                   f"(R205) has been said and held ({tc(floor, fps)}): R493's cap and R299's tail")
    clashes = fade_clashes(spans, drawing, fps)
    stats = summarize(spans, fps, N)
    for s in spans:
        s.update({"start": round(s["f0"] / fps, 4), "end": round(s["f1"] / fps, 4), "start_tc": tc(s["f0"], fps),
                  "end_tc": tc(s["f1"], fps)})
    marks = markers(spans, fps, N, intro_spot is None, outro_spot is None)
    doc = {"about": "R220, R222, R224, R231, R232, X6: the picture-in-picture oval's place through the approved "
                    "sequence (pipeline.edit.pip). Times in seconds on that sequence; f0/f1 frames, end exclusive. "
                    "handover: where the intro's oval lands (the box is up there from frame 0) and where the outro's "
                    "oval appears in the last outro_s (pipeline.edit.stage reads both). presence: the presence "
                    "budget's moments and the windows the box may show in (null: none). iv_caps: R493's cut of the "
                    "stays the intro's and outro's Avatar IV renders carry (a capped stay and the stretch it leaves "
                    "voice only say so, iv_cap).",
           "box": {"scale": SCALE, "oval_px": [OVAL_W, OVAL_H], "feather_px": FEATHER_PX, "edge_px": EDGE_PX,
                   "edge_room_px": edge_room(W, H), "inside": str(CITY),
                   "spots": {k: list(v) for k, v in corners(W, H).items()}},
           "handover": {"intro_spot": intro_spot, "outro_spot": outro_spot, "outro_s": OUTRO_S,
                        "box_up_at_end": spans[-1]["spot"] == outro_spot and spans[-1]["f1"] == N,
                        # R565 (loop build 5d): a null spot is a hand-over without an oval, and why (only then, so a
                        # placement with both ovals is written as before)
                        **({"no_oval": {"intro": NO_OVAL_INTRO if intro_spot is None else None,
                                        "outro": NO_OVAL_OUTRO if outro_spot is None else None}}
                           if intro_spot is None or outro_spot is None else {})},
           "rules": {"fade_s": FADE_S, "min_stay_s": MIN_STAY_S, "r665_shown_s": R665_SHOWN_S,
                     "r665_body_stay_s": body_floor_s(), "min_hidden_s": MIN_HIDDEN_S, "clear_px": CLEAR_PX,
                     "long_s": LONG_S, "pointer_stay_s": POINTER_STAY_S, "home": list(HOME),
                     "pick": "clear longest (to long_s), then quietest, then home", "quiet_hold_s": QUIET_HOLD_S,
                     "iv_stay_max_s": iv_cap},
           "iv_caps": {"cap_s": iv_cap, "carried_sentence_end_f": said_f, "changed": caps, "note": cap_note},
           "voice_only": {"max_s": gap_s, "added": fills, "why": "R510: the presenter at least about once a minute"},
           "quiet_tails": tails,
           "r665": r665,
           "keep_clear": {"file": str(Path(a.keep_clear).resolve()) if a.keep_clear else None, "items": extra},
           "presence": pres,
           "fps": fps, "frames": N, "obstacles": counts, "stats": stats, "problems": bad, "fade_clashes": clashes,
           "warnings": warnings,
           "spans": spans,
           "markers": marks,
           **({"test_override": TEST_NO_CORNERS} if test else {})}
    (out / "pip_spans.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    print(json.dumps({"stats": stats, "problems": bad, "fade_clashes": clashes, "obstacles": counts, "quiet_tails": tails,
                      "iv_caps": caps, "handover": doc["handover"]}, indent=1))
    if bad:
        return 1
    comp, px, src = avatar_still(run_dir, a.still_s, CITY)          # R232: the cityscape inside the oval
    from PIL import Image
    Image.fromarray(comp).save(out / f"avatar_still_{a.still_s:.1f}s.png")
    oval = oval_rgba(comp, px)
    oval.save(out / "pip_oval.png")
    pngs = corner_pngs(oval, out, W, H)
    xml = review_xml(spans, pngs, out, run, N, fps, W, H)
    prproj = out / f"{run}_pip_review.prproj"
    from pipeline.edit.ppro.project import BINS
    job = {"prproj": str(prproj.resolve()), "xml": str(xml.resolve()), "nest": nest, "fps": fps, "nest_frames": N,
           "still": {"render": src, "t_s": a.still_s, "person_x": px, "inside": str(CITY)},
           "pngs": {k: str(p.resolve()) for k, p in pngs.items()},
           "sequences": [{"name": SEQ_NAME, "at_frame": 0, "in_frame": 0, "out_frame": N, "markers": marks}],
           "bins": {**BINS, "media": BINS["media"] + [{"bin": "Avatar box", "match": r"[\\/]pip_oval_[^\\/]+\.png$"}]}}
    (out / "pip_job.json").write_text(json.dumps(job, indent=1, ensure_ascii=False), encoding="utf-8")
    if a.no_build:
        return 0
    if prproj.exists():
        raise SystemExit(f"{prproj} exists (David's?); not overwriting it: use a new --out")
    return build(job, approved)


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
