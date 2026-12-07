"""The final in the Quick Series design (R231, R232, R235, R237, R241 to R243; R195, R96, R204): the whole video as one
Premiere sequence, for David to export.

    python -m pipeline.edit.ppro.final_quick runs/<run_id> <avatar steps.json> <approved review folder>
        --pip=<pip folder> (--renders=<renders folder> | --still) [--out=final_rN] [--clips=<folder>] [--no-render]
        [--no-premiere] [--build-only] [--mix-check] [--scan] [--frames] [--cta-check] [--flat | --avatar-render]

The stage is layers, each on its own track (David's qs1b notes A.2: "Layered in Premiere, not burned in. I want to
move things around."; pipeline.edit.stage.layers_quick): Cityscape (its picture), Cards (the roadmap card and its
growth, the Part 1 hand-over, the recap card: renders), Avatar (with the still, R245/R252: its picture with linear
Scale and Center keys, and the zoom-down into the oval and the oval's growth as short renders; with HeyGen renders, one
render of him per clip), Avatar box, Series card (its own composition), Subscribe (the animation rendered alone),
then the url and the captions. --flat: the stage as one render per clip on "Avatar stage", as before.

--still (R245: no HeyGen, the avatar one picture for the whole video; GAPS_PLAN 2b): the box's stays are the
placement's still (pip_job.json's corner pictures), each faded as pipeline.edit.pip's review places it, through to the
outro; no render plan (avatar_iv_plan.json), no renders or their check. The run's intro and outro are what
pipeline.edit.still_avatar register made them, so the intro's clip ends after the carried sentence and the box's first
stay goes on as the stage's own last frame of the oval (stage.meets_stage: no step at the hand-over); a last stay
up at the main body's end is the outro clip's first frame. Without it (--renders), Section A's path, unchanged:

  * the intro: pipeline.edit.stage's Quick Series stage (plan_quick: the cityscape, the left third, the zoom-down into
    the oval), with the steps file's series card (R243) drawn over its first seconds;
  * the main body: the approved sequence nested untouched (R195), and above it the picture-in-picture oval through
    the placement's stays (the pip folder's pip_spans.json, R237's P55): each stay from the Avatar IV renders
    (pip_render.oval_clips: frame-sized transparent clips of each render seen through the oval at its spot, placed by
    time, with R100's handles as media), fading FADE_S in and out (Opacity keys David can move), hidden for voice only
    between (R224). The box's first stay is the intro's render's (R237): the intro's own oval while its clip runs, then
    its still (pip_job's corner picture, as round 7) until the Avatar V intro render carries it. No clip of a render
    has sound: the narration is the nested sequence's own (checked in the mix, mix_check's "doubled voice");
  * the outro: the stage's outro (R235: the oval's still up as the main body's last word dies away, growing into the
    left third beside the recap card), the call to action with the stage's Remotion subscribe animation (R243, its
    whoosh, bell and click, R235), David's url.mov as a clip (R232), the hard cut to the logo outro (R96, R204);
  * the captions: the avatar's lines as editable titles (R102, R126), placed by the stage's rules (R213: bottom
    centre at full frame, beside the card in the left third, middle left through the call to action), and a copy of
    each approved caption the intro's stage would cover.
In a copy of the approved review project (R61, R104: never opened itself; built only when Premiere has no project
open), by aidvStageReview: one sequence "<run> final", the approved sequence nested on V1 at the intro's join.
The measured checks run before Premiere (the stage's stills, C7, the outro's oval, the placement against everything it
keeps clear of); --mix-check measures Premiere's own mix; --scan checks Premiere's H.264 export of the sequence
(pipeline.edit.ppro.exports) frame by frame: the oval shows the planned render frame at every frame it is up, and
nothing a caption or a mark draws comes within CLEAR_PX of it (the page's own greys and oranges, as the recording shows
them there, don't count: scan).
"""
import argparse
import json
import os
import math
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from pipeline.config import ROOT, run_path
from pipeline.edit import cta as ctas
from pipeline.edit import camera as cam
from pipeline.edit import pip, pip_render, stage
from pipeline.edit import premiere as pr
from pipeline.edit.ppro import final, logo as logo_mod, titles
from pipeline.edit.ppro.bridge import call, start
from pipeline.edit.ppro.project import BINS

MARKER = "Final check"
PIP_MARKER = "PiP"
BOX_TRACK = "Avatar box"
URL_TRACK = "Call to action (url)"
STAGE_TRACK = "Avatar stage"     # --flat: the stage as one Remotion render per clip
# the stage's layers (stage.layers_quick; David's qs1b notes A.2), bottom to top, each on its own track: the avatar
# over the cards as the stage draws him, the series card and the subscribe animation over him
LAYER_TRACKS = {"city": "Cityscape", "cards": "Cards", "avatar": "Avatar", "series": "Series card",
                "subscribe": "Subscribe"}
STILL_WHAT = "the still"         # box_frames' and the scan's name for a frame of the still (the corner's picture)
INTRO_STILL_WHAT = "the intro's still"   # the first stay after the intro clip, the stage's own picture of it
OUTRO_STILL_WHAT = "the outro's still"   # a last stay up at the end, the outro clip's first frame


def seq_name(run):
    return f"{run} final"


# ------------------------------------------------------------------------------------------------- the media
def sounds_for(run_dir, plan):
    """The stage's sound cues, made in code (tools/overlay_sounds.py, R158; R235's whoosh and bell) at the plan's
    click level, and R137's click."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("overlay_sounds", ROOT / "tools" / "overlay_sounds.py")
    snd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(snd)
    peak = (plan.get("click_sound") or {}).get("peak_dbfs") or -24.0 + plan["loudness"]["effects_gain_db"]
    sounds = {k: Path(snd.write(k, peak)) for k in ("pop", "tick", "whoosh", "bell", "roll", "storm")}   # R318
    sounds["click"] = run_dir / plan["click_sound"]["src"]
    return sounds


def logo_media(run_dir, plan):
    """The logo outro (R96, R204: its music at the voice's loudness, in stereo): the last final's, or made for a run
    with none (pipeline.edit.ppro.logo, GAPS_PLAN 3)."""
    return logo_mod.media(run_dir, plan)


def still_stays(spans_doc, pjob):
    """--still: the box's stays after its first (the intro's, build_xml), each the still at its corner (pip_job.json's
    pngs, as pipeline.edit.pip's review places them) with pip.fades' fades: records shaped as oval_clips' (segment
    STILL_WHAT, spot, f0, f1, fades, file)."""
    N = spans_doc["frames"]
    return [{"segment": STILL_WHAT, "spot": s["spot"], "f0": s["f0"], "f1": s["f1"], "fades": pip.fades(s, N),
             "file": str(Path(pjob["pngs"][s["spot"]]))} for s in spans_doc["spans"][1:] if s["spot"] != "hidden"]


def jobs_of(sp, clips, out, layered=False, png=True):
    """--clips: the stage jobs the clips were rendered from (stage_jobs.json beside their clips/ folder), checked
    against this plan's (stage.render_jobs: the same props for every clip and part, or the clips are another
    plan's; layered, png: the final's layers, a stage review's clips are not them) and copied into the final's own
    folder, where tools/remotion_ctas.py reads them (--cta-check); the clips' build is only read. Returns the copy, or
    None when the clips' folder holds no jobs file (the frame counts, layout(), are then the only check)."""
    src, dst = Path(clips).parent / "stage_jobs.json", Path(out) / "stage_jobs.json"
    if not src.exists():
        return None
    norm = lambda jobs: json.loads(json.dumps({j["key"]: [j.get("id"), j["props"]] for j in jobs}, sort_keys=True))
    want_jobs = stage.render_jobs(sp, Path(out), layered=layered, png=png)[0]
    got, want = norm(json.loads(src.read_text(encoding="utf-8"))["jobs"]), norm(want_jobs)
    clip_keys = {j["key"] for j in want_jobs if j.get("clip")}       # every clip and part this plan renders; a
    if any(got.get(k) != want.get(k) for k in clip_keys | set(got)):   # still job a later --only made is checked
        missing = sorted(k for k in clip_keys if k not in got)
        raise SystemExit(f"the clips in {clips} were rendered from another stage plan ({src})"
                         + (f", without {missing}" if missing else "") + ": render them again")
    if src.resolve() != dst.resolve():
        shutil.copy2(src, dst)
    return dst


