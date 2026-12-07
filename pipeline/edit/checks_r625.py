"""The measured checks from David's review of 2026-11-18 (R619, and the accepted proposals B of modules 04 and 05,
R625; VIDEO_RULES P2, P1). Run by the line check with the other measured checks (pipeline.edit.checks.run_edit), and
on their own with

    python -m pipeline.edit.checks runs/<run_id> --only=spot_contrast,icon_floor

  spot_contrast  P2, R619  a spotlight (a mark of kind "highlight") never marks a dark area: on the recording at the
                           middle of its hold, how much brighter each lit region is than what is around it once that
                           is dimmed (SPOT_RING_PX outside its pad, times the dim's 0.58), on average or in its main
                           surface (the medians), whichever is greater. A spotlight on one light surface gives 1.72
                           (1 / 0.58), and so does a row of a dark pane inside that pane; a dark hexagon on a white
                           map gives about 1.0, the lit area no brighter than its dimmed surround. Under SPOT_FLOOR
                           fails (an arrow marks it instead), in a video David passed it is listed ("P2 approved
                           listed"); under SPOT_NEAR is listed. A step's `spot_ok` ("why") waives it
  icon_floor     K7, R620  K7's phone floor for an icon or symbol a line marks: a rectangle or a spotlight whose box
                           holds no text OCR reads (named_area's cache) is sized from the largest thing drawn wholly
                           inside it on the recording (shapes ICON_DIFF grey levels off the box's own background; one
                           the box's edge cuts is a border, not an icon): its longer side, times the camera's zoom at
                           the middle of the mark's hold. Under the phone floor (checks.phone_floor: 20 px with
                           AIDV_M07_CHECKS=1) fails; in a video David passed it is listed ("K7 approved listed"), and
                           so is one no zoom up to the camera's cap would bring to the floor ("K7 listed"); a step's
                           `icon_ok` ("why") waives it. Text is K7's own checks' (mark frames, must read); a box with
                           nothing drawn in it is measured by its own size (the mark itself is what is seen)

Listed findings carry " listed" (or " waived") in their rule: the line check makes no marker of them (checks/report.md
shows them). A check that raises gives "<rule> not run", which the line check stops on.
Calibration: research/tj2_04_fix/X05/r619_probe_05a_r1.txt (05-A's first layers round, the spotlights David saw) and
r619_survey.txt (the spotlights of twelve runs' plans as they stand).
"""
from pathlib import Path

import numpy as np

from pipeline.edit import camera as cam
from pipeline.edit import linecheck as lc
from pipeline.edit.checks import _gray_at, _mark_box, finding, passed_video, phone_floor

NAMES = ("spot_contrast", "icon_floor")

SPOT_FLOOR = 1.15       # R619 (David, 2026-11-18, 05-A: "I think arrows would be better"): Texas measured 1.01, Florida
                        # 1.05 and California 1.08 on the recording (their dark fills on the white map); spotlights in
                        # videos David passed measure as low as 1.17 and 1.20 (Journey 1's 03-C and 03-B,
                        # X05/r619_all_runs.txt; R108 review B2a corrected this note), and Rhode Island's light fill
                        # ("showed well") 1.57
SPOT_NEAR = 1.30        # listed for the reviewer: between the floor and the weakest ordinary spotlight (04-E's p2.04b
                        # at 1.26, 05-B's p3.01 at 1.34, of 162 spotlights in twelve runs)
SPOT_RING_PX = 24       # the surround: this far outside the lit region's pad, in the recording's px


