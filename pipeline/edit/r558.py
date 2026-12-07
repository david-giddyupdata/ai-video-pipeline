"""R558's two measured checks on a round's MP4 (VIDEO_RULES X11, K17), and the plan-side check behind K17.

  black   X11  the picture never goes black inside the video: frames whose mean grey (1/6 size) is under BLACK_MEAN
               for BLACK_MIN_RUN frames or more, or under BLACK_HARD for one, outside the intended fades (the logo
               outro's layer to the end, the first FADE_IN_FRAMES). 05-A r7's 3 s at 03:56.7 (frames 7103-7194).
  jumps   K17  a camera move runs smooth: inside each camera move of the main body (its plan's keys, padded by
               STALL_GAP frames of hold so a stall inside a move stays inside it), a frame that doesn't move
               (grey difference under STALL_DIFF of the move's median) followed by one that does (a stall then a
               jump), or a frame whose planned camera step is JUMP_RATIO times its neighbours' (a snap the plan made
               without a picture cut). 05-A r7 02:40.8 (frames 4843-4844), 05-C r3 02:12.2 (frames 3966-3967).
  snaps   K17  on the plan alone (no MP4): a camera change inside one frame where the picture doesn't cut
               (camera.no_snaps fixes them in the planner; this check is for plans built before it).

Each finding names its time on the video and its frames; `stops` is the list a round must clear.
"""
import json
import subprocess
from pathlib import Path

import math

import numpy as np

SCAN_W, SCAN_H = 320, 180           # the scan's size: a 1080p frame at 1/6 each way, grey
BLACK_MEAN = 20.0                   # grey levels: a frame this dark on average is black (05-A's held 6.7 under a
BLACK_HARD = 8.0                    # caption, then 0.0); one frame this dark is enough
BLACK_MIN_RUN = 2                   # frames: a run of BLACK_MEAN this long stops
FADE_IN_FRAMES = 3                  # the video's own first frames may rise from black
STALL_GAP = 3                       # frames of hold inside a move that keep it one move (05-A's stall was 1)
STALL_DIFF = 0.05                   # a frame under this share of the move's median difference didn't move
STALL_ABS = 0.05                    # ... and under this many grey levels
RESUME_SHARE = 0.4                  # the frame after a stall moving at least this share of the move's median
RESUME_ABS = 1.0                    # ... and at least this many grey levels: a jump
MOVE_MIN_PX = 0.5                   # px a frame's view must move (planned) to count as a moving frame
MOVE_MIN_MEDIAN = 1.0               # grey levels: a move whose picture changes less (a card over it, a blank page)
                                    # shows no jump to check (02-D, 03-A, 03-B's passed previews: 0.0 to 0.6)
JUMP_RATIO = 4.0                    # a planned camera step this many times the move's median step is a snap
JUMP_MIN_PX = 30.0                  # ... and at least this many px


def tc(f, fps):
    s = f / fps
    return f"{int(s // 60):02d}:{s % 60:04.1f}"


def scan(mp4, w=SCAN_W, h=SCAN_H):
    """Mean grey and mean absolute grey difference to the frame before, every frame of the MP4."""
    lum, dif, _ = scan_rc(mp4, w, h)
    return lum, dif


def scan_rc(mp4, w=SCAN_W, h=SCAN_H):
    """scan, with ffmpeg's return code (non-zero: the MP4 couldn't be read to its end)."""
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(mp4), "-an", "-vf",
                          f"scale={w}:{h}:flags=area,format=gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL)
    lum, dif, prev = [], [], None
    while True:
        b = p.stdout.read(w * h)
        if len(b) < w * h:
            break
        f = np.frombuffer(b, np.uint8).astype(np.int16)
        lum.append(float(f.mean()))
        dif.append(0.0 if prev is None else float(np.abs(f - prev).mean()))
        prev = f
    p.stdout.close()
    rc = p.wait()
    return np.array(lum), np.array(dif), rc


def probe(mp4):
    """(fps, frame count in the container's header or None) of a video's first stream; (None, None) unreadable."""
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=r_frame_rate,nb_frames", "-of", "json", str(mp4)],
                           capture_output=True, text=True, timeout=60)
        st = (json.loads(r.stdout or "{}").get("streams") or [{}])[0]
        n, d = (st.get("r_frame_rate") or "0/1").split("/")
        fps = float(n) / float(d) if float(d) else None
        nb = int(st["nb_frames"]) if str(st.get("nb_frames", "")).isdigit() else None
        return (fps or None), nb
    except Exception:                                    # noqa: BLE001
        return None, None


