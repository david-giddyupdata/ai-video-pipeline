"""R569: one camera move between two framings (David, 2026-11-14; amends K6 and R524, whose checks missed a pan
followed by a zoom).

"Really, there should only be one movement there, not two movements." No pan then zoom (or zoom then pan) within a
second of each other, no zoom out and back in, no slow start then a fast finish (a move whose speed changes 2x or more
partway), no detour out and back: the camera goes from one framing to the next in one move at one speed. His
instances (frames of the finals he watched, 30 fps): 07-A 4100 to 4216, 6485 to 6500, 7185 to 7231, 11344 to 11360,
15185 to 15260, 15560 to 15680, 18080 to 18150, 18485 to 18500; 07-C 2590 to 2635, 3465 to 3495, 4750 to 4850
(research/reviews/tj1_david_20261114/REVIEW.md).

Measured on the plan's camera keys (camera.one_move_pairs, the measure the planner's camera.one_move merges by): each
leg's kind (a zoom: its scale changes 5% or more, else a pan), its speed (a zoom's log scale a second, a pan's
step_px a second, clamped as the renderer clamps), its centre's move, and the still between two legs. A leg R302 calls
a nudge, a change inside 1.5 frames (a picture cut's, or K17's snap) and two legs with a picture cut between them are
not counted, nor two zooms the same way (K6's zoom_stutter), nor R345's out to rest and back in (too_far).

    python -m pipeline.edit.r569 <plan.json> [--offset=<s>] [--layers=<overlay round>/cards.json] [--json=<out>]

prints each finding with its plan time and, given the offset (final time = plan time + offset), its final time and
frame. A finding is {check: one_move, rule: R569, t (plan s), tc, what, kind, t1, stop, ...}; every kind stops the
round (David's words: "one move"), except a detour whose far view held DETOUR_NEW_LINE_S (1.5 s) or more while a new
line came to name the next target (05-A 4:39.7: out to the whole table for "Let's compare the columns", then in; the
planner leaves these too) and a pan the frame's edge eases (the planner can't merge one key pair): both listed.
"""
import json
import sys
from pathlib import Path

from pipeline.edit import camera as cam

STOPS = {"pan_zoom": True, "speed": True, "detour": True}


def finding(check, rule, t, what, **more):
    from pipeline.edit.checks import finding as f
    return f(check, rule, t, what, **more)


def _cuts(plan, layers=None):
    """The title cards' and full-frame overlays' starts, middles and ends (edit s), and each part's boundary in the
    narration (camera.part_cuts: its chapter card, where no overlay round is given): another picture between two legs
    parts them (07-B 4:43: out to 1.72x, the "Part 2" chapter card, back in). A jump cut in the recording doesn't (the
    same screen either side: 07-A item 12's legs straddle one); a camera change on any cut is inside 1.5 frames and
    parts the moves by itself. layers: an overlay round's layers (t0, t1 edit s, layout), checks.full_frame's."""
    from pipeline.edit.checks import full_frame
    spans = [(s["t"], s["t"] + s.get("dur", 0.0)) for s in plan.get("segments") or [] if s.get("card")]
    spans += [(ly["t0"], ly["t1"] + (ly.get("exit_s") or 0.0)) for ly in layers or ()
              if full_frame(ly) and ly.get("t0") is not None and ly.get("t1") is not None]
    return sorted({t for a, b in spans for t in (a, (a + b) / 2, b)} | set(cam.part_cuts(plan.get("narration"))))
    #                                                      (a part's chapter card, with no overlay round: the precheck)