def spot_contrast(gray, box, pad, keep, ring=SPOT_RING_PX):
    """R619's measure for one lit region of a spotlight: {"ratio", "lit" (its mean grey level), "around" (the ring's
    mean before the dim), "lit_main", "around_main" (the medians)}; None when the region or its ring is off the frame.

    gray: the recording's frame as grey levels (0 to 255), full size. box: (x0, y0, x1, y1), the mark's box; pad: the
    highlight's pad_px (the lit region is the box grown by it); keep: what the dim leaves of the rest (1 less its
    dim_opacity, 0.58). The ratio is the lit region's level over the dimmed ring's (1 added to each, so a black ring
    divides), taken on the means and on the medians, the greater of the two: the means say whether the region as a
    whole is brighter than its surround, the medians whether its main surface is (a row of a dark pane, lit inside
    that pane, has white page in its ring: its means say 1.0 to 1.4, its medians 1.7, and it shows as a lighter band
    of its own pane; a spotlight on a pill half the region's size has medians near 0.9 and means of 1.5)."""
    g = np.asarray(gray, dtype=float)
    H, W = g.shape
    x0, y0 = max(0, int(round(box[0] - pad))), max(0, int(round(box[1] - pad)))
    x1, y1 = min(W, int(round(box[2] + pad))), min(H, int(round(box[3] + pad)))
    if x1 <= x0 or y1 <= y0:
        return None
    rx0, ry0, rx1, ry1 = max(0, x0 - ring), max(0, y0 - ring), min(W, x1 + ring), min(H, y1 + ring)
    outside = np.ones((ry1 - ry0, rx1 - rx0), bool)
    outside[y0 - ry0:y1 - ry0, x0 - rx0:x1 - rx0] = False
    lit, around = g[y0:y1, x0:x1], g[ry0:ry1, rx0:rx1][outside]
    if not around.size:
        return None
    means = (lit.mean() + 1) / (around.mean() * keep + 1)
    mains = (float(np.median(lit)) + 1) / (float(np.median(around)) * keep + 1)
    return {"ratio": round(float(max(means, mains)), 3), "lit": round(float(lit.mean()), 1),
            "around": round(float(around.mean()), 1), "lit_main": round(float(np.median(lit)), 1),
            "around_main": round(float(np.median(around)), 1)}


def spot_time(mark):
    """The edit time a spotlight is measured at: the middle of its hold (its draw's end to its fade's start; a mark
    swapped away as soon as it is drawn has no hold: its draw's end)."""
    return (mark["draw1"] + max(mark["draw1"], mark.get("fade0", mark["draw1"]))) / 2


def check_spot_contrast(run_dir, plan, by_id, frames=None, passed=None):
    """P2, R619: every spotlight's lit regions (the mark's box and its `extra` boxes) against their dimmed surround
    (spot_contrast), on the recording at spot_time. One finding a region under SPOT_NEAR: "P2" under SPOT_FLOOR (the
    line check stops; "P2 approved listed" in a video David passed, R108 review B2a S2: a re-plan that moves the hold
    onto a darker frame must not stop a passed video), "P2 listed" above it, "P2 waived" with the step's `spot_ok`.
    frames: {source time: grey frame} for the tests; else read from the run's recording (none there, or a plan with no
    segments: nothing to measure)."""
    marks = [m for m in (plan.get("marks") or {}).get("layers") or [] if m.get("kind") == "highlight"]
    video = Path(run_dir) / (plan.get("video") or "raw.mp4")
    if not marks or not plan.get("segments") or (frames is None and not video.is_file()):
        return []
    st = (plan["marks"].get("style") or {}).get("highlight") or {}
    keep, pad = 1 - st.get("dim_opacity", 0.42), st.get("pad_px", 6)
    at = {id(m): lc.src_at(plan, spot_time(m))[0] for m in marks}
    if frames is None:
        frames = _gray_at(video, list(at.values()), plan["fps"], scale=1)
    found = []
    for m in marks:
        t = spot_time(m)
        for b in [m] + list(m.get("extra") or []):
            box = _mark_box(b)                        # from/to either way round (review A, R619-1)
            got = spot_contrast(frames[at[id(m)]], box, pad, keep)
            if got is None or got["ratio"] >= SPOT_NEAR:
                continue
            why = (by_id.get(m.get("step")) or {}).get("spot_ok")
            what = (f"{m.get('step')}'s spotlight on ({box[0]:.0f}, {box[1]:.0f}) to ({box[2]:.0f}, {box[3]:.0f}) lights "
                    f"an area {got['ratio']:.2f} times as bright as its dimmed surround (lit {got['lit']:.0f}, its main "
                    f"surface {got['lit_main']:.0f}; around it {got['around']:.0f}, mostly {got['around_main']:.0f}, "
                    f"dimmed to {keep:.2f} of that)")
            if got["ratio"] < SPOT_FLOOR and why:
                found.append(finding("spot_contrast", "P2 waived", t, f"{what}: waived, {why}", **got))
            elif got["ratio"] < SPOT_FLOOR:
                passed = passed_video(plan) if passed is None else passed
                found.append(finding("spot_contrast", "P2 approved listed" if passed else "P2", t, f"{what}, under {SPOT_FLOOR}: a spotlight never marks "
                                     "a dark area (R619), the lit area doesn't stand out. Mark it with an arrow (the "
                                     "step's mark kind), or give the step `spot_ok` with David's reason", **got))
            else:
                found.append(finding("spot_contrast", "P2 listed", t, f"{what}: over the floor ({SPOT_FLOOR}), under "
                                     f"{SPOT_NEAR}: look at it (R619)", **got))
    return found


