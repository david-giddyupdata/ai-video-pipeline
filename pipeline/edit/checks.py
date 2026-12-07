"""The measured checks (R179 to R187; D:\\Videos\\Global Assets\\VIDEO_RULES.md, "The checks"), run before every export
and, for the overlays, inside tools/overlay_review.py check. Each reports by timecode on the full sequence (R106).

    python -m pipeline.edit.checks runs/<run_id> [--plan=<edit_plan.json>] [--only=captions,named,flicker,breaths,tokens]
                                   [--no-second-reader] [--overlays=runs/<run_id>/overlays_review_rN]

Edit checks (on a plan; written to <plan's folder>/checks/report.md and findings.json):
  captions   R182  every caption cue against what its line names, marks or clicks, for the whole line, and its
                   `about` boxes (what it is about) while they count
  pointing   W3    a sentence that points at something on screen ("that row", "the list") that nothing marks, frames
                   or names in an `about` (round 2, R267)
  named      R186  every label, quoted word or interface term a line names that is on screen, against the marks,
                   highlights and overlays within its sentence; RapidOCR reads again where Windows OCR missed (R227);
                   R306's page headings and dialog questions; R312: each mark's text against its box and its size
                   (mark_frames: P4, K7), a number a zoomed line names against its step's `values` (K9)
  flicker    R183  each typing step's field, frame by frame: an A-B-A-B alternation fails, and a `drop` is proposed
  breaths    R181  two inhales within 1.5 s with no speech between (a beat splitting a breath is one case)
  tokens     R179  every text colour against its background in the look's tokens and the captions' settings
  box_cover, caption_over, zoom_back, drop_hold   R520, R521, R524 (P4, C2, K15, P16): pipeline.edit.checks_r52x
  zoom_stutter, mark_then_move, subject_beat, mark_dup   K6, K16, S15, P1 (R540; David's review of 2026-11-09 14:08):
                   pipeline.edit.checks_r52x too
  draw_moving, click_move, title_pan   R667 (David's review of 2026-12-04, job U4): pipeline.edit.checks_r667,
                   listings, run with the marks checks
  mark_gone, card_ring, mark_again, box_early, key_said, aside_clear   R594 with R675 (6), R675 (7), R499, R592,
                   R588 with R675 (4), R590: the combined rulebook's checks still to build (job V2):
                   pipeline.edit.checks_r675, listings, run with the marks checks (key_said reads the run's log)
  overlays   G13, G15, T6, K9 (round 2, R267, R275): the overlay round's layers (its cards.json, when it was timed on
                   this plan: review_layers) against click targets, marks, named terms and `about` boxes; against the
                   captions' own boxes; a choice panel's outline released; a value's labels in frame or tagged; R300:
                   no overlay over a part of the recording that changes (a chart being built)

Still checks (on a rendered overlay: the composite over the real frame and the overlay's own alpha), used by the
harness: text_contrast (R179: 7:1, nothing see-through behind text), see_through (R179, R164), alignment (R187:
capital tops and baselines per row, left edges per column, within 2 px); display_time (R185) on timed layers.
"""
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

from pipeline.config import ROOT, run_path, tool
from pipeline.edit import camera as cam
from pipeline.edit import marks as mk
from pipeline.edit import sentences
from pipeline.ml import ocr as ml_ocr
from pipeline.narration import timing

CACHE = ROOT / "audio_cache"
TOKENS = ROOT / "remotion" / "src" / "overlays" / "tokens.json"
MIN_RATIO = 7.0                                       # R179
MIN_READ_PX = 12                                      # R81: OCR text shorter than this on the output isn't readable
SMALL_READ_PX = 14                                    # R198: named text should be at least this tall on the output


def named_floor(plan):
    """R357: the exercise's floor for named and mark-framed text (edit_settings zoom.named_floor_px, K11's 20 px from Row
    Level on), held at the rest too; None where the exercise keeps K7's 12 and 14 px."""
    return (plan["settings"].get("zoom") or {}).get("named_floor_px")


def phone_floor(plan):
    """R565 (loop build 5b; the switch, pipeline.edit.m07, on): K7's one floor for every video, at the rest too, with no
    "before Row Level" exception: READ_FLOOR_PX. Off: named_floor's (R357's exercises), or None."""
    from pipeline.edit import m07
    return READ_FLOOR_PX if m07.on() else named_floor(plan)


def k7_split(plan, j, step, mt, hits, keys, W, H):
    """R565's split in the check (loop build 5c; the planner's side is pipeline.edit.zoom.named_beats): a K7 fail the
    planner can't fix is listed, never a stop, so a round doesn't churn on it. Returns (kind, why) to list, or None to
    stop. A plan made with build 5c carries `named_zoom`: its record for the term says "whole" (named while the line
    is about the whole: K7's "wider only there"), "unreachable" (past the cap, or the camera held elsewhere: why), or
    framed (a stop: the planner framed it and it still reads small); no record: the planner's OCR found no box for it
    on the recording, listed ("unfound"). An older plan: a term only mentioned (not clicked or read,
    named_area.must_read) while the line is about the whole (zoom.about_whole: its step's whole, zoom none, a framed
    whole holding it) is listed; anything else stops, as build 5b's. Build 5c off (AIDV_B5C_OFF): None."""
    from pipeline.edit import zoom
    if not zoom.b5c_on():
        return None
    if "named_zoom" in plan:
        rec = zoom.named_split(plan["named_zoom"], j["step"], j["term"], mt["t"])
        if rec is None:
            from pipeline.edit import named_area           # loop build 5e (Fable on 5c, finding 4): a term the line
            labels = (step.get("narration") or {}).get("labels") or []   # clicks or reads stops even unfound (the
            kind = ("label" if j["term"] in labels else "quoted"           # planner's OCR missed it: fix the box
                    if re.search(r"[\"“]" + re.escape(j["term"]), mt.get("sent") or "") else "term")   # or the term)
            if zoom.clicked_or_read(step, j["term"], named_area.must_read(j["term"], kind, mt.get("sent") or "",
                                                                          mt.get("off") or 0, step)):
                return None
            return ("unfound", "the planner's OCR of the recording found no box for it at its word, so the camera "
                    "could not frame it")
        if rec.get("result") in ("whole", "unreachable"):   # 5e: "held" (by another beat's shot) stops
            return (rec["result"], rec.get("why") or rec["result"])
        return None
    from pipeline.edit import named_area
    labels = (step.get("narration") or {}).get("labels") or []
    kind = "label" if j["term"] in labels else "quoted" if re.search(r"[\"“]" + re.escape(j["term"]), mt["sent"])         else "term"
    if zoom.clicked_or_read(step, j["term"], named_area.must_read(j["term"], kind, mt["sent"], mt["off"], step)):
        return None
    src = _src_box(keys, mt["t"], hits[0], W, H)
    why = zoom.about_whole(step, mt["t"], src, plan.get("wholes") or [], [])
    return ("whole", f"named while the line is about the whole: {why} (K7: wider only there)") if why else None


def passed_video(plan):
    """R565: David passed this run's video (named_area.approved_run: its tracker row says Complete or Passed): a 20 px
    fail new with R565 is listed there ("K7 approved listed"), never made a marker or a stop."""
    try:
        from pipeline.edit import named_area
        return named_area.approved_run(plan.get("run_id") or "")
    except Exception:                                 # noqa: BLE001 (no tracker: not passed, the fail stands)
        return False
READ_FLOOR_PX = 20                                    # R336, K11: what the viewer must read: fails under this
READ_AIM_PX = 26                                      # R336, K11: aimed at: listed under this, not failed
ARROW_REACH = 30                                      # an arrow points at the text its head is within this of (px)
TARGET_REACH = 24                                     # and, on a click step, at the text this near its target's box
NAMED_IGNORE = {"quick sight", "amazon", "amazon quick", "windows", "edge", "i"}   # names the screen always shows


def tc(t, fps=30):
    f = round(t * fps)
    return f"{f // (3600 * int(fps)):02d}:{f // (60 * int(fps)) % 60:02d}:{f // int(fps) % 60:02d}:{f % int(fps):02d}"


def finding(check, rule, t, what, **more):
    return {"check": check, "rule": rule, "t": None if t is None else round(t, 3), "tc": None if t is None else tc(t),
            "what": what, **more}


# ------------------------------------------------------------------------------------------------ colour maths
def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def luminance(c):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = c[:3]
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def ratio(a, b):
    la, lb = sorted((luminance(_rgb(a) if isinstance(a, str) else a), luminance(_rgb(b) if isinstance(b, str) else b)),
                    reverse=True)
    return (la + 0.05) / (lb + 0.05)


def check_tokens(tokens=None, captions=None):
    """R179, R180: each variant's text colours on its panel and its wells, the chip, and the captions' text on their
    box; a panel that isn't opaque; orange named as a text colour."""
    tokens = tokens or json.loads(TOKENS.read_text(encoding="utf-8"))
    out = []
    for name, v in tokens["color"]["variant"].items():
        if v.get("panelOpacity", 1.0) < 1.0:
            out.append(finding("tokens", "R179", None, f"the {name} variant's panel is {v['panelOpacity']:.0%} "
                                                       "opaque: the screen shows through behind its text"))
        pairs = [(k, v[k], bg, v[bg]) for k in ("heading", "body") for bg in ("panel", "well") if v.get(k)]
        pairs.append(("muted", v["muted"], "panel", v["panel"]))   # muted text sits on the panel, never on a well
        pairs.append(("chipText", v["chipText"], "chip", v["chip"]))
        for k, fg, bgk, bg in pairs:
            r = ratio(fg, bg)
            if r < MIN_RATIO:
                out.append(finding("tokens", "R179", None, f"{name} variant: {k} {fg} on {bgk} {bg} is {r:.2f}:1, under "
                                                           f"{MIN_RATIO:.0f}:1"))
    for k in ("heading", "body", "muted", "chipText"):
        for name, v in tokens["color"]["variant"].items():
            if v.get(k, "").lower() == tokens["color"]["accent"].lower():
                out.append(finding("tokens", "R180", None, f"{name} variant's {k} is the orange accent: orange is for "
                                                           "shapes only"))
    for where, c in (captions or {}).items():
        fg, bg = c.get("text_color", "#FFFFFF"), c.get("box_color")
        if bg and ratio(fg, bg) < MIN_RATIO:
            out.append(finding("tokens", "R179", None, f"captions ({where}): {fg} on {bg} is {ratio(fg, bg):.2f}:1, "
                                                       f"under {MIN_RATIO:.0f}:1 (R192)"))
    return out


# ------------------------------------------------------------------------------------------ captions (R182)
def cue_box(c, style):
    """A cue's box in output px, as the planner placed it (place_captions' own measure)."""
    lines = c["text"].split("\n")
    size = style["size_px"]
    w = max(len(l) for l in lines) * size * 0.6 + 2 * style.get("pad_x_px", 18)
    h = len(lines) * size * style.get("line_height", 1.25) + 2 * style.get("pad_y_px", 8)
    x0 = c["pos"]["cx"] - w / 2
    return (x0, c["pos"]["y"], x0 + w, c["pos"]["y"] + h)


def _overlap(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 0 and min(a[3], b[3]) - max(a[1], b[1]) > 0


def _screen_box(keys, t, b, W, H, pad=0):
    (x0, y0), (x1, y1) = cam.to_screen(keys, t, (b[0], b[1]), W, H), cam.to_screen(keys, t, (b[2], b[3]), W, H)
    return (x0 - pad, y0 - pad, x1 + pad, y1 + pad)


def _in_view(b, W, H):
    return b[2] > 0 and b[0] < W and b[3] > 0 and b[1] < H


def check_captions(plan, named_boxes=()):
    """R182: a caption never covers what its line is about, for the whole line: its click target, its marks and
    highlights (drawn yet or not), and the things it names (named_boxes: [(t0, t1, screen box, label, step)]),
    through the camera, sampled every 0.2 s of the cue."""
    W, H, keys = plan["width"], plan["height"], plan["camera"]
    style = dict(plan["settings"]["captions"], **plan["captions"].get("style", {}))
    lines = [(n["start"], n["start"] + n["length"], n["step"]) for n in plan["narration"]]
    targets = {c["step"]: c["box"] for c in plan.get("click_targets") or []}
    until = {c["step"]: c["until"] for c in plan.get("click_targets") or [] if c.get("until") is not None}   # a drag's
    marks_by = {}                                                                 # strip, to its drop (round 2)
    for m in plan["marks"]["layers"]:
        marks_by.setdefault(m["step"], []).append((m["kind"], _mark_box(m)))
        marks_by[m["step"]] += [(m["kind"], _mark_box(e)) for e in m.get("extra") or []]   # its other lit regions
    region = lambda kind, b: kind == "highlight" or (b[2] - b[0]) * (b[3] - b[1]) > 0.15 * W * H
    cover = lambda a, b: max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    regions = [a for a in plan.get("about") or [] if not a.get("room")] + [   # R357: room isn't a subject (Fable 2b)
        dict(r, what=f"what {r['step']}'s action brought up") for r in
                                               (plan.get("caption_keep_out") or {}).get("results") or []
                                               if not r.get("soft")]   # a soft one is kept clear where it can be
                                                                       # (Fable 2b #3: the planner's own split)
    out, seen = [], set()
    for c in plan["captions"]["cues"]:
        box = cue_box(c, style)
        steps = [s for l0, l1, s in lines if l0 < c["end"] and c["start"] < l1]
        things = []
        for s in steps:
            if s in targets:
                things.append((f"the click target of {s}", targets[s], region("rect", targets[s]), until.get(s)))
            things += [(f"the {k} mark of {s}", b, region(k, b), None) for k, b in marks_by.get(s, [])]
        t = c["start"]
        area = (box[2] - box[0]) * (box[3] - box[1])
        while t <= c["end"] - 0.05:
            for what, b, big, t_end in things:       # a region (a pane, the whole visual) counts when the caption
                if t_end is not None and t > t_end:  # covers a real part of it
                    continue
                sb = _screen_box(keys, t, b, W, H, pad=0 if big else 8)
                hit = cover(box, sb) > 0.3 * area if big else _overlap(box, sb)
                if _in_view(sb, W, H) and hit and (c["start"], what) not in seen:
                    seen.add((c["start"], what))
                    out.append(finding("captions", "R182", t, f"the caption \"{c['text'][:40]}\" ({c['pos']['where']}) "
                                       f"covers {what}", cue_start=c["start"]))
            for n0, n1, sb, label, s in named_boxes:
                if s in steps and n0 <= t <= n1 and _overlap(box, sb) and (c["start"], label) not in seen:
                    seen.add((c["start"], label))
                    out.append(finding("captions", "R182", t, f"the caption \"{c['text'][:40]}\" ({c['pos']['where']}) "
                                       f"covers \"{label}\", which its line names", cue_start=c["start"]))
            for a in regions:                         # what its line is about (a row, a list, a result), while it is
                if a["step"] not in steps or not a["t0"] <= t <= a["t1"]:   # (R267 round 2), and what its action
                    continue                                                 # brought up (round 2's verify)
                big = region("rect", a["box"])
                sb = _screen_box(keys, t, a["box"], W, H, pad=0 if big else 8)
                hit = cover(box, sb) > 0.3 * area if big else _overlap(box, sb)
                what = a.get("what") or f"what {a['step']} is about"
                if _in_view(sb, W, H) and hit and (c["start"], what) not in seen:
                    seen.add((c["start"], what))
                    out.append(finding("captions", "R182", t, f"the caption \"{c['text'][:40]}\" ({c['pos']['where']}) "
                                       f"covers {what}, which its line is about", cue_start=c["start"]))
            t += 0.2
    return out


def check_caption_moves(plan):
    """C4 (R174; round 1's S3 5 and 18: seven moves in 40 s, jumps over the heat map): a cue in the same stretch of
    talk as the last (plan.keeps_side) keeps that cue's spot while it stays clear. A move is a finding when the last
    spot was clear for this cue by the planner's own measure (plan.keep_clear: the lines' click targets and marks, what
    they are about, dialogs shown whole, overlays, click rings, a cursor that stays). A plan from before round 2 has no
    `caption_keep_out`: its wholes, `about` boxes and overlays stand in."""
    from pipeline.edit import plan as planner
    W, H, keys = plan["width"], plan["height"], plan["camera"]
    style = dict(plan["settings"]["captions"], **plan["captions"].get("style", {}))
    targets = {c["step"]: tuple(c["box"]) for c in plan.get("click_targets") or []}
    until = {c["step"]: c["until"] for c in plan.get("click_targets") or [] if c.get("until") is not None}
    ko = plan.get("caption_keep_out")
    if ko:
        subjects, cards = [tuple(x) for x in ko["subjects"]], [tuple(x) for x in ko["cards"]]
    else:
        subjects = ([(w["t0"], w["t1"], w.get("dialog", w["box"]), "soft") for w in plan.get("wholes") or []]
                    + [(a["t0"], a["t1"], a["box"]) for a in plan.get("about") or [] if not a.get("room")])
        area = lambda o: planner.overlay_area(o, W, H) if o.get("plan_overlay") else (
            mk.overlay_box(o["edge"], W, H) if o.get("edge") else None)
        cards = [(o["t0"], o["t1"], area(o)) for o in plan.get("overlays") or [] if area(o)]
    lines = [(n["start"], n["start"] + n["length"], n["step"]) for n in plan["narration"]]
    cur = plan["cursor"]
    stay = max(1, int(round(style.get("cursor_stay_s", 0.0) / 0.1)))
    cues, out = plan["captions"]["cues"], []
    changed = {}                                          # R477: what opened under each cue (the planner's
    for c0, c1, tc_, b, share in (ko or {}).get("changes") or []:   # read-ahead), so a move made for it isn't
        changed.setdefault((round(c0, 3), round(c1, 3)), []).append((tc_, b, share))   # "where it stayed clear"
    for prev, c in zip(cues, cues[1:]):
        if c["pos"]["where"] == prev["pos"]["where"] or not planner.keeps_side(prev, c, style):
            continue
        if c.get("caption_override") or prev.get("caption_override"):   # R521 (C2): David's own corner for a line,
            continue                                      # the move into it and back out of it his call
        hard, soft, cursor = planner.keep_clear(c["start"], c["end"], cur["moves"], cur["clicks"], targets,
                                                plan["marks"]["layers"], keys, (W, H), subjects, cards, lines, until,
                                                planner.changes_for(changed, c["start"], c["end"]))   # 2d
        spots = [s for s in planner.caption_spots(c["text"], style, (W, H)) if s[0] == prev["pos"]["where"]]
        if any(planner.spot_clear(s, hard, soft, cursor, stay) for s in spots):   # bottom centre in either wrap
            # (round 2b), as the planner tries it
            out.append(finding("caption_moves", "C4", c["start"], f"the caption \"{' '.join(c['text'].split())[:40]}\" "
                               f"moves from {prev['pos']['where']} to {c['pos']['where']}, where {prev['pos']['where']} "
                               "stayed clear", cue_start=c["start"]))
    return out


def check_caption_read_ahead(run, plan, frames=None):
    """C2's read-ahead (R477; Tableau Map round 1 00:44, the Geographic Role submenu opening under a bottom-centre
    caption; Dashboard round 1 00:48 and 01:22, a dropped sheet and the bars changing under theirs; nothing caught
    them, since every caption test read the spot at the cue's first frame or against what the plan knew): each cue's
    box against the recording under it, from its first frame to its last (pipeline.edit.changes.under_box). A change
    over changes.UNDER_SHARE of the box, held 0.5 s, fails ("C2"), with the spots that stay clear; where none does,
    it says so ("C2 no clear spot": a known item for the review, a marker in the line check like any other). A change
    that begins in the cue's last changes.TAIL_S still fails (the finding says so). A new page (a cut, a navigation)
    doesn't count."""
    from pipeline.edit import changes, plan as planner
    frames = changes.load(run) if frames is None else frames
    if frames is None:
        return [finding("read_ahead", "C2", None, "not run: no recording to read (raw.mp4)")]
    W, H, keys, segs = plan["width"], plan["height"], plan["camera"], plan["segments"]
    style = dict(plan["settings"]["captions"], **plan["captions"].get("style", {}))
    out = []
    for c in plan["captions"]["cues"]:
        share, t, b = changes.under_box(frames, segs, keys, cue_box(c, style), c["start"], c["end"], W, H)
        if share < changes.UNDER_SHARE:
            continue
        clear = []
        for cand in planner.caption_spots(c["text"], dict(plan["settings"]["captions"]), (W, H)):
            if cand[0] != c["pos"]["where"] and cand[0] not in clear and changes.under_box(
                    frames, segs, keys, planner.spot_box(cand), c["start"], c["end"], W, H)[0] < changes.UNDER_SHARE:
                clear.append(cand[0])
        text = " ".join(c["text"].split())
        late = c["end"] - t < changes.TAIL_S             # the result arriving as the caption leaves still fails
        # (Dashboard r2's "I'll click Texas,": the bars changed 0.38 s before it left, and David moved it, R477)
        where = f"; clear through its cue: {', '.join(clear)}" if clear else "; no spot stays clear"
        out.append(finding("read_ahead", "C2" if clear else "C2 no clear spot", t,
                           f"the caption \"{text[:50]}\" ({c['pos']['where']}, from {tc(c['start'])}): the screen "
                           f"under it changes at {tc(t)} ({share:.0%} of its box, around {b}): something opens or "
                           f"changes under it while it is up (R477)"
                           + (f", {c['end'] - t:.1f} s before it leaves" if late else "") + where,
                           cue_start=c["start"], share=share, box=list(b), clear=clear))
    return out


def check_cue_text(plan):
    """W9 (Row vs Aggregate's fresh review, H1: a caption read "at 0.43" for "at 0.43%.", past every caption check): a
    line's text stands whole in the cues over it, spaces and line breaks aside. A cue may run on into the next line
    after a comma, so the cues may hold more. A sentence cut needs no exception: cut_span bakes a clip whose display_text
    is the kept text."""
    squeeze = lambda s: "".join(s.split())
    out = []
    for n in plan["narration"]:
        if not n.get("display_text"):
            continue
        cues = [c for c in plan["captions"]["cues"] if c["start"] < n["start"] + n["length"] and c["end"] > n["start"]]
        got = squeeze("".join(c["text"] for c in cues))
        if cues and squeeze(n["display_text"]) not in got:
            out.append(finding("cue_text", "W9", cues[0]["start"], f"{n['step']}'s captions read \"{' '.join(c['text'] for c in cues)[-60:]}\", "
                               f"not its line: \"{n['display_text'][-60:]}\"", cue_start=cues[0]["start"]))
    return out


# ------------------------------------------------------------------------------------- mark timing (round 2, F)
def check_mark_timing(plan):
    """P6, P7 (R49, R50, R128; round 1's Athena 7 and S3 16): a mark is drawn after its own line starts, never during
    the line before (thirteen of Athena's click marks started 0.3 s or more early), and no mark is up for less than
    the house minimum (marks.click_hold_min_s for a click target's mark, else draw_s + hold_s) unless the next mark
    releases it. R291: no mark is being drawn while a click's circle shows (the planner's RING_S)."""
    fps = plan.get("fps", 30)
    ms = plan["settings"]["marks"]
    line = {n["step"]: n for n in plan["narration"]}
    clicks = {c["step"]: c for c in (plan.get("cursor") or {}).get("clicks") or []}
    out = []
    for ly in plan["marks"]["layers"]:
        n = line.get(ly["step"])
        if n and ly["draw0"] < n["start"] - 1.0 / fps:
            out.append(finding("mark_timing", "P6", ly["draw0"], f"the {ly['kind']} mark of {ly['step']} is drawn "
                               f"{n['start'] - ly['draw0']:.2f}s before its own line starts", step=ly["step"]))
        c = clicks.get(ly["step"])                    # P6 (round 2's Athena 13): a mark on its step's click target is
        b = _mark_box(ly)                             # whole before the click; drawn from the name, "Top of this
        if c and ly["kind"] == "rect" and b[0] <= c["at"]["x"] <= b[2] and b[1] <= c["at"]["y"] <= b[3] \
                and ly["draw0"] <= c["t"] + 0.5 and ly["draw1"] > c["t"] + 1.0 / fps:   # sheet" was a stroke at the
            # click, then framed nothing; a mark drawn well after it (a well where the clicked icon was) isn't its
            out.append(finding("mark_timing", "P6", ly["draw0"], f"the {ly['kind']} mark on {ly['step']}'s click "
                               f"target is still being drawn {ly['draw1'] - c['t']:.2f}s after the click",
                               step=ly["step"]))
        elif c and ly["kind"] == "rect" and b[0] <= c["at"]["x"] <= b[2] and b[1] <= c["at"]["y"] <= b[3] \
                and ly["draw0"] <= c["t"] + 0.5 and ly["fade0"] > c["t"] + 1.0 / fps:   # and released by it (Fable
            out.append(finding("mark_timing", "P6", ly["fade0"], f"the {ly['kind']} mark on {ly['step']}'s click "   # 2b
                               f"target is held {ly['fade0'] - c['t']:.2f}s past the click", step=ly["step"]))   # #8)
        if ly["kind"] == "highlight":
            continue
        for c_ in (plan.get("cursor") or {}).get("clicks") or []:   # R291 (Redshift round 1, 10:16 and 11:22)
            if ly["draw0"] < c_["t"] + mk.ring_s(c_) - 1.0 / fps and c_["t"] - mk.R291_SEEN_S < ly["draw1"]:
                out.append(finding("mark_timing", "R291", ly["draw0"], f"the {ly['kind']} mark of {ly['step']} is "
                                   f"being drawn ({ly['draw0']:.2f} to {ly['draw1']:.2f}s) while {c_['step']}'s click "
                                   f"circle shows ({c_['t']:.2f}s)", step=ly["step"]))
                break
        click_mark = ly.get("live") or ly.get("on_click")   # (on_click: an added mark on its click target, 2b)
        floor = (mk.click_hold(ms, ly, ms.get("click_hold_min_s", ms["hold_s"])) if click_mark   # R630: an option's
                 else ms["draw_s"] + ms["hold_s"])                                                # 1.1 s (click_hold)
        up = ly["fade0"] - ly["draw0"] if not click_mark else ly["fade0"] - ly["draw1"]
        if click_mark and ly.get("option") and ms.get("option_hold_min_s") and c:   # R630 (Fable F06A r2 S5): an
            up = min(up, c["t"] - ly["draw1"])        # option's mark counts only until its click (option_cap lets the
                                                      # release run release_after_s past it)
        # a mark released for the next name (P5) counts too: names that come that fast share one highlight (P2,
        # round 1's Athena 5: four marks in 3 s)
        if up < floor - 1.0 / fps:
            out.append(finding("mark_timing", "P2" if ly.get("release_at_next") else "P7", ly["draw0"],
                               f"the {ly['kind']} mark of {ly['step']} is up {up:.2f}s, under the {floor:.2f}s minimum"
                               + (", released for the next name: one highlight on the group instead"
                                  if ly.get("release_at_next") else ""), step=ly["step"]))
    return out


def check_camera(plan):
    """R301: no camera move runs while a click's circle shows (the circle travels with a pan; Athena round 3, 02:50,
    Redshift round 2c, 03:16 and 08:44). R302: no move is a nudge (camera.is_nudge: Athena round 3, 03:52 and 04:04,
    Redshift round 2c, 07:11). A change on a cut is unseen. And R301's other half (Fable's review): no mark is being
    drawn while the camera moves, which a move pushed past a circle can run into. R345: no pan between two close shots
    is too far to pan (the planner goes out to rest and back in, where it has the room), and the hold at rest on such a
    move is long enough to see the page (Fable's review: wait_for_rings, after the fold that guards it, can squeeze it)."""
    fps, W, H = plan.get("fps", 30), plan["width"], plan["height"]
    zs = (plan.get("settings") or {}).get("zoom") or {}
    rest = zs.get("far_rest") or zs.get("level") or 1.35        # R345's rest (camera.far_rest_of)
    keys = sorted(plan.get("camera") or [], key=lambda k: k["t"])
    clicks = (plan.get("cursor") or {}).get("clicks") or []
    out = []
    moves = [(a, b) for a, b in zip(keys, keys[1:])
             if b["t"] - a["t"] >= 1.0 / fps - 1e-6 and (a["s"], a["x"], a["y"]) != (b["s"], b["x"], b["y"])]
    for (a, b), (b2, c) in zip(moves, moves[1:]):
        if ((b["s"], b["x"], b["y"]) == (b2["s"], b2["x"], b2["y"]) and b["s"] < min(a["s"], c["s"])
                and cam.too_far(a, c, rest, W, H) and b2["t"] - b["t"] < cam.FAR_HOLD_S - 1e-3):
            out.append(finding("camera", "R345 hold", b["t"], f"the hold at {b['s']}x between {a['s']}x and {c['s']}x "
                               f"lasts {b2['t'] - b['t']:.2f}s ({b['t']:.2f} to {b2['t']:.2f}s): under the "
                               f"{cam.FAR_HOLD_S:g} s it needs to see the page"))
    for a, b in zip(keys, keys[1:]):
        if b["t"] - a["t"] < 1.0 / fps - 1e-6 or (a["s"], a["x"], a["y"]) == (b["s"], b["x"], b["y"]):
            continue
        c = next((c for c in clicks if a["t"] < min(c["t"] + mk.ring_s(c), c.get("until", math.inf)) - 1.0 / fps
                  and b["t"] > c["t"] + 1.0 / fps), None)
        if c:
            out.append(finding("camera", "R301", a["t"], f"the camera moves ({a['t']:.2f} to {b['t']:.2f}s) while "
                               f"{c['step']}'s click circle shows ({c['t']:.2f}s)", step=c["step"]))
        if cam.is_nudge(a, b, W, H):
            out.append(finding("camera", "R302", a["t"], f"a nudge ({a['s']}x to {b['s']}x, {a['t']:.2f} to "
                               f"{b['t']:.2f}s): too small to read as a move"))
        if cam.too_far(a, b, rest, W, H) and not cam.near_rest(a, b, rest, zs):   # F5: by_rest's move to a rest view
            out.append(finding("camera", "R345", a["t"], f"a pan too far to pan ({a['s']}x to {b['s']}x, {a['t']:.2f} to "
                               f"{b['t']:.2f}s, sliding {math.hypot(a['x'] - b['x'], a['y'] - b['y']) * max(a['s'], b['s']):.0f} "
                               "px): it should go out to rest and back in"))
        ly = next((ly for ly in (plan.get("marks") or {}).get("layers") or []
                   if ly["draw0"] < b["t"] - 1.0 / fps and ly["draw1"] > a["t"] + 1.0 / fps), None)
        if ly:
            out.append(finding("camera", "R301 mark", a["t"], f"the {ly['kind']} mark of {ly['step']} is drawn "
                               f"({ly['draw0']:.2f} to {ly['draw1']:.2f}s) while the camera moves ({a['t']:.2f} to "
                               f"{b['t']:.2f}s)", step=ly["step"]))
    return out


def check_held_pointer(plan):
    """P11 (R322; Postgres round 1's 05:40: the pointer swept from Select to the dialog's title over a correction's
    held click picture). On every held span (plan.held_spans: a freeze, or a correction whose box the pointer is in or
    crosses) the drawn pointer, as the renderer walks its moves (plan._cursor_at, frame by frame), stays within
    plan.STILL_PX of where it was on the span's first frame. A mark drawn there (plan.draws_here: the drawing, and its
    approach and retreat) restarts the count after it; frames where the pointer is hidden (R47) or not yet shown are
    skipped. One finding per span, at its worst frame, naming the step whose move carries it."""
    from pipeline.edit import plan as pl
    fps = plan.get("fps", 30)
    cur = plan.get("cursor") or {}
    moves, hidden = cur.get("moves") or [], cur.get("hidden") or []
    if not moves:
        return []

    def mover(t):                                     # the move track.ts cursorAt is on at t
        for m in moves:
            if t < m["t0"]:
                return None
            if t < m["t1"]:
                return m
        return None

    out = []
    for a, b, what, box in pl.held_spans(plan["segments"], plan.get("corrections") or [], fps):
        skip = [(m["t0"], m["t1"]) for i, m in enumerate(moves)
                if m["t0"] < b and m["t1"] > a and pl.draws_here(moves, i, a, b)]
        ref, worst = None, None                       # (px, t, step)
        for n in range(round(a * fps), round(b * fps)):
            t = n / fps
            if t < moves[0]["t0"] or any(h0 <= t <= h1 for h0, h1 in hidden):
                continue
            if any(s0 - 1e-6 <= t <= s1 + 1e-6 for s0, s1 in skip):
                ref = None                            # a mark drawn on the held frame: count again after it
                continue
            p = pl._cursor_at(moves, t)
            q = (p["x"], p["y"])
            if ref is None:
                ref = q
                continue
            px = math.dist(ref, q)
            if box is not None and not pl.seg_box(ref, q, box):
                continue
            m = mover(t)
            if px > pl.STILL_PX and (worst is None or px > worst[0]):
                worst = (px, t, m["step"] if m else (worst[2] if worst else None))
        if worst:
            out.append(finding("held_pointer", "P11", worst[1], f"the pointer moves {worst[0]:.0f} px over the "
                               f"{what} ({a:.2f} to {b:.2f}s)" + (f": {worst[2]}'s move" if worst[2] else "")
                               + "; it should hold still and set off as the live picture resumes (R322)",
                               step=worst[2], span=[round(a, 4), round(b, 4)]))
    return out


def check_pointer_pace(plan):
    """P14 (R352; Row vs Aggregate round 2's 01:24, 318 px in one frame, and 04:28): every pointer move's in-frame path
    against the ceiling on screen, a drawn shape under plan.POINTER_DRAW_MIN_S, and a jump between two moves that shows at
    either end (Fable, R108: round 2's 06:05.80, 103 px; a move coming in from the frame's edge doesn't show). A repeat's rest
    plays with its 4x picture."""
    from pipeline.edit import plan as pl
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    cur = plan.get("cursor") or {}
    rest = {x for sp in plan.get("repeats") or [] for x in sp.get("steps") or []}
    out = []
    moves, hidden = cur.get("moves") or [], cur.get("hidden") or []
    for a, b in zip(moves, moves[1:]):
        p, q = (a["to"]["x"], a["to"]["y"]), (b["from"]["x"], b["from"]["y"])
        s, fr = pl._frame_at(keys, b["t0"], W, H)
        if (math.dist(p, q) * s >= pl.POINTER_SEEN_PX and b["step"] not in rest and (pl._in_box(p, fr) or pl._in_box(q, fr))
                and not any(h0 <= b["t0"] <= h1 for h0, h1 in hidden)):
            out.append(finding("pointer_pace", "P14", b["t0"], f"the pointer jumps {math.dist(p, q) * s:.0f} px on screen "
                               f"between {a['step']}'s move and {b['step']}'s (R352)", step=b["step"]))
    for m in moves:
        if m["step"] in rest or any(h0 <= m["t0"] and m["t1"] <= h1 for h0, h1 in hidden):
            continue
        px, dt = pl.pointer_seen_px(m, keys, W, H), m["t1"] - m["t0"]
        if px < pl.POINTER_SEEN_PX:
            continue
        if m.get("gesture") in pl.DRAWS:
            if dt < pl.POINTER_DRAW_MIN_S:
                out.append(finding("pointer_pace", "P14", m["t0"], f"{m['step']}'s {m['gesture']} is drawn in {dt:.2f}s: "
                                   "a flash, not a drawing (R352)", step=m["step"]))
        elif px / max(dt, 1 / plan.get("fps", 30)) > pl.POINTER_FAIL_PX_S:
            out.append(finding("pointer_pace", "P14", m["t0"], f"{m['step']}'s pointer move carries {px:.0f} px across the "
                               f"screen in {dt:.3f}s ({m['t0']:.2f} to {m['t1']:.2f}s): a jump (R352)", step=m["step"]))
    return out


def check_camera_churn(plan):
    """R509's whiplash in a short stretch (Dashboard r13 01:49 to 02:20, David 2026-11-07: "a little bit of whiplash"):
    CHURN_REVERSALS changes of zoom direction within CHURN_WINDOW_S (pipeline.edit.camera_churn), which no_bounce's
    four-keyframe passes and the per-minute count miss; and what camera.whiplash reported and the planner kept,
    listed (the plan's notes held it, no check read it)."""
    from pipeline.edit import camera_churn as cc
    out = [finding("camera_churn", "R509", sp["t0"], f"{sp['moves']} zooms from {tc(sp['t0'])} to {tc(sp['t1'])}, "
                   f"changing direction {sp['reversals']} times ({' > '.join(f'{x:g}x' for x in sp['scales'])}): "
                   f"whiplash; one shot, or a pan, for the lines there (R509)") for sp in cc.churn(plan)]
    out += [finding("camera_churn", "R509 listed", t, f"the planner kept a whiplash: {text}") for t, text in cc.kept(plan)]
    return out


def check_camera_space(run, plan):
    """R532's camera measure (F1 under K7, K11; listing only): each rest where the camera sits wider than the phone
    floor's zoom although its subject would fit closer, or a result shown whole fills under space.FIT_LIST of what it
    could (pipeline.edit.space_camera); the report lists them worst first."""
    from pipeline.edit import space_camera as sc
    try:
        rows = sc.measure(plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]})
    except Exception as e:                            # noqa: BLE001 (a listing: never stops the other checks)
        return [finding("camera_space", "F1 listed", None, f"the camera's space measure not run: {type(e).__name__}: "
                        f"{str(e)[-160:]}")]
    return [finding("camera_space", "F1 listed", r["t0"], f"{r['kind']} rest {tc(r['t0'])} to {tc(r['t1'])} at "
                    f"{r['s']:g}x ({r['what']}): fills {r['fill']:.0%} of what it could"
                    + (f", {r['floor']:.0%} of the floor's zoom" if r["floor"] is not None else "")
                    + f", {r['share']:.1%} of the frame (R532)", fill=r["fill"], floor=r["floor"])
            for r in rows if r["listed"]]


