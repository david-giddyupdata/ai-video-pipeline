"""Region-dwell zoom (SPEC §7.2, §7.3; David's framing decisions and S4 notes of 2026-10-06).

The camera follows *beats*: moments when a box must be on screen (a click target as the cursor arrives, a mark as the
cursor sets off to draw it, the subject of a line as the line starts). Navigation needs *full* frame: a navigate step
until its URL has been shown (its marks released), and a click that opens a new tab from the click until the new
page has been seen. Between those:
  - zoom in as soon as the full-frame need ends (not waiting for the next line), on the coming beats that fit at `level`;
  - a beat outside the view: ease out slightly if everything still fits at `refit_min` (a wide mark stays on screen),
    otherwise pan to the beat's region (nearby work: pan, don't zoom out and back in);
  - zoom out at a click that opens a new tab; at a cut the change is instant and so unseen.
Moves are linear (R45). The camera rests at `level`; a step with `zoom.max` in steps.json (a tight spot) lets its
shot go further, up to the cap `max` (R42).

R123 (`zoom.safe_px`): every beat sits inside the title-safe area of the output frame, a margin per side, and a beat
marked `whole` (a dialog, panel or menu the line refers to) is shown whole. R269: a zoomed shot keeps the browser's
tab strip and address bar out even where a box then meets the page's top (the view's top there is an edge, as the
screen's own); the chrome shows only for a box up in it. Without `safe_px` the camera keeps one margin, `margin_px`, on
every side (the dashboard exercise's framing, unchanged).

R125: `level` (1.35x) is the norm and zoom changes are rare. A whole dialog that fits at `level` is framed there; one
that doesn't is framed at its own size when the step says so (`fit: "own"`: the box fills the frame, no title-safe
margin, as the Windows Open dialog), else the planner leaves it out of the beats and the camera pans to what the lines
name inside it (`fit: "pan"`, the default). An ease-out (R43) never goes below `refit_min`; where that can't keep the
browser chrome out, the camera pans instead. Full frame is for navigation (R40, R44) and nothing else.

R157: a step whose action changes something the viewer must see whole (both charts after they fit, the dashboard as it
opens, the filter at work) gives `fit: "zoom"`: the camera zooms out until the box sits inside title-safe, full frame
at most. R156: with `reframe_on_level` (Section A) a tight step's beats get a closer shot of their own, then the
camera goes back to the rest level; the dashboard exercise keeps the old behaviour.

R281 (a zoom change needs a reason the learner can see; round 2b: "there is no reason to zoom out between clicks"):
the way back to rest waits for a move the camera needs anyway (a beat the closer view doesn't hold, or K5's as a
dialog closes); a beat outside the closer view, with the camera coming back in within HOLD_BACK_S, is panned to at the
closer zoom; what a line is about, too big for any zoom, is panned to at the zoom rather than shown at full frame; and
hold_through turns any move out and back in within HOLD_BACK_S, every beat between in one of the two closer views, into
a hold and one move.

R336 (`read` on a beat: a step whose text the viewer must read): its shot keeps the step's zoom. It never eases out to
hold more (the camera pans at the zoom), it is framed on its own even inside a dialog framed whole (the planner marks it
`apart`; a dialog framed at its own size, R125, still holds its beats), and a pan to or from it takes as long as
PAN_MAX_PX_S asks. Without `read` beats a plan is what it was.

R345 (a move too far to pan, too_far: David on the 2 s pan at 2.9x across the PostgreSQL video's page, "a case where we
should bend the rule and zoom out and back"): between two shots closer than rest, a slide over PAN_MAX_PX_S goes out to
the rest shot of where it's going, holds FAR_HOLD_S and comes back in, each leg pan_s, and neither hold_through nor
no_bounce folds it back into a pan. A move that starts or ends at rest takes its normal length, never a slowed one.

Camera keyframes are {t, s, x, y}: edit time, scale, and the source-frame point at the centre of the output. The
renderer interpolates linearly between keyframes and keeps the view inside the frame (remotion/src/camera.ts).
"""
import math

NAV_EXPECT = ("url_contains", "new_tab")
PAGE_TOP_SLACK = 12                 # R269: a box this far over the page's top line is still in the page (a mark's pad)


def clamp_centre(s, x, y, W, H):
    hw, hh = W / (2 * s), H / (2 * s)
    return min(max(x, hw), W - hw), min(max(y, hh), H - hh)


def cam_at(keys, t, W, H):
    """(s, x, y) at edit time t; same as remotion/src/camera.ts cameraAt."""
    if not keys:
        return 1.0, W / 2, H / 2
    k0 = keys[0]
    if t <= k0["t"]:
        s, x, y = k0["s"], k0["x"], k0["y"]
    else:
        s, x, y = keys[-1]["s"], keys[-1]["x"], keys[-1]["y"]
        for a, b in zip(keys, keys[1:]):
            if a["t"] <= t < b["t"]:
                u = (t - a["t"]) / (b["t"] - a["t"]) if b["t"] > a["t"] else 1.0
                s, x, y = a["s"] + (b["s"] - a["s"]) * u, a["x"] + (b["x"] - a["x"]) * u, a["y"] + (b["y"] - a["y"]) * u
                break
    x, y = clamp_centre(s, x, y, W, H)
    return s, x, y


def to_screen(keys, t, p, W, H):
    s, x, y = cam_at(keys, t, W, H)
    return (p[0] - x) * s + W / 2, (p[1] - y) * s + H / 2