def _runs(mask):
    out, i, n = [], 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j < n and mask[j]:
                j += 1
            out.append((i, j - 1))
            i = j
        else:
            i += 1
    return out


def fades(props):
    """Frame ranges where black is intended: the video's first frames and the logo outro to the end."""
    n = props["durationInFrames"]
    out = [(0, FADE_IN_FRAMES - 1)]
    for ly in props.get("layers") or []:
        if "logo outro" in (ly.get("name") or "").lower():
            out.append((ly["from"], n - 1))
    return out


def check_black(lum, props, fps=None):
    """X11: black runs outside the intended fades."""
    fps = fps or props["fps"]
    ok_ranges = fades(props)
    stops = []
    for a, b in _runs(lum < BLACK_MEAN):
        if b - a + 1 < BLACK_MIN_RUN and lum[a:b + 1].min() >= BLACK_HARD:
            continue
        if any(x <= a and b <= y for x, y in ok_ranges):
            continue
        stops.append({"rule": "X11 (R558)", "a": int(a), "b": int(b), "from": tc(a, fps), "to": tc(b + 1, fps),
                      "seconds": round((b - a + 1) / fps, 2), "darkest": round(float(lum[a:b + 1].min()), 1),
                      "what": f"black {tc(a, fps)} to {tc(b + 1, fps)} ({(b - a + 1) / fps:.1f} s, frames {a}-{b})"})
    return stops


LAMBDA_BLACK_MAX_FRAMES = 2         # build 4a: a Lambda chunk boundary's dropped frame (05-A r2: frame 1525 = 25 x 61)


def lambda_chunk_black(chk, render_info, stop_checks=None):
    """Build 4a: why a final's picture should be rendered once more on Lambda, or None. Only when the render was
    Lambda's (render_info: render.json, or render_picture's extra: renderer "lambda", frames_per_lambda), R558 is the
    one stop check that failed (stop_checks: final_remotion.STOP_CHECKS), and each of its stops is a black run of at
    most LAMBDA_BLACK_MAX_FRAMES touching a chunk boundary (a frame of it within one of a multiple of
    frames_per_lambda): no jump, nothing unread. 05-A r2's frame 1525 (25 x 61) black; r1's render of the same span
    clean, and the re-render too."""
    info = render_info or {}
    fpl = info.get("frames_per_lambda") or (info.get("lambda") or {}).get("frames_per_lambda")
    if info.get("renderer") != "lambda" or not fpl:
        return None
    stop_checks = stop_checks or ("mix", "scan", "privacy", "r558", "s4")
    failed = [k for k in stop_checks if not (chk.get(k) or {}).get("ok", True)]
    r = chk.get("r558") or {}
    if failed != ["r558"] or r.get("jumps") or r.get("read") or not r.get("black"):
        return None
    for b in r["black"]:
        a_, b_ = int(b["a"]), int(b["b"])
        near = any(min(abs(f - round(f / fpl) * fpl), abs(f + 1 - round((f + 1) / fpl) * fpl)) <= 1
                   for f in range(a_, b_ + 1))
        if b_ - a_ + 1 > LAMBDA_BLACK_MAX_FRAMES or not near:
            return None
    return ("R558's only stop is black on a Lambda chunk boundary (" + "; ".join(
        f"frames {b['a']}-{b['b']}" for b in r["black"]) + f", {fpl} frames a Lambda)")


def _view(c, W, H):
    s = c["s"]
    hw, hh = W / (2 * s), H / (2 * s)
    x = min(max(c["x"], hw), W - hw)
    y = min(max(c["y"], hh), H - hh)
    return s, x, y


def cam_at(keys, t, W, H):
    """remotion/src/camera.ts cameraAt: linear between keys, clamped."""
    if not keys:
        return 1.0, W / 2, H / 2
    if t <= keys[0]["t"]:
        return _view(keys[0], W, H)
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            u = (t - a["t"]) / (b["t"] - a["t"]) if b["t"] > a["t"] else 1
            return _view({k: a[k] + (b[k] - a[k]) * u for k in ("s", "x", "y")}, W, H)
    return _view(keys[-1], W, H)


def step_px(v0, v1, W, H):
    """Screen px the picture moves between two views (s, x, y): camera.step_px, the one measure of a camera step."""
    from pipeline.edit import camera as cam
    return cam.step_px(dict(zip("sxy", v0)), dict(zip("sxy", v1)), W, H)


def picture_cuts(segs, fps):
    """Body frames where the recording's picture cuts (a cut or a card, not R128's still cut)."""
    out = set()
    for prev, s in zip(segs, segs[1:]):
        if (s["type"] == "clip" and (prev["type"] == "hold" or s.get("transition_in") == "cut")) or s.get("card"):
            if not s.get("still_cut"):
                out.add(round(s["t"] * fps))
    return out


