"""The Remotion-only final (R277): the whole video rendered by Remotion and mixed by ffmpeg, without Premiere, to
compare with Premiere's final (pipeline.edit.ppro.final_quick) and perhaps replace it.

    python -m pipeline.edit.final_remotion runs/<run_id> <avatar steps.json> <approved review folder> --pip=<pip folder>
        (--still | --renders=<renders folder>) --out=final_remotion_rN [--clips=<folder>] [--no-render]
        [--check-only [--compare-only]]
        [--compare=<premiere.mp4>] [--part=<frames>] [--crf=<n>] [--concurrency=<n>]
        [--lambda [--frames-per-lambda=<n>]]   (R559: the picture on Remotion Lambda)

The plan is final_quick's own, made by its plan_final into the new folder (the stage plan and its layers, the stage
clips unless --clips names a folder of them, the box's stays, the layout, the final's XML, the captions, its checks):
nothing is planned twice. Then, instead of Premiere:
  * the picture: Remotion's Final composition (remotion/src/Final.tsx) in one bundle, rendered in parts of --part
    frames and joined without re-encoding. The main body is the EditPass of the approved round's plan (the
    recording, camera, cursor, marks, corrections and blurs, as Premiere's camera sequence shows them; the pen marks
    over the cursor, as Premiere's tracks have them); every other layer is a clip of the XML Premiere would import,
    the final's and the approved sequence's, placed as Premiere places it (Scale, Center, Opacity; url.mov's Motion);
    the caption titles are drawn from their jobs (caption_titles.json: the box, the first baseline, Lucida Console,
    R102's look) as pictures;
  * the sound: ffmpeg mixes every audio clip of the same two XMLs, nested sequences included, at Premiere's levels
    (GOTCHAS "Loudness as Premiere plays it": a centred mono clip on the final's own tracks plays at -3 dB a side, one
    inside a nested sequence at full level, a hard-panned channel at its own level), into a lossless WAV (mix.wav);
    the MP4 gets it as AAC through a true-peak limiter (ship: only a peak over LIMIT_DBTP is cut, eased in and out
    over a few ms, every other sample left as it is; the MP4 measured and the ceiling lowered while the AAC encode
    still reads over -1 dBTP; what it did in limiter.json, which the mix check bounds; INTERVENTIONS B7). Stems for
    the checks: the main body alone, and the stage's cues alone (Premiere's SOLO_MUTE).
  * the checks on the MP4 (final_quick's and pipeline.privacy.final_check's own code): the mix (mix_judge on spans cut
    from the MP4; the sample-for-sample doubled-voice test on the lossless mix, as Premiere's runs on its PCM
    exports), the oval scan, the call-to-action measures, the privacy check; and the whole file's loudness.
  * --compare: against Premiere's H.264 of the same final, frame by frame (SSIM and PSNR), its loudness overall and per
    section, the spans that differ with side-by-side stills (Premiere left) on contact sheets; COMPARE.md.
Before a Remotion render or a long ffmpeg job, it waits while the main session's take or Premiere lock exists
(LOCKS). It never writes into a final_rN folder (Premiere's) and never calls Premiere.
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
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote

import numpy as np

from pipeline.config import ROOT, run_path, tool
from pipeline.edit import audio_gate, render_lock, stage, tail
from pipeline.edit.ppro import final, final_quick as fq, titles

REMOTION = ROOT / "remotion"
TEMP = Path.home() / "AppData" / "Local" / "Temp"
LOCKS = (TEMP / "aidv_take.lock", TEMP / "aidv_premiere.lock")   # the main session's take, and its Premiere jobs
PART_FRAMES = 2400               # frames per renderMedia call, joined after without re-encoding
CRF = 16                         # H.264 quality of the parts (Premiere's export: about 3.5 Mbps)
CONCURRENCY = 8
IMAGE_FORMAT = "jpeg"            # each frame's capture before the H.264 encode (R366, 2026-11-04: 1.62x faster than
                                 # png at quality 95, 48.5 dB against the png final, nothing visible at 2x on text;
                                 # research/pipeline_r366/part2/bench/; the final is opaque, so png bought nothing)
JPEG_QUALITY = 95
SR = 48000
AAC_KBPS = 320                   # Premiere's export: AAC 317 kbps
PAN_LAW_DB = -3.0                # a centred mono clip on the exported sequence's own track (GOTCHAS)
LIMIT_DBTP = -1.2                # the MP4's mix: true peaks to this first, R177's -1 dBTP less the AAC encode's
                                 # overshoot on three voice mixes (0 to 0.1 dB, 2026-10-30); music overshoots more,
                                 # so ship() measures the MP4 and lowers it when the encode still reads over
LIMIT_AAC_ROUNDS = 3             # ... at most this many more times,
LIMIT_AAC_STEP_DB = 0.05         # ... each by the encode's overshoot (the MP4's peak over the ceiling) plus this
LIMIT_ATTACK_MS = 5              # the cut eases in over this before a peak (the house limiter's attack) ...
LIMIT_RELEASE_MS = 50            # ... and out over this after it (its release)
LIMIT_PASSES = 4                 # the cut measured again and deepened at most this often
LIMIT_MAX_CUT_DB = 1.0           # M2: the mix check fails a limiter that cut deeper than this (a cue's pop on a loud
LIMIT_MAX_TOUCHED_MS = 500       # syllable is tenths of a dB over tens of ms: Postgres r3, 0.3 dB over 55 ms) or
                                 # longer than this in all; a hot cue file or a wrong clip level shows here
TP_OVERSAMPLE = 4                # true peak as BS.1770 measures it: 4 times oversampled
TP_TAPS = 16                     # the interpolation's samples either side of a point
TP_KAISER_BETA = 8.0             # the window's sidelobes about -58 dB (ffmpeg's resampler uses 9)
TITLE_RADIUS_PX = 10             # R102: the TitleTest look's roundness 10 (David measured 10.95 px corners)
TITLE_TEXT = "#FFFFFF"
IMAGE = {".png", ".jpg", ".jpeg"}
MP4_NAME = "{run}_final_remotion.mp4"
LAMBDA_DIR = ROOT / "remotion_lambda"   # R559: --lambda renders the picture on Remotion Lambda (final_lambda.mjs)
LAMBDA_MAX = 180                 # Lambdas per render at most (Remotion's limit is 200): frames per Lambda is the
LAMBDA_MIN_FPL = 30              # length over this, but at least this; measured on 05-D r5 (10,172 frames, 2048 MB):
                                 # about 0.85 s a frame a Lambda whatever the split, so the render's time is about
                                 # frames per Lambda x 0.85 s plus ~15 s, at the same cost ($0.17 at 51 and 170 Lambdas;
                                 # research/loop_speed/lambda/DONE.md)


def lock_wait(what):
    """Wait while a lock in LOCKS exists (polled every 60 s), before what."""
    said = False
    while any(p.exists() for p in LOCKS):
        if not said:
            print(f"waiting before {what}: {[str(p) for p in LOCKS if p.exists()]} exists", flush=True)
            said = True
        time.sleep(60)


# ------------------------------------------------------------------------------------------------- Premiere's XML
def url_path(u):
    """A pathurl (file://localhost/D%3a/...) as a path."""
    u = unquote(u)
    for pre in ("file://localhost/", "file:///"):
        if u.startswith(pre):
            return Path(u[len(pre):])
    raise SystemExit(f"not a file url: {u}")


class Xml:
    """An FCP 7 XML as pipeline.edit.premiere writes it: its files by id (path, frame size, channels) and its
    sequences by id and by name."""

    def __init__(self, path):
        self.path = Path(path)
        root = ET.parse(self.path).getroot()
        self.files, self.by_id, self.by_name = {}, {}, {}
        for f in root.iter("file"):
            if f.find("pathurl") is None:
                continue
            sc, ch = f.find("media/video/samplecharacteristics"), f.findtext("media/audio/channelcount")
            self.files[f.get("id")] = {"path": url_path(f.findtext("pathurl")),
                                       "w": int(sc.findtext("width")) if sc is not None else None,
                                       "h": int(sc.findtext("height")) if sc is not None else None,
                                       "channels": int(ch) if ch else None}
        for s in root.iter("sequence"):
            if s.find("media") is not None:
                self.by_id[s.get("id")] = s
                self.by_name[s.findtext("name")] = s

    def seq(self, name):
        if name not in self.by_name:
            raise SystemExit(f"no sequence {name!r} in {self.path}")
        return self.by_name[name]

    @staticmethod
    def tracks(seq, kind):
        return seq.find(f"media/{kind}").findall("track")


def _value(el):
    if el.find("horiz") is not None:
        return [float(el.findtext("horiz")), float(el.findtext("vert"))]
    return float(el.text)


def _keys(p, in_):
    """A parameter's keys as [(clip frame, value)]: its keyframes' when (media frames) less the in point, or its one
    static value at 0."""
    kf = p.findall("keyframe")
    if not kf:
        return [(0, _value(p.find("value")))]
    return [(int(k.findtext("when")) - in_, _value(k.find("value"))) for k in kf]


def clip_of(c, xml):
    """A clipitem's placement and effects: start, end, in (frames), its file (Xml.files) or nested sequence id, alpha,
    source channel, Basic Motion's scale and center keys, Opacity keys, Audio Levels' gain, Audio Pan. An effect or a
    transition edge (-1) this module doesn't draw stops it."""
    name = c.findtext("name")
    start, end, in_ = (int(c.findtext(k)) for k in ("start", "end", "in"))
    if start < 0 or end < 0:
        raise SystemExit(f"{name}: a transition holds its edge (FCP XML's -1); not handled")
    f, n = c.find("file"), c.find("sequence")
    rec = {"name": name, "start": start, "end": end, "in": in_, "alpha": c.findtext("alphatype") or "none",
           "enabled": c.findtext("enabled") != "FALSE", "channel": int(c.findtext("sourcetrack/trackindex") or 1),
           "file": xml.files[f.get("id")] if f is not None else None, "nest": n.get("id") if n is not None else None,
           "gain": 1.0, "pan": None}
    for e in c.findall("filter/effect"):                # (findall: never a nested sequence's own effects)
        en, ps = e.findtext("name"), {p.findtext("parameterid"): p for p in e.findall("parameter")}
        if en == "Basic Motion":
            rec["scale"], rec["center"] = _keys(ps["scale"], in_), _keys(ps["center"], in_)
            for pid, zero in (("rotation", 0.0), ("centerOffset", [0.0, 0.0])):
                if pid in ps and any(v != zero for _, v in _keys(ps[pid], in_)):
                    raise SystemExit(f"{name}: a {pid} isn't handled")
        elif en == "Opacity":
            rec["opacity"] = _keys(ps["opacity"], in_)
        elif en == "Audio Levels":
            if ps["level"].findall("keyframe"):
                raise SystemExit(f"{name}: keyed Audio Levels aren't handled")
            rec["gain"] = float(ps["level"].findtext("value"))
        elif en == "Audio Pan":
            rec["pan"] = float(ps["pan"].findtext("value"))
        else:
            raise SystemExit(f"{name}: its {en} effect isn't handled")
    return rec


# ------------------------------------------------------------------------------------------------- the picture
PNG_COLOUR = {b"cICP", b"gAMA", b"cHRM", b"iCCP", b"sRGB"}


def _png_chunks(data):
    """A PNG's chunks as (type, the chunk's bytes whole)."""
    i, out = 8, []
    while i < len(data):
        n = int.from_bytes(data[i:i + 4], "big")
        out.append((data[i + 4:i + 8], data[i:i + 12 + n]))
        i += 12 + n
    return out


def png_colour_chunks(path):
    """The colour chunks a PNG carries (ffmpeg writes cICP, gAMA and cHRM for a frame of a BT.709-tagged video, as the
    recording's freezes and correction plates are). Chrome colour-manages a PNG by them (the holds' grey 102 drew as
    92, darker than the moving recording beside it); Premiere shows the values as they are."""
    data = Path(path).read_bytes()
    return {t for t, _ in _png_chunks(data[:1 << 16]) if t in PNG_COLOUR} if data[:8] == b"\x89PNG\r\n\x1a\n" else set()


def strip_png_colour(src, dst):
    """src without its colour chunks (PNG_COLOUR), to dst: the same pixels, shown by Chrome as Premiere shows them."""
    data = Path(src).read_bytes()
    Path(dst).write_bytes(data[:8] + b"".join(c for t, c in _png_chunks(data) if t not in PNG_COLOUR))
    return dst


class Media:
    """The render's public folder: each file it shows, hard-linked in (a copy across drives), the main body's at its
    own path under the run folder (the plan names them so), the rest under m/ by a hash of where they are."""

    def __init__(self, pub, run_dir):
        self.pub, self.run_dir, self.done = Path(pub), Path(run_dir), {}
        self.pub.mkdir(parents=True, exist_ok=True)

    def _put(self, src, rel):
        dst = self.pub / rel
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            if Path(src).suffix.lower() == ".png" and png_colour_chunks(src):
                strip_png_colour(src, dst)              # a copy, its pixels untouched
                return rel
            try:
                os.link(src, dst)
            except OSError:
                shutil.copy2(src, dst)
        return rel

    def run_file(self, rel):
        """A file the plan names relative to the run folder, at the same path in the public folder."""
        return self._put(self.run_dir / rel, Path(rel).as_posix())

    def link(self, path):
        p = Path(path).resolve()
        if p not in self.done:
            if not p.exists():
                raise SystemExit(f"{p} is missing")
            h = hashlib.sha256(str(p).lower().encode("utf-8")).hexdigest()[:8]
            self.done[p] = self._put(p, f"m/{h}_{p.name}")
        return self.done[p]

    def rel(self, path):
        return Path(path).resolve().relative_to(self.pub.resolve()).as_posix()

    def frames(self, path, first, last):
        """Frames first..last of a video with alpha as PNGs ffmpeg decoded (f/<hash>/<frame>.png), in the file's own
        colour matrix: its tag, else BT.601 (Remotion's untagged ProRes renders are BT.601; Remotion's own transparent
        decode of them shifts their colours, GOTCHAS). Returns the folder's public prefix."""
        p = Path(path).resolve()
        h = hashlib.sha256(str(p).lower().encode("utf-8")).hexdigest()[:8]
        d = self.pub / "f" / f"{h}_{p.stem}"
        self.done[p] = d.relative_to(self.pub).as_posix() + "/"
        need = [k for k in range(first, last + 1) if not (d / f"{k:05d}.png").exists()]
        if need:
            d.mkdir(parents=True, exist_ok=True)
            info = probe(p)
            m = "bt709" if info.get("color_space") == "bt709" else "bt601"
            r = "pc" if info.get("color_range") == "pc" else "tv"
            a, b = need[0], need[-1]
            subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(p), "-an", "-vf",
                            f"select='between(n\\,{a}\\,{b})',scale=in_color_matrix={m}:in_range={r},format=rgba,"
                            "setparams=color_primaries=unknown:color_trc=unknown:colorspace=unknown",   # no colour
                                                                                    # chunks (png_colour_chunks)
                            "-fps_mode", "passthrough", "-start_number", str(a), "-compression_level", "3",
                            str(d / "%05d.png")], check=True)
            missing = [k for k in need if not (d / f"{k:05d}.png").exists()]
            if missing:
                raise SystemExit(f"{p}: frames {missing[:5]}... weren't decoded")
        return self.done[p]

    def prune(self):
        """Remove what an earlier timeline linked or decoded here that this one doesn't use (links and copies of
        media, decoded frames: never an original)."""
        used = {self.pub / v.rstrip("/") for v in self.done.values()}
        for top in ("m", "f"):
            for x in sorted((self.pub / top).glob("*")) if (self.pub / top).exists() else []:
                if x not in used:
                    shutil.rmtree(x) if x.is_dir() else x.unlink()