def check_pointer_real(run, plan):
    """X4 on a Tableau Desktop take (David 2026-11-07, Box Plot's 02:16 and 02:20: "do we have a mouse in two places
    here?"): where Tableau can show the hidden real mouse (an open menu's lit item; a hover mark where it just
    stopped), the drawn pointer is on it (pipeline.edit.pointer_real.partings, TOL_PX for MIN_S). And P14's jump, on
    any take: the drawn pointer never teleports in one frame where moves overlap in list order (Box Plot's 799 px at
    02:16.2 passed every check; check_pointer_pace has the gaps between moves in a row)."""
    from pipeline.edit import pointer_real as pr
    out = []
    try:
        ps = pr.partings(run, plan)
    except Exception as e:                            # noqa: BLE001 (never stops the other checks: said in the report)
        return [finding("pointer_real", "X4", None, f"X4's real-mouse check not run: {type(e).__name__}: "
                        f"{str(e)[-160:]}")]
    for p in ps:
        out.append(finding("pointer_real", "X4", p["t0"], f"{p['step']}: from {tc(p['t0'])} to {tc(p['t1'])} the drawn "
                           f"pointer is up to {p['max_px']} px from the take's real mouse ({'+'.join(p['kinds'])}: at "
                           f"{tc(p['at'])} drawn {p['drawn']}, real {p['real']}), where Tableau shows the real one: a "
                           "second mouse (X4); keep the drawn pointer on the take's path there", step=p["step"]))
    hidden = (plan.get("cursor") or {}).get("hidden") or []
    for t, px, a, b in pr.shown_jumps(plan):
        if pr.src_time(plan["segments"], t) is None or any(h0 <= t < h1 for h0, h1 in hidden):
            continue
        out.append(finding("pointer_jump", "P14", t, f"the drawn pointer jumps {px} px on screen in one frame at {tc(t)}, "
                           f"{a} to {b}: moves that overlap, so it rests at a later-listed move's end (R352)"))
    return out


def check_keep_in_frame(plan, by_id):
    """K12 (R353; Row vs Aggregate round 2's 04:30: the shot scrolled to the formula and lost the field's name): each of a
    step's `keep_in_frame` boxes stays inside the camera's frame through its line, or for an unvoiced step from its click to
    just after it, frame by frame, wherever the camera has come to rest (a move going by isn't a shot)."""
    from pipeline.edit import plan as pl
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    step_s = 1.0 / plan.get("fps", 30)
    spans = [(n["step"], n["start"], n["start"] + n["length"]) for n in plan.get("narration") or []]
    voiced = {s for s, _, _ in spans}
    spans += [(c["step"], c["t"], c["t"] + 0.5) for c in (plan.get("cursor") or {}).get("clicks") or []
              if c["step"] not in voiced]
    out = []
    for sid, t0, t1 in spans:
        for k in (by_id.get(sid) or {}).get("keep_in_frame") or []:
            bx, t = k["box"], t0
            while t < t1:
                _, fr = pl._frame_at(keys, t, W, H)
                moving = fr != pl._frame_at(keys, t + step_s, W, H)[1]
                if not moving and (bx[0] < fr[0] or bx[1] < fr[1] or bx[2] > fr[2] or bx[3] > fr[3]):
                    out.append(finding("keep_in_frame", "K12", t, f"{sid}: {k['what']} leaves the frame during its "
                                       f"line (R353)", step=sid))
                    break
                t += step_s
    return out


# ------------------------------------------------------------------- pointing with nothing to point at (round 2)
POINT_NOUN =(r"rows?|columns?|lists?|box|boxes|panes?|panels?|fields?|bar|charts?|visuals?|heat map|map|icons?|"
              r"dropdown|values?|cells?|cards?|table|sheet|controls?|options?|menu|tabs?|signs?")
POINTING = re.compile(r"\b(?:that|this|these|those|the|its|each|every|our)\s+(?:[\w'-]+\s+){0,2}?(?:" + POINT_NOUN +
                      r")\b", re.I)


def check_pointing(plan, by_id):
    """R267 round 2 (W3, K3, C2): a sentence that points at something on screen ("in that row", "the list", "the Data
    pane", "the table's box") has something that frames or marks it: a mark up at the phrase or drawn later in its
    sentence (not one already gone), an `about` that counts during the sentence, a dialog framed whole then, or the
    step's click word in the same sentence. Otherwise the camera can't
    frame it and captions can't keep off it (round 1: S3 6, Athena 6, 10, 14). A step's `not_pointed` names a phrase
    left on purpose, with its reason. One finding per sentence."""
    marks = (plan.get("marks") or {}).get("layers") or []
    abouts, wholes = plan.get("about") or [], plan.get("wholes") or []
    out = []
    for n in plan["narration"]:
        st_ = by_id.get(n["step"]) or {}
        if st_.get("card_s") and not st_.get("card_until"):
            continue                                  # a chapter card's line names nothing (check_cards)
        meta = timing.of(n)
        text, ws = meta["display_text"], meta["words"]
        parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n["audio_s"]}]
        at = lambda o, parts=parts, n=n: next((p["at"] + o - p["in"] for p in reversed(parts) if p["in"] <= o + 1e-6),
                                              n["start"] + o)
        cuts = [b["after"] for b in sentences.breaks(text, ws)] + [len(ws) - 1]
        waived = {k.lower() for k in (st_.get("not_pointed") or {})}
        click = ((st_.get("narration") or {}).get("click_word") or "").lower()
        a = 0
        for z in cuts:
            s0, s1 = at(ws[a]["start"]), at(ws[z]["end"])
            c0 = ws[a]["char"][0]
            sent = text[c0:ws[z]["char"][1] + 1]
            a = z + 1
            found = [(m.group(0), m.start()) for m in POINTING.finditer(sent)]
            found = [(f, o) for f, o in found if not any(w in f.lower() for w in waived)]
            framed = (any(x["step"] == n["step"] and not x.get("room") and x["t0"] <= s1 and x["t1"] >= s0   # (Fable
                          for x in abouts)                # 2b B1: R357's room is framed, not the line's subject)
                      or any(w["step"] == n["step"] and w.get("framed", True) and w["t0"] <= s1 and w["t1"] >= s0
                             for w in wholes)
                      or (click and re.search(r"\b" + re.escape(click) + r"\b", sent.lower())))
            for f, o in found:                        # a mark covers a phrase if it is up at it or comes later in
                w = next((x for x in ws if x["char"][0] <= c0 + o < x["char"][1] + 1), ws[0])   # the sentence ("In
                tp = at(w["start"])                   # the Data pane, ... a calendar"), never one already gone
                if framed or any(m["step"] == n["step"] and m["draw0"] <= s1 and m["fade1"] >= tp   # (round 2, fix
                                 for m in marks):     # F: the calendar's mark passed "each number field", Athena 11)
                    continue
                out.append(finding("pointing", "W3", tp, f"{n['step']} says \"{f}\" (\"{sent[:70]}\") and nothing "
                                   "marks or frames it: give the step an `about` (or a mark, or a `not_pointed` "
                                   "reason)", step=n["step"], phrase=f))
                break
    return out


# ------------------------------------------------------------------------------------------- chapter cards (R272)
def named_words(plan, by_id):
    """What the lines name, word by word: [(edit s, step, term)] for each mention of a label, a quoted word or an
    interface term (line_terms, NAMED_IGNORE left out), and each line's click word. by_id: the steps file's steps by
    id (their labels and click words)."""
    out = []
    for n in plan["narration"]:
        meta = timing.of(n)
        text, ws = meta["display_text"], meta["words"]
        parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n["audio_s"]}]
        at = lambda o, parts=parts, n=n: next((p["at"] + o - p["in"] for p in reversed(parts) if p["in"] <= o + 1e-6),
                                              n["start"] + o)
        nar = (by_id.get(n["step"]) or {}).get("narration") or {}
        terms = [t for t in line_terms(text, nar.get("labels")) if t.lower() not in NAMED_IGNORE]
        if nar.get("click_word"):
            terms.append(nar["click_word"])
        for term in dict.fromkeys(terms):
            for mm in re.finditer(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text):
                w = next((x for x in ws if x["char"][0] <= mm.start() < x["char"][1] + 1), None)
                if w is not None:
                    out.append((round(at(w["start"]), 3), n["step"], term))
    return sorted(out)


def check_cards(plan, layers, by_id):
    """R272: a chapter card covers the whole screen, so while it is up (its entrance to the end of its exit) only its
    own line is spoken, and it names nothing on screen; no mark is drawn or held and no click lands. Its own line is a
    card line (a line-only step with `card_s`) or, for the first part's card, a step's words before its `card_until`
    word (the main body's first sentence, which the avatar carries: R231). A line about the screen that names no term
    ("Quick Sight guessed the types itself", S3's round 1) is any other line, so it fails too. layers: the overlay
    layers (t0, t1 in edit s, layout); by_id: the steps file's steps by id."""
    cards = [ly for ly in layers if ly.get("layout") == "chapter_card"]
    if not cards:
        return []
    named = named_words(plan, by_id)
    marks = (plan.get("marks") or {}).get("layers") or []
    clicks = ((plan.get("cursor") or {}).get("clicks") or (plan.get("click_sound") or {}).get("at")   # the cursor's
              or plan.get("clicks") or [])        # clicks first: a plan with no click sound still has them (Fable, R108)
    out = []
    for c in cards:
        a, b = c["t0"], c["t1"] - 1e-3                # t1: the exit's end, when the card is gone
        for t, step, term in named:
            st_ = by_id.get(step) or {}
            own = st_.get("card_s")                   # a card line, or the first part's sentence (its words after
            if own and term not in (((st_.get("narration") or {}).get("labels") or [])   # card_until under the card
                                    + [(st_.get("narration") or {}).get("click_word")]):  # fail in the loop below)
                continue                              # a card line's capitalised word ("Texas", "Amazon Redshift") is
            if a <= t <= b:                           # no screen name: its words were read against the screen before
                                                      # voicing (R254)
                out.append(finding("cards", "R272", t, f"the chapter card {c['id']} is up while {step} names "
                                   f"\"{term}\"", card=c["id"], step=step, term=term))
        for n in plan["narration"]:                   # any other line's words under the card
            st_ = by_id.get(n["step"]) or {}
            own = st_.get("card_s") and not st_.get("card_until")   # a card line: the card's own
            if own or not (n["start"] < b and a < n["start"] + n["length"]):
                continue
            meta = timing.of(n)
            parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n["audio_s"]}]
            at = lambda o, parts=parts, n=n: next((p["at"] + o - p["in"] for p in reversed(parts)
                                                   if p["in"] <= o + 1e-6), n["start"] + o)
            until = st_.get("card_until")             # a card_until the line doesn't hold frees nothing (Fable, R108:
            until = re.sub(r"\W", "", until) if until else until   # both sides stripped ("I'll", Table R447)
            free = bool(until) and any(re.sub(r"\W", "", w["word"]) == until for w in meta["words"][1:])   # a
            for w in meta["words"]:                   # reworded line would otherwise pass whole under the card)
                if free and re.sub(r"\W", "", w["word"]) == until:
                    free = False                      # the card's sentence ends at this word
                t = at(w["start"])
                if a <= t <= b and not free:
                    out.append(finding("cards", "R272", t, f"the chapter card {c['id']} is up while {n['step']}'s "
                                       f"line plays (\"{w['word']}\"): a card plays over a line of its own",
                                       card=c["id"], step=n["step"]))
                    break
        for m in marks:
            if m["draw0"] < b and a < m["fade1"]:
                out.append(finding("cards", "R272", max(a, m["draw0"]), f"the chapter card {c['id']} is up while "
                                   f"the {m['kind']} mark of {m['step']} is on screen", card=c["id"], step=m["step"]))
        for k in clicks:
            if a <= k["t"] <= b:
                out.append(finding("cards", "R272", k["t"], f"the chapter card {c['id']} is up as {k['step']}'s "
                                   "click lands", card=c["id"], step=k["step"]))
    return out


# --------------------------------------------------------------------------- named but not pointed out (R186)
def _steps_doc(run, plan):
    with (run / "runlog.jsonl").open(encoding="utf-8") as f:
        ex = json.loads(f.readline()).get("exercise", "")
    sp = ROOT / "exercises" / ex / plan["steps_file"]
    return json.loads(sp.read_text(encoding="utf-8")), sp.parent


STARTERS = {"the", "a", "an", "in", "on", "at", "then", "now", "next", "under", "from", "to", "for", "with", "its",
             "it", "this", "that", "these", "those", "our", "we", "you", "your", "and", "but", "so", "or", "if", "when",
             "once", "after", "before", "below", "above", "right", "left", "last", "first", "each", "every", "here",
             "there", "back", "just", "let's", "both", "all", "one", "two", "three", "four", "five", "six", "notice",
             "finally", "also", "only", "because", "since", "over", "into", "near", "beside"}   # words that start a
                                                                                              # sentence, not a name


def line_terms(text, labels):
    """What a line names: its labels, its quoted words, and capitalised words or runs of them inside a sentence
    (interface terms such as "Action 1"), each with its character position."""
    terms = {}
    for lb in labels or []:
        i = text.find(lb)
        if i >= 0:
            terms.setdefault(lb, i)
    for m in re.finditer(r"[\"“]([^\"”]{2,40})[\"”]", text):
        terms.setdefault(m.group(1), m.start(1))
    for m in re.finditer(r"\b([A-Z][\w-]*(?:\s+(?:[A-Z][\w-]*|\d+))*)", text):
        w, before, at = m.group(1), text[:m.start(1)].rstrip(" \"“'("), m.start(1)
        if not before or before[-1] in ".?!:":
            # a sentence's first word is capitalised anyway, but a name can start one (round 2, fix F: "TMIN is the
            # low", "Dallas Fort Worth dipped"): an all-caps word, one with a digit or underscore, or a run of
            # capitalised words, whole; after a starter ("The Edit filter pane opens"), the run after it
            first, *rest = w.split()
            name = re.fullmatch(r"[A-Z]{2,}\d*|\w*[\d_]\w*", first) or (rest and first.lower() not in STARTERS)
            if not name and rest:
                w, at = " ".join(rest), m.start(1) + text[m.start(1):].index(rest[0])
            elif not name:
                continue
        if len(w) >= 3 and w.lower() not in NAMED_IGNORE and w.split()[0] not in ("I", "I'll", "I'm"):
            terms.setdefault(w, at)
    return terms