def planned_views(plan, n_body):
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    keys = plan.get("camera") or []
    return [cam_at(keys, f / fps, W, H) for f in range(n_body)]


def planned_motion(plan, n_body, views=None):
    """Per body frame: the planned camera step (px) from the frame before."""
    W, H = plan["width"], plan["height"]
    views = views or planned_views(plan, n_body)
    m = np.zeros(n_body)
    for f in range(1, n_body):
        m[f] = step_px(views[f - 1], views[f], W, H)
    return m


def same_way(views, f0, f1):
    """Whether the camera's step into frame f0 and its step into frame f1 go the same way: the zoom the same sign,
    or (no zoom on either) the centre's moves pointing within 90 degrees. A move that turns back at its apex (in,
    then straight out: 02-B take03 00:54.4) stops for a frame by nature; that's a bounce, not K17's jump."""
    a = [v1 - v0 for v0, v1 in zip(views[f0 - 1], views[f0])]
    b = [v1 - v0 for v0, v1 in zip(views[f1 - 1], views[f1])]
    from pipeline.edit.camera import ZOOM_WAY_MIN       # build 4a (3c's F4): a zoom wobble doesn't decide the way
    if abs(a[0]) > ZOOM_WAY_MIN and abs(b[0]) > ZOOM_WAY_MIN:
        return a[0] * b[0] > 0
    return a[1] * b[1] + a[2] * b[2] > 0


def is_snap_frame(m, f, views=None, planned=()):
    """Body frame f's planned step is a snap: at least JUMP_MIN_PX and JUMP_RATIO times a neighbour's step that goes
    the same way (loop build 3b: not the whole move's median, so a slow pan joined straight to a quick zoom is no
    snap; 3c: with `views`, a neighbour going the other way excuses nothing), or f is one of `planned`, the frames a
    planned snap (camera.snap_px on the keys) spans: one split over two frames off the frame grid shows as two
    halves, each the other's neighbour (loop build 3c, N3)."""
    if f <= 0 or f >= len(m):
        return False
    if f in planned:
        return True
    nb = [m[g] for g in (f - 1, f + 1) if 0 < g < len(m) and (views is None or same_way(views, f, g))]
    return m[f] >= max(JUMP_MIN_PX, JUMP_RATIO * max(nb, default=0.0))


def snap_frames(plan, n_body):
    """Body frames a planned snap spans (camera.snap_px on the plan's keys, off a picture cut): the frames whose step
    from the frame before falls inside the snap's two keys."""
    from pipeline.edit import camera as cam
    fps = plan["fps"]
    out = set()
    for s in check_snaps(plan):
        i = s["i"]
        k0, k1 = plan["camera"][i - 1], plan["camera"][i]
        out |= {f for f in range(math.floor(k0["t"] * fps + 1e-6) + 1, math.ceil(k1["t"] * fps - 1e-6) + 1)   # 3c's
                if 0 < f < n_body}                       # F7 (build 4a): 131.7 x 30 lands just under 3951
    return out


def moves(m, gap=STALL_GAP):
    """Body frame ranges of camera moves (moving frames, holds of up to `gap` frames inside one kept)."""
    out = []
    for a, b in _runs(m > MOVE_MIN_PX):
        if out and a - out[-1][1] - 1 <= gap:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