def probe(path):
    """A video stream's rate (frames a second), colour tags and range."""
    s = json.loads(subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=r_frame_rate,color_space,color_range", "-of", "json", str(path)],
                                  capture_output=True, text=True, check=True).stdout)["streams"][0]
    n, d = s["r_frame_rate"].split("/")
    return {**s, "fps": int(n) / int(d)}


def _shifted(keys, cut):
    return [[k - cut, *(v if isinstance(v, list) else [v])] for k, v in keys]


def _identity(keys, value):
    return all((v if isinstance(v, list) else [v]) == value for _, v in keys)


def video_layer(cl, at, media, fps, lo=0, hi=None, track=""):
    """A video clip as one of Final's layers: its sequence's frames lo..hi (a nest's in and out) placed from final
    frame at, the clip clipped to them (its in point and keys shifted with its start); None when none of it shows."""
    a0, b0 = max(cl["start"], lo), min(cl["end"], cl["end"] if hi is None else hi)
    if b0 <= a0 or not cl["enabled"]:
        return None
    if cl["alpha"] not in ("none", "straight"):
        raise SystemExit(f"{cl['name']}: alpha {cl['alpha']!r} (premultiplied) isn't handled")
    p, cut = cl["file"]["path"], a0 - cl["start"]
    out = {"name": cl["name"], "track": track, "kind": "image" if p.suffix.lower() in IMAGE else "video",
           "from": at + a0 - lo, "dur": b0 - a0, "w": cl["file"]["w"], "h": cl["file"]["h"]}
    if out["kind"] == "image" or cl["alpha"] == "none":
        out["src"] = media.link(p)
        if out["kind"] == "video":
            out["trim"] = cl["in"] + cut
    else:                                               # a clip with alpha: its frames (Media.frames)
        ratio = probe(p)["fps"] / fps
        trim = cl["in"] + cut
        first, last = (math.floor(k * ratio + 1e-6) for k in (trim, trim + out["dur"] - 1))
        out.update(kind="frames", src=media.frames(p, first, last), trim=trim, ratio=ratio)
    if "scale" in cl and not (_identity(cl["scale"], [100.0]) and _identity(cl["center"], [0.0, 0.0])):
        out.update(scale=_shifted(cl["scale"], cut), center=_shifted(cl["center"], cut))
    if "opacity" in cl and not _identity(cl["opacity"], [100.0]):
        out["opacity"] = _shifted(cl["opacity"], cut)
    return out


def title_png(cue, size_px, box_hex, dst):
    """A caption title as Premiere draws R102's look (pipeline.edit.ppro.titles): its box (caption_titles.json's,
    the ink plus 15 px) filled box_hex with rounded corners, the lines in Lucida Console from the first baseline
    (the cue's anchor) one line step apart, white, left-aligned. A picture the size of the box."""
    from PIL import Image, ImageDraw, ImageFont
    x, y, w, h = cue["box"]
    font = ImageFont.truetype(titles.FONT_FILE, size_px)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=TITLE_RADIUS_PX, fill=box_hex)
    for k, line in enumerate(cue["text"].split("\n")):
        d.text((cue["anchor"][0] - x, cue["anchor"][1] - y + k * titles.line_step(size_px)), line, font=font,
               fill=TITLE_TEXT, anchor="ls")
    dst.parent.mkdir(parents=True, exist_ok=True)
    im.save(dst)
    return dst


def title_layers(job, at, lo, hi, media, tag, box_hex):
    """A caption_titles.json job's cues (frames on its sequence) as picture layers, its frames lo..hi from final
    frame at."""
    size, out = job.get("size_px", titles.SIZE_PX), []
    for i, c in enumerate(job["cues"]):
        a0, b0 = max(c["start_frame"], lo), min(c["end_frame"], hi)
        if b0 <= a0:
            continue
        png = title_png(c, size, box_hex, media.pub / "titles" / f"{tag}_{i:03d}.png")
        out.append({"name": "caption: " + c["text"].replace("\n", " ")[:40], "track": titles.TRACK, "kind": "image",
                    "src": media.rel(png), "from": at + a0 - lo, "dur": b0 - a0, "w": c["box"][2], "h": c["box"][3],
                    "at": c["box"][:2]})
    return out


def approved_plan(run_dir, approved_dir):
    """The plan the approved sequence was built from (its round's source export, round.json), else the run's."""
    rnd = approved_dir / "round.json"
    if rnd.exists():                                     # (an archived run's round resolves on G:: config.run_path)
        p = run_path(json.loads(rnd.read_text(encoding="utf-8"))["source_round"]) / "edit_plan.json"
    else:
        p = run_dir / "edit_plan.json"
    return p, json.loads(p.read_text(encoding="utf-8"))


def premiere_camera(plan):
    """The camera as Premiere's camera sequence plays it, as EditPass keys: pipeline.edit.premiere.camera_keys' own
    keys (each on a whole frame, a cut's old view held through the frame before, a move bisected until Premiere's
    linear Center is within 1 px of the plan's path), turned back into the plan's (t, s, x, y). The EditPass on the
    plan's keys interpolates at their exact times, up to half a frame from Premiere's: mid-move, the picture sat
    about 1% larger or a few pixels over."""
    from pipeline.edit import premiere as pr
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    scale_k, center_k = pr.camera_keys(plan.get("camera") or [{"t": 0, "s": 1, "x": W / 2, "y": H / 2}], fps, W, H)
    out = []
    for (f, sc), (_, (cx, cy)) in zip(scale_k, center_k):
        s = sc / 100.0
        out.append({"t": f / fps, "s": s, "x": W / 2 - cx * W / s, "y": H / 2 - cy * H / s})
    return out


def premiere_segments(plan):
    """The recording's pieces on the frames Premiere's camera nest puts them (pipeline.edit.premiere.export's
    Recording track: each from round(t * fps) to the next one's, Python's round, half to even; its media from
    round(src_in * fps); a piece of no frames left out). The EditPass rounds with JavaScript's Math.round, half up:
    a piece starting on a half frame (S3's p1 piece at 1240.5) started a frame later, so every frame of it lagged."""
    fps, N, segs, out = plan["fps"], plan["durationInFrames"], plan["segments"], []
    f = lambda t: round(t * fps)
    for k, s in enumerate(segs):
        s0, s1 = f(s["t"]), (f(segs[k + 1]["t"]) if k + 1 < len(segs) else N)
        if s1 <= s0:
            continue
        out.append({**s, "t": s0 / fps, "dur": (s1 - s0) / fps,
                    **({"src_in": f(s["src_in"]) / fps} if s["type"] == "clip" else {})})
    return out


def body_props(plan, media):
    """The main body's EditPass props: the plan as it is, without its sound (ffmpeg mixes it) or its burned-in
    captions (the titles are layers), the pen marks over the cursor (Premiere's track order), its camera on
    Premiere's keys (premiere_camera) and its pieces on Premiere's frames (premiere_segments); its media linked."""
    media.run_file(plan["video"])
    for s in plan["segments"]:
        if s["type"] == "hold":
            media.run_file(s["still"])
    for c in plan.get("corrections") or []:
        media.run_file(c["plate"])
    if any(s.get("card") for s in plan["segments"]) or plan.get("overlays"):
        from pipeline.edit.slides import FONT        # a title card's font (pipeline.edit.premiere.bundle)
        media._put(Path(FONT), "fonts/arialbi.ttf")
    return {**plan, "narration": [], "click_sound": None, "powerup_sound": None, "captions": {**plan["captions"], "burn": False},
            "marks_over_cursor": True, "camera": premiere_camera(plan), "segments": premiere_segments(plan)}


def timeline(run, run_dir, approved_dir, out, ctx, pub):
    """Final's props: the main body (the approved sequence's camera nest, the EditPass) at the job's at_frame, the
    approved sequence's other video tracks and caption titles over it, then the final XML's tracks in order (its
    caption titles where its titles track is), url.mov's Motion from the job. Returns (props, the plan's path)."""
    job, L = ctx["job"], ctx["L"]
    seqj = job["sequences"][0]
    at, nin, nout = seqj["at_frame"], seqj["in_frame"], seqj["out_frame"]
    media = Media(pub, run_dir)
    plan_path, plan = approved_plan(run_dir, approved_dir)
    if nin != 0 or plan["durationInFrames"] != nout:
        raise SystemExit(f"the nest shows frames {nin} to {nout}; the approved plan has {plan['durationInFrames']}")
    box_hex = plan["settings"]["captions"].get("titles", {}).get("box_color") or "#5E5E5E"
    ax = Xml(next(approved_dir.glob("*_full.xml")))
    full = ax.seq(job["nest"])
    layers, body = [], None
    for t in ax.tracks(full, "video"):
        tn = t.get("MZ.TrackName") or ""
        if t.findtext("enabled") == "FALSE":
            continue
        clips = t.findall("clipitem")
        if tn == titles.TRACK and not clips:            # filled in Premiere from the round's job (R102)
            tj = json.loads((approved_dir / "caption_titles.json").read_text(encoding="utf-8"))
            if tj["sequence"] != job["nest"]:
                raise SystemExit(f"{approved_dir / 'caption_titles.json'} is {tj['sequence']!r}'s")
            layers += title_layers(tj, at, nin, nout, media, "nest", box_hex)
            continue
        for c in clips:
            cl = clip_of(c, ax)
            if cl["nest"]:                              # the camera sequence: the EditPass draws it
                nm = ax.by_id[cl["nest"]].findtext("name")
                if body or nm != f"{run} camera" or (cl["start"], cl["in"], cl["end"]) != (0, 0, nout):
                    raise SystemExit(f"{job['nest']}: its nest {nm!r} at {cl['start']} to {cl['end']} isn't the "
                                     "whole camera sequence the EditPass draws")
                body = {"at": at, "dur": nout - nin, "plan": body_props(plan, media)}
                continue
            lay = video_layer(cl, at, media, plan["fps"], nin, nout, tn)
            if lay:
                layers.append(lay)
    if body is None:
        raise SystemExit(f"{job['nest']} has no camera sequence")
    fx = Xml(ctx["xml"])
    for t in fx.tracks(fx.seq(fq.seq_name(run)), "video"):
        tn = t.get("MZ.TrackName") or ""
        clips = t.findall("clipitem")
        if tn == titles.TRACK and not clips:
            layers += title_layers(ctx["tj"], 0, 0, L["end"], media, "final", box_hex)
            continue
        for c in clips:
            lay = video_layer(clip_of(c, fx), 0, media, plan["fps"], track=tn)
            if lay:
                layers.append(lay)
    for m in seqj.get("motion") or []:                  # aidvClipMotion's (url.mov at its QuickArch03 place)
        hit = [x for x in layers if x["track"] == m["track"] and x["from"] == m["start_frame"]]
        if len(hit) != 1:
            raise SystemExit(f"no one clip on {m['track']} at frame {m['start_frame']} for its Motion")
        hit[0].update(position=m["position"], scale=[[0, float(m["scale"])]])
        hit[0].pop("center", None)
    media.prune()
    # every text here is a picture (captions, the stage's and overlays' frames) unless the plan has EditPass cards or
    # overlays: then the overlay fonts load (remotion/src/overlays/fonts.ts; its load stuck the intro and outro parts)
    text = any(s.get("card") for s in plan["segments"]) or bool(plan.get("overlays"))
    props = {"durationInFrames": L["end"], "fps": plan["fps"], "width": plan["width"], "height": plan["height"],
             "body": body, "layers": layers, "noOverlayFonts": not text}
    return props, plan_path


