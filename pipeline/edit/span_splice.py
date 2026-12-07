"""R397: two spans of a passed master rendered again and joined to it at exact frames, the frames between them kept
(Section A's rebuild B: 00:00 to the intro join, and the outro from its join through the logo; David, 2026-11-03).

    python -m pipeline.edit.span_splice <job.json> plan      the spans' stage props, captions and sounds (no render)
    python -m pipeline.edit.span_splice <job.json> stills    check stills of the planned spans (no lock)
    python -m pipeline.edit.span_splice <job.json> render    the two spans (stage.mjs, ProRes 4444): take the render lock
    python -m pipeline.edit.span_splice <job.json> build     sound, picture and the joined MP4 (a new folder)
    python -m pipeline.edit.span_splice <job.json> check     the joins, frame by frame; the loudness; the tail; the body

How it works, and why it matches the master (measured on Section A, 2026-11-03):
  * The master's own stage plan (the archived final's stage_plan.json) is the starting point: today's AvatarStage renders
    it the same as the old stage did (face-region difference 1.4 levels, H.264's noise, at offset 0, including the moves).
    Only what the span changes is changed: in the intro the series card's design and the opening's pieces (the stage's
    asides, built by stage.aside_item, so they are the stage's own items); in the outro the grafted render
    (pipeline.edit.graft_outro), the timings after its joint (the call to action, the web address, the end) worked out as
    stage.plan_quick works them out, from the new line's words, and R363's label.
  * The captions are stage.stage_titles_quick's on the new plan (it gives the master's cues exactly on the old one),
    drawn as final_remotion.title_png draws them, the text nudged TEXT_NUDGE_PX (Premiere's rasterizer sits a pixel up
    and left of PIL's; measured on the master's 00:17.5 caption).
  * The picture: each span from the stage (remotion/scripts/stage.mjs), its captions and the web address (url.mov, as
    Premiere places it) laid over in YUV (the master and Remotion's ProRes are both BT.601 limited, untagged), joined
    with the master's frames between the joins and the logo outro (made again with R321's fade, premiere.logo_outro),
    and encoded once (x264, CRF 14). The body's frames are the master's, decoded and encoded again: not bit for bit.
  * The sound: the master's own decoded mix everywhere but the outro after the graft's joint, plus the intro's new cues;
    the outro's new mix from the master XML's own clips and levels (final_remotion.audio_events), the voice made again by
    stage.voice from the grafted upload (it remakes the master's voice file bit for bit from the old one), the cues at
    their new frames, the logo's music with its fade (and final.logo_at's R204 raise). Everything new is moved by the
    master's own offset from the XML's clock (measured: Premiere's AAC priming), the splice sits in the joint's pause,
    where both are silent, and the whole goes through the Remotion final's limiter and AAC (final_remotion.ship).
Layout is checked by eye on the check stills (stills), not by stage.check_c7_quick (Fable L4).
Nothing is written into the run's final folders or the archive; every output goes in the job's "out" folder, except the
logo outro (premiere.logo_outro and final.logo_at write it into the run's graphics/ folder, as for any final).
"""
import argparse
import copy
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from pipeline.config import ROOT, tool
from pipeline.edit import cta as ctas
from pipeline.edit import final_remotion as fr
from pipeline.edit import premiere as pr
from pipeline.edit import stage
from pipeline.edit.avatar import PAD_S, RECAP_HEAD_S, RECAP_TAIL_S
from pipeline.narration import build as narration_build
from pipeline.narration import timing

SR = 48000
CRF = 14                         # the joined MP4 (x264): visually lossless over the master's 5.3 Mbps
GOP = 30                         # a keyframe a second, as the master's export
TEXT_NUDGE_PX = (-1, -1)         # caption text against final_remotion.title_png's anchor, to the master's Premiere titles
SPLICE_XFADE_S = 0.01            # the sound's splice into the new outro mix: a 10 ms crossfade, in silence
LAG_MAX = 4096                   # the master's decoded sound against the XML's clock: at most this many samples off
LAG_MIN_CORR = 0.98              # ... and the same voice there (Section A: 1024 samples, correlation 1.00)
RESIDUAL_MAX_DB = -20.0          # Fable L1: the new outro mix against the master before the joint, at most this
FLOOR_MAX_DBFS = -70.0           # ... and the two levels at the joint: a step is refused when the louder is over
FLOOR_STEP_DB = 6.0              # ... this and they differ by more than this (graft_outro's own limits)
CLICK_NEAR_S = 0.02              # no click (clean.clicks) this near the splice
TRIM_MARGIN_DB = 0.5             # level_trim aims a trial AAC encode this far under R177's -1 dBTP (two encodes of
                                 # Section A's mix read 0.3 dB apart on the same click)
BODY_LAG_WINDOW_S = (300.0, 306.0)   # check(): the body's sound against the master's here: lag 0 ...
BODY_LAG_MIN_CORR = 0.99         # ... at this correlation (the proof that ship()'s AAC keeps the body's sync)
JOIN_TOL_S = 1e-6
CHUNK = stage.CHUNK_FRAMES       # stage.mjs parts, as stage.render splits a long clip
TEMP = Path.home() / "AppData" / "Local" / "Temp"     # Remotion's temp copies on C: (never the archive drive)
LOCK = ROOT / "runs" / "_remotion_render.lock"


# ------------------------------------------------------------------------------------------------- the job
def load(job_path):
    """The job (a JSON file) with its paths resolved against its run folder, and what it reads."""
    jp = Path(job_path).resolve()
    j = json.loads(jp.read_text(encoding="utf-8"))
    run = Path(j["run"]).resolve()
    p = lambda k: (run / j[k]).resolve()
    out = run / j["out"]
    if out.name.startswith("final_r") or out == run:
        raise SystemExit(f"{out}: the job's out must be a new folder, never a final_rN folder")
    ctx = {"job": j, "path": jp, "run": run, "out": out, "pub": out / "public", "fps": float(j.get("fps", 30)),
           "master": p("master"), "sp": json.loads(p("stage_plan").read_text(encoding="utf-8")),
           "final_job": json.loads(p("final_job").read_text(encoding="utf-8")), "xml": p("final_xml"),
           "plan": json.loads(p("edit_plan").read_text(encoding="utf-8")), "approved": p("approved_dir"),
           "doc": json.loads((ROOT / j["steps"]).read_text(encoding="utf-8"))}
    ctx["qs"] = ctx["doc"]["stage"]["quick"]
    return ctx


def frames_of(path):
    """A video's frame count (counted, not the header's)."""
    r = subprocess.run([tool("ffprobe"), "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", str(path)], capture_output=True, text=True,
                       check=True).stdout
    return int(r.strip().split(",")[0])