def stage_pictures(sp, clips, still):
    """stage.meets_stage's pictures, the stage's own frames of the oval (rendered with the stage clips): {"intro":
    clips/intro_oval_still.png or None, "outro": clips/outro_oval_still.png or None (--still only: a render's last
    stay is its oval clip)}. A picture planned but missing, or one drawing anything outside the oval's box at its
    corner, stops the build."""
    from PIL import Image
    meet = stage.meets_stage(sp)
    h = sp["pip"]["handover"]
    got = {"intro": (Path(clips) / "intro_oval_still.png", h["intro_spot"]) if meet["intro"] else None,
           "outro": (Path(clips) / "outro_oval_still.png", h["outro_spot"]) if meet["outro"] and still else None}
    for k, v in got.items():
        if v is None:
            continue
        png, spot = v
        if not png.exists():
            raise SystemExit(f"{png} is missing: render the stage again (its {k}_oval_still job)")
        a = np.asarray(Image.open(png).convert("RGBA"))[..., 3].copy()
        cx, cy = pip.corners(a.shape[1], a.shape[0])[spot]
        a[cy - pip.OVAL_H // 2 - 1:cy + pip.OVAL_H // 2 + 2, cx - pip.OVAL_W // 2 - 1:cx + pip.OVAL_W // 2 + 2] = 0
        if a.max() > 0:                                  # (a pixel of margin: an anti-aliased edge, Fable w3 F5)
            ys, xs = np.nonzero(a)
            raise SystemExit(f"{png} draws outside the oval at the {spot} corner (x {xs.min()} to {xs.max()}, y "
                             f"{ys.min()} to {ys.max()}): not the stage's oval alone; what the stage still draws "
                             "there (a card, the backdrop) ends after the intro clip")
    return {k: (v[0] if v else None) for k, v in got.items()}


def outro_meets(stills, meet, N, outro_spot):
    """--still with the box up at the main body's end (stage_pictures' "outro"): its last stay shows the outro clip's
    first frame (outro_oval_still.png), which the clip takes over at the same spot. Changes stills in place; True
    when it did."""
    last = stills[-1] if stills else None
    if meet.get("outro") and last and last["f1"] == N and last["spot"] == outro_spot:
        last.update({"file": str(meet["outro"]), "segment": OUTRO_STILL_WHAT})
        return True
    return False


def renders_ok(renders, ids):
    """The renders a final uses passed their check (research/heygen_plan/photo_look/body_check.py: frames, rate,
    length, sound against the upload at 0 ms lag): its check.json beside them."""
    ck = Path(renders) / "check.json"
    if not ck.exists():
        raise SystemExit(f"{ck} missing: check the renders first (body_check.py)")
    got = {c["id"]: c for c in json.loads(ck.read_text(encoding="utf-8"))}
    bad = [k for k in ids if not (got.get(k) or {}).get("ok")]
    if bad:
        raise SystemExit(f"renders not checked or failed: {bad}")


# ------------------------------------------------------------------------------------------------- the sequence
def still_clip(track, ids, files, png, a, b, fade, fin, fout, fps, W, H, name):
    """A frame-sized PNG of the oval (the box's still) from a to b with its fades, as pipeline.edit.pip's review."""
    s_in = int(3600 * fps)
    c = pr.clipitem(track, ids, name, a, b, s_in, s_in + b - a, 12 * s_in, fps, alpha="straight")
    files.el(c, Path(png), frames=12 * s_in, w=W, h=H)
    pr.motion(c)
    k = [(s_in, 0.0), (s_in + fade, 100.0)] if fin else [(s_in, 100.0)]
    k += [(s_in + b - a - fade, 100.0), (s_in + b - a, 0.0)] if fout else [(s_in + b - a, 100.0)]
    pr.opacity(c, k)


def oval_clip(track, ids, files, rec, at, fade, fps, W, H, until):
    """One stay of the box from its render's oval clip (pip_render.oval_clips): the stay's frames, the clip's handles
    kept as media, its fades as Opacity keys (in the clip's own frames, as the stills'). A stay up at the main body's
    end stops at until, where the outro's stage takes the oval over (Fable, final_r4: never above the stage's oval)."""
    end = min(at + rec["f1"], until)
    i0, i1 = rec["f0"] - rec["clip_f0"], end - at - rec["clip_f0"]
    c = pr.clipitem(track, ids, f"avatar {rec['segment']} {rec['spot']}", at + rec["f0"], end, i0, i1,
                    rec["frames"], fps, alpha="straight")
    files.el(c, Path(rec["file"]), frames=rec["frames"], w=W, h=H)
    pr.motion(c)
    k = [(i0, 0.0), (i0 + fade, 100.0)] if rec["fades"]["in"] else [(i0, 100.0)]
    k += [(i1 - fade, 100.0), (i1, 0.0)] if rec["fades"]["out"] else [(i1, 100.0)]
    pr.opacity(c, k)


def layout(sp, N, clips, logo, fps, layers=None):
    """Where everything sits on the final sequence, in frames. layers (stage.layers_quick): each rendered layer's clip
    its span's length (and the subscribe animation's long enough); "box_from" and "box_until", where the box's first
    stay starts and its last ends (with the still's picture, at the zoom-down's end and the growth's start)."""
    nf = lambda p: final.video_frames(p, fps)
    nest_at = sp["nest_at"]
    outro_at = nest_at + N - round(stage.OUTRO_FADE_S * fps)     # the outro fades in over the main body's last 0.8 s
    if layers is not None:
        for l in layers:
            if l["src"] == "render" and nf(clips / f"{l['key']}.mov") != l["b"] - l["a"]:
                raise SystemExit(f"{clips / (l['key'] + '.mov')} isn't the {l['key']} layer's {l['b'] - l['a']} frames: "
                                 "render it again")
            if l["src"] == "clip" and nf(clips / l["file"]) < l["in"] + l["b"] - l["a"]:
                raise SystemExit(f"{clips / l['file']} holds fewer frames than the {l['key']} layer places")
        by = {l["key"]: l for l in layers}
        n_i, n_o = sp["intro"]["durationInFrames"], sp["outro"]["durationInFrames"]
        t3 = outro_at + n_o
        on = lambda l: 0 if l["kind"] == "intro" else outro_at
        return {"nest_at": nest_at, "intro_end": n_i, "outro_at": outro_at, "logo_at": t3, "logo_frames": nf(logo),
                "end": t3 + nf(logo), "N": N, "layered": True,
                "box_from": by["intro_zoom"]["b"] if "intro_zoom" in by else n_i,
                "box_until": outro_at + by["outro_grow"]["a"] if "outro_grow" in by else outro_at,
                "layers": [{"key": l["key"], "track": LAYER_TRACKS[l["track"]], "start": on(l) + l["a"],
                            "end": on(l) + l["b"], "what": l["what"]} for l in layers]}
    n_ci, n_ti = nf(clips / "intro_common.mov"), nf(clips / "intro_quick.mov")
    n_co, n_to = nf(clips / "outro_common.mov"), nf(clips / "outro_quick.mov")
    if n_ci + n_ti != sp["intro"]["durationInFrames"] or n_co + n_to != sp["outro"]["durationInFrames"]:
        raise SystemExit("the stage clips' lengths aren't the stage plan's: render them again")
    t3 = outro_at + n_co + n_to
    return {"nest_at": nest_at, "intro_end": n_ci + n_ti, "intro_split": n_ci, "outro_at": outro_at,
            "outro_split": outro_at + n_co, "logo_at": t3, "logo_frames": nf(logo), "end": t3 + nf(logo), "N": N,
            "box_from": n_ci + n_ti, "box_until": outro_at}


def layer_clip(track, ids, files, l, at, clips, pub, fps, W, H):
    """One of the stage's layers (stage.layers_quick) on its track from the final's frame at + its a: a picture held
    (the avatar's with its keys as linear Scale and Center: the frame-sized picture scaled about its centre, so
    Center is the move of that centre over the frame), a rendered layer's clip, or the subscribe animation alone from
    its frame "in"."""
    a, b = at + l["a"], at + l["b"]
    if l["src"] == "png":
        s_in = int(3600 * fps)
        c = pr.clipitem(track, ids, l["what"], a, b, s_in, s_in + b - a, 12 * s_in, fps, alpha="straight")
        files.el(c, pub / l["file"], frames=12 * s_in, w=W, h=H)
        keys = [(s_in + k - l["a"], k_, tx - W / 2 * (1 - k_), ty - H / 2 * (1 - k_)) for k, k_, tx, ty in
                l.get("keys") or [(l["a"], 1.0, 0.0, 0.0)]]
        pr.motion(c, scale=[(w, 100.0 * k_) for w, k_, _, _ in keys],
                  center=[(w, (dx / W, dy / H)) for w, _, dx, dy in keys])
        return c
    if l["src"] == "render":
        return stage.video_clip(track, ids, files, l["what"], a, clips / f"{l['key']}.mov", b - a, fps, W, H)
    n = final.video_frames(clips / l["file"], fps)
    c = pr.clipitem(track, ids, l["what"], a, b, l["in"], l["in"] + b - a, n, fps, alpha="straight")
    files.el(c, clips / l["file"], frames=n, w=W, h=H)
    return c


def build_xml(sp, out, run, L, clips, logo, voices, gains, sounds, ovals, spans_doc, pjob, fps, W, H, stills=None,
              first_png=None, layers=None, pub=None):
    """The final's XML: one sequence, V1 empty but for the logo (aidvStageReview nests the approved sequence there).
    The box's stays after the first: the renders' oval clips (ovals), or with --still the still at each corner
    (stills: still_stays; ovals None). first_png: the first stay's picture after the intro clip (stage_pictures's
    "intro"), else pip's corner picture. layers (stage.layers_quick; pub, the stage's public folder their pictures
    are in): the stage as layers, each on its LAYER_TRACKS track (David's qs1b notes A.2); else (--flat) the stage
    clips on STAGE_TRACK. The box's first stay starts at L's box_from, its last ends at box_until."""
    ids, files = pr.Ids(), pr.Files(fps)
    f = lambda t: round(t * fps)
    fade = round(pip.FADE_S * fps)
    s = pr.Seq(seq_name(run), "sequence-final", fps, W, H, L["end"])
    v1 = s.track("video", "Approved sequence and logo")
    if layers is not None:                              # bottom to top: the cityscape, the cards, the avatar, the box,
        lt = {k: s.track("video", LAYER_TRACKS[k]) for k in ("city", "cards", "avatar")}   # the series card, the
        v3 = s.track("video", BOX_TRACK)                # subscribe animation (each where the stage drew it)
        lt.update({k: s.track("video", LAYER_TRACKS[k]) for k in ("series", "subscribe")})
        for l in layers:
            layer_clip(lt[l["track"]], ids, files, l, 0 if l["kind"] == "intro" else L["outro_at"], clips, pub, fps,
                       W, H)
    else:
        v2, v3 = s.track("video", STAGE_TRACK), s.track("video", BOX_TRACK)
        stage.video_clip(v2, ids, files, "stage intro", 0, clips / "intro_common.mov", L["intro_split"], fps, W, H)
        stage.video_clip(v2, ids, files, "stage intro (zoom-down and oval)", L["intro_split"],
                         clips / "intro_quick.mov", L["intro_end"] - L["intro_split"], fps, W, H)
        stage.video_clip(v2, ids, files, "stage outro (the oval, the left third)", L["outro_at"],
                         clips / "outro_common.mov", L["outro_split"] - L["outro_at"], fps, W, H)
        stage.video_clip(v2, ids, files, "stage outro (full frame)", L["outro_split"], clips / "outro_quick.mov",
                         L["logo_at"] - L["outro_split"], fps, W, H)
    v4 = s.track("video", URL_TRACK)
    s.track("video", titles.TRACK)
    a1, a2, a3 = (s.track("audio", "Approved sequence and logo"), s.track("audio", "Logo outro right"),
                  s.track("audio", "Avatar voice"))
    at, N = L["nest_at"], L["N"]
    box_from, box_until = L.get("box_from", L["intro_end"]), L.get("box_until", L["outro_at"])
    # the box's first stay: the intro's own oval while its clip (or its avatar's layer) draws it, then the still (the
    # Avatar V intro will carry it); with the still's picture, the still from the zoom-down's end
    first = spans_doc["spans"][0]
    no_in = sp["pip"]["handover"].get("intro_spot") is None     # R565 (loop build 5d): no oval, voice only first
    if no_in and first["spot"] != "hidden":
        raise SystemExit(f"the intro has no oval (R565) but the box's first span is {first}")
    if not no_in and not (first["spot"] == sp["pip"]["handover"]["intro_spot"] and first["f0"] == 0
                          and (ovals is None or first["f1"] <= ovals["from_f"])):
        raise SystemExit(f"the box's first stay {first} isn't the intro's (R237)")
    if not no_in and at + first["f1"] > box_from:       # (the still's intro clip ends after the carried sentence)
        still_clip(v3, ids, files, first_png or pjob["pngs"][first["spot"]], box_from, at + first["f1"], fade, False,
                   first["f1"] < N, fps, W, H, f"avatar box {first['spot']} (still)" if stills is not None else
                   f"avatar box {first['spot']} (still: the intro render carries it)")
    for rec in (ovals or {}).get("clips", []):
        oval_clip(v3, ids, files, rec, at, fade, fps, W, H, box_until)
    # --still: each stay the still at its corner; one up at the main body's end stops where the outro's stage takes the
    # oval over (as oval_clip's): with the still's picture, where its growth starts
    for rec in stills or ():
        still_clip(v3, ids, files, rec["file"], at + rec["f0"], min(at + rec["f1"], box_until), fade,
                   rec["fades"]["in"], rec["fades"]["out"], fps, W, H, f"avatar box {rec['spot']} (still)")
    # the outro: R235's still before the stage (to box_until), the url, the logo
    ost = sp.get("outro_still")
    if ost:
        png = clips / "outro_oval_still.png"
        if not png.exists():
            raise SystemExit(f"{png} is missing: render the stage again (its outro_oval_still job)")
        a_, s_in = L["outro_at"] + f(ost["t0"]), int(3600 * fps)
        c = pr.clipitem(v3, ids, "avatar oval (outro, still)", a_, box_until, s_in, s_in + box_until - a_,
                        12 * s_in, fps, alpha="straight")
        files.el(c, png, frames=12 * s_in, w=W, h=H)
        pr.motion(c)
        pr.opacity(c, [(s_in, 0.0), (s_in + f(ost["fade_s"]), 100.0), (s_in + box_until - a_, 100.0)])
    cs, cu = sp["cta"]["subscribe"], sp["cta"]["url"]
    if "file" in cs:
        raise SystemExit("the stage plan has R232's original subscribe clip: the final draws R243's Remotion animation "
                         "(the steps file's stage.quick.subscribe)")
    ua, t3 = L["outro_at"] + f(cu["t0"]), L["logo_at"]
    un, um = t3 - ua, f(stage.media_s(cu["file"]) - cu["in_s"])
    if un > um:
        raise SystemExit(f"url.mov holds {um} frames from its in point; the outro needs {un}")
    c = pr.clipitem(v4, ids, Path(cu["file"]).name, ua, t3, f(cu["in_s"]), f(cu["in_s"]) + un, um, fps,
                    alpha=cu["alpha"])
    files.el(c, Path(cu["file"]), frames=um, w=3840, h=2160)
    i0, kf = f(cu["in_s"]), max(1, f(cu["fade_out_s"]))
    pr.opacity(c, [(i0, 100.0), (i0 + un - kf, 100.0), (i0 + un, 0.0)])   # ep03's fade into the hard cut
    lg = L["logo_frames"]
    final.media_clip(v1, ids, files, "logo outro", t3, t3 + lg, 0, lg, logo, lg, fps, W, H, True)
    final.media_clip(a1, ids, files, "logo outro", t3, t3 + lg, 0, lg, logo, lg, fps, W, H, False, pan=-1)
    final.media_clip(a2, ids, files, "logo outro right", t3, t3 + lg, 0, lg, logo, lg, fps, W, H, False, channel=2,
                     pan=1)
    stage.audio_clip(a3, ids, files, "avatar voice (intro)", 0, voices["opening"], fps, gains["opening"])
    stage.audio_clip(a3, ids, files, "avatar voice (outro)", L["outro_at"], voices["recap"], fps, gains["recap"])
    events = [(t, k) for t, k in sp["intro_sounds"]] + [(L["outro_at"] / fps + t, k) for t, k in sp["outro_sounds"]]
    stage.place_sounds(s, ids, files, events, 0.0, sounds, fps)
    pr.close_tracks(s)
    root = ET.Element("xmeml", version="4")
    root.append(s.el)
    ET.indent(root, "\t")
    xml = out / f"{run}_final.xml"
    xml.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + ET.tostring(root, encoding="unicode")
                   + "\n", encoding="utf-8")
    motion = [{"track": URL_TRACK, "start_frame": ua, "position": cu["motion"]["position"],
               "scale": cu["motion"]["scale"], "clip": Path(cu["file"]).name}]
    return xml, motion


def box_frames(L, spans_doc, ovals, sp, fps, stills=None, first_what=STILL_WHAT):
    """Every frame of the final where the box shows, from the XML's own placement: [(frame, spot, opacity 0..1,
    what)]: the intro's oval after its zoom-down, its still, each render's stay (or with --still each stay's still,
    stills), the outro's still and its oval before the growth."""
    fade = round(pip.FADE_S * fps)
    at, N, out = L["nest_at"], L["N"], []
    box_from, box_until = L.get("box_from", L["intro_end"]), L.get("box_until", L["outro_at"])
    first = spans_doc["spans"][0]
    zoom = next((m for m in sp["intro"]["avatar"]["moves"] if m["to"] == "box"), None)   # R565: none with no oval
    settled = round((sp["times"]["intro_expand"] + zoom["dur"]) * fps) + 1 if zoom else at + first["f1"]
    for fr in range(min(settled, box_from) if zoom else 0, at + first["f1"] if zoom else 0):   # (the layers' box
        # from the zoom-down's end; none with no oval)
        q = 1.0 if fr < at + first["f1"] - fade else (at + first["f1"] - fr) / fade
        out.append((fr, first["spot"], q, "the intro's oval" if fr < box_from else first_what))
    for rec in (ovals or {}).get("clips", []) + list(stills or ()):
        for fr in range(at + rec["f0"], min(at + rec["f1"], box_until)):
            k = fr - at
            q = min(1.0, (k - rec["f0"]) / fade if rec["fades"]["in"] else 1.0,
                    (rec["f1"] - k) / fade if rec["fades"]["out"] else 1.0)
            out.append((fr, rec["spot"], q, rec["segment"]))
    # the outro's oval before its growth (the box's own picture of it to box_until: scan's source)
    g = max(L["outro_at"] + round(sp["times"]["outro_grow"] * fps), box_until)
    ost = sp.get("outro_still")
    if ost:
        a_ = L["outro_at"] + round(ost["t0"] * fps)
        for fr in range(a_, g):
            out.append((fr, sp["pip"]["handover"]["outro_spot"], min(1.0, (fr - a_) / round(ost["fade_s"] * fps)),
                        "the outro's oval"))
    elif sp["pip"]["handover"].get("box_up_at_end"):     # the box up to the end: the outro clip's oval takes over
        for fr in range(box_until, g):                    # at the same spot (Fable w3 F2)
            out.append((fr, sp["pip"]["handover"]["outro_spot"], 1.0, "the outro's oval"))
    return out


def markers(sp, L, spans_doc, approved_dir, fps, doc, still=False):
    """R106: a "Final check" marker at each moment named in the README, and a "PiP" marker at every move and hide of
    the box (the placement's own, on the final's frames). doc: the avatar steps file (its stage.quick: the series
    card's words and the left third's scale; the words the markers quote, stage.quoted_words); still: --still's
    box."""
    qs, said = doc["stage"]["quick"], stage.quoted_words(doc)
    T, at = sp["times"], L["nest_at"]
    oa = L["outro_at"] / fps
    mk = lambda t, c: {"t": round(t, 4), "name": MARKER, "comment": c}
    ser = qs["series"]
    bf, ends = L.get("box_from", L["intro_end"]), ("The intro's clip ends" if not L.get("layered") else
                                                   "The intro's avatar layer ends" if L.get("box_from") == L["intro_end"]
                                                   else "The zoom-down ends")
    no_in, no_out = (sp["pip"]["handover"].get(f"{k}_spot") is None for k in ("intro", "outro"))   # R565 (5d)
    zoom = next((m for m in sp["intro"]["avatar"]["moves"] if m["to"] == "box"), None)
    first_stay = (mk(T["intro_fade_out"] + pip.FADE_S, "No oval (R565: no corner is clear for "
                     f"{pip.MIN_STAY_S:g} s at the main body's first frame): the avatar has faded out; the main body "
                     "starts voice only, and the box's first stay fades in where a corner is clear.")
                  if no_in else
                  mk(L["intro_end"] / fps - pip.FADE_S, "The intro's render carries the oval through the box's first "
                     "stay (R237); it fades out here as the " + ("still" if still else "first main-body render")
                     + " fades in at the next spot.")
                  if sp.get("intro_carries_first_stay") else
                  mk(bf / fps, f"{ends}; the box goes on at the same spot as the still, as it does at every stay (R245: "
                     "the avatar a still picture for the whole video).") if still else
                  mk(bf / fps, f"{ends}; the box goes on at the same spot as a still until an intro render carries the "
                     "box's first stay (R237)."))
    out = [mk(0.0, "The intro: full frame on the cityscape; captions bottom centre."),
           mk(T["intro_series_in"], f"The \"{ser['title']}\" card ("
              + (f"{design}; " if (design := ctas.series_name(sp["intro"]["series"])) else "")
              + f"R243: \"{' / '.join(ser['lines'])}\"), in with its whoosh, gone by {T['intro_series_gone']:.2f} s."),
           mk(T["intro_move"], f"Before \"{said['left']}\": you slide into the left third "
              f"({qs['left_scale']:.0%}) as the roadmap card slides in."),
           mk(T["intro_expand"], f"After \"{said['closing']}\": the card grows into the Part 1 card while you "
              + (f"fade out ({sp['intro']['avatar']['exit']['dur']:g} s; no oval, R565)." if no_in else
                 f"zoom down into the oval ({zoom['dur']:g} s).")),
           mk(at / fps, "The approved sequence starts under the stage (nested, untouched, R195); "
              + ("its first sentence is voice only (no oval, R565)." if no_in else "the oval speaks its first sentence.")),
           first_stay]
    for c in json.loads((approved_dir / "cards.json").read_text(encoding="utf-8")):
        ly = c["layer"]
        if ly.get("layout") == "chapter_card" and ly["t0"] >= pip.OPENING_CARD_MAX_S:   # not the opening one
            out.append(mk(at / fps + ly["t0"], f"{ly.get('kicker', '')}: {ly['title']} (the approved sequence's card)"))
    # the box's moves and hides, written by pipeline.edit.pip.markers on the final's own frames (R106: every time a
    # marker names is on the sequence David opens, not on the nested main body)
    shifted = [{**s, "f0": s["f0"] + at, "f1": s["f1"] + at} for s in spans_doc["spans"]]
    for m in pip.markers(shifted, fps, L["N"] + at):
        out.append({**m, "name": PIP_MARKER})
    ost, ospot = sp.get("outro_still"), pip.SPOT_NAMES.get(sp["pip"]["handover"]["outro_spot"])
    if no_out:
        pass                                           # R565: no oval into the outro (its fade in, below)
    elif ost:
        out.append(mk(oa + ost["t0"], "As the main body's last word dies away, the outro's oval fades in at the "
                      f"{ospot} (a still of the outro's first frame, R235)."))
    elif sp["pip"]["handover"].get("box_up_at_end") and L.get("box_until", L["outro_at"]) > L["outro_at"]:
        out.append(mk(L["box_until"] / fps, f"The box's last stay at the {ospot} goes on into the outro and hands over "
                      "to the oval's growth (a render on the Avatar track), the same picture, no fade (R231)."))
    elif sp["pip"]["handover"].get("box_up_at_end"):
        out.append(mk(oa, f"The outro's oval takes the box over at the {ospot}, the same picture, no fade (R231)."))
    if L.get("layered"):                               # the Part 1 hand-over (stage.layers_quick)
        h = next((l for l in L.get("layers", []) if l["key"] == "intro_handover"), None)
        if h:
            out.append(mk(h["end"] / fps, "The Part 1 hand-over ends: the approved sequence's own Part 1 card from here "
                          "(the Cards track's hand-over clip draws the stage's copy only until the nest's card is "
                          "opaque; move or trim the two together)."))
    out += [mk(oa + T["outro_grow"], "No oval (R565: no corner is clear in the main body's last "
               f"{pip.OUTRO_S:g} s): the stage fades in ({pip.FADE_S:g} s), you in the left third." if no_out else
               "The oval grows until the cityscape fills the frame; you land in the left third."),
            mk(oa + T["outro_card"], f"\"{said['recap']}\": the recap card; each row ticks on its word."),
            mk(oa + T["outro_full"] - sp["outro"]["card"]["outS"], f"Before \"{said['subscribe']}\": the card fades, "
               "you return to full "
               "frame."),
            mk(oa + T["outro_subscribe"], "The subscribe animation (R243: the brand Remotion variation), with its "
               "whoosh; captions middle left."),
            mk(oa + T["outro_bell"], "The bell's click: the bell sound."),
            mk(oa + T["outro_thumb"], "The thumb's click: our mouse click (R137)."),
            mk(oa + T["outro_url"], f"Your url.mov, its ink starting on \"{said['url']}\"."),
            mk(L["logo_at"] / fps, "Hard cut to the logo outro (R96, R204).")]
    return sorted(out, key=lambda m: m["t"])