def _union(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def margins(z):
    """(left, top, right, bottom) in output px: R123's title-safe area, else margin_px on every side."""
    sp = z.get("safe_px")
    if sp:
        return sp["left"], sp["top"], sp["right"], sp["bottom"]
    m = z["margin_px"]
    return m, m, m, m


def _fit(box, z, W, H):
    if z.get("safe_px"):
        mL, mT, mR, mB = margins(z)
        return min((W - mL - mR) / max(1.0, box[2] - box[0]), (H - mT - mB) / max(1.0, box[3] - box[1]))
    m = z["margin_px"]
    w, h = box[2] - box[0] + 2 * m, box[3] - box[1] + 2 * m
    return min(W / w, H / h)


def safe_centre(box, s, z, W, H, page_top):
    """R123: the centre that puts box in the middle of the safe area at scale s, moved as little as needed to keep
    the browser chrome out, or, when that would crowd the box against the top, moved up to show the chrome whole."""
    mL, mT, mR, mB = margins(z)
    want_x = (box[0] + box[2]) / 2 - ((mL + W - mR) / 2 - W / 2) / s
    want_y = (box[1] + box[3]) / 2 - ((mT + H - mB) / 2 - H / 2) / s
    hw, hh = W / (2 * s), H / (2 * s)
    span = lambda lo, hi, want: min(max(want, lo), hi) if lo <= hi else (lo + hi) / 2
    x = span(box[2] + mR / s - hw, box[0] - mL / s + hw, want_x)     # the box inside the safe area, left to right
    y_lo, y_hi = box[3] + mB / s - hh, box[1] - mT / s + hh            # and top to bottom
    y = span(y_lo, y_hi, want_y)
    if z.get("crop_chrome") and H / s <= H - page_top:                 # in the page: keep the browser chrome out
        no_chrome = page_top + hh
        if no_chrome <= y_hi:
            y = max(y, no_chrome)
        elif box[1] >= page_top - PAGE_TOP_SLACK:                      # R269: even where the box then meets the
            y = no_chrome                                              # page's top, the view's top, as at the edge
            # (its slack: a mark's pad over the page's top line is still the page, round 2's Athena p3.29, whose
            # padded name at y 78.9 showed the browser's bars whole for the last 30 s)
        elif y_lo <= hh <= y_hi:                                       # a box up in the chrome: show it whole
            y = hh
    return clamp_centre(s, x, y, W, H)


def cap_of(z):
    """The most any shot zooms (§7.3; David accepts 2x softness): the settings' max, and no further than soft_factor
    times the capture's px per output px. A step's zoom.max above it is clipped to it (the planner warns, R42)."""
    return min(z["max"], z.get("soft_factor", 1.5) * z.get("capture_px_per_output_px", 1.0))


def plan_shots(beats, fulls, cuts, z, W, H, page_top, T):
    """beats: [{t, box, step}] (edit s, frame px); fulls: [{t0, t1, step}]; cuts: edit times of hard cuts.
    Returns (keyframes, notes)."""
    notes = []
    if not z.get("enabled", True):
        return [], notes
    cap = cap_of(z)
    FULL = {"s": 1.0, "x": W / 2, "y": H / 2}

    base = z["level"]
    rest345 = far_rest_of(z)                                             # R345's rest (far_rest_of)
    read_steps = {b["step"] for b in beats if b.get("read")}             # R336
    lvl = lambda e: max(base, e.get("level") or base,                    # a tight-spot step (zoom.max) may go further
                        min(cap, e.get("min_s") or 0) if z.get("min_s_level") else 0)   # loop build 5e: a beat
    #   framed afresh for its `min_s` (K7's floor: a spotlight or a mark on small text) is framed at it, not at the
    #   level below it (06-C p2.01's mark on "Color": 2.35x asked, 2.20x given, 19 px)
    safe = bool(z.get("safe_px"))
    mL, mT, mR, mB = margins(z)
    whole_floor = z.get("whole_min_level", 1.0)                          # R123: a whole dialog zooms out to full frame
    reframe = bool(z.get("reframe_on_level"))                            # R156 (Section A): see the beat loop
    floor_of = lambda es, fl: min(fl, whole_floor) if any(e.get("whole") for e in es) else (   # R565 (pipeline.edit.
        min(fl, z["wide_min_level"]) if z.get("wide_min_level") and any(e.get("wide_ok") for e in es) else fl)   # zoom)
    rest_z = z.get("rest") if z.get("wide_min_level") and z.get("rest") else None   # R565 (loop build 5c): a beat too
    # big for the rest zoom that nothing marked wide_ok frames its part nearest the view at the rest (as an `about`
    # does), not full frame (Fable on 5b: a 1.2x-sized click target went to 1.00x, its sheet text under the floor)

    def shot(boxes, floor=None, level=None, strict=False, align=None):
        """The shot that frames boxes: None when none fits above floor. strict: None too when no shot above floor
        keeps a strip of browser chrome out (an ease-out then gives way to a pan, R125); otherwise the shot with the
        strip is returned, as before, since a beat left unframed would mean full frame for nothing. align "left": the
        box against the left of title-safe, not centred, so a caption has room on the right (R157)."""
        box = _union(boxes)
        s = min(level or base, cap, _fit(box, z, W, H))
        whole_ok = (floor or z["min_level"]) <= 1.0                     # a whole dialog: full frame at least
        if s < (floor or z["min_level"]):
            return dict(FULL) if whole_ok else None
        if s <= 1.0 or (safe and whole_ok and s < z.get("wide_min_level", z["min_level"])):   # nothing smaller than the screen, nor a
            return dict(FULL)                                            # 1.05x wobble on a near-screen-sized dialog
        if safe:
            s = math.floor(s * 1000) / 1000                              # stored rounded down: the box still fits
            cx, cy = safe_centre(box, s, z, W, H, page_top)
            top = cy - H / (2 * s)
            if z.get("crop_chrome") and 0.5 < top < page_top - 0.5:     # a strip of browser chrome would show: zoom
                tries = []                                               # out until the view starts at the page, or
                if box[3] > page_top:                                    # shows the chrome whole (R123), only for a
                    tries.append((H - mB) / (box[3] - page_top))         # box up in the chrome (R269)
                if box[1] < page_top - 0.5:
                    tries.append((H - mB) / box[3])
                for s2 in sorted({math.floor(v * 1000) / 1000 for v in tries if v < s}, reverse=True):
                    if s2 < (floor or z["min_level"]) or s2 <= 1.0:   # never below the shot's floor: an ease-out
                        continue                              # stays above refit_min (R43, R125); a whole dialog
                    c2 = safe_centre(box, s2, z, W, H, page_top)      # below the floor goes full frame (the else)
                    t2 = c2[1] - H / (2 * s2)
                    if not 0.5 < t2 < page_top - 0.5 and fits({"s": s2, "x": c2[0], "y": c2[1]}, box):
                        s, (cx, cy) = s2, c2
                        break
                else:
                    if whole_ok:                              # no shot above the floor keeps the chrome strip out
                        return dict(FULL)
                    if strict:
                        return None
            if align == "left":
                cx = clamp_centre(s, box[0] - mL / s + W / (2 * s), cy, W, H)[0]
            return {"s": s, "x": round(cx, 1), "y": round(cy, 1)}
        else:
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            if z.get("crop_chrome") and H / s <= H - page_top:             # in the page: keep the browser chrome out
                cy = max(cy, page_top + H / (2 * s))
            cx, cy = clamp_centre(s, cx, cy, W, H)
        return {"s": round(s, 3), "x": round(cx, 1), "y": round(cy, 1)}

    def own_shot(box):
        """R125: a dialog the lines treat as a whole is framed at its own size: its box fills the frame with no
        title-safe margin (its own edge is the frame's edge), never below the screen's own size."""
        s = math.floor(min(W / max(1.0, box[2] - box[0]), H / max(1.0, box[3] - box[1])) * 1000) / 1000
        if s <= 1.0:
            return dict(FULL)
        cx, cy = clamp_centre(s, (box[0] + box[2]) / 2, (box[1] + box[3]) / 2, W, H)
        return {"s": s, "x": round(cx, 1), "y": round(cy, 1)}

    def fits(c, box):
        s = c["s"]
        hw, hh = W / (2 * s), H / (2 * s)
        x0, y0 = max(0.0, c["x"] - hw), max(0.0, c["y"] - hh)          # a margin at the screen's own edge can't be had:
        x1, y1 = min(W, c["x"] + hw), min(H, c["y"] + hh)              # the view stops there (R123)
        edge = lambda v, lim: abs(v - lim) < 0.5
        tol = 0.5                                                        # px: rounding of stored keyframes
        page = z.get("crop_chrome") and s > 1.0 and edge(y0, page_top)  # R269: the page's top, where a zoomed view
        return ((box[0] >= x0 + mL / s - tol or edge(x0, 0)) and (box[2] <= x1 - mR / s + tol or edge(x1, W)) and   # stops too
                (box[1] >= y0 + mT / s - tol or edge(y0, 0) or page) and (box[3] <= y1 - mB / s + tol or edge(y1, H)) and
                x0 - tol <= box[0] and box[2] <= x1 + tol and y0 - tol <= box[1] and box[3] <= y1 + tol) if safe else \
               (c["x"] - hw + mL / s <= box[0] and box[2] <= c["x"] + hw - mR / s and
                c["y"] - hh + mT / s <= box[1] and box[3] <= c["y"] + hh - mB / s)

    def click_of(e):
        """Loop build 5e (Fable on 5c, finding 7): the step's click point nearest the beat (recording px), or None;
        a beat too big for the rest is framed on it rather than on its part nearest the view or its middle (a
        1000 x 800 dashboard at scale 1.0, 1.75x: its middle can leave a control near its edge out)."""
        got = (z.get("click_at") or {}).get(e.get("step")) or []
        if not got:
            return None
        _t, x, y = min(got, key=lambda c: abs(c[0] - e["t"]))
        b_ = e["box"]
        if not (b_[0] - 8 <= x <= b_[2] + 8 and b_[1] - 8 <= y <= b_[3] + 8):
            return None                                  # a click outside the box: not this beat's subject
        return x, y

    def closing_ring(t):
        """F4 (2026-11-15; Fable's review, findings 2 and 3): the end of the click circle still showing at t (R301: no
        camera move while one shows), the latest if more than one; else None. The circles are z's rings (plan.py: the
        ones wait_for_rings gets, a double-click's two rings, cut at a cut); without them, z's click_at with one
        circle's length. A click up to a frame after t counts too: the dialog's close (the step log) and the click
        (the cursor track) needn't agree to the frame."""
        rings = z.get("rings")
        if rings is None:
            from pipeline.edit.marks import CLICK_RING_S      # (marks imports camera: not at the top)
            rings = [(c[0], c[0] + CLICK_RING_S) for cs in (z.get("click_at") or {}).values() for c in cs]
        ends = [r1 for r0, r1 in rings if r0 <= t + 1 / 30.0 + 1e-6 and r1 > t + 1e-6]
        return max(ends) if ends else None

    def part_in_view(box, c):
        """R125: the part of box that fits title-safe at c's zoom, the part nearest c's view (a pan as short as it
        can be); box itself where it fits."""
        s = c["s"]
        x0, y0 = clamp_centre(s, c["x"], c["y"], W, H)
        x0, y0 = x0 - W / (2 * s) + mL / s, y0 - H / (2 * s) + mT / s          # the view's title-safe top left
        def span(a0, a1, v0, size):
            if a1 - a0 <= size:
                return a0, a1
            lo = min(max(v0, a0), a1 - size)
            return lo, lo + size
        (bx0, bx1), (by0, by1) = (span(box[0], box[2], x0, (W - mL - mR) / s - 2),
                                  span(box[1], box[3], y0, (H - mT - mB) / s - 2))
        return (bx0, by0, bx1, by1)

    events = sorted([("full", f["t0"], f) for f in fulls] + [("beat", b["t"], b) for b in beats],
                    key=lambda e: (e[1], e[0] != "full"))
    keys = [{"t": 0.0, **FULL}]
    add = lambda t, c: keys.append({"t": round(max(t, keys[-1]["t"]), 4), **c})
    cur, boxes, full_until, shot_start, cur_level, cur_whole = None, [], 0.0, None, base, False
    cur_want = base                                                      # the level the shot's beats asked for
    own_until, cur_own = 0.0, False                                      # a dialog framed at its own size (R125)
    needs = []                                                           # wholes this shot plan frames full
    owns = []                                                            # and dialogs it frames at their own size
    whole_until = 0.0                                                    # the whole dialog the shot frames closes
    held = []                                                            # R295: (box, until, step) of the shot's beats
    end_hold, hold_subject = False, None                                 # R295: a new line about more than the view

    def counting(t):
        """R295: the shot's boxes still counting at t: a mark until it fades, an about to its line's end, a dialog
        until it closes, a click target through its ring (the planner's `until`); one without a span counts while
        its shot lasts, as `boxes` always did."""
        return [b for b, u, _ in held if u is None or u >= t - 1e-6]

    def hold(members):
        return [(m["box"], m.get("until"), m.get("step")) for m in members]

    def too_fast(a, c, dur):
        """K6, R295: a move whose picture slides faster than PAN_MAX_PX_S (output px a second) over dur."""
        return math.hypot(a["x"] - c["x"], a["y"] - c["y"]) * max(a["s"], c["s"]) > PAN_MAX_PX_S * dur + 1e-6

    def by_rest(t0, t1, c, boxes):
        """R345: cur to c between t0 and t1 by way of the rest zoom, the view the rest shot of where it's going (boxes:
        what c frames), so the line goes on over the page the camera closes in on (midway between the two shots, the
        first try, cut what both ends show at the frame's edges: PostgreSQL's 03:59, the fresh review). Returns False,
        adding nothing, where t0 to t1 has no room for the hold, which would be K1's churn (the caller pans and notes
        it; check_camera lists it)."""
        if t1 - t0 < 2 * z["pan_s"] + FAR_HOLD_S - 1e-6:
            return False
        rest = shot(boxes, level=rest345) or dict(FULL)                 # V06A (2026-11-18): no view above zoom's
        # min_level holds boxes at the rest level (shot() is None), so the widest view is the way out: full frame
        # (06-A's plan-try A added a None keyframe here and stopped on a TypeError)
        if rest and rest_near(z) and c["s"] <= rest["s"] * (1 + NUDGE_MAX_ZOOM) + 1e-9:   # F5: c is (about) a rest
            add(t0, cur)                                                 # view itself: straight there, held (no
            add(t0 + z["pan_s"], c)                                      # stop at rest, no nudge back in: 01-A
            add(t1, c)                                                   # 03:06.8, 1.40x to 1.43x)
            notes.append(f"out to {c['s']}x at ({c['x']:.0f}, {c['y']:.0f}) from {t0:.1f}s and held: within "
                         f"{NUDGE_MAX_ZOOM:.0%} of the rest ({rest['s']}x), no rest stop (R345, R302; F5)")
            return True
        add(t0, cur)
        add(t0 + z["pan_s"], rest)
        add(t1 - z["pan_s"], rest)
        add(t1, c)
        notes.append(f"out to rest ({rest['s']}x at ({rest['x']:.0f}, {rest['y']:.0f})) from {t0:.1f}s and back in to "
                     f"{c['s']}x by {t1:.1f}s: too far to pan (R345)")
        return True

    def ahead(i, first, at=None):
        """The run of beats from events[i] on, up to the next full need, that fit together at their level (a whole
        dialog's beats share its box, so they group at the level the dialog allows), or at `at` (R281: the closer
        zoom kept on the way back to rest). Returns (boxes, level, floor, members)."""
        group, level, members = [first["box"]], at or lvl(first), [first]
        if first.get("whole"):
            level = min(level, max(whole_floor, _fit(first["box"], z, W, H)))
        for kind, t, e in events[i + 1:]:
            if kind == "beat" and e.get("test"):                         # R295's line tests frame nothing
                continue
            if kind == "full" or e.get("whole") != first.get("whole") or e.get("t_end") != first.get("t_end"):
                break                                                    # a dialog's shot holds only its own beats
            if reframe and lvl(e) != lvl(first):                         # R156: a tight step's shot is its own
                break
            want = max(level, lvl(e)) if not e.get("whole") else min(level, max(whole_floor, _fit(e["box"], z, W, H)))
            lim = math.floor(min(want, cap) * 1000) / 1000 if safe else min(want, cap)   # shot() rounds down
            if e["t"] < full_until or (shot(group + [e["box"]], level=want, floor=floor_of(members + [e], z["min_level"]))
                                       or {}).get("s", 0) < lim - 1e-6:
                break
            group.append(e["box"])
            members.append(e)
            level = want
        return group, level, floor_of(members, z["min_level"]), members

    def back_level(i, t):
        """R281: the zoom the first beat after events[i] that asks for more than it asks for, if it comes within
        HOLD_BACK_S of the move toward events[i] and before any full frame: the zoom the camera would come back to."""
        for kind, t2, e2 in events[i + 1:]:
            if kind == "full" or t2 - (t - z["pan_s"]) > HOLD_BACK_S:
                return None
            if e2.get("test"):
                continue
            if lvl(e2) > lvl(events[i][2]) + 1e-6:
                return lvl(e2)
        return None

    def close(t_out, delay=0.0, cut_by=None):
        nonlocal cur, shot_start
        if cur is None:
            return
        if t_out - keys[shot_start]["t"] < z["min_dwell_s"]:              # too short to be worth a zoom
            notes.append(f"zoom at {keys[shot_start]['t']:.1f}s lasts under {z['min_dwell_s']}s; full view")
            del keys[shot_start:]
        else:
            cut = next((c for c in cuts if t_out <= c <= min(t_out + z["ramp_s"] + 1.0,
                                                              cut_by if cut_by is not None else float("inf"))), None)
            if cut is not None:                                          # unseen across a cut
                add(cut - 0.001, cur)
                add(cut, FULL)
            else:
                add(t_out + delay, cur)
                add(t_out + delay + z["ramp_s"], FULL)
            notes.append(f"zoom out at {keys[-1]['t']:.1f}s" + (" (on the cut)" if cut is not None else ""))
        cur, shot_start = None, None

    for i, (kind, t, e) in enumerate(events):
        if kind == "full":                                               # by: full frame by t0, not from it (an
            close(max(e["t0"] - z["ramp_s"], keys[-1]["t"]) if e.get("by") else e["t0"], e.get("delay", 0.0))   # overview line's start, round 2's S3 21)
            full_until, cur_whole = max(full_until, e["t1"]), False
            continue
        if t < full_until - 1e-6:
            continue                                                     # the full frame is still needed
        if t < own_until - 1e-6:
            continue                                                     # inside a dialog framed at its own size
        if e.get("fit") == "own":                                        # R125: the dialog's box fills the frame
            nxt = own_shot(e["box"])
            if nxt == FULL:                                              # as big as the screen: full frame
                close(max(t - z["ramp_s"], keys[-1]["t"]), cut_by=t)
                full_until, cur_whole = max(full_until, e.get("t_end", t)), False
                needs.append({"t0": t, "t1": full_until})
                notes.append(f"{e['step']}: full frame until {full_until:.1f}s, the whole of what it opened (R125)")
                continue
            if cur:
                up = [u for _, u, st_ in held if u is not None and u <= t and st_ != e.get("step")]   # (a mark going now)
                far = too_far(cur, nxt, rest345, W, H)                      # R345
                if not (far and by_rest(max([keys[-1]["t"], t - 2 * z["pan_s"] - FAR_HOLD_S] + up), t, nxt, [e["box"]])):
                    add(t - z["pan_s"], cur)
                    add(t, nxt)
                    if far:
                        notes.append(f"{e['step']}: too far to pan, but no room to go out and back: R345")
            else:
                in0 = max(full_until, keys[-1]["t"], t - z["ramp_s"])
                shot_start = len(keys)
                add(in0, FULL)
                add(in0 + z["ramp_s"], nxt)
            own_until = e.get("t_end", t)
            owns.append({"t0": t, "t1": own_until})
            notes.append(f"{e['step']}: {nxt['s']}x at ({nxt['x']:.0f}, {nxt['y']:.0f}) by {t:.1f}s, the whole of what "
                         f"it opened at its own size, until {own_until:.1f}s (R125)")
            cur, boxes, cur_level, cur_whole, cur_own = nxt, [e["box"]], base, True, True
            cur_want, held, end_hold = lvl(e), hold([e]), False
            continue
        if e.get("test"):
            # R295: a tight hold lasts while its line is about what's framed. A new line of a step at a lower zoom
            # whose subject (its about, whole or click target, or what its marks sit in: the chart a click brought
            # up, the dialog round it) the closer view doesn't hold ends the hold: its next beat is framed afresh
            # at its own zoom, the subject with it where it fits (Athena p3.08 at 598.5 s, "Look at mid-February
            # ...": 1.8x held on the Data pane for 21 s, the chart's right 27% out; Redshift p1.08 at 67.9 s)
            if (cur is not None and reframe and cur_want > lvl(e) + 1e-6 and not cur_own
                    and not fits(cur, e["box"])):
                end_hold, hold_subject = True, e["box"]
                notes.append(f"{e['step']}: its line is about {tuple(round(v) for v in e['box'])}, which the "
                             f"{cur['s']}x view doesn't hold, so the hold ends at its next beat (R295)")
            continue
        # R123: a shot framed for a whole dialog holds only the dialog's own beats; the first beat after it closes is
        # framed afresh (a full-frame dialog shot would otherwise "fit" everything after it). The same for a dialog
        # framed at its own size (R125): its near-screen-sized view would "fit" the next dialog too (Fable's review,
        # round 4: 1.093x held 49 s past the Open dialog), so the first beat after it is re-framed, and the move
        # back starts as the dialog closes (R41), not only when that beat comes
        leaving_whole = (cur_whole and not e.get("whole")) or cur_own
        was_own, cur_own = cur_own, False
        # R156: with reframe_on_level, a beat of a tight step (zoom.max) gets its own closer shot even where the rest
        # view already shows it (typed text too small to read at 1.35x); without it a tight step only goes further
        # when a new shot starts (R42, the dashboard). R281: the way back to the rest level waits for a move the
        # camera needs anyway: a beat that asks for less zoom but sits in the closer view keeps it (Athena's round
        # 3: 2x out to 1.35x as "The list narrows", 1.6x out to 1.35x as the field list drops, both lists already in
        # view), and the first beat the closer view doesn't hold is framed afresh at its own level; so is K5's way
        # back to rest as a dialog closes (`rest`: a tight dialog's closer view ends with it, 00:11:17's field list)
        down = reframe and cur is not None and lvl(e) < cur_want - 1e-6
        level_change = reframe and cur is not None and (lvl(e) > cur_want + 1e-6 or (   # wanted, not what a dialog
            down and (e.get("rest") or end_hold or not fits(cur, e["box"]))))   # clamped it to (Fable, r6)
        short = bool(cur) and cur["s"] < e.get("min_s", 0) - 1e-3   # stage 3 (05-C p2.11): a lit number's
        if cur and fits(cur, e["box"]) and not leaving_whole and not level_change and not short:   # zoom (K7)
            boxes.append(e["box"])
            held.append((e["box"], e.get("until"), e.get("step")))
            continue
        if cur:
            # R43 for a shot held closer than this beat asks (R295, Fable's review): ease out first, on the boxes
            # still counting, rather than leave them (a mark still up, an about to its line's end); not on K5's way
            # back to rest nor where the line has ended the hold
            live = counting(t) if level_change else boxes   # (still counting as it arrives; none: no ease-out)
            ease = not (leaving_whole or e.get("whole") or e.get("read") or short) and (not level_change or (
                down and not e.get("rest") and not end_hold and live))   # R336: a must-read shot pans, never eases out
            wide = shot(live + [e["box"]], floor=z["refit_min"], strict=True,   # (an ease-out: never closer
                        level=min(cur_level, cur["s"]) if level_change else cur_level) if ease else None   # in)
            if (wide and level_change and abs(wide["s"] - cur["s"]) < 0.01   # a pan at the closer zoom: no faster
                    and too_fast(cur, wide, z["ramp_s"])) or (wide and too_far(cur, wide, rest345, W, H)):   # than the
                wide = None                                      # planner's own, nor too far to pan (R345)
                                                                 # (a new dialog: follow it, not the union with what
                                                                 # it covers)
            if wide is not None and wide == cur:                          # with what it covers
                boxes.append(e["box"])
                held.append((e["box"], e.get("until"), e.get("step")))
                continue
            if wide:                                                     # ease out so the new box fits too
                add(t - z["ramp_s"], cur)
                add(t, wide)
                notes.append(f"{e['step']}: ease out to {wide['s']}x by {t:.1f}s so its box stays on screen")
                cur, boxes = wide, boxes + [e["box"]]
                held.append((e["box"], e.get("until"), e.get("step")))
                continue
            group, glevel, gfloor, members = ahead(i, e)
            nxt = shot(group, level=glevel, floor=gfloor, align=e.get("align"))
            want_e, kept = lvl(e), None
            if (down and level_change and not e.get("whole") and not e.get("rest") and not end_hold
                    and (back := back_level(i, t)) and nxt and nxt != FULL):
                # R281, K1, R43: on the way back to rest, a beat the closer view doesn't hold, with the camera coming
                # back to a closer zoom within HOLD_BACK_S, is panned to at that zoom (no more than the one it is at)
                # where its group fits there, rather than zoomed out to rest and straight back in (Athena's round 3:
                # 1.6x out to 1.35x for p3.14's Apply and in to 1.93x 5 s later; a dialog framed whole keeps R125).
                # The boxes still counting stay in view, and the pan is no faster than PAN_MAX_PX_S (Fable's review:
                # Redshift p3.28 slid 1351 px in 0.5 s at 2x); otherwise the way back to rest it is
                k_ = min(back, cur["s"])
                g2, l2, f2, m2 = ahead(i, e, at=k_)
                live = counting(t)
                alt = shot(g2 + live, level=k_, floor=f2, align=e.get("align"))
                if (alt and alt != FULL and alt["s"] >= math.floor(min(k_, cap) * 1000) / 1000 - 0.01
                        and not too_fast(cur, alt, z["pan_s"])):
                    group, glevel, gfloor, nxt, want_e, kept = g2 + live, l2, f2, alt, k_, k_
                    members = m2 + [{"box": b} for b in live]
            if end_hold and hold_subject and nxt and nxt != FULL:        # R295: the line's subject in the new shot
                with_subject = shot(group + [hold_subject], level=glevel, floor=gfloor, align=e.get("align"))
                if with_subject and with_subject != FULL and with_subject["s"] >= min(glevel, nxt["s"]) - 0.01:
                    nxt, group = with_subject, group + [hold_subject]
            if e.get("whole") and lvl(e) > base + 1e-6 and nxt and nxt != FULL:
                # R295, Fable's review: a dialog framed at its step's closer zoom keeps the click that opened it in
                # view through the click's ring (Athena p2.10's and p2.36's plus signs, 37 px into title-safe's
                # margin at 1.766x), at a lower zoom down to rest where both don't fit
                opener = [b for b, u, st_ in held if st_ == e.get("step") and u is not None and u >= t - z["pan_s"]]
                if opener:
                    both = shot(group + opener, level=glevel, floor=gfloor, align=e.get("align"))
                    if both and both != FULL and both["s"] >= base - 1e-6:
                        nxt, group = both, group + opener
            if nxt == FULL:                                              # a dialog too big to zoom on: zoom out, and
                close(max(t - z["ramp_s"], keys[-1]["t"]), cut_by=t)     # stay out until it closes (R123)
                full_until = max(full_until, e.get("t_end", t))
                cur_whole = False
                needs.append({"t0": t, "t1": full_until})
                notes.append(f"{e['step']}: full frame until {full_until:.1f}s, the whole of what it opened (R123)")
                continue
            if nxt and (safe or e.get("whole")) and nxt == cur:          # framed so already: no keyframes
                boxes, cur_whole, cur_want = group, True, want_e
                held, end_hold = hold(members) + held, False
                whole_until = e.get("t_end", whole_until) if e.get("whole") else whole_until
                continue
            if nxt:
                if was_own:                                              # the move back starts as the dialog
                    t_pan = max(keys[-1]["t"], own_until)                # closes, never before (round 2: Athena's
                elif leaving_whole and whole_until > t - z["pan_s"] and not e.get("read"):   # p2.06 left 0.1 s early); off a whole
                    t_pan = max(keys[-1]["t"], whole_until)              # dialog too
                else:
                    t_pan = None
                dur, t_to, latest = z["pan_s"], t, math.inf              # R336: past 2x a pan's picture slides fast
                far = too_far(cur, nxt, rest345, W, H)                      # R345: too far for any pan
                if far:
                    dur = 2 * z["pan_s"] + FAR_HOLD_S
                elif (t_pan is None and (e.get("read") or any(st_ in read_steps for _, _, st_ in held))
                      and min(cur["s"], nxt["s"]) > base + REST_EPS):    # R345: from or to rest, its normal length
                    while too_fast(cur, nxt, dur) and dur < PAN_SLOW_MAX_S:
                        dur += 0.1
                elif t_pan is not None and off_dialog_k6(z):              # F5 (2026-11-15, K6): the move off a
                    while too_fast(cur, nxt, dur) and dur < PAN_SLOW_MAX_S:   # dialog or whole as it closes, slowed
                        dur = round(dur + 0.1, 4)                        # as the others are; t1 below keeps
                        # pan_s where the slowed move wouldn't arrive by what's next (01-B r6: Select Top N's menu
                        # held through the click on Show Parameter, then 2,437 px to the slider in 0.5 s)
                if dur > z["pan_s"]:
                    coming = [(k2, t2, e2) for k2, t2, e2 in events[i + 1:] if k2 == "full" or not e2.get("test")]
                    latest = min([t2 for _, t2, _ in coming[:1]]         # in view by the next beat, by what it's for
                                 + [t2 - z["pan_s"] for k2, t2, e2 in coming     # (its mark's drawing, its click), with
                                    if k2 == "full" or not fits(nxt, e2["box"])][:1]   # time for the move after
                                 + [e.get("arrive_by") or math.inf])
                if far and t_pan is not None:                            # F4 (2026-11-15; R345 with R301): off a
                    ring_end = closing_ring(t_pan)                       # dialog a click closes, the way out and
                    if ring_end is not None and ring_end + dur <= latest:   # back starts as the click's circle
                        if ring_end + dur > t + 1e-6:                    # goes, where that still arrives by what's
                            notes.append(f"{e['step']}: out and back after the click's circle (R345, R301): in "
                                         f"{ring_end + dur - t:.2f}s after its beat")   # next (the room test is the
                        t_pan = ring_end                                 # move's own below: Fable, finding 1). From
                        # the click itself wait_for_rings pushed the first leg past the circle and the hold at rest
                        # shrank until a later fold made the move one 0.5 s whip pan (02-D 02:21.6, 02-C 01:55.9).
                        # Waiting, it can arrive up to a circle's length after a beat with no arrive_by (a line's
                        # subject, a must-read beat): listed (Fable, finding 5)
                    elif ring_end is not None and t_pan + dur <= latest:   # no room to wait (Fable, finding 4): as
                        notes.append(f"{e['step']}: out and back from {t_pan:.2f}s under a click's circle (to "
                                     f"{ring_end:.2f}s), no room to wait for it: the circle shortens the hold at "
                                     f"rest (R345, R301)")               # before F4, listed
                if t_pan is None and dur > z["pan_s"]:                   # a longer move starts once another step's
                    up = [u for b_, u, st_ in held if u is not None and t - dur < u <= t + dur   # mark, going now,
                          and st_ != e.get("step") and not fits(nxt, b_)]    # has gone (R123)
                    t_to = max(t, min(max(up) + dur, latest)) if up else t
                    if far:                                              # R345: arrives later, if what's next lets it,
                        t_to = max(t_to, min(keys[-1]["t"] + dur, latest))   # rather than lose the hold at rest
                t0 = t_pan if t_pan is not None else max(keys[-1]["t"], t_to - dur)
                if far and t_pan is None and leaving_whole and t0 < whole_until <= t:   # (R125: a dialog still open
                    t0 = whole_until                                     # isn't left at rest for a read beat: Fable)
                # (off a dialog as it closes, by rest only where that still arrives by what the beat is for: Fable)
                t1 = t_to if t_pan is None else t_pan + (dur if t_pan + dur <= latest else z["pan_s"])
                if t_pan is not None and not far and dur > z["pan_s"] and t_pan + dur > latest:   # F5: the room
                    t1 = t_pan + max(z["pan_s"], round(latest - t_pan, 4))     # there is, pan_s at least; said
                    if latest > t_pan + 1e-6:                            # (a beat before the close: pan_s, as before)
                        notes.append(f"{e['step']}: the move off the dialog at {t_pan:.2f}s needs {dur:.1f}s for K6 "
                                     f"but what's next comes at {latest:.2f}s: {t1 - t_pan:.2f}s (K6, listed)")
                if t_pan is not None and not far and t1 - t_pan > z["pan_s"] + 1e-6 and t1 > t + 1e-6:   # F5: as
                    notes.append(f"{e['step']}: the move off the dialog, slowed for K6, arrives {t1 - t:.2f}s after "
                                 f"its beat at {t:.2f}s (listed)")      # F4's out and back off a dialog, by the next
                gone_by_rest = far and by_rest(t0, t1, nxt, group)
                if not gone_by_rest:
                    add(t0, cur)
                    add(t1, nxt)
                notes.append(f"{e['step']}: {'out and back' if gone_by_rest else 'pan'} to {nxt['s']}x at "
                             f"({nxt['x']:.0f}, {nxt['y']:.0f}) by "
                             f"{keys[-1]['t']:.1f}s" + (" (the whole of what it opened, R123)" if e.get("whole") else "")
                             + (" (back from the dialog's own size as it closes, R125)" if was_own else "")
                             + (f" (at {kept}x, not rest: the camera comes back in within {HOLD_BACK_S:.0f}s, R281)"
                                if kept else "")
                             + (" (too far to pan, but no room to go out and back: R345)"
                                if far and not gone_by_rest else ""))
                cur, boxes, cur_level, cur_whole = nxt, group, glevel, bool(e.get("whole"))
                cur_want, held, end_hold = want_e, hold(members), False
                whole_until = e.get("t_end", t) if e.get("whole") else 0.0
            elif e.get("about") and (p := cur if fits(cur, part := part_in_view(e["box"], cur)) else
                                     shot([part], level=cur["s"], floor=z["min_level"])):
                # R125, R197, R295: what a line is about, too big for any zoom above the floor, is panned to at the
                # zoom (its part nearest the view), not zoomed out to full frame where its text is too small to read
                # (Athena's round 3 at 00:08:49: the preview's rows, 1662 px wide, at full frame for 7 s, the type
                # labels the line names at 8 to 11 px, and the browser's bars with the connection id in view); a long
                # pan takes longer, no faster than PAN_MAX_PX_S (K6)
                if p != cur and not (too_far(cur, p, rest345, W, H)         # R345
                                     and by_rest(max(keys[-1]["t"], t - 2 * z["pan_s"] - FAR_HOLD_S), t, p, [part])):
                    dur = z["pan_s"]
                    while too_fast(cur, p, dur) and dur < PAN_SLOW_MAX_S:
                        dur += 0.1
                    add(max(keys[-1]["t"], t - dur), cur)
                    add(t, p)
                notes.append(f"{e['step']}: what its line is about is too big for any zoom from {z['min_level']}x, so "
                             f"the camera keeps {cur['s']}x" + (f" and pans to ({p['x']:.0f}, {p['y']:.0f}) by {t:.1f}s"
                                                                if p != cur else "")
                             + f", its part {tuple(round(v) for v in part)} in view (R125, R295)")
                cur, boxes, cur_whole = p, [part], False
                held, end_hold = [(part, e.get("until"), e.get("step"))], False
            elif (rest_z and not e.get("whole") and not e.get("wide_ok")
                  and (p := shot([part := part_in_view(e["box"], dict(cur, s=rest_z) if not (ca := click_of(e))
                                                       else {"s": rest_z, "x": ca[0], "y": ca[1]})],
                                 level=rest_z, floor=rest_z))):
                if p != cur and not (too_far(cur, p, rest345, W, H)         # R345
                                     and by_rest(max(keys[-1]["t"], t - 2 * z["pan_s"] - FAR_HOLD_S), t, p, [part])):
                    dur = z["pan_s"]
                    while too_fast(cur, p, dur) and dur < PAN_SLOW_MAX_S:
                        dur += 0.1
                    add(max(keys[-1]["t"], t - dur), cur)
                    add(t, p)
                notes.append(f"{e['step']}: its box is too big for the rest zoom {rest_z}x, so the camera frames its "
                             f"part {tuple(round(v) for v in part)} "
                             + (f"round its click ({ca[0]:.0f}, {ca[1]:.0f})" if ca else "nearest the view")
                             + f" at {p['s']}x by {t:.1f}s (R565)")
                cur, boxes, cur_whole, cur_level = p, [part], False, base
                held, end_hold = [(part, e.get("until"), e.get("step"))], False
            else:
                close(t - z["ramp_s"])
                cur_whole = False
            continue
        group, glevel, gfloor, members = ahead(i, e)
        nxt = shot(group, level=glevel, floor=gfloor, align=e.get("align"))
        if not nxt and rest_z and not e.get("whole") and not e.get("wide_ok"):   # R565 (loop build 5c): its part,
            b_ = e["box"]                                                        # its middle, at the rest (5e:
            ca = click_of(e)                                                     # its click point, finding 7)
            part = part_in_view(b_, {"s": rest_z, "x": ca[0], "y": ca[1]} if ca else
                                {"s": rest_z, "x": (b_[0] + b_[2]) / 2, "y": (b_[1] + b_[3]) / 2})
            nxt = shot([part], level=rest_z, floor=rest_z)
            if nxt:
                group, glevel, gfloor, members = [part], rest_z, rest_z, [dict(e, box=part)]
                notes.append(f"{e['step']}: its box is too big for the rest zoom {rest_z}x, so the camera frames its "
                             + (f"part round its click ({ca[0]:.0f}, {ca[1]:.0f})" if ca else "middle")
                             + f" {tuple(round(v) for v in part)} at {nxt['s']}x (R565)")
        if not nxt:
            continue
        cur_whole = bool(e.get("whole"))
        if nxt == FULL:                                                  # a whole dialog seen in the full view: no zoom
            full_until = max(full_until, e.get("t_end", t))              # until it closes
            cur_whole = False
            needs.append({"t0": t, "t1": full_until})
            notes.append(f"{e['step']}: full frame until {full_until:.1f}s, the whole of what it opened (R123)")
            continue
        in0 = max(full_until, keys[-1]["t"], t - (z["ramp_s"] if e.get("whole") else z["max_early_s"]))
        shot_start = len(keys)
        add(in0, FULL)
        add(in0 + z["ramp_s"], nxt)
        notes.append(f"{e['step']}: zoom in to {nxt['s']}x at ({nxt['x']:.0f}, {nxt['y']:.0f}) from {in0:.1f}s"
                     + (f" ({in0 + z['ramp_s'] - t:.1f}s after it was needed)" if in0 + z["ramp_s"] > t + 0.05 else ""))
        cur, boxes, cur_level = nxt, group, glevel
        cur_want, held, end_hold = lvl(e), hold(members), False
        whole_until = e.get("t_end", t) if e.get("whole") else 0.0
    if cur is not None and T - keys[shot_start]["t"] < z["min_dwell_s"]:
        del keys[shot_start:]
    keys = hold_through(keys, beats, list(fulls) + needs + owns, z, fits, notes, W=W, H=H)   # R281
    keys = no_bounce(keys, list(fulls) + needs, z, notes, W, H, beats=beats, fits=fits)   # (needs: the wholes framed
    # full here, Fable 2b #5; beats and fits: R509's longer limit keeps a wider view a beat needs)
    keys = no_blip(keys, beats, z, fits, notes, W, H)        # R509
    keys = no_bounce(keys, list(fulls) + needs, z, notes, W, H, beats=beats, fits=fits)   # what no_blip left (C3)
    keys = no_nudges(keys, beats, fits, W, H, notes)        # R302
    for t, text in whiplash(keys, W, H):                     # R509's report: kept, for the step data to fix
        notes.append(f"whiplash kept at {t:.1f}s: {text} (R509)")
    return (keys if len(keys) > 1 else []), notes


HOLD_BACK_S = 10.0                  # R281: out to a wider view and back in within this long, beats in view, is churn
# (from the start of the move out to the end of the move back; Athena's and S3's round 3 and Redshift's round 1 had
# them at 3.4 to 8.8 s; the shortest one left, 10.5 s, is a dialog framed whole at 1.35x between two 2x shots)
PAN_MAX_PX_S = 1450.0               # K6, R295: the fastest a pan R281 adds may slide the picture (output px a second;
# the planner's own fastest in the three Section B videos: 1448, Redshift at 415.5 s)
PAN_SLOW_MAX_S = 2.0                # K6: the longest a slowed move takes
FAR_HOLD_S = 1.0                   # R345: the rest view on a move too far to pan (the shortest K1 doesn't call churn;
# with pan_s's two legs 2 s, what the slowed pan it replaces took)
REST_EPS = 1e-3                     # a stored zoom this close to rest is rest


def _switch(env, key, z, default=False):
    """F5 (Fable's review #2): an opt-in switch, its environment variable first ("1" on, anything else off), else the
    video's edit_settings zoom block (z, which plan_shots and check_camera both hold), else the default."""
    import os
    v = os.environ.get(env)
    if v is not None:
        return v == "1"
    return bool((z or {}).get(key, default))


def rest_near(z=None):
    """F5 (2026-11-15): R345's way out to rest and back in (plan_shots' by_rest) goes straight to the shot it closes in
    on, and holds it, where that shot is within NUDGE_MAX_ZOOM (3%) of the rest zoom: it is the rest view in all but a
    nudge (01-A 03:06.8: out to 1.40x, held 1.0 s, then a 0.5 s creep to 1.43x; R302's fold missed it, the left edge
    41 px on screen against its 40). Off unless AIDV_F5_REST_NEAR=1 or the video's zoom settings say "rest_near": true
    (01-A only; a default needs every video's out-and-backs looked at again)."""
    return _switch("AIDV_F5_REST_NEAR", "rest_near", z)


def near_rest(a, c, rest, z=None):
    """F5, with rest_near(z): the move from key a to key c goes out to a shot within NUDGE_MAX_ZOOM of the rest, which
    R345 allows as a move to the rest view: by_rest goes straight there, and check_camera doesn't list it as a pan too
    far (01-A 03:05.3: 2.2x on the Data pane straight out to the slider's 1.43x). Only a move whose destination is the
    wider end (Fable's review #3: not the pan by_rest leaves where it has no room in from such a shot)."""
    return rest_near(z) and c["s"] <= a["s"] + 1e-9 and c["s"] <= rest * (1 + NUDGE_MAX_ZOOM) + 1e-9


def off_dialog_k6(z=None):
    """F5 (2026-11-15): the move off a dialog or whole as it closes is slowed to K6's PAN_MAX_PX_S, as plan_shots' other
    moves are, where it still arrives by what's next (before, always pan_s: a whip pan across the sheet). Off unless
    AIDV_F5_OFF_DIALOG_K6=1 (F5 23:40: on by default it also re-timed 02-B's four other moves off dialogs, up to 0.4 s
    after their beats, and drew p2.01b's mark on a moving view: in spans its review had passed. Set only for 01-B,
    whose slider whip it fixes; a default needs a check that the slowed move ends before the next mark is drawn). Or the
    video's zoom settings: "off_dialog_k6": true (01-B)."""
    return _switch("AIDV_F5_OFF_DIALOG_K6", "off_dialog_k6", z)


def far_rest_of(z):
    """R345's rest zoom, for too_far and the hold on the way (V01A, 2026-11-15): edit_settings zoom.far_rest where a
    video sets it (01-A: 1.4, R565's rest), else the level, as before. Since R357 put the level at 2.2x, the level as
    R345's rest finds no pan between two 2.2x shots too far, however far it slides (01-A r1: seven pans across the
    sheet at about 4,600 px a second, the blind review's stop)."""
    return z.get("far_rest") or z["level"]


def too_far(a, c, rest, W=1920, H=1080):
    """R345: the move from keyframe a to c is between two shots closer than the rest zoom, and its picture would slide
    further than K6's fastest for a second (1,450 px on screen, about 500 recording px at 2.9x). Not where the wider
    view holds the closer shot's centre: that opens up rather than slides (an ease-out, R43: 2.9x to 1.389x, Fable's
    review); no pan at one zoom can do so past 1,101 px, half the frame's diagonal."""
    wide, close = sorted((a, c), key=lambda k: k["s"])
    return (wide["s"] > rest + REST_EPS
            and math.hypot(a["x"] - c["x"], a["y"] - c["y"]) * close["s"] > PAN_MAX_PX_S + 1e-6
            and not (abs(close["x"] - wide["x"]) <= W / (2 * wide["s"]) and abs(close["y"] - wide["y"]) <= H / (2 * wide["s"])))


def hold_through(keys, beats, needs, z, fits, notes, eps=0.05, W=1920, H=1080):
    """R281 (round 2b, David: "there is no reason to zoom out between clicks"; K1, R43): a move out to a wider view
    and back in to a closer one, HOLD_BACK_S or less from the start of the move out to the end of the move back,
    becomes a hold at the closer view and one move (a pan where the two zooms match) to the shot after, wherever every
    beat between sits in title-safe in one of them: those before the move in the shot before, those from its end on in
    the shot after (the move ends as the first beat the shot before doesn't hold comes). A wider view that a beat
    needs (it fits neither), or that a full frame or a dialog framed at its own size needs (`needs`), stays, as does a
    move too far to pan (R345). fits(c, box): plan_shots' title-safe test. Athena's round 3: 2x out to 1.35x for 5 s between two renames, the tab
    in both 2x views (00:13:35); 1.70x out to 1.35x and in to 1.6x within 3.4 s at the preview (00:04:08)."""
    out, i = list(keys), 1
    bts = sorted(beats, key=lambda b: b["t"])
    while i + 1 < len(out):
        a, b = out[i - 1], out[i]
        if not b["s"] < a["s"] - eps:                                    # a move out ends at out[i]
            i += 1
            continue
        j = i                                                            # the wider stretch: pans at its zoom (a
        while j + 1 < len(out) and abs(out[j + 1]["s"] - out[i]["s"]) <= eps:   # step down further is a stretch of
            j += 1                                                       # its own: 1.6x, 1.35x, 2x within 2x, 1.6x)
        if j + 1 >= len(out):
            break
        c, wide = out[j + 1], max(k["s"] for k in out[i:j + 1])
        if (not (c["s"] > wide + eps and c["t"] - a["t"] <= HOLD_BACK_S) or too_far(a, c, far_rest_of(z), W, H)
                or any(f["t0"] - z["ramp_s"] < c["t"] and a["t"] < f["t1"] for f in needs)):
            i = j + 1
            continue
        between = [bt for bt in bts if a["t"] < bt["t"] <= c["t"] + 1e-6]
        t_f = next((bt["t"] for bt in between if not fits(a, bt["box"])), None)
        arrive = c["t"] if t_f is None else min(c["t"], t_f)
        dur = z["pan_s"]                                                 # a move as the planner's pans take, longer
        while math.hypot(a["x"] - c["x"], a["y"] - c["y"]) * max(a["s"], c["s"]) > PAN_MAX_PX_S * dur + 1e-6 \
                and dur < PAN_SLOW_MAX_S:                                # where it would slide faster (K6)
            dur += 0.1
        start = arrive - dur
        # R295 (Fable's review): a box still counting once the move starts (a mark up to its fade, an about to its
        # line's end: `until`) must sit in the shot after too, as must every beat from the move's start on
        still = [bt for bt in bts if bt["t"] < arrive and bt.get("until") is not None
                 and bt["until"] > max(start, a["t"]) + 1e-6]
        if start < a["t"] - 0.05 or any(not fits(c, bt["box"]) for bt in
                                         [bt for bt in between if bt["t"] >= start - 1e-6] + still):
            i = j + 1                                                    # a beat between needs the wider view
            continue
        start = max(start, a["t"])                                       # (keys are stored to 4 places)
        notes.append(f"no zoom out to {wide}x and back from {a['t']:.1f}s: {a['s']}x held, then "
                     + ("a pan" if abs(a["s"] - c["s"]) < 1e-3 else "one move") + f" to {c['s']}x by {arrive:.1f}s,"
                     f" {len(between)} beat{'s' * (len(between) != 1)} between in view (R281)")
        out[i:j + 1] = ([dict(a, t=round(start, 4))] if start > a["t"] + 1e-6 else []) + \
                       ([dict(c, t=round(arrive, 4))] if arrive < c["t"] - 1e-6 else [])
    return out


BOUNCE_HOLD_S = 1.0                 # K1: a wider view held under this long between two closer shots is churn
WHIPLASH_HOLD_S = 4.0               # R509 (David, Tableau round 3): one held under this long between two closer
# shots that share part of their view is a whiplash too, unless a beat counting then needs it (K5's whole result)
BLIP_HOLD_S = 1.5                   # R509: a closer shot held under this long between two wider views is dropped
HANDOVER_GRACE_S = 0.25             # R509: a dropped blip's one move may reach the view after this late past the
# first beat that needs it (Dashboard round 3's 01:14: 0.2 s)


def views_overlap(a, c, W=1920, H=1080):
    """R509: the source-frame views of keyframes a and c share some area."""
    va, vc = view_of(a, W, H), view_of(c, W, H)
    return min(va[2], vc[2]) > max(va[0], vc[0]) and min(va[3], vc[3]) > max(va[1], vc[1])


def fold_dur(a, c, base):
    """R509 (Fable's review C1): a folded move's length: base, slowed (by 0.1 s) while the picture would slide faster
    than PAN_MAX_PX_S, to PAN_SLOW_MAX_S at most, as hold_through's moves (K6); None where even that is too fast."""
    dist = math.hypot(a["x"] - c["x"], a["y"] - c["y"]) * max(a["s"], c["s"])
    dur = base
    while dist > PAN_MAX_PX_S * dur + 1e-6 and dur < PAN_SLOW_MAX_S - 1e-9:
        dur = round(dur + 0.1, 4)
    return dur if dist <= PAN_MAX_PX_S * dur + 1e-6 else None


def _counting(beats, t0, t1):
    """The beats counting between edit times t0 and t1: named then, or still held then (`until`)."""
    return [bt for bt in beats or [] if bt["t"] <= t1 + 1e-6 and max(bt["t"], bt.get("until") or bt["t"]) >= t0 - 1e-6]


def no_bounce(keys, fulls, z, notes, W=1920, H=1080, beats=None, fits=None):
    """K1 (zoom changes are rare and have a reason; round 2's Athena: 1.8x out to 1.35x and back within a second at
    the flight_date click, and 1.35x out to full frame and back at the iata filter): a ramp to a wider view held under
    BOUNCE_HOLD_S, then a ramp back in, becomes one pan from the shot before to the shot after. A full frame that
    something needs then (a page load, a drag, an overview line) stays, as does a move too far to pan (R345).
    R509 (with beats and fits, plan_shots' title-safe test): a wider view held under WHIPLASH_HOLD_S between two
    closer shots that share part of their view goes the same way, unless a beat counting while it is up fits in
    neither closer shot (it needs the wider view: K5's whole result, R123), which stays; the zooms of the shots kept
    are the planner's, so the phone floor (K7, K11) still holds."""
    out, i = list(keys), 1
    while i + 2 < len(out):
        a, b, b2, c = out[i - 1], out[i], out[i + 1], out[i + 2]
        same = (b["s"], b["x"], b["y"]) == (b2["s"], b2["x"], b2["y"])
        needed = any(f["t0"] - z["ramp_s"] <= b2["t"] and b["t"] - z["ramp_s"] <= f["t1"] for f in fulls)   # (its
        # ramp out included: a page load's full frame reached as the page lands, Athena p3.01, K2, stays)
        held = b2["t"] - b["t"]
        wider = same and b["s"] < min(a["s"], c["s"]) - 0.05 and not needed and not too_far(a, c, far_rest_of(z), W, H)
        if wider and held < BOUNCE_HOLD_S:
            notes.append(f"no bounce out to {b['s']}x at {b['t']:.1f}s: one pan from {a['s']}x to {c['s']}x (K1)")
            del out[i:i + 2]
            continue
        if (wider and held < WHIPLASH_HOLD_S and beats is not None and fits is not None
                and views_overlap(a, c, W, H)):              # R509: a decisive move, never a slow drift (K6): the
            inside = _counting(beats, b["t"] - z["ramp_s"], c["t"])    # view before held, then a move of its
            dur = fold_dur(a, c, z["pan_s"])                 # length (slowed to K6's fastest slide, Fable C1);
            if dur is not None and c["t"] - dur >= a["t"] - 1e-6 and all(fits(a, bt["box"]) for bt in inside):
                hold_to = round(c["t"] - dur, 4)             # or the view after reached early (the beats to the
                out[i:i + 2] = [dict(a, t=hold_to)] if hold_to > a["t"] + 1e-3 else []   # move back's end, C2)
                how = f"{a['s']}x held, then one move to {c['s']}x"
            elif (dur is not None and a["t"] + dur < c["t"] - 1e-3
                  and all(fits(c, bt["box"]) for bt in inside)):
                arrive = round(max(b["t"], a["t"] + dur), 4)   # at K6's speed, a moment later if need be
                out[i:i + 2] = [dict(c, t=arrive)] if arrive < c["t"] - 1e-3 else []
                how = f"to {c['s']}x early"
            else:
                i += 1
                continue
            notes.append(f"no bounce out to {b['s']}x at {b['t']:.1f}s ({held:.1f}s): {how} (K1, R509)")
            continue
        i += 1
    return out


def no_blip(keys, beats, z, fits, notes, W=1920, H=1080):
    """R509 (David, Tableau round 3: "We don't want to whip lash our viewers"; the 1.5 s, "Sure"): a ramp in to a
    closer shot held under BLIP_HOLD_S, then straight back out to a wider view, is dropped: a shot that short can't be
    read on a phone either. The view before holds until the move to the view after, made at its normal length, where
    every beat counting in the dropped shot sits title-safe in the view before; else the camera goes to the view after
    early, where they sit in that; else it stays. A shot holding a `read` beat (R336: text the viewer must read)
    stays, as does a move too far to pan (R345). Map round 3's 01:40.8 (1.72x in to 2.2x for 1.0 s, out to full) and
    Dashboard's 01:14.4 (1.54x in to 2.2x for 0.7 s, out to 1.65x)."""
    out, i = list(keys), 1
    while i + 2 < len(out):
        a, b, b2, c = out[i - 1], out[i], out[i + 1], out[i + 2]
        same = (b["s"], b["x"], b["y"]) == (b2["s"], b2["x"], b2["y"])
        if not (same and b2["t"] - b["t"] < BLIP_HOLD_S and b["s"] > max(a["s"], c["s"]) + 0.05):
            i += 1
            continue
        inside = _counting(beats, b["t"] - z["ramp_s"], c["t"])    # to the move back's end (Fable C2)
        base = z["ramp_s"] if abs(c["s"] / a["s"] - 1) >= NUDGE_MAX_ZOOM else z["pan_s"]
        dur = fold_dur(a, c, base)                           # slowed to K6's fastest slide, or refused (C1)
        if dur is None or any(bt.get("read") for bt in inside) or too_far(a, c, far_rest_of(z), W, H):
            i += 1
            continue
        if c["t"] - dur >= a["t"] - 1e-6 and all(fits(a, bt["box"]) for bt in inside):
            hold_to = round(c["t"] - dur, 4)
            out[i:i + 2] = [dict(a, t=hold_to)] if hold_to > a["t"] + 1e-3 else []
            how = f"{a['s']}x held, then one move to {c['s']}x"
        elif a["t"] + dur < c["t"] - 1e-3 and all(fits(c, bt["box"]) for bt in inside):
            arrive = round(max(b["t"], a["t"] + dur), 4)    # at K6's speed, a moment later if need be
            out[i:i + 2] = [dict(c, t=arrive)] if arrive < c["t"] - 1e-3 else []
            how = f"to {c['s']}x early"
        elif (z.get("fold_s") and c["t"] - b["t"] <= z["fold_s"] + 1e-6   # loop build 5e (Fable on 5c, finding 8)
              and any(bt.get("whole") and b2["t"] - 1e-3 <= bt["t"] <= c["t"] + 1e-3 for bt in beats)
              and (start := fold_whole(a, c, inside, dur, fits)) is not None):
            out[i:i + 2] = ([dict(a, t=round(start, 4))] if start > a["t"] + 1e-3 else []) + (
                [dict(c, t=round(start + dur, 4))] if start + dur < c["t"] - 1e-3 else [])
            how = (f"folded into the whole's {c['s']}x shot {c['t'] - b['t']:.1f}s after it: {a['s']}x held to "
                   f"{start:.1f}s, then one move (loop build 5e)")
        elif all(fits(a, bt["box"]) or fits(c, bt["box"]) for bt in inside):   # a hand-over (Dashboard's 01:14):
            done_a = max([max(bt["t"], bt.get("until") or bt["t"]) for bt in inside if not fits(c, bt["box"])],
                         default=a["t"])                     # what needs the view before is over by the move's
            need_c = min([bt["t"] for bt in inside if not fits(a, bt["box"])], default=c["t"])   # start, and the
            start = max(a["t"], done_a)                      # view after is reached by what needs it (a grace: the
            if start + dur > min(need_c + HANDOVER_GRACE_S, c["t"]) + 1e-6:   # zoom's last frames still show it)
                i += 1
                continue
            out[i:i + 2] = ([dict(a, t=round(start, 4))] if start > a["t"] + 1e-3 else []) + [dict(c, t=round(start + dur, 4))]
            how = f"{a['s']}x held to {start:.1f}s, then one move to {c['s']}x"
        else:
            i += 1
            continue
        notes.append(f"no blip in to {b['s']}x at {b['t']:.1f}s ({b2['t'] - b['t']:.1f}s): {how} (R509)")
    return out


FOLD_S = 1.0                        # loop build 5e (Fable on 5c, finding 8): a closer shot a whole's shot replaces this
#                                     soon after it arrives (arrival to arrival) is folded into the whole's


def fold_whole(a, c, inside, dur, fits):
    """Loop build 5e (finding 8; 06-A 161.9 s: 1.47x in to 2.2x for 0.4 s, then p2.04's narrowed whole at 1.65x): a
    closer shot between view a and a whole's view c, dropped where every beat counting in it is met by a or c by its
    own box (`own_box`: a beat the planner joined to a whole's box keeps its own) and its zoom (`min_s`, K7's floor
    for a name or small text). The view before holds until what needs it is over, and the one move arrives by what
    needs the view after (HANDOVER_GRACE_S late at most, and never after c). Returns the move's start, or None (a beat
    needs the closer shot: K7 wins, R509)."""
    own = lambda bt: bt.get("own_box") or bt["box"]
    ok = lambda k, bt: fits(k, own(bt)) and k["s"] >= (bt.get("min_s") or 0) - 0.02
    if not all(ok(a, bt) or ok(c, bt) for bt in inside):
        return None
    done_a = max([max(bt["t"], bt.get("until") or bt["t"]) for bt in inside if not ok(c, bt)], default=a["t"])
    need_c = min([bt["t"] for bt in inside if not ok(a, bt)], default=c["t"])
    start = max(a["t"], done_a, min(need_c, c["t"]) - dur)
    return start if start + dur <= min(need_c + HANDOVER_GRACE_S, c["t"]) + 1e-6 else None


def whiplash(keys, W=1920, H=1080):
    """R509's report: each zoom out and back in (a wider view held under WHIPLASH_HOLD_S between two closer shots that
    share part of their view) and each zoom in held under BLIP_HOLD_S between two wider views that the passes kept,
    as (t, text). The step data is where they are fixed (a longer line for the whole result, the next action started
    in the wider view where its target reaches the phone floor there, `zoom.max`)."""
    holds = []
    for j, k in enumerate(keys[:-1]):
        if _same(k, keys[j + 1]) and keys[j + 1]["t"] - k["t"] > 0.05:
            holds.append((k, keys[j + 1]))
    out = []
    for (a0, a1), (b0, b1), (c0, c1) in zip(holds, holds[1:], holds[2:]):
        held = b1["t"] - b0["t"]
        if b0["s"] < min(a1["s"], c0["s"]) - 0.05 and held < WHIPLASH_HOLD_S and views_overlap(a1, c0, W, H):
            out.append((a1["t"], f"out to {b0['s']}x for {held:.1f}s and back in to {c0['s']}x near the shot before "
                                 f"({a1['s']}x)"))
        if b0["s"] > max(a1["s"], c0["s"]) + 0.05 and held < BLIP_HOLD_S:
            out.append((b0["t"], f"in to {b0['s']}x for {held:.1f}s, then out to {c0['s']}x"))
    return out


RING_HOLD_AFTER_S = 0.25            # R651 (David, 2026-12-03, 16 at 2:56.9: "pause a little bit"; job L5, K4's
#                                     proposal 1): a move off a click starts no earlier than its ring's end plus this
#                                     (checks_r643.HOLD_AFTER_RING_S, the check that lists it)


def r651_on():
    """R651 in the camera (job L5): on unless AIDV_R651_CAMERA=0."""
    import os
    return os.environ.get("AIDV_R651_CAMERA", "1") != "0"


def k10_on():
    """K10's planner part (job Q1, 2026-12-05; R586): on unless AIDV_K10_CAMERA=0 (the camera as before)."""
    import os
    return os.environ.get("AIDV_K10_CAMERA", "1") != "0"


K10_ON_CLICK_LEAD_S = 0.1           # a box on the click target drawn no later than this after the click is the
#                                     click's own (checks_r667.ON_CLICK_LEAD_S, the check that lists a move under it)


def rings_from_box(rings, clicks, layers, targets, notes=None):
    """K10 (R586; job Q1): the camera holds from the click target's mark's draw until the ring's full time after the
    click. Each click's ring, as the camera's passes take it (wait_for_rings, the guards of no_stutter, no_blips and
    one_move), starts at the draw of the click's own box (P6's: a drawn rectangle of its step on its click target, or
    marked on_click, drawn no later than just after the click and not faded a second before it, the latest such;
    checks_r667.click_move's own reading) where that comes before the click. A click with no box of its own keeps its
    ring (an arrow or a highlight on the target counts from the click, R586; R499's held box, drawn in an earlier line,
    is the zoom in's to count, R675 (3)). rings: [(t, end, at)] in clicks' order; returns the same shape."""
    from pipeline.edit.checks_r52x import _on_click_target
    out = []
    for (t, end, at), c in zip(rings, clicks):
        own = None
        for ly in layers:
            if (ly.get("step") != c.get("step") or ly.get("style") != "draw" or ly.get("kind") != "rect"
                    or "draw0" not in ly or ly["draw0"] > c["t"] + K10_ON_CLICK_LEAD_S
                    or ly.get("fade1", 1e9) < c["t"] - 1.0 or not _on_click_target(ly, targets)):
                continue
            own = ly if own is None or ly["draw0"] > own["draw0"] else own
        if own is not None and own["draw0"] < t:
            if notes is not None:
                notes.append(f"{c['step']}: the camera holds from its box's draw at {own['draw0']:.2f}s through the "
                             f"click at {t:.2f}s and its ring (K10, R586)")
            t = own["draw0"]
        out.append((t, end, at))
    return out


def ring_hold_s(fps=30.0):
    """What the planner adds to each click's ring (its end, before a cut cuts it short) for the camera's passes
    (wait_for_rings, the guards of no_blips and one_move, plan_shots' closing ring, R565's yield): RING_HOLD_AFTER_S and
    one frame, since wait_for_rings leaves a move that starts within a frame of the ring's end (R301's measure) and
    R651's check counts from the whole ring. 0 with AIDV_R651_CAMERA=0 (the camera as before)."""
    return RING_HOLD_AFTER_S + 1.0 / fps if r651_on() else 0.0


NUDGE_MAX_PX = 40.0                 # R302: a move whose view edges all shift less than this on screen (output px)
NUDGE_MAX_ZOOM = 0.03               # and whose zoom changes by under 3% is a nudge (round 3's Athena: 16 and 28 px,
# Redshift 2c: 13 px; the smallest real move in the three Section B videos: 55 px)
RING_WAIT_MIN_S = 0.3               # R301: the shortest a move squeezed in after a click's circle may take


def view_of(k, W, H):
    """The source-frame box (x0, y0, x1, y1) keyframe k shows, its centre clamped as the renderer does."""
    x, y = clamp_centre(k["s"], k["x"], k["y"], W, H)
    hw, hh = W / (2 * k["s"]), H / (2 * k["s"])
    return x - hw, y - hh, x + hw, y + hh


def _same(a, b):
    return (a["s"], a["x"], a["y"]) == (b["s"], b["x"], b["y"])


def _squash(keys):
    """keys without any key the same as both its neighbours (linear in-betweens make it no change)."""
    return [k for j, k in enumerate(keys) if j in (0, len(keys) - 1)
            or not (_same(keys[j - 1], k) and _same(k, keys[j + 1]))]


def is_nudge(a, b, W, H):
    """R302: the move from keyframe a to b is too small to read as a move (it floats)."""
    va, vb = view_of(a, W, H), view_of(b, W, H)
    shift = max(abs(p - q) for p, q in zip(va, vb)) * max(a["s"], b["s"])
    return 0.5 < shift < NUDGE_MAX_PX and abs(b["s"] / a["s"] - 1) < NUDGE_MAX_ZOOM


def no_nudges(keys, beats, fits, W, H, notes, fps=30.0):
    """R302 (David, Athena round 3, 03:51 to 04:04, and Redshift round 2c, 07:11: "movement should always be decisive
    ... these small floating isolated movements should be removed"): a nudge (is_nudge) is folded into the move before
    it, which then goes straight to the nudge's view, where every beat counting from that move's end to the nudge's
    end sits title-safe in it (fits); else dropped, the view before held on to the next move, where every beat
    counting until then sits title-safe in that; else whichever keeps those beats inside the view at all; else kept
    and noted. A change on a cut is unseen and stays. After a fold the move before is looked at again (it may be a
    nudge itself now); the keys left the same as both neighbours go at the end, so the indices hold meanwhile."""
    out = [dict(k) for k in keys]
    inside = lambda c, box: (lambda v: v[0] - 0.5 <= box[0] and box[2] <= v[2] + 0.5 and v[1] - 0.5 <= box[1]
                             and box[3] <= v[3] + 0.5)(view_of(c, W, H))
    counting = lambda t0, t1: [bt["box"] for bt in beats if bt["t"] <= t1 + 1e-6
                               and max(bt["t"], bt.get("until") or bt["t"]) >= t0 - 1e-6]
    i = 1
    while i < len(out):
        a, b = out[i - 1], out[i]
        if b["t"] - a["t"] < 1 / fps - 1e-6 or not is_nudge(a, b, W, H):
            i += 1
            continue
        h0, h1 = i - 1, i
        while h0 > 0 and _same(out[h0 - 1], a):                          # the hold before: out[h0 .. i-1]
            h0 -= 1
        while h1 + 1 < len(out) and _same(out[h1 + 1], b):               # the hold after: out[i .. h1]
            h1 += 1
        fold, drop = counting(out[h0]["t"], b["t"]), counting(a["t"], out[h1]["t"])
        how = next((h for test in (fits, inside) for h, c, bxs in (("fold", b, fold), ("drop", a, drop))
                    if all(test(c, bx) for bx in bxs)), None)
        if how is None:
            notes.append(f"a nudge from {a['s']}x at {a['t']:.1f}s stays: a beat needs both views (R302)")
            i += 1
            continue
        v = dict(b if how == "fold" else a)
        for k in (out[h0:i] if how == "fold" else out[i:h1 + 1]):
            k.update(s=v["s"], x=v["x"], y=v["y"])
        notes.append(f"no nudge at {a['t']:.1f}s ({a['s']}x to {b['s']}x): "
                     + (f"the view from {out[h0]['t']:.1f}s is the one after it" if how == "fold"
                        else f"the view before it held to {out[h1]['t']:.1f}s") + " (R302)")
        i = max(1, h0)
    return _squash(out)


def wait_for_rings(keys, rings, draws, W, H, notes, fps=30.0):
    """R301 (David, Athena round 3, 02:50, and Redshift round 2c, 03:16 and 08:44: the click's circle moving as the
    screen pans "is a little odd"): no camera move while a click's circle shows. The circle is drawn on the recording,
    so it travels with a pan. Each move that would run during one is moved, only in time:
      - later, to start as the circle goes (the camera following what the click opened): after a mark's drawing it
        then runs into, where the view before shows the mark; finished before one drawn on the view after, where
        there is room; squeezed before the next move, RING_WAIT_MIN_S at least; never past a cut that follows it;
      - or, for a move under way at the click, earlier, to end the frame before it: where the view before doesn't
        show the click point (the move brings the click into view), or where it can't wait; only after a hold (the
        move before keeps its length) and where the view after shows the click. Waiting comes first: a pan just
        before a click, the pointer on its target, reads oddly (Redshift round 3, 04:34, the menu's Join).
    A move with neither is left and noted, as is a pushed move a mark is drawn under. rings: [(t, end, (x, y))] edit
    s and the click point in source px, end cut short at a cut; draws: [(t0, t1, box)], the marks' drawings. A move
    overlaps a circle by more than a frame (check_camera's measure)."""
    out = [dict(k) for k in keys]
    f = 1 / fps
    in_view = lambda k, box: (lambda v: v[0] <= box[0] and box[2] <= v[2] and v[1] <= box[1] and box[3] <= v[3])(
        view_of(k, W, H))
    moving = lambda i: out[i]["t"] - out[i - 1]["t"] >= f - 1e-6 and not _same(out[i - 1], out[i])

    def hold_end(i):
        """The last index of the hold that starts at out[i] (i itself where the next key differs)."""
        while i + 1 < len(out) and _same(out[i + 1], out[i]):
            i += 1
        return i

    for t, end, at in sorted(rings):
        pt, left = (at[0], at[1], at[0], at[1]), set()
        while True:
            i = next((i for i in range(1, len(out)) if moving(i) and out[i - 1]["t"] < end - f
                      and out[i]["t"] > t + f and (out[i - 1]["t"], out[i]["t"]) not in left), None)
            if i is None:
                break
            a, b = out[i - 1], out[i]
            dur = b["t"] - a["t"]
            early = None
            if a["t"] < t and in_view(b, pt) and (i < 2 or (_same(out[i - 2], a)
                                                           and t - f - dur >= out[i - 2]["t"] + f)):
                early = (t - f - dur, t - f)
            late, why = None, ""
            if in_view(a, pt):
                s0, h1 = end, hold_end(i)                                # the next move starts where b's hold
                cap = math.inf if h1 == len(out) - 1 else b["t"] if h1 == i else out[h1]["t"] - f   # ends (at b:
                hit = next((d for d in sorted(draws) if d[0] < s0 + dur and d[1] > s0), None)      # or a cut's key)
                if hit and in_view(a, hit[2]):
                    s0, why = max(s0, hit[1]), f" (and the mark drawn until {hit[1]:.1f}s)"
                elif hit and hit[0] - f - s0 >= min(dur, RING_WAIT_MIN_S) - 1e-6:
                    cap, why = min(cap, hit[0] - f), f" (done before the mark drawn from {hit[0]:.1f}s)"
                elif hit:
                    why = f"; the mark drawn from {hit[0]:.1f}s is drawn as it moves"
                s1 = min(s0 + dur, cap)
                if s1 - s0 >= min(dur, RING_WAIT_MIN_S) - 1e-6:
                    late = (s0, s1)
            if early and late is None:
                s0, s1 = early
                out[i - 1:i + 1] = [dict(a, t=round(s0, 4)), dict(b, t=round(s1, 4)), dict(b)]
                notes.append(f"the move at {a['t']:.1f}s ends before the click at {t:.1f}s (R301)")
            elif late:
                s0, s1 = late
                h1 = hold_end(i)
                keep = [k for k in out[i + 1:h1 + 1] if k["t"] > s1 + 1e-6]     # b's hold, from the move's new end
                out[i - 1:h1 + 1] = ([dict(a), dict(a, t=round(s0, 4)), dict(b, t=round(s1, 4))]
                                     + ([dict(b)] if s1 < b["t"] - 1e-6 else []) + keep)
                notes.append(f"the move at {a['t']:.1f}s waits for the click's circle to go, to {s0:.1f}s{why}"
                             + (f", {s1 - s0:.1f}s long" if s1 - s0 < dur - 1e-3 else "") + " (R301)")
            else:
                left.add((a["t"], b["t"]))
                notes.append(f"the move at {a['t']:.1f}s runs under the click's circle at {t:.1f}s: no room to move "
                             "it (R301)")
                continue
            out = _squash(out)
    return out


def y24_on():
    """Y2's proposal 4 (job Q1): rings_kept after the camera's last pass (AIDV_Y24_RINGS=0: off)."""
    import os
    return os.environ.get("AIDV_Y24_RINGS", "1") != "0"


def under_rings(keys, rings, fps=30.0):
    """[(ring t, move t0, move t1)]: each camera move that runs more than a frame into a click's ring (wait_for_rings'
    own measure: a move from a to b with a before the ring's end and b after its start)."""
    f = 1 / fps
    return [(t, a["t"], b["t"]) for t, end, _ in sorted(rings) for a, b in zip(keys, keys[1:])
            if b["t"] - a["t"] >= f - 1e-6 and not _same(a, b) and a["t"] < end - f and b["t"] > t + f]


def waits_kept(keys, rings, draws, W, H, notes, fps, stops, what):
    """wait_for_rings after the camera's last pass (rings_kept, draws_kept), kept only where it adds no stop of the
    precheck's: stops(keys) counts the precheck's stops a wait could add on keys (the planner's cam_stops: R569's,
    pipeline.edit.r569, and plan.wait_stops_more's R661, R509 and K7), each a stop where the ring's or drawing's
    wait only lists (job Q1: 16's plan-try, a zoom then a pan 0.03 s apart, R569; 22's, a zoom held past the word
    that needed it, K7, and a box left cut, R661). All the rings at once where that adds none (as before); else one
    ring at a time, each kept only where it adds none, a ring left with a note. stops None: all at once, unguarded.
    Returns (keys, the notes wait_for_rings wrote)."""
    again = []
    out = wait_for_rings(keys, rings, draws, W, H, again, fps)
    if stops is None or out == keys:
        return out, again
    base = stops(keys)
    if stops(out) <= base:
        return out, again
    out, again = keys, []
    for r in sorted(rings, key=lambda r: r[0]):
        if not under_rings(out, [r], fps):
            continue
        more = []
        k2 = wait_for_rings(out, [r], draws, W, H, more, fps)
        if k2 == out:
            again += more
        elif stops(k2) <= base:
            out, again = k2, again + more
        else:
            notes.append(f"{what} at {r[0]:.2f}s: moving the camera off it would add a stop the round's precheck "
                         "makes (R569's one move made two, R661's box cut, R509's whiplash or K7's floor at a named "
                         "word), so the move stays (K6, K10; job Q1)")
    return out, again


def rings_kept(keys, rings, draws, W, H, notes, warnings, fps=30.0, stops=None):
    """Y2's proposal 4 (job Q1, 2026-12-05; 22's note 88: "a later camera pass started the move 0.38 s before the
    click"): the ring wait can't be undone by a later pass. After the camera's last pass, a move under a click's ring
    (one the merge, no_snaps, no_blips or one_move made or moved) gets wait_for_rings once more, by its own rules (in
    time only), where that adds no precheck stop (waits_kept; stops: the planner's cam_stops); one still under a ring
    is a plan warning, never only a note ("no room to move it"). rings as wait_for_rings takes them (K10's from the
    box's draw included). Returns the keys."""
    if not under_rings(keys, rings, fps):
        return keys
    out, again = waits_kept(keys, rings, draws, W, H, notes, fps, stops, "the click's ring")
    notes += [n + " (after the camera's last pass, Y2.4)" for n in again]
    for t, a0, a1 in under_rings(out, rings, fps):
        warnings.append(f"the camera moves from {a0:.2f}s to {a1:.2f}s while the click's ring at {t:.2f}s shows, with "
                        "no room to wait (R301, K10; Y2's proposal 4)")
    return out


def k6_draws_on():
    """K6's planner part for a mark's drawing (job Q1): draws_kept (AIDV_K6_DRAWS=0: off)."""
    import os
    return os.environ.get("AIDV_K6_DRAWS", "1") != "0"


def draws_kept(keys, draws, W, H, notes, fps=30.0, stops=None):
    """K6's planner part (R667, job Q1, 2026-12-05: "the camera zooms out before an arrow or box is drawn, never
    while"; checks_r667.draw_moving lists what is left): each camera move running more than a frame into a mark's
    drawing is moved, only in time, by wait_for_rings' own rules, as if the drawing were a click's ring at the mark's
    centre: later, to start as the drawing ends (where the view before shows the mark), else earlier, to end before it
    starts (where the view after shows it and the hold before has room); else left with a note; and never where the
    move would add a precheck stop (waits_kept; stops: the planner's cam_stops). draws: [(draw0, draw1, box in source
    px)], the drawn marks only (a highlight's fade-in is no drawing). Run before rings_kept, so a move pushed past a
    drawing never lands under a click's ring."""
    as_rings = [(d0, d1, ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)) for d0, d1, b in draws if b and d1 > d0]
    if not under_rings(keys, as_rings, fps):
        return keys
    out, again = waits_kept(keys, as_rings, draws, W, H, notes, fps, stops, "a mark's drawing")
    notes += [n.replace("the click's circle", "a mark's drawing").replace("(R301)", "(K6, R667; job Q1)")
              for n in again]
    return out