def _norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def find_on_screen(term, words):
    """Boxes (output px) where the term's words appear in order on one OCR line, or the term as one OCR word."""
    toks = [_norm(t) for t in re.findall(r"[\w]+", term) if _norm(t)]
    if not toks:
        return []
    ws = [(_norm(w[0]), w) for w in words]
    hits = []
    # a one-word term's prefix match only where the OCR word goes on with punctuation ("Preview:"), never with more of
    # a name (round 2: "Athena" isn't on screen in "Athena-Feb2021Flights")
    tail_ok = lambda raw: (m_ := re.match(re.escape(term), raw, re.I)) is not None and \
        re.fullmatch(r"[.,:;!?)'\"”’]*", raw[m_.end():]) is not None
    for i, (n, w) in enumerate(ws):
        if n == toks[0] or (len(toks) == 1 and n.startswith(toks[0]) and len(toks[0]) >= 4 and tail_ok(w[0])):
            run, j = [w], i
            for t in toks[1:]:
                if j + 1 < len(ws) and ws[j + 1][0] == t and abs(ws[j + 1][1][2] - w[2]) < w[4]:
                    run.append(ws[j + 1][1])
                    j += 1
                else:
                    break
            if len(run) == len(toks):
                hits.append((min(r[1] for r in run), min(r[2] for r in run), max(r[1] + r[3] for r in run),
                             max(r[2] + r[4] for r in run)))
        elif len(toks) > 1 and n == "".join(toks):
            hits.append((w[1], w[2], w[1] + w[3], w[2] + w[4]))
    return hits


def _src_box(keys, t, b, W, H):
    """An output-px box at edit time t as recording px (through the camera)."""
    s, cx, cy = cam.cam_at(keys, t, W, H)
    return ((b[0] - W / 2) / s + cx, (b[1] - H / 2) / s + cy, (b[2] - W / 2) / s + cx, (b[3] - H / 2) / s + cy)


def _grow(b, d):
    return (b[0] - d, b[1] - d, b[2] + d, b[3] + d)


def _mark_box(m):
    a, c = m["from"], m["to"]
    return (min(a["x"], c["x"]), min(a["y"], c["y"]), max(a["x"], c["x"]), max(a["y"], c["y"]))


# R199: the kinds of named thing that need no mark of their own, read from the sentence around the name. R306 took
# out its fourth, the page or tab a click lands on (Redshift round 1's N8: "and the My stuff page opens" wanted the
# page's heading marked; "It takes you back to the My stuff page" was R199's own example of the waiver)
LANDMARK =re.compile(r"(?:next to|to the (?:right|left) of|(?:right|left) of|beside|below|above|under|underneath|near|"
                      r"at the (?:top|bottom) of)\s+(?:the\s+)?$", re.I)
ON_LANDMARK = re.compile(r"\b(?:icon|arrow|caret|chevron|button|pencil|link|pin|dot|handle|row|box|field|menu|tab|"
                         r"toggle)\s+on\s+(?:the\s+)?$", re.I)                # "the arrow on the Add button"
IN_PANE = re.compile(r"\b(?:in|inside|within|from|back in)\s+the\s+$", re.I)    # "In the Data pane, I'll click"
PANE_WORD = re.compile(r"^\s+(?:pane|list|menu|bar|box|tab|section|panel|well|row)\b", re.I)
TYPED = re.compile(r"\b(?:I'll type|and type|then type|type in|typing|typed|I'll enter|and enter|"
                   r"replace .* with)\b", re.I)                               # in the term's own clause
LOOK = re.compile(r"\b(?:notice|look at|you can see|you'll see|see|watch|find|spot|at the (?:top|bottom)\b|"
                  r"at the (?:far )?(?:left|right|end)\b|along the (?:top|bottom|left|right)|"
                  r"(?:top|bottom|upper|lower)[ -](?:left|right)|on the (?:left|right)\b|above the|below the|beneath|"
                  r"in the corner|in the middle)", re.I)
READ_BEFORE = re.compile(r"\b(?:is|are|reads|named|called|set to)\s+(?:the\s+)?$", re.I)
VALUE_AFTER = re.compile(r"^\s+(?:is|are)\s+the\s+\w+est\b"                    # "East is the busiest"
                         r"|^(?:\s+[\w-]+)?\s+is\s+[A-Z]")                      # "Target visuals is All visuals"
STATE_AFTER = re.compile(r"^(?P<lead>(?:\s+[\w-]+){0,2})\s+(?:becomes?|opens?|appears?)\b(?P<rest>[^.;!?]*)", re.I)
NEW_PLACE = re.compile(r"\b(?:page|tab|screen|dialog|box|window|pane|panel|menu|dropdown|list|sheet|editor|wizard)s?\b",
                       re.I)                  # R306: "the My stuff page opens" names a new place, not a state read out
ASKS = re.compile(r"\b(?:box|dialog|window|page|panel|pop-?up|prompt|form|message)\s+(?:asks|prompts)\s+(?:you\s+)?"
                  r"(?:for|to|whether|which|what|if)\s+(?:(?:a|an|the|your)\s+)?(?P<q>[\w' -]{3,40}?)\s*(?=[.,;:!?]|$)",
                  re.I)                       # R306: what a new dialog asks ("a box asks for a data source")
PLACE = re.compile(r"\b(?:under|in|on|at|next to|above|below|beside|inside)\b", re.I)   # "appears under Actions"
RESULT_PLACE = re.compile(r"\b(?:goes|go|went|lands?|drops?|appears?|shows? up|ends? up)\s+(?:in|into|under|on)\s+"
                          r"(?:the\s+)?$|\binto\s+(?:the\s+)?$", re.I)   # R282: "It goes in Columns" (not "go to
                                                                          # the Analyses page", P1's exemption)
CLAUSE_BREAK = re.compile(r",\s+(?:and|then|so|but)\b|[.;!?]")
INSTRUCTION = re.compile(r"\b(?:I'll|I|we'll|let's)\s+(?:\w+\s+)?(?:click|open|choose|select|expand|press|drag|"
                         r"tick|turn on|switch on|pick|type|enter|go|switch)\b", re.I)
WORD_BREAK = re.compile(r"\b(?:which|where|and|then|so|but|while)\b|[.;!?]", re.I)


def _clause(before):
    """The part of the text before a term that belongs to the term's own clause."""
    cuts = list(CLAUSE_BREAK.finditer(before))
    return before[cuts[-1].end():] if cuts else before


def not_needed(term, sentence, at, step):
    """R199: why a term a line names needs no mark of its own, or None when it does. sentence is the sentence's
    text, at the term's offset in it. The kinds: a landmark that only helps find something else, text being typed,
    and a result or value read out as it appears where the viewer already looks. R306 (Redshift round 1's N8) took
    out the page or tab a click lands on: "It takes you back to the My stuff page" and "and the My stuff page opens"
    name a new place, whose heading gets a mark; a page, dialog, pane or menu that opens or appears is never a state
    read out (NEW_PLACE). A sentence that sends the eye somewhere ("Notice", "at the top right", "above the title")
    keeps its finding unless the name is a landmark or the step's typed text; a clause that tells the narrator's
    action before the term ("I'll open the dropdown that reads Select a data type") is never a read-out; something
    that appears at a place ("Action 1 now appears under Actions") is a thing to find. The click target's own name is
    pointed out by its mark (check_named)."""
    before, after = sentence[:at], sentence[at + len(term):]
    clause = _clause(before)
    told = INSTRUCTION.search(clause)
    act = step.get("action") or {}
    if LANDMARK.search(before) or ON_LANDMARK.search(before) or (
            IN_PANE.search(before) and PANE_WORD.search(after) and INSTRUCTION.search(after)):
        return "a landmark"
    if act.get("type") == "type" and term.lower() in (act.get("text") or "").lower():
        return "typed"
    if LOOK.search(sentence):
        return None
    if TYPED.search(clause):
        return "typed"
    if told:
        return None
    if READ_BEFORE.search(before) or VALUE_AFTER.search(after):
        return "read out as it appears"
    if (m := STATE_AFTER.search(after)) and not PLACE.search(m.group("rest")) and not NEW_PLACE.search(m.group("lead")):
        return "read out as it appears"               # "the Select button becomes available"
    return None


def repeat_waiver(step, term):
    """R304: a repeat's summarising line names the rest's items and what each gets while the rest plays sped up or
    dissolves to its finished state, when the edit draws no marks: those terms are waived (listed, not findings), with
    this reason. None for any other step or term."""
    g = step.get("repeat")
    if not g:
        return None
    names = [r["item"] for r in g.get("rest") or []] + [g["first"]["item"], g.get("value") or ""]
    if any(x and x.lower() == term.lower() for x in names):
        return "R304: the summarising line of a repeat names what its rest shows sped up (no marks while it plays)"
    return None


def names_click_target(term, sentence, at, step):
    """The term names the step's click target: it is one of the step's labels and is the click word, or follows the
    click word (as a whole word) in the same clause within four words ("I'll click the third icon, Vertical bar
    chart"; not "I'll click Save, which puts Action 1 ...")."""
    n = step.get("narration") or {}
    cw = n.get("click_word")
    if not cw or term not in (n.get("labels") or []) or (step.get("action") or {}).get("type") != "click":
        return False
    if sentence[at:].startswith(cw):
        return True
    hits = list(re.finditer(r"\b" + re.escape(cw) + r"\b", sentence[:at]))
    if not hits:
        return False
    between = sentence[hits[-1].end():at]
    return not WORD_BREAK.search(between) and len(between.split()) <= 4


NAME_LEAD_S = 0.3           # a mention's "t" is its word's start plus this (the frame read for it)


def points_at(m, mt):
    """R489 (02-B round 1, 01:47: "the regions" mark, drawn in the first sentence and fading 0.03 s before "Other" was
    said, framed Other among the regions, so the named check took Other as pointed out): a mark points a term out only
    while it is fully up at the term's word or is drawn later in its sentence, never on its way out. The old test (up
    at any time from 0.3 s before the sentence) let the last sentence's mark, releasing at its own name (P5, P7),
    stand for the next sentence's name. mt: a mention ({t: the word's start + NAME_LEAD_S, s0, s1: its sentence})."""
    word = mt["t"] - NAME_LEAD_S
    return m["draw0"] <= mt["s1"] + 0.5 and m.get("fade0", m["fade1"]) >= word - 0.05


def check_named(run, plan, out_dir, second_reader=True, stats=None):
    """R186: each term a line names that the viewer can read at its word needs a mark or a highlight on it within its
    sentence (R255: an overlay explains, a mark points; an overlay showing the term no longer counts): a mark up
    during the sentence (any step's) with the term under it, read by OCR at the
    mark's own time (a click changes the screen 0.35 s after the name, so the term's own moment may show the next
    page). An arrow points at the text near its head; the click target's own name is pointed out by the target's
    mark. R199 narrows it: a landmark, typed text, or a result or value read out needs no mark (`not_needed`, listed
    as waived), and a term named before at the same place is a repeat, never marked again. R306 widens it: the page a
    click lands on is no longer waived, a dialog framed whole no longer points out what is named inside it, and what
    a new dialog asks ("a box asks for a data source": ASKS) is a named term. R198: a first mention under 14 px tall
    is a finding of its own. Mentions of one term in one line are judged together. R312 adds, off the same frames:
    each mark's framed text against its box and its size (check_mark_frames: P4, K7), and the numbers a zoomed line
    names (value_mentions, check_values_listed: K9). Returns (findings, named_boxes for check_captions: where each
    named term is on screen while its sentence plays).

    R227, the second reader: RapidOCR (pipeline.ml.ocr.second_read) reads again only the frames where Windows OCR
    missed: a term's mention frames when Windows OCR read it at none of them, and the frames of the marks up during
    its sentences when no mark had it under it. A term on screen only as RapidOCR reads it is judged like any other,
    its findings saying so (reader "rapidocr"; no R198 size finding, since RapidOCR's boxes sit 4 to 7 px taller than
    the letters); a term pointed out only as RapidOCR reads it under the mark is listed as "R186 second reader",
    never a marker. second_reader False, or the plan's settings "checks": {"second_reader": false}: Windows OCR
    alone. stats: a dict to receive what the second reader did."""
    from pipeline.edit import linecheck as lc
    W, H, keys = plan["width"], plan["height"], plan["camera"]
    doc, _ = _steps_doc(run, plan)
    by_id = {s["id"]: s for s in doc["steps"]}
    ignore = {x.lower() for x in (plan["settings"].get("checks") or {}).get("named_ignore", [])} | NAMED_IGNORE
    jobs = []
    for n in plan["narration"]:
        meta = timing.of(n)                           # R227: the times the line was built with
        text, ws = meta["display_text"], meta["words"]
        parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n["audio_s"]}]
        at = lambda o, parts=parts, n=n: next((p["at"] + o - p["in"] for p in reversed(parts) if p["in"] <= o + 1e-6),
                                              n["start"] + o)
        cuts = [b["after"] for b in sentences.breaks(text, ws)] + [len(ws) - 1]
        spans, a = [], 0
        for z in cuts:
            spans.append((ws[a]["char"][0], ws[z]["char"][1], at(ws[a]["start"]), at(ws[z]["end"])))
            a = z + 1
        labels = ((by_id.get(n["step"]) or {}).get("narration") or {}).get("labels") or []
        terms = line_terms(text, labels)
        asked = {m.group("q") for m in ASKS.finditer(text)}   # R306: what a new dialog asks is named too (N2)
        for q in asked:
            terms.setdefault(q, text.find(q))
        for term in list(terms):                      # a capitalised word inside a longer named term is that term
            if term not in labels and term not in asked and any(term != o and term.lower() in o.lower() for o in terms):
                terms.pop(term)
        for term in terms:
            if term.lower() in ignore:
                continue
            mentions = []
            for mm in re.finditer(r"(?<!\w)" + re.escape(term) + r"(?!\w)", text):   # not "Data" in "Datasets"
                w = next((x for x in ws if x["char"][0] <= mm.start() < x["char"][1] + 1), None)
                sp = next((s for s in spans if s[0] <= mm.start() <= s[1]), spans[-1])
                if w is not None:
                    mentions.append({"t": round(at(w["start"]) + NAME_LEAD_S, 2), "s0": sp[2], "s1": sp[3],
                                     "sent": text[sp[0]:sp[1] + 1], "off": mm.start() - sp[0]})
            if mentions:
                jobs.append({"step": n["step"], "term": term, "mentions": mentions, "explicit": term in labels,
                             "asked": term in asked})
    layers = plan["marks"]["layers"]
    mark_t = [round(min(m["draw1"] + 0.2, m["fade0"]), 2) for m in layers]
    values = value_mentions(plan, by_id)              # R312 item 1 (K9): the numbers a zoomed line names
    times = sorted({mt["t"] for j in jobs for mt in j["mentions"]} | set(mark_t) | {v["t"] for v in values})
    import hashlib                                    # frames are named by time only: one folder per camera and cut
    sig = hashlib.sha256(json.dumps([plan["camera"], plan["segments"]], sort_keys=True).encode()).hexdigest()[:10]
    fdir = out_dir / f"named_frames_{sig}"            # list, so a re-plan never reuses one (a viewer may hold a file)
    paths = lc.frames(run, plan, times, fdir)
    words = lc.ocr(fdir)
    seen_at = {t: words.get(p.name, []) for t, p in zip(times, paths)}
    targets = {c["step"]: c["box"] for c in plan.get("click_targets") or []}

    def under_mark(m, t, ws):
        """The OCR words (of ws, the frame at t) that mark m points out."""
        if m["kind"] == "arrow":                      # an arrow points with its head, which stops at the text's edge;
            hb = _screen_box(keys, t, (m["to"]["x"], m["to"]["y"], m["to"]["x"], m["to"]["y"]), W, H, pad=1)
            tb = _screen_box(keys, t, targets[m["step"]], W, H, pad=TARGET_REACH) if m["step"] in targets else None
            return [w for w in ws                     # on a click step's small target it points out the label beside
                    if _overlap(_grow((w[1], w[2], w[1] + w[3], w[2] + w[4]), ARROW_REACH), hb)
                    or (tb and _overlap(tb, (w[1], w[2], w[1] + w[3], w[2] + w[4])))]   # it (a tab's caret)
        sbs = [_screen_box(keys, t, _mark_box(m), W, H, pad=10)] + [   # a highlight's further lit regions too
            _screen_box(keys, t, _mark_box(e), W, H, pad=10) for e in m.get("extra") or []]   # (P2, round 2)
        return [w for w in ws if any(_overlap(sb, (w[1], w[2], w[1] + w[3], w[2] + w[4])) for sb in sbs)]

    def legible(term, ws, pad=0):                     # text under 12 px on screen isn't readable (R81); pad: a
        return [h for h in find_on_screen(term, ws) if h[3] - h[1] - pad >= MIN_READ_PX]   # reader's box excess

    up = lambda m, mt: m["draw0"] <= mt["s1"] + 0.5 and m["fade1"] >= mt["s0"] - 0.3   # the mark is up then
    # (which frames to read); whether it points the term out is points_at's stricter test (R489)
    under = [(m, under_mark(m, t, seen_at[t])) for m, t in zip(layers, mark_t)]   # each mark and what it points out
    on = second_reader and (plan["settings"].get("checks") or {}).get("second_reader", True)
    second_at = {}                                    # R227: RapidOCR's words, on the frames Windows OCR missed
    info = {"frames": 0, "note": None if on else "off: --no-second-reader or the settings"}
    if on:
        again = set()
        for j in jobs:
            cand = [mt for mt in j["mentions"] if legible(j["term"], seen_at[mt["t"]])]
            if not cand:                              # not read at any mention: is it there?
                cand = j["mentions"]
                again |= {mt["t"] for mt in cand}
            if not any(find_on_screen(j["term"], ws_) for m, ws_ in under for mt in cand if up(m, mt)):
                again |= {t for m, t in zip(layers, mark_t) if any(up(m, mt) for mt in cand)}   # under a mark?
        again |= {v["t"] for v in values if not value_hits(v, seen_at[v["t"]])}   # K9: a number it skipped
        if again:
            path_at = dict(zip(times, paths))
            try:
                r2 = ml_ocr.second_read([path_at[t] for t in sorted(again)])
                second_at = {t: ml_ocr.words_of(r2[str(Path(path_at[t]).resolve())]) for t in again}
                info["frames"] = len(again)
            except Exception as e:                    # the venv or the GPU unavailable: Windows OCR stands
                info["note"] = f"not run: {type(e).__name__}: {str(e)[-200:]}"
    under2 = [(m, under_mark(m, t, second_at[t])) for m, t in zip(layers, mark_t) if t in second_at]
    if stats is not None:
        stats.update(info)
    out, named_boxes, done_terms = [], [], []
    from pipeline.edit import m07
    r565 = m07.on()                                   # R565 (loop build 5b): K7's one 20 px floor
    passed = r565 and passed_video(plan)
    for j in sorted(jobs, key=lambda j: j["mentions"][0]["t"]):
        shown = [(mt, legible(j["term"], seen_at[mt["t"]])) for mt in j["mentions"]]
        shown = [(mt, h) for mt, h in shown if h]
        step = by_id.get(j["step"]) or {}
        tiny = [] if shown or not j["explicit"] else [(mt, h) for mt in j["mentions"]
                                                     if (h := find_on_screen(j["term"], seen_at[mt["t"]]))]
        if tiny:                                      # K7 (round 2, fix E): the step's own label read on screen, but
            mt, hs = tiny[0]                          # under 12 px: no check reported it (round 1's S3 2, Athena 1)
            overview = (step.get("zoom") or {}).get("mode") == "none"
            out.append(finding("named", "K7", mt["t"] - 0.3, f"{j['step']} names \"{j['term']}\", on screen only "
                               f"{min(h[3] - h[1] for h in hs):.0f} px tall: under {MIN_READ_PX} px, not readable"
                               + (" (its zoom none shows it at full frame: give the step a zoom)" if overview else ""),
                               step=j["step"], term=j["term"]))
        alone = not shown and bool(second_at)         # on screen only as RapidOCR reads it (R227)
        if alone:
            shown = [(mt, legible(j["term"], second_at[mt["t"]], ml_ocr.PAD_PX)) for mt in j["mentions"]
                     if mt["t"] in second_at]
            shown = [(mt, h) for mt, h in shown if h]
        if not shown:
            continue                                  # not readable on screen then (W3; under 12 px: K7 above)
        say = " (read by RapidOCR alone, R227: Windows OCR didn't read it)" if alone else ""
        more = {"reader": "rapidocr"} if alone else {}
        for mt, hits in shown:                        # the step's own labels only: a capitalised word can match
            if j["explicit"]:                         # the same word elsewhere on screen (a chart's title)
                named_boxes += [(mt["s0"], mt["s1"], h, j["term"], j["step"]) for h in hits]
        pointed = any(find_on_screen(j["term"], ws_) for m, ws_ in under for mt, _ in shown if points_at(m, mt))
        # R255: an overlay explains, a mark points; an overlay that shows the term no longer counts as pointing it out.
        # R306: nor does a dialog the camera frames whole (R186's old waiver): what is named inside it, its title or
        # its question, gets a mark (Redshift round 1's N2, "a box asks for a data source")
        if not pointed and any(names_click_target(j["term"], m_["sent"], m_["off"], step) and any(
                m["step"] == j["step"] and m["draw0"] <= m_["s1"] + 0.5 and m["fade1"] >= m_["s0"] - 0.3
                for m in layers) for m_, _ in shown):
            pointed = True                            # the click target's own name: its mark is on the target
        second_pointed = not pointed and any(find_on_screen(j["term"], ws_) for m, ws_ in under2 for mt, _ in shown
                                             if points_at(m, mt))   # R227: under the mark only as RapidOCR reads it
        pointed = pointed or second_pointed
        mt, hits = shown[0]
        words_ = frozenset(_norm(x) for x in j["term"].split())
        here = [_src_box(keys, m_["t"], h, W, H) for m_, hs in shown for h in hs]   # where it is on the recording
        first = next(((t_, sec) for ws_, t_, boxes, sec in done_terms
                      if (ws_ <= words_ or words_ <= ws_)                 # "Visuals" ~ "Visuals pane"
                      and any(_overlap(_grow(a, 30), b) for a in boxes for b in here)), None)   # and the same place
        before = first[0] if first else None
        seeded = bool(first and first[1])             # R227: that first mention was judged on RapidOCR's word alone
        why = (step.get("not_pointed") or {}).get(j["term"]) or repeat_waiver(step, j["term"])   # (R304)
        lands = any(RESULT_PLACE.search(m_["sent"][:m_["off"]]) for m_, _ in shown)   # R282: "It goes in Columns"
        kinds = [not_needed(j["term"], m_["sent"], m_["off"], step) for m_, _ in shown]
        small = min(h[3] - h[1] for h in hits)        # the smallest match: a bigger stray can't hide a small label
        rest = abs(cam.cam_at(keys, mt["t"], W, H)[0] - ((plan["settings"].get("zoom") or {}).get("level") or 1.35))
        floor = named_floor(plan)
        if r565:                                      # R565 (switch): one floor, 20 px, every video, at the rest too;
            if before is None and not alone and small < READ_AIM_PX:   # the aim listed; a landmark named to say
                from pipeline.edit import zoom as zoom_
                fail = (not zoom_.meets_floor(small, READ_FLOOR_PX) if zoom_.b5c_on() else small < READ_FLOOR_PX
                        ) and not lands   # where something lands is exempt (K7, P1); 5e: whole px, as verify_named
                split = k7_split(plan, j, step, mt, hits, keys, W, H) if fail and not passed else None
                rule = ("K7 approved listed" if passed else f"K7 {split[0]} listed" if split else "K7") if fail                     else "K7 aim"
                out.append(finding("named", rule, mt["t"] - 0.3, f"{j['step']} names \"{j['term']}\", on screen "
                                   f"{small:.0f} px tall at {cam.cam_at(keys, mt['t'], W, H)[0]:.2f}x: under the "
                                   + (f"{READ_FLOOR_PX} px floor (K7, R565)" if small < READ_FLOOR_PX else
                                      f"{READ_AIM_PX} px aim (K7)")
                                   + (" (where a result lands: exempt, listed)" if small < READ_FLOOR_PX and lands
                                      else "")
                                   + (f" (listed: {split[1]})" if split else "")
                                   + (" (listed: David passed this video, docs/VIDEO_STATUS*.md)" if fail and passed
                                      else ""), step=j["step"], term=j["term"], px=round(small, 1)))
        elif before is None and not alone and floor and small < floor:   # R357: K11's floor, at the rest too; listed
            out.append(finding("named", "R357 small", mt["t"] - 0.3, f"{j['step']} names \"{j['term']}\", on "
                               f"screen {small:.0f} px tall (R357 asks {floor})", step=j["step"], term=j["term"]))
        elif before is None and not alone and small < SMALL_READ_PX and rest > 0.01:   # R198, R202: 12 px is fine
            # at the camera's rest; elsewhere (a dialog at its own size, a zoom-in) aim at 14 px; listed, not a
            # marker. Not from RapidOCR's boxes, which overstate the height (R227)
            out.append(finding("named", "R198 small", mt["t"] - 0.3, f"{j['step']} names \"{j['term']}\", on "
                               f"screen {small:.0f} px tall (R198 aims at 14)", step=j["step"], term=j["term"]))
        if (not r565 and j["explicit"] and not alone and small < SMALL_READ_PX   # (R565: the floor above has it)
                and (step.get("zoom") or {}).get("mode") == "none"
                and (step.get("action") or {}).get("type") == "click"):   # K7 (fix E): an overview's full frame
            out.append(finding("named", "K7", mt["t"] - 0.3, f"{j['step']} names its label \"{j['term']}\" at "   # isn't
                               f"{small:.0f} px under zoom none: refused, give the step a zoom (aim at "   # for a click
                               f"{SMALL_READ_PX} px)", step=j["step"], term=j["term"]))
        if pointed:
            done_terms.append((words_, mt["t"], here, alone or second_pointed))
            if second_pointed:                        # listed for a look at the mark's crop, never a marker
                out.append(finding("named", "R186 second reader", mt["t"] - 0.3, f"{j['step']} names "
                                   f"\"{j['term']}\": pointed out, but only RapidOCR read it "
                                   + ("on screen and under the mark" if alone else "under the mark")
                                   + " (R227: Windows OCR didn't); check the mark's crop", step=j["step"],
                                   term=j["term"], reader="rapidocr"))
        elif lands and before is None:                # R282: where a result lands is a place to look, so no
            out.append(finding("named", "R282", mt["t"] - 0.3, f"{j['step']} names \"{j['term']}\" as where a "   # waiver
                               f"result lands, and nothing points it out" + (f" (its waiver can't stand: {why})" if why
                                                                              else "") + say,
                               step=j["step"], term=j["term"], box=[round(v) for v in hits[0]], t_box=mt["t"], **more))
        elif why:                                     # left unmarked on purpose, with the step's reason
            done_terms.append((words_, mt["t"], here, alone))
            out.append(finding("named", "R186 waived", mt["t"] - 0.3, f"{j['step']} names \"{j['term']}\", not "
                               f"pointed out: {why}" + say, step=j["step"], term=j["term"], **more))
        elif before is not None:                      # pointed out (or waived) before: never marked again (R199)
            out.append(finding("named", "R186 repeat", mt["t"] - 0.3, f"{j['step']} names \"{j['term']}\" again; it "
                               f"was first named at {tc(before)}" + (say or (" (that first mention was judged as "
                               "RapidOCR alone read it, R227)" if seeded else "")), step=j["step"], term=j["term"],
                               **(more or ({"reader": "rapidocr"} if seeded else {}))))
        elif all(kinds):                              # R199: a kind of name that needs no mark of its own
            out.append(finding("named", "R186 waived", mt["t"] - 0.3, f"{j['step']} names \"{j['term']}\": "
                               f"{kinds[0]}, no mark needed (R199)" + say, step=j["step"], term=j["term"], **more))
        else:                                         # a miss never hides a later miss (it doesn't seed repeats)
            out.append(finding("named", "R186", mt["t"] - 0.3, f"{j['step']} names \"{j['term']}\", on screen at "
                               f"{tuple(round(v) for v in hits[0])}, and no mark in its sentence points it out"
                               + ("" if j["explicit"] else " (what the dialog asks, R306: mark its question)"
                                  if j["asked"] else " (a capitalised term, not in the step's labels)") + say,
                               step=j["step"], term=j["term"], box=[round(v) for v in hits[0]],
                               explicit=j["explicit"], t_box=mt["t"], **more))
    out += check_soundalike(plan, under)              # R303: off the same frames
    small = {(f["step"], f["term"]) for f in out if f["rule"] == "K7"}   # R312 items 2 and 4 (K7, P4): a label the
    out += [f for f in check_mark_frames(plan, by_id, under, mark_t, seen_at)   # named check failed as K7 already
            if not (f["rule"] == "K7" and (f["step"], f.get("text")) in small)]  # isn't failed twice
    out += check_values_listed(plan, by_id, values, seen_at, second_at)   # R312 item 1 (K9)
    return out, named_boxes