REVIEW_MARKER = "Review note"


def review_notes(out, fps):
    """R106: what the round's visual review asks the editor to look at, as markers: out/review_markers.json, [{"tc"
    (HH:MM:SS:FF on the final sequence) or "t" (seconds), "comment"}] or pipeline.edit.ppro.markers' {"sequence",
    "markers"}, when the round has one."""
    p = out / "review_markers.json"
    if not p.exists():
        return []
    sec = lambda v: (lambda h, m, s_, f_: h * 3600 + m * 60 + s_ + f_ / fps)(*(int(x) for x in v.split(":")))
    doc = json.loads(p.read_text(encoding="utf-8"))
    notes = doc["markers"] if isinstance(doc, dict) else doc     # (pipeline.edit.ppro.markers' file reads too)
    return [{"t": round(n["t"] if "t" in n else sec(n["tc"]), 4), "name": n.get("name", REVIEW_MARKER),
             "comment": n["comment"]} for n in notes]


def titles_job(sp, plan, approved_dir, out, qs, L, run, pub=None):
    """The avatar's captions (both stage places, pipeline.edit.stage.stage_titles_quick) as one aidvCaptionTitles job
    on the final sequence, and the two places (for the checks). With the layers, a copy of an approved caption only
    while the Part 1 hand-over covers the nest (the place's cover_until). pub: the stage's public folder (the
    avatar's render), for R554's measured retry of a full-frame caption on him (loop build 3b)."""
    h = next((x for x in L.get("layers", []) if x["key"] == "intro_handover"), None)
    places = [{"name": seq_name(run), "titles_tag": "intro", "kind": "intro", "variant": "quick", "stage_at": 0,
               "frames": L["logo_at"], "at_frame": L["nest_at"], "in_frame": 0, "out_frame": L["N"],
               **({"cover_until": h["end"]} if h else {})},
              {"name": seq_name(run), "titles_tag": "outro", "kind": "outro", "variant": "quick",
               "stage_at": L["outro_at"], "frames": L["logo_at"], "at_frame": L["nest_at"], "in_frame": 0,
               "out_frame": L["N"]}]
    for p in places:
        p["titles"] = stage.stage_titles_quick(p, sp, plan, approved_dir, out, qs, pub)
    job = {**places[0]["titles"], "cues": sorted(places[0]["titles"]["cues"] + places[1]["titles"]["cues"],
                                                 key=lambda c: c["start_frame"])}
    for x, y in zip(job["cues"], job["cues"][1:]):
        if x["end_frame"] > y["start_frame"]:
            raise SystemExit(f"caption {x['text']!r} overlaps the next ({y['text']!r})")
    (out / "caption_titles.json").write_text(json.dumps(job, indent=1, ensure_ascii=False), encoding="utf-8")
    return job, places


# ------------------------------------------------------------------------------------------------- the checks
def placement_check(run_dir, approved_dir, plan, pipd, spans_doc, N):
    """The placement's stays against everything it keeps the box off (pipeline.edit.pip.blocked_frames: captions,
    overlays, marks, click targets, named things, the keep-clear list, the address bar, the pointer), every frame of
    every stay and fade, measured again here (the presence budget in a pass of its own). Read from a
    temporary copy of the pip folder's caches (that folder is a review David may have open: never written)."""
    import tempfile
    extra = pip.keep_clear((spans_doc.get("keep_clear") or {}).get("file"), approved_dir)
    with tempfile.TemporaryDirectory() as d:
        for name in ("overlay_hits.json", "named_boxes.json", "busy.npz"):
            if (pipd / name).exists():
                shutil.copy2(pipd / name, Path(d) / name)
        blocked, why, counts = pip.blocked_frames(run_dir, approved_dir, plan, Path(d), f"{plan['run_id']} full", N,
                                                  extra)
    # two passes: what the box covers, against the obstacles alone; then the stays and hides as placed (lengths,
    # blinks) with the presence budget's windows keeping the box off too, where a stay outside them reads as such
    cover = [c for c in pip.check_spans(spans_doc["spans"], blocked, plan["fps"], N) if "covers" in c or "tile" in c]
    pres = spans_doc.get("presence")
    if pres:
        budget = pip.lift_fills(pip.budget_mask([(w["f0"], w["f1"], w["for"]) for w in pres["windows"]], N),
                                spans_doc["spans"])     # R510's stays: lifted where they go, as the placement does
        placed = [c.replace("covers something", "shows outside the presence budget's windows") if "covers" in c else c
                  for c in pip.check_spans(spans_doc["spans"], blocked | budget, plan["fps"], N)]
    else:
        placed = pip.check_spans(spans_doc["spans"], blocked, plan["fps"], N)
    bad = sorted(set(cover) | {c for c in placed if c not in cover})
    # R665 (job U4, its R108 review's M1): a stay under 5 s in a placement made before R665 stops the final, so it is
    # placed again; on a video David passed (the tracker says so, pip.run_passed) it is listed: re-placing would change
    # a passed video's presenter, which is his call, not the final's
    listed = []
    if any(c.startswith("R665:") for c in bad) and pip.run_passed(run_dir, plan):
        listed = [c + " (listed: a passed video)" for c in bad if c.startswith("R665:")]
        bad = [c for c in bad if not c.startswith("R665:")]
    return {"problems": bad, "listed": listed, "obstacles": counts,
            "stays": sum(1 for s in spans_doc["spans"] if s["spot"] != "hidden"), "keep_clear_items": len(extra)}


def run_checks(run_dir, approved_dir, plan, pipd, spans_doc, sp, places, pub, out, N, clips=None, layers=None):
    """C7 and the outro's oval (pipeline.edit.stage), the placement re-measured; written to the final's own folder,
    out/checks_final.json, never into clips (a --clips folder is another build's: GAPS_PLAN 2b). clips: the stage
    clips' folder (the subscribe animation rendered alone is there), out/clips by default. layers: the stage's layers
    (C7 reads the avatar's pose from them, stage.check_c7_quick)."""
    found = {}
    c7, measured = stage.check_c7_quick(places, sp, pub, clips or out / "clips", layers)
    c7 += stage.check_outro_still(places, sp, approved_dir)
    found["c7"] = c7
    found["c7_measures"] = measured
    found["placement"] = placement_check(run_dir, approved_dir, plan, pipd, spans_doc, N)
    (out / "checks_final.json").write_text(json.dumps(found, indent=1, default=str), encoding="utf-8")
    return found


# ------------------------------------------------------------------------------------------------- the mix
SOLO_MUTE = (0, 1, 2)            # the approved sequence and logo, the logo's right channel, the avatar's voice


def residual_near(a, b, shifts=(-1, 0, 1)):
    """The smallest RMS of a - b relative to b's RMS over a shift of a by s samples (a[t + s] against b[t]), and
    that s: (residual, s), or (None, None) when there is nothing to compare."""
    best = (None, None)
    for s in shifts:
        x, y = (a[s:], b) if s >= 0 else (a, b[-s:])
        n = min(len(x), len(y))
        if n == 0:
            continue
        r = float(np.sqrt(np.mean((x[:n] - y[:n]) ** 2)) / max(1e-9, float(np.sqrt(np.mean(y[:n] ** 2)))))
        if best[0] is None or r < best[0]:
            best = (r, s)
    return best


def mix_spans(sp, L, spans_doc, fps):
    """Where the mix check listens, in seconds: ({"final": {span: (a, b)} on the final, "approved": {span: (a, b)} on
    the approved sequence alone}, solo: the final's spans heard with the avatar's voice and the nest muted (the stage's
    cues alone), cues: {"series", "card", "cta"}: [(final seconds, kind)] in them, the longest stay)."""
    T, at = sp["times"], L["nest_at"] / fps
    oa, t3, end = L["outro_at"] / fps, L["logo_at"] / fps, L["end"] / fps
    stays = sorted((s for s in spans_doc["spans"] if s["spot"] != "hidden" and s["f0"] > 0),
                   key=lambda s: s["f0"] - s["f1"])
    st = stays[0]                                      # the longest stay
    body = ((st["f0"] + 30) / fps, (st["f1"] - 30) / fps)   # main-body seconds, clear of its fades
    spans = {"final": {"intro_voice": (2.0, T["intro_carry"] - 1.0),
                       "approved_start": (L["intro_end"] / fps + 0.5, L["intro_end"] / fps + 60.0),
                       "approved_end": (oa - 60.0, oa - 0.2), "outro_voice": (oa + 1.5, t3 - 0.5), "logo": (t3, end),
                       "body_stay": (at + body[0], at + body[1])},
             "approved": {"body_stay": body}}
    first = spans_doc["spans"][0]                      # the box's first stay: with an intro render carrying it (R237),
    carry = (2.0, first["f1"] / fps - 1.0)             # its render plays over the nest's narration there too
    if sp.get("intro_carries_first_stay") and carry[1] - carry[0] >= 4.0:
        spans["final"]["carry_stay"] = (at + carry[0], at + carry[1])
        spans["approved"]["carry_stay"] = carry
    intro_cues = sorted((t, k) for t, k in sp["intro_sounds"])
    outro_cues = sorted((oa + t, k) for t, k in sp["outro_sounds"])
    ser = [c for c in intro_cues if c[1] == "whoosh"][:1]
    card = [c for c in outro_cues if c[1] in ("pop", "tick")][:4]
    sub0 = oa + sp["cta"]["subscribe"]["t0"]
    cta_ = [c for c in outro_cues if sub0 - 1e-6 <= c[0] <= sub0 + sp["cta"]["subscribe"]["s"]]
    solo = {"cues_series": (ser[0][0] - stage.CUE_PREROLL_S, ser[0][0] + 1.0),
            "cues_card": (card[0][0] - stage.CUE_PREROLL_S, card[-1][0] + 1.0),
            "cues_cta": (cta_[0][0] - stage.CUE_PREROLL_S, cta_[-1][0] + 1.3)}
    asides = []
    own = sorted((t, k) for a in sp["intro"].get("asides") or [] for t, k in a.get("sounds") or [])
    if own and sp.get("sound_files"):                  # R396 (Fable's M1): the intro asides' own cues, heard alone and
        files = sp["sound_files"]                      # measured against their files (stage.aside_cue_levels)
        a0 = own[0][0] - stage.CUE_PREROLL_S
        b0 = max(t + stage.cue_s(k, files) for t, k in own) + 0.6
        asides = [c for c in intro_cues if c[0] < b0 and c[0] + stage.cue_s(c[1], files) > a0]
        solo["cues_asides"] = (a0, b0)
    spans["final"].update(solo)
    spans["final"]["cta_full_mix"] = solo["cues_cta"]
    return spans, solo, {"series": ser, "card": card, "cta": cta_, **({"asides": asides} if asides else {})}, st