DROP_HOLD_S = 0.8                   # K15, R524 (loop build 5a): the camera holds this long after a drop lands


def hold_after_drops(keys, drops, draws, W, H, notes, fps=30.0, hold=DROP_HOLD_S):
    """K15 (R524; loop build 5a, behind AIDV_M07_CHECKS, pipeline.edit.m07): a dragged item is seen to land before any
    pan or zoom, and the camera holds `hold` s after the drop. drops: [(step, press t, drop t, drop point in source px
    or None)], as checks_r52x.drops reads them from the plan (the drag's carry ending on the drop, from the step log).
    Each move that starts after the press (or is under way at the drop) and before the drop plus the hold is moved,
    only in time, by wait_for_rings' own rules: later, to start as the hold ends (where the view before shows the drop
    point; after a mark it would run into, where that view shows the mark), else earlier, to end the frame before the
    press (where the view after shows the drop point and the hold before has room); else left and noted. A move under
    way at the press that ends before the drop is left (it got there first; checks_r52x.check_drop_hold passes it
    where the drop point is in its end view). The voice is never moved: the hold delays the camera, never the next
    line, so S14's mid-sentence pause can't grow from it."""
    f = 1 / fps
    out = [dict(k) for k in keys]
    for step, press, drop, at in sorted(drops, key=lambda d: d[1]):
        t = press
        for a, b in zip(out, out[1:]):                    # a move under way at the press, done before the drop
            if a["t"] < press < b["t"] and b["t"] <= drop - f + 1e-6 and not _same(a, b):
                t = b["t"]
        pt = at if at is not None else None
        if pt is None:                                    # no drop point: the view before always "shows" it
            v = view_of(out[0], W, H)
            pt = ((v[0] + v[2]) / 2, (v[1] + v[3]) / 2)
        mine = []
        out = wait_for_rings(out, [(t, drop + hold, pt)], draws, W, H, mine, fps)
        notes += [n.replace("waits for the click's circle to go", f"holds for {step}'s drop to be seen landing")
                   .replace(f"before the click at {t:.1f}s", f"before {step}'s drag (its press at {press:.1f}s)")
                   .replace("runs under the click's circle", f"runs inside {step}'s drop hold")
                   .replace("(R301)", "(K15, R524)") for n in mine]
        from pipeline.edit import zoom as _z
        if _z.b5c_on():
            out = fold_into_next(out, step, t, drop, drop + hold, notes, f)
    return out