def check_jumps(dif, props):
    """K17 on the MP4: inside each camera move of the main body, a stall then a jump, or a planned snap."""
    body = props["body"]
    plan, at = body["plan"], body["at"]
    fps = plan["fps"]
    n_body = min(int(body["dur"]), len(dif) - at)
    views = planned_views(plan, n_body)
    m = planned_motion(plan, n_body, views)
    cuts = picture_cuts(plan.get("segments") or [], fps) | {0}   # the body comes in on a cut from the intro
    planned = snap_frames(plan, n_body)
    stops = []
    for a, b in moves(m):
        fa, fb = at + a, at + b
        seg = dif[fa:fb + 1]
        moving = [dif[at + f] for f in range(a, b + 1) if m[f] > MOVE_MIN_PX and f not in cuts]
        if not moving:
            continue
        med = float(np.median(moving))
        if med < MOVE_MIN_MEDIAN:
            continue
        mmed = float(np.median([m[f] for f in range(a, b + 1) if m[f] > MOVE_MIN_PX]))
        found = None
        for f in range(a + 1, b):                        # a stall then a jump, inside the move
            F = at + f
            if dif[F] < max(STALL_ABS, STALL_DIFF * med) and dif[F - 1] >= max(RESUME_ABS, RESUME_SHARE * med):
                k = F + 1
                while k <= fb and k - F <= STALL_GAP and dif[k] < max(STALL_ABS, STALL_DIFF * med):
                    k += 1
                snap = k - at < n_body and is_snap_frame(m, k - at, views, planned)
                if (k <= fb and dif[k] >= max(RESUME_ABS, RESUME_SHARE * med) and (k - at) not in cuts
                        and (snap or same_way(views, F - 1 - at, k - at))):
                    found = (F, k, f"a stall of {k - F} frame(s) then a jump ({dif[k]:.1f} grey levels, the "
                                   f"move's median {med:.1f})")
                    break
        if not found:                                    # a snap the plan made, with no picture cut there
            for f in range(a + 1, b + 1):
                if f in cuts or (f - 1) in cuts or (f + 1) in cuts:
                    continue
                if is_snap_frame(m, f, views, planned):
                    nb = max(m[f - 1], m[f + 1] if f + 1 < len(m) else 0.0)
                    found = (at + f - 1, at + f, f"the camera steps {m[f]:.0f} px in one frame (the frames either "
                                                 f"side {nb:.0f} px at most; the move's median {mmed:.0f} px) with no "
                                                 f"cut there")
                    break
        if found:
            F0, F1, why = found
            stops.append({"rule": "K17 (R558)", "a": int(F0), "b": int(F1), "move": [int(fa), int(fb)],
                          "at": tc(F0, fps), "what": f"jump in a camera move at {tc(F0, fps)} (frames {F0}-{F1}; "
                                                     f"the move {tc(fa, fps)} to {tc(fb + 1, fps)}): {why}"})
    return stops


def check_snaps(plan):
    """K17 on the plan: a camera change inside one frame where the picture doesn't cut (camera.snap_px: the same
    measure and threshold the planner's no_snaps uses)."""
    from pipeline.edit import camera as cam
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    keys = plan.get("camera") or []
    cuts = picture_cuts(plan.get("segments") or [], fps) | {0}   # the body comes in on a cut from the intro
    out = []
    for i in range(1, len(keys)):
        k0, k1 = keys[i - 1], keys[i]
        px = cam.snap_px(keys, i, fps, W, H)
        if not px or any(abs(round(k1["t"] * fps) - c) <= 1 for c in cuts):
            continue
        out.append({"rule": "K17 (R558)", "t": round(k1["t"], 3), "px": round(px), "i": i,
                    "what": f"camera snap at {k1['t']:.2f}s of the body: {k0['s']:.3g}x to {k1['s']:.3g}x "
                            f"({px:.0f} px in one frame) with no picture cut"})
    return out


def black_in_recording(run_dir, plan, w=160, h=90):
    """X11 before any render: the recording's black stretches (an OBS display capture that delivered black, 05-A
    take03's 212.8 to 215.9 s with no frame dropped) that the plan shows, in edit seconds: [(t0, t1, src0, src1)]."""
    src = Path(run_dir) / plan.get("video", "raw.mp4")
    lum, _ = scan(src, w, h)
    fps = probe(src)[0] or plan["fps"]                   # the recording's own frames (loop build 3b)
    runs = [(a / fps, (b + 1) / fps) for a, b in _runs(lum < BLACK_MEAN) if b - a + 1 >= BLACK_MIN_RUN]
    out = []
    for sg in plan.get("segments") or []:
        if sg["type"] == "clip":
            sp = sg.get("speed") or 1.0
            for a, b in runs:
                lo, hi = max(a, sg["src_in"]), min(b, sg["src_out"])
                if hi > lo:
                    out.append((round(sg["t"] + (lo - sg["src_in"]) / sp, 2), round(sg["t"] + (hi - sg["src_in"]) / sp, 2),
                                round(lo, 2), round(hi, 2)))
        elif sg["type"] == "hold" and "src_t" in sg:
            for a, b in runs:
                if a <= sg["src_t"] < b:
                    out.append((round(sg["t"], 2), round(sg["t"] + sg["dur"], 2), round(sg["src_t"], 2),
                                round(sg["src_t"], 2)))
    return out