# ---------------------------------------------------------------- what a mark frames, on its own frame (R312)
P4_TOL = 3                  # px (output) a framed text may run past a mark's edge: under its stroke
P4_NEAR = 80                # px: framed text this near a box is the text it was measured on, before the layout moved
PLACE_MARK = re.compile(r"\b(?:goes|go|went|lands?|drops?|ends? up)\s+(?:in|into|on)\b|\bover to\b|"
                        r"\bin the [\w ]+ well\b", re.I)   # R282's result-place mark, in its at_word ("It goes in
                                                           # Columns", "over to Columns")


def mark_entries(plan, by_id):
    """Each mark layer's entry in its step's `marks`, in layer order (None where none fits): a live layer by its index
    (`mark`), any other by kind and time, the entry of its kind whose at_word the layer is drawn nearest (the planner
    keeps no index on the others)."""
    lines = {n["step"]: n for n in plan["narration"]}
    layers = (plan.get("marks") or {}).get("layers") or []
    live = {(ly["step"], ly["mark"]) for ly in layers if ly.get("live") and ly.get("mark") is not None}
    out = []
    for ly in layers:
        ms_ = (by_id.get(ly["step"]) or {}).get("marks") or []
        if ly.get("live") and ly.get("mark") is not None:
            out.append(ms_[ly["mark"]] if ly["mark"] < len(ms_) else None)
            continue
        n = lines.get(ly["step"])
        cands = [m for i, m in enumerate(ms_) if m.get("kind") == ly["kind"] and (ly["step"], i) not in live]
        if not n or not cands:
            out.append(None)
            continue
        meta = timing.of(n)
        parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n["audio_s"]}]
        at = lambda o, parts=parts, n=n: next((p["at"] + o - p["in"] for p in reversed(parts) if p["in"] <= o + 1e-6),
                                              n["start"] + o)
        timed = [(abs(at(w) - ly["draw0"]), i, m) for i, m in enumerate(cands)
                 if (w := mk.word_time(meta, m.get("at_word") or "", m.get("occurrence", 1))) is not None]
        out.append(min(timed, key=lambda x: x[:2])[2] if timed else None)
    return out


def mark_label(m, step, text):
    """(label, field) of a step's mark entry m: the text it frames, and for a result-place mark (R282: "It goes in
    Columns", "over to Columns", PLACE_MARK in its at_word) the field that lands there. The label is the target's OCR
    match, else the longest of the step's labels or the line's named terms (line_terms) inside its at_word, else the
    number it reads (the step's `values` entry on that at_word, or the at_word's digits); None when it names no text
    ("A new box", "The control we just set up"). The field is the step's other label, the click word's first."""
    t, aw = m.get("target") or {}, m.get("at_word") or ""
    nar = step.get("narration") or {}
    labels = nar.get("labels") or []
    label = t.get("match")
    if not label:
        inside = [lb for lb in labels if lb.lower() in aw.lower()] + [
            x for x in line_terms(text, labels) if x in aw and x.lower() not in NAMED_IGNORE]
        label = max(inside, key=len) if inside else None
    if not label:
        v = next((v for v in step.get("values") or [] if v.get("at_word") == aw and v.get("what") is not None), None)
        d = re.search(r"(?<![\w.])-?\d(?:[\d,.]*\d)?(?!\w)", aw)   # "now 41", "463"; not "iata.1"
        label = str(v["what"]) if v else d.group(0) if d else None
    field = None
    if label and not t.get("of") and PLACE_MARK.search(aw):
        cw = (nar.get("click_word") or "").lower()
        others = sorted((lb for lb in labels if lb.lower() not in label.lower() and label.lower() not in lb.lower()),
                        key=lambda lb: not (cw and lb.lower().startswith(cw)))
        field = others[0] if others else None
    return label, field


def _outside(h, b, tol=P4_TOL):
    """{side: px} by which box h runs past box b on each side, over tol."""
    d = {"left": b[0] - h[0], "top": b[1] - h[1], "right": h[2] - b[2], "bottom": h[3] - b[3]}
    return {k: v for k, v in d.items() if v > tol}


def press_square(ly, plan):
    """P4 (R478): a mark the planner drew as a square on its step's press point (plan.drag_mark_box's fallback, when
    the take drew no mark and logged no element box the edit could frame): tagged `press_point` since R478, and found
    by its shape on older plans (a square of the auto arrow's length plus the rectangle's pad, centred on the click)."""
    if ly.get("press_point"):
        return True
    if ly.get("live") or ly.get("kind") != "rect":
        return False
    ms = (plan.get("settings") or {}).get("marks") or {}
    side = ((ms.get("kind_auto") or {}).get("arrow_max_px") or 0) + 2 * (ms.get("rect_pad_px") or 0)
    b = _mark_box(ly)
    w, h = b[2] - b[0], b[3] - b[1]
    if not side or abs(w - side) > 1 or abs(h - side) > 1:
        return False
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    return any(c["step"] == ly["step"] and abs(c["at"]["x"] - cx) <= 1 and abs(c["at"]["y"] - cy) <= 1
               for c in (plan.get("cursor") or {}).get("clicks") or [])


def check_mark_frames(plan, by_id, under, mark_t, seen_at):
    """R312 items 2 and 4, on the frame each mark is drawn on (mark_t: the end of its drawing; seen_at: check_named's
    OCR words by time; under: each layer with the words it points out).

    P4 (R84; Redshift round 1's N10: the Columns box was measured on the wells before the date pill pushed them down,
    so it sat over "Add a dimension" with iata below it; S3 round 3's Values box struck through "TMIN (Sum)"): a
    rectangle's or a highlight's box holds the text it frames (mark_label: its label, and for a result-place mark the
    field that landed there). Text read within P4_NEAR px of the box but not inside it fails, with how far it runs
    out; text OCR reads only further off, and a field it doesn't read at all, is listed ("P4 unread"), never failed.

    K7 (R198, R202, R283; Athena's "Create dataset" at 10 px, S3's "34", Redshift's tmin sign): the text a rectangle
    or an arrow frames (its label inside the box or by the arrow's head, else for a mark that reads a value the digits
    there) is at least SMALL_READ_PX tall in the output frame where the camera is zoomed past its rest level, or at
    full frame on a `zoom: none` step (an overview that could zoom), and MIN_READ_PX at the rest and where the planner
    widened the view to fit something (R198's own exception: more zoom would push it out; Athena's 1.14x and 1.15x
    shots of its first dialogs); under that fails (the named check only lists a small name, "R198 small").
    Highlights frame regions, so no size. A label in the exercise's `checks.named_ignore` (which check_named skips) is
    listed, "K7 ignored listed", with its `named_ignore_note` (R625, V05B: 05-B's drag arrows onto the Marks card's
    9 px Detail, Color and Label stopped round 1's precheck though the list exempted those names).

    P4 reads only the marks whose box was set before the edit (a fixed `box`, an OCR `match` at plan time, a
    locator): a click target's mark is the clicked element's own box, logged as the take clicked it (Redshift's
    "Database server", the input under its label). The label isn't held to the box when the at_word names a thing by
    it ("the Value box", "the Data pane"): the mark frames the box, whose label sits beside it. Text read nowhere on
    the frame is listed only for the field; an unread label is R186's and K7's to judge. R478: except a square the
    planner drew on the press point because the take logged no element box (press_square; Map round 1's "Prov" of
    State/Province, 00:52): its label is held to it, and one not read inside it fails."""
    from pipeline.edit import m07
    r565 = m07.on()                                   # R565 (loop build 5b): K7's one 20 px floor
    passed = r565 and passed_video(plan)
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    level = (plan["settings"].get("zoom") or {}).get("level") or 1.35
    cfg = plan["settings"].get("checks") or {}        # R625 (V05B, X05/CAP): the exercise's named_ignore, which
    ignore = {x.lower() for x in cfg.get("named_ignore") or []}   # check_named skips, exempts a mark's K7 on that
    ignore_why = (cfg.get("named_ignore_note") or "").strip()      # label too: listed, with the note's reason
    lines = {n["step"]: n for n in plan["narration"]}
    out = []
    for (ly, near), t, m in zip(under, mark_t, mark_entries(plan, by_id)):
        if m is None:
            continue
        step = by_id.get(ly["step"]) or {}
        n = lines.get(ly["step"])
        label, field = mark_label(m, step, timing.of(n)["display_text"] if n else "")
        ws = seen_at.get(t) or []
        boxes = [_screen_box(keys, t, _mark_box(ly), W, H)] + [_screen_box(keys, t, _mark_box(e), W, H)
                                                              for e in ly.get("extra") or []]
        s = cam.cam_at(keys, t, W, H)[0]
        what = f"the {ly['kind']} mark of {ly['step']}"
        inside = lambda h: any(not _outside(h, b) for b in boxes)
        aw = m.get("at_word") or ""
        named_by = bool(label and re.search(re.escape(label) + r"\s+(?:" + POINT_NOUN + r"|well|input)\b", aw, re.I))
        on_press = press_square(ly, plan)                 # Map round 1's "Prov": no element box, a square
        measured = not (m.get("target") or {}).get("of") and not ly.get("live")   # a box set before the edit (an
        # `of: action` mark is the clicked element's own logged box, an input under its label: R312's p1.09; its
        # press point's square, when the log had no box, is held to its label below)
        if on_press and ly["kind"] == "rect" and label and not any(
                inside(h) for h in find_on_screen(label, ws)):   # never passed for want of a reading (R478)
            out.append(finding("mark_frames", "P4", ly["draw0"], f"{what} is a square on the press point (the take "
                               f"drew no mark and logged no element box), and \"{label}\" isn't read inside it at "
                               f"{tc(t)}: it frames part of what it names at most (P4, R478: give it the item's own box)",
                               step=ly["step"], text=label, box=[round(v) for v in boxes[0]]))
            continue
        if ly["kind"] in ("rect", "highlight") and label and measured:
            for role, txt in (("label", None if named_by else label), ("field", field)):
                if not txt:
                    continue
                hits = find_on_screen(txt, ws)
                if any(inside(h) for h in hits):
                    continue
                gap = lambda h: min(math.dist(*_gap(h, b)) for b in boxes)
                best = min(hits, key=gap) if hits else None
                if best is None and role == "label":
                    continue                          # not read at all: R186 and K7 judge an unread label
                if best is None or gap(best) > P4_NEAR:
                    out.append(finding("mark_frames", "P4 unread", ly["draw0"], f"{what} frames \"{txt}\" ("
                                       + ("its label" if role == "label" else "the field that lands there")
                                       + f"), and OCR doesn't read it {'near the box' if hits else 'on the frame'} at "
                                       f"{tc(t)}: check its crop", step=ly["step"], text=txt))
                    continue
                b = min(boxes, key=lambda b: math.dist(*_gap(best, b)))
                over = _outside(best, b)                  # not inside any box, so it runs past this one somewhere
                say = ", ".join(f"{v:.0f} px past its {k}" for k, v in sorted(over.items(), key=lambda kv: -kv[1]))
                out.append(finding("mark_frames", "P4", ly["draw0"], f"{what} doesn't frame \"{txt}\" ("
                                   + ("its label" if role == "label" else "the field that landed there")
                                   + f") on the frame it is drawn on ({tc(t)}): the text runs {say} ({s:.2f}x; "
                                   f"{max(over.values()) / s:.0f} recording px): measure the box on that frame",
                                   step=ly["step"], text=txt, box=[round(v) for v in b],
                                   text_box=[round(v) for v in best], off=over))
        if ly["kind"] not in ("rect", "arrow"):
            continue
        pool = list(near) if ly["kind"] == "arrow" else [
            w for w in ws if inside((w[1], w[2], w[1] + w[3], w[2] + w[4]))]
        framed = find_on_screen(label, pool) if label else []
        if not framed and (ly.get("reads") or (label and re.fullmatch(r"-?\d[\d,.]*", label))):
            framed = [(w[1], w[2], w[1] + w[3], w[2] + w[4]) for w in pool if re.search(r"\d", w[0])]
        if not framed:
            continue
        tall = min(h[3] - h[1] for h in framed)
        rest = abs(s - level) <= 0.01
        overview = (step.get("zoom") or {}).get("mode") == "none"
        fitted = s < level - 0.01 and not overview    # the planner widened the view to fit something (R198)
        need = MIN_READ_PX if rest or fitted else SMALL_READ_PX
        if named_floor(plan) and not fitted:          # R357: K11's floor at the rest too; a view widened to fit a
            need = max(need, named_floor(plan))       # whole dialog or page keeps K7's
        old_need = need
        if r565:                                      # R565 (switch): 20 px wherever a mark frames text, at the
            need = READ_FLOOR_PX                      # rest and in a widened view too
        if tall < need:
            new_fail = r565 and passed and tall >= old_need   # a passed video: R565's new fail listed
            exempt = bool(label) and label.lower() in ignore  # the exercise exempted this name (named_ignore)
            rule = "K7 ignored listed" if exempt else "K7 approved listed" if new_fail else "K7"
            out.append(finding("mark_frames", rule, ly["draw0"], f"{what} frames \"{label or 'its value'}\" "
                               f"{tall:.0f} px tall at {s:.2f}x: under {need} px "
                               + ("at the rest zoom" if rest else "where the view was widened to fit" if fitted else
                                  "at full frame (zoom none)" if overview and s < level else "zoomed past the rest")
                               + " (K7, R283: a mark around small text comes with the zoom that makes it readable)"
                               + (f" (listed: \"{label}\" is in the exercise's checks.named_ignore"
                                  + (f": {ignore_why[:200]}" if ignore_why else "") + ")" if exempt else ""),
                               step=ly["step"], text=label, px=round(tall, 1), zoom=round(s, 2)))
    return out


KIND_WORDS = re.compile(r"\b(?:map|chart|bars?|list|table|view|visual|sheet|dashboard|grid|legend|canvas)\b", re.I)
PART_WORDS = re.compile(r"(?:'s)?\s+(?:titles?|names?|headers?|items?|rows?|columns?|cells?|tabs?|buttons?|icons?|"
                        r"menus?|labels?|legends?|toolbars?|axis|axes|pills?|shelf|shelves|cards?|filters?|captions?|"
                        r"zones?|borders?|edges?|corners?|marks?|tooltips?)\b", re.I)   # "sheet titles": the titles
P4_COVER = 0.85             # a box naming a whole thing covers at least this share of the element it sits in
P4_WHOLE = 0.95             # an element this much inside a box is framed whole by it
P4_PART = 0.5               # and counts as what the box frames when it is at least this share of the box


def logged_elements(run, W, H):
    """The elements the take logged ({box (frame px, clipped to the frame): [step ids]}): every run log event's
    target box, through the calibration's geometry (as the planner's css_px)."""
    try:
        cal = json.loads((Path(run) / "calibration.json").read_text(encoding="utf-8"))
        g = cal["geometry_measured"]
        ox, oy, k = g["viewport_origin_px"]["x"], g["viewport_origin_px"]["y"], g["px_per_css"]
        lines_ = (Path(run) / "runlog.jsonl").read_text(encoding="utf-8").splitlines()
    except (OSError, KeyError, ValueError):
        return {}
    out = {}
    for line in lines_:
        e = json.loads(line) if line.strip() else {}
        b = e.get("target_css_box") if e.get("record") == "event" else None
        if not b or (e.get("detail") or {}).get("gesture"):
            continue
        box = (max(0.0, ox + b["x"] * k), max(0.0, oy + b["y"] * k), min(float(W), ox + (b["x"] + b["width"]) * k),
               min(float(H), oy + (b["y"] + b["height"]) * k))
        if box[2] > box[0] and box[3] > box[1]:
            out.setdefault(tuple(round(v, 1) for v in box), []).append(e.get("step_id"))
    return out


def check_mark_objects(run, plan, by_id, elements=None):
    """P4 (R479; Dashboard round 1, 01:43 and 01:49: two rectangles on "the map" were a hand box, "the lower 48", set
    by eye and never measured, which stopped short of New England; the camera framed the box, so the view cut the map
    off too, and nothing checked either, since P4 compares a box with the words OCR reads inside it and "map" has no
    label): a rectangle or highlight with a fixed box whose at_word names a whole thing (KIND_WORDS: "the map", "the
    whole chart") against the elements the take logged (logged_elements). When the box frames no element whole and
    the smallest element it sits in is more than it frames (it covers under P4_COVER of it), the box frames part of
    the thing it names: P4 fails, with the element's box. And that element stays in view while the mark is up (K3,
    R479): cut off by the camera, it fails too."""
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    elements = logged_elements(run, W, H) if elements is None else elements
    area = lambda b: max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    inter = lambda a, b: area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))
    out = []
    for ly, m in zip((plan.get("marks") or {}).get("layers") or [], mark_entries(plan, by_id)):
        box = ((m or {}).get("target") or {}).get("box")
        if m is None or ly["kind"] not in ("rect", "highlight") or not box:
            continue
        aw = m.get("at_word") or ""
        kind = KIND_WORDS.search(aw)
        labels = ((by_id.get(ly["step"]) or {}).get("narration") or {}).get("labels") or []
        if not kind or kind.group(0)[0].isupper() or any(kind.group(0).lower() in lb.lower() for lb in labels) \
                or PART_WORDS.match(aw[kind.end():]):   # a name ("Flights Dashboard"), or a part of the thing
            continue                                     # ("sheet titles", "the map's legend")
        box = tuple(box)
        if any(inter(e, box) >= P4_WHOLE * area(e) and area(e) >= P4_PART * area(box) for e in elements):
            continue                                       # it frames a logged thing whole (the bars' scene)
        holds = [e for e in elements if e[0] <= box[0] + 4 and e[1] <= box[1] + 4 and e[2] >= box[2] - 4
                 and e[3] >= box[3] - 4 and area(e) > area(box)]
        if not holds:
            continue
        e = min(holds, key=area)
        what = f"the {ly['kind']} mark of {ly['step']} on \"{m.get('at_word')}\""
        if area(box) < P4_COVER * area(e):
            out.append(finding("mark_frames", "P4", ly["draw0"], f"{what} frames {area(box) / area(e):.0%} of the "
                               f"{kind.group(0).lower()} it names: its box {tuple(round(v) for v in box)} sits inside "
                               f"the logged element {tuple(round(v) for v in e)} (P4, R479: frame the whole thing, "
                               "with its logged box)", step=ly["step"], box=[round(v) for v in box],
                               element=[round(v) for v in e]))
            t = min(ly["draw1"] + 0.2, ly["fade0"])
            sb = _screen_box(keys, t, e, W, H)
            cut = {k: round(v) for k, v in {"left": -sb[0], "top": -sb[1], "right": sb[2] - W,
                                             "bottom": sb[3] - H}.items() if v > P4_TOL}
            if cut:
                out.append(finding("mark_frames", "K3", t, f"the view cuts off the {kind.group(0).lower()} "
                                   f"{ly['step']}'s mark names, by " + ", ".join(f"{v} px at its {k}" for k, v in
                                                                                  cut.items())
                                   + f" ({cam.cam_at(keys, t, W, H)[0]:.2f}x; R479: the view holds all of it)",
                                   step=ly["step"], element=[round(v) for v in e], off=cut))
    return out


def check_must_read(run, plan, by_id, out_dir):
    """K11 (R336; PHONE_TEXT_r1.md): the words a step's `reads` lists (typed text, a setting to copy, a value read out)
    are READ_FLOOR_PX tall in the output frame while its line plays, or the check fails, and READ_AIM_PX or they're
    listed. Size is OCR's word box, as K7's. Each word is judged at its tallest on two frames, the line's middle and its
    last 0.3 s, since a typed word appears partway; one OCR doesn't read at all is listed for a look at the frame."""
    from pipeline.edit import linecheck as lc
    jobs = []
    for n in plan["narration"]:
        words = (by_id.get(n["step"]) or {}).get("reads") or []
        if words:
            t0, t1 = n["start"], n["start"] + n["length"]
            jobs.append((n["step"], words, [round((t0 + t1) / 2, 2), round(t1 - 0.3, 2)]))
    if not jobs:
        return []
    times = sorted({t for _, _, ts in jobs for t in ts})
    import hashlib
    sig = hashlib.sha256(json.dumps([plan["camera"], plan["segments"]], sort_keys=True).encode()).hexdigest()[:10]
    fdir = out_dir / f"read_frames_{sig}"
    paths = lc.frames(run, plan, times, fdir)
    seen = lc.ocr(fdir)
    seen_at = {t: seen.get(p.name, []) for t, p in zip(times, paths)}
    out = []
    for step, words, ts in jobs:
        for word in words:
            hits = [(h[3] - h[1], t) for t in ts for h in find_on_screen(word, seen_at[t])]
            if not hits:
                out.append(finding("must_read", "K11 unread", ts[0], f"{step}: OCR doesn't read \"{word}\" on its "
                                   "frames: look at the frame", step=step, text=word))
                continue
            tall, t = max(hits)
            if tall < READ_AIM_PX:
                out.append(finding("must_read", "K11" if tall < READ_FLOOR_PX else "K11 aim", t, f"{step}: \"{word}\" "
                                   f"is {tall:.0f} px tall at {cam.cam_at(plan['camera'], t, plan['width'], plan['height'])[0]:.2f}x"
                                   f": under the {READ_FLOOR_PX if tall < READ_FLOOR_PX else READ_AIM_PX} px "
                                   + ("floor" if tall < READ_FLOOR_PX else "aim"), step=step, text=word, px=round(tall, 1)))
    return out


# R303: words that sound alike, in groups, each word with its sense (a digit and its word are one sense)
SOUNDALIKE = [{"to": "to", "too": "too", "two": "2", "2": "2"}, {"for": "for", "fore": "for", "four": "4", "4": "4"},
              {"won": "won", "one": "1", "1": "1"}, {"ate": "ate", "eight": "8", "8": "8"},
              {"sum": "sum", "some": "some"}, {"sight": "sight", "site": "site", "cite": "site"},
              {"weather": "weather", "whether": "whether"}, {"no": "no", "know": "know"},
              {"new": "new", "knew": "knew"}, {"right": "right", "write": "write"},
              {"there": "there", "their": "their", "they're": "they're"}, {"our": "our", "hour": "hour"},
              {"whole": "whole", "hole": "hole"}, {"rows": "rows", "rose": "rose"}, {"role": "role", "roll": "roll"},
              {"sale": "sale", "sail": "sail"}, {"by": "by", "buy": "buy", "bye": "by"},
              {"wait": "wait", "weight": "weight"}]