# ------------------------------------------------------------------------------------------------- the sound
def audio_events(xml, seq, at, lo, hi, level, tracks=None, skip=()):
    """Every sound clip of seq as Premiere plays it, its frames lo..hi placed from final frame at: [{file, channel,
    at, in, n (frames), gain (linear), pan, level, track, name}], a nested sequence's clips through it (its track
    sourcetrack names), level counting the nests above the clip (0: the final's own tracks). tracks: only these
    (1-based); skip: not these (0-based, as SOLO_MUTE)."""
    out = []
    for ti, t in enumerate(Xml.tracks(seq, "audio")):
        if (tracks is not None and ti + 1 not in tracks) or ti in skip or t.findtext("enabled") == "FALSE":
            continue
        for c in t.findall("clipitem"):
            cl = clip_of(c, xml)
            a0, b0 = max(cl["start"], lo), min(cl["end"], hi)
            if b0 <= a0 or not cl["enabled"]:
                continue
            i0 = cl["in"] + a0 - cl["start"]
            if cl["nest"]:
                if cl["gain"] != 1.0 or cl["pan"]:
                    raise SystemExit(f"{cl['name']}: a level or pan on a nested sequence's sound isn't handled")
                out += audio_events(xml, xml.by_id[cl["nest"]], at + a0 - lo, i0, i0 + b0 - a0, level + 1,
                                    tracks=[cl["channel"]])
                continue
            out.append({"file": str(cl["file"]["path"]), "channel": cl["channel"], "at": at + a0 - lo, "in": i0,
                        "n": b0 - a0, "gain": cl["gain"], "pan": cl["pan"], "level": level, "track": ti,
                        "name": cl["name"]})
    return out


def side_gains(ev):
    """(left, right) gain of a sound clip in Premiere's mix (GOTCHAS, measured 2026-10-16): a channel panned hard to a
    side plays there at its own level; a centred mono clip on the final's own tracks at the pan law's -3 dB a side,
    one inside a nested sequence at full level."""
    g, pan = ev["gain"], ev["pan"] or 0.0
    if abs(pan) >= 1.0:
        return (g, 0.0) if pan < 0 else (0.0, g)
    if pan:
        raise SystemExit(f"{ev['name']}: a pan of {pan} isn't handled")
    k = g * (10 ** (PAN_LAW_DB / 20) if ev["level"] == 0 else 1.0)
    return k, k


def mix_graph(events, frames, fps, channels):
    """ffmpeg's filter graph for the events (audio_events) over frames: each file once, split to its uses; each use
    its channel, cut to its frames, at its side gains, delayed to its place; summed (amix without normalizing) to
    exactly frames of sound, 48 kHz stereo. channels: {file: its channel count}. Returns (inputs, graph)."""
    spf = SR / fps
    files = sorted({e["file"] for e in events})
    lines, labels = [], []
    for i, f in enumerate(files):
        uses = [e for e in events if e["file"] == f]
        lines.append(f"[{i}:a]aresample={SR},aformat=sample_fmts=fltp,asplit={len(uses)}"
                     + "".join(f"[s{i}_{j}]" for j in range(len(uses))))
        for j, e in enumerate(uses):
            c = e["channel"] - 1
            if c >= channels[f]:
                raise SystemExit(f"{e['name']}: channel {e['channel']} of a {channels[f]}-channel file")
            gl, gr = side_gains(e)
            a, b, d = round(e["in"] * spf), round((e["in"] + e["n"]) * spf), round(e["at"] * spf)
            lines.append(f"[s{i}_{j}]atrim=start_sample={a}:end_sample={b},asetpts=PTS-STARTPTS,"
                         f"pan=stereo|c0={gl:.8f}*c{c}|c1={gr:.8f}*c{c},adelay=delays={d}S:all=1[e{i}_{j}]")
            labels.append(f"e{i}_{j}")
    total = round(frames * spf)
    lines.append("".join(f"[{x}]" for x in labels) + f"amix=inputs={len(labels)}:normalize=0:duration=longest:"
                 f"dropout_transition=0,apad=whole_len={total},atrim=end_sample={total}[mix]")
    return files, ";\n".join(lines)


def channels_of(path):
    r = subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout
    return int(r.strip().split(",")[0])


def mix(events, frames, fps, dst):
    """The events mixed by ffmpeg into dst, a 32-bit float WAV (no clipping, no limiter: the mix Premiere renders;
    ship limits it for the MP4)."""
    chans = {f: channels_of(f) for f in {e["file"] for e in events}}
    files, graph = mix_graph(events, frames, fps, chans)
    gp = dst.with_suffix(".graph.txt")
    gp.write_text(graph, encoding="utf-8")
    cmd = [tool("ffmpeg"), "-v", "error", "-y"]
    for f in files:
        cmd += ["-i", f]
    cmd += ["-/filter_complex", str(gp), "-map", "[mix]", "-c:a", "pcm_f32le", "-ar", str(SR), str(dst)]   # (ffmpeg
                                                                    # 9 has no -filter_complex_script: -/ reads a file)
    subprocess.run(cmd, check=True)
    return dst


def _tp_kernels(over=TP_OVERSAMPLE, taps=TP_TAPS):
    """The interpolation kernel of each point between two samples (p/over past the first, p = 1 .. over-1): a sinc
    windowed by a Kaiser window TP_TAPS samples either side, its DC gain 1. Index i weighs the sample i - taps
    before the point's own sample."""
    d = np.arange(-taps, taps)
    out = []
    for p in range(1, over):
        t = d + p / over
        k = np.sinc(t) * np.i0(TP_KAISER_BETA * np.sqrt(np.clip(1 - (t / taps) ** 2, 0, None))) / np.i0(TP_KAISER_BETA)
        out.append(k / k.sum())
    return out


def true_peaks(x):
    """Each sample's true peak, as BS.1770 measures it (TP_OVERSAMPLE times oversampled): x (samples, channels); the
    largest magnitude over the channels at the sample and at the points between it and the next. (samples,)"""
    n = len(x)
    tp = np.abs(x).max(axis=1).astype(np.float64)
    for c in range(x.shape[1]):
        col = x[:, c].astype(np.float64)
        for k in _tp_kernels():
            np.maximum(tp, np.abs(np.convolve(col, k)[TP_TAPS:TP_TAPS + n]), out=tp)
    return tp


def limit_envelope(need, attack_ms=LIMIT_ATTACK_MS, release_ms=LIMIT_RELEASE_MS, sr=SR):
    """The cut in dB (>= 0) at each sample: each sample's need (dB over the ceiling) eased in over attack_ms before
    it and out over release_ms after it (a raised cosine each way), the largest wherever two overlap; exactly 0
    away from every need. (samples,)"""
    a, r = max(1, round(attack_ms * sr / 1000)), max(1, round(release_ms * sr / 1000))
    w = np.concatenate([0.5 - 0.5 * np.cos(np.pi * np.arange(a) / a), 0.5 + 0.5 * np.cos(np.pi * np.arange(r + 1) / r)])
    env = np.zeros(len(need))
    idx = np.flatnonzero(need > 0)
    if not len(idx):
        return env
    breaks = np.flatnonzero(np.diff(idx) > a + r + 1)
    for j0, j1 in zip(np.r_[idx[0], idx[breaks + 1]], np.r_[idx[breaks], idx[-1]]):
        # one stretch over LIMIT_MAX_TOUCHED_MS already fails the mix check (M2), and costs a pass over every weight:
        # stop here rather than spend minutes on a section that is simply too hot
        if (j1 - j0 + a + r) * 1000 / sr > LIMIT_MAX_TOUCHED_MS:
            raise SystemExit(f"the mix is over the limiter's ceiling for {(j1 - j0) / sr:.2f} s from {j0 / sr:.3f} s: "
                             f"more than the {LIMIT_MAX_TOUCHED_MS} ms it may touch (a cue's pop, INTERVENTIONS B7, "
                             f"not a hot section): lower that section's level")
        seg = need[j0:j1 + 1]
        for i, wi in enumerate(w):                 # w[i] is the weight i - a samples after a need
            s, e = j0 + i - a, j1 + 1 + i - a
            cs, ce = max(s, 0), min(e, len(need))
            if cs < ce:
                np.maximum(env[cs:ce], seg[cs - s:ce - s] * wi, out=env[cs:ce])
    return env


def _spans(mask):
    """[(first, last + 1)] sample runs where mask is true."""
    d = np.diff(np.r_[0, mask.astype(np.int8), 0])
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def limit(x, ceiling_dbtp=LIMIT_DBTP, attack_ms=LIMIT_ATTACK_MS, release_ms=LIMIT_RELEASE_MS, sr=SR, local=()):
    """x with every true peak brought to ceiling_dbtp or under (INTERVENTIONS B7: a cue landing on a loud syllable
    must not fail R177): a cut eased in and out around each peak over it (limit_envelope), every other sample left
    exactly as it was. The cut is measured again and deepened where the result still peaks over (the gain changing
    between two samples moves the point between them), up to LIMIT_PASSES times. local: [from s, to s, dBTP] spans
    whose ceiling is lower than ceiling_dbtp (ship()'s answer to an AAC overshoot in one place). Returns (y, info)."""
    ceil = np.full(len(x), 10 ** (ceiling_dbtp / 20))
    for a_s, b_s, c_db in local:
        a_, b_ = max(0, int(a_s * sr)), min(len(x), int(math.ceil(b_s * sr)))
        ceil[a_:b_] = np.minimum(ceil[a_:b_], 10 ** (c_db / 20))
    db = lambda v: round(20 * math.log10(max(float(v), 1e-12)), 2)
    tp0 = true_peaks(x)
    need = np.where(tp0 > ceil, 20 * np.log10(np.maximum(tp0, 1e-12) / ceil), 0.0)
    y, env, tp, passes = x, np.zeros(len(x)), tp0, 0
    while (tp > ceil).any() and passes < LIMIT_PASSES:
        passes += 1
        env = limit_envelope(need, attack_ms, release_ms, sr)
        on = env > 0
        y = x.copy()
        y[on] = (x[on] * 10 ** (-env[on] / 20)[:, None]).astype(x.dtype)
        tp = true_peaks(y)
        over = tp > ceil
        need[over] += 20 * np.log10(tp[over] / ceil[over]) + 0.01
    spans = [[round(float(a) / sr, 3), round(float(b) / sr, 3), round(float(env[a:b].max()), 2)]
             for a, b in _spans(env > 0)]
    if (tp > ceil).any():
        deepest = sorted(spans, key=lambda s: -s[2])[:3]
        raise SystemExit(f"the limiter left a true peak of {db(tp.max())} dBTP at {tp.argmax() / sr:.3f} s, over its "
                         f"{ceiling_dbtp}, after {passes} passes (its deepest cuts, [from s, to s, dB]: {deepest})")
    return y, {"ceiling_dbtp": ceiling_dbtp, "attack_ms": attack_ms, "release_ms": release_ms, "passes": passes,
               "true_peak_before_dbtp": db(tp0.max()), "true_peak_after_dbtp": db(tp.max()),
               "max_cut_db": round(float(env.max()), 2), "touched_ms": round(int((env > 0).sum()) * 1000 / sr, 1),
               "spans_s": spans, **({"local_dbtp": [list(s_) for s_ in local]} if local else {})}


