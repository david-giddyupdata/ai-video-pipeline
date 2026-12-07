"""R366: a fix round is checked on short renders of only what it changed; the whole video renders once, when they pass.

    python -m pipeline.edit.span_render runs/<run_id> <avatar steps.json> <approved review folder> --pip=<pip folder>
           (--still | --renders=<folder>) --against=<last final folder> --out=spans_rN
           [--spans=auto|<from>-<to>,...] [--also=<from>-<to>,...] [--image-format=png|jpeg] [--jpeg-quality=95]
           [--concurrency=8] [--no-checks]
    python -m pipeline.edit.span_render prove <before final folder> <after final folder> <out dir>
    python -m pipeline.edit.span_render sheets <span folder> [--out=<dir>] [--per-s=2] [--cols=2] [--rows=2] [--tile=960]

What a round changed is found by pipeline.edit.spans (changed_spans: the new timeline against the last final's,
item by item, each change widened to whole events and padded 2 s, R366's lead and lag). Only those spans render
(remotion/scripts/final.mjs, the final's own renderer and props). Then a full-length preview is put together: the
spans' frames where they are, and everywhere else the last final's own frames, placed by the frame map (the same
picture, moved by however much the round shortened or lengthened what came before). With the round's own mix (the
final's ffmpeg mix and limiter, final_remotion.ship), that preview goes through the final's own checks unchanged (mix,
oval scan, call to action, privacy: final_remotion.checks), and each span's lead and lag, where nothing changed, are
compared with the last final's same frames: a span that moved more than it should shows there (its seam check). The
stage clips are the last final's when the stage plan is unchanged (final_quick.jobs_of checks it); otherwise they
render as for a final, and the intro or outro is a span.

When it passes, the preview is the round's MP4 for David's review (R434, amending R366): no full final after it. The
next round's span render compares against the last full final again, never a preview, so its re-encoded frames never
compound. The full final renders once, before publishing (pipeline.edit.final_remotion; --clips=<this folder>/clips
reuses the stage clips this run rendered): between spans the preview is the last final's frames encoded again.

Frame sheets (job FG, 2026-11-16: the loop's speed item (c)): as soon as the spans have rendered, and before the
preview, the mix and the checks, each span's exact frames are written as pages of stills, two a second on the full
video's own half seconds, each with its time on the full video and its frame number (frame_sheets/, INDEX.md lists
the pages by span with what changed). They are cut from the span's own render (spans/span_NN.mp4: frame j is the
video's frame a + j, nothing sought and nothing encoded again), so a round's flaws are seen in the frames the next
final will carry, before any full final renders (R434). `sheets` makes them for a span folder that has none (or
again, with other sizes); nothing else in the folder is touched.

prove: the method on two finished finals, no checks: the after final's changed spans rendered again and put on the
before final's frames, then compared with the after final frame by frame (each frame's PSNR on its luma). A frame
well under the rest is a change changed_spans missed.

Writes into --out: final_props.json, spans.json, spans/span_NN.mp4 (picture only), video.mp4 (the preview's picture),
<run>_span_preview.mp4 (with the mix), checks_remotion.json and the checks' folders, seams.json, review.mp4 (the spans
one after another, with their sound), sheets/span_NN.png, frame_sheets/ (span_NN_pPP.jpg, INDEX.md), span_report.md,
spans_verdict.json.

The exit code is the verdict's (R625, proposal F; 04-D's span r2, 2026-11-18): 0 for SPANS PASS, 1 for SPANS FAIL.
Once spans_verdict.json is on disk nothing can change it: the review reel is made after the verdict, and if it (or
anything else after the verdict) fails, that is a warning in spans_verdict.json ("warnings"), in span_report.md and
on the screen; and the process then ends at once with the verdict's code, without Python's own shutdown (`leave`:
04-D's span wrote a passing verdict, printed SPANS PASS, and the interpreter's exit crashed with 0xC0000409, so the
round was recorded as failed).

A camera move is never shown half copied (R625, proposal F; 04-D's span r3): a move the preview would not show whole
(a span's edge inside it, or the frame map repeating or skipping a frame of the last final inside it, which R558
reads as a stall and a jump) is rendered whole, with the 2 s lead and lag, as a span of its own ("a camera move kept
whole" in the report; keep_moves_whole).

A scan flag on a copied frame is compared with the last final's own scan (R625, proposal F; 04-E's spans r4 and r5):
when the oval scan fails only on frames the preview copied from the last final, and that final's scan looked at the
same frames and passed them, each flag is listed ("copied from <final>, passed there") and the verdict doesn't fail
for it (spans_verdict.json: "copied_checks", "copied_flags"). A flag in or beside a rendered span, or one the last
final has no record for, still stops, and the report says which (copied_scan_flags).
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from pipeline.config import tool
from pipeline.edit import final_remotion as fr, spans as sp_mod
from pipeline.edit.ppro import final, final_quick as fq

PART_FRAMES = fr.PART_FRAMES
# A seam (a span's 2 s lead or lag, where nothing changed) against the last final's same picture, each frame scored by
# luma PSNR against the best of that frame and its two neighbours: it passes when its median is SEAM_MEDIAN_DB or more
# and under SEAM_BAD_SHARE of its frames are below SEAM_BAD_DB. Measured by `prove` on Conditional Formatting's r10 ->
# r11 (2026-11-04): where a line voiced 0.96 s shorter shifted what follows by 28.8 frames, each piece rounds its own
# shift to 28 or 29 frames, so a frame in motion matches no frame of the last final exactly (about 33 dB through a
# camera move, 18 dB on the frame of a cut; the worst 2 s of it has a median of 34.7 dB), while a span that really
# moved stays low across its 2 s. The same props rendered twice: 45 to 99 dB.
SEAM_MEDIAN_DB, SEAM_BAD_DB, SEAM_BAD_SHARE = 30.0, 25.0, 1 / 3
SPAN_MATCH_DB = 40.0       # prove: a span rendered again against the after final's own frames (the method's floor)
PREVIEW_CRF, PREVIEW_PRESET = 16, "fast"
STAGE_CHANGED = "rendered from another stage plan"      # final_quick.jobs_of's refusal: the stage plan changed
# The frame sheets (speed item (c)): frames a second, and a page's columns, rows and tile width in px. 2 x 2 at 960:
# the size the hand-made sheets of the 2026-11-16 fix rounds were read at (a page is 1920 x 1080, half size a frame)
SHEET_DIR, SHEET_PER_S, SHEET_COLS, SHEET_ROWS, SHEET_TILE_W = "frame_sheets", 2, 2, 2, 960
SHEET_HEAD = "# Frame sheets of the changed spans"       # INDEX.md's first words: how frame_sheets knows its own
# R625 (proposal F; 04-E's spans r4 and r5, 2026-11-18): a flag of the oval scan on a frame the preview only copied
# from the last final is compared with that final's own scan at the same place (copied_scan_flags).
COPY_SLACK_F = 2           # "the same place": this many frames either side. A fractional shift lands a copied frame
                           # one frame either way (spans.SLACK_F), and the scan's sync and hand-over tests read a
                           # frame's neighbours; also how near a rendered span a flag counts as the span's own
SCAN_LIST_CAPS = {"ring": 400, "worst_match": 50}     # final_quick.scan keeps at most this many of each in scan.json
COPY_EXCUSABLE = ("ring", "worst_match")   # the scan's tests of one frame's look, which a second encode can shift; its
                                           # sync_off and hand-over tests are timing tests that the copy's own frame map
                                           # trips by showing a frame twice or skipping one (R108 review A, F4.1)


def tc(f, fps):
    s = f / fps
    return f"{int(s // 60):02d}:{s % 60:04.1f}"


def parse_ranges(text, fps, n):
    """'<from>-<to>,...' as frames (1234-1300) or MM:SS.s (02:47.6-03:01.2) -> [(a, b)] inclusive, clamped."""
    out = []
    for part in [p for p in (text or "").split(",") if p.strip()]:
        lo, hi = part.split("-")
        f = (lambda v: round((int(v.split(":")[0]) * 60 + float(v.split(":")[1])) * fps) if ":" in v else int(v))
        a, b = max(0, f(lo.strip())), min(n - 1, f(hi.strip()))
        if b >= a:
            out.append((a, b))
    return out


def merge(ranges, gap=0):
    out = []
    for a, b in sorted(ranges):
        if out and a <= out[-1][1] + 1 + gap:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def mapping(before_dir, props, after_plan, spans, n, after_run=None):
    """The frame map as an array (after frame -> before frame, -1 inside a span) and the spans grown to cover every
    frame outside them that maps nowhere or runs the map backwards (the preview reads the last final in one pass)."""
    fm = sp_mod.frame_map(before_dir, props, after_plan=after_plan, after_run=after_run)
    m = np.full(n, -1, np.int64)
    for f in range(n):
        v = fm(f)
        m[f] = -1 if v is None else int(v)
    spans, extra = grow_unmapped(m, spans, n)
    return m, spans, extra


def grow_unmapped(m, spans, n):
    """mapping's second half, on a map already made: the spans grown to cover every frame outside them that maps
    nowhere or runs the map backwards. Returns (the spans merged, the pieces added)."""
    inside = np.zeros(n, bool)
    for a, b in spans:
        inside[a:b + 1] = True
    extra, last = [], -1
    for f in range(n):
        if inside[f]:
            continue
        if m[f] < 0 or m[f] < last:
            extra.append((max(0, f - 1), min(n - 1, f + 1)))
        else:
            last = m[f]
    return merge(spans + extra), extra


# R625 (proposal F; 04-D's span r3, 2026-11-18 01:24): what the report says of a span added to keep a camera move
# whole (moves_cut)
MOVE_WHY = "a camera move kept whole (the last final's frames don't run unbroken through it)"


def camera_moves(props):
    """A final's camera moves in its main body, as inclusive frame ranges on the final, read exactly as R558's
    jump check reads them (pipeline.edit.r558: the plan's camera keys, a frame moving more than MOVE_MIN_PX, holds
    of up to STALL_GAP frames inside a move kept in it), so a move kept whole here is a move that check judges.
    props: a final's final_props.json as a dict."""
    from pipeline.edit import r558
    body = props["body"]
    at, n_body = int(body["at"]), int(body["dur"])
    plan = {"fps": props["fps"], "width": props.get("width", 1920), "height": props.get("height", 1080),
            **body["plan"]}                               # (an older final's body plan may not carry its own size)
    return [(at + int(a), at + int(b)) for a, b in r558.moves(r558.planned_motion(plan, n_body))]