# ------------------------------------------------------------------------------------------------- the plan
def intro_plan(ctx):
    """The intro's stage props: the master's, with the job's series design and its asides (stage.aside_item each, the
    job's own t0/t1; "out_s" sets an item's way out, "caption_side" [from, to] sends those captions to the side, R332),
    and its cues [[seconds, sound]] (each aside's sound on its t0)."""
    ji = ctx["job"]["intro"]
    intro = copy.deepcopy(ctx["sp"]["intro"])
    if ji.get("series"):
        intro["series"] = {**intro["series"], **ji["series"]}
    items, short = [], []
    for a in ji.get("asides", []):
        t1 = a["t1"]
        if a.get("short_read"):                       # an approved exception to T7's read (R185): the item built at the
            need = stage.aside_min_s(a, stage.OPENING_ART[a["art"]])   # stage's least time, then shown as approved,
            t1 = max(t1, a["t0"] + need)                                 # and said in the report
        it = stage.aside_item(a, a["t0"], t1, ctx["pub"], "intro")
        if t1 != a["t1"]:                             # Fable M2: the exception shortens T7's read, never the motion
            shown, motion = a["t1"] - a["t0"], need - stage.READ_S       # (the piece's motion and its exit)
            if shown < motion - 1e-6:
                raise SystemExit(f"the intro's {a['art']} would show {shown:.2f} s, under its own motion and exit "
                                 f"({motion:.2f} s): short_read may shorten the read only")
            it["t1"] = round(a["t1"], 4)
            short.append({"art": a["art"], "shown_s": round(shown, 2), "stage_least_s": need,
                          "read_s": round(shown - motion, 2), "why": a["short_read"]})
        if a.get("out_s") is not None:
            it["outS"] = a["out_s"]
        if a.get("caption_side"):
            it["caption_side"] = [round(x, 4) for x in a["caption_side"]]
        items.append(it)
    if items:
        intro["asides"] = items
    cues = [[it["t0"], it["sound"]] for it in items if it.get("sound")]
    cues += [list(c) for it in items for c in it.get("sounds") or []]
    return intro, cues, short


def tau_outro(g, trim):
    """Line seconds to the outro stage's (stage.plan_quick's tau2)."""
    return lambda t: g["voice_at_s"] + t - trim


def outro_times(words, g, trim, qs, fps, hk, anim, url):
    """The outro's timings after its words, as stage.plan_quick works them out: {"cta_at", "full_end", "full_at",
    "layer" (the subscribe animation's), "sub_gone", "url_t0", "end"}. words: stage.words_of the line; g: its render
    record (voice_at_s, voice_s); hk: stage.word_hooks(doc, "recap") as a dict; url: the call to action file's url."""
    tau2 = tau_outro(g, trim)
    cta_at = tau2(stage.at_word(words, hk["recap.subscribe"]))
    full_end = math.floor((cta_at - qs["cta_lead_s"]) * fps + 1e-6) / fps
    layer = ctas.subscribe_layer(anim["variant"], anim["text"],
                                 {k: tau2(stage.at_word(words, hk[f"fixed.{k}"])) for k in ("subscribe", "thumbs")})
    gone = layer["t1"] - (stage.SUB_BRAND_GONE_S if layer["variant"] == "brand" else 0.0)
    return {"cta_at": cta_at, "full_end": full_end, "full_at": full_end - qs["cta_move_s"], "layer": layer,
            "sub_gone": gone, "url_t0": tau2(stage.at_word(words, hk["cta.url"])) + url["start_after_word_s"],
            "end": g["voice_at_s"] - trim + g["voice_s"] + RECAP_TAIL_S}


def outro_plan(ctx):
    """The outro's stage props, render record, times and cues from the grafted line (lines.json's outro now, its render
    the run's avatar.json recap): the master's outro with the new avatar and the timings after the joint. The move to
    full frame keeps the master's (job outro.keep_full_at) while it still ends cta_lead_s before the call to action's
    first word and no later than the planned one, so the frames up to the join stay the master's (Section A: the v4
    donor's logged "If" is 0.08 s after its sound, which would put the move 4 frames later). Returns (outro, render
    record, times, cues, report)."""
    jo, sp, fps, qs = ctx["job"]["outro"], ctx["sp"], ctx["fps"], ctx["qs"]
    ex = ROOT / "exercises" / ctx["doc"]["exercise"]
    lines = json.loads((ex / ctx["doc"].get("lines_file", "lines.json")).read_text(encoding="utf-8"))
    av = json.loads((ctx["run"] / "avatar" / "avatar.json").read_text(encoding="utf-8"))
    rec, gra = av["renders_alpha"]["recap"], av["graphics_alpha"]["recap"]
    old_g = sp["outro_render"]
    line = lines[old_g["line_id"]]
    if rec.get("audio_key") != line["key"]:
        raise SystemExit(f"avatar.json's outro ({rec.get('audio_key')}) isn't lines.json's {old_g['line_id']} "
                         f"({line['key']}): graft first")
    gfile = gra["file"] if isinstance(gra, dict) else gra
    g = {**old_g, "audio_key": line["key"], "voice_s": rec["voice_s"], "file": str(Path("graphics") / Path(gfile).name)}
    trim = sp.get("outro_trim_s", PAD_S - RECAP_HEAD_S)
    words = stage.words_of(line)
    meta = json.loads((narration_build.CACHE / f"{line['key']}.json").read_text(encoding="utf-8"))
    cut_at = (meta.get("grafted_from") or {}).get("cut_at_s")      # Fable L2: the graft's own joint is the authority
    if cut_at is None or abs(cut_at - jo["joint_host_s"]) > 1e-3:
        raise SystemExit(f"the job's outro joint_host_s {jo['joint_host_s']} isn't the grafted clip's cut_at_s "
                         f"({cut_at}): graft again or fix the job")
    hk = dict(stage.word_hooks(ctx["doc"], "recap"))
    cta_file = json.loads(stage.CTA.read_text(encoding="utf-8"))
    T = outro_times(words, g, trim, qs, fps, hk, qs["subscribe"], cta_file["url"])
    old = sp["outro"]
    old_full = next(m["at"] for m in old["avatar"]["moves"] if m["to"] == "full")
    full_at = T["full_at"]
    kept = False                                      # the master's move, while it still ends cta_lead_s before the call
    if jo.get("keep_full_at"):                        # to action's first word (and never later than the planned one)
        if not (old_full + qs["cta_move_s"] <= T["cta_at"] - qs["cta_lead_s"] + 1e-6 and old_full <= full_at + 1e-6):
            raise SystemExit(f"keep_full_at: the master's move to full frame ({old_full:.4f} s, ending "      # Fable M1
                             f"{old_full + qs['cta_move_s']:.4f}) can't be kept: the new plan's is {full_at:.4f} and the "
                             f"call to action starts {T['cta_at']:.4f} (lead {qs['cta_lead_s']} s); move the join or "
                             "re-plan the outro")
        full_at, kept = old_full, abs(T["full_at"] - old_full) > 1e-6
    # Fable M3: plan_quick's refusals on the call to action, on the times used
    full_end = full_at + qs["cta_move_s"]
    wl, tau2 = timing.of(line)["words"], tau_outro(g, trim)
    before = max(tau2(w["end"]) for w in wl if tau2(w["start"]) < T["cta_at"] - 1e-6)
    if full_at < before - 1e-3:
        raise SystemExit(f"the outro's timing: the move to full frame ({full_at:.2f} s) starts before the word ahead of "
                         f"the call to action ends ({before:.2f} s)")
    sub_t0, sub_s = T["layer"]["t0"], T["layer"]["t1"] - T["layer"]["t0"]
    url_file = cta_file["url"]
    url_media_s = stage.media_s(url_file["file"])
    if sub_t0 < full_end - 1e-6 or T["end"] - T["url_t0"] > url_media_s - url_file["in_s"] or \
            T["url_t0"] < sub_t0 + sub_s - 1e-6:
        raise SystemExit(f"the call to action's timing: subscribe {sub_t0:.2f} s (full frame by {full_end:.2f}), url "
                         f"{T['url_t0']:.2f} to {T['end']:.2f} s ({url_media_s:.1f} s of footage)")
    end = T["end"]
    small = stage.small(ctx["run"] / g["file"], ctx["pub"] / (Path(g["file"]).stem + ".webm"))
    outro = copy.deepcopy(old)
    outro["durationInFrames"] = round(end * fps)
    outro["avatar"]["src"] = small.name
    outro["avatar"]["moves"] = [dict(m, at=full_at) if m["to"] == "full" else m for m in outro["avatar"]["moves"]]
    outro["backdrop"]["until"] = end + 1
    outro["card"]["t1"] = full_at
    outro["subscribeAnim"] = T["layer"]
    tau2 = tau_outro(g, trim)
    items = []
    for a in jo.get("asides", []):                    # R363: the label, as plan_quick times it
        t0 = max(tau2(stage.at_word(words, {"word": a["word"]})), T["sub_gone"])
        t1 = min(t0 + a.get("dur_s", 4.0), T["url_t0"] - stage.ASIDE_CLEAR_S)
        if t0 < T["full_end"]:
            raise SystemExit(f"the outro's label at {t0:.2f} s comes before he is back at full frame")
        items.append(stage.aside_item(a, t0, t1, ctx["pub"], "outro"))
    if items:
        outro["asides"] = items
    url = {**sp["cta"]["url"], "t0": T["url_t0"], "t1": end}
    sounds_s = {k: round(t - T["layer"]["t0"], 4) for t, k in ctas.subscribe_moments(T["layer"])}
    cues = [[it["t0"], it["sound"]] for it in items if it.get("sound")]
    cues += [[T["layer"]["t0"] + t, k] for k, t in sorted(sounds_s.items(), key=lambda kv: kv[1])]
    times = {**sp["times"], "outro_full": full_at, "outro_cta": T["cta_at"], "outro_subscribe": T["layer"]["t0"],
             "outro_url": T["url_t0"], "outro_end": end, "outro_visit": T["url_t0"] - cta_file["url"]["start_after_word_s"],
             "outro_cta_full": full_at + qs["cta_move_s"], "outro_bell": T["layer"]["bell"],
             "outro_thumb": T["layer"]["thumb"], "outro_subscribe_end": T["layer"]["t1"]}
    report = {"line_key": line["key"], "voice_s": rec["voice_s"], "full_at_planned": round(T["full_at"], 4),
              "full_at_used": round(full_at, 4), "full_at_kept_master": kept, "cta_at": round(T["cta_at"], 4),
              "subscribe": T["layer"], "url": [round(T["url_t0"], 4), round(end, 4)],
              "label": [[it["t0"], it["t1"]] for it in items], "end": round(end, 4)}
    return outro, {"g": g, "trim": trim, "url": url}, times, cues, report