LIMIT_HOT_PAD_S = 0.1            # ship(): a spot where the AAC encode reads over, widened this much each side


def aac_hot_spots(mp4, y, local, ceiling_dbtp, sr=SR):
    """2026-11-12, module 07 B (07-C's final r2): where the MP4's sound reads over final.MIX_MAX_PEAK_DBTP, each spot
    widened LIMIT_HOT_PAD_S, with a lower ceiling for it: the limited sound's own true peak there (or the ceiling in
    force there, if lower) less the MP4's excess over the limit and LIMIT_AAC_STEP_DB. The encode overshot 1.2 dB on
    one syllable that r1's encode of the same sound didn't, and lowering the ceiling everywhere for it cut 203 spans
    (12.3 s, 1.45 dB) and failed M2. Returns [from s, to s, dBTP] spans (merged), or [] if none is found."""
    ch = y.shape[1]
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(mp4), "-vn", "-ar", str(sr), "-ac", str(ch), "-f",
                          "f32le", "-acodec", "pcm_f32le", "-"], capture_output=True, check=True).stdout
    m = np.frombuffer(raw, np.float32).reshape(-1, ch)
    n = min(len(m), len(y))
    tpm, tpy = true_peaks(m[:n]), true_peaks(y[:n])
    hot = _spans(tpm > 10 ** (final.MIX_MAX_PEAK_DBTP / 20))
    pad, out = round(LIMIT_HOT_PAD_S * sr), []
    for a, b in hot:
        a, b = max(0, a - pad), min(n, b + pad)
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    db = lambda v: 20 * math.log10(max(float(v), 1e-12))
    spans = []
    for a, b in out:
        here = min([ceiling_dbtp] + [c for s0, s1, c in local if s0 * sr < b and s1 * sr > a])
        c = min(here, db(tpy[a:b].max())) - (db(tpm[a:b].max()) - LIMIT_DBTP) - LIMIT_AAC_STEP_DB   # LIMIT_DBTP, not the gate: margin (Fable, R108)
        spans.append([round(float(a) / sr, 3), round(float(b) / sr, 3), round(float(c), 2)])
    return spans


def _stamp(p):
    """A file's identity for limiter.json: its name, size and a hash of its whole content (0.33 s for a final's
    mix.wav and MP4, 233 MB, on D:). Not its path or modification time (Fable's P1-L1): an archived run's files sit
    on G:, whose copies hold their times to 2 s (measured 2026-10-30: 400 of 400 files at an even second, no
    fraction), so a record that moved with its files must stay theirs. A hash of the first and last MB alone would
    miss a same-length mix changed in the middle (one cue's level)."""
    p = Path(p)
    h = hashlib.blake2b(digest_size=16)
    with open(p, "rb") as f:
        while b := f.read(1 << 22):
            h.update(b)
    return {"name": p.name, "size": p.stat().st_size, "blake2b": h.hexdigest()}


def ship(video, src, mp4, report, rounds=LIMIT_AAC_ROUNDS):
    """The MP4: the picture with src's sound (mix.wav) through limit() as AAC (mux). The MP4's true peak is measured as
    R177's check measures it; while it is over final.MIX_MAX_PEAK_DBTP (the AAC encode's own overshoot, which no fixed
    margin bounds: 0 to 0.1 dB on voice, 0.3 dB on the logo's music, 2 dB on a square wave; Fable's M1), the sound is
    limited again from src with the ceiling lowered where the MP4 reads over (aac_hot_spots, 2026-11-12), or, where no
    spot is found, everywhere by the encode's overshoot (the MP4's peak over the ceiling) plus LIMIT_AAC_STEP_DB,
    aiming the MP4 that far under the first ceiling, and muxed again, up to
    `rounds` more times, then it stops loudly. report (limiter.json): every round, and the mix.wav and MP4 it belongs
    to (mix_check trusts it only for those two files). src is left as it is: the checks that compare with Premiere's
    mix read it. The limited WAV is a working file, removed once the MP4 carries it. Returns the record."""
    report.unlink(missing_ok=True)
    ch = channels_of(src)
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(src), "-ar", str(SR), "-f", "f32le", "-acodec",
                          "pcm_f32le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).reshape(-1, ch)
    tmp, ceiling, tries, local = mp4.with_name(mp4.stem + ".limited.wav"), LIMIT_DBTP, [], []
    rec = {"mix": _stamp(src), "rounds": tries}
    try:
        for _ in range(rounds + 1):
            y, info = limit(x, ceiling, local=local)
            subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", str(ch), "-i",
                            "-", "-c:a", "pcm_f32le", str(tmp)], input=np.ascontiguousarray(y, np.float32).tobytes(),
                           check=True)
            mux(video, tmp, mp4)
            tries.append({**info, "mp4_true_peak_dbtp": loudness(mp4)["true_peak_dbtp"]})
            if tries[-1]["mp4_true_peak_dbtp"] <= final.MIX_MAX_PEAK_DBTP:
                break
            hot = aac_hot_spots(mp4, y, local, ceiling)   # 2026-11-12 (module 07 B): the ceiling lowered only where
            if hot:                                        # the encode reads over, not everywhere (aac_hot_spots)
                local = local + hot
            else:
                ceiling = round(ceiling - (tries[-1]["mp4_true_peak_dbtp"] - ceiling) - LIMIT_AAC_STEP_DB, 2)
    finally:
        tmp.unlink(missing_ok=True)
    last = tries[-1]
    rec.update({k: last[k] for k in ("ceiling_dbtp", "max_cut_db", "touched_ms", "spans_s", "mp4_true_peak_dbtp",
                                     "local_dbtp") if k in last},
               true_peak_before_dbtp=last["true_peak_before_dbtp"], mp4=_stamp(mp4),
               shipped=last["mp4_true_peak_dbtp"] <= final.MIX_MAX_PEAK_DBTP)
    report.write_text(json.dumps(rec, indent=1), encoding="utf-8")
    if not rec["shipped"]:
        raise SystemExit(f"{mp4.name}: true peak {last['mp4_true_peak_dbtp']} dBTP after the AAC encode, over "
                         f"{final.MIX_MAX_PEAK_DBTP}, after {len(tries)} rounds of the limiter (the last at "
                         f"{last['ceiling_dbtp']} dBTP); {report}")
    return rec


def limiter_verdict(out, mix_wav, mp4):
    """M2: what the limiter did to this MP4 (limiter.json), within LIMIT_MAX_CUT_DB and LIMIT_MAX_TOUCHED_MS. A record
    for another mix.wav or MP4 (a build that stopped between them, L1) isn't trusted: not ok. One whose mix.wav or MP4
    is gone (a pruned final, Fable's N-G) can't be verified: not ok, and it says so. No record: a folder built before
    the limiter (its MP4 carries mix.wav as it is), ok."""
    p = out / "limiter.json"
    if not p.exists():
        return {"ran": False, "ok": True}
    rec = json.loads(p.read_text(encoding="utf-8"))
    try:
        same = rec.get("mix") == _stamp(mix_wav) and rec.get("mp4") == _stamp(mp4)
    except FileNotFoundError as e:
        return {"ran": True, "ok": False, "why": f"{p.name} can't be verified: {Path(e.filename).name} is gone (pruned?)"}
    if not same:
        return {"ran": True, "ok": False, "why": f"{p.name} is another build's (its mix.wav or MP4 has changed)"}
    v = {"ran": True, "rounds": len(rec["rounds"]), "ceiling_dbtp": rec["ceiling_dbtp"],
         "max_cut_db": rec["max_cut_db"], "touched_ms": rec["touched_ms"], "spans_s": rec["spans_s"][:5],
         "n_spans": len(rec["spans_s"]), "mp4_true_peak_dbtp": rec["mp4_true_peak_dbtp"]}
    v["ok"] = bool(rec["shipped"] and v["max_cut_db"] <= LIMIT_MAX_CUT_DB and v["touched_ms"] <= LIMIT_MAX_TOUCHED_MS)
    return v


def limiter_line(v):
    """One line on what the limiter did (the console, COMPARE.md)."""
    if not v.get("ran"):
        return "the limiter didn't run (a folder built before it)"
    if "why" in v:
        return f"the limiter's record can't be trusted: {v['why']}"
    if not v["n_spans"]:
        return f"the limiter touched nothing (the MP4 {v['mp4_true_peak_dbtp']} dBTP)"
    return (f"the limiter cut {v['n_spans']} spans, {v['touched_ms']} ms, at most {v['max_cut_db']} dB (limits "
            f"{LIMIT_MAX_CUT_DB} dB, {LIMIT_MAX_TOUCHED_MS} ms), at {v['ceiling_dbtp']} dBTP in {v['rounds']} round(s); "
            f"the MP4 {v['mp4_true_peak_dbtp']} dBTP; first spans {v['spans_s']}")


def sound(run, approved_dir, out, ctx):
    """The final's mix and the checks' stems, each a WAV: mix.wav (everything), stems/approved.wav (the approved
    sequence alone, on its own clock, as inside the final), stems/cues.wav (the final with SOLO_MUTE's tracks and
    the nest muted: the stage's cues alone). Returns their paths and the events (sound_events.json)."""
    L, job = ctx["L"], ctx["job"]
    seqj = job["sequences"][0]
    fx, ax = Xml(ctx["xml"]), Xml(next(approved_dir.glob("*_full.xml")))
    fseq, full = fx.seq(fq.seq_name(run)), ax.seq(job["nest"])
    own = audio_events(fx, fseq, 0, 0, L["end"], 0)
    nest = audio_events(ax, full, seqj["at_frame"], seqj["in_frame"], seqj["out_frame"], 1)
    alone = audio_events(ax, full, 0, seqj["in_frame"], seqj["out_frame"], 1)
    cues = audio_events(fx, fseq, 0, 0, L["end"], 0, skip=fq.SOLO_MUTE)
    (out / "stems").mkdir(exist_ok=True)
    (out / "sound_events.json").write_text(json.dumps({"final": own + nest, "approved": alone, "cues": cues},
                                                      indent=0), encoding="utf-8")
    fps = ctx["sp"]["fps"]
    lock_wait("the mix")
    return {"mix": mix(own + nest, L["end"], fps, out / "mix.wav"),
            "approved": mix(alone, seqj["out_frame"] - seqj["in_frame"], fps, out / "stems" / "approved.wav"),
            "cues": mix(cues, L["end"], fps, out / "stems" / "cues.wav")}


# ------------------------------------------------------------------------------------------------- the render
def remove_tmp(d, tries=10):
    """The render's own temp folder (its bundle and Remotion's copies of every input, GOTCHAS), if its exit left it:
    a file the compositor still held made the script's own removal fail. Only an aidv-render-* folder in TEMP."""
    d = Path(d)
    if not (d.parent == TEMP and d.name.startswith("aidv-render-")):
        raise SystemExit(f"not a render's temp folder: {d}")
    for _ in range(tries):
        if not d.exists():
            return True
        shutil.rmtree(d, ignore_errors=True)
        time.sleep(3)
    print(f"could not remove {d}", flush=True)
    return False


def parts_of(n, size):
    return [(a, min(n, a + size) - 1) for a in range(0, n, size)]


def parts_job(todo, crf, concurrency, image_format=IMAGE_FORMAT, jpeg_quality=JPEG_QUALITY):
    """scripts/final.mjs's parts.json: the frame capture named only when it isn't PNG, so a default render's job is
    the same as before the switch."""
    job = {"parts": todo, "crf": crf, "concurrency": concurrency, "locks": [str(x) for x in LOCKS]}
    if image_format != "png":
        job.update(imageFormat=image_format, jpegQuality=jpeg_quality)
    return job


