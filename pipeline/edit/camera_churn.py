"""R509's churn: the camera zooming in and out again and again in a short stretch (David, Tableau Journey 1 review of
2026-11-07, Dashboard r13 01:49 to 02:20: "a little bit of whiplash through this section"; agent "checks", batch of
2026-11-09, research/reviews/tj1_david_20261107b/batch/checks/PROGRESS.md).

What the camera did there (layers_r10, MP4 = plan + 29.67 s): 02:05.2 in to 2.4x on the map's title menu (3.2 s),
02:08.9 out to 1.46x for the map's result (2.0 s), 02:11.4 in to 2.2x on the bar chart's title (0.5 s), 02:12.5 out to
1.645x "so its box stays on screen" (1.7 s), 02:14.8 in to 2.4x on its menu (2.8 s), 02:18.0 out to 1.62x for the
bars' result (1.8 s), 02:20.3 out to full: seven zooms in 15.7 s, five changes of direction.

Why it passed: camera.no_bounce and no_blip look at one shot between two others (four keyframes). The 1.46x between
the two title menus doesn't qualify (its neighbours' views don't overlap: R509 needs a shared view); the 2.2x blip and
the 1.645x after it do, but both were kept because the title's text needs the closer shot to reach the phone floor
(K7, K11: the floor wins). camera.whiplash reported both ("whiplash kept at 102.3s", "102.8s") into the plan's notes
only, where no check reads them; check_zoom_back (K15) listed the blip ("R509's blip": listed, not failed); and the
zoom changes a minute R509 names are over the whole video (9.7 for Dashboard r13), which a 15 s burst doesn't move.

So this measures the burst itself: CHURN_REVERSALS changes of zoom direction among zoom moves starting within
CHURN_WINDOW_S (R509's own example: Map round 3's 01:33 to 01:42, "four zooms in 10 s"). On the nine Tableau Journey 1
round 2s and module 04 drafts the most is 2 (04-A 00:51 and 03:03, 04-C 02:46, 03-C 02:13); Dashboard's 02:05 has 4.
"""
import math

CHURN_WINDOW_S = 10.0       # R509: a stretch this long
CHURN_REVERSALS = 3         # with this many changes of zoom direction (four zooms in, out, in, out) is whiplash
ZOOM_MIN = 0.05             # a zoom: its scale changes by at least this (log), as checks_r52x.ZOOM_MIN


def zoom_moves(plan):
    """The camera's zoom moves (checks_r52x.camera_moves with a direction, scale changing by ZOOM_MIN or more)."""
    from pipeline.edit import checks_r52x as r52
    return [m for m in r52.camera_moves(plan.get("camera"))
            if m["dir"] and abs(math.log(m["k1"]["s"] / m["k0"]["s"])) >= ZOOM_MIN]


def churn(plan, window=CHURN_WINDOW_S, reversals=CHURN_REVERSALS):
    """[{t0, t1 (edit s), moves, reversals, scales}]: stretches where the zoom moves starting within `window` of one
    change direction `reversals` times or more, overlapping windows joined into one stretch."""
    mv = zoom_moves(plan)
    spans = []
    for i, m in enumerate(mv):
        grp = [x for x in mv[i:] if x["t0"] < m["t0"] + window]
        rev = sum(1 for a, b in zip(grp, grp[1:]) if a["dir"] != b["dir"])
        if rev < reversals:
            continue
        if spans and grp[0]["t0"] <= spans[-1]["t1"] + 1e-6:
            last = spans[-1]
            last["grp"] = last["grp"] + [x for x in grp if x["t0"] > last["grp"][-1]["t0"] + 1e-6]
            last["t1"] = last["grp"][-1]["t1"]
        else:
            spans.append({"t0": grp[0]["t0"], "t1": grp[-1]["t1"], "grp": grp})
    out = []
    for sp in spans:
        g = sp["grp"]
        out.append({"t0": round(sp["t0"], 3), "t1": round(sp["t1"], 3), "moves": len(g),
                    "reversals": sum(1 for a, b in zip(g, g[1:]) if a["dir"] != b["dir"]),
                    "scales": [round(g[0]["k0"]["s"], 3)] + [round(x["k1"]["s"], 3) for x in g]})
    return out


STUTTER_REST_S = 1.0        # K6 (David 2026-11-09 14:08, 04-A r2 03:11: "two zooms in two seconds into the Filters
                             # shelf ... That just needs to be one zoom"): two zooms the same way with under this at
                             # rest between are one zoom made in two


def stutters(plan, rest=STUTTER_REST_S):
    """K6's stutter: [{t0, t1 (edit s), rest (s), dir, scales}] for each pair of zoom moves in a row (zoom_moves: a
    pan is not a zoom, and a pan between them counts in the time between) that go the same way with under `rest` s
    from the first's end to the second's start. camera_moves already joins a zoom that runs on without a hold; this
    is the one that stops short (04-A r2 155.20 to 155.80 s in to 1.19x, 0.24 s still, then in to 2.2x)."""
    mv = zoom_moves(plan)
    out = []
    for a, b in zip(mv, mv[1:]):
        gap = b["t0"] - a["t1"]
        if a["dir"] == b["dir"] and gap < rest - 1e-6:
            out.append({"t0": round(a["t0"], 3), "t1": round(b["t1"], 3), "rest": round(max(0.0, gap), 3),
                        "dir": a["dir"], "scales": [round(a["k0"]["s"], 3), round(a["k1"]["s"], 3),
                                                    round(b["k1"]["s"], 3)]})
    return out


def kept(plan):
    """camera.whiplash's report on the plan's keyframes: what the planner's passes kept (the plan's "whiplash kept"
    notes), as (t, text)."""
    from pipeline.edit import camera as cam
    keys = sorted(plan.get("camera") or [], key=lambda k: k["t"])
    return cam.whiplash(keys, plan["width"], plan["height"])