SOUNDALIKE_NEAR = 2                 # words either side of the spoken one that tie it to the item's text


def check_soundalike(plan, under):
    """R303 (David, Redshift round 2c, 10:34: "into Values too" while the well reads "Values (2)"; "anything we are
    talking about on the screen, not just anything on the screen"): a spoken word that sounds like a different word
    shown in an item the line is talking about. The items are the marks up during the line, with the text under each
    (check_named's `under`: (mark, OCR words at the mark's time)); a hit needs the item's text to hold a word of the
    same sound group in another sense ("2" for "too") and a word spoken within SOUNDALIKE_NEAR of it ("Values")."""
    sense = {w: (g, s_) for g, grp in enumerate(SOUNDALIKE) for w, s_ in grp.items()}
    norm = lambda w: re.sub(r"[^\w']", "", w.lower())
    out = []
    for n in plan["narration"]:
        text = n.get("display_text") or n.get("text", "")
        t0, t1 = n["start"], n["start"] + (n.get("length") or n.get("audio_s") or 0.0)
        items = [ws for m, ws in under if m["draw0"] < t1 and m["fade1"] > t0]
        spoken = [norm(w) for w in re.findall(r"[\w']+", text)]
        for i, w in enumerate(spoken):
            if w not in sense or not items:
                continue
            g, s_ = sense[w]
            near = {x for x in spoken[max(0, i - SOUNDALIKE_NEAR):i] + spoken[i + 1:i + 1 + SOUNDALIKE_NEAR]
                    if len(x) >= 3 and x not in sense and x not in STOP_NEAR}
            for ws in items:
                shown = {norm(x[0]) for x in ws}
                clash = sorted(x for x in shown if x in sense and sense[x][0] == g and sense[x][1] != s_)
                tie = sorted(near & shown)
                if clash and tie:
                    out.append(finding("soundalike", "R303", t0, f"{n['step']} says \"{w}\" beside \"{tie[0]}\" "
                                       f"while the item it talks about shows \"{clash[0]}\": reword it", step=n["step"],
                                       word=w, shown=clash[0]))
                    break
    return out


STOP_NEAR = {"the", "and", "its", "this", "that", "then", "into", "with", "from", "goes", "also"}