def render(props, pub, out, part=PART_FRAMES, crf=CRF, concurrency=CONCURRENCY, image_format=IMAGE_FORMAT,
           jpeg_quality=JPEG_QUALITY):
    """Final rendered in parts (scripts/final.mjs, one bundle), each checked for its frame count, joined without
    re-encoding into out/video.mp4. A part already made is kept (a stopped render resumes); a short one is made
    again once. Returns (video, {"render_s": the parts' own render seconds, "wall_s": all of it, the bundle and
    any wait for LOCKS included})."""
    pp, d = out / "final_props.json", out / "parts"
    pp.write_text(json.dumps(props), encoding="utf-8")
    d.mkdir(exist_ok=True)
    parts = [{"a": a, "b": b, "out": str(d / f"part_{i:02d}.mp4")} for i, (a, b) in enumerate(parts_of(
        props["durationInFrames"], part))]
    t0, part_s = time.time(), 0
    for attempt in (1, 2):
        for p in parts:                                  # a short part (a render stopped mid-way) is made again
            if Path(p["out"]).exists() and final.video_frames(p["out"], props["fps"]) != p["b"] - p["a"] + 1:
                Path(p["out"]).unlink()
        todo = [p for p in parts if not Path(p["out"]).exists()]
        if not todo:
            break
        jp = out / "render_parts.json"
        jp.write_text(json.dumps(parts_job(todo, crf, concurrency, image_format, jpeg_quality)), encoding="utf-8")
        lock_wait("the Remotion render")
        env = {**os.environ, "TEMP": str(TEMP), "TMP": str(TEMP)}   # C: (NTFS): Chrome's blob store fails on G:
        r = subprocess.run(["node", "scripts/final.mjs", str(pp), str(pub), str(jp)], cwd=REMOTION, env=env,
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        for line in r.stdout.splitlines():
            if line.startswith("{"):
                print(line, flush=True)
                got = json.loads(line)
                part_s += got.get("seconds") or 0
                if got.get("tmp"):
                    remove_tmp(Path(got["tmp"]))
        if r.returncode:
            print(r.stderr[-3000:], flush=True)
    bad = [p["out"] for p in parts if not Path(p["out"]).exists()]
    if bad:
        raise SystemExit(f"parts not rendered: {bad}")
    lst = d / "parts.txt"
    lst.write_text("".join(f"file '{Path(p['out']).as_posix()}'\n" for p in parts), encoding="utf-8")
    video = out / "video.mp4"
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    str(video)], check=True)
    n = final.video_frames(video, props["fps"])
    if n != props["durationInFrames"]:
        raise SystemExit(f"{video}: {n} frames joined, {props['durationInFrames']} wanted")
    return video, {"render_s": part_s, "wall_s": round(time.time() - t0)}


class LambdaFailed(Exception):
    """--lambda could not give the picture (refused before any spend, or failed after): main() renders it locally."""


LAMBDA_MAX_FRAMES = 50000          # the main Lambda's 300 s timeout covers about 59,000 frames at the default split
LAMBDA_DEADLINE_S = 1200           # final_lambda.mjs killed after this (its own progress deadline is 900 s)
LAMBDA_CACHE_ENV = "AIDV_LAMBDA_CACHE_MB"   # job F3 (2026-11-27, off unless set; 300 proved): the Lambda render's
                                   # OffthreadVideo frame cache in MB. Remotion's default is half the function's
                                   # memory (888 MB of 2048); with Chrome the Lambda falls under 100 MB free, the
                                   # compositor halves its cache for good after each frame (888 -> 3 MB in 4 s,
                                   # CloudWatch), its every-5-frames prune then empties it and a seek into OBS's
                                   # 250-frame keyframe spacing ends in "No frame found" (N21 x3, N22, N23; GOTCHAS)


def lambda_cache_bytes(env=None):
    """AIDV_LAMBDA_CACHE_MB as bytes, or None when unset (Remotion's default). A value that isn't a whole number of
    MB from 64 to 1536 is refused (a SystemExit before any upload), so a typo never runs with a surprise cache."""
    v = (os.environ if env is None else env).get(LAMBDA_CACHE_ENV, "").strip()
    if not v:
        return None
    if not re.fullmatch(r"[0-9]+", v) or not 64 <= int(v) <= 1536:
        raise SystemExit(f"{LAMBDA_CACHE_ENV}={v!r}: a whole number of MB from 64 to 1536 (300 is the proved value)")
    return int(v) * 1024 * 1024


def lambda_site(run, out_name=""):
    """The Remotion site's name for a run's output folder (deleted after each render: a site is public, and one kept
    for the next round saved nothing, its public files uploaded again in full; DONE.md). Per output folder, so two
    finals of one run on Lambda at once don't delete each other's site."""
    slug = lambda t: re.sub(r"[^a-z0-9-]+", "-", t.lower()).strip("-")
    tail = slug(out_name)[-40:].strip("-")     # the output folder kept (its end, the round): the run's name is cut
    head = slug(f"aidv-{run}")[:60 - len(tail) - 1].strip("-") if tail else slug(f"aidv-{run}")[:60]
    return f"{head}-{tail}" if tail else head.strip("-")


LAMBDA_FPL_MAX = 300               # frames per Lambda at most: about 255 s a chunk against the function's 300 s


def lambda_site_sweep(site):
    """After final_lambda.mjs has exited (its uploads drained): list sites/<site>/ in the tagged Remotion bucket with
    the AWS CLI, delete anything there, list again. True only when S3 confirms the site is gone; False when objects
    remain or S3 can't be read. Never trusts node's own cleanup line (Fable review 2, 2026-11-11: a failed deploy's
    uploads can land after deleteSite's empty listing)."""
    env = {**os.environ, "MSYS_NO_PATHCONV": "1"}

    def aws(*args):
        r = subprocess.run(["aws", *args, "--region", "us-east-1", "--output", "json"], capture_output=True, text=True,
                           env=env, timeout=120)
        if r.returncode:
            raise RuntimeError(r.stderr.strip()[:300])
        return json.loads(r.stdout) if r.stdout.strip() else {}
    try:
        buckets = [b["Name"] for b in aws("s3api", "list-buckets").get("Buckets", [])
                   if b["Name"].startswith("remotionlambda-useast1-")]
        if not buckets:          # nothing listed is not proof (node may use another identity; Fable review 3, S1)
            return False
        for b in buckets:
            def left():
                return bool(aws("s3api", "list-objects-v2", "--bucket", b, "--prefix", f"sites/{site}/",
                                "--max-items", "1").get("Contents"))
            if left():
                subprocess.run(["aws", "s3", "rm", f"s3://{b}/sites/{site}/", "--recursive", "--region",
                                "us-east-1"], capture_output=True, text=True, env=env, timeout=300)
                if left():
                    return False
        return True
    except Exception:            # noqa: BLE001 - any doubt keeps the warning (the marker stays)
        return False


def run_node_logged(cmd, cwd, log_path, deadline_s, on_line=None):
    """Run cmd with stdout read line by line (each passed to on_line) and stderr to log_path, never a pipe (a full
    stderr pipe blocks the child forever; Fable review 2026-11-11). Killed at deadline_s. Returns (rc, timed_out)."""
    import threading
    with open(log_path, "w", encoding="utf-8", errors="replace") as err:
        p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=err, text=True, encoding="utf-8",
                             errors="replace")
        timed_out = threading.Event()

        def kill():
            timed_out.set()
            p.kill()
        t = threading.Timer(deadline_s, kill)
        t.start()
        try:
            for line in p.stdout:
                if on_line:
                    on_line(line)
            rc = p.wait()
        finally:
            t.cancel()
    return rc, timed_out.is_set()


def render_lambda(props, pub, out, site, crf=CRF, image_format=IMAGE_FORMAT, jpeg_quality=JPEG_QUALITY,
                  frames_per_lambda=None, keep_site=False, deadline_s=LAMBDA_DEADLINE_S):
    """R559: the same Final composition and props rendered on Remotion Lambda (remotion_lambda/final_lambda.mjs: the
    site uploaded with the public folder, the render split across Lambdas, the MP4 downloaded, S3 tidied on every
    path; the site deleted unless keep_site, since a site is public), into out/video.mp4 as render() writes it, its
    frame count checked. AWS credentials: the default chain, nothing passed. Returns (video, {"render_s", "wall_s",
    "lambda"}). Raises LambdaFailed (main() then renders locally): before any upload when the props draw live text
    (Lambda's Chrome has none of the house fonts) or are longer than the function can render; after, when the render
    fails. out/LAMBDA_SITE_LEFT.txt is written before node starts and removed only when S3 itself confirms the site
    gone (lambda_site_sweep), so a build killed mid-render leaves the warning behind. Job F3 (both off unless set):
    AIDV_LAMBDA_CACHE_MB caps the Lambdas' frame cache (lambda_cache_bytes); AIDV_LAMBDA_LOCK_LIGHT=1 with
    tools/video_round.py's token lends the render lock from the bundle's end to node's exit (render_lock.Lender)."""
    if frames_per_lambda and frames_per_lambda > LAMBDA_FPL_MAX:
        raise LambdaFailed(f"{frames_per_lambda} frames per Lambda: over {LAMBDA_FPL_MAX} (a chunk would time out)")
    if not props.get("noOverlayFonts"):
        raise LambdaFailed("the props draw live overlay text (noOverlayFonts false): the house fonts aren't on Lambda")
    if props["durationInFrames"] > LAMBDA_MAX_FRAMES:
        raise LambdaFailed(f"{props['durationInFrames']} frames: over the function's {LAMBDA_MAX_FRAMES}")
    if not (LAMBDA_DIR / "node_modules" / "@remotion" / "lambda").exists():
        raise LambdaFailed(f"run npm install in {LAMBDA_DIR} first")
    pp, video = out / "final_props.json", out / "video.mp4"
    pp.write_text(json.dumps(props), encoding="utf-8")
    video.unlink(missing_ok=True)
    frames_per_lambda = frames_per_lambda or max(LAMBDA_MIN_FPL, -(-props["durationInFrames"] // LAMBDA_MAX))
    got_mp4 = out / "video_lambda.mp4"
    got_mp4.unlink(missing_ok=True)
    (out / "render_lambda_failed.json").unlink(missing_ok=True)
    jp = out / "render_lambda_job.json"
    job = {"out": str(got_mp4), "site": site, "crf": crf, "imageFormat": image_format, "jpegQuality": jpeg_quality,
           "framesPerLambda": frames_per_lambda, "keepSite": keep_site, "deadlineS": max(60, deadline_s - 300)}
    cache = lambda_cache_bytes()
    if cache:                                  # job F3: only when set, so the job file is the same as before without
        job["offthreadVideoCacheSizeInBytes"] = cache
    jp.write_text(json.dumps(job), encoding="utf-8")
    lock_wait("the Lambda render's bundle")
    t0, seen = time.time(), {}
    lender = render_lock.Lender.from_env(say=lambda s: print(s, flush=True))   # job F3: None unless switched on

    def on_line(line):
        if line.startswith("{"):
            print(line.rstrip(), flush=True)
            try:
                got = json.loads(line)
            except ValueError:
                return
            seen[got.get("stage")] = got
            if lender and got.get("stage") in ("upload", "site"):   # the bundle made: S3 and Lambda work from here
                lender.lend()
    log = out / "lambda_node.log"
    left_file = out / "LAMBDA_SITE_LEFT.txt"
    msg = (f"WARNING: the Remotion site {site} may still be in S3 (public, with the raw recording): remove it with "
           f"python remotion_lambda/teardown.py --site={site} --yes")
    if not keep_site:                          # written first: a build killed from here on leaves it behind
        left_file.write_text(msg + "\n", encoding="utf-8")
    try:
        rc, timed_out = run_node_logged(["node", "final_lambda.mjs", str(pp), str(pub), str(jp)], LAMBDA_DIR, log,
                                        deadline_s, on_line)
        if not keep_site:
            if lambda_site_sweep(site):
                left_file.unlink(missing_ok=True)
            else:
                print(msg, flush=True)
    finally:                                   # job F3: the lock back before anything local runs (or the fallback)
        if lender:
            lender.retake()                    # RuntimeError at its cap: no local step runs without the lock
    lock_rec = lender.record() if lender else None
    done = seen.get("done")
    if done is not None and (cache or lock_rec):
        done = {**done, **({"cache_mb": cache // (1024 * 1024)} if cache else {}),
                **({"render_lock": lock_rec} if lock_rec else {})}
    if rc or timed_out or not done or not got_mp4.exists():
        why = ("killed at its deadline" if timed_out else (seen.get("error") or {}).get("error") or f"exit {rc}")
        (out / "render_lambda_failed.json").write_text(json.dumps(
            {"why": why, "cost_usd": (seen.get("error") or {}).get("cost_usd"), "log": str(log),
             "at": time.strftime("%Y-%m-%d %H:%M:%S"),
             **({"cache_mb": cache // (1024 * 1024)} if cache else {}),
             **({"render_lock": lock_rec} if lock_rec else {})}, indent=1), encoding="utf-8")
        tail = log.read_text(encoding="utf-8", errors="replace")[-3000:] if log.exists() else ""
        print(tail, flush=True)
        got_mp4.unlink(missing_ok=True)
        raise LambdaFailed(f"the Lambda render failed: {why} (log {log})")
    # Lambda's H.264 carries only the BT.709 matrix tag: primaries and transfer set as the local render's are, in the
    # bitstream, without re-encoding (GOTCHAS 2026-11-11: Remotion Lambda)
    r = subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(got_mp4), "-c", "copy", "-bsf:v",
                        "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
                        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-color_range",
                        "tv", str(video)], capture_output=True, text=True, errors="replace")
    got_mp4.unlink(missing_ok=True)
    if r.returncode:
        video.unlink(missing_ok=True)
        raise LambdaFailed(f"re-tagging Lambda's MP4 failed: {r.stderr.strip()[-300:]}")
    n = final.video_frames(video, props["fps"])
    if n != props["durationInFrames"]:
        video.unlink(missing_ok=True)
        raise LambdaFailed(f"{video}: {n} frames from Lambda, {props['durationInFrames']} wanted")
    return video, {"render_s": done["render_s"], "wall_s": round(time.time() - t0), "lambda": done}


def render_picture(a, props, pub, out, run, render_fn=None, lambda_fn=None):
    """The picture, locally (render()) or with --lambda on Remotion Lambda, falling back to the local render when
    Lambda refuses or fails. Returns (video, took, render_json_extra)."""
    render_fn, lambda_fn = render_fn or render, lambda_fn or render_lambda
    if a.on_lambda:
        try:
            video, took = lambda_fn(props, pub, out, lambda_site(run, out.name), a.crf, a.image_format,
                                    a.jpeg_quality, a.frames_per_lambda)
            return video, took, {"renderer": "lambda", "frames_per_lambda": took["lambda"]["frames_per_lambda"]}
        except LambdaFailed as e:
            print(f"--lambda: {e}; rendering locally instead", flush=True)
            video, took = render_fn(props, pub, out, a.part, a.crf, a.concurrency, a.image_format, a.jpeg_quality)
            return video, took, {"part_frames": a.part, "concurrency": a.concurrency, "renderer": "local",
                                 "lambda_fallback": str(e)}
    video, took = render_fn(props, pub, out, a.part, a.crf, a.concurrency, a.image_format, a.jpeg_quality)
    return video, took, {"part_frames": a.part, "concurrency": a.concurrency}


def render_checked(a, props, pub, out, run, finish, render=None):
    """The picture (render_picture), then finish(video, took, extra) -> (stems, the checks). Build 4a: a Lambda
    render whose only stop is R558's black on a chunk boundary (r558.lambda_chunk_black: 05-A r2's frame 1525) is
    rendered once more, by itself, into the same folder; its first checks are kept as checks_remotion_first.json and
    render.json's lambda_rerender says why and what the first render cost. Once only: a second such frame stands as a
    stop. Returns (checks, stems, took)."""
    from pipeline.edit import r558
    render = render or render_picture
    video, took, extra = render(a, props, pub, out, run)
    stems, chk = finish(video, took, extra)
    why = r558.lambda_chunk_black(chk or {}, extra, STOP_CHECKS)
    if why:
        print(f"{why}: rendering the picture once more on Lambda (build 4a)", flush=True)
        (out / "checks_remotion_first.json").write_text(json.dumps(chk, indent=1, default=str), encoding="utf-8")
        first = {"why": why, "render_s": took.get("render_s"),
                 "cost_usd": (took.get("lambda") or {}).get("cost_usd"), "checks": "checks_remotion_first.json"}
        video, took, extra = render(a, props, pub, out, run)
        extra = {**extra, "lambda_rerender": first}
        stems, chk = finish(video, took, extra)
    return chk, stems, took


def render_json(took, mp4, a, extra):
    """render.json's content; without --lambda the keys and order it always had."""
    d = {**took, "mp4": str(mp4), "props": "final_props.json"}
    if "part_frames" in extra:
        d["part_frames"] = extra["part_frames"]
    d["crf"] = a.crf
    if "concurrency" in extra:
        d["concurrency"] = extra["concurrency"]
    d["image_format"] = a.image_format
    d.update({k: v for k, v in extra.items() if k not in ("part_frames", "concurrency")})
    if a.image_format == "jpeg":
        d["jpeg_quality"] = a.jpeg_quality
    return d


def mux(video, wav, dst):
    """The picture with the mix as AAC (Premiere's export carries AAC too)."""
    lock_wait("the AAC encode")
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(video), "-i", str(wav), "-map", "0:v:0", "-map",
                    "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", f"{AAC_KBPS}k", "-ar", str(SR),
                    "-movflags", "+faststart", str(dst)], check=True)
    return dst


# ------------------------------------------------------------------------------------------------- the checks
def cut(src, a, b, dst):
    """Seconds a to b of src's sound as a 16-bit 48 kHz stereo WAV (Premiere's preset for the mix check)."""
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(src), "-vn", "-af",
                    f"aresample={SR},atrim=start_sample={round(a * SR)}:end_sample={round(b * SR)},"
                    "asetpts=PTS-STARTPTS", "-ac", "2", "-c:a", "pcm_s16le", str(dst)], check=True)
    return dst