def timed(clip, kind):
    """The moments of a stage clip's props that change the picture, {name: seconds}: the avatar's moves (start, end),
    the card (in, its exit's start, out), the series card, each aside (in, out), the subscribe animation (in, out)."""
    out = {}
    for i, m in enumerate(clip["avatar"].get("moves") or []):
        out[f"move{i}.{m['to']}.at"], out[f"move{i}.{m['to']}.end"] = m["at"], m["at"] + m["dur"]
    if clip["avatar"].get("exit"):
        e = clip["avatar"]["exit"]
        out["exit.at"], out["exit.end"] = e["at"], e["at"] + e["dur"]
    c = clip.get("card")
    if c:
        out.update({"card.t0": c["t0"], "card.out_from": c["t1"] - c["outS"], "card.t1": c["t1"]})
    if clip.get("chapter"):
        out["chapter.t0"] = clip["chapter"]["t0"]
    if clip.get("series"):
        out["series.t0"], out["series.t1"] = clip["series"]["t0"], clip["series"]["t1"]
    for i, a in enumerate(clip.get("asides") or []):
        out[f"aside{i}.{a.get('art') or a.get('icon')}.t0"] = a["t0"]
        out[f"aside{i}.{a.get('art') or a.get('icon')}.t1"] = a["t1"]
    if clip.get("subscribeAnim"):
        out["subscribe.t0"], out["subscribe.t1"] = clip["subscribeAnim"]["t0"], clip["subscribeAnim"]["t1"]
    return out


def join_state(old, new, t_join, master_side):
    """Fable M1: at a join the frames on master_side ("after" for the intro, "before" for the outro) are the master's,
    so every moment of either plan on that side of t_join (or at it) must be the same moment in both, and anything only
    the new plan has must lie wholly on the new side. old, new: timed() of the master's clip and the new one. Returns
    the findings, [] when the join is clean."""
    on_master = (lambda t: t >= t_join - JOIN_TOL_S) if master_side == "after" else (lambda t: t <= t_join + JOIN_TOL_S)
    bad = []
    for k in sorted(set(old) | set(new)):
        a, b = old.get(k), new.get(k)
        if a is not None and b is not None:
            if (on_master(a) or on_master(b)) and abs(a - b) > JOIN_TOL_S:
                bad.append(f"{k}: master {a:.4f} s, new {b:.4f} s, on the master's side of the join ({t_join:.4f} s)")
        elif b is not None:                           # the new plan's own piece: wholly on the new side
            if on_master(b):
                bad.append(f"{k}: only the new plan has it, at {b:.4f} s, on the master's side of the join "
                           f"({t_join:.4f} s)")
        elif on_master(a):                            # the master's own, on its side: the new plan must keep it
            bad.append(f"{k}: only the master has it, at {a:.4f} s, on its side of the join: the new plan dropped it")
    return bad