ICON_DIFF = 24          # grey levels off the box's background that count as drawn (the change the overlay-building
                        # check counts as one, checks.check_overlay_building)
ICON_MIN_PX = 12        # a shape of fewer drawn pixels than this is a speck, not an icon
ICON_JOIN_PX = 3        # shapes this near each other are one icon's parts (a cylinder's bands, a calendar's rings)
ICON_MIN_THICK_PX = 3   # a shape thinner than this is a rule, a border's stub or a text caret, not an icon (review
                        # B1: a 1 by 14 px caret sized as a 14 px icon, a 20 by 1 px rule outsizing the icon beside it)
ICON_RULE_LEN_PX = 12   # a shape that thin and longer than this is a rule or a caret, dropped before the join (review
                        # B2a S3: a 20 by 1 px rule 2 px under a 12 px icon joined it and sized it 20 by 15); shorter
                        # thin parts (a calendar's rings, a cylinder's bands) still join their icon
ICON_MAX_SHAPES = 300   # more shapes than this in one box is a picture or text OCR didn't read, not an icon: its extent
ICON_CAP_DEFAULT = 2.6  # the camera's cap for a plan that names none (named_area.zoom_to_pass's own default)


def icon_size(gray, box):
    """The largest thing drawn wholly inside a mark's box on the recording: (width, height) in recording px, or None
    when nothing is. Drawn: the pixels ICON_DIFF or more grey levels off the box's background (its median level: an
    icon's strokes cover less than half of it), joined into shapes (touching pixels; shapes within ICON_JOIN_PX of
    each other are one). A shape the box's edge cuts is not what the mark frames (a pane's border, a neighbour's
    corner, the next row's icon), and a shape of under ICON_MIN_PX pixels is a speck: neither is sized. Of the rest,
    the one with the longest side (04-E's two chain links, one over the other in a 38 by 60 px box beside a column's
    border: 16 by 8 px each)."""
    import cv2
    g = np.asarray(gray, dtype=float)
    H, W = g.shape
    x0, y0, x1, y1 = (max(0, int(round(box[0]))), max(0, int(round(box[1]))), min(W, int(round(box[2]))),
                      min(H, int(round(box[3]))))
    if x1 - x0 < 3 or y1 - y0 < 3:
        return None
    crop = g[y0:y1, x0:x1]
    drawn = (np.abs(crop - np.median(crop)) >= ICON_DIFF).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(drawn, connectivity=8)
    h, w = drawn.shape
    parts = [[int(x), int(y), int(x + cw), int(y + ch), int(area)] for x, y, cw, ch, area in stats[1:n]
             if x > 0 and y > 0 and x + cw < w and y + ch < h]
    parts = [p for p in parts if not (min(p[2] - p[0], p[3] - p[1]) < ICON_MIN_THICK_PX
                                      and max(p[2] - p[0], p[3] - p[1]) > ICON_RULE_LEN_PX)]
    if len(parts) > ICON_MAX_SHAPES:
        return max(p[2] for p in parts) - min(p[0] for p in parts), max(p[3] for p in parts) - min(p[1] for p in parts)
    joined = True
    while joined:                                     # shapes within ICON_JOIN_PX of each other: one icon's parts
        joined = False
        for i in range(len(parts)):
            for j in range(i + 1, len(parts)):
                a, b = parts[i], parts[j]
                if (max(a[0], b[0]) - min(a[2], b[2]) <= ICON_JOIN_PX
                        and max(a[1], b[1]) - min(a[3], b[3]) <= ICON_JOIN_PX):
                    parts[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]), a[4] + b[4]]
                    del parts[j]
                    joined = True
                    break
            if joined:
                break
    parts = [p for p in parts if p[4] >= ICON_MIN_PX and min(p[2] - p[0], p[3] - p[1]) >= ICON_MIN_THICK_PX]
    if not parts:
        return None
    p = max(parts, key=lambda p: max(p[2] - p[0], p[3] - p[1]))
    return p[2] - p[0], p[3] - p[1]