# --------------------------------------------------------------------------------- typed-field flicker (R183)
def _gray_frames(video, t0, t1, fps, scale=2):
    """Grey frames of the source from t0 to t1, every frame, at 1/scale size: (first frame number, array)."""
    from PIL import Image
    k0, k1 = int(t0 * fps), int(t1 * fps) + 1
    W, H = 1920 // scale, 1080 // scale
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{max(0, k0 / fps - 1):.3f}", "-i", str(video), "-ss",
                          f"{k0 / fps - max(0, k0 / fps - 1):.3f}", "-frames:v", str(k1 - k0), "-vf",
                          f"scale={W}:{H},format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    a = np.frombuffer(raw, np.uint8)
    return k0, a[:len(a) // (W * H) * W * H].reshape(-1, H, W).astype(np.int16)


def alternation(fr, box=None, back=8, same=0.12, moved=0.3):
    """Frames where the picture goes back to what it was a few frames before (A..B..A): [(i, j, d_prev)], frame i
    matching frame j (2 to `back` frames earlier, mean difference under `same`) while differing from frame i-1 by more
    than `moved`. box (x0, y0, x1, y1) in the arrays' px limits it to the field. Typing only moves forward (each letter
    adds); an autofill preview that comes and goes (Edge's saved "MM/dd/yyyy" between "MM" and "MM/d", two frames
    each, round 7 at 00:03:38) keeps going back; a blinking caret goes back about twice a second."""
    if box:
        fr = fr[:, box[1]:box[3], box[0]:box[2]]
    d = lambda a, b: float(np.mean(np.abs(fr[a] - fr[b])))
    out = []
    for i in range(2, len(fr)):
        dp = d(i, i - 1)
        if dp <= moved:
            continue
        j = next((j for j in range(i - 2, max(-1, i - back - 1), -1) if d(i, j) < same), None)
        if j is not None:
            out.append((i, j, round(dp, 2)))
    return out


def check_flicker(run, plan, scale=2):
    """R183: each typing step's footage that the edit shows, the field (where the typing changes the picture) frame by
    frame; three or more A-B-A flips fail, and a `drop` from type0 to type1 is proposed (as p2.39's)."""
    cal = json.loads((run / "calibration.json").read_text(encoding="utf-8"))
    tv = lambda t: cal["offset_s"] + cal["scale"] * t
    fps = plan["fps"]
    evs = [json.loads(l) for l in (run / "runlog.jsonl").read_text(encoding="utf-8").splitlines()[1:] if l.strip()]
    spans = {}
    for e in evs:
        if e.get("phase") in ("type_start", "type_end"):
            spans.setdefault(e["step_id"], {})[e["phase"]] = tv(e["t_mono"])
    out = []
    for sid, sp in spans.items():
        if "type_start" not in sp or "type_end" not in sp:
            continue
        s0, s1 = sp["type_start"] - 0.1, sp["type_end"] + 0.4
        shown = []                                    # the source frames the edit plays from this span
        for seg in plan["segments"]:
            if seg["type"] != "clip":
                continue
            a, b = max(s0, seg["src_in"]), min(s1, seg["src_out"])
            if b > a:
                shown.append((a, b, seg["t"] + (a - seg["src_in"]) / seg["speed"], seg["speed"]))
        if not shown:
            continue
        k0, fr = _gray_frames(run / plan["video"], s0, s1, fps, scale)
        if len(fr) < 4:
            continue
        ch = np.abs(np.diff(fr, axis=0)).max(axis=0) > 24     # where the typing changed anything: the field
        ys, xs = np.nonzero(ch)
        if not len(xs):
            continue
        box = (max(0, xs.min() - 2), max(0, ys.min() - 2), xs.max() + 3, ys.max() + 3)
        flips = [(k0 + i) / fps for i, *_ in alternation(fr, box)]
        seen = [f for f in flips if any(a <= f <= b for a, b, *_ in shown)]
        if len(seen) >= 3:
            a, b, t_e, speed = next(x for x in shown if x[0] <= seen[0] <= x[1])
            t = t_e + (seen[0] - a) / speed           # source seconds to edit seconds (typing may be sped up, R67)
            out.append(finding("flicker", "R183", t, f"{sid}: the typed field flickers ({len(seen)} returns to an "
                               f"earlier picture in "
                               f"{seen[-1] - seen[0] + 1 / fps:.2f} s of footage the edit shows); show it pasted: "
                               f"\"drop\": [{{\"from\": \"type0\", \"to\": \"type1\"}}] on the step",
                               step=sid, box_src=[int(v * scale) for v in box],
                               src_flips=[round(f, 3) for f in seen]))
    return out


# --------------------------------------------------------------------------------------- double breaths (R181)
def check_breaths(run, plan):
    from pipeline.narration import breaths as br
    pcs = br.placed(run, plan, CACHE)
    ws = br.placed_words(plan, CACHE)
    out = []
    for p in pcs:
        if p["pieces"] > 1 and p["piece"] == 0:
            out.append(finding("breaths", "R181", p["t0"], f"{p['step']}: a beat splits a breath ({p['src_t0']:.2f} to "
                               f"{p['src_t1']:.2f} s of its clip): part of it, a pause, then the rest", step=p["step"]))
    for a, b in br.doubles(pcs, ws):
        if a["line"] == b["line"] and a["breath"] == b["breath"]:
            continue                                  # the split breath above, already reported
        out.append(finding("breaths", "R181", a["t0"], f"two breaths {b['t0'] - a['t0']:.2f} s apart with no speech "
                           f"between ({a['step']} at {tc(a['t0'])}, {b['step']} at {tc(b['t0'])}): mute the first",
                           step=a["step"]))
    return out


# ------------------------------------------------------------------------------------------------ S12 (R415)
VOICE_FLOOR_DB = -40.0       # S12: a dropped stretch holds voice when two 50 ms windows in a row are over this ...
VOICE_BELOW_REF_DB = 14.0    # ... and within this of the clip's speech (its 90th-percentile window): words sit near the
VOICE_WIN_S = 0.05           # speech, a word's decay and a breath 16 to 27 dB under it (Fable's M1: Redshift p2.08's
VOICE_HOLD = 2               # decay -32.8 dB against -13 isn't voice; p1.12a's lost "new name." at -14 is)
VOICE_MIN_S = 0.02           # a dropped stretch shorter than this is rounding, not a cut
MUTED_TOL_S = 0.005          # a dropped stretch within a muted breath's span (R181), give or take this, isn't a cut


def _clip_samples(path):
    """A WAV's samples as floats, the channels mixed, and its rate."""
    import wave
    import numpy as np
    with wave.open(str(path)) as w:
        n, ch, sw, sr = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate()
        raw = w.readframes(n)
    dt = {1: np.uint8, 2: np.int16, 4: np.int32}[sw]
    x = np.frombuffer(raw, dtype=dt).astype(np.float64)
    x = (x - 128.0) / 128.0 if sw == 1 else x / float(np.iinfo(dt).max)
    return x.reshape(-1, ch).mean(axis=1), sr


def _windows_db(x, sr, a, b, win):
    """The level in dB of [a, b) s of x, window by window from its exact first sample (Fable's M2), win s each; a last
    part shorter than a window counts when it's at least half one."""
    import numpy as np
    i0, i1, k = int(round(a * sr)), min(len(x), int(round(b * sr))), max(1, int(round(win * sr)))
    out = []
    for i in range(i0, i1, k):
        seg = x[i:min(i + k, i1)]
        if len(seg) >= k / 2 or (not out and len(seg)):
            out.append(20 * np.log10(max(float(np.sqrt((seg ** 2).mean())), 1e-9)))
    return np.array(out)


def _clip_db(path, win=VOICE_WIN_S):
    """A WAV's level in dB, window by window from its start (win s each), and the windows' length."""
    x, sr = _clip_samples(path)
    return _windows_db(x, sr, 0.0, len(x) / sr, win), win


def dropped_spans(n):
    """The stretches of a narration line's recording the plan doesn't play: before its first part's in, between parts
    (a part's in past the last one's out) and after its last part's out, up to the clip's audio_s. [(a, b)] seconds. A
    muted double breath's first inhale (n["muted"], R181) is left out on purpose, not cut: its span comes out of the
    stretch it sits in, whole or in part (Fable's L5: an inhale abutting a cut was measured as voice)."""
    parts = sorted(n.get("parts") or [], key=lambda p: p["in"])
    if not parts or n.get("audio_s") is None:
        return []
    out, pos = [], 0.0
    for p in parts:
        if p["in"] - pos > VOICE_MIN_S:
            out.append((round(pos, 4), round(p["in"], 4)))
        pos = max(pos, p["out"])
    if n["audio_s"] - pos > VOICE_MIN_S:
        out.append((round(pos, 4), round(n["audio_s"], 4)))
    muted = sorted((m[0] - MUTED_TOL_S, m[1] + MUTED_TOL_S) for m in n.get("muted") or [])
    kept = []
    for a, b in out:
        for m0, m1 in muted:                          # each muted span comes out of the stretch
            if m1 <= a or m0 >= b:
                continue
            if m0 - a > VOICE_MIN_S:
                kept.append((a, round(m0, 4)))
            a = max(a, round(m1, 4))
        if b - a > VOICE_MIN_S:
            kept.append((a, b))
    return kept


def holds_voice(w, loud, hold=VOICE_HOLD):
    """S12: hold windows in a row over loud (one, for a stretch too short to have hold)."""
    need = min(hold, len(w))
    run = 0
    for v in w:
        run = run + 1 if v > loud else 0
        if need and run >= need:
            return True
    return False


def check_voice_cut(run, plan):
    """S12 (R415, David 2026-11-04: "The text displays but the audio is cut."): every recorded clip plays to its end.
    For each narration line, each stretch of its clip the plan doesn't play (dropped_spans: a muted breath isn't one) is
    measured in the clip itself (run/<src>), from its exact first sample; VOICE_HOLD windows in a row over the clip's
    speech less VOICE_BELOW_REF_DB (and over VOICE_FLOOR_DB) is voice cut off, a finding at the edit time it's lost. A
    silent tail, a word's decay and a breath pass. A clip that can't be read is a finding too (the check can't vouch
    for it)."""
    import numpy as np
    run, out = Path(run), []
    for n in plan.get("narration") or []:
        spans = dropped_spans(n)
        if not spans:
            continue
        name = n.get("step") or n.get("line_id")
        try:
            x, sr = _clip_samples(run / n["src"])
        except Exception as e:                            # noqa: BLE001 (any unreadable clip is reported, not raised)
            out.append(finding("voice_cut", "R415", n["start"], f"{name}: its clip {n.get('src')} can't be read to "
                               f"measure what the plan drops ({type(e).__name__}): S12 unchecked"))
            continue
        speech = float(np.percentile(_windows_db(x, sr, 0.0, len(x) / sr, VOICE_WIN_S), 90))
        loud = max(VOICE_FLOOR_DB, speech - VOICE_BELOW_REF_DB)
        for a, b in spans:
            w = _windows_db(x, sr, a, b, VOICE_WIN_S)
            if holds_voice(w, loud):
                parts = sorted(n["parts"], key=lambda p: p["in"])
                before = [p for p in parts if p["out"] <= a + 1e-6]
                t = (before[-1]["at"] + before[-1]["out"] - before[-1]["in"]) if before else n["start"]
                out.append(finding("voice_cut", "R415", t, f"{name}: {b - a:.2f} s of its clip ({a:.2f} to {b:.2f} s) "
                                   f"isn't played, and it holds voice ({float(w.max()):.0f} dB, the clip's speech "
                                   f"{speech:.0f} dB): the line is cut off (S12); the footage holds or the next line "
                                   "waits"))
    return out


def check_voice_tail(run, plan):
    """S12's tail (R415; David 2026-11-07, Tableau Bullet's 03:17: "taxi out" lost its "t"): a line whose clip plays to
    its own end, and that clip (the engine's, audio_cache/<key>.mp3; the run's copy when the cache has none) stops on
    its last word: pipeline.narration.tailcut's "cut_word" (a stop's closure, then its release cut by the file's end)
    or "runs_on" (still speaking at the end). A finding at the edit time the line ends. An inhale cut in the clip's
    trailing silence ("cut_breath") leaves the words whole and isn't one (the narration build lists it)."""
    from pipeline.narration import tailcut
    run, out = Path(run), []
    for n in plan.get("narration") or []:
        parts = sorted(n.get("parts") or [], key=lambda p: p["in"])
        if not parts or n.get("audio_s") is None or abs(parts[-1]["out"] - n["audio_s"]) > 0.02:
            continue                                      # the plan trims the end: check_voice_edges' business
        name = n.get("step") or n.get("line_id")
        src = CACHE / f"{Path(n['src']).name.split('.')[0]}.mp3"
        try:
            r = tailcut.check(src if src.exists() else run / n["src"])
        except Exception as e:                            # noqa: BLE001 (any unreadable clip is reported, not raised)
            out.append(finding("voice_tail", "R415", n["start"], f"{name}: its clip can't be read to measure its end "
                               f"({type(e).__name__}): S12's tail unchecked"))
            continue
        if r["verdict"] in tailcut.FINDINGS:
            p = parts[-1]
            out.append(finding("voice_tail", "R415", p["at"] + p["out"] - p["in"], f"{name}: {tailcut.describe(r)} "
                               f"(S12): voice it again with another seed", step=n.get("step")))
    return out


def check_mid_sentence(plan):
    """S14 (R502, David 2026-11-06 on Pivot Table's 00:51: "my issue is that this is in the middle of sentence"): a
    sentence split across two lines keeps a sentence's pace: the silence heard from the first line's last word to the
    next line's first is at most the pacing's mid_sentence_max_s (house 0.8 s), not S4's 2 s ceiling. Read off the
    plan (plan.mid_sentence_silences); no audio."""
    from pipeline.edit.plan import MID_SENTENCE_MAX_S, mid_sentence_silences
    cap = ((plan.get("settings") or {}).get("pacing") or {}).get("mid_sentence_max_s", MID_SENTENCE_MAX_S)
    out = []
    for gap, said, n, n2 in mid_sentence_silences(plan.get("narration") or [], cap):
        tail = " ".join((n.get("display_text") or "").split()[-4:])
        head = " ".join((n2.get("display_text") or "").split()[:3])
        out.append(finding("mid_sentence", "R502", said, f"{n['step']} -> {n2['step']}: {gap:.2f} s of silence inside "
                           f"the sentence \"...{tail}\" / \"{head}...\", over the {cap:.1f} s a sentence split across "
                           "two lines allows (S14); shorten the screen's wait in the footage, start the next line's "
                           "first words during it (its name still after its mark), or end the sentence at the step"))
    return out


def check_heard_silence(plan):
    """S4 (R25, R82, R473; loop build 4a, Fable's two stops on 05-C r5): no heard silence, from one line's last word
    to the next line's first, at or over the pacing's max_silence_s (house 2 s), on the plan's own word timing
    (pipeline.edit.s4_heard.plan_findings). The line check always listed it; the round's precheck now stops on it,
    so a step made silent (its line removed) is re-checked for the gap it leaves before anything renders. The
    final's own sound is measured by final_remotion's s4 check."""
    from pipeline.edit import s4_heard
    ceiling = s4_heard.ceiling_of(plan)
    out = []
    for gap, said, a, b, words in s4_heard.plan_findings(plan):
        out.append(finding("heard_silence", "S4", said, f"{a} -> {b}: {gap:.2f} s of heard silence from the last word "
                           f"to \"{words}...\", at or over the {ceiling:.1f} s ceiling; close it with narration, a "
                           "shorter wait in the footage or the next line sooner (a step made silent leaves its gap)"))
    return out


def check_run_on(plan):
    """S12, S13 (job Q1, Y1's proposal 2; 21's r9: p4.20 placed 0.23 s early, the run-on trim cut p4.19's "dots"): on
    the plan's own word timing, no audio. A line whose played part ends before its last aligned word's end plus the
    decay margin (plan.RUN_ON_DECAY_S), short of its clip's end, has had its last word cut ("voice_word_cut"); a next
    line whose clip starts before that point was placed early, so the two clips overlap on the word ("run_on"). Each
    a stop in the round's precheck; on a passed video the caller lists it."""
    from pipeline.edit.plan import RUN_ON_DECAY_S, shifted
    from pipeline.narration import timing
    nar, out = plan.get("narration") or [], []
    for i, n in enumerate(nar):
        parts = sorted(n.get("parts") or [], key=lambda p: p["in"])
        try:
            ws = timing.of(n)["words"]
        except Exception:                                 # noqa: BLE001 (no timing: the voice checks report it)
            continue
        if not parts or not ws:
            continue
        word = (ws[-1].get("word") or "").strip()
        need = ws[-1]["end"] + RUN_ON_DECAY_S             # clip time: the last word and its decay
        p = parts[-1]
        bts = [tuple(x) for x in n.get("beats", [])]
        said = n["start"] + shifted(need, bts)            # edit time
        if p["out"] < min(need, n.get("audio_s") or need) - 1e-3 and p["in"] <= ws[-1]["end"]:
            out.append(finding("voice_word_cut", "S12", p["at"] + p["out"] - p["in"], f"{n['step']}: its clip plays to "
                               f"{p['out']:.2f} s, but its last word (\"{word}\") ends at {ws[-1]['end']:.2f} s and its "
                               f"decay at {need:.2f} s: the word is cut (S12, S13); place the next line later",
                               step=n.get("step")))
        elif i + 1 < len(nar) and nar[i + 1]["start"] < said - 1e-3:
            n2 = nar[i + 1]
            out.append(finding("run_on", "S13", n2["start"], f"{n2['step']}: its clip starts {said - n2['start']:.2f} s "
                               f"before {n['step']}'s last word (\"{word}\") and its decay have ended: the two clips "
                               "overlap on the word, and the run-on trim would cut it (S12, S13); place the line later",
                               step=n2.get("step")))
    return out


EDGE_WIN_S = 0.05            # S13 (R418): the stretch before a line's played end that must be silence ...
EDGE_SILENCE_DB = -50.0      # ... under this, in 10 ms windows (clean clip ends measure -75 to -86 dB; Level-Aware r11's
EDGE_STEP_S = 0.01           # p1.18 end -40 to -23, its p2.15 end on "overall" -20 to -16, p1.12a's cut -16 to -14)
EDGE_STOP_DB = -30.0         # R680 (3) (David, 2026-12-05): the plan's own edit stops the round only louder than this;
#                              at or under it, "R418 listed" (on 22's round 9 he heard -16 and -22 dB as a skip and a
#                              cut word, and not -33 to -48 dB)


def _edge_db_shown(top, loud):
    """A voice edge's level as the finding shows and stores it: one decimal, or as many more (up to six) as it takes
    to land on the same side of EDGE_STOP_DB as the decision made on the unrounded level, so a stop never reads -30.0
    dB (job Q3, the R108 review's second pass: -29.97 is a stop, R680 (3), and one decimal would show it as -30.0, the
    level R680 lists)."""
    for d in range(1, 7):
        s = f"{top:.{d}f}"
        if (float(s) > EDGE_STOP_DB) == loud:
            return s
    return repr(top)                                       # closer than six decimals: the level itself


def check_voice_edges(run, plan):
    """S13 (R418, David 2026-11-04: an edit on a word's tail pops and can eat the word): every point where a line's
    played part ends (a part's out: a trim, the first side of a beat's split, the clip's own end, where the next line
    butts on) lands in silence clear of the last word's decay: the EDGE_WIN_S before it, in EDGE_STEP_S windows, all
    under EDGE_SILENCE_DB. A part's start isn't checked: a clip, or the part after a beat, begins on its next word's
    onset, not a word's end. The plan's own edits are a finding each, at their edit time; the clips whose own end is on
    a decay are one finding (Fable's L4: the voicing build's trims, one fix for all of them), at the first one's time.
    A clip that can't be read is left to check_voice_cut's finding."""
    run, out, ends = Path(run), [], []
    for n in plan.get("narration") or []:
        parts = n.get("parts") or []
        if not parts:
            continue
        try:
            x, sr = _clip_samples(run / n["src"])
        except Exception:                                  # noqa: BLE001 (check_voice_cut reports it)
            continue
        name = n.get("step") or n.get("line_id")
        for p in parts:
            e = p["out"]
            w = _windows_db(x, sr, max(0.0, e - EDGE_WIN_S), e, EDGE_STEP_S)
            if not len(w) or float(w.max()) <= EDGE_SILENCE_DB:
                continue
            t, top = p["at"] + (e - p["in"]), float(w.max())
            if abs(e - (n.get("audio_s") or -1)) < 1e-3:
                ends.append((t, name, top))
            else:
                loud = top > EDGE_STOP_DB                  # R680 (3): a stop only louder than EDGE_STOP_DB
                shown = _edge_db_shown(top, loud)
                out.append(finding("voice_edge", "R418" if loud else "R418 listed", t,
                                   f"{name}: an edit at {e:.2f} s of its clip isn't in silence: "
                                   f"{shown} dB within {EDGE_WIN_S * 1000:.0f} ms before it (silence is under "
                                   f"{EDGE_SILENCE_DB:.0f} dB): it lands on a word's decay and pops (S13); move it into "
                                   "the silence past the word, with a short fade"
                                   + ("" if loud else f" (at or under {EDGE_STOP_DB:.0f} dB: listed, R680)"),
                                   edit="plan", level_db=float(shown)))    # job Q1 (Y1's proposal 3): the plan's
                                                          # own edit, a precheck stop above EDGE_STOP_DB (R680)
    if ends:
        ends.sort()
        out.append(finding("voice_edge", "R418", ends[0][0], f"{len(ends)} clip(s) end on their own last word's decay, "
                           f"its own end above {EDGE_SILENCE_DB:.0f} dB within {EDGE_WIN_S * 1000:.0f} ms (S13): "
                           + ", ".join(f"{nm} at {tc(t)} ({top:.0f} dB)" for t, nm, top in ends)
                           + ". The voicing build cut them there: pad each clip's end into the silence and fade it",
                           edit="voicing"))
    return out

# ------------------------------------------------------------------------- still checks (overlays: R179, R187)
def _ocr_image(png):
    from pipeline.edit import linecheck as lc
    tmp = Path(png).parent / f"_ocr_{Path(png).stem}"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    shutil.copy2(png, tmp / "a.png")
    try:
        return lc.ocr(tmp).get("a.png", [])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def ocr_many(pngs):
    """{png path: OCR words} for several images in one Windows OCR call."""
    from pipeline.edit import linecheck as lc
    pngs = [Path(p) for p in pngs]
    if not pngs:
        return {}
    tmp = pngs[0].parent / "_ocr_batch"
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    try:
        for i, p in enumerate(pngs):
            shutil.copy2(p, tmp / f"{i:03d}.png")
        res = lc.ocr(tmp)
        return {str(p): res.get(f"{i:03d}.png", []) for i, p in enumerate(pngs)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def overlay_words(composite_png, alpha_png, words=None):
    """OCR words of the overlay's own text: on the composite, where the overlay layer is solid. words: the
    composite's OCR, if already read (ocr_many)."""
    from PIL import Image
    a = np.asarray(Image.open(alpha_png).convert("RGBA").getchannel("A"))
    out = []
    for w in (_ocr_image(composite_png) if words is None else words):
        x, y, ww, hh = (int(round(v)) for v in w[1:])
        if ww < 4 or hh < 4 or len(re.sub(r"\W", "", w[0])) < 2:   # a tick or a pin read as "V": a shape, not text
            continue
        cx, cy = min(a.shape[1] - 1, x + ww // 2), min(a.shape[0] - 1, y + hh // 2)
        if a[cy, cx] > 200:
            out.append(w)
    return out


def ink_and_ground(rgb, box):
    """The text's ink and what is right behind it in a word box: the pixels split by luminance (the larger group is the
    ground); the ink is the group's most extreme tenth (antialiased edges aside)."""
    x0, y0, x1, y1 = box
    px = rgb[y0:y1, x0:x1].reshape(-1, 3).astype(float)
    if len(px) < 20:
        return None
    lum = px @ np.array([0.2126, 0.7152, 0.0722])
    lo, hi = np.percentile(lum, 5), np.percentile(lum, 95)
    if hi - lo < 4:
        return None
    thr = (lo + hi) / 2
    dark, light = px[lum < thr], px[lum >= thr]
    ground, ink = (light, dark) if len(light) >= len(dark) else (dark, light)
    gl = ground @ np.array([0.2126, 0.7152, 0.0722])
    il = ink @ np.array([0.2126, 0.7152, 0.0722])
    g = tuple(np.median(ground, axis=0))
    k = ink[np.argsort(il)[: max(1, len(il) // 10)]] if np.median(il) < np.median(gl) else \
        ink[np.argsort(il)[-max(1, len(il) // 10):]]
    return tuple(np.median(k, axis=0)), g


def text_contrast(composite_png, alpha_png, t=None, label="", words=None):
    """R179: each word of the overlay's text at least 7:1 against what is right behind it, and nothing see-through
    behind it (the layer's alpha around the word fully opaque)."""
    from PIL import Image
    rgb = np.asarray(Image.open(composite_png).convert("RGB"))
    a = np.asarray(Image.open(alpha_png).convert("RGBA").getchannel("A"))
    out = []
    for w in overlay_words(composite_png, alpha_png, words):
        x, y, ww, hh = (int(round(v)) for v in w[1:])
        box = (max(0, x - 3), max(0, y - 3), min(rgb.shape[1], x + ww + 3), min(rgb.shape[0], y + hh + 3))
        r = ink_and_ground(rgb, box)
        if r:
            cr = ratio(r[0], r[1])
            if cr < MIN_RATIO:
                out.append(finding("contrast", "R179", t, f"{label}\"{w[0]}\" is {cr:.2f}:1 against what is behind it "
                                   f"(ink {'#%02x%02x%02x' % tuple(int(v) for v in r[0])} on "
                                   f"{'#%02x%02x%02x' % tuple(int(v) for v in r[1])}), under 7:1",
                                   word=w[0], ratio=round(cr, 2), box=list(box)))
        ring = a[box[1]:box[3], box[0]:box[2]]
        if ring.size and np.percentile(ring, 10) < 250:
            out.append(finding("contrast", "R179", t, f"{label}\"{w[0]}\" sits on a see-through background (the "
                               f"overlay's alpha behind it {int(np.percentile(ring, 10))} of 255)", word=w[0],
                               box=list(box)))
    return out


def see_through(alpha_png, t=None, label=""):
    """R179, R164: inside an overlay's solid body, no see-through part (a panel at 96%, a pipe left hollow). The body is
    the alpha's solid area filled in; its outer 6 px (antialiasing, the shadow) is left out."""
    from PIL import Image, ImageFilter
    im = Image.open(alpha_png).convert("RGBA").getchannel("A")
    solid = im.point(lambda v: 255 if v > 200 else 0)
    if not solid.getbbox():
        return []
    body = solid.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.MinFilter(15))   # close small holes
    inner = np.asarray(body.filter(ImageFilter.MinFilter(13))) > 0
    a = np.asarray(im)
    part = inner & (a > 8) & (a < 245)
    hollow = inner & (a <= 8)
    n = int(inner.sum())
    out = []
    if n and (part.sum() + hollow.sum()) / n > 0.005:
        ys, xs = np.nonzero(part | hollow)
        out.append(finding("see_through", "R179", t, f"{label}{(part.sum() + hollow.sum()) / n:.1%} of the overlay's "
                           f"body is see-through (alpha under 245), around x {int(np.median(xs))}, y {int(np.median(ys))}",
                           share=round(float((part.sum() + hollow.sum()) / n), 4)))
    return out


DESCENDS = set("gjpqyQJ,;()[]{}/@$|\\")               # letters and marks that reach below the baseline (a "\" is
                                                      # also OCR's misread of a comma: "Color," read "Co\otl", job HG2)


GLYPH_PAD = 0.25                 # a word's box padded this share of its height above and below to measure it (R187)
BASE_PCT = 75                    # a word's baseline: this percentile of its ink columns' lowest ink row (R187)
BASE_SWASH_PX = 4                # ... used only within this many px (or BASE_SWASH_SHARE of the word's ink height)
BASE_SWASH_SHARE = 0.08          # of its lowest ink row (a swash dips 3 px); else the lowest row (loop build 3b:
                                 # "Y", "P", "4", "FY" in Arial Bold stand on few columns, the percentile 15-25 px high)


def _glyph_lines(gray, box, ink_dark, text="", pad=0):
    """A word's capital top, baseline and ink left edge (frame px), from its ink and its OCR text: the baseline is the
    lowest ink row, used only for a word with no descending letter or mark (None otherwise: "types" and "yyyy" reach
    below it); the capital top is the first ink row over its first letter (about the first 0.6 of the text height in
    width), used only when that letter is a capital (None otherwise); the left edge is the first ink
    column. A row of ink across the whole box (a rule, a box's edge) is left out first."""
    x0, y0, x1, y1 = box
    g = gray[y0:y1, x0:x1].astype(float)
    if g.size == 0:
        return None
    lo, hi = np.percentile(g, 5), np.percentile(g, 95)
    if hi - lo < 20:
        return None
    ink = g < (lo + hi) / 2 if ink_dark else g > (lo + hi) / 2
    ink[ink.mean(axis=1) > 0.8, :] = False
    if pad:                                            # the box padded (OCR's boxes clip the letters' tops, so every
        rr = ink.sum(axis=1) >= 2                      # capital top read as the box's own: the cards' "capital tops
        runs, i = [], 0                                # differ by 12 px", loop build 3): the word's own band of ink,
        while i < len(rr):                             # the run of inked rows with the most ink, gaps of 1 row
            if rr[i]:                                  # bridged; the rest (the lines above and below) dropped
                j = i
                while j < len(rr) and (rr[j] or (j + 1 < len(rr) and rr[j + 1])):
                    j += 1
                runs.append((i, j))
                i = j
            else:
                i += 1
        if runs:
            a, b = max(runs, key=lambda r: ink[r[0]:r[1]].sum())
            ink[:a, :] = False
            ink[b:, :] = False
    rows, cols = ink.sum(axis=1), np.nonzero(ink.sum(axis=0))[0]
    filled = np.nonzero(rows >= 2)[0]
    if len(filled) < 3 or not len(cols):
        return None
    # the baseline: where most of the word's letters stand (BASE_PCT of its ink columns' lowest ink), not its lowest
    # ink row, which a display font's swash or bounce reaches below (the series card's "Series": its S 3 px under,
    # read as the word sitting 5 px lower than "Tableau" on every final; loop build 3)
    colb = [int(np.nonzero(ink[:, c])[0][-1]) for c in cols if ink[:, c].sum() >= 2]
    base = None
    if not set(text) & DESCENDS:
        low = float(filled[-1])
        pct = float(np.percentile(colb, BASE_PCT)) if colb else low
        near = max(BASE_SWASH_PX, BASE_SWASH_SHARE * (filled[-1] - filled[0] + 1))
        base = (pct if low - pct <= near else low) + y0
    top = None
    if text[:1].isupper():                             # a capital (a digit can stand taller: Courier New's do)
        first = ink[:, cols[0]:cols[0] + max(3, int(0.6 * ink.shape[0]))]
        frows = np.nonzero(first.sum(axis=1) >= 2)[0]
        top = float(frows[0] + y0) if len(frows) else None
    return top, base, float(cols[0] + x0)


def _text_rows(composite_png, alpha_png, words=None):
    """The overlay's text as rows (alignment's lines): lists of measured words, each {w, x, y, h, w_px, top, base,
    left}, a row being words whose middles are level and that stand no further apart than about their height."""
    from PIL import Image
    gray = np.asarray(Image.open(composite_png).convert("L"))
    words = overlay_words(composite_png, alpha_png, words)
    meas = []
    for w in words:
        x, y, ww, hh = (int(round(v)) for v in w[1:])
        pad = max(1, round(GLYPH_PAD * hh))
        box = (max(0, x - 1), max(0, y - pad), min(gray.shape[1], x + ww + 1), min(gray.shape[0], y + hh + pad))
        g = gray[box[1]:box[3], box[0]:box[2]]
        dark = float(np.median(g)) > 128             # light ground: dark ink
        r = _glyph_lines(gray, box, dark, w[0], pad=pad)
        if r:
            meas.append({"w": w[0], "x": x, "y": y, "h": hh, "w_px": ww, "top": r[0], "base": r[1], "left": r[2]})
    bands = []                                        # words whose middles are level
    for m in sorted(meas, key=lambda m: m["y"] + m["h"] / 2):
        band = next((r for r in bands if abs((r[0]["y"] + r[0]["h"] / 2) - (m["y"] + m["h"] / 2)) < 0.5 * min(
            r[0]["h"], m["h"])), None)
        (band.append(m) if band is not None else bands.append([m]))
    rows = []                                         # split a band where words stand far apart (separate elements)
    for band in bands:
        band.sort(key=lambda m: m["x"])
        cur = [band[0]]
        for m in band[1:]:
            prev = cur[-1]
            if m["x"] - (prev["x"] + prev["w_px"]) > 2.5 * max(prev["h"], m["h"]):
                rows.append(cur)
                cur = []
            cur.append(m)
        rows.append(cur)
    return rows


WRAP_SHORT_WORDS, WRAP_FULL_WORDS, WRAP_SHORT_SHARE = 2, 4, 0.45
WRAP_ADVANCE, WRAP_SIZE_TOL = 1.8, 0.4          # a block's next line: its baseline within 1.8 sizes, sizes within 40%


def _wrap_rows(composite_png, alpha_png, words=None):
    """Each row of the overlay's text with its extent, its baseline (the median of its words' measured baselines; a
    row of descending words only falls back to its ink's bottom less a fifth of its size) and its size (the median ink
    height of its words with no descending letter: an ascender's, about 0.75 em, so a row of x-height words reads
    smaller, about 0.7 of it; a row of descending words only, 0.78 of its tallest. A word that both rises and descends,
    "by", is about 0.95 em, and sized by it a checklist's next item, 1.39 em down, paired: Fable's R108 round 2, R1)."""
    out = []
    for r in _text_rows(composite_png, alpha_png, words):
        if not r:
            continue
        plain = [m["h"] for m in r if not set(m["w"]) & DESCENDS]
        size = float(np.median(plain)) if plain else 0.78 * float(max(m["h"] for m in r))
        bases = [m["base"] for m in r if m["base"] is not None]
        y1 = max(m["y"] + m["h"] for m in r)
        base = float(np.median(bases)) if bases else y1 - 0.2 * size
        out.append({"r": r, "x0": min(m["x"] for m in r), "x1": max(m["x"] + m["w_px"] for m in r),
                    "y0": min(m["y"] for m in r), "base": base, "size": size})
    return sorted(out, key=lambda g: g["base"])


def _next_line(p, g):
    """True when row g is the line after row p in one block of text: its baseline below p's by no more than
    WRAP_ADVANCE times the larger size (a block's line spacing; a list's items stand further apart), the sizes within
    WRAP_SIZE_TOL of each other (an x-height row against an ascender one passes; a term over its meaning doesn't), and
    the two lined up on the left or centred alike (within 0.6 of the size, 12 px at least; p may start up to 1.5 sizes
    later, where OCR dropped a short first word: TB05's "a")."""
    size = max(p["size"], g["size"])
    if not 0 < g["base"] - p["base"] <= WRAP_ADVANCE * size:
        return False
    if abs(p["size"] - g["size"]) > WRAP_SIZE_TOL * size:
        return False
    tol = max(12.0, 0.6 * size)
    left = -tol <= p["x0"] - g["x0"] <= max(tol, 1.5 * size)
    centred = abs((p["x0"] + p["x1"]) / 2 - (g["x0"] + g["x1"]) / 2) <= tol
    return left or centred


def balanced_wrap(composite_png, alpha_png, t=None, label="", words=None):
    """R451 (G31): no last line of one or two words under a full one. The rows (_text_rows) are joined into blocks by
    their baselines (_next_line; Fable's R108 review, F2: pairing on the words' ink boxes missed an x-height last line
    and any line height over about 1.17). A block's last row fails with WRAP_SHORT_WORDS words or fewer under a row of
    WRAP_FULL_WORDS or more and under WRAP_SHORT_SHARE of its width (Table round 2's data bar chip: "a cell
    part-filled with color, sized to" over "the value"). The share is reported to the nearest 5%, so the same row on two
    stills is listed once."""
    geo = _wrap_rows(composite_png, alpha_png, words)
    out = []
    for i, g in enumerate(geo):
        above = next((p for p in reversed(geo[:i]) if _next_line(p, g)), None)
        if above is None or any(_next_line(g, q) for q in geo[i + 1:]):
            continue
        n, n_above = len(g["r"]), len(above["r"])
        if n > WRAP_SHORT_WORDS or n_above < WRAP_FULL_WORDS:
            continue
        share = (g["x1"] - g["x0"]) / max(1.0, above["x1"] - above["x0"])
        if share < WRAP_SHORT_SHARE:
            last, full = " ".join(m["w"] for m in g["r"]), " ".join(m["w"] for m in above["r"])
            out.append(finding("wrap", "G31", t, f"{label}a last line of {n} word{'s' if n > 1 else ''} (\"{last[:30]}\", "
                               f"about {5 * round(share * 20):.0f}% as wide) under a full one (\"{full[:50]}\"): wrap in "
                               f"balanced lines (R451)", words=n, share=round(share, 2)))
    return out


def alignment(composite_png, alpha_png, t=None, label="", tol=2.0, words=None):
    """R187, R176: per line of the overlay's text (words side by side, no wider apart than about their height), the
    baselines within tol px, and the capital tops of its capitalised words within tol + 1 px (two fonts or two sizes
    on one line: a lowercase word's top is its x-height, so it isn't compared); per column (three or more lines whose
    ink starts within 12 px), the left edges within tol px plus 8% of the text's height (letters' own side spaces)."""
    rows = _text_rows(composite_png, alpha_png, words)
    out = []
    for r in rows:
        if len(r) < 2:
            continue
        based = [m for m in r if m["base"] is not None]
        bases = [m["base"] for m in based] or [0.0]
        caps = [m for m in r if m["top"] is not None]
        if max(bases) - min(bases) > tol:
            lo, hi = min(based, key=lambda m: m["base"]), max(based, key=lambda m: m["base"])
            out.append(finding("alignment", "R187", t, f"{label}row \"{' '.join(m['w'] for m in r)[:50]}\": baselines "
                               f"differ by {max(bases) - min(bases):.0f} px (\"{hi['w']}\" sits lower than "
                               f"\"{lo['w']}\")", spread=round(max(bases) - min(bases), 1)))
        elif len(caps) >= 2 and max(m["top"] for m in caps) - min(m["top"] for m in caps) > tol + 1:
            tops = [m["top"] for m in caps]
            out.append(finding("alignment", "R187", t, f"{label}row \"{' '.join(m['w'] for m in r)[:50]}\": capital "
                               f"tops differ by {max(tops) - min(tops):.0f} px (two sizes or fonts on one line)",
                               spread=round(max(tops) - min(tops), 1)))
    firsts = [r[0] for r in rows]
    cols = []
    for f in sorted(firsts, key=lambda m: m["left"]):
        col = next((c for c in cols if abs(c[0]["left"] - f["left"]) <= 12), None)
        (col.append(f) if col is not None else cols.append([f]))
    for c in cols:
        spread = max(m["left"] for m in c) - min(m["left"] for m in c)
        if len(c) >= 3 and spread > tol + 0.08 * max(m["h"] for m in c):
            out.append(finding("alignment", "R187", t, f"{label}a column's left edges differ by {spread:.0f} px ("
                               + ", ".join(m["w"] for m in c[:4]) + ")", spread=round(spread, 1)))
    return out


# --------------------------------------------------------------------------------------- display time (R185)
EXIT_S = {"chapter_card": 0.6, "term_chip": 0.3, "choice_panel": 0.4, "word_build": 0.5, "map_pins": 0.5,
          "region_map": 0.5, "mini_diagram": 0.5, "checklist": 1.0, "aside": 0.5, "flip_card": 0.3,
          "calendar_flip": 0.4, "source_flow": 0.5, "count_up": 0.3, "data_wipe": 0.5,
          "input_card": 0.3}                              # R525 (G33): InputCard.tsx OUT_S
# the compositions' own defaults (remotion/src/overlays/DataWipe.tsx BEFORE_MIN_S, WIPE_S; CountUp.tsx COUNT_S), for a
# layer that doesn't set them: when the typed rows are whole, when the number has landed
WIPE_BEFORE_MIN_S, WIPE_S, COUNT_S = 1.0, 0.9, 1.0


def reading_s(text, base=2.0, per_word=0.3, free_words=5):
    """R185: how long an overlay's last part stays before its exit: 2 s, plus 0.3 s a word past five."""
    n = len(re.findall(r"[\w$%.,'-]+", text or ""))
    return base + per_word * max(0, n - free_words)


def last_part(ly):
    """(time, text) of what an overlay reveals last: its last item, or a timed prop (<name>_at), else its start. A term
    chip is read whole, its term and its meaning, from its last reveal (the meaning's word, else its start): it has
    no items or title, so it counted as no words (S3's storm chip). A data wipe's last part is its typed rows, whole
    once the sweep ends (wipe_at, never sooner than before_min_s after the start, plus wipe_s), read as their values;
    a count-up's is the landed number with its unit and detail (count_s after its start, or the detail's word if
    later). Read by their generic <name>_at, both counted the sweep's or the count's start, with no words (Fable R108,
    2026-10-27: AT21's typed table stood 1.3 s). A timed prop counts only when it shows new text (shows_text): an
    emphasis such as a choice panel's outline (chosen_at) adds none, and counted as a last part it held Athena round
    1's AT05 2 s past its line into the next (R267 round 2, finding 4)."""
    if ly.get("layout") == "term_chip":
        return (max(ly["t0"], ly.get("meaning_at") or ly["t0"]),
                " ".join(str(ly.get(k) or "") for k in ("term", "meaning")).strip())
    if ly.get("layout") == "data_wipe":
        start = ly["t0"] + (ly.get("before_min_s") if ly.get("before_min_s") is not None else WIPE_BEFORE_MIN_S)
        if ly.get("wipe_at") is not None:
            start = max(start, ly["wipe_at"])
        whole = start + (ly.get("wipe_s") if ly.get("wipe_s") is not None else WIPE_S)
        return whole, " ".join(str(v) for r in ly.get("rows", []) for v in r.get("after", []))
    if ly.get("layout") == "count_up":
        landed = ly["t0"] + (ly.get("count_s") if ly.get("count_s") is not None else COUNT_S)
        return (max(landed, ly.get("detail_at") or ly["t0"]),
                " ".join(str(ly.get(k)) for k in ("value", "unit", "detail") if ly.get(k) not in (None, "")))
    cands = [(it["at"], it.get("text", "")) for it in ly.get("items", [])]
    cands += [(v, ly[k[:-3]]) for k, v in ly.items() if k.endswith("_at") and isinstance(v, (int, float))
              and shows_text(ly, k)]
    return max(cands, key=lambda c: c[0]) if cands else (ly["t0"], ly.get("title", "") or "")


EMPHASIS_AT = ("chosen_at",)           # timed props that only emphasise what is already shown (ChoicePanel's outline)


def shows_text(ly, k):
    """Whether the timed prop k (<name>_at) reveals text: <name> is text and k isn't an emphasis (EMPHASIS_AT). A
    choice panel's chosen_at names an index (chosen: 1), so it read as the text "1" and earned a 2 s hold."""
    v = ly.get(k[:-3])
    return k not in EMPHASIS_AT and isinstance(v, str) and bool(v.strip())


def exit_of(ly):
    return ly["exit_s"] if ly.get("exit_s") is not None else EXIT_S.get(ly.get("layout"), 0.5)


def display_time(layers, label_of=lambda ly: ly["id"]):
    """R185 as a check: each overlay's last part up for its reading time before its exit begins."""
    out = []
    for ly in layers:
        t, text = last_part(ly)
        need = reading_s(text)
        up = ly["t1"] - exit_of(ly) - t
        if up < need - 0.05:
            out.append(finding("display_time", "R185", t, f"{label_of(ly)}: its last part (\"{text[:30]}\") is up "
                               f"{max(0.0, up):.1f} s before its exit; it needs {need:.1f} s", id=ly["id"]))
    return out


def line_sentences(n):
    """A placed line's sentences as (start, end, text) in edit time, its parts' cuts applied (as sentence_starts)."""
    meta = timing.of(n)
    text, ws = meta["display_text"], meta["words"]
    if not ws:
        return []
    parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n["audio_s"]}]
    at = lambda o: next((p["at"] + o - p["in"] for p in reversed(parts) if p["in"] <= o + 1e-6), n["start"] + o)
    out, a = [], 0
    for z in [b["after"] for b in sentences.breaks(text, ws)] + [len(ws) - 1]:
        out.append((at(ws[a]["start"]), at(ws[z]["end"]), text[ws[a]["char"][0]:ws[z]["char"][1] + 1]))
        a = z + 1
    return out


PAST_S = 1.0     # G26: a picture stays a second or two past its line; under this it is listed


HANDOVER_S = 0.35   # G25: a piece leaving as the next comes in (within this of its entrance) is a hand-over


def past_sentence(plan, layers, past_s=PAST_S, slack=0.15, label_of=lambda ly: ly["id"], others=()):
    """G26 as a check (R492: Pivot Table round 1's hint left on "Properties", before "pane", and David saw the
    pop-ups "kind of chopped at the end"). For each overlay timed to a line (a chapter card's length is its card
    line's, R272: not checked here), where its exit begins: inside a sentence of its own line, more than `slack`
    before that sentence's last word ends, is a stop ("stop": True): it leaves mid-sentence. Otherwise, less than
    `past_s` after its own line's last sentence end before then is listed ("stop": False). A piece held into a later
    line (until_line) that leaves inside that line's sentence is G26's own case ("into the next line's first words"):
    no finding. A piece meant to leave early (a clash it gets out of the way of) carries a waiver for "G26". others:
    every piece of the round; one whose exit begins as another comes in (G25's hand-over: the next picture on its word,
    the earlier up until then) has no finding (Fable, R108)."""
    by_step = {n["step"]: n for n in plan.get("narration") or []}
    out = []
    for ly in layers:
        n = by_step.get(ly.get("step"))
        if not n or ly.get("layout") == "chapter_card":
            continue
        e = ly["t1"] - exit_of(ly)
        if any(o is not ly and o.get("id") != ly.get("id") and o["t0"] > ly["t0"] and
               -HANDOVER_S <= e - o["t0"] <= HANDOVER_S for o in others):
            continue
        own = line_sentences(n)
        mid = next((s for s in own if s[0] - 1e-3 <= e < s[1] - slack), None)
        if mid:
            words = mid[2].split()
            out.append(finding("past_sentence", "G26", e, f"{label_of(ly)} starts to leave {mid[1] - e:.1f} s before "
                               f"its sentence ends (\"...{' '.join(words[-4:])[-48:]}\"): it leaves mid-sentence; hold it "
                               "past the sentence's last word (until_word, or into the next line's first words)",
                               id=ly["id"], stop=True))
            continue
        ended = [s[1] for s in own if s[1] <= e + slack]
        if ended and e - max(ended) < past_s - 1e-3:
            out.append(finding("past_sentence", "G26", e, f"{label_of(ly)} starts to leave {max(0.0, e - max(ended)):.1f} s "
                               f"after its line's words end (G26: a second or two past its line)", id=ly["id"],
                               stop=False))
    return out


def _not_before(ly):
    """A layer whose start moved later: its items and timed props (<name>_at) no earlier than its new start."""
    for it in ly.get("items", []):
        it["at"] = round(max(it["at"], ly["t0"]), 4)
    for k in [k for k, v in ly.items() if k.endswith("_at") and isinstance(v, (int, float))]:
        ly[k] = round(max(ly[k], ly["t0"]), 4)


def camera_moves(keys, eps=1e-3):
    """The camera's moves as (start, end) edit times: each pair of keys whose scale or centre differs (a cut is a move
    one frame long). keys: the plan's camera keyframes."""
    keys = sorted(keys or [], key=lambda k: k["t"])
    return [(a["t"], b["t"]) for a, b in zip(keys, keys[1:])
            if abs(a["s"] - b["s"]) > eps or abs(a["x"] - b["x"]) > eps or abs(a["y"] - b["y"]) > eps]


def held_tail_covers(ly, t_from, t_to, plan):
    """What layer ly, held on from t_from to t_to (its exit included), would cover then: check_overlay_cover's things
    (G13) and the captions' own boxes (G15), as findings."""
    tail = dict(ly, t0=t_from, t1=t_to)
    found = check_overlay_cover(plan, [tail])
    if (plan.get("captions") or {}).get("cues") and (plan.get("settings") or {}).get("captions"):
        found += overlay_captions(plan, [tail])
    return found


def hold_stop(a, want, order, plan=None):
    """(time, why) the hold of layer a, wanted until `want`, may not run past, or None: the next full-frame card's
    entrance; and, with the plan, the next camera move from its own end (one under way then: its end as it is) when
    the part held on past it would cover a click target, a mark, what a line is about or a caption (G13, G15). A tail
    over a new shot that covers nothing stays: capping at every move cut Athena's AT03, AT06 and AT21 (the data wipe)
    short of R185 with nothing under them."""
    t1 = a["t1"]
    stops = [(max(t1, c["t0"]), f"the full-frame card {c['id']} comes in at {c['t0']:.2f} s") for c in order
             if c is not a and full_frame(c) and c["t0"] > a["t0"]]   # never pushed later: it is on its own line
    for m0, m1 in camera_moves((plan or {}).get("camera")):
        at = t1 if m0 <= t1 - 1e-6 < m1 - 1e-6 else m0 if m0 >= t1 - 1e-6 else None
        if at is None or at >= want - 1e-6:
            continue
        hit = held_tail_covers(a, at, want, plan)
        if hit:
            stops.append((at, f"the camera moves at {m0:.2f} s, and held on past it {hit[0]['what']}"))
        break                                         # the tail from the next move on covers any later one too
    return min(stops, default=None)


def hold_for_reading(layers, max_push_s=1.0, plan=None):
    """R185 applied: each layer's end moved so its last part stays its reading time; where that runs into the next
    layer on the same track, the next one waits up to max_push_s past its word; past that both are flagged. A hold
    never runs into a full-frame card (a chapter card never waits: it plays over its own line, R272), and, given the
    plan, stops at the next camera move after the layer's own end when what it holds on past that move would cover a
    click target, a mark, what a line is about or a caption (hold_stop; the next shot is about something else: Athena
    round 1's AT05 stayed 0.8 s into the next line, over the blue note and under its caption; R267 round 2, finding 4).
    A hold cut short is flagged. Changes the layers in place; returns notes (flags start with "R185 flag")."""
    notes = []
    order = sorted(layers, key=lambda ly: ly["t0"])
    for a, b in zip(order, order[1:] + [None]):
        t, text = last_part(a)
        want = round(t + reading_s(text) + exit_of(a), 4)
        if a["t1"] >= want:
            continue
        stop = hold_stop(a, want, order, plan)
        if stop and want > stop[0] + 1e-6:
            held = round(max(a["t1"], stop[0]), 4)
            notes.append(f"R185 flag: {a['id']} is held only to {held:.2f} s, not {want:.2f} s: {stop[1]}; its last "
                         f"part is up {max(0.0, held - exit_of(a) - t):.2f} s of {reading_s(text):.1f} s")
            a["t1"] = held
            continue
        notes.append(f"{a['id']}: held {want - a['t1']:.2f} s longer, so its last part stays {reading_s(text):.1f} s "
                     "(R185)")
        before = a["t1"]
        a["t1"] = want
        if b is not None and b["t0"] < a["t1"]:
            push = a["t1"] - b["t0"]
            if push <= max_push_s:
                b["t0"] = round(b["t0"] + push, 4)
                _not_before(b)
                notes.append(f"{b['id']}: waits {push:.2f} s for {a['id']} (R185)")
            else:                                     # the next waits the most it may; this one holds until then,
                b["t0"] = round(b["t0"] + max_push_s, 4)   # never over it; both flagged with the shortfall
                _not_before(b)
                short = a["t1"] - b["t0"]
                a["t1"] = max(before, b["t0"])        # never shorter than it was (an overlap by design stays)
                notes.append(f"R185 flag: {a['id']} needs {push:.2f} s of {b['id']}'s time (more than "
                             f"{max_push_s:.0f} s): {b['id']} waits {max_push_s:.0f} s and {a['id']}'s last part is up "
                             f"{short:.2f} s short; both flagged")
    return notes


# ----------------------------------------------------------------- overlays against the screen (R267 round 2, fix G)
FULL_FRAME_LAYOUTS = ("chapter_card",)
RING_S = 0.5                                          # a click target still counts while its click ring plays
BESIDE_PX = 200                                       # K9: a tag this near its value on screen is beside it


def full_frame(ly):
    """An overlay that covers the whole frame: a chapter card (opaque, G7, G20), or a layer marked full_frame."""
    return bool(ly.get("full_frame")) or ly.get("layout") in FULL_FRAME_LAYOUTS


def overlay_screen_box(ly, plan, t):
    """Where an overlay sits on the screen at edit time t, (x0, y0, x1, y1) in output px: the whole frame for a
    full-frame card (Athena round 1, finding 9: a chapter card read as a band at the top missed the "Interactive
    sheet" mark it covered); its box; its pinned target's screen box (through the camera) widened by a typical piece;
    else the title-safe band its edge implies (the top without one). tools/overlay_review.py's screen_area is this as
    (x, y, w, h)."""
    W, H = plan["width"], plan["height"]
    if full_frame(ly):
        return 0, 0, W, H
    if ly.get("box"):
        b = ly["box"]
        bs = [b] + [i["box"] for i in ly.get("insets") or [] if i.get("box")]   # R527: an aside's magnified insets
        return (min(x["x"] for x in bs), min(x["y"] for x in bs),           # (Aside.tsx), even one set outside its
                max(x["x"] + x["w"] for x in bs), max(x["y"] + x["h"] for x in bs))   # card
    if ly.get("pin"):
        p = ly["pin"]
        s, cx, cy = cam.cam_at(plan.get("camera"), t, W, H)
        x, y = (p["x"] - cx) * s + W / 2, (p["y"] - cy) * s + H / 2
        return max(0, x - 120), max(0, y - 120), x + p["w"] * s + 120, y + p["h"] * s + 120
    x, y, w, h = {"top": (96, 54, W - 192, 300), "bottom": (96, 560, W - 192, 310), "left": (96, 54, 640, 816),
                  "right": (W - 736, 54, 640, 816)}.get(ly.get("edge") or "top", (96, 54, W - 192, 816))
    return x, y, x + w, y + h


def _times(a, b, step):
    """a to b every step seconds, both ends included."""
    n = max(1, int((b - a) / step))
    return [a + (b - a) * k / n for k in range(n + 1)]


def _chosen(ly):
    """The chosen option's index of a choice panel with an outline (chosen 0, 1, ...), else None (none chosen: -1)."""
    ch = ly.get("chosen")
    return ch if isinstance(ch, int) and not isinstance(ch, bool) and ch >= 0 else None


def release_outlines(layers):
    """T6 (S3 round 1, finding 9: the orange outline stayed on "Straight to S3" through the whole Athena sentence): a
    choice panel's outline says what its sentence says, so it goes when the next option lands. chosen_until defaults
    to the word of the first item after chosen_at (as remotion/src/overlays/ChoicePanel.tsx does without one); one set
    by the manifest (chosen_until_word) stays. Run after the entrances are final (after_draws, hold_for_reading).
    Changes the layers in place; returns notes."""
    notes = []
    for ly in layers:
        if _chosen(ly) is None or ly.get("chosen_at") is None or ly.get("chosen_until") is not None:
            continue
        nxt = min((it["at"] for it in ly.get("items", []) if it["at"] > ly["chosen_at"] + 1e-3), default=None)
        if nxt is not None:
            ly["chosen_until"] = round(nxt, 4)
            notes.append(f"{ly['id']}: its outline goes at {tc(nxt)}, on the next option's word (T6)")
    return notes


def check_outlines(layers):
    """T6 as a check: a choice panel's outline on its chosen option is released (chosen_until) by the time another
    option lands after it, so it never outlines one option through a sentence about another (S3 round 1, finding 9);
    a chosen_until at or before chosen_at would never show it."""
    out = []
    for ly in layers:
        ch, at = _chosen(ly), ly.get("chosen_at")
        if ch is None or at is None:
            continue
        until = ly.get("chosen_until")
        later = sorted(it["at"] for it in ly.get("items", []) if it["at"] > at + 1e-3)
        if until is not None and until <= at + 1e-3:
            out.append(finding("outlines", "T6", at, f"{ly['id']}: its outline's chosen_until ({tc(until)}) isn't after "
                               f"its chosen_at ({tc(at)}): it never shows", id=ly["id"]))
        elif until is None and later:
            out.append(finding("outlines", "T6", later[0], f"{ly['id']}: the outline on option {ch + 1} stays up from "
                               f"{tc(at)} to the panel's exit, through the next option's word at {tc(later[0])}: it "
                               "outlines one option while the sentence is about another (no chosen_until)",
                               id=ly["id"]))
    return out


def overlay_captions(plan, layers, areas=None, step=0.2):
    """G15 (R123, R155; R267 round 2, Athena round 1's finding 4): an overlay keeps clear of every caption's own box,
    wherever the planner put it (cue_box; C3's 3x3 grid), not a fixed band at the bottom (y 870 down), while both are
    up, the overlay until its exit starts. A full-frame card and a layer marked over_captions are left out (a card's
    own line is captioned over it: captions sit above every overlay, R155). areas: {id: (x0, y0, x1, y1)} to test
    instead of overlay_screen_box, such as a version's drawn extent on its render. One finding per overlay and cue."""
    style = dict(plan["settings"]["captions"], **plan["captions"].get("style", {}))
    out = []
    for ly in layers:
        if full_frame(ly) or ly.get("over_captions"):
            continue
        for c in plan["captions"]["cues"]:
            a, b = max(ly["t0"], c["start"]), min(ly["t1"] - exit_of(ly), c["end"])   # until its exit starts
            if b <= a:
                continue
            box = cue_box(c, style)
            hit = next((t for t in _times(a, b, step)
                        if _overlap((areas or {}).get(ly["id"]) or overlay_screen_box(ly, plan, t), box)), None)
            if hit is not None:
                out.append(finding("overlays", "G15", hit, f"{ly['id']} is under the caption \"" +
                                   c["text"].replace("\n", " ")[:40] + f"\" ({c['pos']['where']}, y "
                                   f"{round(box[1])} to {round(box[3])})", id=ly["id"], cue_start=c["start"]))
    return out


def sentence_starts(n):
    """The edit times a placed line's sentences start, in order."""
    meta = timing.of(n)
    text, ws = meta["display_text"], meta["words"]
    parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n["audio_s"]}]
    at = lambda o: next((p["at"] + o - p["in"] for p in reversed(parts) if p["in"] <= o + 1e-6), n["start"] + o)
    return [at(ws[0]["start"])] + [at(ws[b["after"] + 1]["start"]) for b in sentences.breaks(text, ws)]


def check_overlay_cover(plan, layers, named_boxes=(), step=0.2, areas=None):
    """G13 (R152, R155, R166; R267 round 2, Athena round 1's findings 12 and 18): an overlay never covers what a line
    is about while it counts: a click target from the start of the sentence its click lands in to the end of its ring
    (RING_S; the first part's card may sit on the sentence before, R272); a mark from its draw to the end of its fade,
    a highlighted region too (R255); a term a sentence names, where the screen shows it (named_boxes, check_named's:
    [(t0, t1, screen box, label, step)]); and an `about` box (plan["about"]: the row, the well, the chart a line is
    about) from its t0 to its t1. Through the camera (they sit on the recording, the overlays on the screen), every
    step seconds while both are up, the overlay until its exit starts; a full-frame card covers the whole frame. areas:
    {id: (x0, y0, x1, y1)} to test instead of overlay_screen_box (a version's drawn extent). One finding per overlay
    and thing."""
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    pad = ((plan.get("marks") or {}).get("style") or {}).get("stroke_px", 5)
    targets = {c["step"]: c["box"] for c in plan.get("click_targets") or []}
    things = []                                   # (t0, t1, box, on the recording?, pad, what)
    for c in (plan.get("cursor") or {}).get("clicks") or []:
        if c["step"] not in targets:
            continue
        lines = [n for n in plan.get("narration") or [] if n["step"] == c["step"] and n["start"] <= c["t"]]
        s0 = max((s for s in (sentence_starts(lines[-1]) if lines else []) if s <= c["t"]), default=c["t"])
        things.append((s0, c["t"] + RING_S, targets[c["step"]], True, 4, f"the click target of {c['step']}"))
    for m in (plan.get("marks") or {}).get("layers") or []:
        for b_ in [_mark_box(m)] + [_mark_box(e) for e in m.get("extra") or []]:   # a highlight's every lit region
            things.append((m["draw0"], m["fade1"], b_, True, 0 if m["kind"] == "highlight" else pad,   # (Fable r2 #6)
                           f"the {'added ' if m.get('added') else ''}{m['kind']} mark of {m['step']}"))
    things += [(t0, t1, sb, False, 0, f"\"{label}\", which {s} names") for t0, t1, sb, label, s in named_boxes]
    things += [(a["t0"], a["t1"], a["box"], True, 0, a.get("what") or f"what {a['step']} is about")
               for a in plan.get("about") or [] if not a.get("room")]   # R357: room framed for overlays isn't a subject
    out = []
    for ly in layers:
        for t0, t1, b, src, p, what in things:
            a_, b_ = max(ly["t0"], t0), min(ly["t1"] - exit_of(ly), t1)
            if b_ <= a_:
                continue
            for t in _times(a_, b_, step):
                sb = _screen_box(keys, t, b, W, H, pad=p) if src else b
                if _in_view(sb, W, H) and _overlap((areas or {}).get(ly["id"]) or overlay_screen_box(ly, plan, t), sb):
                    out.append(finding("overlays", "G13", t, f"{ly['id']} covers {what} (up {tc(t0)} to {tc(t1)})",
                                       id=ly["id"]))
                    break
    return out


BUILD_RATE = 4              # R300: samples a second of an overlay's time on screen
BUILD_SHARE = 0.2           # R300: the share of an overlay's box that, changing between two samples, is a chart drawing
                            # (Athena's AT13: 28% as the iata lines drew; every other Section B overlay: 0%)
BUILD_BLOCK = 8             # px of the 1/4-size grey frame (32 recording px) per block: a pointer or a hover is a few


def _gray_at(video, src_times, fps, scale=4, join_s=1.0, span_s=8.0):
    """{source time: grey frame at 1/scale size (int16)} for each source time: one _gray_frames call per run of times
    no more than join_s apart and span_s long, the frames between them dropped."""
    out, run_ = {}, []
    for s in sorted(set(src_times)) + [None]:
        if run_ and (s is None or s - run_[-1] > join_s or s - run_[0] > span_s):
            k0, fr = _gray_frames(video, run_[0], run_[-1] + 1.0 / fps, fps, scale)
            for x in run_:
                out[x] = fr[min(len(fr) - 1, max(0, int(round(x * fps)) - k0))].copy()
            run_ = []
        if s is not None:
            run_.append(s)
    return out


def check_overlay_building(run, plan, layers, rate=BUILD_RATE, share=BUILD_SHARE, scale=4):
    """R300 (G13: never cover a chart while it is being built; Athena's AT13, the click-order panel over the line chart
    as it drew, about 00:10:25 on its final): while an overlay is up (its entrance to the start of its exit; a
    full-frame card left out, check_cards holds it), the recording under its screen box (overlay_screen_box, through
    the camera) sampled `rate` times a second from raw.mp4 (_gray_frames at 1/scale size). Between two samples, the
    share of the box's blocks (BUILD_BLOCK px) where any pixel changes by more than 24 grey levels; `share` or more is
    a chart drawing, or a page loading, under the overlay (a pointer or a hover changes a few blocks). A cut counts:
    the viewer sees the picture change under the overlay either way. One finding per overlay, at its largest change."""
    from pipeline.edit import linecheck as lc
    video = Path(run) / (plan.get("video") or "raw.mp4")
    if not video.is_file() or not plan.get("segments"):
        return []                                     # no recording to read (a made-up plan)
    W, H, fps, keys = plan["width"], plan["height"], plan["fps"], plan.get("camera") or []
    jobs = []
    for ly in layers:
        a, b = ly["t0"], ly["t1"] - exit_of(ly)
        if full_frame(ly) or b - a < 1.0 / rate:
            continue
        jobs.append((ly, [(t, lc.src_at(plan, t)[0]) for t in _times(a, b, 1.0 / rate)]))
    frames = _gray_at(video, [s for _, ts in jobs for _, s in ts], fps, scale)
    out = []
    for ly, ts in jobs:
        worst = None
        for (_, s0), (t, s1) in zip(ts, ts[1:]):
            if abs(s1 - s0) < 1e-6:
                continue                              # a freeze: nothing changes
            x0, y0, x1, y1 = (v / scale for v in _src_box(keys, t, overlay_screen_box(ly, plan, t), W, H))
            fa, fb = frames[s0], frames[s1]
            x0, y0 = max(0, int(x0)), max(0, int(y0))
            x1, y1 = min(fa.shape[1], int(math.ceil(x1))), min(fa.shape[0], int(math.ceil(y1)))
            bw, bh = (x1 - x0) // BUILD_BLOCK, (y1 - y0) // BUILD_BLOCK
            if bw < 2 or bh < 2:
                continue
            d = np.abs(fb[y0:y0 + bh * BUILD_BLOCK, x0:x0 + bw * BUILD_BLOCK] -
                       fa[y0:y0 + bh * BUILD_BLOCK, x0:x0 + bw * BUILD_BLOCK]) > 24
            got = float(d.reshape(bh, BUILD_BLOCK, bw, BUILD_BLOCK).any(axis=(1, 3)).mean())
            if got >= share and (worst is None or got > worst[1]):
                worst = (t, got)
        if worst:
            out.append(finding("overlays", "R300", worst[0], f"{ly['id']} is up while the screen under it changes over "
                               f"{worst[1]:.0%} of its box (up {tc(ly['t0'])} to {tc(ly['t1'])}): a chart being built, "
                               "or a page loading, under the overlay; move it or start it after", id=ly["id"],
                               share=round(worst[1], 3)))
    return out


def overlay_text(ly):
    """The words an overlay shows: its term, meaning, title, text and items."""
    parts = [ly.get(k) for k in ("term", "meaning", "title", "text", "label", "kicker")]
    parts += [it.get("text") for it in ly.get("items", [])]
    return " ".join(p for p in parts if isinstance(p, str))


def _span(n, word, until=None, occurrence=1):
    """Edit times (start of word, end of until or of the line) of a phrase in a placed line, or None."""
    meta = timing.of(n)
    text, ws = meta["display_text"], meta["words"]
    parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n["audio_s"]}]
    at = lambda o: next((p["at"] + o - p["in"] for p in reversed(parts) if p["in"] <= o + 1e-6), n["start"] + o)
    pos = -1
    for _ in range(occurrence):
        pos = text.find(word, pos + 1) if word else 0
        if pos < 0:
            return None
    w0 = next((w for w in ws if w["char"][0] <= pos < w["char"][1] + 1), ws[0])
    w1 = ws[-1]
    if until:
        u = text.find(until, pos)
        if u < 0:
            return None
        last = u + len(until) - 1
        w1 = next((w for w in ws if w["char"][0] <= last < w["char"][1] + 1), ws[-1])
    return at(w0["start"]), at(w1["end"])


def check_value_labels(plan, by_id, layers, step=0.2):
    """K9 (R275; S3 round 1, finding 20: at 3x the IAH and DFW column labels were out of frame as the -2 was named): a
    value a line names keeps its row and column labels in frame, or a small tag beside it names the label. A step's
    `values`: [{what, box, at_word?, until_word?, occurrence?, labels: [{text, box, of?}]}], boxes in recording px as
    measured on the frame. From its at_word (the line's start without one) to the end of its until_word (the line's
    end without one), every step seconds while the value is in view, through the camera: a label whose box isn't
    whole in the view needs an overlay up then that shows its text (overlay_text) within BESIDE_PX of the value on
    screen (a value's own beside_px instead, where the tag can only sit further off: Redshift's DFW tag ends the -2's
    row, the 463 between). by_id: the steps file's steps by id; layers: the overlay layers. One finding per value and
    label."""
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    norm = lambda s: set(re.findall(r"[a-z0-9]+", (s or "").lower()))
    out = []
    for n in plan["narration"]:
        for v in (by_id.get(n["step"]) or {}).get("values") or []:
            span = _span(n, v.get("at_word"), v.get("until_word"), v.get("occurrence", 1))
            if span is None:
                out.append(finding("values", "K9", n["start"], f"{n['step']}: the value {v.get('what')!r}'s at_word or "
                                   "until_word isn't in its line", step=n["step"]))
                continue
            for lb in v.get("labels") or []:
                for t in _times(span[0], span[1], step):
                    vb = _screen_box(keys, t, v["box"], W, H)
                    lbox = _screen_box(keys, t, lb["box"], W, H)
                    if not _in_view(vb, W, H) or (lbox[0] >= -1 and lbox[1] >= -1 and lbox[2] <= W + 1
                                                  and lbox[3] <= H + 1):
                        continue
                    tags = [ly for ly in layers if ly["t0"] <= t <= ly["t1"] - exit_of(ly)
                            and norm(lb["text"]) <= norm(overlay_text(ly))]
                    near = [ly for ly in tags if math.dist(*_gap(overlay_screen_box(ly, plan, t), vb))
                            <= v.get("beside_px", BESIDE_PX)]
                    if not near:
                        out.append(finding("values", "K9", t, f"{n['step']} names {v.get('what')!r} with its "
                                           f"{lb.get('of', 'label')} label \"{lb['text']}\" out of frame and " +
                                           (f"its tag {tags[0]['id']} not beside it" if tags else "no tag naming it")
                                           + " (R275)", step=n["step"], label=lb["text"]))
                        break
    return out


NUM_WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                         "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split())}
NUM_WORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90})
SPOKEN_NUMBER = re.compile(r"(?<![\w.,-])(?P<neg>(?:minus|negative)\s+|-)?"
                           r"(?:(?P<d>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<f>\d+))?|(?P<w>" + "|".join(NUM_WORDS) + r"))"
                           r"(?![\w-])(?!,\d)(?!\.\d)(?P<below>\s+below\s+zero)?"
                           r"(?P<unit>\s*(?:%|percent\b|degrees\b))?", re.I)