def loudness(path, a=None, b=None):
    """Integrated LUFS, true peak (dBTP) and LRA of path's sound (seconds a to b). A trimmed stream starts abruptly,
    and ebur128's resampler reads a tone that starts at full level up to 0.5 dB high (Fable, 2026-10-30: a faded
    12 kHz tone -1.20 whole, -0.60 from 0.1 s on); voice reads true, so compare's sections are fine."""
    trim = f"atrim=start={a}:end={b}," if a is not None else ""
    r = subprocess.run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af",
                        f"{trim}ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace").stderr
    s = r[r.rfind("Summary:"):]
    get = lambda k: float(re.search(rf"{k}:\s+(-?[\d.]+|-inf)", s).group(1).replace("-inf", "-120"))
    return {"lufs": get("I"), "true_peak_dbtp": get("Peak"), "lra": get("LRA")}


def mix_check(out, ctx, mp4, stems):
    """final_quick's mix check (mix_spans, mix_judge) on the Remotion final: the final's spans cut from the MP4's
    sound, the stage's cues alone from stems["cues"], the approved sequence's from stems["approved"]; the
    doubled-voice test's final spans from the lossless mix (it is sample for sample: Premiere's own runs on its PCM
    exports, never its AAC), their true peaks judged on the same spans cut from the MP4 (the sound that ships, the
    limiter and the AAC encode's overshoot included); the approved sequence's own mix judged for none (it ships only
    inside the final's spans, and never passes the limiter). Also the whole MP4's loudness against R177 (near -14
    LUFS, true peak at most -1 dBTP) and what the limiter did (limiter_verdict, M2). out/mix_check/mix_check.json."""
    sp, L, fps = ctx["sp"], ctx["L"], ctx["sp"]["fps"]
    spans, solo, cues, st = fq.mix_spans(sp, L, ctx["spans_doc"], fps)
    d = out / "mix_check"
    d.mkdir(exist_ok=True)
    lossless = {"body_stay", "carry_stay"}
    lock_wait("the mix check")
    for role, v in spans.items():
        for k, (a, b) in v.items():
            src = (stems["approved"] if role == "approved" else stems["cues"] if k in solo
                   else stems["mix"] if k in lossless else mp4)
            cut(src, a, b, d / f"{role}_{k}.wav")
            if src == stems["mix"]:
                cut(mp4, a, b, d / f"mp4_{k}.wav")
    peak = lambda r, k: (None if r == "approved" else str(d / f"mp4_{k}.wav") if k in lossless and k not in solo
                         else str(d / f"{r}_{k}.wav"))
    res = fq.mix_judge(spans, solo, cues, st, lambda r, k: str(d / f"{r}_{k}.wav"), sp,
                       (fq.seq_name(ctx["plan"]["run_id"]), ctx["job"]["nest"]), peak_wav=peak)
    whole = loudness(mp4)
    res["whole_mp4"] = {**whole, "r177_ok": abs(whole["lufs"] + 14.0) <= 1.0
                        and whole["true_peak_dbtp"] <= final.MIX_MAX_PEAK_DBTP}
    res["limiter"] = limiter_verdict(out, stems["mix"], mp4)
    res["ends_in_silence"] = tail.ends_in_silence(mp4)              # R321, S11: the music has faded out
    res["sources"] = {"final": str(mp4), "final_lossless": [str(stems["mix"]), sorted(lossless)],
                      "solo": str(stems["cues"]), "approved": str(stems["approved"])}
    res["ok"] = all((res["ok"], res["whole_mp4"]["r177_ok"], res["limiter"]["ok"], res["ends_in_silence"]["ok"]))
    (d / "mix_check.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


STOP_CHECKS = ("mix", "scan", "privacy", "r558", "s4", "r572")   # the checks whose failure stops the round (R558:
                                                       # black, jumps; S4: heard silence on the final's sound, build 4a;
                                                       # R572: a click, drop-out or repeat in the final's voice)


def r558_check(out, mp4):
    """R558 (VIDEO_RULES X11, K17): no black frames outside the intended fades, no jump inside a camera move, on
    the round's MP4 against its final_props.json (pipeline.edit.r558; the scan kept in out/r558_scan.npz)."""
    from pipeline.edit import r558
    pp = out / "final_props.json"
    if not pp.exists():
        return {"ok": True, "skipped": "no final_props.json"}
    res = r558.check_mp4(mp4, json.loads(pp.read_text(encoding="utf-8")), cache=out / "r558_scan.npz")
    for st in res["stops"]:
        print(f"R558 STOP: {st}")
    return res


def s4_check(out, mp4, ctx):
    """S4 (R25, R473; build 4a): heard silence on the round's MP4, last word to next first word, with the final's
    own short sounds (clicks, power-ups, pops, whooshes) not splitting a gap (pipeline.edit.s4_heard; the levels kept
    in out/s4_levels.npz)."""
    from pipeline.edit import s4_heard
    try:
        res = s4_heard.check_final_dir(out, mp4, ctx["plan"], ctx["sp"]["fps"])
    except Exception as err:     # Fable 4a finding 4: a measuring fault mustn't lose the rest of checks_remotion.json
        res = {"ok": False, "error": repr(err), "stops": [f"S4 not measured ({err!r}): measure it again"]}
    for st in res.get("stops") or []:
        print(f"S4 STOP: {st}")
    return res


def r572_check(out, mp4, ctx):
    """R572 (S12, 2026-11-14): no click before a line's first word, no drop-out inside a line, no line said twice, on
    the round's MP4 (pipeline.edit.r572; faster-whisper's hearing of it kept in out/r572_heard.json, the result in
    out/r572.json). AIDV_R572_HEAR=0 skips the hearing (repeats then rest on the precheck's clip verdicts)."""
    import os
    from pipeline.edit import r572
    try:
        res = r572.check_final_dir(out, mp4, ctx["plan"], ctx["sp"]["fps"],
                                   hear=os.environ.get("AIDV_R572_HEAR", "1") != "0")
    except Exception as err:     # as s4_check: a measuring fault mustn't lose the rest of checks_remotion.json
        res = {"ok": False, "error": repr(err), "stops": [f"R572 not measured ({err!r}): measure it again"]}
    for st in res.get("stops") or []:
        print(f"R572 STOP: {st}")
    return {k: v for k, v in res.items() if k != "findings"}


def checks(run_dir, approved_dir, out, ctx, mp4, stems):
    """The measured checks on the MP4: mix, oval scan, call to action, privacy. out/checks_remotion.json."""
    from pipeline.privacy import final_check
    run = ctx["plan"]["run_id"]
    got = {}
    m = mix_check(out, ctx, mp4, stems)
    got["mix"] = {"ok": m["ok"], "difference_db": m["difference_db"], "peaks_over": m["peaks_over"],
                  "doubled_voice_ok": m["doubled_voice"]["ok"], "whole_mp4": m["whole_mp4"], "limiter": m["limiter"],
                  "ends_in_silence": m["ends_in_silence"],
                  "cues_off_own_level": m["cue_levels_lufs"]["off_own_level"]}
    lock_wait("the oval scan")
    s = fq.scan(None, out, run, video=mp4, approved_dir=approved_dir)
    got["scan"] = {k: s[k] for k in ("ok", "frames_box_up", "compared", "match_mean", "match_max", "ring_frames",
                                     "by_source")}
    got["scan"].update(worst_match=s["worst_match"][:5], sync_off=s["sync_off"][:5], ring=s["ring"][:5])
    lock_wait("the call-to-action check (its Remotion stills)")
    c = fq.cta_check(None, out, run, video=mp4)
    got["cta"] = {"thanks_for_watching": c["thanks_for_watching"], "series_card_face": c["series_card"]["face"],
                  "series_card_findings": c["series_card"]["findings"]}
    lock_wait("the privacy check")
    p = final_check.check(run_dir, out, approved_dir, video=mp4, out=out / "privacy_final")
    got["privacy"] = {"ok": p["ok"], "problems": p["problems"],
                      "masks": [{k: r[k] for k in ("id", "why", "verdict", "frames_checked", "leak_frames",
                                                   "suspect_frames")} for r in p["masks"]]}
    got["r558"] = r558_check(out, mp4)
    got["s4"] = s4_check(out, mp4, ctx)
    got["r572"] = r572_check(out, mp4, ctx)
    (out / "checks_remotion.json").write_text(json.dumps(got, indent=1, default=str), encoding="utf-8")
    return got


# ------------------------------------------------------------------------------------------------- the comparison
SSIM_FLAG = 0.95                 # a frame whose SSIM (all planes) is under this differs: well under the bulk (S3's
PSNR_FLAG = 26.0                 # pair: 5% of frames under SSIM 0.978 and PSNR 28.2 dB, two lossy encodes of text
                                 # scaled by two different filters), so a span flagged is something drawn differently
SPAN_GAP = 15                    # flagged frames this close are one span
SAMPLE_EVERY_S = 45              # the normal moments' spacing on the sheets
SHEET_ROWS = 4                   # pairs per contact sheet


def frame_scores(theirs, mine, d):
    """SSIM and PSNR of every frame, mine against theirs, in one ffmpeg pass: [(frame, ssim_all, ssim_y, psnr)]."""
    s_log, p_log = d / "ssim.log", d / "psnr.log"
    lock_wait("the frame comparison")
    esc = lambda p: str(p).replace("\\", "/").replace(":", "\\:")
    # both are BT.709 limited range (Premiere's untagged): tagged alike, so no colour conversion comes between them
    same = "setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=tv"
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(theirs), "-i", str(mine), "-filter_complex",
                    f"[0:v]{same},split=2[a1][a2];[1:v]{same},split=2[b1][b2];"
                    f"[a1][b1]ssim=stats_file='{esc(s_log)}'[o1];"
                    f"[a2][b2]psnr=stats_file='{esc(p_log)}'[o2]", "-map", "[o1]", "-f", "null", "-", "-map",
                    "[o2]", "-f", "null", "-"], check=True)
    ss = {}
    for line in s_log.read_text().splitlines():
        m = re.search(r"n:(\d+) Y:([\d.]+).* All:([\d.]+)", line)
        if m:
            ss[int(m.group(1)) - 1] = (float(m.group(3)), float(m.group(2)))
    ps = {}
    for line in p_log.read_text().splitlines():
        m = re.search(r"n:(\d+) .*psnr_avg:([\d.]+|inf)", line)
        if m:
            ps[int(m.group(1)) - 1] = 99.0 if m.group(2) == "inf" else float(m.group(2))
    return [(k, *ss[k], ps.get(k, 0.0)) for k in sorted(ss)]