def layers_of(path):
    """An overlay round's layers from its cards.json ([{layer, review}]) or a plain list of layers."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    d = d.get("layers") or d.get("cards") or [] if isinstance(d, dict) else d
    return [x.get("layer", x) for x in d]


def check(plan, layers=None):
    """R569 on a plan: [finding] for each pair of camera legs that should be one move (camera.one_move_pairs), with
    the planner's own R569 note on it where it left one (a guard blocked the merge). layers: the overlay round's
    layers, for its full-frame chapter cards (a pair with one between is not counted)."""
    W, H, fps = plan["width"], plan["height"], plan.get("fps", 30)
    keys = sorted(plan.get("camera") or [], key=lambda k: k["t"])
    z = (plan.get("settings") or {}).get("zoom") or {}
    lines = [n["start"] for n in plan.get("narration") or []]
    pairs = cam.one_move_pairs(keys, _cuts(plan, layers), fps, W, H, z.get("far_rest") or z.get("level"), lines)
    left = [n for n in plan.get("notes") or [] if n.startswith("R569:") and "; left:" in n]
    out = []
    for p in pairs:
        eased = p["kind"] == "speed" and p["i1"] == p["i0"] + 1
        why = next((n.split("; left: ", 1)[1] for n in left if f"{p['t0']:.2f}s" in n), None)
        held = p["kind"] == "detour" and bool(why) and "guard" in why   # (Fable 2026-11-14 M1) the view between holds
        #   a click's ring, a mark being drawn or a drop's hold that one move would lose or move under: it served that
        what = (p["what"] + ("; a new line names the next target, the far view held "
                             f"{p['gap']:.1f} s for it: listed" if p.get("serves") else "")
                + (f" (the planner left it: {why})" if why else "")
                + ("; the view between served that click, mark or drop: listed" if held else "") + " (R569)")
        stop = False if eased or p.get("serves") or held else STOPS[p["kind"]]
        out.append(finding("one_move", "R569" if stop else "R569 listed", p["t0"], what, kind=p["kind"],
                           t1=p["t1"], gap=p["gap"], s0=p["s0"], s1=p["s1"], stop=stop, new_line=p.get("new_line"),
                           **{k: p[k] for k in ("ratio", "share") if k in p}))
    return out


def precheck(plan, layers=None):
    """R569 in the round's precheck (round_lints.precheck_lints' shape: kind, rule, tc, t, step, stop, fix, what):
    each check() finding, a stop unless listed. A fault of its own is a stop ("R569 not run"), never a crash."""
    from pipeline.edit.r558 import round_tc
    fps = round(plan.get("fps") or 30)
    lines = [(n["start"], n["start"] + n.get("length", 0.0), n.get("step")) for n in plan.get("narration") or []
             if isinstance(n, dict) and isinstance(n.get("start"), (int, float))]
    step_at = lambda t: next((sid for a, b, sid in lines if a - 0.05 <= t <= b), None)
    try:
        return [{"kind": "r569", "rule": f["rule"], "tc": round_tc(f["t"], fps), "t": f["t"], "step": step_at(f["t"]),
                 "stop": f["stop"], "what": f["what"],
                 "fix": ("re-plan (camera.one_move merges it); where its note says a guard left it, move the beat or "
                         "the mark that needs the view between, in the step's data") if f["stop"] else None}
                for f in check(plan, layers)]
    except Exception as e:                               # noqa: BLE001 (a stop: never a silent pass, Fable S7)
        return [{"kind": "r569", "rule": "R569 not run", "tc": None, "t": None, "step": None,
                 "fix": "measure it again (pipeline.edit.r569)", "stop": True,
                 "what": f"R569 check not run: {type(e).__name__}: {str(e)[-200:]}"}]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    off = next((float(a.split("=", 1)[1]) for a in argv if a.startswith("--offset=")), None)
    out_json = next((a.split("=", 1)[1] for a in argv if a.startswith("--json=")), None)
    lay = next((a.split("=", 1)[1] for a in argv if a.startswith("--layers=")), None)
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    plan = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    fps = plan.get("fps", 30)
    fs = check(plan, layers_of(lay) if lay else None)
    for f in fs:
        if off is not None:
            ft0, ft1 = f["t"] + off, f["t1"] + off
            f["final_t"], f["final_frames"] = round(ft0, 3), [round(ft0 * fps), round(ft1 * fps)]
        at = f"plan {f['t']:.2f}s to {f['t1']:.2f}s"
        if off is not None:
            m, s = divmod(f["final_t"], 60)
            at += f" | final {int(m)}:{s:05.2f}, frames {f['final_frames'][0]} to {f['final_frames'][1]}"
        print(f"{'STOP' if f['stop'] else 'list'} {f['kind']:<8} {at}: {f['what']}")
    print(f"{len(fs)} finding(s), {sum(1 for f in fs if f['stop'])} stop(s) (R569)")
    if out_json:
        Path(out_json).write_text(json.dumps(fs, indent=1), encoding="utf-8")
    return 1 if any(f["stop"] for f in fs) else 0


if __name__ == "__main__":
    sys.exit(main())