RING_PAN_S = 0.5    # fold_into_next: a folded move's length where nothing follows it


def fold_into_next(keys, step, t_ok, drop, end, notes, f=1 / 30.0):
    """Loop build 5c (K15's fallback): a move wait_for_rings left inside a drop's hold ("no room to move it": the
    next move follows straight on) is folded into the next one: the keys from t_ok (the press, or the end of a move
    under way at it) to the hold's end go, the shot at t_ok is held to the end, and the camera then makes its next
    move from there (06-A p1.04: a narrowed whole's 2.21x to 2.35x under way as the pill landed). Nothing to fold:
    keys as given."""
    def moving(a, b):
        return not _same(a, b)
    bad = any(moving(a, b) and ((t_ok - f <= a["t"] < end - 1e-3) or (a["t"] < drop - 1e-6 < b["t"] - f))
              for a, b in zip(keys, keys[1:]))
    if not bad:
        return keys
    before = [k for k in keys if k["t"] <= t_ok + 1e-6]
    after = [k for k in keys if k["t"] >= end - 1e-6]
    if not before:
        return keys
    hold = dict(before[-1], t=round(end, 4))
    at_end = [k for k in after if k["t"] <= end + 1e-3]   # a held move's arrival at the end: it now sets off there
    rest = [k for k in after if k["t"] > end + 1e-3]
    if at_end and not _same(at_end[-1], hold) and (not rest or rest[0]["t"] > end + RING_PAN_S + 1e-3):
        rest = [dict(at_end[-1], t=round(end + RING_PAN_S, 4))] + rest
    elif not at_end and rest and fold_arrive():           # F5: at rest elsewhere at the hold's end: go there now
        last = [k for k in keys if k["t"] <= end + 1e-3]
        was = rest[0]
        if last and _same(last[-1], was) and not _same(was, hold) and rest[0]["t"] > end + RING_PAN_S + 1e-3:
            dur = RING_PAN_S
            while (math.hypot(hold["x"] - was["x"], hold["y"] - was["y"]) * max(hold["s"], was["s"])
                   > PAN_MAX_PX_S * dur + 1e-6 and dur < PAN_SLOW_MAX_S - 1e-6
                   and end + dur + 0.1 < rest[0]["t"] - 1e-3):
                dur = round(dur + 0.1, 4)
            if math.hypot(hold["x"] - was["x"], hold["y"] - was["y"]) * max(hold["s"], was["s"]) > PAN_MAX_PX_S * dur + 1e-6:
                notes.append(f"{step}: after the drop hold no room for K6's speed before {rest[0]['t']:.1f}s: one move "
                             "to it, as before (K6, listed; F5, Fable's review #1)")   # the slowest there is
            else:
                rest = [dict(was, t=round(end + dur, 4))] + rest
                notes.append(f"{step}: after the drop hold the camera moves to the shot it held at {end:.1f}s by "
                             f"{end + dur:.1f}s ({dur:.1f}s), not by {rest[1]['t']:.1f}s (F5: no creep)")
    out = before + [hold] + rest
    notes.append(f"{step}: the camera holds its shot from {t_ok:.1f}s to {end:.1f}s, the drop seen landing; the move "
                 f"that had no room is folded into the next (K15, R524; loop build 5c)")
    return out