def plan(ctx):
    """The new stage plan (the master's, with both spans' changes) in out/span_plan.json, with the captions of each
    span (stage.stage_titles_quick) and the report. Returns the plan."""
    out, fps, sp = ctx["out"], ctx["fps"], ctx["sp"]
    ctx["pub"].mkdir(parents=True, exist_ok=True)
    intro, icues, short = intro_plan(ctx)
    outro, orec, times, ocues, orep = outro_plan(ctx)
    new = {**copy.deepcopy(sp), "intro": intro, "intro_tails": {"quick": intro}, "outro": outro,
           "outro_tails": {"quick": outro}, "outro_render": orec["g"], "outro_trim_s": orec["trim"], "times": times,
           "cta": {**sp["cta"], "url": orec["url"]}}
    places = {pl["kind"]: {k: v for k, v in pl.items() if k != "titles"} for pl in ctx["final_job"]["stage_places"]}
    o_at = places["outro"]["stage_at"]
    total = o_at + outro["durationInFrames"]
    places["outro"]["frames"] = total
    caps = {}
    for kind in ("intro", "outro"):
        tj = stage.stage_titles_quick(places[kind], new, ctx["plan"], ctx["approved"], out / "captions", ctx["qs"])
        caps[kind] = tj
    J_i, J_o = ctx["job"]["intro"]["join_frame"], ctx["job"]["outro"]["join_frame"]
    states = {"intro": join_state(timed(sp["intro"], "intro"), timed(intro, "intro"), J_i / fps, "after"),
              "outro": join_state(timed(sp["outro"], "outro"), timed(outro, "outro"), (J_o - o_at) / fps, "before")}
    if states["intro"] or states["outro"]:
        raise SystemExit("the new plan differs from the master's on the master's side of a join:\n  "
                         + "\n  ".join(f"{k}: {x}" for k, v in states.items() for x in v))
    keep_i = [c for c in caps["intro"]["cues"] if c["start_frame"] < J_i]
    keep_o = [c for c in caps["outro"]["cues"] if c["end_frame"] > J_o]
    for c in keep_i:
        if c["end_frame"] > J_i:
            raise SystemExit(f"the intro caption {c['text']!r} runs over the join (frame {J_i})")
    for c in keep_o:
        if c["start_frame"] < J_o:
            raise SystemExit(f"the outro caption {c['text']!r} runs over the join (frame {J_o})")
    doc = {"span_plan": new, "places": places, "join": {"intro": J_i, "outro": J_o}, "outro_stage_at": o_at,
           "outro_frames": outro["durationInFrames"], "logo_frames": round(sp["logo_s"] * fps), "total_frames":
           total + round(sp["logo_s"] * fps), "captions": {"intro": keep_i, "outro": keep_o,
                                                           "size_px": caps["intro"]["size_px"]},
           "cues": {"intro": icues, "outro": ocues}, "outro_report": orep, "short_reads": short,
           "join_state": {"intro": "clean", "outro": "clean"}, "fps": fps}
    (out / "span_plan.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    return doc


def load_plan(ctx):
    return json.loads((ctx["out"] / "span_plan.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------- the render
def span_ranges(doc):
    """The stage frames each span renders: intro 0..J_i - 1; outro from the join (on its own clip) to its end."""
    o_at = doc["outro_stage_at"]
    return {"intro": (0, doc["join"]["intro"] - 1), "outro": (doc["join"]["outro"] - o_at, doc["outro_frames"] - 1)}


def run_stage(jobs, pub, tag, out):
    """remotion/scripts/stage.mjs on jobs (each clip in parts of CHUNK frames, joined after without re-encoding).
    Returns the results; raises on any failure."""
    split, parts = [], {}
    for j in jobs:
        c = j.get("clip")
        if not c or c["b"] - c["a"] + 1 <= CHUNK:
            split.append(j)
            continue
        d = Path(c["out"]).parent / "_parts"
        parts[j["key"]] = []
        for i, a in enumerate(range(c["a"], c["b"] + 1, CHUNK)):
            p = {"key": f"{j['key']}#{i}", "props": j["props"], "stills": j.get("stills", []) if i == 0 else [],
                 "clip": {"a": a, "b": min(c["b"], a + CHUNK - 1), "out": str(d / f"{j['key']}_{i:02d}.mov")}}
            parts[j["key"]].append(p)
            split.append(p)
    jp = out / f"stage_jobs_{tag}.json"
    jp.write_text(json.dumps({"jobs": split}, indent=1), encoding="utf-8")
    env = {**os.environ, "TEMP": str(TEMP), "TMP": str(TEMP)}
    r = subprocess.run(["node", "scripts/stage.mjs", str(jp), str(pub)], cwd=ROOT / "remotion", capture_output=True,
                       text=True, encoding="utf-8", errors="replace", env=env)
    res = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
    bad = [x for x in res if not x.get("ok")] + ([{"node": r.stderr[-2000:]}] if r.returncode else [])
    if bad or len(res) != len(split):
        raise SystemExit(f"stage.mjs: {bad or 'missing results'}")
    for key, ps in parts.items():
        lst = Path(ps[0]["clip"]["out"]).parent / f"{key}.txt"
        lst.write_text("".join(f"file '{Path(p['clip']['out']).as_posix()}'\n" for p in ps), encoding="utf-8")
        dst = next(j for j in jobs if j["key"] == key)["clip"]["out"]
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                        str(dst)], check=True)
        want = ps[-1]["clip"]["b"] - ps[0]["clip"]["a"] + 1
        if frames_of(dst) != want:
            raise SystemExit(f"{dst}: {frames_of(dst)} frames joined, {want} wanted")
        for p in ps:
            Path(p["clip"]["out"]).unlink(missing_ok=True)
        lst.unlink(missing_ok=True)
    return res


def check_stills(doc):
    """Final frames worth a look in each span: (kind, final frame)."""
    J_i, J_o, o_at = doc["join"]["intro"], doc["join"]["outro"], doc["outro_stage_at"]
    intro = doc["span_plan"]["intro"]
    fps = doc.get("fps", 30.0)
    picks = {0, round(0.5 * fps), round(fps), J_i - 1}
    for a in intro.get("asides", []):
        picks |= {round(a["t0"] * fps) + 6, round((a["t0"] + a["t1"]) / 2 * fps), round(a["t1"] * fps) - 3}
    outro = doc["span_plan"]["outro"]
    o = {J_o, J_o + 1}
    L = outro["subscribeAnim"]
    o |= {o_at + round(t * fps) for t in (L["t0"] + 1.0, L["bell"], L["t1"] - 0.1)}
    for a in outro.get("asides", []):
        o |= {o_at + round(a["t0"] * fps) + 9, o_at + round(a["t1"] * fps) - 2}
    o.add(o_at + doc["outro_frames"] - 1)
    return [("intro", f) for f in sorted(p for p in picks if 0 <= p < J_i)] + \
        [("outro", f) for f in sorted(p for p in o if J_o <= p < o_at + doc["outro_frames"])]


def stills(ctx, doc):
    """Check stills of both spans (stage frames), to out/stills (no lock needed)."""
    d = ctx["out"] / "stills"
    o_at, jobs = doc["outro_stage_at"], []
    for kind in ("intro", "outro"):
        fs = [f for k, f in check_stills(doc) if k == kind]
        off = 0 if kind == "intro" else o_at
        jobs.append({"key": f"{kind}_stills", "props": doc["span_plan"][kind], "clip": None,
                     "stills": [{"frame": f - off, "out": str(d / f"{kind}_{f:05d}.png")} for f in fs]})
    run_stage(jobs, ctx["pub"], "stills", ctx["out"])
    return d


def render(ctx, doc):
    """Both spans as ProRes 4444 (out/clips/intro_span.mov, outro_span.mov). The caller holds the render lock."""
    tag = ctx["job"].get("lock_owner", "sectiona")
    if not LOCK.exists() or tag not in (LOCK / "owner.txt").read_text(encoding="utf-8", errors="replace"):
        raise SystemExit(f"take the render lock first ({LOCK}, its owner.txt naming {tag!r})")
    rng = span_ranges(doc)
    jobs = [{"key": f"{k}_span", "props": doc["span_plan"][k], "stills": [],
             "clip": {"a": a, "b": b, "out": str(ctx["out"] / "clips" / f"{k}_span.mov")}} for k, (a, b) in rng.items()]
    t0 = time.time()
    run_stage(jobs, ctx["pub"], "render", ctx["out"])
    return {"seconds": round(time.time() - t0), "frames": {k: b - a + 1 for k, (a, b) in rng.items()}}


# ------------------------------------------------------------------------------------------------- the sound
def decode(path, a_s=None, b_s=None):
    """A file's sound as float32 [samples, 2] at SR (seconds a_s to b_s)."""
    cmd = [tool("ffmpeg"), "-v", "error"]
    if a_s is not None:
        cmd += ["-ss", f"{a_s:.6f}"]
    cmd += ["-i", str(path)]
    if b_s is not None:
        cmd += ["-t", f"{b_s - (a_s or 0):.6f}"]
    cmd += ["-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def windowed(events, f0):
    """Events (final_remotion.audio_events') from final frame f0 on, moved so f0 is their frame 0."""
    out = []
    for e in events:
        a, b = e["at"], e["at"] + e["n"]
        if b <= f0:
            continue
        cut = max(0, f0 - a)
        out.append({**e, "at": a + cut - f0, "in": e["in"] + cut, "n": e["n"] - cut})
    return out


def cue_events(cues, at_frame, like, files, fps):
    """Stage cues [[seconds, sound]] on a clip placed at final frame at_frame, as the master's XML places its sounds:
    on the nearest frame, the whole file, at the master's level and pan for that sound (like: {sound: an event})."""
    out = []
    for t, k in cues:
        if k not in like:
            raise SystemExit(f"the cue {k!r} at {t:.2f} s: the master's XML never plays that sound, so its level is unknown")
        e0 = like[k]
        n = pr.probe_frames(files[k], fps, whole=True)
        out.append({**e0, "file": str(files[k]), "at": at_frame + round(t * fps), "in": 0, "n": n, "name": k})
    return out


def splice(a, b, at, xfade):
    """a up to sample at, b after it, crossfaded linearly over xfade samples centred on at (both [n, 2], same length)."""
    out = a.copy()
    h = xfade // 2
    w = np.linspace(0.0, 1.0, 2 * h, endpoint=False)[:, None]
    out[at - h:at + h] = a[at - h:at + h] * (1 - w) + b[at - h:at + h] * w
    out[at + h:] = b[at + h:]
    return out


def lag_of(ref, y, max_lag=LAG_MAX):
    """The samples y must move later to line up with ref (cross-correlation over +-max_lag, by FFT): (lag, the
    correlation there, 0..1)."""
    ref, y = ref.astype(np.float64), y.astype(np.float64)
    n = len(ref) + len(y)
    c = np.fft.irfft(np.fft.rfft(ref, n) * np.conj(np.fft.rfft(y, n)), n)
    c = np.concatenate([c[-max_lag:], c[:max_lag + 1]])       # lags -max_lag .. +max_lag
    k = int(np.argmax(c))
    return k - max_lag, float(c[k] / (np.sqrt(np.sum(ref ** 2) * np.sum(y ** 2)) + 1e-12))


def shifted(y, lag):
    """y moved lag samples later (earlier when negative), zeros let in."""
    out = np.zeros_like(y)
    if lag >= 0:
        out[lag:] = y[:len(y) - lag]
    else:
        out[:lag] = y[-lag:]
    return out


def sound(ctx, doc, logo):
    """The joined video's sound (out/mix.wav, float, SR): the master's decoded mix with the intro's new cues added
    (frames 0 to the intro join), and from the outro joint's sample the new outro mix. The master's decoded sound sits
    a fixed number of samples off the XML's clock (Section A: 1024 late, the AAC encoder's priming with no edit list),
    measured on the voice before the joint (lag_of) and applied to everything new, so the passed body keeps its own
    sync and the splice lines up. Returns (path, report)."""
    out, fps = ctx["out"], ctx["fps"]
    x = fr.Xml(ctx["xml"])
    seq = x.seq(ctx["final_job"]["sequences"][0]["name"])
    ev = [e for e in fr.audio_events(x, seq, 0, 0, frames_of(ctx["master"]), 0)]
    like = {}
    for e in ev:
        like.setdefault(e["name"].split(" ")[0], e)
    files = {k: Path(v) for k, v in ctx["sp"]["sound_files"].items()}
    J_i0 = doc["join"]["intro"]
    keep = set(ctx["job"]["intro"].get("master_sounds_kept", ["whoosh"]))       # Fable L3
    old_i = [e for e in ev if e["at"] < J_i0 and Path(e["file"]).name != "voice_opening.wav" and e["name"] not in keep]
    if old_i:
        raise SystemExit(f"the master's intro has sounds before the join besides its voice and {sorted(keep)}: "
                         f"{[(e['name'], e['at']) for e in old_i]}; its mix can't be kept, rebuild it from the XML")
    master = decode(ctx["master"])
    total = doc["total_frames"]
    n_total = round(total / fps * SR)
    J_i = doc["join"]["intro"]
    rms = lambda y: float(np.sqrt(np.mean(y.astype(np.float64) ** 2)) + 1e-12)
    # the outro: the master XML's clips and levels, the new voice, cues and logo
    o_at, g, trim = doc["outro_stage_at"], doc["span_plan"]["outro_render"], doc["span_plan"]["outro_trim_s"]
    end = doc["span_plan"]["times"]["outro_end"]
    vfile, vlevel = stage.voice(ctx["run"], g, trim, trim + end, ctx["plan"], out, "recap")
    v0 = next(e for e in ev if Path(e["file"]).name == "voice_recap.wav")
    voice = {**v0, "file": str(vfile), "n": doc["outro_frames"]}
    ocues = cue_events(doc["cues"]["outro"], o_at, like, files, fps)
    L0 = [e for e in ev if "logo" in e["name"]]
    lat = o_at + doc["outro_frames"]
    logo_ev = [{**e, "file": str(logo), "at": lat, "n": doc["logo_frames"]} for e in L0]
    f0 = doc["join"]["outro"] - 8 * round(fps)        # eight seconds before the picture's join (the lag's window)
    oev = windowed([voice] + ocues + logo_ev, f0)
    fr.mix(oev, total - f0, fps, out / "outro_mix.wav")
    om = decode(out / "outro_mix.wav")
    base = round(f0 / fps * SR)
    newer = np.zeros((n_total, 2), np.float32)
    newer[base:base + len(om)] = om[:n_total - base]
    joint = doc["outro_joint_s"]
    s_j = round((o_at / fps + g["voice_at_s"] - trim + joint) * SR)
    w0, w1 = s_j - round(6.0 * SR), s_j - round(0.1 * SR)
    if w0 - LAG_MAX <= base:
        raise SystemExit("the outro mix starts too late to measure its lag against the master")
    lag, corr = lag_of(master[w0:w1, 0], newer[w0:w1, 0])
    if abs(lag) >= LAG_MAX or corr < LAG_MIN_CORR:
        raise SystemExit(f"the new outro mix doesn't line up with the master's before the joint (lag {lag}, "
                         f"correlation {corr:.3f}): not the same voice and level")
    newer = shifted(newer, lag)
    d = master[w0:w1] - newer[w0:w1]
    resid = 20 * math.log10(rms(d) / rms(master[w0:w1]))
    if resid > RESIDUAL_MAX_DB:                       # Fable L1
        raise SystemExit(f"the new outro mix differs from the master's before the joint by {resid:.1f} dB (limit "
                         f"{RESIDUAL_MAX_DB}): another voice, level or cue")
    rep = {"lag_samples": lag, "lag_correlation": round(corr, 4),
           "before_joint_residual_db": round(20 * math.log10(rms(d) / rms(master[w0:w1])), 1),
           "outro_voice_level_db": round(20 * math.log10(v0["gain"]), 2), "stage_voice_level_db": vlevel,
           "outro_cues": [[e["name"], e["at"]] for e in ocues], "logo_at": lat}
    # the intro: the master's own mix, its new cues added on the master's clock
    icues = cue_events(doc["cues"]["intro"], 0, like, files, fps)
    rep["intro_cues"] = [[e["name"], e["at"]] for e in icues]
    n_i = round(J_i / fps * SR)
    intro = master[:n_i].copy()
    if icues:
        fr.mix(icues, J_i, fps, out / "intro_cues.wav")
        add = shifted(decode(out / "intro_cues.wav")[:n_i], lag)
        intro[:len(add)] += add
    # the splice: in the joint's pause (graft's joint_host_s on the line, on the outro stage's clock, plus the lag)
    s_j += lag
    whole = np.zeros((n_total, 2), np.float32)
    whole[:n_i] = intro
    keep = min(len(master), s_j + 2 * SR)
    whole[n_i:keep] = master[n_i:keep]
    whole = splice(whole, newer, s_j, round(SPLICE_XFADE_S * SR))
    lvl = lambda y: round(20 * math.log10(float(np.sqrt(np.mean(y[s_j - 480:s_j + 480].astype(np.float64) ** 2)))
                                          + 1e-9), 1)
    lv = [lvl(master), lvl(newer)]
    if max(lv) > FLOOR_MAX_DBFS and abs(lv[0] - lv[1]) > FLOOR_STEP_DB:      # Fable L1: a step in the floor
        raise SystemExit(f"the levels either side of the splice differ by {abs(lv[0] - lv[1]):.1f} dB ({lv}): heard")
    from pipeline.narration import clean
    near = [c for c in clean.clicks(whole[s_j - SR:s_j + SR].mean(axis=1), SR) if abs(c[0] - 1.0) <= CLICK_NEAR_S]
    if near:
        raise SystemExit(f"a click at the splice ({s_j / SR:.3f} s): {near}")
    rep.update(joint_sample=s_j, joint_s=round(s_j / SR, 4), levels_at_joint_dbfs=lv, clicks_near_splice=near)
    import soundfile                                       # (a float WAV, as final_remotion.mix writes)
    dst = out / "mix.wav"
    soundfile.write(str(dst), whole, SR, subtype="FLOAT")
    return dst, rep


# ------------------------------------------------------------------------------------------------- the picture
def caption_pngs(ctx, doc):
    """Each span's captions as pictures (final_remotion.title_png, the text nudged): [(kind, cue, png)]."""
    box_hex = ctx["plan"]["settings"]["captions"].get("titles", {}).get("box_color") or "#5E5E5E"
    out = []
    for kind in ("intro", "outro"):
        for i, c in enumerate(doc["captions"][kind]):
            cn = dict(c, anchor=[c["anchor"][0] + TEXT_NUDGE_PX[0], c["anchor"][1] + TEXT_NUDGE_PX[1]])
            png = fr.title_png(cn, doc["captions"]["size_px"], box_hex, ctx["out"] / "captions" / "png" /
                               f"{kind}_{i:02d}.png")
            out.append((kind, c, png))
    return out


def url_layer(doc, fps):
    """url.mov as Premiere places it on the outro: (file, first frame on the outro span, frames, scale, centre, fade)."""
    u = doc["span_plan"]["cta"]["url"]
    o_at, J_o = doc["outro_stage_at"], doc["join"]["outro"]
    a = o_at + round(u["t0"] * fps)
    b = o_at + round(u["t1"] * fps)
    return {"file": u["file"], "from": a - J_o, "n": b - a, "in_s": u["in_s"], "scale": u["motion"]["scale"] / 100,
            "centre": (u["motion"]["position"][0] * 1920, u["motion"]["position"][1] * 1080),
            "fade_s": u["fade_out_s"]}


def picture_graph(doc, pngs, url, fps):
    """ffmpeg's filter graph for the joined picture: inputs 0 master, 1 intro span, 2 outro span, 3 logo, 4 url.mov,
    5.. the caption pictures (in pngs' order). Returns the graph text."""
    J_i, J_o = doc["join"]["intro"], doc["join"]["outro"]
    L = []
    L.append("[1:v]setpts=PTS-STARTPTS,setsar=1,format=yuv444p[i0]")
    k = 0
    cur = "i0"
    for idx, (kind, c, _) in enumerate(pngs):
        if kind != "intro":
            continue
        nxt = f"i{idx + 1}"
        L.append(f"[{cur}][{5 + idx}:v]overlay=x={c['box'][0]}:y={c['box'][1]}:format=yuv444:shortest=1:"
                 f"enable='between(n,{c['start_frame']},{c['end_frame'] - 1})'[{nxt}]")
        cur, k = nxt, k + 1
    L.append(f"[{cur}]format=yuv420p[iv]")
    L.append(f"[0:v]trim=start_frame={J_i}:end_frame={J_o},setpts=PTS-STARTPTS,setsar=1[bv]")
    L.append("[2:v]setpts=PTS-STARTPTS,setsar=1,format=yuv444p[o0]")
    st, dur = url["from"] / fps, url["n"] / fps
    L.append(f"[4:v]trim=start={url['in_s']}:duration={dur:.4f},setpts=PTS-STARTPTS,"
             f"scale=iw*{url['scale']}:ih*{url['scale']}:flags=bicubic,format=yuva444p,"
             f"fade=t=out:st={dur - url['fade_s']:.4f}:d={url['fade_s']}:alpha=1,setpts=PTS+{st:.4f}/TB[u]")
    L.append(f"[o0][u]overlay=x={url['centre'][0]:.2f}-w/2:y={url['centre'][1]:.2f}-h/2:format=yuv444:"
             f"eof_action=pass[o1]")
    cur = "o1"
    for idx, (kind, c, _) in enumerate(pngs):
        if kind != "outro":
            continue
        a, b = c["start_frame"] - J_o, c["end_frame"] - J_o - 1
        nxt = f"o{idx + 2}"
        L.append(f"[{cur}][{5 + idx}:v]overlay=x={c['box'][0]}:y={c['box'][1]}:format=yuv444:shortest=1:"
                 f"enable='between(n,{a},{b})'[{nxt}]")
        cur = nxt
    L.append(f"[{cur}]format=yuv420p[ov]")
    L.append("[3:v]setpts=PTS-STARTPTS,setsar=1,format=yuv420p[lv]")
    L.append("[iv][bv][ov][lv]concat=n=4:v=1:a=0[v]")
    return ";\n".join(L)


def logo_clip(ctx):
    """The logo outro as the final makes it today (pipeline.edit.ppro.final): premiere.logo_outro with R321's fade inside
    the clip, raised by final.logo_at to where the narration plays in Premiere (R204). Returns (path, its report)."""
    from pipeline.edit.ppro import final
    plan = ctx["plan"]
    lg = plan["settings"].get("logo_outro") or json.loads(
        (ROOT / "exercises" / final.LOGO_FROM / "edit_settings.json").read_text(encoding="utf-8"))["logo_outro"]
    src = pr.logo_outro(ctx["run"], {**plan, "settings": {**plan["settings"], "logo_outro": lg}}, ctx["fps"], 1920, 1080)
    target = plan["loudness"]["voice_lufs_after"] + final.PREMIERE_MONO_DB
    return final.logo_at(src, target, plan["settings"]["loudness"])


def level_trim(wav, out):
    """The whole sound turned down by one gain when a trial AAC encode of it reads a true peak over R177's limit
    (final.MIX_MAX_PEAK_DBTP) less TRIM_MARGIN_DB. Section A: the master's body already peaks at -1.0 dBTP, and ffmpeg's
    AAC overshoots one of its clicks (09:25.7) by 2 dB; final_remotion.ship's limiter would then have to squeeze 0.5 s
    of the voice at 05:34 (it refuses). One uniform gain keeps the sound's shape, so the joins stay as measured, and
    YouTube plays it at the same level (both are louder than its -14 LUFS reference). Returns (the WAV to ship, report)."""
    from pipeline.edit.ppro import final
    trial = out / "_trial_aac.m4a"
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(wav), "-c:a", "aac", "-b:a", f"{fr.AAC_KBPS}k",
                    "-ar", str(SR), str(trial)], check=True)
    tp = fr.loudness(trial)["true_peak_dbtp"]
    trial.unlink(missing_ok=True)
    want = final.MIX_MAX_PEAK_DBTP - TRIM_MARGIN_DB
    if tp <= want:
        return wav, {"trial_aac_true_peak_dbtp": tp, "trim_db": 0.0}
    g = round(want - tp, 2)
    import soundfile
    x, sr = soundfile.read(str(wav), dtype="float32")
    dst = out / "mix_trimmed.wav"
    soundfile.write(str(dst), (x * 10 ** (g / 20)).astype(np.float32), sr, subtype="FLOAT")
    return dst, {"trial_aac_true_peak_dbtp": tp, "trim_db": g}


