"""X10 (R501): the avatar's face never jumps while it is held still on screen.

HeyGen's Avatar IV renders sometimes snap in a silence: the face is still, then in one frame the head drops and the
expression changes (Pivot Table's intro, render 32.08 s, final 00:00:31:05, 0.18 s before the zoom into the oval;
David, 2026-11-06: "If that shift can happen during the shrink down, I don't think it will be noticable"). A jump in
speech hides in the mouth's own motion; in a silence it shows.

jumps(render) finds them in a transparent render: the face region (the top two fifths of the person's opaque pixels,
padded) in grey, frame to frame at the render's own rate; a jump is a frame whose mean change is over JUMP_MIN grey
levels and JUMP_RATIO times the median of the BASE_FRAMES before it, with the next frame back under SETTLE of it, while
the render's sound is under QUIET_FRAC of its loud level from QUIET_FRAMES before to QUIET_AFTER_S after. Speech runs 5
to 15 levels a frame, and a head that drops as the mouth opens is the avatar starting to speak, so both are left out.
Calibrated 2026-11-06 on the 26 Avatar IV intro and outro renders on disk, each hit on a held shot looked at frame by
frame: Pivot's intro at 00:31 (the one David saw, 10 to 12 levels) and Level-Aware's outro 2.0 s into the left third (a
head lift with the eyes opening, 13.5) are snaps; at 6 levels the eyes darting (Athena's intro) and a blink's end
(Level-Aware's outro at 11.3 s) came in too, so JUMP_MIN is 8.

cover(jump_t, move_at, move_end, earliest) is the stage's fix: start the move earlier so the jump falls COVER_LEAD_S
into it, the move's end kept (its length grows by as much), never before earliest; None when it can't reach. judge()
makes all the stage's X10 decisions (stage.plan_quick calls it), so they are tested apart from the renders.
"""
import json
import subprocess
from pathlib import Path

JUMP_MIN = 8.0          # grey levels, the face region's mean change in one frame (the snaps measured 10 to 13.5; a
                        # blink's end or the eyes darting measured 6.5 to 7.2 once the base was the silence's alone)
JUMP_RATIO = 3.0        # times the median change of the frames before it
BASE_FRAMES = 6
SETTLE = 0.6            # the next frame's change under this share of the jump's: one frame, not a turn of the head
QUIET_FRAC = 0.05       # the sound under this share of the render's loud level (its 95th percentile) ...
QUIET_FRAMES = 3        # ... this many frames before the jump ...
QUIET_AFTER_S = 0.3     # ... and this long after it: a head that drops as the mouth opens is the avatar starting to
                        # speak (Level-Aware's intro 20.31 s, Themes' outro 14.54 s: natural), not a snap in a silence
COVER_LEAD_S = 0.1      # the move is under way this long before the jump
COVER_REACH_S = 0.6     # the farthest a move starts earlier to cover a jump (the zoom's own 0.6 s: up to twice as long)


def _tool(name):
    from pipeline.config import tool
    return tool(name)


def face_box(render, w, h):
    """The face region in the render's frame px (x0, y0, x1, y1): the top two fifths of the person's opaque pixels
    over a few frames, padded 10% (stage.person_x's measure, as a box)."""
    import numpy as np
    from pipeline.edit import alpha
    dur = float(alpha.probe(render)["format"]["duration"])
    ys, xs = [], []
    for k in (0.1, 0.4, 0.7):
        f = alpha.rgba(render, k * dur)
        yy, xx = np.nonzero(f[..., 3] > 128)
        if len(yy):
            top = yy.min() + (yy.max() - yy.min()) * 2 // 5
            keep = yy <= top
            ys.append(yy[keep])
            xs.append(xx[keep])
    if not ys:
        raise SystemExit(f"no person found in {render}")
    ys, xs = np.concatenate(ys), np.concatenate(xs)
    x0, x1, y0, y1 = int(np.percentile(xs, 1)), int(np.percentile(xs, 99)), int(ys.min()), int(np.percentile(ys, 99))
    px, py = (x1 - x0) // 10, (y1 - y0) // 10
    x0, y0, x1, y1 = max(0, x0 - px), max(0, y0 - py), min(w, x1 + px), min(h, y1 + py)
    return x0 - x0 % 2, y0 - y0 % 2, x1 - x1 % 2, y1 - y1 % 2