def fold_arrive():
    """F5 (2026-11-15): where K15's fold drops the keys inside a drop's hold and the camera was at rest on another shot
    when the hold ends (no key at the end itself), fold_into_next moves there as the hold ends, at K6's PAN_MAX_PX_S
    (pan_s at least, PAN_SLOW_MAX_S at most), and holds it to the next key. Before, nothing marked the arrival, so the
    camera crept linearly from the hold to the next key (02-B 01:07.9: 2.06x to 1.40x over 5.6 s, the years box drawn
    on the moving view). On unless AIDV_F5_FOLD_ARRIVE=0."""
    import os
    return os.environ.get("AIDV_F5_FOLD_ARRIVE", "1") != "0"


def opens_page(step, step_events, prev_path=None):
    """K2 (round 2's Athena 3 and 10): the click loads another page in the same tab, so the camera goes full frame as
    for a navigation. The step says so (`opens_page`, for takes before 2026-10-28), or the run log's page path at the
    step's expect_met differs from the last one logged (prev_path)."""
    if step.get("opens_page"):
        return True
    path = next(((e.get("detail") or {}).get("path") for e in step_events if e["phase"] == "expect_met"), None)
    return path is not None and prev_path is not None and path != prev_path


def is_nav_result(step, step_events):
    """The click leaves the page: a new tab, or the expectation is in another tab than the action's target. A step
    whose action has no target (a wait for Claude, a line over the picture) never is one: its camera stays where
    the work is (S7: the p2.09 marks in the panel at 2x, R72)."""
    act_tab = (step["action"].get("target") or {}).get("tab")
    return (any(e["phase"] == "tab_switch" and not (e.get("detail") or {}).get("closed") for e in step_events)
            or step["expect"]["kind"] == "new_tab"
            or (act_tab is not None and step["expect"].get("tab") not in (None, act_tab)))


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


SNAP_MIN_PX = 30.0               # R558, K17: a camera change inside one frame this big, off a picture cut, is a snap
SNAP_RATIO = 4.0                 # ... and this many times the px a frame of a move beside it going the same way (a
                                 # quick move's own frame-by-frame keys: 05-C r3 93.8-94.4 s runs 50 then 100 px a
                                 # frame, a smooth eased zoom; a move that turns back excuses nothing, loop build 3c)