def check_icon_floor(run_dir, plan, by_id, frames=None, words=None):
    """K7, R620: every rectangle and spotlight whose box (and each `extra` box) holds no text is sized from the
    largest thing drawn in it (icon_size) through the camera at spot_time; its longer side (an icon's size: a 16 px
    icon drawn 16 by 8) under the phone floor fails ("K7"), is listed in a video David passed ("K7 approved listed"),
    where no zoom up to the camera's cap would reach the floor ("K7 listed") or with the step's `icon_ok` ("K7
    waived"). No phone floor for the plan (checks.phone_floor: the switch off and no named floor of the exercise's
    own): nothing is measured.
    frames: {source time: grey frame} and words: {edit time: OCR words in recording px} for the tests; else the
    run's recording and named_area's OCR cache (r567.ocr_words)."""
    floor = phone_floor(plan)
    marks = [m for m in (plan.get("marks") or {}).get("layers") or [] if m.get("kind") in ("rect", "highlight")]
    video = Path(run_dir) / (plan.get("video") or "raw.mp4")
    if not floor or not marks or not plan.get("segments") or (frames is None and not video.is_file()):
        return []
    from pipeline.edit import named_area, r567
    W, H, keys = plan["width"], plan["height"], plan.get("camera") or []
    z = (plan.get("settings") or {}).get("zoom") or {}
    cap = cam.cap_of(z) if "max" in z else ICON_CAP_DEFAULT
    at = {id(m): lc.src_at(plan, spot_time(m))[0] for m in marks}
    if frames is None:
        frames = _gray_at(video, list(at.values()), plan["fps"], scale=1)
    if words is None:
        words = r567.ocr_words(run_dir, plan, sorted({spot_time(m) for m in marks}))
    passed, found = None, []
    for m in marks:
        t = spot_time(m)
        zoom = cam.cam_at(keys, t, W, H)[0]
        for b in [m] + list(m.get("extra") or []):
            box = _mark_box(b)
            if r567.held_text(box, words.get(t) or []):
                continue                              # text: K7's own checks measure it
            size, bound = icon_size(frames[at[id(m)]], box), False
            if size is None:                          # nothing sized: the icon may fill its box edge to edge (review
                size = (round(box[2] - box[0]), round(box[3] - box[1]))   # A, R620-1): the box itself bounds it
                bound = True
            if round(max(size) * zoom) >= floor:      # whole px, as K7's text checks round (review B1)
                continue
            passed = passed_video(plan) if passed is None else passed
            why = (by_id.get(m.get("step")) or {}).get("icon_ok")
            need = named_area.zoom_to_pass(max(size), floor, cap=cap)
            what = (f"the {m['kind']} mark of {m.get('step')} on ({box[0]:.0f}, {box[1]:.0f}) to ({box[2]:.0f}, "
                    f"{box[3]:.0f}) frames no text, and "
                    + (f"the box itself is only {size[0]} by {size[1]} px on the recording (nothing in it could be "
                       "sized), so whatever it frames is at most" if bound else
                       f"the largest thing drawn in it is {size[0]} by {size[1]} px on the recording:")
                    + f" {max(size) * zoom:.0f} px on screen at {zoom:.2f}x, under the {floor} px phone floor")
            if why:
                rule, say = "K7 waived", f"waived, {why}"
            elif need is None:
                rule, say = "K7 listed", (f"no zoom up to the camera's cap ({cap}x) brings it to the floor, so it is "
                                          f"listed (R620): a callout or a card shows it larger, or the step's "
                                          f"`icon_ok` says why it stands")
            else:
                rule = "K7 approved listed" if passed else "K7"
                say = (f"an icon or symbol a line marks reaches the floor as text does (K7, R620): the mark's zoom_min "
                       f"{need} or more, or the step's `icon_ok` with David's reason")
            found.append(finding("icon_floor", rule, t, f"{what}: {say}", step=m.get("step"),
                                 px=round(max(size) * zoom, 1), zoom=round(zoom, 2), need=need, box_bound=bound))
    return found


def run(run_dir, plan, by_id, out_dir, want):
    """The checks that `want` (a set of check names) asks for; one that can't run says so in its own section and
    leaves the others to run."""
    jobs = [("spot_contrast", "P2", lambda: check_spot_contrast(run_dir, plan, by_id)),
            ("icon_floor", "K7", lambda: check_icon_floor(run_dir, plan, by_id))]
    found = []
    for name, rule, job in jobs:
        if name not in want:
            continue
        try:
            found += job()
        except Exception as e:                        # noqa: BLE001 (said in the report, the rest still run)
            # "not run", not "listed": the line check stops on it, so a crashed check can't pass
            found.append(finding(name, f"{rule} not run", None, f"{name} not run: {type(e).__name__}: "
                                 f"{str(e)[-200:]}"))
    return found