def spans_of(flagged, gap=SPAN_GAP):
    """Sorted frame numbers grouped into spans [first, last] wherever they are within gap frames."""
    out = []
    for k in flagged:
        if out and k - out[-1][1] <= gap:
            out[-1][1] = k
        else:
            out.append([k, k])
    return out


def section(k, L):
    """Where a final frame is, in David's words."""
    if k < L["nest_at"]:
        return "the intro"
    if k < L["outro_at"]:
        return "the main body"
    if k < L["logo_at"]:
        return "the outro"
    return "the logo"


def what_at(k, props):
    """The layers drawn at final frame k (the body as "the screen recording"), bottom to top."""
    b = props["body"]
    got = ["the screen recording"] if b and b["at"] <= k < b["at"] + b["dur"] else []
    return got + [x["name"] for x in props["layers"] if x["from"] <= k < x["from"] + x["dur"]]


DIFF_BLOCK = 40                  # diff_box's cells (px)
DIFF_MIN = 6.0                   # a cell whose mean difference is under this many levels isn't outlined


def diff_box(a, b, block=DIFF_BLOCK):
    """Where two RGB frames differ most: the cells (block px) whose mean difference is at least half the worst
    cell's and DIFF_MIN, joined around the worst into its bounding box [x0, y0, x1, y1]; None when no cell
    reaches DIFF_MIN (compression noise alone)."""
    dd = np.abs(a.astype(np.int16) - b.astype(np.int16)).mean(axis=2)
    h, w = dd.shape[0] // block, dd.shape[1] // block
    cells = dd[:h * block, :w * block].reshape(h, block, w, block).mean(axis=(1, 3))
    top = float(cells.max())
    if top < DIFF_MIN:
        return None
    ys, xs = np.nonzero(cells >= max(DIFF_MIN, top / 2))
    return [int(xs.min()) * block, int(ys.min()) * block, int(xs.max() + 1) * block, int(ys.max() + 1) * block]