SNAP_MIN_MOVE_S = 0.5            # a move that replaces a snap lasts at least this long (K15's lint lists a move
                                 # under 0.5 s, round_lints.CAMERA_GAP_S; build 3c: 0.4 made 05-A's 0.497 s)
SNAP_SPEED_WINDOW_S = 1.0        # the move before a snap, for its speed: its keys' segments ending this long before


def step_px(a, b, W, H):
    """Screen px the picture moves between keyframe a's view and b's: the output's corners and centre mapped back
    through a's view (clamped as the renderer does) and forward through b's. The one measure of a camera step, in
    the planner (no_snaps) and in the checks (r558.check_snaps, planned_motion)."""
    s0, s1 = a["s"], b["s"]
    x0, y0 = clamp_centre(s0, a["x"], a["y"], W, H)
    x1, y1 = clamp_centre(s1, b["x"], b["y"], W, H)
    worst = 0.0
    for px, py in ((0, 0), (W, 0), (0, H), (W, H), (W / 2, H / 2)):
        sx, sy = (px - W / 2) / s0 + x0, (py - H / 2) / s0 + y0
        qx, qy = (sx - x1) * s1 + W / 2, (sy - y1) * s1 + H / 2
        worst = max(worst, abs(qx - px), abs(qy - py))
    return worst


def step_way(a, b, W, H):
    """The way the picture goes from view a to view b: (zoom change, clamped centre's dx, dy)."""
    x0, y0 = clamp_centre(a["s"], a["x"], a["y"], W, H)
    x1, y1 = clamp_centre(b["s"], b["x"], b["y"], W, H)
    return b["s"] - a["s"], x1 - x0, y1 - y0


ZOOM_WAY_MIN = 1e-4              # build 4a (3c's F4): a zoom change under this (a 1e-5 wobble on a pan) doesn't decide
#                                  a step's way; the slowest real zoom in the plans (1.19x to 1.2x over 18 frames) is 5.6e-4


def same_way(u, v):
    """Two steps (step_way's) go the same way: the zoom the same sign, or (no zoom on either, ZOOM_WAY_MIN) the
    centre's moves within 90 degrees. r558.same_way's test, on keys."""
    if abs(u[0]) > ZOOM_WAY_MIN and abs(v[0]) > ZOOM_WAY_MIN:
        return u[0] * v[0] > 0
    return u[1] * v[1] + u[2] * v[2] > 0


def snap_px(keys, i, fps, W, H):
    """R558, K17: the px of the change from keys[i - 1] to keys[i] when it is a snap (inside one frame, at least
    SNAP_MIN_PX and SNAP_RATIO times the px a frame of a move either side going the same way), else 0. A move beside
    it that goes the other way (in, then straight back out in one frame) excuses nothing (loop build 3c). Cuts are
    the caller's."""
    k0, k1 = keys[i - 1], keys[i]
    if k1["t"] - k0["t"] > 1.5 / fps:
        return 0.0
    px = step_px(k0, k1, W, H)
    if px < SNAP_MIN_PX:
        return 0.0
    way = step_way(k0, k1, W, H)
    nb = [step_px(keys[j], keys[j + 1], W, H) / max(1.0, (keys[j + 1]["t"] - keys[j]["t"]) * fps)
          for j in (i - 2, i) if 0 <= j < len(keys) - 1 and keys[j + 1]["t"] - keys[j]["t"] > 0.5 / fps
          and same_way(way, step_way(keys[j], keys[j + 1], W, H))]
    return px if px >= SNAP_RATIO * max(nb, default=0.0) else 0.0


def view_at(keys, t):
    """The keys' raw view (s, x, y) at time t: linear between keys, held past the ends (camera.ts before its clamp)."""
    if t <= keys[0]["t"]:
        k = keys[0]
    elif t >= keys[-1]["t"]:
        k = keys[-1]
    else:
        for a, b in zip(keys, keys[1:]):
            if a["t"] <= t < b["t"]:
                u = (t - a["t"]) / (b["t"] - a["t"]) if b["t"] > a["t"] else 1.0
                return {c: a[c] + (b[c] - a[c]) * u for c in ("s", "x", "y")}
        k = keys[-1]
    return {c: k[c] for c in ("s", "x", "y")}