def moves_cut(m, spans, n, new_moves, old_moves, pad):
    """R625 (proposal F): the camera moves the preview would not show whole, each as a span to render (the move and
    `pad` frames either side, where its seams are measured). Returns [(a, b)], merged; [] when every move is whole.

    The preview shows a move whole in one of two ways: every frame of it rendered (inside a span), or every frame
    of it copied from the last final as one unbroken run (the map m stepping by exactly one frame through it). It
    is cut when a span's edge falls inside it (rendered frames meet copied ones mid-move), or when the map repeats
    or skips a frame inside it: where a round shifts what follows by a fraction of a frame, two pieces of the
    recording round that shift apart, and the copied picture, camera and all, shows one frame twice. That is 04-D's
    span r3: the plan shifted 184.3 frames, the map gave final r1's frame 4408 to both frames 4592 and 4593, inside
    the zoom at frames 4580-4594, a stretch nobody had changed; R558 read it as a stall then a jump at 02:33.1 and
    stopped a preview whose every seam and every other check had passed (research/tj2_04/04d/span_r3_failed/).

    new_moves: this round's camera moves on its own frames (camera_moves of its props). old_moves: the last
    final's on its own frames; they count where its frames are shown, outside the spans, and one shown only in
    part, or not in one run, is cut too."""
    inside = np.zeros(n, bool)
    for a, b in spans:
        inside[a:b + 1] = True
    out = []
    for a, b in new_moves:
        a, b = max(0, int(a)), min(n - 1, int(b))
        if a > b or inside[a:b + 1].all():                # rendered whole
            continue
        mm = m[a:b + 1]
        if not inside[a:b + 1].any() and (mm >= 0).all() and (np.diff(mm) == 1).all():
            continue                                      # copied whole: one unbroken run of the last final
        out.append((max(0, a - pad), min(n - 1, b + pad)))
    shown = ~inside & (m >= 0)
    for x, y in old_moves:
        at = np.flatnonzero(shown & (m >= x) & (m <= y))  # this round's frames that show the old move
        if not len(at):
            continue                                      # none of it is shown: rendered over, or cut out
        whole = (len(at) == y - x + 1 and int(m[at[0]]) == x and int(m[at[-1]]) == y
                 and (np.diff(at) == 1).all() and (np.diff(m[at]) == 1).all())
        if not whole:
            out.append((max(0, int(at[0]) - pad), min(n - 1, int(at[-1]) + pad)))
    return merge(out)


def keep_moves_whole(m, spans, n, new_moves, old_moves, pad):
    """R625 (proposal F): the spans widened until no camera move is cut (moves_cut), and what was added. A move
    added with its lead and lag can reach into the next move, so this goes round until nothing is cut: each round
    renders at least one more frame, so it ends. Returns (spans, [(a, b)] added, merged)."""
    spans, added = merge(list(spans)), []
    while True:
        cut = moves_cut(m, spans, n, new_moves, old_moves, pad)
        if not cut:
            return spans, merge(added)
        added += cut
        spans, _ = grow_unmapped(m, merge(spans + cut), n)


def keep_moves_recorded(m, spans, extra, n, new_moves, old_moves, pad):
    """run()'s step after the map: keep_moves_whole, and the pieces grown on the way for frames the map can't
    place added to mapping's `extra` (spans.json's grown_for_unmapped and the report's "Grown to cover" line).
    R108 review A, F4.3: run() replaced mapping's `extra` with grow_unmapped's [] whenever a move was kept.
    Returns (spans, kept, extra); with no move kept, the spans and extra as they came."""
    whole, kept = keep_moves_whole(m, spans, n, new_moves, old_moves, pad)
    if not kept:
        return spans, kept, extra
    _, grown = grow_unmapped(m, merge(list(spans) + kept), n)    # what the move spans grew for the map
    whole, more = grow_unmapped(m, whole, n)                       # (nothing, as keep_moves_whole grew already)
    extra = list(extra)
    return whole, kept, extra + [x for x in grown + more if x not in extra]


def box_frames(folder):
    """A final's oval frames (final_quick.plan_final's box_frames.json): {frame: (corner, opacity, source)}."""
    p = Path(folder) / "box_frames.json"
    if not p.exists():
        return {}
    return {int(b[0]): (b[1], round(float(b[2]), 2), b[3]) for b in json.loads(p.read_text(encoding="utf-8"))}


def oval_moved(before_dir, out, m, spans, n, pad, notes=None):
    """R366, R434 (loop build 3): the oval's stays that the frame map doesn't carry over frame for frame. A frame
    outside the spans whose oval (corner, opacity, source) differs from the one at its mapped frame of the last final
    (a stay that moved, grew, shrank, changed corner or went) can't reuse that final's picture: each such run of
    frames, widened to the whole of every stay it touches (old or new, mapped) and by pad, becomes a span. 05-A r6:
    the plan 1.27 s shorter, the stay 8104-8235 became 8065-8197, one frame off the map's shift; the preview's scan
    failed at 4:29.1. Returns [(a, b)].
    Only one of the two finals has box_frames.json (a last final built before the file existed): the oval's moves
    are unknown, so every stay outside the spans renders (each stay and pad, never the whole video), and a line in
    `notes` says so (loop build 3b)."""
    has_new, has_old = (Path(out) / "box_frames.json").exists(), (Path(before_dir) / "box_frames.json").exists()
    if not has_new and not has_old:
        return []
    new, old = box_frames(out), box_frames(before_dir)
    inside = np.zeros(n, bool)
    for a, b in spans:
        inside[a:b + 1] = True
    inv = {}
    for f in range(n):
        if m[f] >= 0:
            inv.setdefault(int(m[f]), f)
    runs_of = lambda fr: merge([(f, f) for f in sorted(fr)])  # noqa: E731
    stays = runs_of(new) + [(inv[a], inv[b]) for a, b in runs_of(old) if a in inv and b in inv]
    if has_new != has_old:                                # moves unknown: every known stay renders
        if notes is not None:
            notes.append(f"{'the last final' if has_new else 'this round'} has no box_frames.json: the oval's moves "
                         f"are unknown, so every stay renders")
        bad = [f for x, y in stays for f in range(x, y + 1) if not inside[f]]
    else:
        bad = [f for f in range(n) if not inside[f] and m[f] >= 0 and new.get(f) != old.get(int(m[f]))]
    if not bad:
        return []
    out_r = []
    for a, b in runs_of(bad):
        for x, y in stays:
            if not (y < a or x > b):
                a, b = min(a, x), max(b, y)
        out_r.append((max(0, a - pad), min(n - 1, b + pad)))
    return merge(out_r)