def build(ctx, doc):
    """The joined MP4 in out/ (<name>.mp4): picture and sound (level_trim, then the final's limiter and AAC). Returns
    its path and a report."""
    out, fps = ctx["out"], ctx["fps"]
    clips = {k: out / "clips" / f"{k}_span.mov" for k in ("intro", "outro")}
    rng = span_ranges(doc)
    for k, p in clips.items():
        want = rng[k][1] - rng[k][0] + 1
        if not p.exists() or frames_of(p) != want:
            raise SystemExit(f"{p}: missing or not {want} frames: render first")
    logo, logo_rep = logo_clip(ctx)
    if frames_of(logo) != doc["logo_frames"]:
        raise SystemExit(f"{logo}: not {doc['logo_frames']} frames")
    wav, srep = sound(ctx, doc, logo)
    pngs = caption_pngs(ctx, doc)
    url = url_layer(doc, fps)
    graph = picture_graph(doc, pngs, url, fps)
    gp = out / "picture.graph.txt"
    gp.write_text(graph, encoding="utf-8")
    mp4 = out / ctx["job"]["mp4"]
    video = out / "video.mp4"
    cmd = [tool("ffmpeg"), "-v", "error", "-y", "-i", str(ctx["master"]), "-i", str(clips["intro"]), "-i",
           str(clips["outro"]), "-i", str(logo), "-i", url["file"]]
    for _, _, png in pngs:
        cmd += ["-loop", "1", "-framerate", str(int(fps)), "-i", str(png)]
    cmd += ["-/filter_complex", str(gp), "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "medium", "-crf",
            str(CRF), "-profile:v", "high", "-pix_fmt", "yuv420p", "-g", str(GOP), "-r", str(int(fps)),
            "-movflags", "+faststart", str(video)]
    fr.lock_wait("the joined MP4's encode")
    t0 = time.time()
    subprocess.run(cmd, check=True)
    shipped, trim = level_trim(wav, out)
    lim = fr.ship(video, shipped, mp4, out / "limiter.json")     # the final's own limiter and AAC (R177)
    n = frames_of(mp4)
    rep = {"mp4": str(mp4), "frames": n, "frames_wanted": doc["total_frames"], "encode_s": round(time.time() - t0),
           "logo": str(logo), "logo_sound": logo_rep, "sound": srep, "level_trim": trim, "url": url,
           "limiter": {k: lim[k] for k in ("ceiling_dbtp", "max_cut_db", "touched_ms", "mp4_true_peak_dbtp")},
           "limiter_verdict": fr.limiter_verdict(out, shipped, mp4)}
    if n != doc["total_frames"]:
        raise SystemExit(f"{mp4}: {n} frames, {doc['total_frames']} wanted")
    (out / "build.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
    return mp4, rep


# ------------------------------------------------------------------------------------------------- the checks
def grab(path, frames):
    """Exact frames (by number, select=n; -ss lands a frame late on Premiere's export) as RGB arrays {frame: array}."""
    sel = "+".join(f"eq(n\\,{f})" for f in sorted(frames))
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(path), "-vf", f"select='{sel}'", "-fps_mode",
                          "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True,
                         check=True).stdout
    a = np.frombuffer(raw, np.uint8).reshape(-1, 1080, 1920, 3)
    if len(a) != len(frames):
        raise SystemExit(f"{path}: {len(a)} frames read, {len(frames)} asked")
    return dict(zip(sorted(frames), a))