def precheck(run_dir, plan):
    """R558 in the round's precheck (round_lints.precheck_lints): the plan's camera snaps off a cut and the
    recording's black that the plan shows, each a stop. A fault of its own is listed, never a crash."""
    found = []
    lines = [(n["start"], n["start"] + n["length"], n.get("step")) for n in plan.get("narration") or []
             if isinstance(n, dict) and isinstance(n.get("start"), (int, float))
             and isinstance(n.get("length"), (int, float))]   # an item missing a field is skipped (loop build 3b)
    step_at = lambda t: next((sid for a, b, sid in lines if a - 0.05 <= t <= b), None)
    fps = round(plan.get("fps") or 30)
    try:
        for sn in check_snaps(plan):
            found.append({"kind": "r558", "rule": "K17 (R558)", "tc": round_tc(sn["t"], fps), "t": sn["t"], "step": step_at(sn["t"]), "stop": True,
                          "fix": "re-plan with camera.no_snaps (loop build 3), or move the beat that asks for the "
                                 "second view", "what": sn["what"]})
        for t0, t1, a, b in black_in_recording(run_dir, plan):
            found.append({"kind": "r558", "rule": "X11 (R558)", "tc": round_tc(t0, fps), "t": t0, "step": step_at(t0), "stop": True,
                          "fix": "cut the black stretch out of the plan (a hold on the frame before, or drop the "
                                 "footage) or retake the step",
                          "what": f"the recording is black {a:.2f} to {b:.2f} s, shown at {t0:.2f} to {t1:.2f} s "
                                  f"of the body"})
    except Exception as e:                               # noqa: BLE001
        found.append({"kind": "r558", "rule": "R558 not run", "tc": None, "step": None, "fix": None, "stop": False,
                      "what": f"R558 precheck not run: {type(e).__name__}: {str(e)[-200:]}"})
    return found


def round_tc(t, fps=30):
    """A round finding's timecode, HH:MM:SS:FF (round_lints.tc's): plan-try and the round file read it as one (loop
    build 3c: a float here crashed plan-try on 05-A's black stretch)."""
    f = round(t * fps)
    return f"{f // (fps * 3600):02d}:{f // (fps * 60) % 60:02d}:{f // fps % 60:02d}:{f % fps:02d}"


FRAMES_SLACK = 0                    # frames the scan may differ from the props' durationInFrames


def mp4_key(mp4):
    """What ties a scan to its MP4: size, modified time (ns) and the container's frame count."""
    st = Path(mp4).stat()
    return np.array([st.st_size, st.st_mtime_ns, probe(mp4)[1] or -1], dtype=np.int64)


def check_mp4(mp4, props, cache=None):
    """Both checks on a round's MP4. cache: an .npz to keep (or reuse) the scan, reused only while the MP4's size,
    modified time and frame count are the ones it was made from and its frames are the props' (loop build 3b: a
    render into the same folder rescans). An MP4 ffmpeg can't read to its end, or one shorter or longer than the
    props' durationInFrames, stops."""
    key, lum, dif, rc = mp4_key(mp4), None, None, 0
    want = int(props["durationInFrames"])
    if cache and Path(cache).exists():
        try:
            d = np.load(cache)
            if "key" in d.files and np.array_equal(d["key"], key) and len(d["lum"]) == want:
                lum, dif = d["lum"], d["dif"]
        except Exception:                                # noqa: BLE001  a broken cache is rescanned
            lum = None
    if lum is None:
        lum, dif, rc = scan_rc(mp4)
        if cache and rc == 0:
            np.savez(cache, lum=lum, dif=dif, key=key)
    read = []
    if rc != 0:
        read.append(f"the MP4 could not be read to its end (ffmpeg returned {rc}; {len(lum)} frames read)")
    if abs(len(lum) - want) > FRAMES_SLACK:
        read.append(f"the MP4 has {len(lum)} frames, the props {want} ({'short' if len(lum) < want else 'long'} "
                    f"by {abs(len(lum) - want)})")
    black = check_black(lum, props)
    jumps = check_jumps(dif, props) if len(dif) > props["body"]["at"] else []
    return {"ok": not black and not jumps and not read, "frames": int(len(lum)), "black": black, "jumps": jumps,
            "read": read, "stops": read + [s["what"] for s in black + jumps]}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("mp4")
    ap.add_argument("props", help="the round's final_props.json")
    ap.add_argument("--cache")
    ap.add_argument("--plan", help="the plan's edit_plan.json for the plan-side snap check (default: the props')")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    props = json.loads(Path(a.props).read_text(encoding="utf-8"))
    res = check_mp4(a.mp4, props, a.cache)
    res["snaps"] = check_snaps(json.loads(Path(a.plan).read_text(encoding="utf-8")) if a.plan else props["body"]["plan"])
    if a.json:
        Path(a.json).write_text(json.dumps(res, indent=1), encoding="utf-8")
    for s in res["stops"]:
        print("STOP", s)
    for s in res["snaps"]:
        print("plan:", s["what"])
    print("R558 PASS" if res["ok"] else "R558 FAIL")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