MONTH_BEFORE = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)[a-z]*\.?\s+$")   # a date's day
COUNT_AFTER = re.compile(r"^\s+(?:[\w-]+\s+)?(?:columns?|rows?|fields?|steps?|items?|records?|characters?|digits?|"
                         r"times|visuals?|sheets?|tabs?)\b", re.I)   # a count of the interface's things ("16 columns")


def _number(s):
    """The number an OCR word or a `values` entry's `what` reads (a minus sign of any dash, thousands commas, a
    percent sign and edge punctuation allowed), or None."""
    s = str(s).strip().replace("−", "-").replace("–", "-").strip("()[]:;,.\"'")
    s = re.sub(r"^\$|%$", "", s).replace(",", "")
    try:
        return float(s) if re.fullmatch(r"-?\d+(?:\.\d+)?", s) else None
    except ValueError:
        return None


def value_mentions(plan, by_id):
    """R312 item 1 (K9, R275): the numbers each line says while the camera is zoomed past its rest level, [{t, step,
    said, value, zoom}] (t: the number's word plus 0.3 s, the frame check_named reads). Digits count ("463", "12.5%");
    a number word only as a value ("two below zero", "minus 3", "34 degrees"), never "join the two" or "one row a
    day". Left out: a number inside a named term ("Filter 1", "Change data type 1"), a date's day ("February 16") or
    a year, text being typed ("I'll enter 5439"), a setting in the narrator's own action ("I'll click the font size,
    12,"), and a count of the interface's things ("16 columns are left")."""
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    level = (plan["settings"].get("zoom") or {}).get("level") or 1.35
    out = []
    for n in plan["narration"]:
        step = by_id.get(n["step"]) or {}
        act = step.get("action") or {}
        meta = timing.of(n)
        text, ws = meta["display_text"], meta["words"]
        parts = n.get("parts") or [{"at": n["start"], "in": 0.0, "out": n["audio_s"]}]
        at = lambda o, parts=parts, n=n: next((p["at"] + o - p["in"] for p in reversed(parts) if p["in"] <= o + 1e-6),
                                              n["start"] + o)
        spans = [(mm.start(), mm.end()) for term in line_terms(text, (step.get("narration") or {}).get("labels"))
                 if re.search(r"[A-Za-z]", term) for mm in re.finditer(re.escape(term), text)]   # a name, not the
                                                                                    # bare "463" after "And"
        for mm in SPOKEN_NUMBER.finditer(text):
            d, w = mm.group("d"), mm.group("w")
            neg = bool(mm.group("neg") or mm.group("below"))
            if w and not (neg or mm.group("unit")):
                continue                              # a number word that isn't a value
            if d and not mm.group("f") and len(d) == 4 and 1900 <= int(d) <= 2099:
                continue                              # a year
            before, after = text[:mm.start()], text[mm.end():]
            if any(a <= mm.start() < b for a, b in spans) or MONTH_BEFORE.search(before) or COUNT_AFTER.search(after):
                continue
            if (act.get("type") == "type" and d and d in (act.get("text") or "")) or TYPED.search(_clause(before)) \
                    or INSTRUCTION.search(_clause(before)):
                continue                              # typed, or a control's setting in the narrator's own action
                                                      # ("I'll click the font size, 12,")
            wd = next((x for x in ws if x["char"][0] <= mm.start() < x["char"][1] + 1), None)
            if wd is None:
                continue
            t = round(at(wd["start"]) + 0.3, 2)
            s = cam.cam_at(keys, t, W, H)[0]
            if s <= level + 0.01:
                continue
            v = float(d.replace(",", "") + ("." + mm.group("f") if mm.group("f") else "")) if d else \
                float(NUM_WORDS[w.lower()])
            out.append({"t": t, "step": n["step"], "said": mm.group(0).strip(), "value": -v if neg else v,
                        "zoom": round(s, 2)})
    return out