def mask_stage(m, layout):
    """When the stage changed (final_quick.jobs_of refused the last final's clips), the intro's and outro's frames have
    no counterpart in the last final, whatever the stage comparison saw: their seams are then unmeasured, not compared
    with the old stage (Fable, R108)."""
    m = m.copy()
    m[:layout["intro_end"]] = -1
    m[layout["outro_at"]:] = -1
    return m


def render_spans(props_path, pub, spans, out, image_format=fr.IMAGE_FORMAT, jpeg_quality=fr.JPEG_QUALITY,
                 concurrency=fr.CONCURRENCY, crf=fr.CRF):
    """Each span's frames through scripts/final.mjs (one bundle; parts of up to PART_FRAMES), joined per span without
    re-encoding into out/spans/span_NN.mp4. Returns ([paths], render seconds)."""
    if not spans:                                         # nothing to render: no bundle, no browser
        return [], 0
    d = out / "spans"
    d.mkdir(parents=True, exist_ok=True)
    todo, owner = [], []
    for k, (a, b) in enumerate(spans):
        for i, (pa, pb) in enumerate(fr.parts_of(b - a + 1, PART_FRAMES)):
            todo.append({"a": a + pa, "b": a + pb, "out": str(d / f"span_{k:02d}_part_{i:02d}.mp4")})
            owner.append(k)
    jp = out / "span_parts.json"
    jp.write_text(json.dumps(fr.parts_job(todo, crf, concurrency, image_format, jpeg_quality)), encoding="utf-8")
    fr.lock_wait("the span render")
    env = {**__import__("os").environ, "TEMP": str(fr.TEMP), "TMP": str(fr.TEMP)}
    r = subprocess.run(["node", "scripts/final.mjs", str(props_path), str(pub), str(jp)], cwd=fr.REMOTION, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    secs = 0
    for line in r.stdout.splitlines():
        if line.startswith("{"):
            got = json.loads(line)
            secs += got.get("seconds") or 0
            if got.get("tmp"):
                fr.remove_tmp(Path(got["tmp"]))
            if got.get("part") and not got.get("ok"):
                raise SystemExit(f"span part {got['part']}: {got.get('error')}")
    fps = json.loads(Path(props_path).read_text(encoding="utf-8"))["fps"]
    paths = []
    for k, (a, b) in enumerate(spans):
        parts = [Path(t["out"]) for t, o in zip(todo, owner) if o == k]
        for p, t in zip(parts, [t for t, o in zip(todo, owner) if o == k]):
            if not p.exists() or final.video_frames(p, fps) != t["b"] - t["a"] + 1:
                raise SystemExit(f"{p.name}: not rendered whole ({r.stderr[-1500:]})")
        dst = d / f"span_{k:02d}.mp4"
        if len(parts) == 1:
            parts[0].replace(dst)
        else:
            lst = d / f"span_{k:02d}.txt"
            lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
            subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c",
                            "copy", str(dst)], check=True)
            for p in parts:
                p.unlink()
            lst.unlink()
        if final.video_frames(dst, fps) != b - a + 1:
            raise SystemExit(f"{dst.name}: {final.video_frames(dst, fps)} frames, {b - a + 1} wanted")
        paths.append(dst)
    return paths, secs


class Frames:
    """A video's frames in order, as raw yuv420p (decoded once, the colours as they are: no scaling, no conversion);
    keeps the last few so a frame may be read again (the map repeats a frame where a shift isn't whole frames)."""

    def __init__(self, path, w, h, keep=8):
        self.size, self.keep, self.i, self.cache = w * h * 3 // 2, keep, -1, {}
        self.p = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-i", str(path), "-an", "-f", "rawvideo",
                                   "-pix_fmt", "yuv420p", "-"], stdout=subprocess.PIPE, bufsize=self.size * 2)

    def get(self, k):
        while self.i < k:
            buf = self.p.stdout.read(self.size)
            if len(buf) < self.size:
                raise SystemExit(f"frame {self.i + 1} of a video wasn't there (wanted {k})")
            self.i += 1
            self.cache[self.i] = buf
            self.cache.pop(self.i - self.keep, None)
        if k not in self.cache:
            raise SystemExit(f"frame {k} was asked for after frame {self.i} (the map ran backwards)")
        return self.cache[k]

    def close(self):
        self.p.stdout.close()
        self.p.kill()
        self.p.wait()


def psnr_y(a, b, w, h):
    """Luma PSNR of two raw yuv420p frames, on every second pixel each way (enough to see a moved picture)."""
    ya = np.frombuffer(a, np.uint8, w * h).reshape(h, w)[::2, ::2].astype(np.int32)
    yb = np.frombuffer(b, np.uint8, w * h).reshape(h, w)[::2, ::2].astype(np.int32)
    mse = float(np.mean((ya - yb) ** 2))
    return 99.0 if mse == 0 else round(10 * math.log10(255 ** 2 / mse), 2)


def best_psnr(buf, frames, k, w, h):
    """buf against frames k, k - 1 and k + 1 (a fractional shift rounds each piece its own way): the best score."""
    got = []
    for d in (0, -1, 1):
        if k + d < 0:
            continue
        try:
            got.append(psnr_y(buf, frames.get(k + d), w, h))
        except SystemExit:                        # past the video's end, or before what it keeps
            pass
    return max(got) if got else None


def preview(before_mp4, span_paths, spans, m, n, fps, w, h, dst, pad):
    """The full-length picture: span frames where they are, the last final's frames (m) elsewhere, encoded once. Each
    span's first and last `pad` frames are measured against the last final's same picture as they pass (the seams).
    Returns ({span index: {"lead": [psnr...], "lag": [...]}}, seconds)."""
    t0 = time.time()
    tags = ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    enc = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s",
                            f"{w}x{h}", "-r", str(fps), *tags,     # the frames are the finals' own BT.709 (tagged
                            "-i", "-", "-c:v", "libx264", "-crf", str(PREVIEW_CRF),   # so ffmpeg converts nothing)
                            "-preset", PREVIEW_PRESET, "-pix_fmt", "yuv420p", "-colorspace", "bt709",
                            "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv", str(dst)],
                           stdin=subprocess.PIPE, bufsize=w * h * 3)
    before = Frames(before_mp4, w, h)
    seams = {k: {"lead": [], "lag": []} for k in range(len(spans))}
    starts = {a: k for k, (a, _) in enumerate(spans)}
    cur, k_cur = None, None
    try:
        for f in range(n):
            if f in starts:
                k_cur, cur = starts[f], Frames(span_paths[starts[f]], w, h, keep=1)
            if cur is not None:
                a, b = spans[k_cur]
                buf = cur.get(f - a)
                zone = "lead" if f < a + pad else "lag" if f > b - pad else None
                if zone and m[f] >= 0:
                    seams[k_cur][zone].append(best_psnr(buf, before, int(m[f]), w, h))
                enc.stdin.write(buf)
                if f == b:
                    cur.close()
                    cur, k_cur = None, None
            else:
                enc.stdin.write(before.get(int(m[f])))
    finally:
        before.close()
        if cur is not None:
            cur.close()
        enc.stdin.close()
        enc.wait()
    if enc.returncode:
        raise SystemExit(f"the preview's encode failed ({dst})")
    if final.video_frames(dst, fps) != n:
        raise SystemExit(f"{dst.name}: {final.video_frames(dst, fps)} frames, {n} wanted")
    return seams, round(time.time() - t0, 1)


def seam_verdicts(seams, spans, fps):
    out = []
    for k, (a, b) in enumerate(spans):
        s = seams.get(k, {"lead": [], "lag": []})
        row, ok, unmeasured = {"span": k, "from": tc(a, fps), "to": tc(b, fps)}, True, []
        for z in ("lead", "lag"):
            v = np.array([x for x in s[z] if x is not None], float)
            if not len(v):                    # nothing of the last final to compare (the video's start or end, a
                unmeasured.append(z)          # changed stage, a stretch only this round has): said, not passed
                row.update({f"{z}_median_db": None, f"{z}_min_db": None, f"{z}_bad_share": None, f"{z}_frames": 0})
                continue
            med, share = round(float(np.median(v)), 2), round(float((v < SEAM_BAD_DB).mean()), 3)
            row.update({f"{z}_median_db": med, f"{z}_min_db": round(float(v.min()), 2), f"{z}_bad_share": share,
                        f"{z}_frames": len(v)})
            ok = ok and med >= SEAM_MEDIAN_DB and share < SEAM_BAD_SHARE
        out.append({**row, "ok": ok, "unmeasured": unmeasured})
    return out


