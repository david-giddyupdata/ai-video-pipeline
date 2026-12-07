"""R532's camera measure (VIDEO_RULES F1, under K7 and K11; agent "checks", batch of 2026-11-09): at each rest of the
camera, the subject's share of the frame against what the phone floor needs. Listing only, worst first.

A rest: the camera held still (same keyframe) for REST_MIN_S or longer. Its subject, from the plan alone (no OCR):
  - a result shown whole (the plan's `wholes` up then): their union. F1's measure is the picture's: its size on screen
    against the largest that fits title-safe (space.fit_scale; zoom.safe_px), and the camera's own limit (zoom.max):
    `fill` 1.0 is as large as it can be; under space.FIT_LIST (0.8) is listed: space the result could use.
  - else what the lines then name or click: the marks drawn then (their boxes), the clicks then (CLICK_BOX_PX around
    the point) and the steps' `zoom.on` boxes, with the same `fill`, and `floor`: the rest's zoom against zoom.level,
    the rest zoom chosen so a name reaches named_floor_px (K7: "at the camera's rest too"; K11's 20 px), 1.0 at it
    (R565: a desktop app's measured rest, zoom.rest, where the plan records one).
    Listed where fill is under FIT_LIST and floor under FLOOR_LIST: the camera rests wider than the floor's zoom
    although what the lines name would fit closer (the measured K7 fail stays the named check's, by OCR).
A rest with neither (a line about nothing in particular) has no subject and isn't listed. Times are edit seconds.

    python -X utf8 -m pipeline.edit.space_camera <edit_plan.json> [--all]
"""
import json
import sys
from pathlib import Path

REST_MIN_S = 0.5        # a hold this long or longer is a rest (a shorter one is a move going by)
CLICK_BOX_PX = 24       # a click's subject: this many recording px around its point (a control's label)
FLOOR_LIST = 0.98       # the rest's zoom under this share of the floor's (zoom.level) is listed


def _union(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def _overlaps(a0, a1, b0, b1, need=0.3):
    return min(a1, b1) - max(a0, b0) >= min(need, (a1 - a0) * 0.5)


def rests(keys, end):
    """[(t0, t1, key)]: the camera's holds of REST_MIN_S or longer (the last key holds to `end`)."""
    keys = sorted(keys or [], key=lambda k: k["t"])
    out = []
    for j, k in enumerate(keys):
        t1 = keys[j + 1]["t"] if j + 1 < len(keys) else end
        nxt = keys[j + 1] if j + 1 < len(keys) else k
        if (k["s"], k["x"], k["y"]) == (nxt["s"], nxt["x"], nxt["y"]) and t1 - k["t"] >= REST_MIN_S:
            if out and abs(out[-1][1] - k["t"]) < 1e-3 and out[-1][2] is not None and \
                    (out[-1][2]["s"], out[-1][2]["x"], out[-1][2]["y"]) == (k["s"], k["x"], k["y"]):
                out[-1] = (out[-1][0], t1, k)
            else:
                out.append((k["t"], t1, k))
    return out


def _on_screen(box, k, W, H):
    from pipeline.edit import camera as cam
    v = cam.view_of(k, W, H)
    s = k["s"]
    return ((box[0] - v[0]) * s, (box[1] - v[1]) * s, (box[2] - v[0]) * s, (box[3] - v[1]) * s)


def measure(plan, steps_by_id=None):
    """[{t0, t1, s, kind ("whole" / "named"), subject (recording px), what, fill, floor, share, listed}], worst
    first (by fill: under 1.0 is space the subject could have; share: its part of the whole frame on screen)."""
    from pipeline.edit import space
    W, H = plan["width"], plan["height"]
    z = (plan.get("settings") or {}).get("zoom") or {}
    safe = z.get("safe_px") or {"left": 96, "top": 54, "right": 96, "bottom": 192}
    free = (safe["left"], safe["top"], W - safe["right"], H - safe["bottom"])
    level, zmax = z.get("level") or 1.35, z.get("max") or 3.0
    level = z.get("rest") or level                      # R565: a desktop app's rest zoom (pipeline.edit.zoom, the
    # switch on: the plan's settings record it) is the floor's zoom, not the closer shots' level
    steps_by_id = steps_by_id or {}
    wholes = plan.get("wholes") or []
    marks = (plan.get("marks") or {}).get("layers") or []
    clicks = (plan.get("cursor") or {}).get("clicks") or []
    lines = plan.get("narration") or []
    out = []
    for t0, t1, k in rests(plan.get("camera"), plan.get("duration_s") or 0):
        up = [w for w in wholes if _overlaps(t0, t1, w["t0"], w["until"] if isinstance(w.get("until"), (int, float))
                                             else w["t1"])]
        if up:
            kind, boxes = "whole", [tuple(w["box"]) for w in up]
            what = "; ".join(sorted({f"{w['step']}: {w.get('what') or 'whole'}" for w in up}))
        else:
            kind, boxes, names = "named", [], set()
            for m in marks:
                if _overlaps(t0, t1, m["draw0"], m["fade1"]):
                    boxes.append((min(m["from"]["x"], m["to"]["x"]), min(m["from"]["y"], m["to"]["y"]),
                                  max(m["from"]["x"], m["to"]["x"]), max(m["from"]["y"], m["to"]["y"])))
                    names.add(f"{m['step']} {m['kind']}")
            for c in clicks:
                if t0 - 1e-6 <= c["t"] < t1:
                    p = c["at"]
                    boxes.append((p["x"] - CLICK_BOX_PX, p["y"] - CLICK_BOX_PX, p["x"] + CLICK_BOX_PX,
                                  p["y"] + CLICK_BOX_PX))
                    names.add(f"{c['step']} click")
            for n in lines:
                if _overlaps(t0, t1, n["start"], n["start"] + n["length"]):
                    on = ((steps_by_id.get(n["step"]) or {}).get("zoom") or {}).get("on") or {}
                    if on.get("box"):
                        boxes.append(tuple(on["box"]))
                        names.add(f"{n['step']} zoom.on")
            what = ", ".join(sorted(names))
        if not boxes:
            continue
        subj = _union(boxes)
        sb = _on_screen(subj, k, W, H)
        f = space.fit_scale(sb, free)
        fill = round(max(f["scale"], k["s"] / zmax), 3)       # zoom.max: as far as the camera can go
        clip = (max(0, sb[0]), max(0, sb[1]), min(W, sb[2]), min(H, sb[3]))
        share = max(0.0, (clip[2] - clip[0])) * max(0.0, (clip[3] - clip[1])) / float(W * H)
        floor = round(k["s"] / level, 3) if kind == "named" else None
        out.append({"t0": round(t0, 3), "t1": round(t1, 3), "s": k["s"], "kind": kind,
                    "subject": [round(v) for v in subj], "what": what, "fill": fill, "floor": floor,
                    "share": round(share, 3),
                    "listed": fill < space.FIT_LIST and (kind == "whole" or floor < FLOOR_LIST)})
    return sorted(out, key=lambda r: (r["fill"], r["floor"] or 9))


if __name__ == "__main__":
    pp = Path(sys.argv[1])
    plan = json.loads(pp.read_text(encoding="utf-8"))
    rows = measure(plan)
    for r in rows if "--all" in sys.argv else [r for r in rows if r["listed"]]:
        print(json.dumps(r))