def value_hits(v, words):
    """The OCR words (of `words`) that read value mention v's number, the exact ones first; a spoken minus matches a
    "2" whose sign OCR dropped. A date's day on screen ("Feb 26", "16, 2021": the axis of Athena's line chart read
    "26" for "26 Texas airports") is no value."""
    ws = list(words or [])
    line = lambda a, b: abs(a[2] - b[2]) < max(a[4], b[4])
    date = lambda i: (i > 0 and line(ws[i - 1], ws[i]) and MONTH_BEFORE.search(ws[i - 1][0] + " ")) or (
        ws[i][0].endswith(",") and i + 1 < len(ws) and line(ws[i], ws[i + 1]) and re.fullmatch(r"(?:19|20)\d\d",
                                                                                                ws[i + 1][0]))
    keep = [w for i, w in enumerate(ws) if not date(i)]
    exact = [w for w in keep if _number(w[0]) == v["value"]]
    return exact + [w for w in keep if v["value"] < 0 and _number(w[0]) == -v["value"]]


def check_values_listed(plan, by_id, mentions, words_at, second_at=None):
    """R312 item 1 (K9, R275; Redshift's p3.29: "-2" and "463" read at 2x before its DFW tag existed, and K9's check
    never ran on it, since its step listed no `values`): a number a zoomed line names (value_mentions) that OCR reads
    in the view at its word (words_at: check_named's words by time; second_at: RapidOCR's on the frames Windows OCR
    missed, R227, since Windows OCR skips a lone digit and the "-2" itself) is one of its step's `values`, so
    check_value_labels can test its row and column labels; else it fails. One finding per step and number."""
    out, seen = [], set()
    for v in mentions:
        if (v["step"], v["value"]) in seen:
            continue
        hits = value_hits(v, words_at.get(v["t"]))
        alone = not hits and bool(hits := value_hits(v, (second_at or {}).get(v["t"])))
        if not hits:
            continue                                  # not read in the view then: nothing K9 can hold to its labels
        seen.add((v["step"], v["value"]))
        listed = {_number(x.get("what")) for x in (by_id.get(v["step"]) or {}).get("values") or []}
        if v["value"] in listed:
            continue
        h = hits[0]
        out.append(finding("values", "K9", v["t"] - 0.3, f"{v['step']} says \"{v['said']}\" at {v['zoom']:.2f}x, on "
                           f"screen at {tuple(round(c) for c in (h[1], h[2], h[1] + h[3], h[2] + h[4]))}: it names a "
                           "value with no `values` entry, so K9 can't check its labels (R312: list it with its row "
                           "and column labels)" + (" (read by RapidOCR alone, R227)" if alone else ""),
                           step=v["step"], value=v["value"], **({"reader": "rapidocr"} if alone else {})))
    return out


def _gap(a, b):
    """((0, 0), (dx, dy)): the gaps between two boxes along x and y (0 where they overlap), for math.dist."""
    return (0, 0), (max(0, b[0] - a[2], a[0] - b[2]), max(0, b[1] - a[3], a[1] - b[3]))


def _timing_sig(plan):
    """What an overlay round's times hang on: each line's id, start, length and beats."""
    return [(n["line_id"], round(n["start"], 3), round(n["length"], 3), [list(b) for b in n.get("beats") or []])
            for n in plan["narration"]]


def review_layers(run, plan, review=None):
    """The overlays the viewer sees from an exercise's overlay round (R267 round 2; Athena round 1's finding 12: the
    line check had an empty overlay list, since a round's overlays live in its cards.json, not the plan): the picked
    track's layers of <review>/cards.json (tools/overlay_review.py cards), when that round was timed on this plan (its
    round.json's source round's plan has the same lines, starts and beats). review: the round's folder (the chain's
    OR, runs/<id>/overlays_review_rN); without one, the newest round in the run timed on this plan. Returns (layers,
    note), layers None when no round fits (its overlays can't be checked against this plan)."""
    run, sig, stale = Path(run), _timing_sig(plan), []
    num = lambda p: int(m.group(1)) if (m := re.search(r"_r(\d+)$", p.name)) else -1
    rounds = [Path(review) if Path(review).is_absolute() else ROOT / review] if review else \
        sorted(run.glob("overlays_review_r*"), key=num, reverse=True)
    for r in rounds:
        cp, rp = r / "cards.json", r / "round.json"
        if not cp.exists() or not rp.exists():
            stale.append(f"{r.name} has no {'cards.json' if not cp.exists() else 'round.json'}")
            continue
        src = run_path(json.loads(rp.read_text(encoding="utf-8"))["source_round"])   # an archived run's too (G:)
        sp = src / "edit_plan.json"
        if not sp.exists() or _timing_sig(json.loads(sp.read_text(encoding="utf-8"))) != sig:
            stale.append(f"{r.name} was timed on {src.name}'s plan, not this one")
            continue
        cards = json.loads(cp.read_text(encoding="utf-8"))
        layers = [c["layer"] for c in cards if (c.get("review") or {}).get("track", "picked") == "picked"]
        return layers, f"overlays: {r.name}/cards.json, {len(layers)} on the picked track"
    return None, "overlays: no overlay round timed on this plan" + (f" ({'; '.join(stale)})" if stale else "")


# ------------------------------------------------------------------------------------------------ the report
R52X = ("box_cover", "caption_over", "zoom_back", "drop_hold",   # R520, R521, R524: pipeline.edit.checks_r52x
        "zoom_stutter", "mark_then_move", "subject_beat", "mark_dup")   # K6, K16, S15, P1 (2026-11-09 14:08)
R625 = ("spot_contrast", "icon_floor")                           # R619, R620 and R625's proposals: checks_r625
B625 = ("ring_close", "click_mark", "list_mark", "result_lead",  # R625's proposals B4 to B9 (marks, clicks and the
        "pointer_rest", "drag_arrow")                            # pointer): checks_b625 (its NAMES)
C625 = ("edge_cut",)                                             # R625's proposal C10 (a held shot's edges):
                                                                 # checks_c625 (its NAMES)
CALLED = ("called_out", "formula_read", "word_cut")              # David's review of 2026-12-02 (job H4): listings
                                                                 # only: checks_called (its NAMES)
K4 = ("named_mark", "panel_caption", "click_hold", "name_gap", "mark_edge",   # David's review of 2026-12-03 (job K4): checks_r643
      "cue_moved")                                               # (its NAMES): listed here, R643/R650/R661 stop the
#                                                                  precheck; cue_moved: K4's proposal 8 (job L5)
R667 = ("draw_moving", "click_move", "title_pan")             # David's review of 2026-12-04 (job U4): less camera
#                                                                  movement, checks_r667 (its NAMES): listings only
R675C = ("mark_gone", "card_ring", "mark_again", "box_early", "key_said", "aside_clear")   # R675 and the combined
#                                                                  rulebook's checks still
#                                                                  to build (job V2): checks_r675 (its NAMES): listings
DESIGNED = ("draw_path", "drop_mark", "pointer_caption", "repeat_speed", "stands_in", "name_beside",   # the
            "type_scroll")
#                                                                  rulebook's designed checks (job Q1, 2026-12-05):
#                                                                  checks_designed (its NAMES): P18, P16, C8, T10, X9,
#                                                                  K13, X8; listings
OVERLAYS_DESIGNED = ("finished_hold", "handover_gap", "panel_fit")   # the overlay round's designed checks (job
#                                                                  Q1, sub_O): checks_designed_overlays (its NAMES):
#                                                                  T7's hold, G25's gap, G28's fit; listings


def run_edit(run_dir, plan_path=None, only=None, second_reader=True, review=None):
    """review: the overlay round whose cards the overlay checks read (review_layers: that folder, else the newest
    round timed on this plan; none fits: those checks are skipped, and the report says so)."""
    run = Path(run_dir).resolve()
    pp = Path(plan_path) if plan_path else run / "edit_plan.json"
    plan = json.loads(pp.read_text(encoding="utf-8"))
    out_dir = pp.parent / "checks"
    out_dir.mkdir(exist_ok=True)
    want = set(only or ["tokens", "named", "captions", "pointing", "flicker", "breaths", "overlays", "flaws",
                        "marks", "must_read", "voice"] + ["named_area", "r567", "one_move"] + list(R52X)
               + list(R625) + list(B625) + list(C625) + list(CALLED) + list(K4) + list(R667)
               + list(R675C) + list(DESIGNED) + list(OVERLAYS_DESIGNED))
    overlays, ov_note = review_layers(run, plan, review) if "overlays" in want else (None, None)
    if overlays is not None:                          # the plan's own compositions (exercises/<ex>/overlays.json) too
        overlays = overlays + [o for o in plan.get("overlays") or [] if o.get("plan_overlay")]
    found, named_boxes, second = [], [], {}
    if "tokens" in want:
        caps = plan["settings"]["captions"]
        found += check_tokens(captions={"stills": caps.get("stills") or {}, "burned": {
            "text_color": "#FFFFFF", "box_color": caps.get("box_color")},
            "titles": {"text_color": "#FFFFFF", "box_color": (caps.get("titles") or {}).get("box_color")}})
    if "named" in want or "captions" in want or overlays is not None:
        nf, named_boxes = check_named(run, plan, out_dir, second_reader=second_reader, stats=second)
        if "named" in want:
            found += nf
            found += check_mark_objects(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]})   # P4
    if "captions" in want:
        found += check_captions(plan, named_boxes)
        found += check_caption_moves(plan)               # C4, round 2
        found += check_caption_read_ahead(run, plan)     # C2's read-ahead (R477)
        found += check_cue_text(plan)                    # W9
    if "pointing" in want:
        found += check_pointing(plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]})
    if "marks" in want:                               # P6, P7, P2 (R267 round 2, fix F)
        found += check_mark_timing(plan)
        found += check_camera(plan)                   # R301, R302
        found += check_camera_churn(plan)             # R509's burst (2026-11-09)
        found += check_camera_space(run, plan)        # R532's camera measure, listed (2026-11-09)
        found += check_held_pointer(plan)             # P11 (R322)
        found += check_pointer_pace(plan)             # P14 (R352)
        found += check_keep_in_frame(plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]})   # K12 (R353)
        found += check_pointer_real(run, plan)        # X4 on a desktop take; P14's jump (2026-11-09)
    if "must_read" in want:                           # K11 (R336)
        found += check_must_read(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, out_dir)
    if "flicker" in want:
        found += check_flicker(run, plan)
    if "breaths" in want:
        found += check_breaths(run, plan)
    if "voice" in want:                               # S12 (R415): no voice line cut short; S13 (R418): no edit
        found += check_voice_cut(run, plan)           # on a word's tail; S14 (R502): no long silence inside a
        found += check_voice_edges(run, plan)         # sentence split across two lines
        found += [{**f, "rule": f["rule"] + " listed"} if passed_video(plan) else f   # job Q1 (Y1's proposal 2):
                  for f in check_run_on(plan)]        # a last word cut or overlapped by the next line (S12, S13)
        found += check_voice_tail(run, plan)          # S12's tail: a clip the engine returned cut (2026-11-09)
        found += check_mid_sentence(plan)
        from pipeline.edit import r572                # R572 (S12): a syllable before a first word, a drop-out
        found += r572.plan_findings(run, plan)        # inside a sentence, words said twice (2026-11-14)
        from pipeline.narration import name_split     # W41's one-word part (job Q1): a one-word name heard as two
        try:                                          # with a gap over NAME_GAP_S; a listing, never a stop
            found += name_split.plan_findings(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]})
        except Exception as e:                        # noqa: BLE001
            found.append(finding("name_split", "W41 not run listed", None,
                                 f"name_split not run: {type(e).__name__}: {str(e)[-200:]}"))
    if "flaws" in want:                               # X1, P9 (R267 round 2, fix H): recording flaws the edit shows
        from pipeline.edit import flaws
        found += flaws.check(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, out_dir / "flaws",
                             second_reader=second_reader)
    if "named_area" in want:                          # loop build 2: C2 named, K7 named (pipeline.edit.named_area)
        from pipeline.edit import named_area
        try:
            found += named_area.run_checks(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]},
                                           named_area.cache_dir(run))[0]
        except Exception as e:                        # "not run" stops the line check, as R520-R524's
            found.append(finding("named_area", "C2/K7 named not run", None, f"named-area checks not run: "
                                 f"{type(e).__name__}: {str(e)[-200:]}"))
    if want & set(R52X):                              # R520, R521, R524 (pipeline.edit.checks_r52x)
        from pipeline.edit import checks_r52x
        try:
            found += checks_r52x.run(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, out_dir, want)
        except Exception as e:                        # never stops the other checks: said in the report, and
            # "not run" (not "listed") stops the line check, so the group can't pass unchecked (Fable 2026-11-09 #7a)
            found.append(finding("box_cover", "R520 not run", None, f"R520-R524 checks not run: {type(e).__name__}: "
                                 f"{str(e)[-200:]}"))
    if want & set(R625):                              # R619, R625 (pipeline.edit.checks_r625; David, 2026-11-18)
        from pipeline.edit import checks_r625
        try:
            found += checks_r625.run(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, out_dir, want)
        except Exception as e:                        # "not run" stops the line check, as R520-R524's
            found.append(finding(R625[0], "R619 not run", None, f"R619 and R625's checks not run: "
                                 f"{type(e).__name__}: {str(e)[-200:]}"))
    if want & set(B625):                              # R625's B4 to B9 (pipeline.edit.checks_b625; each check that
        from pipeline.edit import checks_b625         # raises says so itself)
        try:
            found += checks_b625.run(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, out_dir, want)
        except Exception as e:                        # "not run" stops the line check, as R520-R524's
            found.append(finding(B625[0], "P6 not run", None, f"R625's B4 to B9 checks not run: "
                                 f"{type(e).__name__}: {str(e)[-200:]}"))
    if want & set(C625):                              # R625's C10 (pipeline.edit.checks_c625; listed unless
        from pipeline.edit import checks_c625         # AIDV_C10_STOP=1 with M07; a check that raises says so itself)
        try:
            found += checks_c625.run(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, out_dir, want)
        except Exception as e:                        # "not run" stops the line check, as R520-R524's
            found.append(finding(C625[0], "C10 not run", None, f"R625's C10 check not run: "
                                 f"{type(e).__name__}: {str(e)[-200:]}"))
    if want & set(CALLED):                            # David's review of 2026-12-02 (pipeline.edit.checks_called):
        try:                                          # listings only; a check that raises, or an import that
            from pipeline.edit import checks_called   # fails, says so in a listing
            found += checks_called.run(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, out_dir,
                                       want)
        except Exception as e:                        # a listing too: this group never stops a round; one per
            for name, rule in zip(CALLED, ("P1", "K11", "S13")):   # check asked for, so no section reads "none"
                if name in want:
                    found.append(finding(name, f"{rule} not run listed", None, f"checks_called not run: "
                                         f"{type(e).__name__}: {str(e)[-200:]}"))
    if want & set(K4):                                # David's review of 2026-12-03 (pipeline.edit.checks_r643):
        try:                                          # listings here (R643 and R650 stop the round's precheck)
            from pipeline.edit import checks_r643
            found += checks_r643.line_check(run, plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]},
                                            out_dir, want & set(K4), cards=overlays)   # P1's full-screen cards
        except Exception as e:                        # a listing: one per check asked for
            for name in K4:
                if name in want:
                    found.append(finding(name, f"{dict(zip(K4, ('R643', 'R650', 'R651', 'R653', 'R661', 'K4.8')))[name]} not run "
                                         "listed", None, f"checks_r643 not run: {type(e).__name__}: {str(e)[-200:]}"))
    if want & set(R667) or "marks" in want:          # R667 (David's review of 2026-12-04, job U4): a mark drawn while
        asked = set(R667) if "marks" in want else want & set(R667)   # the camera moves, a click's picture moving
        try:                                          # before its mark is whole, a pan between a title and what
            from pipeline.edit import checks_r667     # fits with it: listings, the marks checks' group
            found += checks_r667.run(plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, asked)
        except Exception as e:                        # a listing: one per check asked for
            for name in R667:
                if name in asked:
                    found.append(finding(name, "R667 not run listed", None, f"checks_r667 not run: "
                                         f"{type(e).__name__}: {str(e)[-200:]}"))
    if want & set(R675C) or "marks" in want:         # R675 (David 2026-12-04) and the combined rulebook's checks
        asked = set(R675C) if "marks" in want else want & set(R675C)   # still to build (job V2): R594's mark
        try:                                          # gone by the next naming line, the floor winning (R675 (6)),
            from pipeline.edit import checks_r675     # a stand-in card as its click's ring goes (R675 (7), with the
            #                                           overlay round's layers): listings, the marks checks' group
            found += checks_r675.run(plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, asked, overlays,
                                     run_dir=run)
        except Exception as e:                        # a listing: one per check asked for
            for name in R675C:
                if name in asked:
                    found.append(finding(name, "R675 not run listed", None, f"checks_r675 not run: "
                                         f"{type(e).__name__}: {str(e)[-200:]}"))
    if want & set(DESIGNED) or "marks" in want:      # the rulebook's designed checks (job Q1, 2026-12-05): P18's
        asked = set(DESIGNED) if "marks" in want else want & set(DESIGNED)   # draw path, P16's wait after a drop,
        try:                                          # C8's caption away from the pointer, T10's repeat choices,
            from pipeline.edit import checks_designed   # X9's stand-in card: listings, the marks checks' group
            found += checks_designed.run(plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, asked,
                                         overlays, run_dir=run)
        except Exception as e:                        # a listing: one per check asked for
            for name in DESIGNED:
                if name in asked:
                    found.append(finding(name, "designed not run listed", None, f"checks_designed not run: "
                                         f"{type(e).__name__}: {str(e)[-200:]}"))
    if want & set(OVERLAYS_DESIGNED) or "overlays" in want:   # T7's hold (R603), G25's hand-over gap, G28's panel
        asked = set(OVERLAYS_DESIGNED) if "overlays" in want else want & set(OVERLAYS_DESIGNED)   # fit on the round's
        if overlays is None and "overlays" in want:   # no round timed on this plan: the report says so, as for the
            asked = asked & {"finished_hold"}         # group's G13, G15, T6, K9; T7 still on the plan's own pieces
        try:                                          # stills (pipeline.edit.checks_designed_overlays, job Q1,
            from pipeline.edit import checks_designed_overlays as cdo   # sub_O): listings
            found += cdo.run(plan, overlays, asked,
                             round_dir=cdo.round_dir(run, plan, review) if overlays is not None else None,
                             by_id={s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]})
        except Exception as e:                        # a listing: one per check asked for
            for name, rule in zip(OVERLAYS_DESIGNED, ("T7", "G25", "G28")):
                if name in asked:
                    found.append(finding(name, f"{rule} not run listed", None, f"checks_designed_overlays not "
                                         f"run: {type(e).__name__}: {str(e)[-200:]}"))
    if "r567" in want:                              # R567 (2026-11-14): a box whole before the click or drag on
        from pipeline.edit import r567                # its target; a box round a named term's visible whole, never
        try:                                          # across its text (box_order, box_cover)
            found += r567.check(run, plan, out_dir=out_dir,
                                by_id={s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]})
        except Exception as e:                        # "not run" stops the line check, as R520-R524's
            found.append(finding("box_order", "R567 not run", None, f"R567 checks not run: {type(e).__name__}: "
                                 f"{str(e)[-200:]}"))
    if "one_move" in want:                            # R569 (2026-11-14): one camera move between two framings
        from pipeline.edit import r569, zoom as zoom_
        try:                                          # overlays: the round's layers (its chapter cards part legs)
            one = r569.check(plan, overlays)
            if not zoom_.b5c_on():                     # the planner's one-move pass off: listed (a re-plan can't fix it)
                one = [{**f, "rule": "R569 listed", "stop": False} for f in one]
            found += one
        except Exception as e:                        # "not run" stops the line check, as R520-R524's
            found.append(finding("one_move", "R569 not run", None, f"R569 check not run: {type(e).__name__}: "
                                 f"{str(e)[-200:]}"))
    if plan.get("overlays"):
        found += display_time([o for o in plan["overlays"] if o.get("plan_overlay")])
    if overlays is not None:                          # R267 round 2, fix G: G13 with the named boxes too, G15, T6, K9
        found += check_overlay_cover(plan, overlays, named_boxes) + overlay_captions(plan, overlays)
        found += check_outlines(overlays)
        found += check_value_labels(plan, {s["id"]: s for s in _steps_doc(run, plan)[0]["steps"]}, overlays)
        found += check_overlay_building(run, plan, overlays)   # R300 (R312 item 5)
    found.sort(key=lambda f: (f["t"] is None, f["t"] or 0))
    covered = {name for name in REPORT_NAMES if _covers(name, want, overlays is not None)} | {f["check"] for f in found}
    written, extra, merged = found, set(), None
    if only:                                          # job Q1 (Y2's proposal 1): a partial run (the chain's
        got = _earlier_run(out_dir, pp, covered)      # --only=overlays) merges into this plan's last run, never
        if got:                                       # replacing the listings of the checks it didn't run
            kept, extra = got
            written = sorted(found + kept, key=lambda f: (f["t"] is None, f["t"] or 0))
            merged = (f"Merged: this run ({', '.join(sorted(only))}) with the last run's findings on this plan for "
                      f"the checks it didn't cover ({len(kept)} kept; job Q1, Y2's proposal 1).")
    (out_dir / "findings.json").write_text(json.dumps(written, indent=1, ensure_ascii=False), encoding="utf-8")
    (out_dir / RUN_JSON).write_text(json.dumps({"plan": pp.name, "covered": sorted(covered | extra)}, indent=1),
                                    encoding="utf-8")
    lines = [f"# Measured checks: {plan['run_id']} ({pp.parent.name})", "",
             "R179 to R187 (`D:\\Videos\\Global Assets\\VIDEO_RULES.md`, \"The checks\"). Times are timecodes on the "
             "full sequence.", ""] + ([ov_note, ""] if ov_note else []) + ([merged, ""] if merged else [])
    for name in REPORT_NAMES:
        fs = [f for f in written if f["check"] == name]
        if name == "camera_space":                    # R532: worst first
            fs.sort(key=lambda f: f.get("fill") if f.get("fill") is not None else 9)
        if fs or name in extra or _covers(name, want, overlays is not None):
            lines += [f"## {name} ({len(fs)})", ""] + [f"- {f['tc'] or '(no time)'} {f['rule']}: {f['what']}"
                                                         for f in fs] + (["- none"] if not fs else []) + [""]
            if name == "named" and second:            # R227: what the second reader did
                lines += [f"Second reader (RapidOCR, R227): {second.get('frames', 0)} frame(s) Windows OCR missed "
                          "on read again" + (f"; {second['note']}" if second.get("note") else "") + ".", ""]
    (out_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return found, out_dir


RUN_JSON = "run.json"         # job Q1 (Y2's proposal 1): beside findings.json, the checks the last run covered


def _covers(name, want, has_overlays):
    """Whether a run asked for `want` reports the section `name` (with "- none" when it finds nothing)."""
    return (name in want or (name in ("caption_moves", "read_ahead") and "captions" in want) or
            (name in ("voice_cut", "voice_edge", "voice_tail", "mid_sentence", "voice_click", "voice_dropout",
                      "voice_repeat", "voice_word_cut", "run_on", "name_split") and "voice" in want) or
            (name in ("mark_timing", "camera", "camera_churn", "camera_space", "held_pointer",
                      "pointer_pace", "pointer_real", "pointer_jump", "keep_in_frame") and "marks" in want) or
            (name in ("soundalike", "mark_frames", "values") and "named" in want) or
            (name in ("overlays", "outlines", "values") and has_overlays) or
            (name == "box_order" and "r567" in want) or (name == "one_move" and "one_move" in want) or
            (name in R667 + R675C + DESIGNED and "marks" in want) or
            (name in OVERLAYS_DESIGNED and "overlays" in want      # G25 and G28 run only with a round timed on the
             and (has_overlays or name == "finished_hold")))      # plan (run_edit; job Q1's R108 review, SHOULD 2)


def _earlier_run(out_dir, pp, covered):
    """Job Q1 (Y2's proposal 1; 22's r12: the chain's overlays-only check rewrote layers_r12/checks and R667's
    off-screen click, note 88, was lost): the last run's findings on this same plan (its findings.json no older than
    the plan) for the checks this run didn't cover, and the sections that run covered: (kept, covered_before), or None
    (no earlier run, or one on an older plan: this run's are the whole report)."""
    fj = out_dir / "findings.json"
    try:
        if not fj.exists() or fj.stat().st_mtime < pp.stat().st_mtime:
            return None
        old = json.loads(fj.read_text(encoding="utf-8"))
        rj = out_dir / RUN_JSON
        before = set(json.loads(rj.read_text(encoding="utf-8")).get("covered") or []) if rj.exists() else set()
    except (OSError, ValueError):
        return None
    kept = [f for f in old if f.get("check") not in covered]
    return kept, (before | {f.get("check") for f in kept}) - covered


REPORT_NAMES = ("tokens", "named", "soundalike", "mark_frames", "must_read", "captions", "caption_moves",
                "read_ahead", "pointing",
                "mark_timing", "camera", "camera_churn", "camera_space", "held_pointer", "pointer_pace",
                "pointer_real", "pointer_jump", "keep_in_frame", "flicker", "breaths", "flaws",
                "display_time", "overlays", "outlines", "values", "voice_cut", "voice_edge", "voice_tail",
                "mid_sentence", "voice_click", "voice_dropout", "voice_repeat", "voice_word_cut", "run_on",
                "name_split", "named_area", "box_order", "one_move") + R52X + R625 + B625 + C625 + CALLED + K4 \
    + R667 + R675C + DESIGNED + OVERLAYS_DESIGNED


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opt = {a.split("=", 1)[0][2:]: a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--") and "=" in a}
    f, d = run_edit(args[0], opt.get("plan"), opt["only"].split(",") if "only" in opt else None,
                    second_reader="--no-second-reader" not in sys.argv, review=opt.get("overlays"))
    print(f"{len(f)} finding(s); report: {d / 'report.md'}")
    for x in f:
        print(f" - {x['tc'] or '-'} {x['rule']} {x['check']}: {x['what']}")