def seam_word(s):
    if not s["ok"]:
        return "MOVED"
    return "unmeasured" if len(s.get("unmeasured") or []) == 2 else (
        f"ok ({s['unmeasured'][0]} unmeasured)" if s.get("unmeasured") else "ok")


def review_reel(mp4, spans, fps, out):
    """The spans one after another with their sound (cut from the preview MP4), and a sheet of each (every 2 s)."""
    sheets = out / "sheets"
    sheets.mkdir(exist_ok=True)
    parts = []
    for k, (a, b) in enumerate(spans):
        clip = out / "spans" / f"review_{k:02d}.mp4"
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{a / fps:.4f}", "-i", str(mp4), "-frames:v",
                        str(b - a + 1), "-c:v", "libx264", "-crf", "18", "-preset", "fast", "-c:a", "aac", "-b:a",
                        "192k", "-t", f"{(b - a + 1) / fps:.4f}", str(clip)], check=True)
        parts.append(clip)
        n = max(1, math.ceil((b - a + 1) / (2 * fps)))
        cols = min(6, n)
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(clip), "-vf",
                        f"fps=1/2,scale=480:-2,tile={cols}x{math.ceil(n / cols)}", "-frames:v", "1",
                        str(sheets / f"span_{k:02d}.png")], check=True)
    lst = out / "spans" / "review.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    str(out / "review.mp4")], check=True)
    lst.unlink()
    return out / "review.mp4"