def diff(a, b, mask=None):
    """Mean and 99th percentile absolute difference (levels, 0..255) of two RGB frames, inside mask when given."""
    d = np.abs(a.astype(np.int16) - b.astype(np.int16)).mean(axis=2)
    v = d[mask] if mask is not None else d.ravel()
    return round(float(v.mean()), 2), round(float(np.percentile(v, 99)), 1)


def step(frames, k):
    """The picture's change from frame k - 1 to k (mean abs, levels): a join shows as a step."""
    return round(float(np.abs(frames[k].astype(np.int16) - frames[k - 1].astype(np.int16)).mean()), 2)


def check(ctx, doc, mp4):
    """The joins frame by frame (the new MP4 against the master on the frames each side of each join, and the step
    across each join against the master's own), the body's frames against the master's, the caption's look at the
    intro join, the label before "A", the loudness each side of each join, and the tail (R321). Returns a report."""
    fps, J_i, J_o = ctx["fps"], doc["join"]["intro"], doc["join"]["outro"]
    o_at = doc["outro_stage_at"]
    rep = {"mp4": str(mp4)}
    fi, fo = list(range(J_i - 3, J_i + 3)), list(range(J_o - 3, J_o + 3))
    body = [J_i + round((J_o - 1 - J_i) * i / 11) for i in range(12)]
    last = max(doc["captions"]["intro"], key=lambda c: c["end_frame"])
    lf = last["end_frame"] - 1
    lab = next((it for it in doc["span_plan"]["intro"].get("asides", []) if it.get("art") == "avatar_label"), None)
    side_to = (lab.get("caption_side") or [None, None])[1] if lab else None
    lw = math.floor(side_to * fps) if side_to else None
    want = sorted(set(fi + fo + body + [lf] + ([lw] if lw is not None else [])))
    new, old = grab(mp4, want), grab(ctx["master"], want)     # one decode of each file
    # the intro join: master frames from J_i on; the step from J_i - 1 to J_i as the master's own
    rep["intro_join"] = {"frame": J_i, "time": f"{J_i / fps:.3f}",
                         "after_vs_master": {f: diff(new[f], old[f]) for f in fi if f >= J_i},
                         "before_vs_master": {f: diff(new[f], old[f]) for f in fi if f < J_i},
                         "step_new": step(new, J_i), "step_master": step(old, J_i)}
    # the outro join: master frames before J_o, the new outro from it
    rep["outro_join"] = {"frame": J_o, "time": f"{J_o / fps:.3f}",
                         "before_vs_master": {f: diff(new[f], old[f]) for f in fo if f < J_o},
                         "after_vs_master": {f: diff(new[f], old[f]) for f in fo if f >= J_o},
                         "step_new": step(new, J_o), "step_master": step(old, J_o)}
    # the body: frames spread over it, the same in both
    ps = []
    for f in body:
        mse = float(np.mean((new[f].astype(np.float64) - old[f].astype(np.float64)) ** 2))
        ps.append(round(10 * math.log10(255 ** 2 / max(mse, 1e-9)), 1))
    rep["body_psnr_db"] = dict(zip(body, ps))
    # the caption's look at the intro join: the last intro caption against the master's on its last frame
    x, y, w, h = last["box"]
    m = np.zeros((1080, 1920), bool)
    m[y:y + h, x:x + w] = True
    rep["caption_look"] = {"frame": lf, "text": last["text"], "box": last["box"], "vs_master": diff(new[lf], old[lf], m)}
    # the label: gone by the word after it (the next sentence's first word), on the frame that word starts
    if lab:
        rep["label"] = {"t0": lab["t0"], "t1": lab["t1"], "next_word_s": side_to,
                        "ends_before_next_word": side_to is None or lab["t1"] <= side_to}
        if lw is not None:
            m = np.zeros((1080, 1920), bool)
            m[round(lab["cy"] - lab["h"] / 2):round(lab["cy"] + lab["h"] / 2),
              round(lab["cx"] - lab["w"] / 2):round(lab["cx"] + lab["w"] / 2)] = True
            rep["label"]["frame_at_next_word_vs_master"] = {"frame": lw, "diff": diff(new[lw], old[lw], m)}
    # the loudness each side of each join (3 s), the new against the master
    lj = {}
    for name, f in (("intro", J_i), ("outro", J_o)):
        t = f / fps
        lj[name] = {"before_new": fr.loudness(mp4, t - 3, t)["lufs"], "before_master": fr.loudness(ctx["master"], t - 3, t)["lufs"],
                    "after_new": fr.loudness(mp4, t, t + 3)["lufs"], "after_master": fr.loudness(ctx["master"], t, t + 3)["lufs"]}
    joint = doc["outro_joint_s"]
    tj = o_at / fps + doc["span_plan"]["outro_render"]["voice_at_s"] - doc["span_plan"]["outro_trim_s"] + joint
    lj["outro_joint"] = {"t": round(tj, 3), "before_new": fr.loudness(mp4, tj - 6, tj)["lufs"],
                         "before_master": fr.loudness(ctx["master"], tj - 6, tj)["lufs"],
                         "after_new": fr.loudness(mp4, tj, tj + 6)["lufs"]}
    rep["loudness"] = lj
    bj = ctx["out"] / "build.json"                    # the whole sound's level_trim: every new/master difference is it
    rep["level_trim_db"] = json.loads(bj.read_text(encoding="utf-8")).get("level_trim", {}).get("trim_db")         if bj.exists() else None
    rep["whole"] = {"new": fr.loudness(mp4), "master": fr.loudness(ctx["master"])}
    a0, a1 = BODY_LAG_WINDOW_S                        # Fable L1: the kept body's sound where the master has it
    lag, corr = lag_of(decode(ctx["master"], a0, a1)[:, 0], decode(mp4, a0, a1)[:, 0])
    rep["body_sound"] = {"window_s": [a0, a1], "lag_samples": lag, "correlation": round(corr, 4),
                         "ok": lag == 0 and corr >= BODY_LAG_MIN_CORR}
    from pipeline.edit import tail
    rep["tail"] = tail.ends_in_silence(mp4)
    rep["tail"].pop("profile_dbfs", None)
    rep["frames"] = {"new": frames_of(mp4), "wanted": doc["total_frames"]}
    (ctx["out"] / "check.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
    return rep


# ------------------------------------------------------------------------------------------------- the CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("job")
    ap.add_argument("what", choices=("plan", "stills", "render", "build", "check"))
    a = ap.parse_args(argv)
    ctx = load(a.job)
    ctx["out"].mkdir(parents=True, exist_ok=True)
    if a.what == "plan":
        doc = plan(ctx)
        doc["outro_joint_s"] = ctx["job"]["outro"]["joint_host_s"]
        (ctx["out"] / "span_plan.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({"join": doc["join"], "total_frames": doc["total_frames"], "outro": doc["outro_report"],
                          "intro_asides": [[x.get("art"), x["t0"], x["t1"], x["outS"]] for x in
                                           doc["span_plan"]["intro"].get("asides", [])],
                          "captions": {k: [[c["start_frame"], c["end_frame"], c["text"], c["spot"]] for c in v]
                                       for k, v in doc["captions"].items() if k != "size_px"},
                          "cues": doc["cues"], "short_reads": doc["short_reads"]}, indent=1, ensure_ascii=False))
        return 0
    doc = load_plan(ctx)
    if a.what == "stills":
        print(stills(ctx, doc))
    elif a.what == "render":
        print(json.dumps(render(ctx, doc)))
    elif a.what == "build":
        mp4, rep = build(ctx, doc)
        print(json.dumps(rep, indent=1, default=str))
    else:
        mp4 = ctx["out"] / ctx["job"]["mp4"]
        print(json.dumps(check(ctx, doc, mp4), indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