def snap_speed_cap(keys, i, fps, W, H, tb=None, on_cut=None):
    """The px a frame a move replacing the snap into keys[i] may run at: K6's house pan speed (PAN_MAX_PX_S, 48 px a
    frame at 30 fps) or, when faster, the median px a frame of the move before it (its keys' segments ending within
    SNAP_SPEED_WINDOW_S before the snap). Build 4a (3c's F2): not a segment ending on or before tb (the walk's floor:
    a picture cut), nor a one-frame step on a cut (on_cut). Returns (cap, the move before's median or 0)."""
    t1 = keys[i]["t"]
    rates = [step_px(keys[j], keys[j + 1], W, H) / ((keys[j + 1]["t"] - keys[j]["t"]) * fps)
             for j in range(i - 1) if keys[j + 1]["t"] >= t1 - SNAP_SPEED_WINDOW_S
             and keys[j + 1]["t"] - keys[j]["t"] > 0.5 / fps
             and (tb is None or keys[j + 1]["t"] > tb + 1e-6)
             and not (on_cut and keys[j + 1]["t"] - keys[j]["t"] <= 1.5 / fps and on_cut(keys[j + 1]["t"]))]
    rates = sorted(r for r in rates if r > 0.5)
    before = rates[len(rates) // 2] if rates else 0.0
    return max(PAN_MAX_PX_S / fps, before), before


def no_stutter(keys, cut_times, notes, guards=None, fps=30.0, W=1920, H=1080):
    """K6 (R537) in the planner (loop build 5c): two zooms the same way with under camera_churn.STUTTER_REST_S still
    between them (a whole narrowed for a name arriving just after the step's 2.2x shot, 06-C 18.2 s; a part at the
    rest held 0.24 s before full frame, 06-C 220.4 s) become one zoom: the keys where the first ends and the second
    starts go, so the camera moves from the first's start to the second's end. Never across a picture cut.
    guards (job L5; blip_guards(..., subjects=True), R569's): a merge must keep what they keep (_one_move_ok: no new
    moving time under a ring, a mark's drawing and rest or a drop's hold, each one's subject still in view); one that
    doesn't is left, with a note, for K6's check to list. 18 p1.02: R651's wait after the click left the shot of the
    opened dashboard's title, its mark being drawn, 0.73 s before the zoom out (1.01 s before R651), and the merge
    zoomed straight past it, the mark never in view (R661). None: unguarded (as before). Each guard's subject is also
    looked at at each removed key's time inside it (the fourth R108 pass: _one_move_ok samples a guard's start, middle
    and end only, which may all fall outside a short stutter). Fifty merges at most; a pair left is never tried again."""
    from pipeline.edit import camera_churn as churn_
    left, merged = set(), 0
    while merged < 50:
        st_ = churn_.stutters({"camera": keys})
        st_ = [s for s in st_ if not any(s["t0"] < c < s["t1"] for c in cut_times or ())
               and (s["t0"], s["t1"]) not in left]
        if not st_:
            return keys
        s = st_[0]
        mid = [k for k in keys if s["t0"] + 1e-3 < k["t"] < s["t1"] - 1e-3]
        if not mid:
            return keys
        new = [k for k in keys if k not in mid]
        what = (f"{s['t0']:.1f}s to {s['t1']:.1f}s: two zooms {'in' if s['dir'] > 0 else 'out'} "
                f"({' > '.join(f'{x}x' for x in s['scales'])})")
        why = (None if guards is None
               else _one_move_ok(keys, new, s["t0"], s["t1"], guards, (), fps, W, H, (s["t0"], s["t1"])))
        if why is None and guards is not None:
            why = next((f"the subject of a guard at {k_['t']:.2f}s would leave the view"
                        for g in guards if len(g) > 2 and g[2] is not None for k_ in mid
                        if g[0] - 1e-6 <= k_["t"] <= g[1] + 1e-6
                        and _holds(view_at(keys, k_["t"]), g[2], 4.0, W, H)
                        and not _holds(view_at(new, k_["t"]), g[2], 4.0, W, H)), None)
        if why is not None:
            left.add((s["t0"], s["t1"]))
            notes.append(f"{what} left as two: {why} (K6, R537; job L5)")
            continue
        keys = new
        merged += 1
        notes.append(f"{what} made one (K6, R537; loop build 5c)")
    return keys


def no_snaps(keys, cut_times, notes, fps=30.0, W=1920, H=1080):
    """R558, K17 (loop builds 3, 3b, 3c): no camera change inside one frame where the picture doesn't cut, and no
    one-frame hold between two moves. Two beats asking for different views by the same time (05-A r7 131.7 s: p2.07's
    2.2x and p2.06b's 1.189x; 05-C r3 92.5 s: p1.10's ease out and a zoom out) left a move to the first view, its
    short hold and a snap to the second, which showed as a jump.
      Each snap becomes one move to the second view: the camera walks back from the snap, at least SNAP_MIN_MOVE_S,
    and further (to PAN_SLOW_MAX_S at most) until the new move runs no faster than snap_speed_cap (K6's pan speed or
    the move before's). The keys inside that window are dropped. Where the walk ends inside a hold (a view held
    longer, the opening view's included) the hold stays up to there and the move starts inside it; where it ends
    inside a move, the new move starts from that move's key before (so it never starts from a view mid-way through a
    key's segment). The walk never crosses a picture cut or the body's start.
      A snap at the body's start (keys[i] within 1.5 frames of 0) is left with a note: the body comes in on a cut from
    the intro, and there is nothing before it to move from. Every pass advances, so the loop ends (loop build 3c, N1).
      A one-frame hold between two moves (05-C r3 225.05 s) is dropped too, so the moves join. Changes on a picture
    cut (`cut_times`, edit seconds) stay: the cut hides them. A snap is camera.snap_px's, the measure r558 uses."""
    cut_f = {round(t * fps) for t in cut_times}
    on_cut = lambda t: any(abs(round(t * fps) - c) <= 1 for c in cut_f)
    one = 1.5 / fps
    i, rewrites = 1, 0
    while i < len(keys):
        k1 = keys[i]
        if on_cut(k1["t"]) or not snap_px(keys, i, fps, W, H):
            i += 1
            continue
        k0 = keys[i - 1]
        t1 = k1["t"]
        if round(t1 * fps) <= 1:                          # the body's start (r558.check_snaps counts it a cut too)
            notes.append(f"camera: the snap to {k1['s']:.3g}x at {t1:.2f}s left: it is the body's first frame, "
                         f"which comes in on a cut from the intro (R558, K17)")
            i += 1
            continue
        tb = max([0.0] + [c / fps for c in cut_f if c / fps < t1 - one])     # never walk back over a cut or 0
        if t1 - tb <= one:                                # nothing to walk back over (on_cut leaves none here)
            i += 1
            continue
        if tb > 0 and t1 - tb < SNAP_MIN_MOVE_S - 1e-6:   # build 4a (3c's F3): a cut just before: the second view
            c0 = round(tb * fps) / fps                    # goes on the cut, which hides the change, not a short fast
            old = dict(keys[0], **view_at(keys, c0 - 1 / fps), t=round(c0 - 1 / fps, 4))   # move after it
            ja = max((j for j in range(i) if keys[j]["t"] < c0 - 1 / fps - 1e-6), default=-1)
            keys[ja + 1:i] = [old, dict(k1, t=round(c0, 4))]
            notes.append(f"camera: the snap to {k1['s']:.3g}x at {t1:.2f}s went on the picture cut at {c0:.2f}s, "
                         f"{t1 - c0:.2f} s before it (R558, K17; build 4a)")
            i = ja + 4
            continue
        hold0 = max([keys[j]["t"] for j in range(i - 1) if _same(keys[j], keys[j + 1])
                     and keys[j + 1]["t"] - keys[j]["t"] > SNAP_MIN_MOVE_S + 1e-6 and keys[j]["t"] >= tb - 1e-6
                     and keys[j + 1]["t"] <= t1 - 0.5 / fps], default=None)   # (the hold's end: k0, often)
        if hold0 is not None:                             # build 4a (3c's F1): never walk back past a held view's
            tb = max(tb, hold0)                           # start: the view shows, the move may run faster
        cap, before = snap_speed_cap(keys, i, fps, W, H, tb, on_cut)
        n = max(2, math.ceil(SNAP_MIN_MOVE_S * fps - 1e-6))
        while True:
            t_need = max(tb, t1 - n / fps)
            ja = max((j for j in range(i) if keys[j]["t"] <= t_need + 1e-6), default=None)
            if ja is None:                                # before the first key: its view, held from the start
                start, ja, ja_new = dict(keys[0], t=round(t_need, 4)), -1, True
            elif (_same(keys[ja], keys[ja + 1]) or keys[ja]["t"] < tb - 1e-6
                  or keys[ja]["t"] >= t_need - 0.5 / fps):
                ja_new = keys[ja]["t"] < t_need - 0.5 / fps    # inside a hold (or the walk's floor): a new key there
                start = dict(keys[ja], **view_at(keys, t_need), t=round(t_need, 4)) if ja_new else keys[ja]
            else:                                         # inside a move: from its key before
                start, ja_new = keys[ja], False
            dur = t1 - start["t"]
            rate = step_px(start, k1, W, H) / (dur * fps)
            if rate <= cap + 1e-6 or start["t"] <= tb + 1e-6 or dur >= PAN_SLOW_MAX_S - 1e-6:
                break
            n = max(n + 1, math.ceil(dur * fps - 1e-6) + 1)
        if ja_new:
            keys[ja + 1:i] = [start]
            i = ja + 2
        else:
            del keys[ja + 1:i]
            i = ja + 1
        fast = (f"; faster than the cap: the walk stopped at the {start['s']:.3g}x view held from {hold0:.2f}s "
                f"(build 4a)" if hold0 is not None and rate > cap + 1e-6 and start["t"] <= hold0 + 1e-6 else "")
        notes.append(f"camera: the snap to {k1['s']:.3g}x at {t1:.2f}s became a {dur:.2f} s move from "
                     f"{start['t']:.2f}s at {rate:.0f} px a frame (the move before {before:.0f}, the cap {cap:.0f}); "
                     f"the {k0['s']:.3g}x view it cut short dropped (R558, K17){fast}")
        i = max(1, ja)                                    # build 4a (3c's F8): the pairs before the new move again
        rewrites += 1
        if rewrites > 4 * len(keys) + 8:                  # every rewrite removes a snap; this never trips
            raise RuntimeError("camera.no_snaps: rewrites don't end")
    i = 1
    while i + 1 < len(keys):                              # a one-frame hold between two moves
        k0, k1 = keys[i], keys[i + 1]
        if (_same(k0, k1) and k1["t"] - k0["t"] <= one and not _same(keys[i - 1], k0)
                and i + 2 < len(keys) and not _same(k1, keys[i + 2]) and not on_cut(k1["t"])):
            del keys[i + 1]
            notes.append(f"camera: a one-frame hold at {k0['t']:.2f}s between two moves dropped (R558, K17)")
            continue
        i += 1
    return keys


# ---------------------------------------------------------------- loop build 5e (Fable on 5c, finding 2): no blips
BLIP_MOVE_MIN_S = 0.3               # K6, K17: no camera move shorter than this (the precheck stops under it)
BLIP_SHOT_MIN_S = 0.5               # GOTCHAS 05-B (round_lints.CAMERA_GAP_S): no shot held shorter between two moves
FULL_MOVE_S = 0.5                   # a move's full length (zoom.pan_s, K6's fastest slide slows it: fold_dur)


def _seg_kind(a, b, fps):
    """The keys' segment from a to b: "hold" (the same view), "cut" (a change inside 1.5 frames) or "move"."""
    if _same(a, b):
        return "hold"
    return "cut" if b["t"] - a["t"] <= 1.5 / fps else "move"


def blips(keys, fps=30.0, move_min=BLIP_MOVE_MIN_S, shot_min=BLIP_SHOT_MIN_S):
    """The plan's blips as the precheck counts them: (moves under move_min, shots held under shot_min between two
    moves), each {t0, t1, s0, s1 / s, d}; a cut (a change inside 1.5 frames) is neither, and keys before 0 aren't
    judged (round_lints.camera's reading of the keys)."""
    keys = sorted(keys or [], key=lambda k: k["t"])
    kinds = [_seg_kind(a, b, fps) for a, b in zip(keys, keys[1:])]
    mv, hd = [], []
    for i, (a, b) in enumerate(zip(keys, keys[1:])):
        d = b["t"] - a["t"]
        if a["t"] < 0:
            continue
        if kinds[i] == "move" and d < move_min - 1e-3:
            mv.append({"t0": round(a["t"], 4), "t1": round(b["t"], 4), "s0": a["s"], "s1": b["s"], "d": round(d, 4)})
        elif (kinds[i] == "hold" and d < shot_min - 1e-3 and 0 < i < len(kinds) - 1 and kinds[i - 1] == "move"
              and kinds[i + 1] == "move"):
            hd.append({"t0": round(a["t"], 4), "t1": round(b["t"], 4), "s": a["s"], "d": round(d, 4)})
    return mv, hd


def no_blips(keys, cut_times, guards, notes, fps=30.0, full=FULL_MOVE_S, move_min=BLIP_MOVE_MIN_S,
             shot_min=BLIP_SHOT_MIN_S, serves=None, firsts=None, late=None, W=1920, H=1080):
    """Loop build 5e (Fable on 5c, finding 2; K6, K17, R558, GOTCHAS 05-B): the camera's last pass, after the holds,
    the fold, the rings, no_stutter and no_snaps. Their timing left moves of 0.10 to 0.31 s (a 3-frame zoom of 0.4x is
    a jump to the eye) and shots held 0.08 to 0.40 s between two moves (a blip) that nothing stopped on.
      - A shot held under shot_min between two moves is dropped: the two moves become one, from the view before to the
        view after, where the time it held is free; else (a click's ring, a mark being drawn and seen, a drop's hold
        then: no new moving time there) the view before is held on to the move out, or the view after is reached by
        the move in, whichever leaves the longer move.
      - A move under `full` gets its full length (fold_dur: K6's fastest slide slows a long one) from the held view
        before it (it starts earlier) and then the one after (it ends later), each keeping shot_min of its hold and
        never taking time a guard holds or crossing a picture cut; one still under move_min is merged with a move
        beside it (one move from the view before to the view after); else it is left and noted (the precheck stops
        on it: frame the step's beat apart).
    guards: [(t0, t1)] edit s in which the camera must not newly move (a click's ring, R301/K10; a mark's draw and its
    rest after, K16; a drag's press to its drop hold's end, K15). A change on a picture cut (`cut_times`) is the cut's
    and stays. Every change lengthens a move or removes keys, so it can't make a snap (no_snaps' K17) or a stutter.
    Loop build 5g (Fable on 5e, findings 4 and 5): a guard may carry its subject, (t0, t1, point or box): a short shot
    with a guard in its time is replaced only by a view holding every subject the short shot held, else left (the
    precheck stops on it). serves: [(deadline, box[, end])], the beats (a move arriving later never arrives past the
    first beat its view newly holds, one starting after the move does or still on at its planned arrival); firsts: [(t0, t1, box)], the wholes shown whole first (a move made longer keeps at
    least zoom.WHOLE_FIRST_S of one on screen); late: a list each late arrival is added to, for the precheck."""
    out = [dict(k) for k in keys]
    cut_f = sorted({round(t * fps) for t in cut_times or ()})
    subj = [(float(g[0]), float(g[1]), tuple(g[2])) for g in guards or () if len(g) > 2 and g[2] is not None
            and g[1] > g[0]]
    guards = sorted((float(g[0]), float(g[1])) for g in guards or () if g[1] > g[0])
    from pipeline.edit.zoom import WHOLE_FIRST_S

    def holds(k, thing, pad=4.0):
        """Loop build 5g: k's view holds a point (x, y) or a box (x0, y0, x1, y1), source px."""
        v = view_of(k, W, H)
        if len(thing) == 2:
            return v[0] - pad <= thing[0] <= v[2] + pad and v[1] - pad <= thing[1] <= v[3] + pad
        return v[0] - pad <= thing[0] and thing[2] <= v[2] + pad and v[1] - pad <= thing[1] and thing[3] <= v[3] + pad

    def arrive_cap(a, b, t_next, strict=True):
        """Loop build 5g (finding 4): the latest a move a -> b may arrive: by the first beat b newly holds, and with
        WHOLE_FIRST_S of a whole shown first left on screen before the move out at t_next. strict: a beat already on
        at the planned arrival caps it too (the camera late for it already); not strict, only one starting after the
        move does (the fallback where the strict cap would leave the move under move_min: a stop)."""
        cap = math.inf
        for t_, box, *end in serves or ():
            on = end[0] if end and end[0] is not None else t_
            if ((t_ >= a["t"] - 1e-6 or (strict and on >= b["t"] - 1e-6)) and holds(b, box)
                    and not holds(a, box)):
                cap = min(cap, t_)
        for f0, f1, box in firsts or ():
            if f0 < t_next - 1e-6 and f1 > b["t"] + 1e-6 and holds(b, box):
                cap = min(cap, t_next - WHOLE_FIRST_S)
        return max(b["t"], cap)

    def leave_floor(k_held, a):
        """Loop build 5g (finding 4): the earliest a move out of the hold k_held -> a may start: WHOLE_FIRST_S after
        a whole shown first arrived there."""
        lo = -math.inf
        for f0, f1, box in firsts or ():
            if f0 < a["t"] + 1e-6 and f1 > k_held["t"] - 1e-6 and holds(a, box):
                lo = max(lo, k_held["t"] + WHOLE_FIRST_S)
        return min(a["t"], lo)

    def keeps(k1, k2, view):
        """Loop build 5g (finding 5): (all kept, the lost) of the subjects of the guards in [k1, k2] that k1's view
        held, against `view`."""
        lost = [g for g in subj if g[0] < k2["t"] - 1e-6 and g[1] > k1["t"] + 1e-6 and holds(k1, g[2], 0.0)
                and not holds(view, g[2], 0.0)]
        return not lost, lost

    left_holds = set()
    late0 = len(late) if late is not None else 0

    def free_to(t, lo):
        """The earliest time >= lo such that [that, t] holds no guard and no cut (moving back from t)."""
        stop = lo
        for g0, g1 in guards:
            if g0 < t - 1e-6 and g1 > lo + 1e-6:
                stop = max(stop, g1)
        for c in cut_f:
            if lo - 1e-6 <= c / fps <= t + 1e-6:
                stop = max(stop, c / fps + 1 / fps)
        return min(stop, t)

    def free_from(t, hi):
        """The latest time <= hi such that [t, that] holds no guard and no cut (moving on from t)."""
        stop = hi
        for g0, g1 in guards:
            if g0 < hi - 1e-6 and g1 > t + 1e-6:
                stop = min(stop, g0)
        for c in cut_f:
            if t - 1e-6 <= c / fps <= hi + 1e-6:
                stop = min(stop, c / fps - 1 / fps)
        return max(stop, t)

    tried = set()
    for _ in range(6 * len(out) + 12):
        kinds = [_seg_kind(a, b, fps) for a, b in zip(out, out[1:])]
        hold = next((i for i, kd in enumerate(kinds) if kd == "hold" and out[i]["t"] >= 0
                     and out[i + 1]["t"] - out[i]["t"] < shot_min - 1e-3 and 0 < i < len(kinds) - 1
                     and kinds[i - 1] == "move" and kinds[i + 1] == "move"
                     and (round(out[i]["t"], 4), round(out[i + 1]["t"], 4)) not in left_holds), None)
        if hold is not None:
            k0, k1, k2, k3 = out[hold - 1], out[hold], out[hold + 1], out[hold + 2]
            d = k2["t"] - k1["t"]
            if free_to(k2["t"], k1["t"]) <= k1["t"] + 1e-6:
                del out[hold:hold + 2]
                notes.append(f"camera: the {k1['s']:.3g}x shot held {d:.2f} s at {k1['t']:.2f}s between two moves "
                             f"dropped: one move from {k0['s']:.3g}x to {k3['s']:.3g}x, {k0['t']:.2f}s to "
                             f"{k3['t']:.2f}s (K6, GOTCHAS 05-B; loop build 5e)")
            elif subj and not (keeps(k1, k2, k0)[0] or keeps(k1, k2, k3)[0]):   # loop build 5g (finding 5): neither
                left_holds.add((round(k1["t"], 4), round(k2["t"], 4)))   # view holds the guard's point or box: left
                lost = keeps(k1, k2, k0)[1]
                notes.append(f"camera: the {k1['s']:.3g}x shot held {d:.2f} s at {k1['t']:.2f}s left: a guard in its "
                             f"time holds {lost[0][2]}, in neither the view before nor the view after (loop build "
                             "5g: the precheck stops on it; frame the step's beat apart)")
                continue
            elif (k3["t"] - k2["t"] >= k1["t"] - k0["t"] or (subj and not keeps(k1, k2, k3)[0])) and (
                    not subj or keeps(k1, k2, k0)[0]):
                out[hold:hold + 2] = [dict(k2, s=k0["s"], x=k0["x"], y=k0["y"])]
                notes.append(f"camera: the {k1['s']:.3g}x shot held {d:.2f} s at {k1['t']:.2f}s dropped: "
                             f"{k0['s']:.3g}x held to {k2['t']:.2f}s, then one move to {k3['s']:.3g}x (a guard in "
                             f"its time: K6, GOTCHAS 05-B; loop build 5e)")
            else:
                out[hold:hold + 2] = [dict(k1, s=k3["s"], x=k3["x"], y=k3["y"])]
                notes.append(f"camera: the {k1['s']:.3g}x shot held {d:.2f} s at {k1['t']:.2f}s dropped: one move "
                             f"to {k3['s']:.3g}x by {k1['t']:.2f}s, held to {k3['t']:.2f}s (a guard in its time: K6, "
                             f"GOTCHAS 05-B; loop build 5e)")
            out = _squash(out)
            continue
        j = next((i for i, kd in enumerate(kinds) if kd == "move" and out[i]["t"] >= 0
                  and out[i + 1]["t"] - out[i]["t"] < full - 1e-3
                  and (round(out[i]["t"], 4), round(out[i + 1]["t"], 4)) not in tried), None)
        if j is None:
            break
        a, b = out[j], out[j + 1]
        d = b["t"] - a["t"]
        want = fold_dur(a, b, full) or PAN_SLOW_MAX_S
        need = max(0.0, want - d)
        xb = xa = 0.0
        if need > 1e-6 and j >= 1 and kinds[j - 1] == "hold":
            lo = max(out[j - 1]["t"] + shot_min, a["t"] - need)
            if firsts:                                    # loop build 5g (finding 4): a whole shown first keeps its
                lo = max(lo, leave_floor(out[j - 1], a))  # WHOLE_FIRST_S on screen
            if lo < a["t"]:
                xb = a["t"] - free_to(a["t"], lo)
        if need - xb > 1e-6 and j + 2 < len(out) and kinds[j + 1] == "hold":
            hi0 = min(out[j + 2]["t"] - shot_min, b["t"] + need - xb)
            hi = hi0
            if serves or firsts:                          # loop build 5g (finding 4): never past the first beat the
                hi = min(hi0, arrive_cap(a, b, out[j + 2]["t"]))   # arriving view serves, nor into a whole's 1.5 s
            if hi > b["t"]:
                xa = free_from(b["t"], hi) - b["t"]
            if serves and d + xb + xa < move_min - 1e-3:  # else a stop: a beat on before the move began (the camera
                hi = min(hi0, arrive_cap(a, b, out[j + 2]["t"], strict=False))   # late for it already) gives way,
                if hi > b["t"]:                           # and the late arrival is listed
                    xa = max(xa, free_from(b["t"], hi) - b["t"])
        if d + xb + xa >= move_min - 1e-3 and xb + xa > 1e-4:
            out[j] = dict(a, t=round(a["t"] - xb, 4))
            out[j + 1] = dict(b, t=round(b["t"] + xa, 4))
            if late is not None and xa > 1e-4:            # loop build 5g (finding 4): counted in the precheck
                late.append({"t0": round(a["t"] - xb, 4), "planned": round(b["t"], 4), "t1": round(b["t"] + xa, 4),
                             "s0": a["s"], "s1": b["s"], "later_s": round(xa, 4)})
            notes.append(f"camera: the move {a['s']:.3g}x to {b['s']:.3g}x at {a['t']:.2f}s, {d:.2f} s, now "
                         f"{d + xb + xa:.2f} s" + (f" (from {a['t'] - xb:.2f}s)" if xb > 1e-4 else "")
                         + (f" (to {b['t'] + xa:.2f}s)" if xa > 1e-4 else "")
                         + ("" if d + xb + xa >= want - 1e-3 else f": no room for its full {want:.1f} s")
                         + " (K6; loop build 5e)")
            tried.add((round(out[j]["t"], 4), round(out[j + 1]["t"], 4)))
            continue
        if d >= move_min - 1e-3:
            tried.add((round(a["t"], 4), round(b["t"], 4)))
            continue
        before = out[j + 1]["t"] - out[j - 1]["t"] if j >= 1 and kinds[j - 1] == "move" else -1
        after = out[j + 2]["t"] - out[j]["t"] if j + 2 < len(out) and kinds[j + 1] == "move" else -1
        if max(before, after) > 0:
            gone = j if before >= after else j + 1
            k_ = out[gone]
            del out[gone]
            notes.append(f"camera: the {d:.2f} s move {a['s']:.3g}x to {b['s']:.3g}x at {a['t']:.2f}s merged with "
                         f"the move {'before' if gone == j else 'after'} it: one move of {max(before, after):.2f} s "
                         f"(the {k_['s']:.3g}x view between dropped; K6, K17; loop build 5e)")
            out = _squash(out)
            continue
        tried.add((round(a["t"], 4), round(b["t"], 4)))
        notes.append(f"camera: the {d:.2f} s move {a['s']:.3g}x to {b['s']:.3g}x at {a['t']:.2f}s left: no free "
                     "time before or after it and no move beside it (K6; loop build 5e: the precheck stops on it)")
    if late is not None:                                  # loop build 5g: only the late arrivals still in the keys (a
        have = {(round(k["t"], 4), k["s"]) for k in out}  # later merge may have dropped one)
        late[late0:] = [e for e in late[late0:] if (e["t1"], e["s1"]) in have]
    return out


def blip_guards(rings=(), draws=(), drops=(), mark_rest=1.0, drop_hold=DROP_HOLD_S, subjects=False):
    """no_blips' guards from the planner's own lists: each click's ring (t, end, at) (R301, K10), each mark's draw
    (t0, t1, box) and its rest after (K16, `mark_rest`), each drag from its press to the drop's hold end (step, press,
    drop, at) (K15). subjects (loop build 5g, Fable on 5e finding 5): each guard keeps its point or box as a third
    item (None where the list has none)."""
    if subjects:
        sub = lambda x: tuple(x) if x is not None else None
        return ([(t, end, sub(r[0]) if r else None) for t, end, *r in rings]
                + [(t0, t1 + mark_rest, sub(r[0]) if r else None) for t0, t1, *r in draws]
                + [(press, drop + drop_hold, sub(r[0]) if r else None) for _s, press, drop, *r in drops])
    return ([(t, end) for t, end, *_ in rings] + [(t0, t1 + mark_rest) for t0, t1, *_ in draws]
            + [(press, drop + drop_hold) for _s, press, drop, *_ in drops])


# ------------------------------------------------------------- R569: one camera move between two framings
# David, 2026-11-14 (07-A items 9 to 16, 07-C items 1 to 3): no pan then zoom (or zoom then pan) within a second of
# each other, no zoom out and back in, no slow start then a fast finish, no detour out and back: one move at one speed.
# one_move_pairs finds them on the keys (pipeline.edit.r569 reports them); one_move merges each into one move.
ONE_MOVE_GAP_S = 1.0        # R569: a pan and a zoom with under this still between them are one move made in two
ONE_MOVE_ZOOM = 0.05        # a leg whose scale changes by this much (log) is a zoom, else a pan (checks_r52x.ZOOM_MIN)
SPEED_RATIO = 2.0           # R569: two legs run back to back the same way, one this many times faster: one speed broken
SPEED_MIN_S = 0.1           # each leg compared lasts at least this long (3 frames): a shorter one is a step, K17's
DETOUR_HOLD_S = 4.0         # R569 (R509's WHIPLASH_HOLD_S): out and back with a hold under this at the far end is a
#                             detour (07-A 15185: out to 1.395x for 1.66 s and back in; 18485: right 91 px, 3.6 s, back)
DETOUR_IN_HOLD_S = 1.5      # a zoom IN and back out: R509's BLIP_HOLD_S (a closer shot held longer was read)
DETOUR_SHARE = 0.25         # a pan back that undoes at least this share of the leg before (07-A 15560: 29%)
DETOUR_NEW_LINE_S = 1.5     # a far view held this long or more, with a new line playing by the move back's end, served
#                             that line (05-A 4:39.7, 05-C 2:19.4: out to show the whole table, then in to what the
#                             next line names; checks_r52x.zoom_back's "new target named"): listed, never merged
NEW_LINE_AHEAD_S = 0.5      # the line a move serves is the one playing this long after it ends (checks_r52x's)
DETOUR_SERVES_SHARE = 0.4   # a pan back serves a new line only by returning: 40% or more of the leg before. A part
                            # take-back is the camera wandering (07-A 8:38.7, David's item 14: 29% back over a new
                            # line). 07-A 6:42.1 (48%, a card between when the round's layers are known) passes
EASE_THIRDS = 3             # a single pan's clamped motion: its first and last thirds of moving frames compared


def _leg(a, b, W, H):
    """A camera leg from key a to key b, as the eye sees it: kind ("zoom" or "pan"), lz (log zoom), d (the clamped
    centre's move, source px), px (step_px: the most any screen point moves), dur, and small (R302's nudge or less)."""
    lz = math.log(b["s"] / a["s"])
    x0, y0 = clamp_centre(a["s"], a["x"], a["y"], W, H)
    x1, y1 = clamp_centre(b["s"], b["x"], b["y"], W, H)
    px = step_px(a, b, W, H)
    return {"kind": "zoom" if abs(lz) >= ONE_MOVE_ZOOM else "pan", "lz": lz, "d": (x1 - x0, y1 - y0), "px": px,
            "dur": b["t"] - a["t"], "s": max(a["s"], b["s"]),
            "small": px < NUDGE_MAX_PX and abs(lz) < math.log(1 + NUDGE_MAX_ZOOM)}


def _speed(g):
    """A leg's speed: a zoom's log scale a second (its corners' speed relative to the picture), a pan's px a second."""
    return abs(g["lz"]) / g["dur"] if g["kind"] == "zoom" else g["px"] / g["dur"]


def _reversal(g1, g2):
    """How much of leg g1's centre move leg g2 takes back, as (source px, share of g1's)."""
    n1 = math.hypot(*g1["d"])
    if n1 < 1e-6:
        return 0.0, 0.0
    back = -(g1["d"][0] * g2["d"][0] + g1["d"][1] * g2["d"][1]) / n1
    return max(0.0, back), max(0.0, back) / n1


def eased_pan(a, b, fps, W, H):
    """R569 inside one pan (the renderer's moves are linear, R45, so only its clamp at the frame's edge can change a
    pan's speed partway: a diagonal pan whose x meets the edge goes on in y alone): the ratio of the mean px a frame
    of the last third of its moving frames to the first third (or the inverse, whichever is over 1), else 1.0. A zoom
    is not measured: its corners' speed follows its scale (a linear 2.2x to 1x zoom ends 2.2x faster), as every zoom
    the planner makes has done, and David hasn't called that one."""
    n = int(round((b["t"] - a["t"]) * fps))
    if n < 2 * EASE_THIRDS:
        return 1.0
    vw = lambda u: {c: a[c] + (b[c] - a[c]) * u for c in ("s", "x", "y")}
    steps = [step_px(vw(j / n), vw((j + 1) / n), W, H) for j in range(n)]
    mv = [v for v in steps if v > 0.5]
    if len(mv) < 2 * EASE_THIRDS:
        return 1.0
    k = len(mv) // EASE_THIRDS
    f, l = sum(mv[:k]) / k, sum(mv[-k:]) / k
    return max(f, l) / max(1e-6, min(f, l))


def one_move_pairs(keys, cut_times=(), fps=30.0, W=1920, H=1080, rest=None, lines=None):
    """R569: [{kind, i0, i1, t0, t1, gap, what, ...}], each two camera legs that should be one move; i0 and i1 index
    the keys (sorted, as given) where the first leg starts and the second ends. kind:
      pan_zoom   a pan and a zoom (either order) with under ONE_MOVE_GAP_S still between them (back to back counts);
      speed      two legs back to back, the same way, one SPEED_RATIO times the other's speed (a slow start, then a
                 fast finish), or one pan whose clamp changes its speed that much (eased_pan; i0 + 1 == i1);
      detour     out and back: a zoom out and back in with under DETOUR_HOLD_S at the wider view (in and back out,
                 DETOUR_IN_HOLD_S) where the two closer views share some area (R509's measure), or a pan that takes
                 back DETOUR_SHARE or more of the leg before it (the first leg a pan or a zoom) after under
                 DETOUR_HOLD_S.
    lines (the narration's start times, edit s): each pair gets `new_line`, whether the line playing
    NEW_LINE_AHEAD_S after the second leg's end isn't the one playing that long after the first leg's start (a line
    starting with the first leg is its own: 07-A item 13's p3.10); a detour held
    DETOUR_NEW_LINE_S or more with a new line gets `serves` True (the far view served that line: listed, not merged).
    Not counted: a leg R302 calls a nudge (its own rule), a change inside 1.5 frames (a picture cut's, unseen, or
    K17's snap: it parts two moves), two legs with a title card between them (cut_times, edit s: the cards' starts and
    ends; a jump cut in the recording shows the same screen and hides nothing), two zooms the same way (K6's
    zoom_stutter), and a detour R345 makes (too_far between two shots closer than `rest`)."""
    ks = keys
    one = 1.5 / fps
    cuts = sorted(cut_times or ())                         # cards only: a cut in the recording hides no camera move
    cut_in = lambda t0, t1: any(t0 + 1.0 / fps < c < t1 - 1.0 / fps for c in cuts)   # (07-A item 12's two legs
    #                                                      straddle a jump cut, 346.385 s, and David saw both)
    segs = []                                              # (i, kind): "hold", "jump" or "move"
    for i in range(len(ks) - 1):
        a, b = ks[i], ks[i + 1]
        segs.append("hold" if _same(a, b) else "jump" if b["t"] - a["t"] <= one else "move")
    moves = []                                             # [i0, i1, [seg indices]]
    for i, kd in enumerate(segs):
        if kd != "move":
            continue
        if moves and moves[-1][1] == i:
            moves[-1][1] = i + 1
            moves[-1][2].append(i)
        else:
            moves.append([i, i + 1, [i]])
    out = []

    starts = sorted(lines) if lines is not None else None
    line_at = lambda t: sum(1 for x in starts if x <= t + 1e-6)

    def add(kind, i0, i1, gap, what, im=None, **more):
        if starts is not None:                             # (from the first leg's start: 05-A 4:39.7's new line
            #                                                starts as its zoom out ends, and the zoom in serves it)
            more["new_line"] = line_at(ks[i1]["t"] + NEW_LINE_AHEAD_S) != line_at(ks[i0]["t"] + NEW_LINE_AHEAD_S)
            more["serves"] = (kind == "detour" and gap >= DETOUR_NEW_LINE_S - 1e-6 and more["new_line"]
                              and more.get("share", 1.0) >= DETOUR_SERVES_SHARE - 1e-6)
        out.append({"kind": kind, "i0": i0, "i1": i1, "t0": round(ks[i0]["t"], 4), "t1": round(ks[i1]["t"], 4),
                    "gap": round(gap, 4), "s0": ks[i0]["s"], "s1": ks[i1]["s"], "what": what, **more})

    def pair(i0, im, im2, i1, gap):
        """Legs ks[i0] -> ks[im] and ks[im2] -> ks[i1], gap s still between (im == im2: back to back)."""
        a, b, b2, c = ks[i0], ks[im], ks[im2], ks[i1]
        g1, g2 = _leg(a, b, W, H), _leg(b2, c, W, H)
        if g1["small"] or g2["small"] or cut_in(a["t"], c["t"]):
            return False                                   # (a card between: another picture)
        if rest is not None and too_far(a, c, rest, W, H):
            return False                                   # R345's out to rest and back in
        t1s = f"{a['t']:.2f}s to {b['t']:.2f}s"
        t2s = f"{b2['t']:.2f}s to {c['t']:.2f}s"
        name = lambda g: (("zoom in" if g["lz"] > 0 else "zoom out") if g["kind"] == "zoom" else "pan")
        leg1 = f"{name(g1)} {a['s']:.3g}x to {b['s']:.3g}x ({t1s})"
        leg2 = f"{name(g2)} to {c['s']:.3g}x ({t2s})"
        still = "back to back" if gap < 1e-3 else f"{gap:.2f} s later"
        if g1["kind"] != g2["kind"] and gap < ONE_MOVE_GAP_S - 1e-6:
            add("pan_zoom", i0, i1, gap, f"{leg1}, then {still} a {leg2}: a pan and a zoom, one move made in two",
                im=im)
            return True
        if g1["kind"] == "zoom" and g2["kind"] == "zoom":
            if g1["lz"] * g2["lz"] > 0:
                if gap < 1e-3 and min(g1["dur"], g2["dur"]) >= SPEED_MIN_S - 1e-6:
                    r = max(_speed(g1), _speed(g2)) / max(1e-9, min(_speed(g1), _speed(g2)))
                    if r >= SPEED_RATIO - 1e-6:
                        add("speed", i0, i1, gap, f"{leg1}, then {still} {leg2}: one zoom whose speed changes "
                            f"{r:.1f}x partway", ratio=round(r, 2))
                        return True
                return False                               # (two zooms the same way with a rest: K6's stutter)
            hold_max = DETOUR_HOLD_S if g1["lz"] < 0 else DETOUR_IN_HOLD_S
            if gap < hold_max - 1e-6 and views_overlap(a, c, W, H):
                add("detour", i0, i1, gap, f"{leg1}, then {still} {leg2}: {'out and back in' if g1['lz'] < 0 else 'in and back out'}"
                    f" (the views either side share part of the picture)", im=im)
                return True
            return False
        if (g2["kind"] == "pan" or g2["lz"] > 0) and gap < DETOUR_HOLD_S - 1e-6:   # (a zoom in heads for its target;
            #                                                a zoom out recentres by itself: 07-C item 1, a pan left, then
            #                                                1.02 s later a zoom in down and right)
            back, share = _reversal(g1, g2)
            if share >= DETOUR_SHARE - 1e-6 and back * g2["s"] >= NUDGE_MAX_PX:
                add("detour", i0, i1, gap, f"{leg1}, then {still} a {leg2} that takes back {share:.0%} of it "
                    f"({back * g2['s']:.0f} px): out and back", im=im, share=round(share, 3))
                return True
        if g1["kind"] == "pan" and g2["kind"] == "pan" and gap < 1e-3 and min(g1["dur"], g2["dur"]) >= SPEED_MIN_S - 1e-6:
            r = max(_speed(g1), _speed(g2)) / max(1e-9, min(_speed(g1), _speed(g2)))
            if r >= SPEED_RATIO - 1e-6:
                add("speed", i0, i1, gap, f"{leg1}, then {still} {leg2}: one pan whose speed changes {r:.1f}x "
                    f"partway ({_speed(g1):.0f} then {_speed(g2):.0f} px a second)", ratio=round(r, 2))
                return True
        return False

    for i0, i1, sg in moves:                               # inside a move: leg by leg, back to back
        for s1, s2 in zip(sg, sg[1:]):
            pair(s1, s1 + 1, s2, s2 + 1, 0.0)
        for s in sg:                                       # one pan the clamp eases (R569's "say how you measure")
            g = _leg(ks[s], ks[s + 1], W, H)
            if g["kind"] == "pan" and not g["small"] and not cut_in(ks[s]["t"], ks[s + 1]["t"]):
                r = eased_pan(ks[s], ks[s + 1], fps, W, H)
                if r >= SPEED_RATIO - 1e-6:
                    add("speed", s, s + 1, 0.0, f"pan {ks[s]['t']:.2f}s to {ks[s + 1]['t']:.2f}s: the frame's edge "
                        f"stops part of it, so its speed changes {r:.1f}x partway", ratio=round(r, 2))
    for m1, m2 in zip(moves, moves[1:]):                   # between moves: the still between them
        if any(segs[j] != "hold" for j in range(m1[1], m2[0])):
            continue                                       # a jump between (a cut's or a snap's)
        gap = ks[m2[0]]["t"] - ks[m1[1]]["t"]             # the move before, whole, against the leg that sets off
        if not pair(m1[0], m1[1], m2[0], m2[0] + 1, gap) and m2[1] > m2[0] + 1:   # after the still (07-A item 16:
            pair(m1[0], m1[1], m2[0], m2[1], gap)          # right 91 px, 3.6 s, back left, then on right 1651 px)
    out.sort(key=lambda p: (p["t0"], p["t1"]))
    return out


def _holds(k, thing, pad=4.0, W=1920, H=1080):
    """View k (a key or {s, x, y}) holds a point (x, y) or a box (x0, y0, x1, y1), source px."""
    v = view_of(k, W, H)
    if len(thing) == 2:
        return v[0] - pad <= thing[0] <= v[2] + pad and v[1] - pad <= thing[1] <= v[3] + pad
    return v[0] - pad <= thing[0] and thing[2] <= v[2] + pad and v[1] - pad <= thing[1] and thing[3] <= v[3] + pad


def _one_move_ok(old, new, t0, t1, guards, named, fps, W, H, span=None):
    """Whether keys `new` (the merge, moving t0 to t1, replacing old's keys over span (a, c)) keep the guards old
    kept: no moving time inside a guard that old didn't move in too (a click's ring, R301; a mark drawn and its rest,
    K16; a drag's press to its drop hold's end, K15, R524), each guard's subject (point or box) in view through it
    where the old keys had it, and each named beat (t, until, box, min_s) framed at its zoom floor (K7, R565) where
    the old keys framed it, all over the span. Returns None, or why not."""
    f = 1.0 / fps
    a, c = span if span is not None else (t0, t1)
    ov = lambda x0, x1, g0, g1: max(0.0, min(x1, g1) - max(x0, g0))
    for g in guards:
        g0, g1 = g[0], g[1]
        if g1 <= a - 1e-6 or g0 >= c + 1e-6:
            continue
        i0_, i1_ = max(t0, g0), min(t1, g1)              # the merge's moving time inside the guard must be time
        if i1_ - i0_ > f:                                 # the old keys already moved in (none new)
            was = sum(ov(p["t"], q["t"], i0_, i1_) for p, q in zip(old, old[1:]) if not _same(p, q))
            if was < i1_ - i0_ - f:
                return f"a guard from {g0:.2f}s to {g1:.2f}s (a ring, a mark or a drop's hold) would see it move"
        sub = g[2] if len(g) > 2 else None
        if sub is None:
            continue
        for t in (g0, (g0 + g1) / 2, g1):
            if (a - 1e-6 <= t <= c + 1e-6 and _holds(view_at(old, t), sub, 4.0, W, H)
                    and not _holds(view_at(new, t), sub, 4.0, W, H)):
                return f"the subject of a guard at {t:.2f}s would leave the view"
    for t, until, box, min_s in named or ():
        for u in (t, until if until is not None else t):
            if not (a - 1e-6 <= u <= c + 1e-6):
                continue
            vo, vn = view_at(old, u), view_at(new, u)
            if (_holds(vo, box, 4.0, W, H) and vo["s"] >= (min_s or 0) - 0.02
                    and not (_holds(vn, box, 4.0, W, H) and vn["s"] >= (min_s or 0) - 0.02)):
                return f"a named item at {u:.2f}s would fall under its zoom floor or out of view (K7, R565)"
    return None


def part_cuts(narration):
    """R569's cut times where the narration's part changes (a line of step p1.42, then one of p2.01): the chapter card
    plays between the two lines and covers the frame, so a detour across it is two framings apart, not one move made
    in two (07-B 4:43, its "Part 2" card: out to 1.72x before it, back in after). The last line's end, the middle of
    the gap and the next line's start (edit s); the plan holds no card of its own, its overlay round does, and the
    planner and the precheck run before one is timed."""
    import re
    ls = sorted((n for n in narration or [] if isinstance(n, dict) and isinstance(n.get("start"), (int, float))),
                key=lambda n: n["start"])
    part = lambda n: (re.match(r"(p\d+)\.", str(n.get("step") or "")) or [None, None])[1]
    out = []
    for a, b in zip(ls, ls[1:]):
        if part(a) and part(b) and part(a) != part(b):
            e = a["start"] + (a.get("length") or 0.0)
            out += [e, (e + b["start"]) / 2, b["start"]]
    return out


def one_move(keys, cut_times, guards, notes, fps=30.0, W=1920, H=1080, named=(), rest=None, pan_s=0.5, ramp_s=0.6,
             lines=None):
    """R569 in the planner (David, 2026-11-14: "Really, there should only be one movement there, not two
    movements"): each pair one_move_pairs finds becomes one move from the first framing to the last, at one speed (one
    linear key pair).
      - Two legs back to back (a speed change, a pan run into a zoom) keep their time: the keys between go.
      - Otherwise the move takes fold_dur(first, last) (pan_s, ramp_s for a zoom, slowed to K6's fastest slide, 2 s at
        most; the whole span where that is shorter) and arrives when the last framing did; where a guard (`guards`:
        blip_guards' (t0, t1[, subject])) is in its way it goes earlier, a frame at a time, to the first leg's start;
        the first framing is held until it sets off and the last held after it.
    A merge must keep what the passes kept (_one_move_ok: no new move under a ring, a mark or a drop's hold, each
    guard's subject and each named beat (t, until, box, min_s) at its zoom floor still framed); a move R345 makes,
    one even 2 s can't slow to K6's slide, or one a guard blocks is left, with a note: pipeline.edit.r569 reports it.
    A detour whose far view held DETOUR_NEW_LINE_S while a new line came (`lines`, the narration's starts: `serves`)
    served that line and is never merged. Never across a title card (cut_times: the cards' starts and ends)."""
    out = [dict(k) for k in sorted(keys, key=lambda k: k["t"])]
    left = set()
    for _ in range(4 * len(out) + 8):
        pairs = [p for p in one_move_pairs(out, cut_times, fps, W, H, rest, lines)
                 if (p["kind"], p["t0"], p["t1"]) not in left and p["i1"] > p["i0"] + 1 and not p.get("serves")]
        if not pairs:
            break
        p = pairs[0]
        i0, i1 = p["i0"], p["i1"]
        a, c = out[i0], out[i1]
        tag = f"R569: {p['what']}"
        if p["gap"] < 1e-3 and p["kind"] == "speed" or (p["gap"] < 1e-3 and all(
                not _same(out[j], out[j + 1]) for j in range(i0, i1))):
            new = out[:i0 + 1] + out[i1:]
            why = _one_move_ok(out, new, a["t"], c["t"], guards, named, fps, W, H, (a["t"], c["t"]))
            if why is None:
                notes.append(f"{tag}; made one move {a['s']:.3g}x to {c['s']:.3g}x, {a['t']:.2f}s to {c['t']:.2f}s")
                out = _squash(new)
                continue
            left.add((p["kind"], p["t0"], p["t1"]))
            notes.append(f"{tag}; left: {why}")
            continue
        base = ramp_s if abs(math.log(c["s"] / a["s"])) >= math.log(1 + NUDGE_MAX_ZOOM) else pan_s
        d = fold_dur(a, c, base)
        span = c["t"] - a["t"]
        if d is None:
            left.add((p["kind"], p["t0"], p["t1"]))
            notes.append(f"{tag}; left: even {PAN_SLOW_MAX_S:g} s would slide the picture faster than K6's fastest")
            continue
        d = min(d, span)
        done, why = False, "no room"
        n = int(math.floor((span - d) * fps + 1e-6))
        for j in range(n + 1):
            t1 = c["t"] - j / fps
            t0 = t1 - d
            if j == n:
                t0, t1 = a["t"], a["t"] + d
            new = (out[:i0 + 1] + ([dict(a, t=round(t0, 4))] if t0 > a["t"] + 1e-3 else [])
                   + [dict(c, t=round(t1, 4))] + ([dict(c)] if t1 < c["t"] - 1e-3 else []) + out[i1 + 1:])
            why = _one_move_ok(out, new, t0, t1, guards, named, fps, W, H, (a["t"], c["t"]))
            if why is None:
                notes.append(f"{tag}; made one move {a['s']:.3g}x to {c['s']:.3g}x, {t0:.2f}s to {t1:.2f}s")
                out = _squash(new)
                done = True
                break
        if not done:
            left.add((p["kind"], p["t0"], p["t1"]))
            notes.append(f"{tag}; left: {why}")
    return out


def last_move(keys, t0, box, notes, W=1920, H=1080, what="the whole view", step=""):
    """R610 (David, 2026-11-16, 02-B: "zoom out to show the entire visualization, and then that would be the last zoom
    of the screen capture"): the body's last camera move is the one zoom out to the whole finished view, and nothing
    moves after it. Opt-in, a step's whole with "last": true (pipeline.edit.plan): from the first key at or after
    that whole's start (t0, less a frame or two) whose view holds its box, the camera stays where it is, so every
    later key is dropped (a pointer parked on the status bar after the last line, a rest after it: no move). A whole
    the camera never frames from t0 on (R565 gave it up, a full frame took its place) changes nothing, and is said."""
    j = next((i for i, k in enumerate(keys) if k["t"] >= t0 - 0.07 and _holds(k, box, 4.0, W, H)), None)
    tag = f"{step + ': ' if step else ''}R610"
    if j is None:
        notes.append(f"{tag}: {what} is never framed whole from {t0:.2f}s on, so the camera's moves after it stay "
                     "(its whole isn't the last move)")
        return keys
    later = [k for k in keys[j + 1:] if not _same(k, keys[j])]
    if not later:
        return keys
    notes.append(f"{tag}: the camera stays on {what} from {keys[j]['t']:.2f}s to the end, the body's last move; "
                 f"{len(keys) - j - 1} later key(s) dropped (to {later[-1]['s']:.3g}x by {later[-1]['t']:.2f}s)")
    return keys[:j + 1]