def measure(render):
    """Per frame of the render: (t, the face's mean grey change from the frame before, this frame quiet). t in the
    render's own seconds, at its own rate (r_frame_rate: every registered render is constant-rate). The frames stream
    one at a time (Fable, R108: holding a 39 s render's face crop as float32 took about 1.6 GB). A render whose sound
    doesn't decode stops (Fable's M1): without it a silence can't be told from speech."""
    import numpy as np
    from pipeline.edit import alpha
    v = next(x for x in alpha.probe(render)["streams"] if x.get("width"))
    W, H = v["width"], v["height"]
    num, den = (int(x) for x in v.get("r_frame_rate", "25/1").split("/"))
    fps = num / den if den else 25.0
    x0, y0, x1, y1 = face_box(render, W, H)
    w, h = x1 - x0, y1 - y0
    p = subprocess.Popen([_tool("ffmpeg"), "-v", "error", *alpha._decoder(render), "-i", str(render), "-vf",
                          f"crop={w}:{h}:{x0}:{y0},format=gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    d, prev = [], None
    try:
        while True:
            buf = p.stdout.read(w * h)
            if len(buf) < w * h:
                break
            cur = np.frombuffer(buf, np.uint8).astype(np.int16)
            if prev is not None:
                d.append(float(np.abs(cur - prev).mean()))
            prev = cur
    finally:
        p.stdout.close()
        if p.wait() != 0:
            raise SystemExit(f"X10 (R501): ffmpeg couldn't read {render}'s frames")
    n = len(d) + 1
    sr = 8000
    pcm = subprocess.run([_tool("ffmpeg"), "-v", "error", "-i", str(render), "-vn", "-ac", "1", "-ar", str(sr), "-f",
                          "s16le", "-"], capture_output=True).stdout
    a = np.frombuffer(pcm[: len(pcm) // 2 * 2], np.int16).astype(np.float32)
    per = sr / fps
    rms = np.array([np.sqrt((a[int(i * per):int((i + 1) * per)] ** 2).mean() + 1e-9) if int(i * per) < len(a) else 0.0
                    for i in range(n)])
    loud = float(np.percentile(rms, 95)) if len(rms) else 0.0
    if len(a) < sr or loud <= 1.0:
        raise SystemExit(f"X10 (R501): {render} has no sound to measure (its silences can't be told from speech): "
                         "register the render with its audio")
    quiet = rms < QUIET_FRAC * loud
    return [((i + 1) / fps, d[i], bool(quiet[i + 1])) for i in range(len(d))], fps


def find(rows, fps):
    """The jumps in measure's rows [(t, change, this frame quiet)]: over JUMP_MIN, and JUMP_RATIO times the median of
    the quiet frames among the BASE_FRAMES before (Fable's M2: speech frames there would raise the bar for a snap just
    after a word), the next frame back under SETTLE of it, quiet from QUIET_FRAMES before to QUIET_AFTER_S after."""
    import numpy as np
    d = [r[1] for r in rows]
    q = [r[2] for r in rows]
    after = max(1, round(QUIET_AFTER_S * fps))
    out = []
    for i in range(QUIET_FRAMES, len(rows) - 1):
        t, size, _ = rows[i]
        if not all(q[i - QUIET_FRAMES:i + 1 + after]):
            continue
        base = float(np.median([d[k] for k in range(max(0, i - BASE_FRAMES), i) if q[k]]))
        if size > JUMP_MIN and size > JUMP_RATIO * base and d[i + 1] < SETTLE * size:
            out.append({"t": round(t, 3), "size": round(size, 2), "base": round(base, 2)})
    return out


VERSION = 2                 # the measure's own changes (2: streamed frames, the quiet base, the no-sound stop)


def jumps(render, cache_dir=None):
    """The render's one-frame face jumps in a silence: [{"t": render s, "size": grey levels, "base": the median
    before}]. Cached as <cache_dir>/<render name>.face_jumps.json, keyed by the render's size and time and every
    threshold."""
    render = Path(render)
    st = render.stat()
    key = {"version": VERSION, "file": render.name, "bytes": st.st_size, "mtime": round(st.st_mtime, 3),
           "min": JUMP_MIN, "ratio": JUMP_RATIO, "base": BASE_FRAMES, "settle": SETTLE, "quiet": QUIET_FRAC,
           "before": QUIET_FRAMES, "after": QUIET_AFTER_S}
    cache = Path(cache_dir) / f"{render.name}.face_jumps.json" if cache_dir else None
    if cache and cache.exists():
        got = json.loads(cache.read_text(encoding="utf-8"))
        if got.get("key") == key:
            return got["jumps"]
    rows, fps = measure(render)
    out = find(rows, fps)
    if cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"key": key, "fps": fps, "jumps": out}, indent=1), encoding="utf-8")
    return out


def cover(jump_t, move_at, move_end, earliest):
    """The move's new start so a jump at jump_t (on the stage's clock) falls COVER_LEAD_S into it, its end kept: None
    when the jump isn't in reach (after the move starts, or more than COVER_REACH_S - COVER_LEAD_S before it, so the
    move starts at most COVER_REACH_S earlier) or the start would come before earliest."""
    if jump_t >= move_at or move_at - jump_t > COVER_REACH_S - COVER_LEAD_S:
        return None
    at = jump_t - COVER_LEAD_S
    return at if at >= earliest - 1e-6 and at < move_end else None


def held_findings(found, held, trim, fps=30):
    """Each jump on a held shot: (stage s, jump, the hold's name). held: [(t0, t1, name)] in stage seconds; trim: the
    render's second at the stage's 0 (a jump at render t is at t - trim on the stage)."""
    out = []
    for j in found:
        t = j["t"] - trim
        for t0, t1, name in held:
            if t0 - 0.5 / fps <= t < t1:
                out.append((t, j, name))
                break
    return out


WAIVER_TOL_S = 0.06         # a waiver's render_s matches a jump this near (1.5 frames at 25 fps)


def judge(found, intro, outro, ok=(), fps=30):
    """The stage's X10 decisions (stage.plan_quick), apart from the renders so they can be tested (Fable's M4).
    found: {"intro": jumps, "outro": jumps} in render seconds. intro: {"trim", "move_at", "move_s", "zoom_at",
    "zoom_s", "card_in", "earliest", "end"}; outro: {"trim", "grow_at", "grow_s", "full_at", "full_s", "end"}, all in
    each clip's own stage seconds. ok: the steps file's stage.face_jumps_ok ({"clip", "render_s", "why"}).
    A jump up to COVER_REACH_S - COVER_LEAD_S before the intro's zoom moves the zoom (its end kept on card_in); one
    within COVER_LEAD_S before any move goes with it; one in the oval is listed; one at full frame or in the left third
    is waived by a matching entry with a reason, else it stops. An entry with no reason, or matching no held jump, is
    listed as unused (a stale waiver after a re-render shows). Returns {"zoom": (at, s), "face": the record for the
    stage plan, "stops": [records]}."""
    zoom_at, zoom_s = intro["zoom_at"], intro["zoom_s"]
    face = {"covered": [], "listed": [], "waived": [], "unused_waivers": []}
    ti = intro["trim"]
    news = [(at, j) for j in found.get("intro") or []
            if intro["move_at"] + intro["move_s"] <= j["t"] - ti < zoom_at
            for at in [cover(j["t"] - ti, zoom_at, intro["card_in"], intro["earliest"])] if at is not None]
    if news:
        at = min(a for a, _ in news)
        face["covered"] = [{"clip": "intro", "render_s": j["t"], "stage_s": round(j["t"] - ti, 3), "size": j["size"],
                            "zoom_was": [round(zoom_at, 3), round(zoom_s, 3)],
                            "zoom_now": [round(at, 3), round(intro["card_in"] - at, 3)]} for _, j in news]
        zoom_at, zoom_s = at, intro["card_in"] - at
    holds = {"intro": [(0.0, intro["move_at"], "full frame"),
                       (intro["move_at"] + intro["move_s"], zoom_at, "the left third"),
                       (zoom_at + zoom_s, intro["end"], "the oval")],
             "outro": [(0.0, outro["grow_at"], "the oval"),
                       (outro["grow_at"] + outro["grow_s"], outro["full_at"], "the left third"),
                       (outro["full_at"] + outro["full_s"], outro["end"], "full frame")]}
    starts = {"intro": [intro["move_at"], zoom_at], "outro": [outro["grow_at"], outro["full_at"]]}
    trims = {"intro": ti, "outro": outro["trim"]}
    good = [w for w in ok if isinstance(w, dict) and str(w.get("why") or "").strip()]
    used, stops = set(), []
    for clip in ("intro", "outro"):
        for t, j, where in held_findings(found.get(clip) or [], holds[clip], trims[clip], fps):
            rec = {"clip": clip, "render_s": j["t"], "stage_s": round(t, 3), "size": j["size"], "where": where}
            w = next((k for k, w in enumerate(good) if w.get("clip") == clip
                      and abs(float(w.get("render_s", -1)) - j["t"]) <= WAIVER_TOL_S), None)
            if any(-1e-6 <= m - t <= COVER_LEAD_S for m in starts[clip]):
                face["listed"].append({**rec, "why": "under way with the move that starts after it"})
            elif where == "the oval":
                face["listed"].append(rec)
            elif w is not None:
                used.add(w)
                face["waived"].append({**rec, "why": good[w]["why"].strip()})
            else:
                stops.append(rec)
    face["unused_waivers"] = [w for k, w in enumerate(good) if k not in used] + \
        [{**w, "note": "no reason given"} for w in ok if w not in good]
    return {"zoom": (zoom_at, zoom_s), "face": face, "stops": stops}


def stop_text(stops):
    return ("X10 (R501): the avatar's face jumps on a held shot: " + "; ".join(
        f"the {r['clip']} at {r['stage_s']:.2f} s of its clip ({r['where']}; render {r['render_s']:.2f} s, "
        f"{r['size']:.1f} grey levels)" for r in stops) + ". A new render of that clip, or David's waiver in the "
        "steps file's stage.face_jumps_ok: {\"clip\": ..., \"render_s\": ..., \"why\": ...}")