def sheet_frames(a, b, fps, per_s=SHEET_PER_S):
    """The frames of a span (a to b, the full video's frame numbers) its sheets show: per_s a second on the video's
    own grid (frames 0, 15, 30, ... at 30 fps and two a second), so a time is the same frame on every round's
    sheets; a span too short to hold one gives its middle frame. The grid is a whole number of frames (the nearest
    to fps / per_s): at a frame rate per_s doesn't divide, 25 fps and two a second, it is every 12 frames, not the
    video's half seconds (this pipeline renders 30 fps)."""
    step = max(1, round(fps / per_s))
    return list(range(a + (-a) % step, b + 1, step)) or [(a + b) // 2]


def frame_sheets(span_paths, spans, why, fps, out, per_s=SHEET_PER_S, cols=SHEET_COLS, rows=SHEET_ROWS,
                 tile_w=SHEET_TILE_W):
    """The loop's speed item (c) (job FG, 2026-11-16; R434): each changed span's exact frames as pages of stills
    in `out` (span_NN_pPP.jpg: cols x rows frames, each tile_w px wide, its time on the full video and its frame
    number in its top left corner) and INDEX.md (the pages by span, with what changed), so a round's flaws are
    seen before any full final. sheet_frames says which frames. They are read from the span's own render
    (span_paths[k], whose frame j is the video's frame a + j): decoded in order from its first frame and picked by
    count, so each is that frame and no other. Returns {"dir", "index", "pages", "frames"}. `why`: {(a, b): [what
    changed]} or None."""
    from PIL import Image, ImageDraw, ImageFont
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    index = out / "INDEX.md"                              # an earlier run's sheets here (fewer spans or pages now):
    if index.is_file():                                   # none of them beside this run's. Only what this wrote: the
        if not index.read_text(encoding="utf-8", errors="replace").startswith(SHEET_HEAD):   # folder may be anyone's
            raise SystemExit(f"{index} is not a frame sheets index: give the sheets a folder of their own")
        for stale in out.glob("span_*_p*.jpg"):           # (only beside an index of ours; a folder with pages named
            if re.fullmatch(r"span_\d+_p\d+\.jpg", stale.name):   # like these and no index keeps them)
                stale.unlink()
    index.write_text(SHEET_HEAD + "\n\n(being written)\n", encoding="utf-8")   # first: a run that stops half way
                                                          # still marks the folder as the sheets'
    try:
        font = ImageFont.truetype("arial.ttf", max(12, round(tile_w / 40)))
    except OSError:
        font = ImageFont.load_default()
    L = [SHEET_HEAD + " (R434: look here before any full final)", "",
         f"Each span's exact frames as this round rendered them (spans/span_NN.mp4), {per_s:g} a second on the full "
         f"video's own grid. A page is {cols} x {rows} frames, {tile_w} px each; each frame's time on the full video "
         "(MM:SS.s) and its frame number are in its top left corner. Picture only: no sound, and nothing between the "
         "spans (there the preview is the last final's picture).", ""]
    pages = frames = 0
    step, per = max(1, round(fps / per_s)), cols * rows
    for k, ((a, b), path) in enumerate(zip(spans, span_paths)):
        want = sheet_frames(a, b, fps, per_s)
        # the span's frame j is the video's a + j: on the grid when (a + j) % step == 0; a lone middle frame by count
        pick = f"eq(n,{want[0] - a})" if want[0] % step else f"not(mod(n+{a % step},{step}))"
        w, h = (int(x) for x in subprocess.run(
            [tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of",
             "csv=p=0:s=x", str(path)], capture_output=True, text=True, check=True).stdout.strip().split("x")[:2])
        th = max(2, round(h * tile_w / w / 2) * 2)
        size = tile_w * th * 3
        dec = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-i", str(path), "-an", "-vf",
                                f"select='{pick}',scale={tile_w}:{th}:flags=lanczos", "-fps_mode", "passthrough",
                                "-frames:v", str(len(want)), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                               stdout=subprocess.PIPE, bufsize=size)
        L += [f"## Span {k}: {tc(a, fps)} to {tc(b, fps)} (frames {a}-{b}, {(b - a + 1) / fps:.1f} s)", ""]
        if why and why.get((a, b)):
            L += ["What changed: " + "; ".join(why[(a, b)]), ""]
        try:
            for i in range(0, len(want), per):
                grp = want[i:i + per]
                sheet = Image.new("RGB", (cols * tile_w, math.ceil(len(grp) / cols) * th), (20, 20, 20))
                for j, f in enumerate(grp):
                    buf = dec.stdout.read(size)
                    if len(buf) < size:
                        raise SystemExit(f"{Path(path).name}: its frame {f - a} (the video's {f}) isn't there: the "
                                         "span's render is shorter than its span")
                    tile = Image.frombuffer("RGB", (tile_w, th), buf, "raw", "RGB", 0, 1)
                    label = f"{tc(f, fps)}  frame {f}"
                    d = ImageDraw.Draw(tile)
                    box = d.textbbox((6, 4), label, font=font)
                    d.rectangle([0, 0, box[2] + 6, box[3] + 6], fill=(0, 0, 0))
                    d.text((6, 4), label, fill=(255, 255, 0), font=font)
                    sheet.paste(tile, ((j % cols) * tile_w, (j // cols) * th))
                name = f"span_{k:02d}_p{i // per:02d}.jpg"
                sheet.save(out / name, quality=88)
                L.append(f"- `{name}`: " + ", ".join(tc(f, fps) for f in grp))
                pages += 1
                frames += len(grp)
        finally:
            dec.stdout.close()
            dec.kill()
            dec.wait()
        L.append("")
    (out / "INDEX.md").write_text("\n".join(L), encoding="utf-8")
    return {"dir": str(out), "index": str(out / "INDEX.md"), "pages": pages, "frames": frames}


def sheets_cmd(argv):
    """`sheets <span folder>`: the frame sheets of a span folder already rendered (its spans.json and
    spans/span_NN.mp4), into its frame_sheets/ or --out."""
    ap = argparse.ArgumentParser(prog="python -m pipeline.edit.span_render sheets")
    ap.add_argument("folder")
    ap.add_argument("--out")
    ap.add_argument("--per-s", type=float, default=SHEET_PER_S)
    ap.add_argument("--cols", type=int, default=SHEET_COLS)
    ap.add_argument("--rows", type=int, default=SHEET_ROWS)
    ap.add_argument("--tile", type=int, default=SHEET_TILE_W)
    a = ap.parse_args(argv)
    folder = Path(a.folder).resolve()
    doc = json.loads((folder / "spans.json").read_text(encoding="utf-8"))
    spans = [(s["a"], s["b"]) for s in doc["spans"]]
    paths = [folder / "spans" / f"span_{k:02d}.mp4" for k in range(len(spans))]
    missing = [p.name for p in paths if not p.exists()]
    if missing:
        raise SystemExit(f"{folder}: no {', '.join(missing)} (the spans' own renders): nothing to cut the frames from")
    res = frame_sheets(paths, spans, {(s["a"], s["b"]): s.get("why") for s in doc["spans"]}, doc["fps"],
                       Path(a.out).resolve() if a.out else folder / SHEET_DIR, a.per_s, a.cols, a.rows, a.tile)
    print(f"{res['frames']} frame(s) of {len(spans)} span(s) on {res['pages']} page(s): {res['index']}")
    return 0


def find_spans(against, props, plan_path, layout, args_spans, also, fps, n, run_dir=None):
    """The spans to render: changed_spans' (auto), or given; --also adds some. A given range is the change itself, so
    it gets the same lead and lag as a found one (PAD_S each side), where its seams are measured (Fable, R108)."""
    pad = round(sp_mod.PAD_S * fps)
    given = lambda text, why: [{"a": max(0, a - pad), "b": min(n - 1, b + pad), "why": [why]}  # noqa: E731
                               for a, b in parse_ranges(text, fps, n)]
    if args_spans and args_spans != "auto":
        got = given(args_spans, "given")
    else:
        got = list(sp_mod.changed_spans(against, props, after_plan=plan_path, after_layout=layout, after_run=run_dir))
    got += given(also, "also")
    ranges = merge([(s["a"], s["b"]) for s in got])
    why = {r: sorted({w for s in got if not (s["b"] < r[0] or s["a"] > r[1]) for w in s["why"]}) for r in ranges}
    return ranges, why


def report_md(out, run, against, spans, why, seams, took, chk, extra, fps, n, sheets=None, copied=None):
    total = sum(b - a + 1 for a, b in spans)
    L = ["# Span render (R366)", "",
         f"Run {run}, against `{against}`. {len(spans)} span(s), {total / fps:.1f} s of {n / fps:.1f} s rendered "
         f"({100 * total / n:.0f}%).", "",
         "| Span | From | To | Length | What changed | Seam lead / lag (dB, median) | Seam |", "|---|---|---|---|---|---|---|"]
    for s in seams:
        k = s["span"]
        a, b = spans[k]
        L.append(f"| {k} | {s['from']} | {s['to']} | {(b - a + 1) / fps:.1f} s | {'; '.join(why[(a, b)])[:160]} | "
                 f"{s['lead_median_db']} / {s['lag_median_db']} | {seam_word(s)} |")
    if extra:
        L += ["", f"Grown to cover {len(extra)} frame(s) the map couldn't place: {extra[:6]}"]
    if sheets:                                            # speed item (c): where to look before any full final
        L += ["", sheets]
    L += ["", "Times: " + ", ".join(f"{k} {v}" for k, v in took.items())]
    if chk:
        def word(k, v):
            if v.get("ok", True):
                return "ok"
            c = (copied or {}).get(k)
            return (f"ok ({len(c['flags'])} flag(s), all on frames copied from {c['final']}, which passed there)"
                    if c and c.get("excused") else "FAILED")
        L += ["", "Checks on the preview (final_remotion.checks): " + ", ".join(f"{k} {word(k, v)}"
                                                                                 for k, v in chk.items())]
        L += [f"- R558 stop: {x}" for x in (chk.get("r558") or {}).get("stops", [])]   # X11, K17 (loop build 3)
        for k, c in (copied or {}).items():               # R625 (proposal F): each flag against the last final
            L += [f"- {k} flag {copied_line(f)}" for f in (c or {}).get("flags", [])]
    (out / "span_report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return "\n".join(L)


def scan_flags(doc):
    """A scan.json's flagged frames (final_quick.scan), each (kind, frame, words): the ring test's failed frames
    ("ring"), the oval's picture off its plan ("worst_match"), a neighbouring frame of the clip closer than the
    planned one ("sync_off"), a hand-over that jumped ("handovers", those not ok)."""
    out = []
    for x in doc.get("ring") or []:
        out.append(("ring", int(x["frame"]), f"ring: {x.get('grey_px')} grey px, {x.get('orange_px')} orange px, "
                                             f"{x.get('rule')}"))
    for x in doc.get("worst_match") or []:
        out.append(("worst_match", int(x["frame"]), f"the oval's picture {x.get('mean_diff')} levels off "
                                                    f"{x.get('what')}"))
    for x in doc.get("sync_off") or []:
        out.append(("sync_off", int(x["frame"]), f"the oval shows {x.get('what')} {x.get('off')} frame(s) off "
                                                 "the planned one"))
    for x in doc.get("handovers") or []:
        if not x.get("ok", True):
            out.append(("handovers", int(x["frame"]), f"the hand-over from {x.get('from')} to {x.get('to')} "
                                                      f"shifts {x.get('shift_px')} px"))
    return out


def copied_scan_flags(out, against, m, spans, n, fps, slack=COPY_SLACK_F):
    """R625 (proposal F; 04-E's spans r4 and r5): the preview's scan flags (out/scan.json), each compared with the
    last final's own scan where the preview only copied that final's frames. Returns None when the preview's scan
    lists no flag, else {"final", "excused", "flags": [{"kind", "frame", "tc", "what", "last_final_frame",
    "verdict", "stops"}]}; "excused" only when every flag is listed and none stops.

    The case: 04-E's span r4 (against final r3) and r5 (against final r4) each stopped on the scan's ring test
    alone, 31 and 50 caption-grey pixels beside the oval at frames 4232 and 4233 (02:21.07), the first frames of
    a dim highlight, far outside every rendered span (the nearest began at frame 6974). Those frames were final
    r3's own, encoded once more for the preview, and final r3's scan had passed them: the second encode's noise
    tipped a count over its limit. Two rounds went to full finals for it.

    A flag is listed, not a stop ("copied from <final>, passed there") only when all of this holds: it lies more
    than `slack` frames outside every rendered span; the map gives it a frame of the last final; that final has a
    scan.json holding that kind of flag and a box_frames.json; that final's oval was up at full opacity within
    `slack` frames of the mapped frame (so its scan looked there); and its scan lists no flag of that kind
    within `slack` frames, and its list isn't cut short; and it is a test of one frame's look (COPY_EXCUSABLE: ring,
    worst_match). Anything else still stops, and the flag says which record is missing. The scan's timing tests
    (sync_off, a hand-over that jumped) are never excused, nor a stall, a jump or a black frame (R558): a copied
    stretch that shows one is the preview's own fault, as the frame map's rounding can repeat or skip a frame
    (moves_cut renders a camera move instead; inside an oval stay nothing does)."""
    out, against = Path(out), Path(against)
    sp = out / "scan.json"
    if not sp.exists():
        return None
    mine = json.loads(sp.read_text(encoding="utf-8"))
    flags = scan_flags(mine)
    res = {"final": against.name, "excused": False, "flags": []}

    def add(kind, frame, what, j, verdict, stops):
        res["flags"].append({"kind": kind, "frame": frame, "tc": None if frame is None else tc(frame, fps),
                             "what": what, "last_final_frame": j, "verdict": verdict, "stops": stops})
    for kind, cap in SCAN_LIST_CAPS.items():              # a list cut short hides flags nobody has compared
        seen = len(mine.get(kind) or [])
        more = (mine.get("ring_frames") or 0) - seen if kind == "ring" else (1 if seen >= cap else 0)
        if more > 0:
            add(kind, None, f"scan.json lists {seen} {kind} flag(s) and keeps at most {cap}", None,
                "more flags than the preview's scan.json lists: they can't be compared", True)
    if not flags and not res["flags"]:
        return None
    theirs = boxes = None
    if (against / "scan.json").exists():
        try:
            theirs = json.loads((against / "scan.json").read_text(encoding="utf-8"))
        except ValueError:
            theirs = None
    if (against / "box_frames.json").exists():
        boxes = {k: q for k, (_, q, _) in box_frames(against).items()}
    their_flags = scan_flags(theirs) if theirs else []
    for kind, k, what in flags:
        near = next(((a, b) for a, b in spans if a - slack <= k <= b + slack), None)
        j = int(m[k]) if 0 <= k < n else -1
        if near:
            add(kind, k, what, None, f"in a span this round rendered (frames {near[0]}-{near[1]}): not a copy", True)
        elif kind not in COPY_EXCUSABLE:
            add(kind, k, what, None if j < 0 else j, f"a timing test: the copy's frame map can show a frame twice or "
                                                     "skip one there itself, so it is the preview's own", True)
        elif j < 0:
            add(kind, k, what, None, f"no frame of {against.name} is shown there: nothing to compare", True)
        elif theirs is None:
            add(kind, k, what, j, f"{against.name} has no scan.json it can be read from: no record of its scan "
                                  "there", True)
        elif kind not in theirs:
            add(kind, k, what, j, f"{against.name}'s scan.json has no \"{kind}\" list (a scan from before that "
                                  "test): no record there", True)
        elif boxes is None:
            add(kind, k, what, j, f"{against.name} has no box_frames.json: where its scan looked is not on "
                                  "record", True)
        elif not any(boxes.get(x, 0.0) >= 1.0 for x in range(j - slack, j + slack + 1)):
            add(kind, k, what, j, f"{against.name}'s scan never looked there (its oval was not up at full opacity "
                                  f"at its frame {j}): no record", True)
        elif any(kd == kind and abs(x - j) <= slack for kd, x, _ in their_flags):
            add(kind, k, what, j, f"{against.name} was flagged there too (its frame {j})", True)
        elif len(theirs.get(kind) or []) >= SCAN_LIST_CAPS.get(kind, 10 ** 9):
            add(kind, k, what, j, f"{against.name}'s list of {kind} flags is cut short at "
                                  f"{SCAN_LIST_CAPS[kind]}: its frame {j} may be one left out", True)
        else:
            add(kind, k, what, j, f"copied from {against.name} (its frame {j}), passed there", False)
    res["excused"] = bool(res["flags"]) and not any(f["stops"] for f in res["flags"])
    return res


def compare_copied(out, against, chk, m, spans, n, fps):
    """R625 (proposal F): the preview's failed checks whose flags may be copies of the last final's frames, each
    compared with that final's own record: {check: copied_scan_flags' result}, or None when there is nothing to
    compare. Only the oval scan's ring and worst_match flags are compared: they count pixels of a colour and
    levels of difference, which a second encode shifts; its sync and hand-over flags, R558's stalls, jumps and
    black frames, the privacy check and the sound checks are not (a failure of theirs in a copied stretch is the
    preview's own). Each flag is said, and the result is kept in
    checks_remotion.json beside the scan's own numbers (its "ok" stays as measured). A fault here leaves the
    scan's failure standing."""
    if chk is None or (chk.get("scan") or {}).get("ok", True):
        return None
    try:
        c = copied_scan_flags(out, against, m, spans, n, fps)
    except Exception as e:                                # noqa: BLE001
        say(f"the scan's flags could not be compared with {Path(against).name}'s ({type(e).__name__}: {e}): "
            "the scan's failure stands")
        return None
    if not c:
        return None
    for f in c["flags"]:
        say(f"scan flag {copied_line(f)}")
    try:
        chk["scan"]["copied_flags"] = c
        (Path(out) / "checks_remotion.json").write_text(json.dumps(chk, indent=1, default=str), encoding="utf-8")
    except Exception as e:                                # noqa: BLE001
        say(f"checks_remotion.json could not take the copied flags ({type(e).__name__}: {e})")
    return {"scan": c}


def copied_line(f):
    """One flag of copied_scan_flags in words, for the report and the screen."""
    at = f"at {f['tc']} (frame {f['frame']}; {f['what']})" if f["frame"] is not None else f"({f['what']})"
    return f"{at}: {f['verdict']}: {'STOPS' if f['stops'] else 'listed, not a stop'}"


VERDICT = "spans_verdict.json"


def write_verdict(out, seams, chk, stop_checks, copied=None):
    """span_render's own verdict (loop build 3b), read by tools/video_round.round_mp4: the seams (a MOVED seam
    fails), each stop check, and whether the checks ran at all (--no-checks: unchecked, never the round's MP4).
    Written to spans_verdict.json and as the last line of span_report.md (SPANS PASS / SPANS FAIL / SPANS
    UNCHECKED). Returns the verdict.
    copied (R625, proposal F): {check: copied_scan_flags' result}. A stop check that failed only on flags in frames
    copied from the last final, which passed there ("excused"), doesn't fail the verdict: it is named in
    "copied_checks" and its flags are kept in "copied_flags". With no such check the verdict reads as before."""
    bad_seams = [s["span"] for s in seams if not s["ok"]]
    failed = [] if chk is None else [k for k in stop_checks if not chk.get(k, {}).get("ok", True)]
    listed = [k for k in failed if ((copied or {}).get(k) or {}).get("excused")]
    failed = [k for k in failed if k not in listed]
    ok = not bad_seams and not failed
    word = "SPANS FAIL" if not ok else ("SPANS UNCHECKED" if chk is None else "SPANS PASS")
    v = {"ok": ok, "checked": chk is not None, "verdict": word, "moved_seams": bad_seams, "failed_checks": failed}
    if copied:
        v.update(copied_checks=listed, copied_flags=copied)
    (Path(out) / VERDICT).write_text(json.dumps(v, indent=1), encoding="utf-8")
    rp = Path(out) / "span_report.md"
    if rp.exists():
        why = "; ".join(x for x in (f"seams moved: {bad_seams}" if bad_seams else "",
                                    f"checks failed: {', '.join(failed)}" if failed else "",
                                    "checks not run (--no-checks)" if chk is None else "",
                                    "; ".join(f"{k}'s {len(copied[k]['flags'])} flag(s) are on frames copied from "
                                              f"{copied[k]['final']}, which passed there (listed)" for k in listed)
                                    ) if x)
        rp.write_text(rp.read_text(encoding="utf-8") + f"\n{word}{': ' + why if why else ''}\n", encoding="utf-8")
    return v


def read_verdict(folder):
    """A span folder's verdict: spans_verdict.json, else span_report.md's SPANS line; None when it has neither
    (a preview made before loop build 3b, or one that stopped before its verdict)."""
    vp = Path(folder) / VERDICT
    if vp.exists():
        try:
            return json.loads(vp.read_text(encoding="utf-8"))
        except ValueError:
            return None
    rp = Path(folder) / "span_report.md"
    if rp.exists():
        for line in reversed(rp.read_text(encoding="utf-8", errors="replace").splitlines()):
            if line.startswith("SPANS "):
                word = line.split(":")[0].strip()
                return {"ok": word != "SPANS FAIL", "checked": word == "SPANS PASS", "verdict": word}
    return None


# R625 (proposal F; 04-D's span r2, 2026-11-18 00:50: a passing verdict on disk, then exit code 3221226505): the
# exit code run() owes its verdict, set the moment spans_verdict.json is written; None until then. cli() reads it.
STATE = {"verdict_code": None}


def say(text):
    """print, but never an error: words on the screen can't change a verdict (a console that can't show a letter,
    a closed pipe)."""
    try:
        print(text, flush=True)
    except UnicodeEncodeError:
        try:
            print(str(text).encode("ascii", "replace").decode("ascii"), flush=True)
        except Exception:                                 # noqa: BLE001
            pass
    except Exception:                                     # noqa: BLE001
        pass


def add_warning(out, text):
    """Something went wrong after the verdict was written (R625, proposal F): said on the screen, added to
    spans_verdict.json's "warnings" and to span_report.md above its SPANS line (which stays its last line). The
    verdict and the exit code stay as they were; a fault in this bookkeeping is itself only said."""
    say(f"WARNING (the verdict stands): {text}")
    try:
        vp = Path(out) / VERDICT
        v = json.loads(vp.read_text(encoding="utf-8"))
        v.setdefault("warnings", []).append(text)
        vp.write_text(json.dumps(v, indent=1), encoding="utf-8")
        rp = Path(out) / "span_report.md"
        if rp.exists():
            lines = rp.read_text(encoding="utf-8").splitlines()
            at = max((i for i, ln in enumerate(lines) if ln.startswith("SPANS ")), default=len(lines))
            lines[at:at] = [f"Warning (after the verdict, which stands): {text}", ""]
            rp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception as e:                                # noqa: BLE001
        say(f"WARNING: that warning could not be written down ({type(e).__name__}: {e})")


def after_verdict(out, what, fn, *args, **kw):
    """A step that runs once the verdict is on disk (R625, proposal F): an aid, never the verdict. Whatever stops
    it (an error, or a SystemExit from a helper) becomes a warning (add_warning); returns its result, or None."""
    try:
        return fn(*args, **kw)
    except (Exception, SystemExit) as e:
        add_warning(out, f"{what}: NOT made ({type(e).__name__}: {e})")
        return None


def conclude(out, run_id, against, spans, why, sv, took, chk, extra, fps, n, sheets_line, mp4, reel=None,
             copied=None):
    """The end of a span render (R625, proposal F): the report, the verdict, then the aids; returns the exit code,
    which is the verdict's (0 SPANS PASS or SPANS UNCHECKED, 1 SPANS FAIL) and nothing else's. Before this, the
    review reel was cut before the verdict was written (a failed cut lost a passing verdict), and the exit code
    was whatever the interpreter's shutdown gave. reel: the review reel's maker (review_reel; a test's stand-in).
    copied: copied_scan_flags' result, or None."""
    report_fault = None
    try:
        text = report_md(out, run_id, against, spans, why, sv, took, chk, extra, fps, n, sheets_line, copied)
    except Exception as e:                    # noqa: BLE001  the report is words about the verdict, not the verdict
        text, report_fault = None, f"span_report.md: NOT written ({type(e).__name__}: {e})"
    if text:
        say(text)
    v = write_verdict(out, sv, chk, fr.STOP_CHECKS, copied)
    STATE["verdict_code"] = 0 if v["ok"] else 1
    if report_fault:
        add_warning(out, report_fault)
    if spans:
        after_verdict(out, "the review reel (review.mp4 and sheets/)", reel or review_reel, mp4, spans, fps, out)
    listed = "".join(f" ({k}: {len(copied[k]['flags'])} flag(s) on frames copied from {copied[k]['final']}, which "
                     "passed there; listed in span_report.md)" for k in v.get("copied_checks") or [])
    say(f"SPANS PASS: the preview is the round's MP4 (R434); the full final only before publishing{listed}" if v["ok"]
        else "SPANS FAIL: see span_report.md")
    return STATE["verdict_code"]


def leave(code):
    """End the process now with `code`, skipping Python's own shutdown (R625, proposal F). 04-D's span r2 wrote a
    passing verdict and printed SPANS PASS, then the interpreter's exit crashed (0xC0000409, exit code 3221226505:
    a library the checks had loaded, torn down), and tools/video_round.py recorded the round as failed;
    final_remotion has died the same way (GOTCHAS, 01-B and 01-C). Everything this command writes is closed by now
    (each file is written and closed where it is made), so only the screen's output is flushed.

    On Windows the process ends through TerminateProcess (R108 review A, F4.2): os._exit still ends through
    ExitProcess, which runs every loaded library's own teardown, the usual seat of a 0xC0000409 at exit; measured
    2026-11-18 (research/tj2_04_fix/X05/scratch/tools_opus/prove_exit_detach.py): a native callback armed for the
    exit ran after os._exit and not after TerminateProcess. os._exit stays the way out elsewhere and if that call
    fails."""
    for s in (sys.stdout, sys.stderr):
        try:
            s.flush()
        except Exception:                                 # noqa: BLE001
            pass
    if os.name == "nt":
        try:
            import ctypes
            k = ctypes.WinDLL("kernel32")
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.TerminateProcess.argtypes = (ctypes.c_void_p, ctypes.c_uint)
            k.TerminateProcess(k.GetCurrentProcess(), int(code or 0))
        except Exception:                                 # noqa: BLE001
            pass
    os._exit(int(code or 0))


def run(argv):
    ap = argparse.ArgumentParser(prog="python -m pipeline.edit.span_render")
    ap.add_argument("run_dir")
    ap.add_argument("steps")
    ap.add_argument("approved_dir")
    ap.add_argument("--pip", required=True)
    box = ap.add_mutually_exclusive_group(required=True)
    box.add_argument("--still", action="store_true")
    box.add_argument("--renders")
    ap.add_argument("--against", required=True, help="the last final's folder (final_remotion_rN)")
    ap.add_argument("--out", required=True, help="a new folder in the run, e.g. spans_r1")
    ap.add_argument("--spans", default="auto")
    ap.add_argument("--also", default="")
    ap.add_argument("--image-format", choices=("png", "jpeg"), default=fr.IMAGE_FORMAT)
    ap.add_argument("--jpeg-quality", type=int, default=fr.JPEG_QUALITY)
    ap.add_argument("--concurrency", type=int, default=fr.CONCURRENCY)
    ap.add_argument("--no-checks", action="store_true")
    a = ap.parse_args(argv)
    run_dir, approved_dir = Path(a.run_dir).resolve(), Path(a.approved_dir).resolve()
    out, pipd = run_dir / a.out, (run_dir / a.pip).resolve()
    against = (run_dir / a.against).resolve() if len(Path(a.against).parts) == 1 else Path(a.against).resolve()
    if out.exists():
        raise SystemExit(f"{out} exists: never reuse a round's folder")
    if run_dir not in out.resolve().parents:   # the stage's checks read the run's stage_public beside the folder
        raise SystemExit(f"--out must be a folder in the run ({run_dir}): tools/remotion_ctas.py, which the call "
                         "to action's check runs, reads the run's stage_public beside it")
    before_mp4 = next(against.glob("*_final_remotion.mp4"), None)   # before minutes of work, not after (Fable)
    if before_mp4 is None:
        raise SystemExit(f"{against} holds no *_final_remotion.mp4 to compare with: --against is a Remotion final")
    out.mkdir(parents=True)
    renders = (run_dir / a.renders).resolve() if a.renders else None
    took, t0 = {}, time.time()
    stage_changed = False
    clips = against / "clips"
    try:
        ctx = fq.plan_final(run_dir, a.steps, approved_dir, out, pipd, a.still, renders,
                            str(clips) if clips.exists() else None, False, render=fr.stage_render)
        stage_changed = not clips.exists()
    except SystemExit as e:
        if STAGE_CHANGED not in str(e):
            raise
        print(f"the stage plan changed since {against.name}: its clips render again, and the intro and outro are spans")
        stage_changed = True
        ctx = fq.plan_final(run_dir, a.steps, approved_dir, out, pipd, a.still, renders, None, False,
                            render=fr.stage_render)
    if ctx["rc"]:
        return ctx["rc"]
    if ctx["problems"]:
        print("the plan's checks found problems (the final would not build): stopping")
        return 1
    took["plan"] = f"{time.time() - t0:.0f} s"
    run_id = ctx["plan"]["run_id"]
    pub = out / "public"
    props, plan_path = fr.timeline(run_id, run_dir, approved_dir, out, ctx, pub)
    pp = out / "final_props.json"
    pp.write_text(json.dumps(props), encoding="utf-8")
    fps, n, w, h = props["fps"], props["durationInFrames"], props["width"], props["height"]
    layout = json.loads((out / "final_report.json").read_text(encoding="utf-8"))["layout"]
    ranges, why = find_spans(against, pp, plan_path, layout, a.spans, a.also, fps, n, run_dir)
    if stage_changed:
        stage_r = [(0, layout["intro_end"] - 1), (layout["outro_at"], n - 1)]
        why = {**why, **{r: ["the stage changed"] for r in stage_r}}
        ranges = merge(ranges + stage_r)
    m, spans, extra = mapping(against, pp, plan_path, ranges, n, run_dir)
    oval_notes = []
    moved = oval_moved(against, out, m, spans, n, round(sp_mod.PAD_S * fps), oval_notes)
    for x in oval_notes:
        print(x)
    if moved:                                             # loop build 3: a moved stay renders, not the old picture
        for r in moved:
            print(f"the oval's stay moved: frames {r[0]}-{r[1]} render too")
        why = {**why, **{r: ["the oval's stay moved"] for r in moved}}
        m, spans, extra = mapping(against, pp, plan_path, merge(spans + moved), n, run_dir)
    # R625 (proposal F; 04-D's span r3): no camera move cut by a span's edge or by a break in the frame map
    old_props = json.loads((against / "final_props.json").read_text(encoding="utf-8"))
    spans, kept, extra = keep_moves_recorded(m, spans, extra, n, camera_moves(props), camera_moves(old_props),
                                             round(sp_mod.PAD_S * fps))
    if kept:
        for r in kept:
            print(f"a camera move kept whole: frames {r[0]}-{r[1]} render too")
        why = {**why, **{r: [MOVE_WHY] for r in kept}}
    if stage_changed:
        m = mask_stage(m, layout)
    why = {r: sorted({w for (x, y), ws in why.items() if not (y < r[0] or x > r[1]) for w in ws}) or ["unmapped"]
           for r in spans}
    (out / "spans.json").write_text(json.dumps({"against": str(against), "fps": fps, "frames": n, "spans": [
        {"a": x, "b": y, "from": tc(x, fps), "to": tc(y, fps), "why": why[(x, y)]} for x, y in spans],
        "grown_for_unmapped": extra}, indent=1), encoding="utf-8")
    for x, y in spans:
        print(f"span {tc(x, fps)} to {tc(y, fps)} (frames {x}-{y}): {'; '.join(why[(x, y)])[:200]}")
    if not spans:
        print("nothing changed against the last final: no span to render")
    paths, secs = render_spans(pp, pub, spans, out, a.image_format, a.jpeg_quality, a.concurrency)
    took["render"] = f"{secs} s"
    sheets_line = None
    if spans:                  # speed item (c): the spans' exact frames first, before the preview, mix and checks
        t1 = time.time()
        try:
            fs = frame_sheets(paths, spans, why, fps, out / SHEET_DIR)
            sheets_line = (f"Frame sheets (each span's exact frames, {SHEET_PER_S} a second; look before any full "
                           f"final): `{SHEET_DIR}/INDEX.md`, {fs['frames']} frame(s) on {fs['pages']} page(s)")
            print(f"frame sheets: {fs['index']} ({fs['pages']} page(s))")
        except (Exception, SystemExit) as e:   # an aid, never the verdict: the round goes on, and the report says so
            sheets_line = f"Frame sheets: NOT made ({type(e).__name__}: {e})"
            print(sheets_line)
        took["sheets"] = f"{time.time() - t1:.0f} s"
    seams, ps = preview(before_mp4, paths, spans, m, n, fps, w, h, out / "video.mp4", round(sp_mod.PAD_S * fps))
    took["preview"] = f"{ps} s"
    t1 = time.time()
    stems = fr.sound(run_id, approved_dir, out, ctx)
    mp4 = out / f"{run_id}_span_preview.mp4"
    fr.ship(out / "video.mp4", stems["mix"], mp4, out / "limiter.json")
    took["sound"] = f"{time.time() - t1:.0f} s"
    sv = seam_verdicts(seams, spans, fps)
    (out / "seams.json").write_text(json.dumps({"median_db": SEAM_MEDIAN_DB, "bad_db": SEAM_BAD_DB, "bad_share":
                                                SEAM_BAD_SHARE, "spans": sv, "raw": seams}, indent=1), encoding="utf-8")
    chk = None
    if not a.no_checks:
        t1 = time.time()
        chk = fr.checks(run_dir, approved_dir, out, ctx, mp4, stems)
        took["checks"] = f"{time.time() - t1:.0f} s"
    # R625 (proposal F; 04-E's spans r4 and r5): a scan flag on a frame only copied from the last final, which
    # passed there, is listed and doesn't stop
    copied = compare_copied(out, against, chk, m, spans, n, fps)
    took["all"] = f"{time.time() - t0:.0f} s"            # (the review reel is made after the verdict: not counted)
    # R625 (proposal F): the report, the verdict, then the review reel; the exit code is the verdict's (conclude)
    return conclude(out, run_id, against, spans, why, sv, took, chk, extra, fps, n, sheets_line, mp4, copied=copied)


def prove(argv):
    """The method on two finished finals (no checks, no mix): see the module's docstring. --reuse: the spans already
    rendered in <out dir>/spans are used again (no render, so no render lock needed)."""
    reuse = "--reuse" in argv
    before, after, out = (Path(x).resolve() for x in [x for x in argv if not x.startswith("--")][:3])
    out.mkdir(parents=True, exist_ok=True)
    props = json.loads((after / "final_props.json").read_text(encoding="utf-8"))
    fps, n, w, h = props["fps"], props["durationInFrames"], props["width"], props["height"]
    layout = json.loads((after / "final_report.json").read_text(encoding="utf-8"))["layout"]
    t0 = time.time()
    got = sp_mod.changed_spans(before, after / "final_props.json", after_layout=layout)
    ranges = merge([(s["a"], s["b"]) for s in got])
    m, spans, extra = mapping(before, after / "final_props.json", None, ranges, n)
    for x, y in spans:
        print(f"span {tc(x, fps)} to {tc(y, fps)} (frames {x}-{y})")
    have = [out / "spans" / f"span_{k:02d}.mp4" for k in range(len(spans))]
    if reuse and all(p.exists() and final.video_frames(p, fps) == y - x + 1 for p, (x, y) in zip(have, spans)):
        paths, secs = have, None
        print("reusing the rendered spans")
    else:
        paths, secs = render_spans(after / "final_props.json", after / "public", spans, out)
    seams, ps = preview(next(before.glob("*_final_remotion.mp4")), paths, spans, m, n, fps, w, h, out / "video.mp4",
                        round(sp_mod.PAD_S * fps))
    # each frame of the after final: inside a span against the span rendered again (the same picture is expected);
    # elsewhere against the before final's mapped frame and its neighbours (what the preview shows there)
    A = Frames(next(after.glob("*_final_remotion.mp4")), w, h, keep=1)
    B = Frames(next(before.glob("*_final_remotion.mp4")), w, h, keep=12)
    owner = np.full(n, -1)
    for k, (x, y) in enumerate(spans):
        owner[x:y + 1] = k
    s, cur, k_cur = np.full(n, np.nan), None, -1
    try:
        for f in range(n):
            af = A.get(f)
            if owner[f] >= 0:
                if owner[f] != k_cur:
                    if cur is not None:
                        cur.close()
                    k_cur, cur = int(owner[f]), Frames(paths[int(owner[f])], w, h, keep=1)
                s[f] = psnr_y(cur.get(f - spans[k_cur][0]), af, w, h)
            elif m[f] >= 0:
                v = best_psnr(af, B, int(m[f]), w, h)
                s[f] = np.nan if v is None else v
    finally:
        A.close()
        B.close()
        if cur is not None:
            cur.close()
    inside = owner >= 0
    rest = np.where(inside, np.nan, s)
    windows = [(i, float(np.nanmedian(rest[i:i + 60]))) for i in range(0, n - 60, 30)
               if np.count_nonzero(~np.isnan(rest[i:i + 60])) >= 30]
    low_windows = [(tc(i, fps), round(v, 1)) for i, v in windows if v < SEAM_MEDIAN_DB]
    runs = []
    for f in np.flatnonzero(~inside & (s < SEAM_BAD_DB)):
        if runs and f == runs[-1][1] + 1:
            runs[-1][1] = int(f)
        else:
            runs.append([int(f), int(f)])
    spans_min = float(np.nanmin(s[inside])) if inside.any() else None
    res = {"before": str(before), "after": str(after), "spans": [[x, y, tc(x, fps), tc(y, fps)] for x, y in spans],
           "grown_for_unmapped": extra, "rendered_s": round(sum(y - x + 1 for x, y in spans) / fps, 1),
           "render_s": secs, "preview_s": ps, "all_s": round(time.time() - t0),
           "spans_vs_after": {"min_db": spans_min, "floor_db": SPAN_MATCH_DB},
           "rest_vs_before": {"median_db": round(float(np.nanmedian(rest)), 2),
                              "worst_2s_median_db": round(min(v for _, v in windows), 1) if windows else None,
                              "windows_under": low_windows,
                              "short_runs_under_bad_db": [[tc(x, fps), y - x + 1, round(float(np.nanmin(s[x:y + 1])), 1)]
                                                          for x, y in runs]},
           "seams": seam_verdicts(seams, spans, fps)}
    res["ok"] = bool(spans_min is None or spans_min >= SPAN_MATCH_DB) and not low_windows and all(
        v["ok"] for v in res["seams"])
    (out / "prove.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    np.save(out / "psnr_vs_after.npy", s)
    print(json.dumps({k: v for k, v in res.items() if k != "seams"}, indent=1))
    for sv in res["seams"]:
        print(sv)
    print("PROVED: the spans render as the final does, and the rest is the last final's picture"
          if res["ok"] else "NOT PROVED: see prove.json")
    return 0 if res["ok"] else 1


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "prove":
        return prove(argv[1:])
    if argv and argv[0] == "sheets":
        return sheets_cmd(argv[1:])
    return run(argv)


def cli(argv=None):
    """The command's way out (R625, proposal F): main's exit code; and once a span render has written its verdict,
    the process ends there and then with the verdict's code (leave), so nothing after the verdict, Python's own
    shutdown included, can turn a pass into a failure or a failure into a pass. A run that stops before its
    verdict (a refused folder, a plan that would not build), `prove` and `sheets` exit as any command does."""
    code = main(argv)
    if STATE["verdict_code"] is not None:
        leave(STATE["verdict_code"])
    return code


if __name__ == "__main__":
    sys.exit(cli())