def mix_check(job, sp, L, out, spans_doc, fps):
    """R177, R204, R235 in the mix Premiere itself renders (as pipeline.edit.stage.mix_check), on the final sequence:
    the avatar's voice against the approved sequence beside it at both joins, the logo's music against the outro's
    voice, every true peak; the stage's cues alone (the voice and the nest muted) against their own files; and no
    doubled voice: a stretch of a long Avatar IV stay exported from the final and from the approved sequence itself
    (in the same project) must match sample for sample (a render's own sound in the mix would add the voice again).
    The project is opened only when none is (R104) and closed unsaved. Where: mix_spans; the verdict: mix_judge."""
    name, nest = job["sequences"][0]["name"], job["nest"]
    by_role, solo, cues, st = mix_spans(sp, L, spans_doc, fps)
    spans ={name: by_role["final"], nest: by_role["approved"]}
    d = (out / "mix_check").resolve()
    d.mkdir(exist_ok=True)
    plan = {s: {k: [x, y, str(d / f"{'final' if s == name else 'approved'}_{k}.wav"),
                    list(SOLO_MUTE) if (s == name and k in solo) else []] for k, (x, y) in v.items()}
            for s, v in spans.items()}
    for v in plan.values():
        for x in v.values():
            Path(x[2]).unlink(missing_ok=True)
    code = """(function () {
      if (app.projects.numProjects > 0) { throw new Error("a project is open in Premiere (" + app.projects[0].path + ")"); }
      if (!app.openDocument(%s)) { throw new Error("Premiere wouldn't open the project"); }
      var r = {}, plan = %s, s, k, j;
      try {
        for (s in plan) {
          if (!plan.hasOwnProperty(s)) { continue; }
          var q = aidvFindSequence(s);
          app.project.openSequence(q.sequenceID);
          for (k in plan[s]) {
            if (!plan[s].hasOwnProperty(k)) { continue; }
            var mute = plan[s][k][3];
            for (j = 0; j < mute.length; j++) { q.audioTracks[mute[j]].setMute(1); }
            q.setInPoint(plan[s][k][0]);
            q.setOutPoint(plan[s][k][1]);
            r[s + " " + k] = q.exportAsMediaDirect(plan[s][k][2], %s, 1);
            for (j = 0; j < mute.length; j++) { q.audioTracks[mute[j]].setMute(0); }
          }
        }
      } finally {
        for (var i = app.projects.numProjects - 1; i >= 0; i--) {
          if (app.projects[i].path === %s) { app.projects[i].closeDocument(false, false); }
        }
      }
      return r;
    })()""" % (json.dumps(job["prproj"]), json.dumps(plan), json.dumps(final.WAV_PRESET), json.dumps(job["prproj"]))
    said = call(code, timeout=1200)
    for s, v in plan.items():
        for k, (_, _, fpath, _) in v.items():
            if not Path(fpath).exists():
                raise SystemExit(f"Premiere exported no WAV for {s} {k} (it answered {said})")
    wav = lambda role, k: plan[name if role == "final" else nest][k][2]
    res = mix_judge(by_role, solo, cues, st, wav, sp, (name, nest))
    (d / "mix_check.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def mix_judge(spans, solo, cues, st, wav, sp, names=("final", "approved"), peak_wav=None):
    """mix_check's measures and verdict on its spans' WAVs (mix_spans): wav(role, span) is the file of that span,
    role "final" (the final's mix; its solo spans with the avatar's voice and the nest muted) or "approved" (the
    approved sequence's own mix). names: the two keys of the result's spans_s (mix_check's: the two sequences).
    peak_wav(role, span), when given, is the file whose true peak R177 judges for that span (the sound that ships,
    when wav's is another), or None to judge none there; by default each span's own file."""
    from pipeline.edit import loudness as ldn
    got, judged = {}, {}
    for role, v in spans.items():
        for k in v:
            key, own = f"{role} | {k}", wav(role, k)
            got[key] = dict(zip(("lufs", "true_peak_dbtp"), ldn.measure([own])))
            pw = own if peak_wav is None else peak_wav(role, k)
            if pw is not None and pw != own:
                got[key]["shipped_true_peak_dbtp"] = ldn.measure([pw])[1]
            if pw is not None:
                judged[key] = got[key].get("shipped_true_peak_dbtp", got[key]["true_peak_dbtp"])
    g = lambda k: got[f"final | {k}"]["lufs"]
    diffs = {"intro_voice_vs_approved_start": round(g("intro_voice") - g("approved_start"), 1),
             "outro_voice_vs_approved_end": round(g("outro_voice") - g("approved_end"), 1),
             "logo_vs_outro_voice": round(g("logo") - g("outro_voice"), 1)}
    hot = [k for k, v in judged.items() if v > final.MIX_MAX_PEAK_DBTP]
    # no doubled voice: the final's mix over a long stay against the approved sequence's own, sample for sample. The
    # two WAVs' in points can round a sample apart (Athena's final_r3: the final's one sample early, identical
    # after it), so the residual is the smallest at a shift of -1, 0 or +1 sample; a second voice leaves it large at
    # every shift
    a_, b_ = (pip_render.decode_ref(wav(role, "body_stay")) for role in ("final", "approved"))
    n = min(len(a_), len(b_))
    lag, corr = pip_render.lag_corr(a_[2400:n - 2400], b_[:n], 2400) if n > 9600 else (None, None)
    resid, shift = residual_near(a_, b_)
    doubled = {"stay": f"{st['spot']} {st['start_tc']} to {st['end_tc']} (main body)",
               "final_lufs": g("body_stay"), "approved_lufs": got["approved | body_stay"]["lufs"],
               "lufs_diff": round(g("body_stay") - got["approved | body_stay"]["lufs"], 2),
               "lag_samples": lag, "corr": None if corr is None else round(corr, 5),
               "residual_vs_approved": None if resid is None else round(resid, 5), "residual_at_shift": shift}
    doubled["ok"] = bool(abs(doubled["lufs_diff"]) <= 0.2 and lag is not None and abs(lag) <= 1
                         and resid is not None and resid < 0.01)
    if "carry_stay" in spans["final"]:                 # the same test over the carried first stay (Fable, r5)
        a2, b2 = (pip_render.decode_ref(wav(role, "carry_stay")) for role in ("final", "approved"))
        n2 = min(len(a2), len(b2))
        lag2, _ = pip_render.lag_corr(a2[2400:n2 - 2400], b2[:n2], 2400)
        res2, shift2 = residual_near(a2, b2)
        doubled["carry_stay"] = {"span_s": [round(x, 3) for x in spans["approved"]["carry_stay"]],
                                 "lufs_diff": round(g("carry_stay") - got["approved | carry_stay"]["lufs"], 2),
                                 "lag_samples": lag2, "residual_vs_approved": None if res2 is None else round(res2, 5),
                                 "residual_at_shift": shift2}
        doubled["ok"] = doubled["ok"] and abs(lag2) <= 1 and res2 is not None and res2 < 0.01
    # each cue as Premiere plays it (the voice and the nest muted), against its own file's level plus its clip gain
    levels = {"series": stage.cue_levels(wav("final", "cues_series"), solo["cues_series"][0], cues["series"]),
              "card": stage.cue_levels(wav("final", "cues_card"), solo["cues_card"][0], cues["card"]),
              "cta": stage.cue_levels(wav("final", "cues_cta"), solo["cues_cta"][0], cues["cta"])}
    own = {k: max(v for _, v in ldn.momentary(fp)) + final.PREMIERE_MONO_DB for k, fp in sp["sound_files"].items()}
    heard = [(k, v) for x in levels for k, _, v in levels[x]]
    off = [(k, round(v - own[k], 1)) for k, v in heard if v is not None and k in own
           and abs(v - own[k]) > stage.CUE_MATCH_LU and k != "click"]
    pop = next((v for k, _, v in levels["card"] if k == "pop"), None)
    bell = next((v for k, _, v in levels["cta"] if k == "bell"), None)
    cue_ok = (all(v is not None and v > stage.CUE_HEARD_LUFS for _, v in heard) and not off
              and bell is not None and pop is not None and abs(bell - pop) <= stage.CUE_MATCH_LU)
    if "cues_asides" in solo:                          # R396 (Fable's M1): the asides' own cues at their files' levels
        levels["asides"] = stage.aside_cue_levels(wav("final", "cues_asides"), solo["cues_asides"][0],
                                                  cues["asides"], sp["sound_files"], fps=sp["fps"])
        cue_ok = cue_ok and levels["asides"]["ok"]
    diffs["bell_vs_card_pop"] = None if bell is None or pop is None else round(bell - pop, 1)
    return {"spans_s": {names[0]: spans["final"], names[1]: spans["approved"]}, "measured": got,
            "difference_db": diffs, "peaks_over": hot,
            "cue_levels_lufs": {**levels, "files": own, "off_own_level": off}, "doubled_voice": doubled,
            "ok": all(abs(v) <= final.MIX_MAX_DIFF_DB for k, v in diffs.items() if k != "bell_vs_card_pop")
            and not hot and cue_ok and doubled["ok"]}


# ------------------------------------------------------------------------------------------------- the scan
RING_PX = pip.CLEAR_PX           # the band outside the oval where nothing of a caption or a mark may show
CAPTION_GREY = (0x57, 0x57, 0x57)    # C1's caption box
ACCENT = (0xF1, 0x6F, 0x05)          # P5's marks
RING_MIN_PX = 20                 # solid pixels of either (a caption box's fill, a mark's stroke) in the band to list
RING_CAPTION_PAD_PX = 4          # a planned caption's box grown this much for the ring test (its solid fill sat 1 to 6
                                 # px inside the planned box in Premiere's export, 2 px in Remotion's: Athena final_r4,
                                 # S3 final_remotion_r5; anti-aliasing and H.264's blur)
RING_MARK_PAD_PX = 10            # a planned mark's or click ring's box grown this much past its stroke and arrow head:
                                 # anti-aliasing, and the camera (the finals show Premiere's keys, up to about 1% off
                                 # the plan's mid-move, final_remotion.premiere_camera: 8 px at a corner's oval)
RING_PAD_FRAMES = 1              # and each counts this many frames either side of its span (clips placed on rounded
                                 # frames; a fade's last frame)
RING_RECORDING_LEVELS = 4        # a flagged pixel in the main body is the page's own when the recording through the
                                 # camera shows within this many levels of it (each channel). On the five finals' alarm
                                 # frames the page's pixels were within 4 (90% within 2); a caption's fill is a flat 87
                                 # (sd 0.3 in both finals' exports), 5 to 8 from Quick Sight's 92 to 95 shade
RING_RECORDING_REACH_PX = 2      # ... anywhere within this many frame px (the zoom's resampling at an edge)
RING_RECORDING_REACH_REC_PX = 1.5   # ... and at least this many recording px through the camera's zoom (ring_reach;
                                 # unchanged to 1.33x, the calibrated finals). N12 final_remotion_r3, 00:07:21:21: the
                                 # dialog's 98 shade at 2.187x, the oval at bottom left; 27 pixels unexplained at 2 px
                                 # (limit 20), 8 at 4. They are a one-channel colour error (green 96 as the shade's, red
                                 # or blue 93) in the 16 px codec blocks beside the oval, 5 to 12 px from it, over an
                                 # export about 2 levels darker than the recording (Fable's review, 2026-11-26, in
                                 # research/qs2027/12/code_review_reach): the wider reach clears them because a
                                 # darker recording pixel lies 3 to 4 frame px away, so the same error over flat shade
                                 # with none in reach still fails (the cause-matched fix: a luma test for grey,
                                 # recalibrated on the five finals). Thin at exactly 2.0x (reach 3: 18 of 20 on that
                                 # frame). Its loss: a caption sliver of about 85 px over dark lines 6 recording px
                                 # apart at 2.19x passes
RING_RECORDING_MEAN = 4          # and none of a frame's pixels of one colour is when, over more than RING_MIN_PX of
                                 # them, the export's mean is further than this from the recording's at the same places
                                 # (Fable's N1: a fill a few levels off the page passes pixel by pixel; H.264's noise
                                 # averages out of a mean). 4, not 3: the five finals' flagged frames reach 2.27 (Redshift
                                 # final_remotion_r4b), and a false fail stops an unattended run; a real caption is 5+ off
RING_OVAL_BLEED_PX = 4           # the band's pixels this close to the oval's edge are not the recording's to explain:
                                 # H.264 smears the oval's own picture into the page beside it (Postgres
                                 # final_remotion_r1, p2.02's dim: the unexplained pixels sat 2 to 6.7 px from the edge,
                                 # past 4 px at most 7 a frame, past 8 none). Ink reaching them crosses the band's
                                 # outer pixels too, where it is measured
RING_BLEND_SPAN_LEVELS = 24      # Recording.explained takes the recording's range (a resampled thin line's blends)
                                 # only where its pixels within reach span at most this; else the nearest pixel. The
                                 # Postgres lines under the dimmed shade span 11, a gridline about 15, text 55 and more
RING_DECODE_CHUNK = 32           # recording frames decoded at a time when clearing flagged frames
HANDOVER_MAX_PX = 1              # R299: the oval's picture shifts at most this far (whole px) where the box changes
                                 # source in view (one render's oval clip to the stage's own, say)
HANDOVER_REACH_PX = 8            # the shifts tried
MATCH_MAX = 6.0                  # mean levels between the export's oval and the planned render frame (H.264 noise
                                 # and its 4:2:0 chroma: about 1 to 3)


def ring_reach(s):
    """The frame px around a flagged pixel where Recording.explained looks for the recording's own colour, at camera
    scale s: RING_RECORDING_REACH_PX, or RING_RECORDING_REACH_REC_PX recording px through the zoom when that is more."""
    return max(RING_RECORDING_REACH_PX, math.ceil(RING_RECORDING_REACH_REC_PX * max(float(s), 1.0)))


def _ring():
    """The band RING_PX wide outside the oval, as a mask over the oval's box grown by RING_PX."""
    yy, xx = np.mgrid[0:pip.OVAL_H + 2 * RING_PX, 0:pip.OVAL_W + 2 * RING_PX]
    cx, cy = (pip.OVAL_W + 2 * RING_PX) / 2, (pip.OVAL_H + 2 * RING_PX) / 2
    e = lambda g: ((xx + 0.5 - cx) / (pip.OVAL_W / 2 + g)) ** 2 + ((yy + 0.5 - cy) / (pip.OVAL_H / 2 + g)) ** 2
    return (e(0) > 1.0) & (e(RING_PX) <= 1.0)


_BLEED = {}                      # _bleed_zone's masks, by width


def _bleed_zone(g):
    """The band's pixels within g px outside the oval (RING_OVAL_BLEED_PX's), as _ring's mask is made."""
    if g not in _BLEED:
        yy, xx = np.mgrid[0:pip.OVAL_H + 2 * RING_PX, 0:pip.OVAL_W + 2 * RING_PX]
        cx, cy = (pip.OVAL_W + 2 * RING_PX) / 2, (pip.OVAL_H + 2 * RING_PX) / 2
        e = lambda d: ((xx + 0.5 - cx) / (pip.OVAL_W / 2 + d)) ** 2 + ((yy + 0.5 - cy) / (pip.OVAL_H / 2 + d)) ** 2
        _BLEED[g] = (e(0) > 1.0) & (e(g) <= 1.0)
    return _BLEED[g]


def _solid(band, colour, tol, k):
    """Pixels within tol of colour that sit in a k x k block of such pixels (a box's fill or a stroke, not the
    anti-aliased edge of the screen's own text)."""
    from PIL import Image, ImageFilter
    m = (np.abs(band.astype(int) - np.array(colour)).max(axis=2) <= tol).astype(np.uint8) * 255
    return np.asarray(Image.fromarray(m).filter(ImageFilter.MinFilter(k))) > 0


def _approved_plan(approved_dir):
    """The plan the approved sequence was built from: its round's source export (an overlay review's round.json, as
    pipeline.edit.final_remotion.approved_plan and pipeline.privacy.final_check read it), else the folder's own
    edit_plan.json (a Premiere round's export)."""
    rnd = approved_dir / "round.json"
    if rnd.exists():                                     # (an archived run's round resolves on G:: config.run_path)
        p = run_path(json.loads(rnd.read_text(encoding="utf-8"))["source_round"]) / "edit_plan.json"
    else:
        p = approved_dir / "edit_plan.json"
    if not p.exists():
        raise SystemExit(f"the ring test needs the plan {approved_dir} was built from: no {p}")
    return json.loads(p.read_text(encoding="utf-8"))


class RingPlan:
    """Where the final draws caption grey and mark orange, frame by frame, for the scan's ring test: the rule on the
    intro's and outro's stage (no recording there), and the names of what was planned near a failing frame's pixels.

    The sources: the final folder's own caption_titles.json (the intro's and outro's captions, frames on the final,
    with the copies of approved captions the stage covers); the approved review folder's caption_titles.json (frames
    on the approved sequence, which the final nests untouched from layout.nest_at: approved frame f is final frame
    nest_at + f, for 0 <= f < N); the approved plan's marks (rect and arrow, from draw0 to fade1; a highlight only
    dims the page) and its click rings (from the click for pip.RING_S, or to the click's "until"), in recording px
    through its camera at edit time f / fps (camera.cam_at, as pip.blocked_frames maps them). Each box is grown:
    a caption's by RING_CAPTION_PAD_PX, a mark's by its stroke and arrow head (zoomed with the picture for the
    Epic Pen marks drawn inside the camera, at screen size for the overview marks over it) plus RING_MARK_PAD_PX;
    and each counts RING_PAD_FRAMES either side of its span. The marks' times are when they are drawn, not the
    placement's (pip.src_obstacles keeps the box off from the sentence about a mark, up to LINE_LEAD_S before it)."""

    def __init__(self, items, keys, at, fps, W=1920, H=1080):
        self.items, self.keys, self.at, self.fps, self.W, self.H = items, keys, at, fps, W, H

    @classmethod
    def load(cls, out, meta, run, approved_dir):
        """From the final folder out (its final_report.json as meta, its caption_titles.json) and the approved review
        folder (its caption_titles.json; its plan, _approved_plan); stops on a folder that isn't this final's."""
        fps, L = meta["fps"], meta["layout"]
        at, N = L["nest_at"], L.get("N")
        approved_dir = Path(approved_dir)
        own = json.loads((out / "caption_titles.json").read_text(encoding="utf-8"))
        caps = json.loads((approved_dir / "caption_titles.json").read_text(encoding="utf-8"))
        plan = _approved_plan(approved_dir)
        if own.get("sequence") != seq_name(run):
            raise SystemExit(f"{out / 'caption_titles.json'} is {own.get('sequence')!r}'s, not {seq_name(run)!r}'s")
        if caps.get("sequence") != f"{run} full":
            raise SystemExit(f"{approved_dir / 'caption_titles.json'} is {caps.get('sequence')!r}'s, not "
                             f"{run + ' full'!r}'s: not this final's approved review folder")
        if N is not None and plan.get("durationInFrames") != N:
            raise SystemExit(f"the final's main body is {N} frames, {approved_dir}'s plan "
                             f"{plan.get('durationInFrames')}: not the plan this final was built from")
        P = RING_PAD_FRAMES
        lo, hi = at, at + N if N is not None else None

        def nest(f0, f1):                                # approved frames to the final's, inside the nest
            a, b = at + f0 - P, at + f1 + P
            return max(a, lo), (b if hi is None else min(b, hi))
        items = []
        cap = lambda c, a, b: {"f0": a, "f1": b, "colour": "grey", "what": f"the caption \"{pip.short(c['text'])}\"",
                               "box": (c["box"][0] - RING_CAPTION_PAD_PX, c["box"][1] - RING_CAPTION_PAD_PX,
                                       c["box"][0] + c["box"][2] + RING_CAPTION_PAD_PX,
                                       c["box"][1] + c["box"][3] + RING_CAPTION_PAD_PX)}
        for c in own["cues"]:
            items.append(cap(c, c["start_frame"] - P, c["end_frame"] + P))
        for c in caps["cues"]:
            items.append(cap(c, *nest(c["start_frame"], c["end_frame"])))
        f = lambda t: int(round(t * fps))
        marks = plan.get("marks") or {}
        st = marks.get("style") or {}
        for m in marks.get("layers") or []:
            if m["kind"] not in ("rect", "arrow"):
                continue
            live = m.get("style") == "draw"             # Epic Pen: inside the camera, its stroke zoomed with it
            stroke = st.get("stroke_px", 5) if live else st.get("overview_stroke_px", 8)
            head = (st.get("head_px", 22) if live else st.get("overview_head_px", 40)) if m["kind"] == "arrow" else 0
            pts = [m["from"], m["to"]] + [p for k in m.get("path") or [] for p in (k["from"], k["to"])]
            src = (min(p["x"] for p in pts), min(p["y"] for p in pts), max(p["x"] for p in pts),
                   max(p["y"] for p in pts))
            grow = stroke / 2 + 0.6 * head                # an arrow's head: 0.6 of its length either side (Marks.tsx)
            a, b = nest(f(m["draw0"]), f(m["fade1"]) + 1)
            items.append({"f0": a, "f1": b, "colour": "orange", "src": src, "pad_src": grow if live else 0.0,
                          "pad_px": RING_MARK_PAD_PX + (0.0 if live else grow),
                          "what": f"{pip.MARK_NAMES.get(m['kind'], 'a mark')} drawn "
                                  f"{pip.tc(at + f(m['draw0']), fps)} to {pip.tc(at + f(m['fade1']), fps)}"})
        cur = plan.get("cursor") or {}
        r = pip.ring_radius(plan)                        # ClickRing's border-box, as the placement keeps clear of
        for c in cur.get("clicks") or []:
            end = min(c["t"] + pip.RING_S, c["until"]) if c.get("until") is not None else c["t"] + pip.RING_S
            x, y = c["at"]["x"], c["at"]["y"]
            a, b = nest(f(c["t"]), f(end) + 1)
            items.append({"f0": a, "f1": b, "colour": "orange", "src": (x - r, y - r, x + r, y + r), "pad_src": 0.0,
                          "pad_px": float(RING_MARK_PAD_PX),
                          "what": f"a click's ring at {pip.tc(at + f(c['t']), fps)}"})
        return cls([it for it in items if it["f1"] > it["f0"]], plan.get("camera") or [], at, fps,
                   plan.get("width", 1920), plan.get("height", 1080))

    def boxes(self, k):
        """The planned captions and marks at final frame k: [(colour, what, (x0, y0, x1, y1))], frame px, grown."""
        out, seen, view = [], set(), None
        for it in self.items:
            if not it["f0"] <= k < it["f1"]:
                continue
            if "box" in it:
                b = it["box"]
            else:
                if view is None:
                    view = cam.cam_at(self.keys, (k - self.at) / self.fps, self.W, self.H)
                s, x, y = view
                g = it["pad_src"] * s + it["pad_px"]
                b0 = it["src"]
                b = ((b0[0] - x) * s + self.W / 2 - g, (b0[1] - y) * s + self.H / 2 - g,
                     (b0[2] - x) * s + self.W / 2 + g, (b0[3] - y) * s + self.H / 2 + g)
            key = (it["colour"], it["what"], tuple(round(v) for v in b))
            if key not in seen:                           # (a stage's copy of an approved caption: the same box)
                seen.add(key)
                out.append((it["colour"], it["what"], b))
        return out


def ring_count(band, ring, bx, by, boxes, solid=None):
    """The planned-box rule on one frame: band, the frame's pixels over the oval's box grown by RING_PX (its top left
    at frame px bx, by); ring, the band's mask (_ring); boxes, RingPlan.boxes. Solid caption grey counts only inside a
    planned caption's box and solid mark orange only inside a planned mark's or click ring's, in the ring. solid:
    {"grey", "orange"} band masks to count instead of the band's own solid colours (the pixels the recording didn't
    explain: then it only names what was planned there). Returns (grey px, orange px, [{"what", "colour", "px"}] for
    each planned caption or mark whose box held any, whether any planned box reached the ring)."""
    h, w = ring.shape
    masks = []
    for colour, what, (x0, y0, x1, y1) in boxes:
        a0, b0 = max(0, math.floor(x0) - bx), max(0, math.floor(y0) - by)
        a1, b1 = min(w, math.ceil(x1) - bx), min(h, math.ceil(y1) - by)
        if a1 <= a0 or b1 <= b0:
            continue
        m = np.zeros_like(ring)
        m[b0:b1, a0:a1] = True
        m &= ring
        if m.any():
            masks.append((colour, what, m))
    if not masks:
        return 0, 0, [], False
    if solid is None:
        solid = {c: _solid(band, CAPTION_GREY, 10, 5) if c == "grey" else _solid(band, ACCENT, 40, 3)
                 for c in {c for c, _, _ in masks}}
    hits, per = {"grey": np.zeros_like(ring), "orange": np.zeros_like(ring)}, []
    for colour, what, m in masks:
        hit = solid[colour] & m
        hits[colour] |= hit
        n = int(hit.sum())
        if n:
            per.append({"what": what, "colour": colour, "px": n})
    return int(hits["grey"].sum()), int(hits["orange"].sum()), per, True


def _raw_seq(path, fps):
    """The run's recording as an exports.Seq (BT.709 limited range, as OBS writes it and the export reads)."""
    from pipeline.edit.ppro import exports
    p = Path(path)
    return exports.Seq({"name": p.name, "fps": fps, "frames": exports._count_frames(p), "dir": str(p.parent),
                        "h264": {"path": str(p)}})


def _ease(u):
    """remotion/src/track.ts easeInOutCubic."""
    return 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2


def _ramp(t, a, b, v0, v1):
    """Remotion's interpolate(t, [a, b], [v0, v1]), clamped."""
    if b <= a:
        return v1 if t >= b else v0
    return v0 + (v1 - v0) * min(1.0, max(0.0, (t - a) / (b - a)))


class Recording:
    """The main body's recording as the final shows it, to clear a ring pixel that is the page's own colour (Fable's
    M2, 2026-10-29). Final frame k is the approved sequence's frame f = k - nest_at; its picture is the run's raw
    recording at the frame Premiere's own placement puts there (final_remotion.premiere_segments: a piece from round(t
    * fps), its media from round(src_in * fps); a hold, frame round(src_t * fps), which its still is made from), seen
    through the view Premiere's keys give at f / fps (final_remotion.premiere_camera: what both finals play), and dimmed
    where a highlight's dim is up (the Highlighter's black layer at dim_opacity times its fade, outside its lit
    regions: remotion/src/overlays/Highlighter.tsx highlightAt). It covers the frames the main body shows with nothing
    of the stage over it: from the intro clip's end (layout intro_end) to the outro's start (outro_at) and the nest's
    end. Not modelled: the corrections' plates, the privacy blurs and the overlay cards (their pixels near the oval
    stay unexplained, so they fail)."""

    def __init__(self, plan, raw, at, lo, hi, fps, W=1920, H=1080):
        from pipeline.edit import final_remotion as fr        # (it imports this module: here, not at the top)
        import bisect
        self.raw, self.at, self.lo, self.hi, self.fps, self.W, self.H = raw, at, lo, hi, fps, W, H
        self.keys, self.segs = fr.premiere_camera(plan), fr.premiere_segments(plan)
        self.starts = [round(s["t"] * fps) for s in self.segs]
        self._seg = lambda f: max(0, bisect.bisect_right(self.starts, f) - 1)
        marks = plan.get("marks") or {}
        self.lights = [m for m in marks.get("layers") or [] if m["kind"] == "highlight"]
        self.dim = ((marks.get("style") or {}).get("highlight") or {}).get("dim_opacity", 0.42)

    @classmethod
    def load(cls, plan, run, layout, fps):
        """For a final's layout (final_report.json's), the run's raw recording (config.run_dir: archived runs too)."""
        from pipeline.config import run_dir
        at = layout["nest_at"]
        N = layout.get("N") or plan.get("durationInFrames")
        raw = run_dir(plan.get("run_id") or run) / plan.get("video", "raw.mp4")
        if not raw.exists():
            raise SystemExit(f"the ring test clears flagged frames by the recording: no {raw}")
        return cls(plan, _raw_seq(raw, fps), at, max(at, layout.get("intro_end", at)),
                   min(at + N, layout.get("outro_at", at + N)), fps, plan.get("width", 1920), plan.get("height", 1080))

    def covers(self, k):
        return self.lo <= k < self.hi

    def src_frame(self, k):
        """The raw recording's frame under final frame k."""
        f = k - self.at
        i = self._seg(f)
        s = self.segs[i]
        if s["type"] == "hold":
            return round(s["src_t"] * self.fps)
        return round(s["src_in"] * self.fps) + round((f - self.starts[i]) * s.get("speed", 1.0))

    def _dimmed(self, t, sx, sy):
        """The highlights' dim at time t over recording px (sx, sy): the factor each is multiplied by."""
        out = np.ones(sx.shape, np.float32)
        for h in self.lights:
            if t < h["draw0"] or t > h["fade1"]:
                continue
            fade = _ramp(t, h["fade0"], h["fade1"], 1.0, 0.0)
            if h.get("swap_from"):                        # the dim already up: the lit region moves
                u, a, sw = _ease(_ramp(t, h["draw0"], h["draw1"], 0.0, 1.0)), fade, h["swap_from"]
                mix = lambda p, q: {"x": p["x"] + (q["x"] - p["x"]) * u, "y": p["y"] + (q["y"] - p["y"]) * u}
                holes = [(mix(sw["from"], h["from"]), mix(sw["to"], h["to"]))]
            else:
                a, holes = min(fade, _ramp(t, h["draw0"], h["draw1"], 0.0, 1.0)), [(h["from"], h["to"])]
            holes += [(e["from"], e["to"]) for e in h.get("extra") or []]
            lit = np.zeros(sx.shape, bool)
            for p, q in holes:
                lit |= ((sx >= min(p["x"], q["x"])) & (sx <= max(p["x"], q["x"]))
                        & (sy >= min(p["y"], q["y"])) & (sy <= max(p["y"], q["y"])))
            out *= np.where(lit, 1.0, 1.0 - self.dim * a).astype(np.float32)
        return out

    def explained(self, k, frame, ys, xs, vals, bx, by):
        """Of the matched pixels at band (ys, xs) with export colours vals (one colour's, one frame's), those the
        recording frame shows there (bool per pixel): each channel within the range the recording's pixels within
        ring_reach(s) px take, widened by RING_RECORDING_LEVELS; none of them when, over more than RING_MIN_PX
        of them, the export's mean differs from the recording's at the same places by more than RING_RECORDING_MEAN on
        a channel (Fable's N1: a caption's flat 87 over a dialog's 92 shade).

        A range where the recording there spans at most RING_BLEND_SPAN_LEVELS: both renderers resample the recording
        smoothly when they zoom, so a thin line comes out as a blend of the line and the page that no one recording
        pixel has. Postgres final_remotion_r1, 00:03:13:07 to 00:03:16:08: the table's 1 px row lines under the
        dialog's shade and p2.02's dim, at 1.295x, showed 87 between the line's 81.6 and the page's 92.5 (a span of
        11), 5 levels from either, and failed 24 frames. Over a flat page the range is the page's own levels, so a
        caption there still fails. Where the span is wider (text: 55 levels and more on the shade), the nearest pixel
        within RING_RECORDING_LEVELS, as before: there a range would excuse a flat caption over the text's edges (Fable's
        L3, 2026-10-29: 27% of an 87 caption over 12% ink on a 93 page).

        The pixels within RING_OVAL_BLEED_PX of the oval's edge are explained whatever they show (the codec's smear of
        the oval's own picture into the page: the same final's last 3 frames, after the range, 21 to 25 pixels there),
        and the mean is taken over the rest.

        Two lookups can be a frame off, both towards a false fail, never a false clear (Fable's N6, left as they are):
        Premiere's sped-up pieces are files cut from -ss src_in, whose first frame is the first at or after it, where
        src_frame rounds; and under a Cross Dissolve the picture blends the outgoing piece's tail with the incoming's
        head, compared here with the incoming's only (two page colours can blend to the caption grey for a frame)."""
        t = (k - self.at) / self.fps
        s, x, y = cam.cam_at(self.keys, t, self.W, self.H)
        rh, rw = frame.shape[:2]
        v = vals.astype(np.float32)
        lo, hi, same = np.full(v.shape, np.inf, np.float32), np.full(v.shape, -np.inf, np.float32), None
        best = np.full(len(xs), np.inf, np.float32)      # the nearest recording pixel's difference (worst channel)
        R = ring_reach(s)                                # (the zoom's resampling: N12 final r3)
        for dy in range(-R, R + 1):
            for dx in range(-R, R + 1):
                sx = np.clip(np.floor(x + (bx + xs + dx + 0.5 - self.W / 2) / s), 0, rw - 1).astype(int)
                sy = np.clip(np.floor(y + (by + ys + dy + 0.5 - self.H / 2) / s), 0, rh - 1).astype(int)
                rec = frame[sy, sx].astype(np.float32) * self._dimmed(t, sx, sy)[:, None]
                lo, hi = np.minimum(lo, rec), np.maximum(hi, rec)
                best = np.minimum(best, np.abs(v - rec).max(axis=1))
                if dx == 0 and dy == 0:
                    same = rec
        near = _bleed_zone(RING_OVAL_BLEED_PX)[ys, xs]
        far = ~near
        if far.sum() > RING_MIN_PX and np.abs((v[far] - same[far]).mean(axis=0)).max() > RING_RECORDING_MEAN:
            return near.copy()
        blend = (hi - lo).max(axis=1) <= RING_BLEND_SPAN_LEVELS   # a line's size of step: its blends are the page's
        in_range = ((v >= lo - RING_RECORDING_LEVELS) & (v <= hi + RING_RECORDING_LEVELS)).all(axis=1)
        return near | np.where(blend, in_range, best <= RING_RECORDING_LEVELS)


def _clip_frames(path, spot, a, b, W, H):
    """Frames a..b-1 of an oval clip, its oval's box only, as RGB (BT.709, as Premiere reads it)."""
    import subprocess
    from pipeline.config import tool
    cxs, cys = pip.corners(W, H)[spot]
    x0, y0 = cxs - pip.OVAL_W // 2, cys - pip.OVAL_H // 2
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(path), "-vf",
                          f"select='between(n\\,{a}\\,{b - 1})',crop={pip.OVAL_W}:{pip.OVAL_H}:{x0}:{y0},"
                          "scale=in_color_matrix=bt709:in_range=tv:out_range=pc", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    got = np.frombuffer(raw, np.uint8).reshape(-1, pip.OVAL_H, pip.OVAL_W, 3)
    if len(got) != b - a:
        raise SystemExit(f"{path}: {len(got)} of frames {a} to {b - 1}")
    return got


def box_source(what, k, Lo, clips_dir):
    """Where the scan finds the planned picture of the box's frame k (box_frames' what) outside the renders: (what,
    clip path, the clip's frame), or (what, None, None) for a picture. The stage's own oval: the stage clips; with the
    layers (Lo "layered"), the avatar's layer the build placed over k (Lo "layers": a render of him over each clip,
    or a move's render), stopping on a picture or a clip that isn't there (Fable, R108 review of the layers, L8)."""
    if what not in ("the intro's oval", "the outro's oval"):
        return what, None, None
    if what == "the outro's oval" and k < Lo.get("box_until", Lo["outro_at"]):
        return "the outro's still", None, None
    if Lo.get("layered"):
        l = next((x for x in Lo.get("layers", []) if x["track"] == LAYER_TRACKS["avatar"]
                  and x["start"] <= k < x["end"]), None)
        path = clips_dir / f"{l['key']}.mov" if l else None
        if path is None or not path.exists():
            raise SystemExit(f"{what} at frame {k}: the build placed {l['key'] + ' (no ' + path.name + ')' if l else 'no'}"
                             " avatar layer there to compare it with")
        return what, path, k - l["start"]
    if what == "the intro's oval":
        return ((what, clips_dir / "intro_quick.mov", k - Lo["intro_split"]) if k >= Lo["intro_split"] else
                (what, clips_dir / "intro_common.mov", k))
    return what, clips_dir / "outro_common.mov", k - Lo["outro_at"]


def shift_of(a, b, inside, reach=HANDOVER_REACH_PX):
    """The whole-pixel (dx, dy) that best lays b over a inside the oval (b's picture sits that far from a's: dx > 0,
    to the right), its mean difference, and the difference unshifted. a, b: the export's oval insides (float RGB)."""
    ga, gb = a.mean(axis=2), b.mean(axis=2)
    core = inside.copy()                                 # the inside, away from the edge the shift wraps
    core[:reach + 1], core[-reach - 1:], core[:, :reach + 1], core[:, -reach - 1:] = False, False, False, False
    best = None
    for dy in range(-reach // 2, reach // 2 + 1):
        for dx in range(-reach, reach + 1):
            d = float(np.abs(ga - np.roll(np.roll(gb, -dy, 0), -dx, 1))[core].mean())
            if best is None or d < best[2]:
                best = (dx, dy, d)
    return best[0], best[1], round(best[2], 2), round(float(np.abs(ga - gb)[core].mean()), 2)


def handovers(ex, by_frame, inside, fps, W, H):
    """R299: where the box changes source in view (consecutive frames at one spot, both at full opacity, from two
    sources: a render's oval clip and the stage's own oval, say), the shift of the export's oval picture between them,
    beside the shift between the frames either side (the head's own motion): [{"frame", "tc", "from", "to",
    "shift_px", "diff", "unshifted", "before_px", "after_px", "ok"}]. ok: shifted at most HANDOVER_MAX_PX and, laid
    over at that shift, within MATCH_MAX (a picture unlike the one before is a cut in view, not a hand-over)."""
    keys = sorted(by_frame)
    out = []
    for k0, k in zip(keys, keys[1:]):
        (s0, q0, w0), (s1, q1, w1) = by_frame[k0][:3], by_frame[k][:3]
        if k != k0 + 1 or s0 != s1 or q0 < 1.0 or q1 < 1.0 or w0 == w1 or k0 - 1 not in by_frame or k + 1 not in by_frame:
            continue
        cx, cy = pip.corners(W, H)[s1]
        x0, y0 = cx - pip.OVAL_W // 2, cy - pip.OVAL_H // 2
        fr = [arr[y0:y0 + pip.OVAL_H, x0:x0 + pip.OVAL_W].astype(np.float32)
              for _, _, arr in ex.scan(start=(k0 - 1) / fps, end=(k + 1) / fps)]
        if len(fr) != 4:                                 # (the export's end, say): listed, not measured
            out.append({"frame": k, "tc": pip.tc(k, fps), "from": w0, "to": w1, "ok": True,
                        "unmeasured": f"{len(fr)} of the 4 frames read"})
            continue
        dx, dy, d, d0 = shift_of(fr[1], fr[2], inside)
        before, after = shift_of(fr[0], fr[1], inside)[:2], shift_of(fr[2], fr[3], inside)[:2]
        out.append({"frame": k, "tc": pip.tc(k, fps), "from": w0, "to": w1, "shift_px": [dx, dy], "diff": d,
                    "unshifted": d0, "before_px": list(before), "after_px": list(after),
                    "ok": max(abs(dx), abs(dy)) <= HANDOVER_MAX_PX and d <= MATCH_MAX})
    return out


def video_seq(path, fps):
    """An H.264 of the final made outside pipeline.edit.ppro.exports (the Remotion final's, R277) as an exports.Seq:
    frame k is the video's frame k, decoded as BT.709 limited range."""
    from pipeline.edit.ppro import exports
    p = Path(path).resolve()
    return exports.Seq({"name": p.name, "fps": fps, "frames": exports._count_frames(p), "dir": str(p.parent),
                        "h264": {"path": str(p)}})


def scan(prproj, out, run, video=None, approved_dir=None):
    """Premiere's H.264 of the final (pipeline.edit.ppro.exports; export it first) against the build's own placement
    (box_frames.json): at every frame the box is up at full opacity, the oval's opaque inside is the planned picture
    (the render's frame from its oval clip, or the still: the picture of the corner the frame's box is at, so --still's
    stays at every corner are each compared with their own) within MATCH_MAX levels, and of the clip's frames before,
    at and after it the planned one is the closest (lip sync: Premiere placed each clip by its frames).

    The ring test (C7, X6: nothing of a caption or a mark within CLEAR_PX of the box), at every frame the box is up at
    full opacity. The trigger is the colour anywhere in the band RING_PX outside the oval: more than RING_MIN_PX solid
    pixels of caption-box grey or of mark orange ("ring_flagged" counts those frames). A flagged frame then fails or is
    cleared ("ring_cleared", as spans with what cleared them):
      * in the main body (Recording: from the intro clip's end to the outro's start), by the recording. Each matched
        pixel is compared with the raw recording at the same place (the approved plan's pieces and Premiere's camera
        keys, a highlight's dim applied); one the recording shows within RING_RECORDING_LEVELS is the page's own
        colour, the rest are drawn by the edit, and more than RING_MIN_PX of them fail the frame. So the screen's own
        colours are cleared (Quick Sight's shade under a dialog, (93, 93, 93) against the caption's (87, 87, 87),
        failed Athena final_r4 on 528 frames; its gold SPICE badge, (203, 120, 4), S3 final_r6 on one: INTERVENTIONS
        round 2, rows 19 and 18) while a caption or mark drawn where the plan didn't put it still fails (Fable's M2,
        2026-10-29). Its limit: a caption box (a flat 87, 5 to 8 off the dialog shade) over a page within
        RING_RECORDING_LEVELS and RING_RECORDING_MEAN of its grey is cleared where its levels meet the page's;
      * in the intro's and outro's stage (no recording under it), by the plan: only colour inside a planned caption's
        or mark's box counts (RingPlan: the final's own and the approved review folder's caption_titles.json, the
        approved plan's marks and click rings through its camera; ring_count).
    Each failing frame's entry says which rule failed it ("rule") and names the planned captions and marks whose boxes
    held the pixels ("planned"; none: nothing was planned there). A planned caption or mark near the oval with none
    of its colour in the ring reports nothing: the placement's geometric check (placement_check, pip.blocked_frames)
    answers for the plan, this test for the pixels.

    approved_dir: the approved review folder the final was built from (main's and final_remotion's), else
    final_report.json's "approved". Results in out/scan.json. video: another H.264 of the same final to scan instead
    (video_seq; prproj unused)."""
    from PIL import Image
    from pipeline.edit.ppro import exports
    meta = json.loads((out / "final_report.json").read_text(encoding="utf-8"))
    fps, W, H, at = meta["fps"], 1920, 1080, meta["layout"]["nest_at"]
    if not approved_dir and meta.get("approved"):        # as recorded, where it is now (an archived run: G:)
        approved_dir = run_path(meta["approved"])
    if not approved_dir:
        raise SystemExit("the scan's ring test needs the approved review folder the final was built from (its "
                         "caption_titles.json and plan): pass it, or rebuild the final (final_report.json's "
                         "\"approved\")")
    where = RingPlan.load(out, meta, run, approved_dir)   # where captions and marks are drawn, frame by frame
    ex = exports.Exports(prproj).seq(seq_name(run)) if video is None else video_seq(video, fps)
    by_frame = {fr: (spot, q, what) for fr, spot, q, what in
                json.loads((out / "box_frames.json").read_text(encoding="utf-8"))}
    inside, ring = pip.oval_alpha() == 255, _ring()
    corner_pngs, stills_rgb = meta.get("still_pngs") or {}, {}

    def still_of(spot):
        """The still's picture at a corner (--still's still_pngs; else the first stay's, the only corner it shows at)."""
        if spot not in stills_rgb:
            stills_rgb[spot] = np.asarray(Image.open(run_path(corner_pngs.get(spot) or meta["still_png"]))
                                          .convert("RGB"))
        return stills_rgb[spot]
    res = {"frames_box_up": 0, "compared": 0, "worst_match": [], "sync_off": [], "ring": [], "ring_frames": 0,
           "ring_flagged": 0, "ring_cleared": [], "approved": str(Path(approved_dir).resolve()), "match_mean": None}
    diffs = []
    L = meta["layout"]
    body = (max(at, L.get("intro_end", at)), min(at + (L.get("N") or 10 ** 9), L.get("outro_at", 10 ** 9)))
    flagged, failed, cleared = [], [], []          # main-body frames for the recording; the ring's verdicts

    def box_of(spot):
        cxs, cys = pip.corners(W, H)[spot]
        return cxs - pip.OVAL_W // 2, cys - pip.OVAL_H // 2

    def look(k, arr):
        """The ring test on one exported frame; the oval's inside as floats, or None when not at full opacity."""
        spot, q, what = by_frame[k]
        res["frames_box_up"] += 1
        x0, y0 = box_of(spot)
        bx, by = x0 - RING_PX, y0 - RING_PX
        band = arr[by:by + ring.shape[0], bx:bx + ring.shape[1]]
        # at full opacity only: a fading oval's edge over a dialog's dimmed page blends to the caption grey (S3 round
        # 3, 00:01:34:07, 26 px on the fade's first frame, no caption near); a caption there is still up when it's opaque
        if band.shape[:2] == ring.shape and q >= 1.0:
            solid = {"grey": _solid(band, CAPTION_GREY, 10, 5) & ring, "orange": _solid(band, ACCENT, 40, 3) & ring}
            g, o = int(solid["grey"].sum()), int(solid["orange"].sum())
            if g > RING_MIN_PX or o > RING_MIN_PX:      # the colour anywhere in the ring: the trigger
                res["ring_flagged"] += 1
                if body[0] <= k < body[1]:              # the main body: cleared (or not) by the recording, later
                    flagged.append((k, spot, what, bx, by, g, o,
                                    {c: (*np.nonzero(m), band[m]) for c, m in solid.items() if m.any()}))
                else:                                   # the stage's frames: no recording; the planned boxes
                    g2, o2, per, _ = ring_count(band, ring, bx, by, where.boxes(k), solid)
                    if g2 > RING_MIN_PX or o2 > RING_MIN_PX:
                        failed.append({"frame": k, "tc": pip.tc(k, fps), "spot": spot, "grey_px": g2, "orange_px": o2,
                                       "what": what, "planned": per, "rule": "the stage: inside a planned box"})
                    else:
                        cleared.append((k, spot, g, o, "the plan: the stage's frames, outside every planned caption "
                                                       "and mark"))
        return arr[y0:y0 + pip.OVAL_H, x0:x0 + pip.OVAL_W].astype(np.float32) if q >= 1.0 else None

    def by_recording():
        """The flagged main-body frames against the recording, decoded RING_DECODE_CHUNK frames at a time: a matched
        pixel the recording doesn't show there fails; the planned boxes name what was planned near it."""
        if not flagged:
            return
        rec = Recording.load(_approved_plan(Path(approved_dir)), run, L, fps)
        for i in range(0, len(flagged), RING_DECODE_CHUNK):
            part = flagged[i:i + RING_DECODE_CHUNK]
            frames = rec.raw.frames_at([rec.src_frame(x[0]) for x in part])
            for k, spot, what, bx, by, g, o, hit in part:
                src = rec.src_frame(k)
                left = {c: np.zeros_like(ring) for c in ("grey", "orange")}
                for c, (ys, xs, vals) in hit.items():
                    ok = rec.explained(k, frames[min(max(src, 0), rec.raw.frames - 1)], ys, xs, vals, bx, by)
                    left[c][ys[~ok], xs[~ok]] = True
                g2, o2 = int(left["grey"].sum()), int(left["orange"].sum())
                if g2 > RING_MIN_PX or o2 > RING_MIN_PX:
                    per = ring_count(None, ring, bx, by, where.boxes(k), left)[2]
                    failed.append({"frame": k, "tc": pip.tc(k, fps), "spot": spot, "grey_px": g2, "orange_px": o2,
                                   "what": what, "planned": per, "rule": "the recording: not the page's own colour"})
                else:
                    cleared.append((k, spot, g, o, "the recording: the page's own colour there"))

    def spans_of(items):
        """Cleared frames as spans (consecutive frames, one spot, one reason)."""
        out = []
        for k, spot, g, o, by in sorted(items):
            if out and k == out[-1]["to"] + 1 and spot == out[-1]["spot"] and by == out[-1]["by"]:
                x = out[-1]
                x["to"], x["frames"] = k, x["frames"] + 1
                x["grey_px_max"], x["orange_px_max"] = max(x["grey_px_max"], g), max(x["orange_px_max"], o)
            else:
                out.append({"from": k, "to": k, "frames": 1, "spot": spot, "grey_px_max": g, "orange_px_max": o,
                            "by": by})
        for x in out:
            x["from_tc"], x["to_tc"] = pip.tc(x["from"], fps), pip.tc(x["to"], fps)
        return out

    counts = {}

    def note(k, what, d):
        grp = "the avatar's renders" if what.startswith(("III-", "IV-", "V-")) else what   # R347: III in the ovals
        counts[grp] = counts.get(grp, 0) + 1
        res["compared"] += 1
        diffs.append(d)
        if d > MATCH_MAX:
            res["worst_match"].append({"frame": k, "tc": pip.tc(k, fps), "what": what, "mean_diff": round(d, 2)})

    covered = set()
    until = meta["layout"].get("box_until")             # where the outro's stage takes the oval over (as the XML
    for c in (meta.get("ovals") or {}).get("clips", []):   # stops the clip: oval_clip); each render's stay, its clip's
        a, b = at + c["f0"], at + c["f1"]                # frames beside it. R297: the outro's carried last stay runs
        if until is not None:                            # to the main body's end, past box_until
            b = min(b, until)
        j0 = c["f0"] - c["clip_f0"]
        lo, hi = max(0, j0 - 1), min(c["frames"], j0 + (b - a) + 1)
        planned = _clip_frames(c["file"], c["spot"], lo, hi, W, H)
        for k, t, arr in ex.scan(start=a / fps, end=(b - 1) / fps):
            covered.add(k)
            got = look(k, arr)
            if got is None:
                continue
            j = k - a + j0 - lo
            ds = {o: float(np.abs(got - planned[j + o])[inside].mean()) for o in (-1, 0, 1)
                  if 0 <= j + o < len(planned)}
            note(k, c["segment"], ds[0])
            best = min(ds, key=ds.get)
            if best != 0 and ds[best] < ds[0] - 0.5:     # a neighbour clearly closer: Premiere showed another frame
                res["sync_off"].append({"frame": k, "tc": pip.tc(k, fps), "what": c["segment"], "off": best,
                                        "diffs": {str(o): round(v, 2) for o, v in ds.items()}})
    # the stage's own oval (the intro's render through the box's first stay, R237; the outro's before its growth)
    # against the stage clip's frames, and the stills against their pictures: each frame of the export's oval is the
    # planned one, and of its neighbours the planned one is the closest
    clips_dir, Lo = run_path(meta["media"]["clips"]), meta["layout"]     # recorded: an archived run's too (G:)
    outro_still = clips_dir / "outro_oval_still.png"
    intro_still = clips_dir / "intro_oval_still.png"
    pics = {OUTRO_STILL_WHAT: np.asarray(Image.open(outro_still).convert("RGB")) if outro_still.exists() else None,
            INTRO_STILL_WHAT: np.asarray(Image.open(intro_still).convert("RGB")) if intro_still.exists() else None}

    source = lambda k: box_source(by_frame[k][2], k, Lo, clips_dir)

    rest = sorted(k for k in by_frame if k not in covered)
    runs, cur = [], []
    for k in rest:                                       # runs of frames from one source, consecutive
        if cur and (k != cur[-1] + 1 or source(k)[:2] != source(cur[-1])[:2]):   # (a still beside the outro's:
                                                                                # two runs, Fable w2 F1)
            runs.append(cur)
            cur = []
        cur.append(k)
    runs += [cur] if cur else []
    for r in runs:
        what, path, j0 = source(r[0])
        planned = None
        if path is not None:
            lo = max(0, j0 - 1)
            n_clip = final.video_frames(path, fps)      # one past the run, inside the clip (Fable, r5)
            planned = _clip_frames(path, by_frame[r[0]][0], lo, min(n_clip, j0 + len(r) + 1), W, H)
        for k, t, arr in ex.scan(start=r[0] / fps, end=r[-1] / fps):
            got = look(k, arr)
            if got is None:
                continue
            x0, y0 = box_of(by_frame[k][0])
            if path is None:
                what_k = source(k)[0]
                pic = still_of(by_frame[k][0]) if what_k == STILL_WHAT else pics.get(what_k)
                if pic is None and what_k in (INTRO_STILL_WHAT, OUTRO_STILL_WHAT):   # (Fable w3 F4)
                    raise SystemExit(f"{what_k}: its picture in {meta['media']['clips']} is missing; the scan "
                                     f"can't compare frame {k}")
                if pic is not None:
                    note(k, what_k, float(np.abs(got - pic[y0:y0 + pip.OVAL_H, x0:x0 + pip.OVAL_W])[inside].mean()))
                continue
            j = source(k)[2] - lo
            ds = {o: float(np.abs(got - planned[j + o])[inside].mean()) for o in (-1, 0, 1)
                  if 0 <= j + o < len(planned)}
            note(k, what, ds[0])
            best = min(ds, key=ds.get)
            if best != 0 and ds[best] < ds[0] - 0.5:
                res["sync_off"].append({"frame": k, "tc": pip.tc(k, fps), "what": what, "off": best,
                                        "diffs": {str(o): round(v, 2) for o, v in ds.items()}})
    by_recording()
    res["ring_frames"] = len(failed)
    res["ring"] = sorted(failed, key=lambda x: x["frame"])[:400]
    res["ring_cleared"] = spans_of(cleared)[:200]
    res["handovers"] = handovers(ex, by_frame, inside, fps, W, H)      # R299: no jump where the source changes
    res["by_source"] = {w: n for w, n in sorted(counts.items())}
    res["match_mean"] = round(float(np.mean(diffs)), 2) if diffs else None
    res["match_max"] = round(float(np.max(diffs)), 2) if diffs else None
    res["worst_match"] = sorted(res["worst_match"], key=lambda x: -x["mean_diff"])[:50]
    res["ok"] = (not res["worst_match"] and not res["sync_off"] and not res["ring_frames"]
                 and all(h["ok"] for h in res["handovers"]))
    (out / "scan.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


# ------------------------------------------------------------------------------------------------- the review's frames
def review_times(out):
    """The moments the round's visual review looks at (V2), each (final seconds, what): the series card through its
    entrance, hold and exit; the intro's moves and its join into the main body; every move and hide of the box (mid
    fade in, just in, just before the fade out, mid fade out); the outro's oval, its growth, the recap card, the call to
    action through the subscribe animation's moments and the url; the cut to the logo."""
    sp = json.loads((out / "stage_plan.json").read_text(encoding="utf-8"))
    rep = json.loads((out / "final_report.json").read_text(encoding="utf-8"))
    fps, L, T = sp["fps"], rep["layout"], sp["times"]
    at, oa = L["nest_at"] / fps, L["outro_at"] / fps
    fr = lambda k: round(k) / fps
    ser = sp["intro"]["series"]
    out_t = [(0.0, "the intro's first frame")]
    out_t += [(ser["t0"] + x, f"series card: in +{x:.2f} s") for x in (0.3, 0.6, 0.9, 1.2, 1.6, 3.0)]
    out_t += [(ser["t1"] - x, f"series card: out -{x:.2f} s") for x in (1.0, 0.6, 0.4)]
    zoom = next((m for m in sp["intro"]["avatar"]["moves"] if m["to"] == "box"), None)   # R565: none, no oval
    out_t += [(T["intro_move"] + 0.3, "the move to the left third"), (T["intro_move"] + 3.0, "the left third, roadmap")]
    out_t += ([(T["intro_expand"] + 0.15, "zoom-down starts"), (T["intro_expand"] + 0.45, "zoom-down"),
               (T["intro_expand"] + zoom["dur"] + 0.15,   # X10 (R501) may lengthen the zoom (Fable's L1)
                "the oval over the Part 1 card"), (at + 1.0, "the main body under the oval")] if zoom else
              [(T["intro_fade_out"] + 0.15, "the avatar fading out (no oval, R565)"),
               (T["intro_fade_out"] + 0.45, "the avatar gone"), (at + 1.0, "the main body, voice only")])
    first = json.loads((Path(sp["pip"]["dir"]) / "pip_spans.json").read_text(encoding="utf-8"))["spans"][0]
    if not zoom:
        pass                                       # (R565: the first stay is a stay like any, listed below)
    elif sp.get("intro_carries_first_stay"):       # R237: the intro's render through the box's first stay
        out_t += [(fr(L["nest_at"] + 60), "the first stay: the intro's render in the oval"),
                  (fr((L["nest_at"] + L["intro_end"]) / 2), "the first stay, mid"),
                  (fr(L["intro_end"] - 12), "the first stay before its fade out"),
                  (fr(L["intro_end"] - 4), "the first stay fading out")]
    else:
        bf = L.get("box_from", L["intro_end"])
        out_t += [(fr(bf - 1), "the zoom-down's last frame" if bf < L["intro_end"] else "the intro clip's last frame"),
                  (fr(bf), "the still's first frame"),
                  (fr(L["nest_at"] + first["f1"] - 5), "the still fading out (first stay's end)")]
    h = next((x for x in L.get("layers", []) if x["key"] == "intro_handover"), None)
    if h:                                           # the Part 1 hand-over: the stage's copy, then the nest's own card
        out_t += [(fr(h["start"] + 6), "the Part 1 hand-over (the stage's copy)"),
                  (fr(h["end"] - 1), "the hand-over's last frame"), (fr(h["end"]), "the nest's own Part 1 card")]
    for c in (rep.get("ovals") or {}).get("clips", []) + rep.get("box_stills", []):     # a render's stay or the still's
        a, b, w = L["nest_at"] + c["f0"], L["nest_at"] + c["f1"], f"{c['segment']} at the {pip.SPOT_NAMES[c['spot']]}"
        if c["fades"]["in"]:
            out_t += [(fr(a + 4), f"{w}: fading in"), (fr(a + 12), f"{w}: in")]
        out_t += [(fr((a + b) / 2), f"{w}: mid stay")]
        if c["fades"]["out"]:
            out_t += [(fr(b - 12), f"{w}: before its fade out"), (fr(b - 4), f"{w}: fading out")]
    ost, sub = sp.get("outro_still") or {}, sp["cta"]["subscribe"]["layer"]
    if ost:
        out_t += [(oa + ost["t0"] + 0.15, "the outro's oval fading in"), (oa + ost["t0"] + 0.5, "the outro's oval")]
    elif sp["pip"]["handover"].get("box_up_at_end"):    # the hand-over from the box to the outro's clip (or its growth)
        bu = L.get("box_until", L["outro_at"])
        out_t += [(fr(bu - 1), "the last stay's last frame"),
                  (fr(bu), "the outro clip's first frame (the oval taken over)" if bu == L["outro_at"] else
                   "the growth's first frame (the oval taken over)")]
    out_t += [(oa + T["outro_grow"] + 0.15, "the stage fading in (no oval, R565)" if T.get("outro_fade_in") is not None
               else "the growth"), (oa + T["outro_card"] + 0.6, "the recap card"),
              (oa + T["outro_card"] + 20.0, "the recap card, rows ticked"),
              (oa + T["outro_full"] + 0.2, "back to full frame"), (oa + sub["t0"] + 0.3, "subscribe: +0.30 s"),
              (oa + sub["t0"] + 0.85, "subscribe: +0.85 s"), (oa + sub["t0"] + 1.6, "subscribe: words in"),
              (oa + sub["bell"] + 0.05, "subscribe: the bell's click"), (oa + sub["bell"] + 0.3, "the bell rings"),
              (oa + sub["thumb"] + 0.05, "subscribe: the thumb's click"), (oa + sub["thumb"] + 0.45, "after the thumb"),
              (oa + sub["t0"] + 5.0, "subscribe: the hold"), (oa + sub["t1"] - 0.7, "subscribe: the exit"),
              (oa + T["outro_url"] + 1.0, "url: writing"), (oa + T["outro_url"] + 3.0, "url: written"),
              (fr(L["logo_at"] - 1), "the last frame before the logo"), (fr(L["logo_at"] + 1), "the logo outro")]
    return [(round(t, 4), w) for t, w in out_t]


def review_frames(prproj, out, run, per_sheet=6):
    """The review's frames from Premiere's H.264 (pipeline.edit.ppro.exports; R240), each to out/review/frame_<ms>.png
    and on labelled sheets of per_sheet (two across, 960 px each): out/review/sheet_NN.png and times.json."""
    from PIL import Image, ImageDraw, ImageFont
    from pipeline.edit.ppro import exports
    d = out / "review"
    times = review_times(out)
    ex = exports.Exports(prproj).seq(seq_name(run))
    ex.pull([t for t, _ in times], d)
    font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 24)
    w, h = 960, 540
    sheets = []
    for i in range(0, len(times), per_sheet):
        part = times[i:i + per_sheet]
        im = Image.new("RGB", (2 * w, h * ((len(part) + 1) // 2)), (20, 20, 20))
        for j, (t, what) in enumerate(part):
            fr = Image.open(d / f"frame_{round(t * 1000):07d}.png").convert("RGB").resize((w, h))
            dr = ImageDraw.Draw(fr)
            label = f"{pr.timecode(round(t * ex.fps), ex.fps)}  {what}"
            dr.rectangle((0, 0, 12 + dr.textlength(label, font=font), 34), fill=(20, 20, 20))
            dr.text((6, 2), label, font=font, fill=(255, 220, 0))
            im.paste(fr, ((j % 2) * w, (j // 2) * h))
        p = d / f"sheet_{i // per_sheet + 1:02d}.png"
        im.save(p)
        sheets.append(str(p))
    (d / "times.json").write_text(json.dumps([{"t": t, "tc": pr.timecode(round(t * ex.fps), ex.fps), "what": w_,
                                               "frame": str(d / f"frame_{round(t * 1000):07d}.png")}
                                              for t, w_ in times], indent=1), encoding="utf-8")
    return sheets


# ------------------------------------------------------------------------------------------------- R243's measures
def cta_check(prproj, out, run, video=None):
    """R243's two measures on the built final: the series card's clearance from the avatar's face, on the intro's own
    render (tools/remotion_ctas.py check --only=card: its "face" entry, 12 px wanted), and "Thanks for Watching!"
    against what is behind it in Premiere's own frames (tools/remotion_ctas.py text_pixels: the words' ink from the
    animation rendered alone, stage.alone_job, against a ring around the letters; G6 exempts the words, R235, so the
    figure says how well they read). Premiere's frames come from its single-frame export (fine detail, R240), opened
    only when no project is (R104). Results in out/cta_check/cta_check.json. video: another H.264 of the same final,
    its frames read instead of Premiere's (video_seq; prproj unused)."""
    import subprocess
    from pipeline.config import tool
    from pipeline.edit.ppro import framecheck
    sp = json.loads((out / "stage_plan.json").read_text(encoding="utf-8"))
    rep = json.loads((out / "final_report.json").read_text(encoding="utf-8"))
    fps, oa = sp["fps"], rep["layout"]["outro_at"] / sp["fps"]
    L = sp["cta"]["subscribe"]["layer"]
    times = [L["thumb"] + 0.8, L["t0"] + 5.0]                # stage seconds (remotion_ctas's check_at)
    d = (out / "cta_check").resolve()
    d.mkdir(exist_ok=True)
    got = stage.alone_path(sp, Path(rep["media"]["clips"]))     # the clips the final used (--clips: another build's)
    if not got:
        raise SystemExit("no subscribe animation rendered alone in this folder")
    alone, a0 = got
    finals = [round((oa + t) * fps) / fps for t in times]
    if video is None:
        framecheck.check(prproj, d, finals, seq_name(run))
    else:
        video_seq(video, fps).pull(finals, d)
    import importlib.util
    spec = importlib.util.spec_from_file_location("remotion_ctas", ROOT / "tools" / "remotion_ctas.py")
    rc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rc)
    res = {"thanks_for_watching": []}
    for t, ft in zip(times, finals):
        comp = d / f"frame_{round(ft * 1000):07d}.png"
        k = round((t - a0) * fps)
        al = d / f"alone_{k:05d}_alpha.png"
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(alone), "-vf", f"select=eq(n\\,{k})",
                        "-frames:v", "1", "-pix_fmt", "rgba", str(al)], check=True)
        res["thanks_for_watching"].append({"stage_s": round(t, 3), "final_tc": pr.timecode(round(ft * fps), fps),
                                           ("premiere_frame" if video is None else "frame"): str(comp),
                                           **(rc.text_pixels(comp, al, ctas.TEXT_BOX) or {"error": "no ink found"})})
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "remotion_ctas.py"), "check", str(out), str(d / "card"),
                        "--only=card"], capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT)
    if r.returncode:
        raise SystemExit(f"remotion_ctas check failed: {r.stderr[-2000:]}")
    card = json.loads((d / "card" / "checks.json").read_text(encoding="utf-8"))["card"]
    res["series_card"] = {"face": card.get("face"), "findings": card.get("findings"),
                          "frames": [{k: f[k] for k in ("t", "overlay_box", "inside_title_safe", "captions")}
                                     for f in card.get("frames", [])]}
    (d / "cta_check.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    return res


# ------------------------------------------------------------------------------------------------- the plan
def test_mark(spans_doc):
    """Loop build 5f (Fable's finding 4 on 5d): {"test_override": its variable} for a test placement's final (pip's
    AIDV_B5D_TEST_NO_CORNERS), so its report says why it has no ovals; {} otherwise (a round's report as before)."""
    return {"test_override": spans_doc["test_override"]} if spans_doc.get("test_override") else {}


test_mark.__test__ = False                               # (pytest: not a test)


def plan_final(run_dir, steps, approved_dir, out, pipd, still, renders=None, clips_arg=None, no_render=False,
               flat=False, avatar_render=False, render=None):
    """Everything main builds before Premiere, written to out as it always was: the stage plan and its layers, the
    stage clips (rendered unless clips_arg or no_render; render stands in for stage.render), the voices, the cues, the
    logo, the box's stays, the layout, the XML, the captions, the checks, the report and the build job. Shared with
    pipeline.edit.final_remotion (R277), so both builders read the same plan. Returns {"rc": 1} when the stage's
    render failed, else the pieces (sp, layers, L, xml, motion, tj, places, found, boxes, report, job, problems, ...)."""
    pub = run_dir / "stage_public"
    pub.mkdir(exist_ok=True)
    plan = json.loads((run_dir / "edit_plan.json").read_text(encoding="utf-8"))
    fps, W, H, run = plan["fps"], plan["width"], plan["height"], plan["run_id"]
    prproj = out / f"{run}_final.prproj"
    doc = json.loads(Path(steps).read_text(encoding="utf-8"))
    qs = doc["stage"]["quick"]
    if not (qs.get("series") and qs.get("subscribe")):
        raise SystemExit("the steps file's stage.quick has no series card or subscribe animation (R243)")
    spans_doc = json.loads((pipd / "pip_spans.json").read_text(encoding="utf-8"))
    if spans_doc.get("test_override") and os.environ.get(spans_doc["test_override"]) != "1":   # loop build 5d
        raise SystemExit(f"{pipd} is a test placement ({spans_doc['test_override']}=1, build 5d's proof): never a "
                         "round's final")
    if spans_doc.get("test_override"):                   # loop build 5f (Fable's finding 4 on 5d): and never written
        from pipeline.config import RUNS                 # into a run's own folder, a round's place, but a _b5d_* one
        o = Path(out).resolve()
        if o.is_relative_to(RUNS.resolve()) and not o.name.startswith("_b5d_"):
            raise SystemExit(f"{pipd} is a test placement ({spans_doc['test_override']}=1): its final goes outside "
                             f"runs/ or in a folder named _b5d_*, not {o}")
    rplan = None
    if not still:                                        # the renders' plan, made on this very placement
        rplan = json.loads((pipd / "avatar_iv_plan.json").read_text(encoding="utf-8"))
        if Path(rplan["placement"]).resolve() != (pipd / "pip_spans.json").resolve():
            raise SystemExit(f"{pipd / 'avatar_iv_plan.json'} was planned on {rplan['placement']}")
    N = final.nest_frames(approved_dir, f"{run} full")
    if spans_doc["frames"] != N:
        raise SystemExit(f"{pipd} was placed on {spans_doc['frames']} frames, the approved sequence is {N}")
    sp = stage.plan_quick(run_dir, doc, plan, approved_dir, pub, pipd)
    (out / "stage_plan.json").write_text(json.dumps(sp, indent=1), encoding="utf-8")
    print(json.dumps(sp["times"], indent=1), "nest at frame", sp["nest_at"])
    # the stage as layers (David's qs1b notes A.2), unless --flat; the still's picture with keys unless --avatar-render
    layered, png = not flat, not avatar_render
    layers = stage.layers_quick(sp, png) if layered else None
    if layered:                                          # the nest's own card the Part 1 hand-over ends on
        stage.handover_card(sp, approved_dir)
    clips = Path(clips_arg).resolve() if clips_arg else out / "clips"
    if clips_arg:                                        # the clips' jobs: this plan's, and beside the final
        jobs_of(sp, clips, out, layered, png)
    if not no_render and not clips_arg:
        res, bad = (render or stage.render)(sp, pub, out, layered=layered, png=png)
        print(json.dumps(res, indent=1))
        if bad:
            print(json.dumps(bad, indent=1))
            return {"rc": 1}
    if not clips_arg:
        n, still_found = stage.check_stills(out)         # G6, G7, R187 on the stage's stills; R243's alone check
        print(f"{n} stills checked: {len(still_found)} finding(s) in {out / 'checks.json'}")
        for f in still_found:
            print("  " + f.get("what", ""))
    else:                                                # the stills were checked with their render; the alone
        still_found = stage.subscribe_alone_check(sp, clips)   # check runs on the clips used
    strays = [f for f in still_found if f.get("check") == "stray"]   # drawn where nothing may be: gate the build
    # the media: the voices, the cues, the logo, the box's ovals (or its still at each corner)
    voices, gains = {}, {}
    for tag, key, until in (("opening", "intro", sp["intro_render"]["carry"]["at_s"] - 0.02), ("recap", "outro", None)):
        g = sp[f"{key}_render"]
        trim = sp["intro_trim_s"] if tag == "opening" else sp.get("outro_trim_s", stage.PAD_S - stage.RECAP_HEAD_S)
        end = until if until else g["voice_at_s"] + g["voice_s"] + stage.RECAP_TAIL_S
        voices[tag], gains[tag] = stage.voice(run_dir, g, trim, end, plan, out, tag)
    logo = logo_media(run_dir, plan)
    sp["logo_s"] = final.video_frames(logo, fps) / fps
    sounds = sounds_for(run_dir, plan)
    sp["sound_files"] = {k: str(v) for k, v in sounds.items()}
    sp["sound_files"].update(stage.file_cues(sp, sounds))   # R396: a steps file's own .wav cues (Fable's M1)
    (out / "stage_plan.json").write_text(json.dumps(sp, indent=1), encoding="utf-8")
    pjob = json.loads((pipd / "pip_job.json").read_text(encoding="utf-8"))
    meet = stage_pictures(sp, clips, still)              # the stage's own picture where the box meets its oval
    if still:
        ovals, stills = None, still_stays(spans_doc, pjob)
        outro_meets(stills, meet, N, sp["pip"]["handover"]["outro_spot"])
        missing = sorted({s["file"] for s in stills if not Path(s["file"]).exists()})
        if missing:
            raise SystemExit(f"the placement's still pictures are missing: {missing}")
    else:
        renders_ok(renders, [g["id"] for g in rplan["segments"]])
        if rplan.get("carry_out"):                       # R297: the box's last stay from the outro's own render
            pip_render.outro_render(run_dir, renders, W, H)
        # R299: the outro's carried last stay cut where the stage's outro centres the same render (no jump)
        set_x = {"outro": sp["outro"]["avatar"]["quick"]["box"]["personX"]} if rplan.get("carry_out") else None
        ovals, stills = pip_render.oval_clips(spans_doc, rplan, renders, renders / "ovals", W, H,
                                              ref_x=pjob["still"]["person_x"], centre_for=set_x), None
    L = layout(sp, N, clips, logo, fps, layers)
    xml, motion = build_xml(sp, out, run, L, clips, logo, voices, gains, sounds, ovals, spans_doc, pjob, fps, W, H,
                            stills, meet["intro"], layers, pub)
    tj, places = titles_job(sp, plan, approved_dir, out, qs, L, run, pub)
    found = run_checks(run_dir, approved_dir, plan, pipd, spans_doc, sp, places, pub, out, N, clips, layers)
    boxes = box_frames(L, spans_doc, ovals, sp, fps, stills, INTRO_STILL_WHAT if meet["intro"] else STILL_WHAT)
    tc = lambda fr: pr.timecode(fr, fps)
    report = {"sequence": seq_name(run), "fps": fps, "frames": L["end"], "length_s": round(L["end"] / fps, 2),
              "layout": L, "timecodes": {"approved_starts": tc(L["nest_at"]), "intro_clip_ends": tc(L["intro_end"]),
                                         "outro_starts": tc(L["outro_at"]), "logo_starts": tc(L["logo_at"]),
                                         "ends": tc(L["end"])},
              "ovals": ovals, "still_png": pjob["pngs"].get(next((s["spot"] for s in spans_doc["spans"]   # the first
                                                                  if s["spot"] != "hidden"), None)),   # stay's (R565:
              # with no oval the first span is voice only, loop build 5d)
              "box_frames": "box_frames.json", "box_shown_s": round(len(boxes) / fps, 1),
              "media": {"logo": str(logo), "voices": {k: str(v) for k, v in voices.items()}, "clips": str(clips)},
              "voice_gains_db": gains, "checks": {k: v for k, v in found.items() if k != "c7_measures"},
              "approved": str(Path(approved_dir).resolve()),     # the scan's ring test reads its captions and plan
              # loop build 5f (Fable's finding 4 on 5d): a test placement's final says so (only then)
              **test_mark(spans_doc)}
    if still:                                            # the scan's picture at each corner, and the stays it shows at
        report.update({"box": "still", "still_pngs": pjob["pngs"], "box_stills": stills})
    (out / "final_report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")
    (out / "box_frames.json").write_text(json.dumps([list(b) for b in boxes]), encoding="utf-8")
    bins = {**BINS, "media": ([{"bin": "Avatar box", "match": r"[\\/]intro_oval_still\.png$"}] if meet["intro"] else [])
            + [   # (the intro's still in its bin when used, Fable w3 F1)
        {"bin": "Avatar box", "match": r"[\\/](pip_oval_[^\\/]+\.png|outro_oval_still\.png|oval_(?:IV-|outro_)[^\\/]+\.mov)$"},
        {"bin": "Call to action (url)", "match": r"[\\/]url\.mov$"},
        {"bin": "Avatar stage", "match": r"[\\/]clips[\\/](intro|outro)_[^\\/]+\.mov$"},
        {"bin": "Avatar stage", "match": r"[\\/]clips[\\/]subscribe_alone\.mov$|[\\/]stage_public[\\/][^\\/]+\.png$"},
        {"bin": "Avatar voice", "match": r"[\\/]voice_(opening|recap)\.wav$"},
        {"bin": "Sounds", "match": r"[\\/]motion-library[\\/]sounds[\\/][^\\/]+\.wav$"}] + BINS["media"]}
    stage_places = [{k: v for k, v in p.items()} for p in places]
    job = {"prproj": str(prproj.resolve()), "xml": str(xml.resolve()), "nest": f"{run} full", "fps": fps,
           "nest_frames": N, "bins": bins, "stage_places": stage_places,
           "sequences": [{"name": seq_name(run), "at_frame": L["nest_at"], "in_frame": 0, "out_frame": N,
                          "v1_clips": 1, "titles": tj, "motion": motion,
                          "markers": markers(sp, L, spans_doc, approved_dir, fps, doc, still)
                          + review_notes(out, fps)}]}
    (out / "final_job.json").write_text(json.dumps(job, indent=1, ensure_ascii=False), encoding="utf-8")
    problems = found["c7"] + found["placement"]["problems"] + strays
    return {"rc": 0, "sp": sp, "layers": layers, "layered": layered, "L": L, "xml": xml, "motion": motion, "tj": tj,
            "places": places, "found": found, "boxes": boxes, "report": report, "job": job, "problems": problems,
            "clips": clips, "voices": voices, "gains": gains, "logo": logo, "sounds": sounds, "ovals": ovals,
            "stills": stills, "meet": meet, "spans_doc": spans_doc, "N": N, "plan": plan, "doc": doc, "pub": pub}


# ------------------------------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run_dir")
    ap.add_argument("steps")
    ap.add_argument("approved_dir")
    ap.add_argument("--pip", required=True, help="the placement's folder in the run (pip_spans.json, pip_job.json; "
                    "avatar_iv_plan.json with --renders)")
    box = ap.add_mutually_exclusive_group(required=True)
    box.add_argument("--renders", help="the HeyGen renders' folder (<id>_*.mp4, III-NN or IV-NN; check.json)")
    box.add_argument("--still", action="store_true", help="R245: the box the placement's still through every stay "
                     "(no renders; the intro and outro as pipeline.edit.still_avatar register made them)")
    ap.add_argument("--out", default="final_r4")
    ap.add_argument("--clips", default=None, help="use the stage clips already rendered in this folder")
    ap.add_argument("--no-render", action="store_true", help="the stage clips are in --out already")
    ap.add_argument("--no-premiere", action="store_true", help="everything but Premiere's build")
    ap.add_argument("--build-only", action="store_true", help="Premiere's build from the folder's final_job.json")
    ap.add_argument("--mix-check", action="store_true", help="only the mix check, on the folder's built project")
    ap.add_argument("--scan", action="store_true", help="only the scan of Premiere's H.264 export")
    ap.add_argument("--frames", action="store_true", help="only the review's frames from Premiere's H.264 export")
    ap.add_argument("--cta-check", action="store_true", help="only R243's measures (the card's face clearance, "
                    "\"Thanks for Watching!\" in Premiere's frames)")
    lay = ap.add_mutually_exclusive_group()
    lay.add_argument("--flat", action="store_true", help="the stage as before the layers: one Remotion render per "
                     "clip on one track (Avatar stage)")
    lay.add_argument("--avatar-render", action="store_true", help="the still avatar rendered with his moves (one clip "
                     "per stage clip on the Avatar track), not its picture with Scale and Center keys")
    a = ap.parse_args(argv)
    run_dir, approved_dir = Path(a.run_dir).resolve(), Path(a.approved_dir).resolve()
    out, pipd = run_dir / a.out, (run_dir / a.pip).resolve()
    renders = None if a.still else (run_dir / a.renders).resolve()
    pub = run_dir / "stage_public"
    pub.mkdir(exist_ok=True)
    plan = json.loads((run_dir / "edit_plan.json").read_text(encoding="utf-8"))
    fps, W, H, run = plan["fps"], plan["width"], plan["height"], plan["run_id"]
    (approved,) = list(approved_dir.glob("*_full.prproj"))
    if a.build_only or a.mix_check or a.scan or a.cta_check or a.frames:
        job = json.loads((out / "final_job.json").read_text(encoding="utf-8"))
        if a.frames:
            print(json.dumps(review_frames(Path(job["prproj"]), out, run), indent=1))
            return 0
        if a.cta_check:
            print(json.dumps(start(), ensure_ascii=False))
            print(json.dumps(cta_check(Path(job["prproj"]), out, run), indent=1, default=str))
            return 0
        if a.scan:
            r = scan(Path(job["prproj"]), out, run, approved_dir=approved_dir)
            print(json.dumps({k: v for k, v in r.items() if k not in ("ring",)}, indent=1)[:4000])
            return 0 if r["ok"] else 1
        if a.build_only:
            return pip.build({k: v for k, v in job.items() if k != "stage_places"}, approved)
        sp = json.loads((out / "stage_plan.json").read_text(encoding="utf-8"))
        rep = json.loads((out / "final_report.json").read_text(encoding="utf-8"))
        spans_doc = json.loads((pipd / "pip_spans.json").read_text(encoding="utf-8"))
        print(json.dumps(start(), ensure_ascii=False))
        r = mix_check(job, sp, rep["layout"], out, spans_doc, fps)
        print(json.dumps(r, indent=1))
        return 0 if r["ok"] else 1
    out.mkdir(parents=True, exist_ok=True)
    prproj = out / f"{run}_final.prproj"
    if prproj.exists():
        raise SystemExit(f"{prproj} exists (David's?); not overwriting it: use a new --out")
    ctx = plan_final(run_dir, a.steps, approved_dir, out, pipd, a.still, renders, a.clips, a.no_render, a.flat,
                     a.avatar_render)
    if ctx["rc"]:
        return ctx["rc"]
    sp, L, job, found, report, problems = (ctx[k] for k in ("sp", "L", "job", "found", "report", "problems"))
    spans_doc = ctx["spans_doc"]
    print(json.dumps({"c7": found["c7"], "placement": found["placement"], "length": report["timecodes"]}, indent=1))
    if a.no_premiere or problems:
        return 1 if problems else 0
    rc = pip.build({k: v for k, v in job.items() if k != "stage_places"}, approved)
    if rc:
        return rc
    print(json.dumps(start(), ensure_ascii=False))
    m = mix_check(job, sp, L, out, spans_doc, fps)
    print(json.dumps(m, indent=1))
    return 0 if m["ok"] else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