def sheets(rows, d, stem):
    """Contact sheets of side-by-side pairs, Premiere left, Remotion right, 960 x 540 each, a label over each pair and
    the region that differs most outlined on both: d/<stem>_NN.jpg. rows: [(label, premiere RGB, remotion RGB)]."""
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 22)
    w, h, lab = 960, 540, 34
    made = []
    for i in range(0, len(rows), SHEET_ROWS):
        part = rows[i:i + SHEET_ROWS]
        im = Image.new("RGB", (2 * w + 8, len(part) * (h + lab)), (24, 24, 24))
        dr = ImageDraw.Draw(im)
        for j, (label, pa, pb) in enumerate(part):
            y = j * (h + lab)
            dr.text((8, y + 5), label, font=font, fill=(255, 220, 0))
            box = diff_box(pa, pb)
            for x, arr, who in ((0, pa, "Premiere"), (w + 8, pb, "Remotion")):
                fr = Image.fromarray(arr).resize((w, h), Image.LANCZOS)
                fd = ImageDraw.Draw(fr)
                if box:
                    fd.rectangle([box[0] // 2 - 3, box[1] // 2 - 3, box[2] // 2 + 3, box[3] // 2 + 3],
                                 outline=(255, 0, 255), width=2)
                fd.rectangle([0, h - 30, 120, h], fill=(0, 0, 0))
                fd.text((6, h - 28), who, font=font, fill=(255, 255, 255))
                im.paste(fr, (x, y + lab))
        p = d / f"{stem}_{i // SHEET_ROWS + 1:02d}.jpg"
        im.save(p, quality=90)
        made.append(p)
    return made


def compare(theirs, mine, out, ctx, props):
    """Premiere's H.264 of the final against the Remotion MP4: lengths and rates, SSIM and PSNR at every frame, the
    spans under SSIM_FLAG or PSNR_FLAG with a side-by-side still of each span's worst frame, a sample of normal moments,
    the loudness of both overall and per section. out/compare/compare.json and the sheets; COMPARE.md beside the
    MP4 (the facts; the reading of the sheets is added by hand)."""
    from pipeline.edit import premiere as pr
    d = out / "compare"
    d.mkdir(exist_ok=True)
    L, fps = ctx["L"], ctx["sp"]["fps"]
    probe = lambda p: json.loads(subprocess.run(
        [tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate,width,height",
         "-of", "json", str(p)], capture_output=True, text=True, check=True).stdout)["streams"][0]
    seqs = {k: fq.video_seq(p, fps) for k, p in (("premiere", theirs), ("remotion", mine))}
    res = {"premiere": str(theirs), "remotion": str(mine),
           "frames": {k: s.frames for k, s in seqs.items()}, "rate": {k: probe(p)["r_frame_rate"] for k, p in
                                                                      (("premiere", theirs), ("remotion", mine))}}
    if len(set(res["frames"].values())) != 1 or len(set(res["rate"].values())) != 1:
        res["error"] = "the two differ in length or rate: no frame-by-frame comparison"
        (d / "compare.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
        return res
    scores = frame_scores(theirs, mine, d)
    tc = lambda k: pr.timecode(k, fps)
    by = {k: (sa, sy, p) for k, sa, sy, p in scores}
    flagged = [k for k, sa, sy, p in scores if sa < SSIM_FLAG or p < PSNR_FLAG]
    spans = []
    for a, b in spans_of(flagged):
        worst = min(range(a, b + 1), key=lambda k: by[k][0])
        spans.append({"from": tc(a), "to": tc(b + 1), "frames": [a, b], "length_s": round((b - a + 1) / fps, 2),
                      "worst": tc(worst), "worst_frame": worst, "ssim": round(by[worst][0], 4),
                      "psnr": round(by[worst][2], 1), "section": section(worst, L), "what": what_at(worst, props)})
    secs = {"the intro": (0, L["nest_at"]), "the main body": (L["nest_at"], L["outro_at"]),
            "the outro": (L["outro_at"], L["logo_at"]), "the logo": (L["logo_at"], L["end"])}
    res["frames_compared"] = len(scores)
    res["thresholds"] = {"ssim": SSIM_FLAG, "psnr_db": PSNR_FLAG, "span_gap_frames": SPAN_GAP}
    res["per_section"] = {n: {"frames": b - a, "ssim_mean": round(float(np.mean([by[k][0] for k in range(a, b)])), 4),
                              "ssim_min": round(min(by[k][0] for k in range(a, b)), 4),
                              "psnr_mean": round(float(np.mean([by[k][2] for k in range(a, b)])), 2),
                              "flagged_frames": sum(1 for k in flagged if a <= k < b)} for n, (a, b) in secs.items()}
    res["flagged_frames"], res["spans"] = len(flagged), spans
    # the loudness, overall and per section (seconds on the final)
    lock_wait("the loudness comparison")
    res["loudness"] = {"whole": {k: loudness(p) for k, p in (("premiere", theirs), ("remotion", mine))},
                       "sections": {n: {k: loudness(p, a / fps, b / fps) for k, p in (("premiere", theirs),
                                                                                     ("remotion", mine))}
                                    for n, (a, b) in secs.items()}}
    res["loudness"]["short_term"] = short_term_diff(theirs, mine, d)
    # the stills: each span's worst frame (the worst 24 spans), then a normal moment every SAMPLE_EVERY_S
    pick = sorted(spans, key=lambda s: s["ssim"])[:24]
    pick = sorted(pick, key=lambda s: s["worst_frame"])
    flagged_set = set(flagged)
    normal = [k for k in range(round(5 * fps), L["end"], round(SAMPLE_EVERY_S * fps)) if k not in flagged_set]
    want = sorted({s["worst_frame"] for s in pick} | set(normal))
    got = {k: seqs[k].frames_at(want) for k in seqs}

    for old in list(d.glob("differs_*.jpg")) + list(d.glob("normal_*.jpg")):   # an earlier run's sheets
        old.unlink()

    def label(k):
        return (f"{tc(k)}  {section(k, L)}  SSIM {by[k][0]:.3f}  PSNR {by[k][2]:.1f} dB  "
                + ", ".join(w for w in what_at(k, props)[-3:])[:90])
    diff_sheets = sheets([(label(s["worst_frame"]), got["premiere"][s["worst_frame"]],
                           got["remotion"][s["worst_frame"]]) for s in pick], d, "differs")
    norm_sheets = sheets([(label(k), got["premiere"][k], got["remotion"][k]) for k in normal], d, "normal")
    res["sheets"] = {"differs": [str(p) for p in diff_sheets], "normal": [str(p) for p in norm_sheets]}
    for s in spans:
        s["on_sheet"] = s in pick
    (d / "compare.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def short_term_diff(theirs, mine, d, limit_lu=1.0):
    """Short-term loudness (3 s windows, every 0.1 s) of both, and the spans where they differ by over limit_lu."""
    def st(p):
        r = subprocess.run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(p), "-vn", "-af",
                            "ebur128=framelog=info", "-f", "null", "-"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace").stderr
        return {round(float(m.group(1)), 1): float(m.group(2)) for m in
                re.finditer(r"t:\s*([\d.]+)\s+TARGET.*?S:\s*(-?[\d.]+|-inf)", r) if m.group(2) != "-inf"}
    a, b = st(theirs), st(mine)
    ts = sorted(set(a) & set(b))
    off = [t for t in ts if a[t] > -50 and abs(a[t] - b[t]) > limit_lu]
    spans = []
    for t in off:
        if spans and t - spans[-1][1] <= 0.5:
            spans[-1][1] = t
        else:
            spans.append([t, t])
    worst = lambda s: max((abs(a[t] - b[t]) for t in ts if s[0] <= t <= s[1]), default=0)
    return {"windows": len(ts), "max_diff_lu": round(max((abs(a[t] - b[t]) for t in ts if a[t] > -50), default=0), 2),
            "mean_diff_lu": round(float(np.mean([b[t] - a[t] for t in ts if a[t] > -50])), 2) if ts else None,
            "spans_over": [{"from_s": s[0], "to_s": s[1], "max_diff_lu": round(worst(s), 2)} for s in spans]}


def compare_md(res, out, mp4, render_s, chk):
    """COMPARE.md, for David: the reading of the sheets first (compare/why.md, written by hand after looking at
    them, kept across runs), then the measured facts."""
    lw = res.get("loudness", {}).get("whole", {})
    rate = res["rate"]["premiere"].split("/")
    lines = ["# The Remotion final against Premiere's (R277)", "",
             f"- Remotion's: `{mp4}`", f"- Premiere's: `{res['premiere']}`",
             f"- Both {res['frames']['premiere']} frames at {int(rate[0]) / int(rate[1]):g} frames a second."
             if "error" not in res else f"- {res['error']}"]
    if render_s is not None:
        lines.append(f"- Remotion rendered the picture in {render_s // 60} min {render_s % 60} s.")
    lines.append("")
    why = out / "compare" / "why.md"
    if why.exists():
        lines += [why.read_text(encoding="utf-8").rstrip(), ""]
    if "error" in res:
        (out / "COMPARE.md").write_text("\n".join(lines), encoding="utf-8")
        return
    lines += ["## The numbers", "", "### Picture", "", "| Part | Frames | Mean SSIM | Lowest SSIM | Mean PSNR | Frames that differ |",
              "|---|---|---|---|---|---|"]
    for n, v in res["per_section"].items():
        lines.append(f"| {n} | {v['frames']} | {v['ssim_mean']} | {v['ssim_min']} | {v['psnr_mean']} dB | "
                     f"{v['flagged_frames']} |")
    lines += ["", f"A frame differs when its SSIM is under {res['thresholds']['ssim']} or its PSNR under "
              f"{res['thresholds']['psnr_db']} dB: {res['flagged_frames']} of {res['frames_compared']} frames, "
              f"in {len(res['spans'])} spans.", "", "| From | To | Worst at | SSIM | Where | On screen |",
              "|---|---|---|---|---|---|"]
    for s in res["spans"][:60]:
        lines.append(f"| {s['from']} | {s['to']} | {s['worst']} | {s['ssim']} | {s['section']} | "
                     f"{', '.join(s['what'][-3:])[:80]} |")
    lines += ["", "Sheets (Premiere left, Remotion right; the region that differs most outlined in magenta):", ""]
    lines += [f"- `{p}`" for p in res["sheets"]["differs"]]
    lines += ["", "Normal moments, one every 45 s:", ""] + [f"- `{p}`" for p in res["sheets"]["normal"]]
    lines += ["", "### Sound", "", "| | Premiere | Remotion |", "|---|---|---|"]
    for k, lab in (("lufs", "Integrated (LUFS)"), ("true_peak_dbtp", "True peak (dBTP)"), ("lra", "Range (LU)")):
        lines.append(f"| {lab} | {lw['premiere'][k]} | {lw['remotion'][k]} |")
    for n, v in res["loudness"]["sections"].items():
        lines.append(f"| {n}, LUFS / dBTP | {v['premiere']['lufs']} / {v['premiere']['true_peak_dbtp']} | "
                     f"{v['remotion']['lufs']} / {v['remotion']['true_peak_dbtp']} |")
    stt = res["loudness"]["short_term"]
    if stt["mean_diff_lu"] is not None:
        lines += ["", f"Short-term loudness (3 s windows): Remotion's averages {stt['mean_diff_lu']:+} LU against "
                  f"Premiere's, at most {stt['max_diff_lu']} LU apart; {len(stt['spans_over'])} spans over 1 LU.", ""]
    lim = (chk or {}).get("mix", {}).get("limiter")
    if lim:
        lines += [f"Remotion's mix only: {limiter_line(lim)} ({'pass' if lim['ok'] else 'FAIL'}).", ""]
    if chk:
        lines += ["### The measured checks on the Remotion MP4", ""]
        m = chk.get("mix", {})
        lines.append(f"- Mix: {'pass' if m.get('ok') else 'FAIL'} (joins {m.get('difference_db')}, the whole "
                     f"{m.get('whole_mp4', {}).get('lufs')} LUFS, {m.get('whole_mp4', {}).get('true_peak_dbtp')} dBTP)")
        if m.get("ends_in_silence"):                     # R321, S11 (Fable's N5)
            e = m["ends_in_silence"]
            lines.append(f"- Ends in silence: {'pass' if e['ok'] else 'FAIL'} ({tail.line(e)})")
        s = chk.get("scan", {})
        lines.append(f"- Oval scan: {'pass' if s.get('ok') else 'FAIL'} ({s.get('compared')} frames compared, mean "
                     f"{s.get('match_mean')} levels, ring frames {s.get('ring_frames')})")
        c = chk.get("cta", {})
        lines.append(f"- Call to action: the series card {c.get('series_card_face', {}).get('gap_px')} px from the "
                     "face; \"Thanks for Watching!\" " + ", ".join(
                         f"{x.get('ratio_median')}:1 (worst {x.get('ratio_worst')}:1)" if "ratio_median" in x
                         else str(x.get("error")) for x in c.get("thanks_for_watching", [])))
        p = chk.get("privacy", {})
        lines.append(f"- Privacy: {'pass' if p.get('ok') else 'FAIL'} "
                     f"({', '.join(f'{x['why']} {x['verdict']}' for x in p.get('masks', []))})")
        r = chk.get("r558", {})
        lines.append(f"- No black, no jumps (R558, X11, K17): {'pass' if r.get('ok', True) else 'FAIL'}"
                     + "".join(f"; {x}" for x in r.get("stops", [])))
        lines.append("")
    (out / "COMPARE.md").write_text("\n".join(lines), encoding="utf-8")


# ------------------------------------------------------------------------------------------------- main
def stage_render(sp, pub, out, **kw):
    """stage.render, after LOCKS (plan_final's stand-in), through pipeline.edit.stage_reuse (speed build (a): a clip
    nothing has changed in is linked from the render that made it; AIDV_STAGE_REUSE=0 draws every clip)."""
    lock_wait("the stage's Remotion render")
    from pipeline.edit import stage_reuse
    return stage_reuse.render(sp, pub, out, **kw)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run_dir")
    ap.add_argument("steps")
    ap.add_argument("approved_dir")
    ap.add_argument("--pip", required=True, help="the placement's folder in the run (pip_spans.json, pip_job.json)")
    box = ap.add_mutually_exclusive_group(required=True)
    box.add_argument("--still", action="store_true", help="R245: the box the placement's still through every stay")
    box.add_argument("--renders", help="the HeyGen renders' folder in the run (<segment id>_*.mp4, III-NN or IV-NN; R297: the oval clips cut "
                     "from them as final_quick cuts them, drawn as the final XML's clips)")
    ap.add_argument("--out", required=True, help="a new folder in the run, e.g. final_remotion_r1")
    ap.add_argument("--clips", default=None, help="use the stage clips already rendered in this folder (read only)")
    ap.add_argument("--no-render", action="store_true", help="the stage clips are in --out already")
    ap.add_argument("--check-only", action="store_true", help="only the checks (and --compare), on the folder's MP4")
    ap.add_argument("--compare", default=None, help="Premiere's H.264 of the same final, to compare with")
    ap.add_argument("--compare-only", action="store_true", help="with --check-only: the comparison alone (the "
                    "checks' results read from checks_remotion.json)")
    ap.add_argument("--part", type=int, default=PART_FRAMES, help="frames per Remotion render call")
    ap.add_argument("--crf", type=int, default=CRF)
    ap.add_argument("--concurrency", type=int, default=CONCURRENCY)
    ap.add_argument("--image-format", choices=("png", "jpeg"), default=IMAGE_FORMAT,
                    help="each frame's capture before the encode (R366)")
    ap.add_argument("--jpeg-quality", type=int, default=JPEG_QUALITY)
    ap.add_argument("--lambda", dest="on_lambda", action="store_true",
                    help="R559: render the picture on Remotion Lambda (AWS us-east-1) instead of this machine; the "
                         "sound, the mux and the checks stay local (off by default)")
    ap.add_argument("--frames-per-lambda", type=int, default=None,
                    help="with --lambda (default: the length over LAMBDA_MAX, at least LAMBDA_MIN_FPL)")
    a = ap.parse_args(argv)
    if a.on_lambda:
        lambda_cache_bytes()                   # job F3: a bad AIDV_LAMBDA_CACHE_MB stops here, before any work
    run_dir, approved_dir = Path(a.run_dir).resolve(), Path(a.approved_dir).resolve()
    out, pipd = run_dir / a.out, (run_dir / a.pip).resolve()
    if re.fullmatch(r"final_r\d+\w*", out.name) or any(out.glob("*_final.prproj")):
        raise SystemExit(f"{out} is (or holds) a Premiere final: use a new folder, e.g. final_remotion_r1")
    out.mkdir(parents=True, exist_ok=True)
    pub = out / "public"
    renders = (run_dir / a.renders).resolve() if a.renders else None
    ctx = fq.plan_final(run_dir, a.steps, approved_dir, out, pipd, a.still, renders, a.clips, a.no_render,
                        render=stage_render)
    if ctx["rc"]:
        return ctx["rc"]
    run = ctx["plan"]["run_id"]
    print(json.dumps({"c7": ctx["found"]["c7"], "placement": ctx["found"]["placement"],
                      "length": ctx["report"]["timecodes"]}, indent=1))
    if ctx["problems"]:
        print("the plan's checks found problems (final_quick would not build): stopping")
        return 1
    mp4 = out / MP4_NAME.format(run=run)
    render_s, chk = None, None
    if not a.check_only:
        props, plan_path = timeline(run, run_dir, approved_dir, out, ctx, pub)
        if plan_path.read_bytes() != (run_dir / "edit_plan.json").read_bytes():
            print(f"note: the main body is drawn from {plan_path}, the stage was planned on the run's edit_plan.json")

        early = None                                   # speed build (b): the sound checked before the picture
        if audio_gate.enabled():
            early = sound(run, approved_dir, out, ctx)
            if not audio_gate.run(out, ctx, early)["ok"]:
                audio_gate.clear_stale(out, mp4)
                print("the final's sound fails S4 or R572: stopping before the picture (audio_gate.json; "
                      "AIDV_AUDIO_GATE=0 leaves it to the MP4's checks)")
                return 1

        def finish(video, took, extra):                # the sound, the mux, render.json and the checks
            for stale in (mp4, out / "limiter.json"):  # a build that stops before the mux leaves no MP4 to check (L1)
                stale.unlink(missing_ok=True)
            stems_ = early or sound(run, approved_dir, out, ctx)
            lim = ship(video, stems_["mix"], mp4, out / "limiter.json")
            print(limiter_line(limiter_verdict(out, stems_["mix"], mp4)))
            print(f"  {json.dumps({k: lim[k] for k in ('ceiling_dbtp', 'max_cut_db', 'touched_ms', 'mp4_true_peak_dbtp')})}")
            shutil.rmtree(out / "parts", ignore_errors=True)
            (out / "render.json").write_text(json.dumps(render_json(took, mp4, a, extra), indent=1),
                                             encoding="utf-8")
            return stems_, checks(run_dir, approved_dir, out, ctx, mp4, stems_)
        chk, stems, took = render_checked(a, props, pub, out, run, finish)
        render_s = took["render_s"]
    else:
        props = json.loads((out / "final_props.json").read_text(encoding="utf-8"))
        stems = {"mix": out / "mix.wav", "approved": out / "stems" / "approved.wav", "cues": out / "stems" / "cues.wav"}
        rj = out / "render.json"
        render_s = json.loads(rj.read_text(encoding="utf-8"))["render_s"] if rj.exists() else None
    if chk is not None:
        pass                                              # the render's own checks (render_checked)
    elif a.compare_only and a.check_only and (out / "checks_remotion.json").exists():
        chk = json.loads((out / "checks_remotion.json").read_text(encoding="utf-8"))
    else:
        chk = checks(run_dir, approved_dir, out, ctx, mp4, stems)
    print(json.dumps(chk, indent=1, default=str)[:6000])
    if chk.get("mix", {}).get("ends_in_silence"):         # R321, S11, beside the limiter's line (Fable's N5)
        print(tail.line(chk["mix"]["ends_in_silence"]))
    if a.compare:
        res = compare(Path(a.compare).resolve(), mp4, out, ctx, props)
        compare_md(res, out, mp4, render_s, chk)
        print(json.dumps({k: v for k, v in res.items() if k not in ("spans",)}, indent=1, default=str)[:6000])
    return 0 if all(chk.get(k, {}).get("ok", True) for k in STOP_CHECKS) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
