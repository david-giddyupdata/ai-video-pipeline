"""The edit plan (SPEC §6.4, §8): narration laid out by the pacing rules, picture fitted to it by the cut rules.

    python -m pipeline.edit.plan runs/<run_id> <steps file> [--gap=cut|swipe|speed]

Reads the run log, calibration.json, lines.json and exercises/<ex>/edit_settings.json. Writes into the run folder:
  edit_plan.json   segments (clip / hold, in edited-timeline seconds), narration placements, cursor, captions, warnings
  captions.srt     from the display text and word timings (no speech recognition)
  audio/           the narration clips the plan uses, copied from audio_cache/

How the picture is fitted: each step keeps [cursor move - pre, action + after] and [result - before, result + V]. Source
between kept spans is a gap. Gaps of cut_above_s or less play at 1x; longer ones get the gap treatment (cut with a
crossfade, a swipe, or a speed-up). Each click then lands on its line's cue word: when the narration needs more time
than the gaps give, more of the real footage after the previous result is shown, and a freeze-frame hold makes up any
shortfall (holds over hold_warn_s are flagged).

S4 adds, all in edited-timeline time: the cursor path with the gestures that draw marks (pipeline.edit.marks), the
camera keyframes of the region-dwell zoom (pipeline.edit.camera), and captions kept clear of both. Steps the runner
skipped (only_if) are dropped with their lines.

R304 (VIDEO_RULES T9): a repeat group (pipeline.repeats) plays its first item as any steps; its summarising line is a
line-only step; the rest's recording, under that line, is sped up about 4x or dissolves to the finished state, which is
then held (plan_repeat), with no marks, one shot on where the rest acts, and the next line not before that state.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from pipeline import repeats as rp
from pipeline.config import EXERCISES, ROOT, tool
from pipeline.edit import activity
from pipeline.edit import appear
from pipeline.edit import camera as cam
from pipeline.edit import click_sound
from pipeline.edit import powerup_sound
from pipeline.edit import dialogs
from pipeline.edit import marks as mk
from pipeline.edit import sentences
from pipeline.edit.sentences import same_block     # two timed words in one respelled block (FABLE_B's S2): the one
#                                                    test for sentences.breaks, captions() here and stage.phrase_cues
from pipeline.edit import zoom as zoom_r565
from pipeline.edit.slides import FONT
from pipeline.narration import timing
from pipeline.narration.clean import clean as clean_clip, wav_name
from pipeline.post.s1_report import load_log
from pipeline.post.s2_cursor import build_track

CACHE = ROOT / "audio_cache"


def video_seconds(path):
    out = subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def beats(events, tv):
    """Per step, the source (video) times the edit needs."""
    out = {}
    for e in events:
        sid = e["step_id"]
        if not sid:
            continue
        s = out.setdefault(sid, {"id": sid})
        ph, t = e["phase"], tv(e["t_mono"])
        if ph == "step_start":
            s["start"], s["kind"], s["cue"] = t, e["action"], (e.get("detail") or {}).get("cue_offset_s", 0.3)
        elif ph == "cursor_move_start":
            s.setdefault("move", t)                       # the first move (a live mark's travel, or the click's move)
            d = e.get("detail") or {}
            s["dragging"] = bool(d.get("drag"))           # a drag's carry, after the press (runner.drag)
            if d.get("gesture"):
                s["live"] = True
                g = s.setdefault("gestures", {}).setdefault(d.get("mark"), {})   # each live mark's legs (R128)
                if d["gesture"] == "approach":
                    g["approach0"] = t
                if d["gesture"] in ("rect", "arrow"):
                    s.setdefault("draw", (t, d.get("mark")))  # when the first live mark started drawing
                    g["draw0"] = t
            else:
                s["click_move"] = t                       # the move to the click, after any live marks
        elif ph == "cursor_arrive":
            d = e.get("detail") or {}
            if d.get("gesture") in ("rect", "arrow"):
                s.setdefault("gestures", {}).setdefault(d.get("mark"), {})["draw1"] = t   # the shape is complete
            elif d.get("gesture") == "approach":          # at the shape's first corner (R128, P6: r128_cuts)
                s.setdefault("gestures", {}).setdefault(d.get("mark"), {})["approach1"] = t
            s["drop" if s.get("dragging") else "arrive"] = t   # the last arrival: on the click target (a drag's
                                                               # press); a drag's release point is its drop
        elif ph == "dwell_end" and (e.get("detail") or {}).get("release"):
            s.setdefault("gestures", {}).setdefault((e.get("detail") or {}).get("mark"), {})["release"] = t
        elif ph == "step_skipped":
            s["skipped"] = True
        elif ph in ("type_start", "type_end"):            # a typing step's keys: a step's `drop` may cut by them
            s["type0" if ph == "type_start" else "type1"] = t
        elif ph == "action":
            s["act"] = t
        elif ph == "expect_met":
            s["result"] = t
        elif ph == "step_end":
            s["end"] = t
    return out


def remap_take_marks(events, steps):
    """P1 (v04b, 2026-11-09, 04-B p1.10b): the take logs a live mark's legs by the mark's place in the step's list AT
    THE TAKE, and lines.json lists a line's marks in the step's list as it is NOW. Where the list changed since (an added
    mark moved behind the take's, R258's order), a logged place that now holds an added mark, a mark the runner doesn't
    draw (no `of`) or nothing is paired with the step's take marks (`of`, not added; not a drag's `of: action` mark,
    which the take never draws) in order, when there are as many of each and each logged kind (rect, arrow) is the
    mark's; otherwise left alone (the plan's warning names it). The live legs (detail.gesture, the retreat too, a
    release) move with them, and so do the logged boxes (text_box): the live mark's by the same pairing, a locator
    mark's (no `of`, not added) paired the same way among those; where those counts differ, a warning (Fable 5.2's
    second review, 2026-11-09: a detail that is not a dict, an `error` event's string, is skipped).
    Returns (events, notes, warnings): a copy where an index moved."""
    by_id = {s_["id"]: s_ for s_ in steps}
    det = lambda e: e["detail"] if isinstance(e.get("detail"), dict) else {}
    leg = lambda e, d: (e["phase"] in ("cursor_move_start", "cursor_arrive") and d.get("gesture") in
                        ("approach", "rect", "arrow", "retreat")) or (e["phase"] == "dwell_end" and d.get("release"))
    box = lambda e, d: e["phase"] == "text_box" and d.get("role") != "subject"
    logged, kinds, boxed = {}, {}, {}
    for e in events:
        d = det(e)
        if not (e.get("step_id") and isinstance(d.get("mark"), int)):
            continue
        if leg(e, d):
            logged.setdefault(e["step_id"], set()).add(d["mark"])
            k_ = d.get("gesture") if d.get("gesture") in ("rect", "arrow") else d.get("kind") if d.get("release") else None
            if k_:
                kinds.setdefault((e["step_id"], d["mark"]), set()).add(k_)
        elif box(e, d):
            boxed.setdefault(e["step_id"], set()).add(d["mark"])
    maps, notes, warns = {}, [], []
    for sid, ks in logged.items():
        st_ = by_id.get(sid) or {}
        sm = st_.get("marks") or []
        drag = ((st_.get("action") or {}).get("type") == "drag")
        take = [i for i, m in enumerate(sm) if m["target"].get("of") and not m.get("added")
                and not (drag and m["target"]["of"] == "action")]
        if set(ks) <= set(take) or len(take) != len(ks):
            continue
        mp = dict(zip(sorted(ks), take))
        if any(kinds.get((sid, a), {sm[b]["kind"]}) != {sm[b]["kind"]} for a, b in mp.items()):
            continue                                      # a different kind: not the same mark (the plan warns)
        loc_logged = sorted((boxed.get(sid) or set()) - set(ks))
        if loc_logged:
            loc_now = [i for i, m in enumerate(sm) if not m["target"].get("of") and not m.get("added")]
            if len(loc_now) == len(loc_logged):
                mp_box = dict(zip(loc_logged, loc_now))
            else:
                mp_box = {}
                warns.append(f"{sid}: the take logged boxes for marks {loc_logged}, but the step has {len(loc_now)} "
                             "locator marks now (its marks changed after the take): those boxes are not used (P1)")
        else:
            mp_box = {}
        maps[sid] = (mp, {**{a: b for a, b in mp.items()}, **mp_box}, set(loc_logged))
        notes.append(f"{sid}: the take drew its live marks as {sorted(ks)}, the step's list has them at {take} now "
                     "(its marks changed after the take): paired in order (P1)")
    if not maps:
        return events, notes, warns
    out = []
    for e in events:
        d = det(e)
        got = maps.get(e.get("step_id"))
        if got and isinstance(d.get("mark"), int):
            mp, mp_box, loc = got
            if leg(e, d) and d["mark"] in mp:
                e = {**e, "detail": {**d, "mark": mp[d["mark"]]}}
            elif box(e, d):
                if d["mark"] in mp_box:
                    e = {**e, "detail": {**d, "mark": mp_box[d["mark"]]}}
                elif d["mark"] in loc:                    # unpaired: dropped, never read as another mark's box
                    continue
        out.append(e)
    return out, notes, warns


def bridge_top_up_on():
    """Job Q1 (Y1's proposal 1): a bridge whose sped-up or cut footage gives less than its dmin holds the rest; on by
    default, AIDV_Y11_BRIDGE=0 off (the plan as before)."""
    return os.environ.get("AIDV_Y11_BRIDGE", "1") != "0"


RUN_ON_DECAY_S = 0.05               # job Q1 (Y1's proposal 2): the run-on trim never cuts a clip before its last word's
                                    # aligned end plus this (S13's EDGE_WIN_S, the decay the line check measures)


def run_on_guard_on():
    """Job Q1 (Y1's proposal 2): the run-on trim keeps a clip's last word and its decay; on by default,
    AIDV_Y12_RUNON=0 off (the trim as before)."""
    return os.environ.get("AIDV_Y12_RUNON", "1") != "0"


def wait_stops_more(keys, W, H, fps, zoom, layers, mark_style, page_top, by_id, named):
    """Job Q1 (22's plan-try, 2026-12-05: K6's wait for a mark's drawing held a zoom past the word that needed it, K7
    at 2.25x where 2.65x read, and left p5.04's box cut by the frame, R661): beside R569's, the round precheck's stops
    a camera wait (camera.waits_kept: draws_kept, rings_kept) could add, counted on the keys alone, so the waits never
    add one: R661, a mark the camera cuts (checks_r643.check_mark_edge's stops, each step's lint waiving as there);
    R509, whiplash (camera_churn.churn's stretches, and a zoom out and back in over camera_churn.ZOOM_MIN, as
    round_lints counts them); K7, a named term under the floor at its word (R565's records as zoom.verify_named reads
    them: kind frame or said, no result yet). Returns the count."""
    from pipeline.edit import camera as cam
    from pipeline.edit import camera_churn as cc
    from pipeline.edit import checks_r643 as r643
    from pipeline.edit import round_lints as rl
    p = {"width": W, "height": H, "fps": fps, "camera": keys, "page_top": page_top, "settings": {"zoom": zoom},
         "marks": {"layers": layers, "style": mark_style}}
    edge = sum(bool(f.get("stop")) for f in r643.check_mark_edge(p, by_id=by_id))
    whip = len(cc.churn(p)) + sum(
        1 for _t, text in cc.kept(p) if (m := rl._OUT_BACK.match(text))
        and math.log(min(float(m.group(3)), float(m.group(4))) / float(m.group(1))) >= cc.ZOOM_MIN)
    floor = sum(1 for r in named or () if r.get("kind") in ("frame", "said") and not r.get("result")
                and not zoom_r565.meets_floor(r["src_px"] * cam.cam_at(keys, r["t"], W, H)[0]))
    return edge + whip + floor


def trim_run_ons(narration, warnings):
    """A run-on: the earlier line's silent tail stops at the next line's start (each placed entry's last part and
    length shortened in place). Job Q1 (Y1's proposal 2, 21's r9: p4.19's "dots" cut 0.03 s before its end): never
    before the last word's aligned end plus RUN_ON_DECAY_S (S12, S13). There the clips overlap instead, a warning says
    so, and the round's precheck stops on it (checks.check_run_on). AIDV_Y12_RUNON=0: the trim as before."""
    for n, n2 in zip(narration, narration[1:]):
        last = n["parts"][-1]
        over = last["at"] + last["out"] - last["in"] - n2["start"]
        if over > 1e-3 and run_on_guard_on():
            ws_ = (timing.of(n) or {}).get("words") or []
            keep = (ws_[-1]["end"] + RUN_ON_DECAY_S) if ws_ else None
            if keep is not None and last["in"] - 1e-6 <= ws_[-1]["end"] and last["out"] - over < keep - 1e-3:
                kept = min(last["out"], keep) - (last["out"] - over)
                warnings.append(f"{n['step']}: the next line, {n2['step']}, starts {kept:.2f}s before its last word "
                                f"(\"{(ws_[-1].get('word') or '').strip()}\") and its decay have ended, so the run-on "
                                "trim keeps the word whole and the two clips overlap: place the next line later (S12, "
                                "S13; job Q1, Y1's proposal 2)")
                over -= kept
        if over > 1e-3:
            last["out"] = round(last["out"] - over, 4)
            n["length"] = round(n["length"] - over, 4)


class Timeline:
    def __init__(self, fps, cuts):
        self.fps, self.cuts = fps, cuts
        self.segs, self.T, self.pending, self.warnings, self.notes = [], 0.0, None, [], []
        self.lapses = []                                  # (t0, t1) of each live time-lapse, edit s
        self.drop, self.dropped = [], set()               # source spans a step leaves out (its `drop`), and the
                                                          # ones already noted
        self.fast = []                                    # source spans a step plays faster (its `speed_up`, R350)

    def clip(self, src_in, src_out, speed=1.0):
        if src_out - src_in <= 1e-3:
            return
        for a, z, sid, why in self.drop:                  # footage a step leaves out: a hard cut over it (R34)
            if a < src_out - 1e-3 and z > src_in + 1e-3:
                if a > src_in + 1e-3:
                    self.clip(src_in, a, speed)
                self.pending = self.pending or "cut"
                if (a, z) not in self.dropped:
                    self.dropped.add((a, z))
                    self.notes.append(f"{sid}: {z - a:.2f}s of the recording left out at {a:.2f}s of the take, "
                                      f"a hard cut ({why})")
                if z < src_out - 1e-3:
                    n0 = len(self.segs)
                    self.clip(z, src_out, speed)
                    if len(self.segs) > n0:               # a drop joins frames that match (round 6's p2.37): a
                        self.segs[n0]["still_cut"] = True   # camera jump at the cut would show
                return
        if speed == 1.0:                                  # R350: footage a step plays faster, continuous with what's
            for a, z, k, *_ in self.fast:                 # either side of it; no speed label (R37)
                if a < src_out - 1e-3 and z > src_in + 1e-3:
                    if a > src_in + 1e-3:
                        self.clip(src_in, a)
                    self.clip(max(a, src_in), min(z, src_out), speed=k)
                    if z < src_out - 1e-3:
                        self.clip(z, src_out)
                    return
        dur = (src_out - src_in) / speed
        last = self.segs[-1] if self.segs else None
        if (not self.pending and last and last["type"] == "clip" and last["speed"] == round(speed, 3)
                and abs(last["src_out"] - src_in) < 1e-3):                # continuous footage: extend the last clip
            last["src_out"], last["dur"] = round(src_out, 4), round(last["dur"] + dur, 4)
            self.T += dur
            return
        seg = {"type": "clip", "t": round(self.T, 4), "dur": round(dur, 4), "src_in": round(src_in, 4),
               "src_out": round(src_out, 4), "speed": round(speed, 3), "transition_in": self.pending}
        if self.pending and self.segs and self.segs[-1]["type"] == "clip":
            frames = self.cuts["swipe_frames" if self.pending == "swipe" else "crossfade_frames"]
            seg["transition_frames"] = frames
            self.segs[-1]["tail_s"] = round(frames / self.fps, 4)     # outgoing clip keeps playing under the incoming
        elif self.pending:
            seg["transition_in"] = None                                # nothing to transition from (a hold)
        self.segs.append(seg)
        self.pending = None
        self.T += dur

    def hold(self, src_t, dur, why):
        if dur <= 1e-3:
            return
        for a, z, *_ in self.drop:                        # never freeze a frame a step leaves out (Fable, round 6):
            if a <= src_t < z:                            # the last frame before it
                src_t = max(0.0, a - 0.5 / self.fps)
        self.segs.append({"type": "hold", "t": round(self.T, 4), "dur": round(dur, 4), "src_t": round(src_t, 4)})
        if dur > self.cuts["hold_warn_s"]:
            self.warnings.append(f"hold of {dur:.1f}s at {self.T:.1f}s ({why})")
        self.T += dur

    def bridge(self, src_from, src_to, dmin, why, dmax=None, treatment=None, dvoice=None):
        """Show the source between two kept spans, taking at least dmin seconds of edit time, and no more than dmax
        when that is larger than dmin (the dead-air budget: footage nobody talks over is cut down to fit). treatment
        overrides the gap treatment (typing is sped up, R67).

        Job Q1 (Y1's proposal 1, 21's r9): the choice below weighs source seconds, but footage a step plays faster
        (`fast`, R350, R502) or leaves out (`drop`) gives less edit time than that, so the next line started early
        (p4.20 0.23 s before its comma's pause: the run-on trim then cut p4.19's "dots", S12, S13). dvoice: the edit
        time the next line's voice needs here (the last line's words, then its comma's pause or the gap between
        lines); what the bridge gave short of it is held on its last frame (T5). Only the voice's own time: a step's
        drop or speed-up still shortens the pause after a result, as its author meant. AIDV_Y11_BRIDGE=0: off."""
        t0 = self.T
        self._bridge(src_from, src_to, dmin, why, dmax, treatment)
        if dvoice is None or not bridge_top_up_on():
            return
        need = min(dmin, dvoice)
        short = need - (self.T - t0)
        if short > 1e-3:
            last = self.segs[-1] if self.segs else None
            at = (last["src_out"] if last["type"] == "clip" else last["src_t"]) if last else src_from
            self.hold(at, short, why)
            self.notes.append(f"{why}: the footage under it plays faster or is cut, so it gave {need - short:.2f}s of "
                              f"the {need:.2f}s the line's voice needs after the last line; its last frame held "
                              f"{short:.2f}s (S12, S13, S14; job Q1, Y1's proposal 1)")

    def _bridge(self, src_from, src_to, dmin, why, dmax=None, treatment=None):
        c, g = self.cuts, src_to - src_from
        treatment = treatment or c["gap_treatment"]
        k = max(c["speed_min"], g / c["speed_max_s"]) if g > 0 else 1
        natural = g if g <= c["cut_above_s"] else (g / k if treatment == "speed" else 0.0)
        if dmax is not None and natural > max(dmin, dmax) + 1e-3:
            keep = max(dmin, dmax, 0.0)                              # 1x for what fits, then a hard cut
            self.clip(src_from, src_from + keep)
            self.pending = treatment if treatment != "speed" else "cut"
            return
        if natural >= dmin:
            if g <= c["cut_above_s"]:
                self.clip(src_from, src_to)
            elif treatment == "speed":
                self.clip(src_from, src_to, speed=k)
            else:
                self.pending = treatment
            return
        if g <= c["cut_above_s"] or dmin >= g:                       # not enough footage: all of it, then a hold
            self.clip(src_from, src_to)
            self.hold(src_to, dmin - max(g, 0), why)
        elif treatment == "speed":                                    # 1x until the line fits, the rest sped up
            x = (dmin - g / k) / (1 - 1 / k)
            self.clip(src_from, src_from + x)
            self.clip(src_from + x, src_to, speed=k)
        else:                                                         # 1x until the line fits, then cut
            self.clip(src_from, src_from + dmin)
            self.pending = treatment

    def timelapse(self, src_from, src_to, keeps, dur, card=None, full=True):
        """A live wait (R39): the footage from src_from to src_to plays in about dur seconds, sped up evenly, except
        the keeps (permission prompts, R39), which play at 1x. card: (seconds, title, sub) shown first, over the
        wait's first frame (a hold that carries the card). No speed label (R37). full: a lapse with a card holds the
        whole frame while it plays (a reply scroll, full=False, keeps its zoom)."""
        spans, pos = [], src_from
        for k0, k1 in sorted(keeps):
            k0, k1 = max(k0, pos), min(k1, src_to)
            if k1 > k0:
                spans.append((k0, k1))
                pos = k1
        slow = sum(k1 - k0 for k0, k1 in spans)
        fast = (src_to - src_from) - slow
        k = max(1.0, fast / max(0.5, dur))                # the keeps play on top of the lapse (S7: card + lapse +
                                                          # prompts within 30 s)
        if card:
            self.hold(src_from, card[0], "title card")
            self.segs[-1]["card"] = {"title": card[1], "sub": card[2]}
            self.pending = "cut"
        pos, t0 = src_from, self.T
        for k0, k1 in spans:
            self.clip(pos, k0, speed=k)
            self.clip(k0, k1)
            pos = k1
        self.clip(pos, src_to, speed=k)
        if full and card:                                 # a long build: the whole IDE at work (the panel and the
            self.lapses.append((round(t0, 4), round(self.T, 4)))   # Explorer); a short wait keeps its zoom
        self.notes.append(f"time-lapse: {src_to - src_from:.0f}s of waiting at {k:.1f}x"
                          + (f", {len(spans)} prompt(s) at 1x" if spans else "") + (", after a title card" if card else ""))

    def insert_hold(self, t, dur, why):
        """Freeze the picture at edit time t for dur seconds, pushing everything after it later (R62's beat)."""
        i = next((i for i, s in enumerate(self.segs) if s["t"] + 1e-3 < t < s["t"] + s["dur"] - 1e-3), None)
        if i is None:
            i = next((i for i, s in enumerate(self.segs) if abs(s["t"] - t) <= 1e-3), None)
            if i is None:
                return False
            src_t, at = self.to_src(t), i                              # on a boundary: no split needed
        else:
            seg = self.segs[i]
            k = t - seg["t"]
            if seg["type"] == "clip":
                cut = round(seg["src_in"] + k * seg["speed"], 4)
                rest = {**seg, "t": round(t, 4), "dur": round(seg["dur"] - k, 4), "src_in": cut, "transition_in": None}
                rest.pop("transition_frames", None)
                seg.update({"dur": round(k, 4), "src_out": cut, "tail_s": 0.0})
                src_t = cut
            else:
                rest = {**seg, "t": round(t, 4), "dur": round(seg["dur"] - k, 4)}
                seg["dur"] = round(k, 4)
                src_t = seg["src_t"]
            self.segs.insert(i + 1, rest)
            at = i + 1
        for s in self.segs[at:]:
            s["t"] = round(s["t"] + dur, 4)
        self.segs.insert(at, {"type": "hold", "t": round(t, 4), "dur": round(dur, 4), "src_t": round(src_t, 4)})
        self.T += dur
        self.notes.append(f"beat: picture held {dur:.2f}s at {t:.2f}s ({why})")
        return True

    def to_src(self, t):
        seg = self.segs[0]
        for s in self.segs:
            if s["t"] <= t:
                seg = s
        if seg["type"] == "hold":
            return seg["src_t"]
        return min(seg["src_in"] + (t - seg["t"]) * seg["speed"], seg["src_out"])

    def to_edit(self, src_t):
        for s in self.segs:
            if s["type"] == "clip" and s["src_in"] <= src_t < s["src_out"]:
                return s["t"] + (src_t - s["src_in"]) / s["speed"]
        return None

    def to_edit_near(self, src_t):
        """Like to_edit, but source time that was cut maps to the cut (the start of the next clip)."""
        t = self.to_edit(src_t)
        if t is not None:
            return t
        later = [s for s in self.segs if s["type"] == "clip" and s["src_in"] >= src_t]
        return min(later, key=lambda s: s["src_in"])["t"] if later else self.T


def line_beats(meta, pace, clip=None, floor=None):
    """R62: [(at_s, beat_s)], a beat at each sentence break where the line switches between explaining and
    instructing. R181: a beat never splits a breath, so it goes in the first silence after the earlier word, measured in
    the clip (pipeline.narration.breaths.beat_point; ElevenLabs logs word ends up to half a second late, GOTCHAS): the
    pause comes first, and any inhale leads into the next sentence. Without the clip, mid-pause as before. S7, R31
    (round 2: S3's "I'll select Amazon S3. S3 is", 0.0 s apart in both rounds): a sentence end heard with less than
    floor s of pause gets a beat that makes it up, the R62 beat where there is one."""
    b = pace.get("mode_switch_beat_s", 0.0)
    out, ws = [], meta["words"]
    for k in sentences.breaks(meta["display_text"], ws):
        short = floor is not None and k["pause_s"] < floor
        if (k["before_mode"] == k["after_mode"] or not b) and not short:
            continue
        b_ = max(b if k["before_mode"] != k["after_mode"] else 0.0, (floor - k["pause_s"]) if short else 0.0)
        w0, w1 = ws[k["after"]], ws[k["after"] + 1]
        at = k["at_s"]
        if clip is not None:
            from pipeline.narration import breaths as br
            bp = br.beat_point(clip, w0["start"], w1["start"])
            if bp is not None:
                at = round(min(max(w0["start"] + 0.1, bp), w1["start"] - 0.05), 4)
        out.append((at, round(b_, 4)))
    return out


def mute_double_breaths(run_dir, narration, tl):
    """R181: two inhales heard within 1.5 s with no speech between lose the earlier one, the words untouched: the
    part that plays it is split around it, so it is silent and everything after stays where it was."""
    from pipeline.narration import breaths as br
    plan_like = {"narration": narration}
    pcs = br.placed(run_dir, plan_like, CACHE)
    words = br.placed_words(plan_like, CACHE)
    for a, _b in br.doubles(pcs, words):
        n = next(x for x in narration if x["line_id"] == a["line"])
        for i, p in enumerate(n["parts"]):
            s0, s1 = p["in"] + (a["t0"] - p["at"]), p["in"] + (a["t1"] - p["at"])
            if p["in"] - 1e-6 <= s0 and s1 <= p["out"] + 1e-6:
                keep = []
                if s0 - p["in"] > 0.01:
                    keep.append({"at": p["at"], "in": p["in"], "out": round(s0, 4)})
                if p["out"] - s1 > 0.01:
                    keep.append({"at": round(p["at"] + s1 - p["in"], 4), "in": round(s1, 4), "out": p["out"]})
                n["parts"][i:i + 1] = keep
                n.setdefault("muted", []).append([round(s0, 3), round(s1, 3)])
                tl.notes.append(f"{n['step']}: a double breath's first inhale muted at {a['t0']:.2f} s ({s0:.2f} to "
                                f"{s1:.2f} s of its clip, R181)")
                break


CARD_SLACK_S = 0.04                 # R272: a frame and a bit, so rounding never puts the next word on the card's exit
REST_AFTER_S = 2.0                  # K5: a beat this soon after a framed dialog closes reframes the camera itself
COMMA_RESULT_PAUSE_S = 0.15         # R287 (4): after a line that ends on a comma the sentence goes on, so a still tail
                                    # is cut to this past the result, not to pause_after_result
MARK_TEXT_MIN_PX = 12              # R283, K7: a rectangle's text under this tall at rest isn't readable on a phone,
MARK_TEXT_PX = 16                   # so its shot zooms to make it this tall (David's 2.33x on S3's 7 px "34", r2b)
SILENCE_MARGIN_S = 0.05             # S4: the planner keeps heard silence this far under the ceiling, which the checks
                                    # fail at (round 2, Athena 17)
# R304 (VIDEO_RULES T9): a repeat group's rest, under its summarising line (plan_repeat). The house values; an
# exercise's edit_settings.json "repeats" block overrides any of them
REPEATS = {"speed": 4.0,            # the rest's recording plays about this fast
           "speed_max_s": 20.0,     # when its kept recording is this long or less; longer, a dissolve to the end state
           "hold_s": 1.5,           # the finished state held at the end, so a learner following along can check theirs
           "speed_cap": 6.0,        # a summarising line shorter than the sped-up picture: faster, up to this, so the
                                    # picture doesn't run on past the line's last word by more than R25's ceiling allows
           "tail_s": 0.3,           # each rest step's footage kept past its result; the still wait to the next is cut
           "dissolve_s": None}      # the dissolve's length: cuts.section_transition's (1.0 s) when None
UNVOICED_WORDS_PER_S = 2.74         # an unvoiced summarising line's length, estimated (script.LEAD_WORDS_PER_S)
REPEAT_FIRST_WORD_S = 0.3           # where a clip's first word starts, when the next line isn't voiced (repeat_quiet)


def speed_up_spans(steps, b):
    """R350: each step's `speed_up`, footage played faster where an unvoiced action outruns R25's ceiling. Spans as a
    `drop`'s, from one of the step's logged times to another, plus offsets. Returns (spans, warnings); spans are sorted
    (from, to, speed, step id, why). One starting before a voiced step's action would shift the picture under its line's
    cue word, and one overlapping another has no one speed: both are refused, not planned wrong."""
    spans, warnings = [], []
    for st_ in steps:
        for d in st_.get("speed_up") or []:
            s_ = b.get(st_["id"]) or {}
            a, z = s_.get(d["from"]), s_.get(d["to"])
            if a is None or z is None:
                warnings.append(f"{st_['id']}: its speed_up names {d['from']!r} or {d['to']!r}, which the run log "
                                "doesn't have; played at 1x")
                continue
            a, z = a + d.get("from_s", 0.0), z + d.get("to_s", 0.0)
            if (st_.get("narration") or {}).get("text") and "act" in s_ and a < s_["act"]:
                warnings.append(f"{st_['id']}: its speed_up {a:.2f}-{z:.2f}s starts before its action; played at 1x")
                continue
            if z > a:
                spans.append((round(a, 4), round(z, 4), d["speed"], st_["id"], d.get("why", "")))
    spans.sort()
    kept = []
    for sp in spans:
        if kept and sp[0] < kept[-1][1]:
            warnings.append(f"{sp[3]}: its speed_up {sp[0]:.2f}-{sp[1]:.2f}s overlaps {kept[-1][3]}'s; played at 1x")
            continue
        kept.append(sp)
    return kept, warnings


def card_beat(meta, bts, until, card_s):
    """R272: the first part's chapter card plays over a step's first sentence (the one the avatar carries, R231);
    the words from `until` on wait until the card is gone (card_s from the line's first word: hold, overlay tail and
    exit), by lengthening the beat before `until` (R62's, where the line changes mode there) or adding one."""
    ws = meta["words"]
    want = re.sub(r"\W", "", until or "")             # both sides stripped: "I'll" never matched "Ill" (Table, R447)
    if not want:                                      # Fable's L1, L2: a hook of punctuation only (or none) frees nothing,
        return bts, None                              # as check_cards treats it
    k = next((i for i, w in enumerate(ws) if i and re.sub(r"\W", "", w["word"]) == want), None)
    if k is None:
        return bts, None
    need = round(ws[0]["start"] + card_s + CARD_SLACK_S - shifted(ws[k]["start"], bts), 4)
    if need <= 1e-3:
        return bts, 0.0
    i = next((j for j, (at, _) in enumerate(bts) if ws[k - 1]["start"] < at <= ws[k]["start"]), None)
    if i is None:
        return sorted(bts + [(round((ws[k - 1]["end"] + ws[k]["start"]) / 2, 4), need)]), need
    out = list(bts)
    out[i] = (out[i][0], round(out[i][1] + need, 4))
    return out, need


def shifted(o, beats):
    """Where audio offset o of a line lands in the line once its beats are in."""
    return o + sum(b for at, b in beats if o >= at)


def voiced_line(lines, step):
    """The step's entry in lines.json, only while its narration has text (build 4a): a step made silent keeps no
    voice, whatever lines.json still holds for it (03-D's and 05-C's p1.06c played their old line)."""
    nar = step.get("narration") or {}                  # every steps file writes "text" (None when silent); a step
    silent = "text" in nar and not nar["text"]        # without the key at all (a test's or a hand-made one) keeps
    return None if silent else lines.get(nar.get("line_id"))   # the line its line_id names, as before


def stale_line(lines, step):
    """A step with no text whose old voiced line is still in lines.json."""
    nar = step.get("narration") or {}
    return bool(nar.get("line_id") and "text" in nar and not nar["text"] and nar["line_id"] in lines)


def heard_silences(narration, ceiling):
    """S4 (R25, round 2's Athena 17): the silences a viewer hears between placed lines, from one line's last word to
    the next line's first, at or over the ceiling: [(gap, last word's end, next entry)]. Clip to clip misses the
    clips' own silent edges (about 0.6 s)."""
    out, said = [], None
    for n in narration:
        ws, bts = timing.of(n)["words"], [tuple(x) for x in n.get("beats", [])]
        first = n["start"] + shifted(ws[0]["start"], bts)
        if said is not None and first - said >= ceiling - 1e-6:
            out.append((round(first - said, 3), round(said, 3), n))
        said = n["start"] + shifted(ws[-1]["end"], bts)
    return out


MID_SENTENCE_MAX_S = 0.8            # S14 (R502): the most silence heard inside a sentence split across two lines (house
                                    # value; measured 2026-11-06: such joins' median 0.28 s, Pivot's 1.46 s too long)
_SENTENCE_END = ".!?…"               # Fable, R108 (M5): a colon, a semicolon or a dash leaves the sentence open
_CLOSERS = "\"'”’)]"


def mid_sentence(text):
    """S14 (R502): a line that ends mid-sentence: on a comma, with no stop at all ("I'll point at Sort order", the
    next line "and choose Ascending."), or on a colon, a semicolon or a dash ("Then the same for the western group:"
    waits on the screen as a comma does). Only a full stop, a question or exclamation mark or an ellipsis ends it; a
    closing quote or bracket is looked through ("... choose \"Sales\"" runs on, "... Table (1)." doesn't)."""
    t = (text or "").rstrip().rstrip(_CLOSERS).rstrip()
    return bool(t) and t[-1] not in _SENTENCE_END


def mid_sentence_silences(narration, ceiling):
    """S14 (R502, David 2026-11-06 on Pivot Table's 00:51): the silences heard inside a sentence split across two
    lines, from the last word of a line that ends mid-sentence to the next line's first, over the ceiling:
    [(gap, last word's end, the line, the next line)]. Word to word, as heard_silences measures S4."""
    out = []
    for n, n2 in zip(narration, narration[1:]):
        if not mid_sentence(n.get("display_text")):
            continue
        ws, ws2 = timing.of(n)["words"], timing.of(n2)["words"]
        if not ws or not ws2:
            continue
        said = n["start"] + shifted(ws[-1]["end"], [tuple(x) for x in n.get("beats", [])])
        first = n2["start"] + shifted(ws2[0]["start"], [tuple(x) for x in n2.get("beats", [])])
        if first - said > ceiling + 1e-3:
            out.append((round(first - said, 3), round(said, 3), n, n2))
    return out


def heard_overlaps(narration):
    """Fable, R108 (round 2c): a line's first word before the last line's last word: [(seconds over, first word's
    start, next entry)]. A bridge whose footage a `drop` or a `speed_up` shortens gives the line less picture than it
    asked for, so the line can start early with nothing else saying so."""
    out, said = [], None
    for n in narration:
        ws, bts = timing.of(n)["words"], [tuple(x) for x in n.get("beats", [])]
        first = n["start"] + shifted(ws[0]["start"], bts)
        if said is not None and first < said - 1e-6:
            out.append((round(said - first, 3), round(first, 3), n))
        said = n["start"] + shifted(ws[-1]["end"], bts)
    return out


CUE_BREAK_COST = 12                # C5: a cue break anywhere but after a comma, semicolon or colon costs this many chars


def captions(words, display, start, limits, breaks=()):
    """Group a line's timed words into cues of at most max_lines x max_chars, breaking after sentences. A run longer
    than a cue is split into the fewest cues that hold it, as even as can be, at a comma where one is near (C5: the
    length is a guideline; round 2's blind review L1: filling each cue to the limit left eleven one- or two-word
    tails, "a data source.", "low.", "scroll.", alone on screen for 1 to 2 s)."""
    runs, cur = [], []
    cap = limits["max_chars"] * limits["max_lines"]
    text_of = lambda ws: display[_start_char(display, ws[0]["char"][0]):_end_char(display, ws[-1]["char"][1])].strip()
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        if ((nxt is not None and nxt["char"][0] in breaks)   # F8: a break the step's caption override forces
                or (any(ch in ".?!" for ch in display[w["char"][1]:_end_char(display, w["char"][1])])   # ("0.43%." too)
                and len(text_of(cur)) >= limits["min_chars_to_break"]
                and not same_block(w, nxt))):                                               # C5 (07-B r4, Fable 01:16.6):
            # no sentence end inside one respelled block, timed as one ("B. Dashboard Actions", a tab's typed name, spoken
            # "B Dashboard Actions": the cue ended at "B." and left "Dashboard Actions." alone; sentences.breaks the same)
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    cues = [c for ws in runs for c in _even_cues(ws, -(-len(text_of(ws)) // cap), text_of, display)]
    out = []
    for i, ws in enumerate(cues):
        t0 = start + ws[0]["start"]
        t1 = start + (cues[i + 1][0]["start"] if i + 1 < len(cues) else ws[-1]["end"] + limits["linger_s"])
        out.append({"start": round(t0, 3), "end": round(t1, 3), "text": _wrap(text_of(ws), limits["max_chars"])})
    return out


def _even_cues(ws, n, text_of, display):
    """ws (a sentence's timed words) as n cues: the break points whose longest cue, plus CUE_BREAK_COST for each break
    not after a comma, semicolon or colon, is least. Never inside a number its thousands comma split (breakable; a
    thousands comma is no free break either: is_stop, Fable's late review M1)."""
    import itertools
    if n <= 1 or len(ws) < n:
        return [ws]
    if n > 3:                                             # a sentence over three cues (none yet): even by word count,
        cuts = [round(k * len(ws) / n) for k in range(1, n)]   # not every set of break points (rounded, never a
        cuts = sorted({nearest_breakable(display, ws, c) for c in cuts})   # one-word tail: Fable 2b #6)
        return [ws[a:b] for a, b in zip([0] + cuts, cuts + [len(ws)]) if b > a]
    stops = lambda e: display[e:_end_char(display, e)]    # ("5%," too)
    soft = lambda j: any(ch in ",;:" for ch in stops(ws[j - 1]["char"][1]))
    cost = lambda cut: max(len(text_of(ws[a:b])) for a, b in zip((0,) + cut, cut + (len(ws),))) \
        + CUE_BREAK_COST * sum(1 for j in cut if not soft(j))
    points = [j for j in range(1, len(ws)) if breakable(display, ws, j)]
    if len(points) < n - 1:
        return [ws]
    best = min(itertools.combinations(points, n - 1), key=cost)
    return [ws[a:b] for a, b in zip((0,) + best, best + (len(ws),))]


CAPTION_STOPS = ".,;:?!)>\"'’"      # punctuation a caption's text takes after its last word (">": a typed
#                                    # "<<Category>>." kept whole, N16 2026-11-26; no other line has a ">" after a word)


def is_stop(display, i):
    """C5 (Fable's late review, M1): display[i] is punctuation that ends a word for the captions (CAPTION_STOPS), except
    a comma with a digit on both sides: a thousands separator ("600,000"), where the display words split ("600", "000")
    but no caption ends, breaks or takes the comma. The one test for _end_char, _even_cues and stage.py's phrase_cues
    and caption_group. (The root fix, "600,000" as one display word, would re-key the audio cache: build.py WORD.)"""
    if 0 < i < len(display) and display[i] == "%":        # a number's percent sign ("0.43%."), which build.WORD leaves out
        return display[i - 1].isdigit()                   # of the word; not one inside a name ("cancelled_%_correct")
    if not 0 <= i < len(display) or display[i] not in CAPTION_STOPS:
        return False
    return not (display[i] == "," and 0 < i < len(display) - 1 and display[i - 1].isdigit()
                and display[i + 1].isdigit())


def breakable(display, ws, j):
    """A cue may break between the timed words ws[j - 1] and ws[j]: not inside one written token the display words split,
    with no space between them ("about 600" | "000 flights" would lose the comma and split the number; "cancelled_" |
    "_correct" would lose the percent sign)."""
    gap = display[ws[j - 1]["char"][1]:ws[j]["char"][0]]
    return not gap or any(ch.isspace() for ch in gap)


def nearest_breakable(display, ws, j, lo=1, hi=None):
    """The break point nearest j (j first, then later before earlier) in [lo, hi] that is breakable; j when none is."""
    hi = len(ws) - 1 if hi is None else hi
    for d in range(0, max(j - lo, hi - j) + 1):
        for c in (j + d, j - d):
            if lo <= c <= hi and breakable(display, ws, c):
                return c
    return j


def _end_char(display, i):
    while is_stop(display, i):
        i += 1
    return i


def _start_char(display, i):
    """W9 (K1, David's 2026-12-03 note 7 on 14 at 2:12.4: the caption read "All isn't a category." for "+All isn't a
    category."): a cue's text starts at its first word's attached lead, the symbols WORD leaves out of a display word
    ("+All", "#p.CatFilterParam", "$5", an opening quote or bracket), back to the space before them. Only a whole lead:
    when anything but symbols stands between the space and the word (no space at all, a split token), i stays."""
    j = i                                           # the underscore is a word character, as to WORD's \w
    while j > 0 and not display[j - 1].isspace() and not (display[j - 1].isalnum() or display[j - 1] == "_"):
        j -= 1                                      # (the R108 review's S1: "__+All" is one word, no lead)
    return j if j < i and (j == 0 or display[j - 1].isspace()) else i


def _wrap(text, width, max_lines=2):
    """The fewest lines (up to max_lines) whose most even split keeps every line within width; when none does, the
    most even split into max_lines (R59: the limits are guidelines)."""
    text = " ".join(text.split())
    if len(text) <= width or max_lines < 2:
        return text
    words, best = text.split(" "), None
    for k in range(2, max_lines + 1):
        lines = _balanced(words, k)
        if lines and max(map(len, lines)) <= width:
            return "\n".join(lines)
        if lines and (best is None or max(map(len, lines)) < max(map(len, best))):
            best = lines
    return "\n".join(best) if best else text


def _balanced(words, k):
    """Split words into k lines with the longest line as short as possible."""
    n = len(words)
    if n < k:
        return None
    width = lambda i, j: sum(len(w) for w in words[i:j]) + (j - i - 1)
    memo = {}

    def go(i, k):                                                     # (longest line, breaks) for words[i:] in k lines
        if (i, k) not in memo:
            memo[(i, k)] = ((width(i, n), [n]) if k == 1 else
                            min(((max(width(i, j), go(j, k - 1)[0]), [j] + go(j, k - 1)[1])
                                 for j in range(i + 1, n - k + 2)), key=lambda r: r[0]))
        return memo[(i, k)]

    cuts, i, out = go(0, k)[1], 0, []
    for j in cuts:
        out.append(" ".join(words[i:j]))
        i = j
    return out


def srt(cues):
    ts = lambda t: f"{int(t // 3600):02}:{int(t % 3600 // 60):02}:{int(t % 60):02},{int(round(t % 1 * 1000)) % 1000:03}"
    return "\n".join(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n{c['text']}\n" for i, c in enumerate(cues, 1))


def _cursor_at(moves, t):
    """Same as remotion/src/track.ts cursorAt: cubic ease-in-out along each move, resting between moves."""
    if not moves:
        return None
    rest = moves[0]["from"]
    for m in moves:
        if t < m["t0"]:
            return rest
        if t < m["t1"]:
            u = (t - m["t0"]) / (m["t1"] - m["t0"])
            e = 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2
            return {"x": m["from"]["x"] + (m["to"]["x"] - m["from"]["x"]) * e,
                    "y": m["from"]["y"] + (m["to"]["y"] - m["from"]["y"]) * e}
        rest = m["to"]
    return rest


def about_subjects(executed, b, placed, tl, run_dir, fps, find_box, sub=lambda x: x):
    """R267 round 2 (C2, W3, K3, K5, G13): each step's `about`, the things its line is about that no label, mark or
    click target covers (a row, a list, a pane, a result, the whole visual), as [{step, t0, t1, box, what}] in edit s
    and frame px. An item's target is found like a mark's (find_box: a fixed `box`, OCR `match`, `match_to`,
    `include`), or "appears": what the step's action brought up (pipeline.edit.appear), from its result. It counts from
    its `at_word` (the line's start without one; the result for "appears") to the end of the line, or to the end of
    `until_word`. The camera frames it (a beat), captions keep off it (hard), and check_captions and the overlay
    check test against it."""
    out = []
    for step, s in executed:
        n = placed.get(step["id"])
        if not n:
            continue
        meta = timing.of(n)
        bts = [tuple(x) for x in n.get("beats", [])]
        end = n["start"] + n["length"]
        for i, a in enumerate(step.get("about") or []):
            tgt, what = a["target"], a.get("what", "")
            t0 = n["start"]
            if a.get("at_word"):
                w = mk.word_time(meta, sub(a["at_word"]), a.get("occurrence", 1))
                if w is None:
                    tl.warnings.append(f"{step['id']}: about {what!r}: its at_word {a['at_word']!r} isn't in the line")
                    continue
                t0 = n["start"] + shifted(w, bts)
            t1 = end
            if a.get("until_word"):
                r = mk.release_time(meta, sub(a.get("at_word") or meta["words"][0]["word"]), a.get("occurrence", 1),
                                    until=sub(a["until_word"]))
                if r is None:
                    tl.warnings.append(f"{step['id']}: about {what!r}: its until_word {a['until_word']!r} isn't in "
                                       "the line after its at_word; it counts to the line's end")
                t1 = end if r is None else n["start"] + shifted(r, bts)
            if tgt == "appears":
                if "act" not in s or "result" not in s:
                    tl.warnings.append(f"{step['id']}: about {what!r} 'appears' needs an action and its result")
                    continue
                box, how = appear.appeared(run_dir, s["act"] - 0.15, s["result"] + 1.0, fps)
                t0 = max(t0, tl.to_edit_near(s["result"]))
            else:
                box, how = find_box(step["id"], "about", tgt, t0, added=True)
            if box is None:
                tl.warnings.append(f"{step['id']}: no box for {what or 'what its line is about'} ({how}); the "
                                   "camera can't frame it and captions can't keep off it")
                continue
            pad = a.get("pad_px", 6)
            out.append({"step": step["id"], "t0": round(t0, 4), "t1": round(max(t0, t1), 4), "what": what,
                        "box": [round(v, 1) for v in (box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)],
                        **({"room": True} if a.get("room") else {})})   # R357: framed, not a subject (G13)
    return out


PRESS_BOX_MAX = (700, 140)          # a drag's element framed whole up to this size (px); past it, the press point
PRESS_BOX_MIN = 20                  # and at least this each way (a 12 px corner handle, a 11 px slider: the square)


def press_boxes(events, css_px):
    """Each drag's element as it took hold of it, in frame px: the run log's first cursor_arrive of the step with a box
    (the runner's drag logs the source element there; its action's box spans the press and the drop). P4 (Tableau Map
    round 1, 00:52: a mark added after the take on a click, `of: action`, fell back to a 44 px square on the press
    point, "Prov" of State/Province, while the log held the whole menu item, 248 x 27): a click's element too, the box
    its `action` event logs (a live gesture's events aside)."""
    out = {}
    for e in events:
        if not e.get("target_css_box") or (e.get("detail") or {}).get("gesture"):
            continue
        if e["phase"] == "cursor_arrive" and e.get("action") == "drag":
            out.setdefault(e["step_id"], css_px(e["target_css_box"]))
        elif e["phase"] == "action" and e.get("action") != "drag":
            out.setdefault(e["step_id"], css_px(e["target_css_box"]))
    return out


def drag_mark_box(box, press, r):
    """(box, where) for an action mark the take didn't draw on a drag: the element it took hold of when it isn't over
    PRESS_BOX_MAX (Redshift round 1, N9: a 44 px square beside iata's name, on the press point, read as no mark of
    iata at all; David: "draw a rectangle around iata, then click and drag"), else a square of r on the press point
    (S3 p3.37's and Redshift p3.28's visual corner handles are 12 px, Section A p2.16's slider 11 px tall)."""
    w, h = (box[2] - box[0], box[3] - box[1]) if box else (0, 0)
    if box and PRESS_BOX_MIN <= min(w, h) and w <= PRESS_BOX_MAX[0] and h <= PRESS_BOX_MAX[1]:
        return [round(v, 1) for v in box], "round the element it takes hold of"
    return [press["x"] - r, press["y"] - r, press["x"] + r, press["y"] + r], "on the press point"


BRIDGED = ("account name",)        # R127: blurred for the whole video, so its sightings at one place are one blur


def bridge_masks(masks, patterns=BRIDGED):
    """R127: a pattern blurred for the whole video, seen at the same place in spans that OCR split (Redshift's header
    label: 1 to 24 s and 200 to 757 s of the recording, lost under a dialog's dimmed page between; the camera kept it
    out of frame there, a bare cut at the whole screen didn't), is one blur from its first sighting to its last. The
    merged ids are kept in "bridged" (tools/bare_video.blurs_complete reads them)."""
    out, first = [], {}
    for m in masks:
        k = (m["why"], tuple(round(v / 8) for v in m["box"])) if m["why"] in patterns else None
        if k in first:
            b = first[k]
            b["t0"], b["t1"] = min(b["t0"], m["t0"]), max(b["t1"], m["t1"])
            b.setdefault("bridged", []).append(m["id"])
            continue
        if k:
            first[k] = m = dict(m)
        out.append(m)
    return out


def about_beats(abouts):
    """The camera's beats for what the lines are about: one beat for a step's abouts that start together, on their
    union, held to the latest end. Two beats at one moment made two shots a frame apart: Row Level's chart and the room
    beside it (R357) jumped 193 px in one frame at 05:06.6 (round 11's first plan)."""
    out = {}
    for a_ in abouts:
        k = (a_["step"], a_["t0"])
        if k in out:
            g = out[k]
            g["box"] = cam._union([g["box"], tuple(a_["box"])])
            g["until"] = max(g["until"], a_["t1"])
        else:
            out[k] = {"step": a_["step"], "t": a_["t0"], "box": tuple(a_["box"]), "about": True, "until": a_["t1"]}
    return list(out.values())


def about_keep_out(abouts, W, H):
    """C2, C4 (round 2b): about_subjects' boxes as caption keep-outs, (t0, t1, box[, "padded"]). A big one (over
    RESULT_SOFT_AREA of the frame, the share keep_clear's line spans and check_captions call a region: the whole chart)
    is a beat the camera frames inside title-safe and carries its own pad, so it keeps only that (SOFT_CLEAR_PX): 16 px
    more kept Athena p3.09's chart, its frame at y 873, clear to y 897, and sent a two-line cue (from y 888) to a
    four-line one at the side. A small one (a row) keeps keep_clear's 16 px, which covers check_captions' 8."""
    big = lambda b: (b[2] - b[0]) * (b[3] - b[1]) > RESULT_SOFT_AREA * W * H
    return [(a["t0"], a["t1"], a["box"], *(("padded",) if big(a["box"]) else ())) for a in abouts
            if not a.get("room")]                         # R357: room framed for overlays isn't kept clear (Fable 2b B2)


def sentence_starts(placed):
    """Each placed line's span and the edit times its sentences start: [(t0, t1, [starts])] (checks' reading)."""
    from pipeline.edit import checks
    return [(n["start"], n["start"] + n["length"], [round(t, 4) for t in checks.sentence_starts(n)])
            for n in placed.values()]


def tight_levels(beats, tight, reads=frozenset()):
    """Tight spots (R42, R156): every beat of a step with zoom.max (tight: {step: zoom.max}) asks for that zoom (a mark
    on small text may ask for more, R283): its marks and click target, and its `about` and `whole` too, which were
    added after this ran and so asked for the rest level (Athena's round 3: 2x out to 1.35x for the renamed tab's
    `about`, back in to 2x for the next rename, 00:13:35; p3.10's field list at 1.35x, not its step's 1.6x, 00:11:17;
    p3.16's one-code list, 2x out to 1.35x, 00:12:01). Not K5's way back to rest as a dialog closes (`rest`).
    reads (R336): the steps with zoom.read; their beats are `read` too, added after the wholes were merged or not."""
    for bt in beats:
        if bt["step"] in tight and not bt.get("rest"):
            bt["level"] = max(tight[bt["step"]], bt.get("level") or 0)
        if bt["step"] in reads:
            bt["read"] = True


ZOOM_ON_SLACK = 0.01                # a zoom.on box this close under its level is at it (the camera rounds to 0.01x)


def zoom_on_reach(step, z, W, H):
    """R625 (V05B, X05/CAP): a step's `zoom.on` box against the level it asks for: the shot frames the box in
    title-safe (camera._fit), so a box too big for the safe area at that level (zoom.on.level, else the step's
    zoom.max; never past the camera's cap, which R42 warns of) is framed wider than asked, silently. 05-B's 960 x 540
    boxes at 2.0x gave 1.544x, and twelve named terms read under 20 px. A box that asks for no level is framed to fit
    by design: not judged. Returns the warning, or None."""
    zon = (step.get("zoom") or {}).get("on")
    if not zon or not zon.get("box") or not z.get("enabled", True):
        return None
    ask = zon.get("level") or (step.get("zoom") or {}).get("max")
    if not ask:
        return None
    b = zon["box"]
    want = min(cam.cap_of(z), ask)
    fit = cam._fit(b, z, W, H)
    if fit >= want - ZOOM_ON_SLACK:
        return None
    mL, mT, mR, mB = cam.margins(z)
    if z.get("safe_px"):
        mw, mh = (W - mL - mR) / want, (H - mT - mB) / want
    else:
        mw, mh = W / want - mL - mR, H / want - mT - mB
    return (f"{step['id']}: its zoom.on box ({b[2] - b[0]:.0f} x {b[3] - b[1]:.0f}) fits the title-safe area only at "
            f"{fit:.2f}x, not the {want:.2f}x it asks for: a box within {int(mw)} x {int(mh)} reaches it (R625, V05B)")


MARK_EARLY_MIN_S = 0.5             # K3, R281: a mark's beat this much after its sentence's start comes at the start
RING_S = 0.65                       # R295: a click target counts this long after its click (its ring)


def early_mark_beats(mark_beats, beats, layers, clicks, sents, pan_s, claimed=frozenset()):
    """K3, R281 (Athena's round 3 at 00:09:37, S3's NP4 at 00:06:26): a sentence that names a place ("In the Data
    pane, notice the weather dataset is the one selected.") has the place its mark is drawn on in view from the
    sentence's start, not only from the moment the cursor sets off to draw it, 2 to 4 s later, with the pane off the
    frame until then. Only where nothing else claims the camera from the sentence's start to the mark: no other beat
    from the move on, no click from a second before it (its ring), and no other mark up as the camera would move (it
    waits for that one to fade, as the mark's own beat does). A mark in a dialog framed whole isn't moved: the
    dialog's own beat frames it as it opens. The sentence is the one the drawing's middle falls in (its word's; a
    drawing that sets off just before its sentence starts belongs to that sentence: Redshift p2.39, drawn from
    417.09 s, its sentence from 417.21 s), and the move never sets off while another step's box still counts (its
    `until`: an about to its line's end, a dialog until it closes, a ring, a mark). claimed (R336): steps whose own
    shot (zoom.read with zoom.on) is read first, so the camera stays on it until the mark's own beat ("The tab now reads
    Postgres, and so does the dataset in the Data pane"). Returns [(beat, seconds early)]."""
    out = []
    for bt, ly in mark_beats:
        if bt.get("whole") or bt["step"] in claimed:
            continue
        mid = (ly["draw0"] + ly["draw1"]) / 2
        sent = next((ss for t0, t1, ss in sents if t0 - 1e-6 <= mid < t1), None)
        s0 = max((x for x in sent or [] if x <= mid + 1e-6), default=None)
        if s0 is None:
            continue
        up = [o["fade0"] for o in layers if o is not ly and o["draw0"] < s0 <= o["fade1"] + 1e-6]
        t = max([s0] + [u + pan_s for u in up])
        while True:                                       # Fable's review: p2.38's about counted to 414.65 s
            busy = [o["until"] for o in beats if o.get("step") != bt["step"] and o.get("until") is not None
                    and o["t"] <= t - pan_s + 1e-6 < o["until"] - 1e-6]
            if not busy:
                break
            t = max(busy) + pan_s
        t = round(t, 4)
        if t > bt["t"] - MARK_EARLY_MIN_S:
            continue
        if any(o is not bt and t - pan_s - 1e-6 <= o["t"] < bt["t"] for o in beats):
            continue
        if any(t - pan_s - 1.0 <= c["t"] < bt["t"] for c in clicks):
            continue
        out.append(({k: v for k, v in bt.items() if k != "t"} | {"t": t}, bt["t"] - t))
    return out


def line_subjects(executed, placed, beats, abouts, wholes, targets, results, layers, tight, stroke):
    """R295 (Fable's review of the zoom-out fix): what each line of a step at the rest zoom is about, for the camera
    to test a tight hold against as the line starts (camera.plan_shots ends the hold where the closer view doesn't
    hold it). Its about, whole and click target; failing those, what its marks sit in: the last thing a click brought
    up (Athena p3.08, "Look at mid-February ...": the chart p3.07's click redrew) or a dialog round them (Redshift
    p1.08: the connection box, panned whole). A line with only its marks is tested on nothing more (they are its
    beats). Returns beats {step, t (just before the step's first beat or its line's start), box, test: True}."""
    inside = lambda o, b: o[0] - 12 <= b[0] and o[1] - 12 <= b[1] and b[2] <= o[2] + 12 and b[3] <= o[3] + 12
    union = lambda bs: (min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs))
    out = []
    for step, _ in executed:
        sid, n = step["id"], placed.get(step["id"])
        if not n or sid in tight:
            continue
        boxes = ([tuple(a["box"]) for a in abouts if a["step"] == sid and not a.get("room")] + [tuple(w["box"]) for w in wholes
                 if w["step"] == sid] + ([tuple(targets[sid])] if sid in targets else []))
        marks = [(b_[0] - stroke, b_[1] - stroke, b_[2] + stroke, b_[3] + stroke)   # job K1 (R108 S2): a mark's
                 for b_ in (mark_need_box(ly) for ly in layers           # framed part where it has a frame_box
                            if ly["step"] == sid and not ly.get("path"))]
        if not boxes and marks:
            m = union(marks)
            last = max((r for r in results if r["t0"] <= n["start"] + 1e-6), key=lambda r: r["t0"], default=None)
            holders = ([last] if last and inside(last["box"], m) else []) + \
                      [w for w in wholes if w["t0"] - 1e-6 <= n["start"] <= w["t1"] and inside(w["box"], m)]
            if holders:
                boxes = [tuple(max(holders, key=lambda h: h["t0"])["box"])]
        if not boxes:
            continue
        first = min([bt["t"] for bt in beats if bt["step"] == sid] + [n["start"]])
        out.append({"step": sid, "t": round(first - 1e-3, 4), "box": union(boxes), "test": True})
    return out


def whole_subjects(executed, doc_order, b, placed, tl, run_dir, fps, z, find_box, W, H, page_top=0, found=None):
    """R123: each step's `whole`, the thing its line refers to that must be shown whole (a dialog, panel or menu), as
    {step, t0, t1, box} in edit s and frame px. `target: "appears"` measures what the step's action opened from the
    take's frames (pipeline.edit.appear), shown from its result until `until_step` acts (the click that closes it;
    the next step that acts by default); it is measured again just before each later step in that window acts, and
    the boxes are joined, so a dialog that grows or gives way to another is framed whole. Any other target is found
    like a mark's (a fixed box, OCR), shown through the line, or through until_step's line. An until_step the take
    skipped (only_if) gives way to the next step that ran.

    K14 (R450; edit_settings zoom.dialogs "auto", pipeline.edit.dialogs): `found` adds the dialogs the take shows a
    click opening on steps with no `whole`, and a `whole` without a `fit` gets the verdict: whole when its text reads at
    the phone floor framed whole (zooming out if need be), else its title strip, which each beat inside it joins when
    the two still read together ("top", "dialog", "read_level" on the entry)."""
    k14 = z.get("dialogs") == "auto"
    found = found or {}
    order = [step["id"] for step, _ in executed]
    kinds = {step["id"]: step["action"]["type"] for step, _ in executed}
    acts = lambda x: kinds.get(x) not in (None, "none") and "act" in b.get(x, {})   # a line-only step has no events
    out = []
    for i, (step, s) in enumerate(executed):
        w = step.get("whole") or found.get(step["id"])
        if not w:
            continue
        sid, appears = step["id"], w["target"] == "appears"
        until = w.get("until_step")
        if until and until not in order:
            k = doc_order.index(until) if until in doc_order else len(doc_order)
            later = [x for x in order[i + 1:] if doc_order.index(x) > k]
            tl.notes.append(f"{sid}: whole's until_step {until} didn't run; until {later[0] if later else 'the next step that acts'}")
            until = later[0] if later else None
        if not until:
            until = next((x for x in order[i + 1:] if acts(x)), order[-1]) if appears else sid
        su = b.get(until, {})
        n, nu = placed.get(sid), placed.get(until)
        if appears:
            if "act" not in s or "result" not in s:
                tl.warnings.append(f"{sid}: whole 'appears' needs an action and its result; left out")
                continue
            nxt = next((b[x] for x in order[i + 1:] if "move" in b.get(x, {}) or "act" in b.get(x, {})), None)
            after = min(nxt.get("move", nxt.get("act", s["result"] + 1.5)), s["result"] + 3.0) if nxt \
                else s["result"] + 1.5
            box, how = appear.appeared(run_dir, s["act"] - 0.15, after, fps)
            u = order.index(until)
            for x in order[i + 2:u + 1] if box else []:              # again before each later step acts in it
                bx = b.get(x, {})
                if "move" in bx or "act" in bx:
                    more, _ = appear.appeared(run_dir, s["act"] - 0.15, bx.get("move", bx.get("act", 0) - 0.15), fps)
                    if more and more != box:
                        box = (min(box[0], more[0]), min(box[1], more[1]), max(box[2], more[2]), max(box[3], more[3]))
                        how += f", grown by {x}"
            t0 = tl.to_edit_near(s["result"])                        # framed whole as it appears; the camera
            t0 = max(t0, tl.to_edit_near(s["act"]) + z["pan_s"] + 0.05)  # sets off only after the click has landed
                                                          # (round 6's p2.37, after a drop; round 2's S3 p3.04 and
                                                          # p1.05, whose click targets the pan moved half out of view)
        else:
            t_word = None
            if w.get("at_word") and n:                               # from a word of its line, not its start (04-A
                at = mk.word_time(timing.of(n), w["at_word"], w.get("occurrence", 1))   # round 2, David 2026-11-09:
                if at is None:                                       # in on the pill through "Continuous means
                    tl.warnings.append(f"{sid}: whole's at_word {w['at_word']!r} isn't in its line; from its start")
                else:                                                # unbroken", out for the axis box)
                    t_word = n["start"] + shifted(at, [tuple(x) for x in n.get("beats", [])])
            box, how = find_box(sid, "whole", w["target"], t_word if t_word is not None else n["start"]) if n                 else (None, None)                                    # (Fable 5.2's second review, 6a: looked for
            t0 = n["start"] if n else None                           # by its word, where it is on screen)
            if w.get("from") == "result" and "result" in s:          # what the action brings up (a page it opens,
                t0 = tl.to_edit_near(s["result"])                     # R157), not the line's start
                if "act" in s:                                        # and, as for appears, the camera sets off only
                    t0 = max(t0, tl.to_edit_near(s["act"]) + z["pan_s"] + 0.05)   # after the click has landed (K10;
                    # Table round 3's p2.09: a box whole from the result panned the brush out of view mid-click)
                if t_word is not None:                               # 6b: both set, the later (the click's guard
                    t0 = max(t0, t_word)                             # stands)
            elif t_word is not None:
                t0 = t_word
        if box is None or t0 is None:
            tl.warnings.append(f"{sid}: no box for what its line refers to ({how}); the camera can't frame it whole")
            continue
        if acts(until) and until != sid:
            t1 = tl.to_edit_near(su["act"])                         # the click that closes it
        else:
            t1 = nu["start"] + nu["length"] if nu else t0
        pad = w.get("pad_px", 8)                                 # inside the recording's frame: its pad can't be
        top = page_top if box[1] >= page_top - 0.5 else 0        # (nor over the page's top, for a dialog in the page:
        box = (max(0, box[0] - pad), max(top, box[1] - pad), min(W, box[2] + pad), min(H, box[3] + pad))   # framed
        # R269 keeps the view below it; Fable 2b #2, Athena p2.07's box read as cut off by its own pad)
        # past the edge (round 2: S3 p3.16's dialog read as cut off by 5 px)
        # R125: a dialog that fits at the rest level is framed whole there. One that doesn't is framed at its own
        # size when its lines treat it as a whole (fit "own": the Windows Open dialog); otherwise the camera keeps the
        # rest level and pans to what the lines name inside it (fit "pan", the default: the Create dataset box), and
        # only the captions keep off it. fit "zoom" (R157): the camera zooms out until the whole box is in title-safe
        # (both charts after Fit to width, the dashboard as it opens)
        level = cam._fit(box, z, W, H)
        mode = w.get("fit", "pan") if level < z["level"] - 1e-6 else "whole"
        top = None
        drawn = after if appears else (s["result"] + 1.0 if "result" in s else None)   # the dialog fully drawn
        if k14 and w.get("auto") and drawn is not None:           # K14: whole if it reads on a phone, else its top
                                                                  # (only the dialogs found in the take: a hand-set
                                                                  # whole may be a menu or a pane, Fable's K14 #5)
            v = dialogs.verdict(dialogs.words_in(run_dir, drawn, box, fps), box, z, W, H)
            if v["whole"]:
                mode = v["fit"]
            else:
                top = {"top": True, "dialog": box, "read_level": v["read_level"]}
                box, mode = v["box"], "whole"
            tl.notes.append(f"{sid}: {v['why']}")
        framed = mode != "pan"
        out.append({"step": sid, "t0": round(t0, 4), "t1": round(max(t0, t1), 4), "box": box, "fit": mode,
                    "framed": framed, "what": w.get("what", ""), "align": w.get("align"),
                    "until": until if acts(until) and until != sid else None,   # the step whose click closes it
                    "shown": round(min(t0, tl.to_edit_near(s["result"])), 4) if appears else round(t0, 4),
                    **({"last": True} if w.get("last") else {}),   # R610: the body's last camera move (camera.last_move)
                    **(top or {})})
        # (shown: on screen from its result, before the camera has framed it: captions keep off it from then, round
        # 2's S3 p2.05, whose top-centre caption sat 2.7 s on the Edit date format box while the camera set off)
        if framed:
            tl.notes.append(f"{sid}: shown whole from {t0:.2f}s to {t1:.2f}s, box {tuple(round(v) for v in box)} "
                            f"from {how}" + (" at its own size (R125)" if mode == "own" else " (R123)"))
        else:
            tl.notes.append(f"{sid}: {w.get('what', 'what it opened')} ({tuple(round(v) for v in box)}, from {how}) "
                            f"would need {level:.2f}x to show whole; the camera stays at {z['level']}x and pans to "
                            "what the lines name (R125)")
    return out


WHOLE_INSIDE = 0.5                  # a beat this much inside a whole's box is the whole's own (a dialog's button)


def swallowed_beat(w, bt, u, z, W, H):
    """R479 (Dashboard round 2: a `whole` tried on the map's two lines took in p2.09's click target, the bar chart's
    whole scene, so the shot went to full frame and the lines' own marks and beats were lost in it): a beat of another
    step, mostly outside the whole's box, that the whole's union pulls further out than the whole alone needs. Returns
    the plan warning, or None. The union stands (R123 keeps both in view); the warning says why the shot widened."""
    if bt["step"] == w["step"]:
        return None
    b, wb = bt["box"], w["box"]
    area = lambda x: max(0.0, x[2] - x[0]) * max(0.0, x[3] - x[1])
    inside = area((max(b[0], wb[0]), max(b[1], wb[1]), min(b[2], wb[2]), min(b[3], wb[3])))
    if inside >= WHOLE_INSIDE * area(b):
        return None
    own, both = cam._fit(wb, z, W, H), cam._fit(u, z, W, H)
    if both >= own - 0.01:
        return None
    return (f"{w['step']}: its whole ({w.get('what') or 'what its line refers to'}) takes in {bt['step']}'s beat "
            f"{tuple(round(v) for v in b)}, mostly outside it, so the shot widens from {own:.2f}x to {both:.2f}x and "
            "holds both (R479: a whole over several lines swallows their own beats; end it with until_step, or "
            "frame the lines' marks instead)")


RESULT_MAX_AREA = 0.4               # C2: an action's result over this share of the frame is a new page, not a region
RESULT_SOFT_AREA = 0.15             # and over this share a region, kept clear where it can be (as a big target is)


def result_subjects(executed, placed, tl, run_dir, fps, W, H, skip=(), b_=None):
    """C2, K5 (round 2's S3 p2.02, p2.05, p3.20: captions sat on the row, the box and the heat map a click brought up,
    as the line said so; Argon's verify): what each step's action brought up (pipeline.edit.appear), from its result
    to the end of its line, as [{step, t0, t1, box, soft?}] in edit s and frame px. Captions keep off it; the camera
    doesn't frame it (a whole or an `about` does that where a line needs it). A result over RESULT_MAX_AREA of the
    frame is a new page (K2 frames it full), one over RESULT_SOFT_AREA soft; skip: steps whose `about` measures its
    result already. b_: the steps' logged times, so the after-frame stops before the next step moves."""
    out, b_ = [], b_ or {}
    order = [step["id"] for step, _ in executed]
    for step, s in executed:
        n = placed.get(step["id"])
        if not n or step["id"] in skip or "act" not in s or "result" not in s \
                or step.get("action", {}).get("type") in (None, "none"):   # a line-only step carries the last
            continue                                                         # action's times (S3 p3.38 at 3x)
        t0, t1 = tl.to_edit_near(s["result"]), n["start"] + n["length"]
        if t1 - t0 < 0.2:                                 # the line is over by the time it has finished changing
            continue
        t0 = min(t0, tl.to_edit_near(s.get("shows", s["result"])))   # kept clear from its first change, not the last
        # (round 2b, S3 p2.05: a top-centre cue sat on the Edit date format box's title for 2.7 s, from the box's
        # opening to its contents loaded), through the camera of that frame. Not from the click: keep_clear places it
        # by its first moment's camera, and a click's own zoom put Athena p2.10's menu over the whole bottom row
        nxt = next((b_[x] for x in order[order.index(step["id"]) + 1:] if "move" in b_.get(x, {}) or "act" in b_.get(x, {})),
                   None)                                  # its after-frame stops before the next step moves (Fable 2b
        after = min(s["result"] + 1.0, nxt.get("move", nxt.get("act", 1e9)) - 0.15) if nxt else s["result"] + 1.0   # #9)
        box, _ = appear.appeared(run_dir, s["act"] - 0.15, max(after, s["result"]), fps)
        if box is None or (box[2] - box[0]) * (box[3] - box[1]) > RESULT_MAX_AREA * W * H:
            continue
        out.append({"step": step["id"], "t0": round(t0, 4), "t1": round(t1, 4), "box": [round(v, 1) for v in box],
                    **({"soft": True} if (box[2] - box[0]) * (box[3] - box[1]) > RESULT_SOFT_AREA * W * H else {})})
    return out                                            # (soft: a region, kept clear where it can be, as a big
                                                          # target is; Fable 2b #3, Athena p3.23's shifted sheet)


def arrows_for_small(moves, steps, ms, W, H, notes, px_per_css=1.0):
    """R121: a rectangle drawn live on a small target (an icon: a pencil, a radio button, a caret) reads better as an
    arrow. The logged gesture is redrawn in the same time: the travel ends at the arrow's tail instead of the
    rectangle's corner, the drag becomes the arrow's stroke, and the cursor backs off the tip as for any arrow
    (marks.retreat_px) when the next move leaves it room. `marks.kind_auto.arrow_max_px` is the largest target side
    that becomes an arrow; a step's mark with `kind_locked` keeps its kind."""
    auto = ms.get("kind_auto")
    if not auto:
        return moves
    out = sorted(moves, key=lambda m: m["t0"])
    for i, mv in enumerate(out):
        if not (mv.get("live") and mv.get("gesture") == "rect"):
            continue
        app = next((m for m in reversed(out[:i]) if m["step"] == mv["step"] and m.get("gesture") == "approach"
                    and m.get("mark") == mv.get("mark")), None)
        marks = steps.get(mv["step"], {}).get("marks", [])
        spec = marks[mv["mark"]] if isinstance(mv.get("mark"), int) and mv["mark"] < len(marks) else {}
        if app is None or spec.get("kind_locked"):
            continue
        p = ms["rect_pad_px"] * px_per_css                 # the runner pads in CSS px
        a, c = app["to"], mv["to"]
        box = (min(a["x"], c["x"]) + p, min(a["y"], c["y"]) + p, max(a["x"], c["x"]) - p, max(a["y"], c["y"]) - p)
        if max(box[2] - box[0], box[3] - box[1]) > auto["arrow_max_px"]:
            continue
        tail, head = mk.arrow_points(box, W, H, ms)
        app["to"] = {"x": round(tail[0], 1), "y": round(tail[1], 1)}
        mv["to"], mv["gesture"] = {"x": round(head[0], 1), "y": round(head[1], 1)}, "arrow"
        nxt = next((m for m in out[i + 1:] if m["t0"] >= mv["t1"]), None)
        if ms.get("retreat_px") and (nxt is None or nxt["t0"] >= mv["t1"] + 0.6):
            k = ms["retreat_px"] / max(1.0, ((tail[0] - head[0]) ** 2 + (tail[1] - head[1]) ** 2) ** 0.5)
            back = (head[0] + (tail[0] - head[0]) * k, head[1] + (tail[1] - head[1]) * k)
            out.append({"step": mv["step"], "t0": round(mv["t1"] + 0.2, 4), "t1": round(mv["t1"] + 0.55, 4),
                        "to": {"x": round(back[0], 1), "y": round(back[1], 1)}, "gesture": "retreat",
                        "mark": mv["mark"], "live": True})
        notes.append(f"{mv['step']}: the live mark on a {box[2] - box[0]:.0f}x{box[3] - box[1]:.0f} px target is "
                     "drawn as an arrow (R121)")
    return sorted(out, key=lambda m: m["t0"])


def _overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def same_across(act, fps, prev, seg, min_pct):
    """True when the picture is the same on both sides of the cut into clip seg: from the last frame shown before it
    (a clip's last, a freeze's own) to seg's first, no frame change reaches min_pct (activity, R25). act: per-frame
    activity, act[i] the change from frame i to i + 1. The same frame on both sides (a freeze that plays on) is the
    same. A cut back in the recording, or one whose frames run past what act measured, is not judged: False, so it
    stays a cut the camera may change on, as before (Fable's R108 review)."""
    a = round(prev["src_t"] * fps) if prev["type"] == "hold" else round(prev["src_out"] * fps) - 1
    b = round(seg["src_in"] * fps)
    if b == a:
        return True
    if b < a or a < 0 or b > len(act):
        return False
    return float(act[a:b].max()) < min_pct


def added_marks_guard(doc, lines, sub):
    """R258: a mark the take never made (`added`) is placed in the edit from a fixed frame-px box or an OCR match, on
    its own layer. The planner pairs a step's marks with the take's measurements by their place in its list (logged
    boxes, live drawings, R128's click mark, the line's mark times), so an added mark goes after every mark the take
    made, and the plan stops (not a warning: a re-worded line or a mark slipped into the list would otherwise place
    a mark wrongly or drop it) on one that doesn't, that names a locator or `of` (the runner's), that has no box or
    match, that fades in screen space (an overview mark drifts off its target when the camera moves), or whose
    at_word or until_word isn't in its line. A `from` (an arrow between two things) is checked on every mark: an arrow
    the edit draws. Returns the problems, [] when there are none."""
    out = []
    earlier = {}
    for step in doc["steps"]:
        ms_ = step.get("marks") or []
        line = voiced_line(lines, step)
        meta = timing.of(line) if line else None
        seen_added = False
        kind = (step.get("action") or {}).get("type")
        nar = step.get("narration") or {}
        cw = (nar.get("click_word") or "").lower()
        rc = step.get("repeat_choice")                    # R374: a repeat's choice goes unmarked when the step before
        first = earlier.get(rc) or {}                     # it that it names made the same choice, marked: a click on
        fa = first.get("action") or {}                    # the same word, a hover on the same locator (Fable, R108)
        same = cw == ((first.get("narration") or {}).get("click_word") or "").lower() if kind == "click" else \
            (fa.get("target") or {}).get("locator") == ((step.get("action") or {}).get("target") or {}).get("locator")
        repeats = bool(first and fa.get("type") == kind and first.get("marks") and same)
        if rc and not repeats:
            out.append(f"{step['id']}: its repeat_choice {rc!r} isn't an earlier {kind} step making the same choice, "
                       "marked (R374: a choice goes unmarked only where it was shown marked before)")
        earlier[step["id"]] = step
        own = [k for k in step.get("not_pointed") or {}   # P1, P6 (round 2, Athena 13): a click target is always
               if kind == "click" and cw and (            # pointed out; where the take can't draw its mark, an added
                   # one does, so a waiver on it is refused
                   k.lower() == cw or any(k.lower() == l.lower() and cw in l.lower() for l in nar.get("labels") or []))]
        held = (step.get("live_marks") is False and not ms_ and   # R499 (Fable, R108): an added mark of an EARLIER
                any(m.get("until_click") == step["id"] and m.get("added")   # step held until this click, and this
                    for s_ in earlier.values() if s_ is not step for m in s_.get("marks") or []))   # step draws none
        if own and not any(m.get("added") for m in ms_) and not repeats and not held:   # R499: an earlier step's
                                                          # mark held until this click is this click's mark
            out.append(f"{step['id']}: its not_pointed names its own click target {own[0]!r}; give it an added mark "
                       "(R258) instead")
        for i, m in enumerate(ms_):
            where = f"{step['id']} mark {i} ({m['kind']} on {m['at_word']!r})"
            t = m["target"]
            if m.get("drag_arrow"):                       # DAVID_NOTES s5: a drag's curved arrow is the edit's own
                if m["kind"] != "arrow" or not m.get("added"):   # arrow from the drag's source to its target
                    out.append(f"{where}: drag_arrow is for an added arrow (R258), source to target")
                if kind != "drag":
                    out.append(f"{where}: drag_arrow on a step that isn't a drag")
                if m.get("bend") is not None and (isinstance(m["bend"], bool) or not isinstance(m["bend"], (int, float))
                                                  or not -0.5 <= m["bend"] <= 0.5):
                    out.append(f"{where}: bend {m['bend']!r} is not a number from -0.5 to 0.5")
            elif m.get("at_drop"):
                out.append(f"{where}: at_drop is for a drag_arrow (R607)")
            if m.get("from") is not None:
                if m["kind"] != "arrow":
                    out.append(f"{where}: `from` is for an arrow (it gives the arrow's tail)")
                if t.get("of") or t.get("overlay"):
                    out.append(f"{where}: `from` on a mark the runner draws live, or on an overlay; the edit draws "
                               "only its own arrows between two things")
            if not m.get("added"):
                if seen_added:
                    out.append(f"{where}: comes after an added mark; added marks go at the end of the step's list, "
                               "after every mark the take made (R258: the take's measurements pair by place)")
                continue
            seen_added = True
            if t.get("locator") or t.get("of"):
                out.append(f"{where}: an added mark has a locator or `of`; those are the take's (R258: a fixed box "
                           "or an OCR match)")
            if t.get("overlay"):
                out.append(f"{where}: an added mark on an overlay; `added` is for marks on the screen")
            elif not t.get("box") and not t.get("match"):
                out.append(f"{where}: an added mark has no box (a fixed frame-px box, or a match to find by OCR)")
            if m.get("style") == "fade":
                out.append(f"{where}: an added mark is drawn (style draw), not an overview fade, which sits in "
                           "screen space and drifts off its target when the camera moves")
            if meta is None:
                out.append(f"{where}: its step has no voiced line to time it by")
                continue
            if mk.word_time(meta, sub(m["at_word"]), m.get("occurrence", 1)) is None:
                out.append(f"{where}: its at_word isn't in the line")
            elif m.get("until_word") and mk.release_time(meta, sub(m["at_word"]), m.get("occurrence", 1),
                                                         sub(m["until_word"])) is None:
                out.append(f"{where}: its until_word {m['until_word']!r} isn't in the line after its at_word")
    return out


def click_mark_timing(s, g, name_off, c, ms, pace):
    """R128: when a click target's live mark is drawn, held, released and clicked in the edit, from the line's own
    words. The mark is up through the lead-in and released as the target is named; the click lands
    pacing.click_after_name_s later (R23), so the confirming clause plays over the result (R24). The recorded gesture
    keeps its shape and pace (approach, draw); the hold is the edit's: marks.hold_s when the lead-in allows, longer
    when the lead-in is longer (the pointer sets off on the cue word, R23), and no shorter than marks.click_hold_min_s
    on a short line, where the gesture then starts before the line. s: the step's beats; g: the mark's recorded legs
    (source s); name_off, c: the name and cue words in the line (s, beats included). Returns (hold_s, after_s, cut_s):
    the hold between the shape's completion and the release, the click's delay after the name, and how much of the
    recorded hold (still footage) the edit cuts to fit."""
    hold_s = ms["hold_s"]
    floor = ms.get("click_hold_min_s", hold_s)
    gesture = g["draw1"] - g["approach0"]                 # the approach and the draw, as recorded
    lead = name_off - c                                   # from the cue word to the name
    if lead >= gesture + hold_s:
        hold = lead - gesture                             # the pointer sets off on the cue word (R23)
    elif name_off >= gesture + hold_s:
        hold = hold_s                                     # the gesture starts within the line, before the cue word
    else:
        hold = max(floor, name_off - gesture)             # a short line: the gesture starts with the line, or before it
    after = pace.get("click_after_name_s", 0.35)
    avail = s["act"] - g["draw1"]                         # the recorded hold, move and pause before the click
    hold = max(floor, min(hold, avail - after))           # no longer than the recording allows; below the floor a
    return hold, after, avail - (hold + after)            # freeze fills in (cut < 0)


ARROW_DIRS = [(math.cos(k * math.pi / 4), math.sin(k * math.pi / 4)) for k in range(8)]
ARROW_CLEAR_GAIN = 0.08             # P3: an arrow leaves the centre's side only for one this much clearer
HEAD_NEAR_LEVELS = 10               # P3: a head's surroundings count as busy this far off the area's background
SMALL_TARGET_PX = 40                # P4: on a target this small a diagonal head meets its corner, which its row or
CORNER_COST = 0.05                  # column neighbours share, so a side square to it costs this much less


def arrow_side(img, box, W, H, ms, length=None):
    """P3, P4 (round 1's S3 10: the arrow for the tab's caret came from the frame's centre, over the + tab beside it,
    so it read as pointing at +): of eight sides, the one whose head and shaft cross the least on screen, measured on
    the frame (img: H x W x 3) as the share of pixels off the region's median brightness, the target box left out,
    plus the share round the head that differs from the area's background by HEAD_NEAR_LEVELS (round 2's S3 10 again:
    the + tab's light grey fill sat under the shaft's 25-level test, so a head on it scored clear and the arrow stayed).
    On a target under SMALL_TARGET_PX a diagonal side costs CORNER_COST more: its head meets a corner the neighbours
    share (the upper left, by "Sheet 8"), where a square side's meets the middle of an edge. The side facing the
    frame's centre wins near-ties, and a side that leaves the frame is never taken. Returns ((dx, dy) the arrow comes
    from, its score, the centre side's score)."""
    import numpy as np
    lum = img.mean(axis=2)
    gap, r = ms["arrow_gap_px"], max(6, ms.get("head_px", 22) // 2)
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    cd = (W / 2 - cx, H / 2 - cy)
    n = max(1e-6, math.hypot(*cd))
    cd = (cd[0] / n, cd[1] / n)
    bg = float(np.median(lum[int(max(0, box[1] - 80)):int(min(H, box[3] + 80)),
                             int(max(0, box[0] - 80)):int(min(W, box[2] + 80))]))
    ring = lum[int(max(0, box[1] - gap - 4)):int(min(H, box[3] + gap + 4)),   # what the target itself sits on (S3
               int(max(0, box[0] - gap - 4)):int(min(W, box[2] + gap + 4))].copy()   # p3.22's grey Color row): not a
    ring[int(box[1] - max(0, box[1] - gap - 4)):int(box[3] - max(0, box[1] - gap - 4)),   # neighbour
         int(box[0] - max(0, box[0] - gap - 4)):int(box[2] - max(0, box[0] - gap - 4))] = np.nan
    own = float(np.nanmedian(ring)) if np.isfinite(ring).any() else bg

    def off(x, y, rad):
        """The pixels of a square of half-side rad at (x, y), the target and its gap left out, flattened."""
        x0, y0, x1, y1 = int(max(0, x - rad)), int(max(0, y - rad)), int(min(W, x + rad)), int(min(H, y + rad))
        patch = lum[y0:y1, x0:x1].copy()
        bx0, by0 = int(max(x0, box[0] - gap)) - x0, int(max(y0, box[1] - gap)) - y0   # the target itself
        bx1, by1 = int(min(x1, box[2] + gap)) - x0, int(min(y1, box[3] + gap)) - y0   # doesn't count
        if bx1 > bx0 and by1 > by0:
            patch[max(0, by0):by1, max(0, bx0):bx1] = np.nan
        v = patch.ravel()
        return v[~np.isnan(v)]

    def score(d):
        tail, head = mk.arrow_points(box, W, H, ms, length=length, direction=d)
        if not all(0 <= p[0] <= W and 0 <= p[1] <= H for p in (tail, head)):
            return float("inf")
        v = np.concatenate([off(head[0] + (tail[0] - head[0]) * k / 5, head[1] + (tail[1] - head[1]) * k / 5, r)
                            for k in range(6)])       # the head and the shaft, sampled toward the tail
        shaft = float((np.abs(v - np.median(v)) > 25).mean()) if v.size else 0.0
        h = off(head[0], head[1], 2 * r)              # what the head would sit on or beside, off both the area's
        near = (np.abs(h - bg) > HEAD_NEAR_LEVELS) & (np.abs(h - own) > HEAD_NEAR_LEVELS)   # and the target's own
        return shaft + (float(near.mean()) if h.size else 0.0)                               # background

    small = min(box[2] - box[0], box[3] - box[1]) < SMALL_TARGET_PX
    corner = lambda d: CORNER_COST if small and min(abs(d[0]), abs(d[1])) > 0.3 else 0.0
    centre = score(cd) + corner(cd)
    best = min([(score(d) + 0.03 * (1 - (d[0] * cd[0] + d[1] * cd[1])) / 2 + corner(d), d) for d in ARROW_DIRS]
               + [(centre, cd)], key=lambda x: x[0])
    return best[1], best[0], centre


APPROACH_MIN_S = 0.3                # R128, P6: a live mark's approach, shortened on still footage, keeps this much
DRAW_MIN_S = 0.5                    # and its drawing this much
LATE_MAX_S = 1.0                    # P6 over R128: a release later than this after the name is a warning (W2)


def r128_cuts(s, g, name_off, c, ms, pace, still):
    """R128 with P6 (round 2: thirteen of Athena's click marks were drawn during the line before). The edit hold of a
    click target's live mark comes from the line (click_mark_timing); the recorded still footage it leaves out, in
    source s, cheapest first: the pointer at rest on the target before the click (its hover lit, the same picture:
    Athena's "flights" waited 3.5 s there, which held the mark 5.2 s), the middle of a slow move to the target (drawn
    short), and R128's own, the hold after the shape. When the gesture (approach and draw) and the hold still come
    before the line's start, the approach is shortened on still footage (to APPROACH_MIN_S, its idle at the corner
    cut). What is left over is `late`: the gesture starts with its own line (P6 wins) and the release follows the name
    by `early`. still(a, b): no picture change between a and b. None when the recorded hold isn't still (R128 not
    applied). Returns {hold, after, chunks: [(a, b)] cut, freeze: (at, s) or None, cut_g, early, late, anchor}: the
    anchor is the cue word's edit offset in the step's footage, as the planner's a_off reads it."""
    hold, after, cut = click_mark_timing(s, g, name_off, c, ms, pace)
    k0 = g["draw1"] + max(1.0 / 30, min(0.1, s["click_move"] - g["draw1"] - 0.02))   # on the finished shape, before
    # the pointer sets off (Athena's p2.28 left the same instant), never on the shape's last frame itself: a freeze
    # there puts the drawn shape's end after it (to_edit_near), so the hold came out 0.19 s short
    if not still(k0, s["click_move"] - 0.02):
        return None
    arrive = s.get("arrive")
    cands = []
    if arrive is not None and s["act"] - 0.1 > arrive + 0.15:
        cands.append((arrive + 0.15, s["act"] - 0.1))
    if arrive is not None and arrive - s["click_move"] > 1.0:
        cands.append((s["click_move"] + 0.35, arrive - 0.45))
    cands.append((k0, s["click_move"] - 0.02))
    chunks, freeze = [], None
    if cut < 0:
        freeze = (k0, -cut)                               # the recording is short: a freeze fills in
    else:
        left = cut
        for a, b in cands:                                # the still part of each, from its start (Athena's p2.30:
            take = min(left, b - a)                       # one frame of change 0.2 s before the click had thrown
            while take > 1e-3 and a != k0 and not still(a, a + take):   # out its whole 3.3 s wait)
                take -= 0.1
            if take > 1e-3:
                chunks.append((round(a, 4), round(a + take, 4)))
                left -= take
        hold += left                                      # what can't be cut plays: the mark is held through it
    early, cut_g = g["draw1"] - g["approach0"] + hold - name_off, 0.0
    a1 = g.get("approach1")
    if early > 1e-3 and a1 is not None:                   # P6: the gesture starts before the line; shorten it
        comp = []
        if a1 - g["approach0"] > APPROACH_MIN_S + 0.05:
            comp.append((g["approach0"] + 0.05, g["approach0"] + 0.05 + (a1 - g["approach0"] - APPROACH_MIN_S)))
        if g["draw0"] - a1 > 0.06:
            comp.append((a1 + 0.02, g["draw0"] - 0.02))
        if g["draw1"] - g["draw0"] > DRAW_MIN_S + 0.1:  # and the drawing itself, drawn faster (Fable r2 #7)
            comp.append((g["draw0"] + 0.05, g["draw0"] + 0.05 + (g["draw1"] - g["draw0"] - DRAW_MIN_S)))
        for a, b in comp:
            take = min(early - cut_g, b - a)
            while take > 1e-3 and not still(a, a + take):
                take -= 0.1
            if take > 1e-3:
                chunks.append((round(a, 4), round(a + take, 4)))
                cut_g += take
    early -= cut_g
    late = early > 1.0 / 30
    anchor = g["approach0"] + c if late else g["draw1"] - cut_g + hold - (name_off - c)
    return {"hold": hold, "after": after, "chunks": sorted(chunks), "freeze": freeze, "cut_g": cut_g,
            "early": max(0.0, early), "late": late, "anchor": anchor}


def highlights(want, layers, ms, tl, card_in=()):
    """R122, R142: the highlighter, David's spotlight dim, for a large region (a whole pane, one side of a dialog).
    Everything but the region darkens (his measured 0.58 brightness) with a slow linear fade in, holds while the region
    is discussed (R50: to the end of its sentence, or until_word) and lifts. Two highlights close together are one dim
    whose lit region moves (his swaps, 0.24 to 0.52 s); the dim lifts before the next mark is drawn, faster if it must
    (R51: one mark at a time). want: [{step, t_name, t_release, box}] in edit time and frame px; layers: the marks
    already placed; card_in: the edit times chapter cards come in (R272), which the dim lifts before as it does before
    a mark. Returns the highlight layers (kind 'highlight', style 'dim'), in source space like the Epic Pen marks, so
    they follow the camera."""
    hs = ms.get("highlight") or {}
    fin, swap, fout = hs.get("fade_in_s", 1.0), hs.get("swap_s", 0.3), hs.get("fade_out_s", 1.3)
    fout_min, gap, pad = hs.get("fade_out_min_s", 0.4), hs.get("swap_gap_s", 2.5), hs.get("pad_px", 6)
    others = [o for o in layers if o["kind"] != "highlight"]
    out = []
    for h in sorted(want, key=lambda h: h["t_name"]):
        d0 = h["t_name"] + ms["after_name_s"]
        prev = out[-1] if out else None
        if prev and d0 < prev["draw1"]:                   # named while the last one still fades in: it waits, or the
            tl.notes.append(f"{h['step']}: highlight at {d0:.2f}s waits {prev['draw1'] - d0:.2f}s for the last "
                            "one's fade-in")              # two dims would stack (Fable, round 5)
            d0 = prev["draw1"]
        b = h["box"]
        ly = {"step": h["step"], "kind": "highlight", "style": "dim",
              "from": {"x": round(b[0] - pad, 1), "y": round(b[1] - pad, 1)},
              "to": {"x": round(b[2] + pad, 1), "y": round(b[3] + pad, 1)},
              "draw0": round(d0, 4), "draw1": round(d0 + fin, 4),
              "fade0": round(max(d0 + fin + ms["hold_s"], (h["t_release"] or 0) + ms["release_after_s"]), 4)}
        if h.get("extra"):                                # more lit regions (P2, round 2: names too fast for a mark
            ly["extra"] = [{"from": {"x": round(e[0] - pad, 1), "y": round(e[1] - pad, 1)},   # each)
                           "to": {"x": round(e[2] + pad, 1), "y": round(e[3] + pad, 1)}} for e in h["extra"]]
        if h.get("added"):                                # R258: placed in the edit, on its own Premiere tracks
            ly["added"] = True
        if h.get("zoom_min"):                             # stage 3 (05-C p2.11): the zoom its lit text needs (K7)
            ly["zoom_min"] = h["zoom_min"]
        between = prev is not None and (any(prev["draw0"] < o["draw0"] < d0 for o in others)
                                        or any(prev["draw0"] < t < d0 for t in card_in))   # nor a card (Fable, R108)
        if prev and not between and d0 <= prev["fade0"] + gap:   # the dim stays up; the lit region moves (never
            prev["fade0"] = prev["fade1"] = ly["draw0"]           # across a mark drawn between them, R51)
            ly["swap_from"] = {"from": prev["from"], "to": prev["to"]}
            ly["draw1"] = round(d0 + swap, 4)
            tl.notes.append(f"{h['step']}: highlight moves from the last one at {d0:.2f}s (a swap, {swap:.2f}s)")
        out.append(ly)
    for ly in out:
        if "fade1" in ly:                                 # swapped out: the next one carries the dim on
            continue
        f = fout                                          # R51: the dim lifts before the next mark is drawn, one
        nxt = min([o["draw0"] for o in others            # drawn during it included, faster if it must; a chapter
                   if ly["draw0"] < o["draw0"] < ly["fade0"] + fout]   # card's entrance too (R272: no mark on screen
                  + [t for t in card_in if ly["draw0"] < t < ly["fade0"] + fout], default=None)   # under a card)
        if nxt is not None:
            f = max(fout_min, min(fout, nxt - ly["fade0"]))
            fade0 = min(ly["fade0"], nxt - f)
            if fade0 < ly["draw1"]:                       # too soon even for the fastest lift: it overlaps the mark
                tl.warnings.append(f"{ly['step']}: a mark is drawn at {nxt:.2f}s, before the highlighter is fully up; "
                                   "it lifts from there over the mark (R51, one at a time)")
                fade0 = ly["draw1"]
            ly["fade0"] = round(fade0, 4)
        ly["fade1"] = round(ly["fade0"] + f, 4)
        tl.notes.append(f"{ly['step']}: highlighter up {ly['draw0']:.2f}-{ly['fade1']:.2f}s (R142)")
    for ly in out:                                        # a swapped-out one ends where the next starts
        ly.setdefault("fade1", ly["fade0"])
    return out


def redraw_gesture(moves, mv, layer, a, c):
    """A live mark's shape drawn elsewhere in the edit (the footage under its gesture is still): the gesture mv and its
    layer go from a to c, the approach before it ends at a, the move after it leaves from c."""
    old_a, old_c = dict(mv["from"]), dict(mv["to"])
    new_a, new_c = {"x": round(a[0], 1), "y": round(a[1], 1)}, {"x": round(c[0], 1), "y": round(c[1], 1)}
    same = lambda p, q: abs(p["x"] - q["x"]) < 0.6 and abs(p["y"] - q["y"]) < 0.6
    for o in moves:
        if o is not mv and o["step"] == mv["step"] and same(o["to"], old_a) and o["t1"] <= mv["t0"] + 1e-3:
            o["to"] = dict(new_a)
        if o is not mv and o["step"] == mv["step"] and same(o["from"], old_c) and o["t0"] >= mv["t1"] - 1e-3:
            o["from"] = dict(new_c)
    mv["from"], mv["to"] = new_a, new_c
    layer["from"], layer["to"] = dict(new_a), dict(new_c)


def merge_boxes(boxes, near):
    """Boxes that touch or come within near px of each other joined, so a highlight's lit regions never overlap (the
    dim's even-odd fill would darken where two meet). Keeps the first box's place first."""
    out = [list(b) for b in boxes]
    joined = True
    while joined:
        joined = False
        for i in range(len(out)):
            for j in range(i + 1, len(out)):
                a, b = out[i], out[j]
                if a[0] - near <= b[2] and b[0] - near <= a[2] and a[1] - near <= b[3] and b[1] - near <= a[3]:
                    out[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    del out[j]
                    joined = True
                    break
            if joined:
                break
    return [tuple(b) for b in out]


def clamp_mark(ly, W, H, inset):
    """Keep a mark's points (a rectangle's corners, an arrow's tail and head, an overview arrow's stops) inside the
    recording's frame by inset px, so no stroke is drawn off it at any zoom (the view stops at the frame's edge).
    True when a point moved."""
    moved = False
    for p in [ly.get("from"), ly.get("to")] + [q for k in ly.get("path") or [] for q in (k.get("from"), k.get("to"))]:
        if not p:
            continue
        x, y = min(max(p["x"], inset), W - inset), min(max(p["y"], inset), H - inset)
        if (x, y) != (p["x"], p["y"]):
            p["x"], p["y"], moved = round(x, 1), round(y, 1), True
    return moved


def clamp_page_top(ly, page_top, stroke):
    """R269 with K3 (Fable 2b #2): a mark on something in the page whose pad reaches over the page's top line (by up
    to camera.PAGE_TOP_SLACK) is drawn with its top inside the page, so a zoomed view that starts at the page's top
    shows the whole stroke (Athena p3.29's rect lost 7 of its 10 screen px at 2x). A mark up in the browser's own bars
    (a tab, R84) is left alone. True when a point moved."""
    lo, moved = page_top + stroke, False                 # (the whole stroke, as clamp_mark: Fable 2b r2 N2)
    for p in (ly.get("from"), ly.get("to")):
        if p and page_top - cam.PAGE_TOP_SLACK - stroke <= p["y"] < lo:
            p["y"], moved = round(lo, 1), True
    return moved


def mark_drawn_box(ly):
    """A mark layer's box as drawn, (x0, y0, x1, y1) from its from/to corners (a rect's pad included)."""
    a, c = ly["from"], ly["to"]
    return (min(a["x"], c["x"]), min(a["y"], c["y"]), max(a["x"], c["x"]), max(a["y"], c["y"]))


def mark_need_box(ly):
    """job K1 (R108 review of frame_box, S1 to S3): what the camera must show of a mark layer: a rect's
    frame_box (the part framed on purpose, the rest running off the view; fit_frame_boxes cuts it to the drawn
    box), else the box as drawn. One definition for the beat, the camera's guards, line_subjects and the lit-text
    zoom."""
    fb = ly.get("frame_box")
    return tuple(float(v) for v in fb) if fb else mark_drawn_box(ly)


def fit_frame_boxes(layers, steps_by, tl):
    """job K1 (R108 review of frame_box, S4 to S6), after the clamps (and again after P3's planner shift): each
    layer's frame_box cut to its box as drawn (clamp_mark, clamp_page_top and clear_strokes move the drawn corners,
    not frame_box), so it never asks the camera, or R123, for more than is drawn. One reversed, leaving under 1 px
    of the drawn box, not four numbers or on a mark that isn't a rect is dropped with a warning: the camera then
    frames the whole mark, as without the key, and R123 tests it. steps_by: the steps the take ran (id: step); a
    step's frame_box that reached no layer and wasn't dropped here (a live mark the take drew, a highlight, a mark
    left out with its own warning) is warned about too."""
    dropped = {}
    for ly in layers:
        fb = ly.get("frame_box")
        if fb is None:
            continue
        why = None
        if ly["kind"] != "rect" or "from" not in ly or "to" not in ly:
            why = (f"is for a rect mark, not a {ly['kind']}" if ly["kind"] != "rect"
                   else "is on a rect with no corners")
        else:
            try:                                          # (the schema asks four numbers; a direct caller may not)
                x0, y0, x1, y1 = (float(v) for v in fb)
            except (TypeError, ValueError):
                x0 = None
                why = f"{fb!r} isn't four numbers"
            if x0 is not None:
                d = mark_drawn_box(ly)
                cut = (max(x0, d[0]), max(y0, d[1]), min(x1, d[2]), min(y1, d[3]))
                if not (x0 < x1 and y0 < y1):
                    why = f"{[x0, y0, x1, y1]} has its corners reversed"
                elif cut[2] - cut[0] < 1 or cut[3] - cut[1] < 1:
                    why = f"{[x0, y0, x1, y1]} leaves under 1 px of the box as drawn {[round(v, 1) for v in d]}"
                elif cut != (x0, y0, x1, y1):
                    ly["frame_box"] = [round(v, 1) for v in cut]
                    tl.notes.append(f"{ly['step']}: its rect's frame_box cut to the box as drawn: "
                                    f"{ly['frame_box']} (job K1)")
        if why:
            del ly["frame_box"]
            dropped[ly["step"]] = dropped.get(ly["step"], 0) + 1
            tl.warnings.append(f"{ly['step']}: frame_box {why}; dropped, the camera frames the whole mark (job K1)")
    for sid, st_ in steps_by.items():
        want_ = sum(1 for m in st_.get("marks") or [] if m.get("frame_box"))
        got_ = sum(1 for ly in layers if ly["step"] == sid and ly.get("frame_box"))
        if want_ > got_ + dropped.get(sid, 0):
            tl.warnings.append(f"{sid}: {want_ - got_ - dropped.get(sid, 0)} of its marks' frame_box reached no "
                               "layer (a live mark, a highlight, or a mark left out: see its other warnings): the "
                               "camera frames the whole mark (job K1)")


def xyxy(b):
    """A composition's box ({x, y, w, h}, frame px, as remotion/src/overlays/kit.tsx has it) or a corner list, as
    (x0, y0, x1, y1)."""
    return (b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]) if isinstance(b, dict) else tuple(b)


WIPE_TYPES = ("String", "Date", "Decimal", "Integer")    # remotion/src/overlays/DataWipe.tsx TYPE_W's keys


def layer_problems(o):
    """What a composition can't draw in an overlay entry's props, found before planning (the props come from an
    exercise's make_overlays.py with no schema; the compositions throw on the same at render): a data wipe's type
    outside WIPE_TYPES or a row whose length isn't the columns'; a count-up without a number or a unit."""
    props, out = o.get("props") or {}, []
    if o.get("layout") == "data_wipe":
        cols = props.get("columns") or []
        if not cols:
            out.append("a data wipe with no columns")
        for c in cols:
            for side in ("before", "after"):
                if c.get(side) not in WIPE_TYPES:
                    out.append(f"column {c.get('name')!r} {side} type {c.get(side)!r} (only {', '.join(WIPE_TYPES)})")
        for j, r in enumerate(props.get("rows") or [], 1):
            for side in ("before", "after"):
                if len(r.get(side) or []) != len(cols):
                    out.append(f"row {j} has {len(r.get(side) or [])} {side} values for {len(cols)} columns")
    elif o.get("layout") == "count_up":
        v = props.get("value")
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            out.append(f"count-up value {v!r} is not a number")
        if not props.get("unit"):
            out.append("count-up without a unit")
    return out


def plan_overlays(path, placed, ms, sub, tl, doc=None):
    """R134, R138: the overlay plan's compositions (ChapterCard, TermChip, ChoicePanel, WordBuild, MapPins, ...) from
    exercises/<ex>/overlays.json, timed to the spoken words like a step's overlay card (R80). Each entry: id, layout
    (the composition), line (a line id) and at_word (it starts on that word), then until_word (in that line, or in
    until_line) or hold_s, else it holds to the end of the at_word's sentence; exit_s (default 0.5) is added for its
    way out. items: [{text, at_word, line?}] appear on their words. box (screen px) is where it sits (captions keep
    off it) as the compositions take it, {x, y, w, h}; variant dark, light or auto (R140, decided once the camera is
    planned); props pass through to the composition, a prop named <name>_at_word becoming <name>_at, the word's
    time, and one named <name>_until_word becoming <name>_until, the end of that word after <name>_at_word's
    (ChoicePanel's chosen_until_word: the outline's release; without one it goes on the next option's word,
    checks.release_outlines); an item's until_word becomes its until. doc: the manifest already read (the overlay
    round's, review_keep_out). Returns the layers for plan.overlays."""
    if doc is None and not path.exists():
        return []
    doc = doc if doc is not None else json.loads(path.read_text(encoding="utf-8"))
    norm_boxes(doc.get("overlays", []))                  # build 4a, item 8: boxes in order on load
    by_line = {n["line_id"]: n for n in placed.values()}
    metas = {}

    def meta_of(n):
        if n["key"] not in metas:
            metas[n["key"]] = timing.of(n)
        return metas[n["key"]]

    def word_at(line_id, word, end=False, occurrence=1, after=None):
        """Edit time of a word's start (or end) in a placed line, beats included; None if not found. after: (word,
        occurrence) in the same line that the search starts from (an until_word comes after its at_word)."""
        n = by_line.get(line_id)
        if not n:
            return None
        meta = meta_of(n)
        if end:
            text = meta["display_text"]
            pos = -1
            if after:
                for _ in range(after[1]):
                    pos = text.find(sub(after[0]), pos + 1)
                if pos < 0:
                    return None
            for _ in range(occurrence):
                pos = text.find(sub(word), pos + 1)
            last = pos + len(sub(word)) - 1
            w = next((x["end"] for x in meta["words"] if pos >= 0 and x["char"][0] <= last < x["char"][1]), None)
        else:
            w = mk.word_time(meta, sub(word), occurrence)
        return None if w is None else n["start"] + shifted(w, [tuple(x) for x in n.get("beats", [])])

    out = []
    for o in doc.get("overlays", []):
        if o.get("enabled") is False:
            continue
        bad = layer_problems(o)
        if bad:
            raise SystemExit(f"overlay {o['id']!r} ({o.get('layout')}): " + "; ".join(bad))
        t0 = word_at(o["line"], o["at_word"], occurrence=o.get("occurrence", 1))
        if t0 is None:
            tl.warnings.append(f"overlay {o['id']!r}: line {o['line']!r} not in the edit, or word {o['at_word']!r} "
                               "not in it; left out")
            continue
        t0 += o.get("offset_s", 0.0)
        if o.get("hold_s") is not None:
            end = t0 + o["hold_s"]
        elif o.get("until_word"):
            same = o.get("until_line", o["line"]) == o["line"]
            end = word_at(o.get("until_line", o["line"]), o["until_word"], end=True,
                          after=(o["at_word"], o.get("occurrence", 1)) if same else None)
        else:                                          # the end of the at_word's sentence (R50's default)
            n = by_line[o["line"]]
            r = mk.release_time(meta_of(n), sub(o["at_word"]), o.get("occurrence", 1))
            end = None if r is None else n["start"] + shifted(r, [tuple(x) for x in n.get("beats", [])])
        if end is None or end <= t0:
            tl.warnings.append(f"overlay {o['id']!r}: no end found (until {o.get('until_word')!r}); held 3 s")
            end = t0 + 3.0
        items = []
        for it in o.get("items", []):
            ta = word_at(it.get("line", o["line"]), it["at_word"], occurrence=it.get("occurrence", 1)) \
                if it.get("at_word") else t0
            if ta is None:
                tl.warnings.append(f"overlay {o['id']!r}: item word {it.get('at_word')!r} not found; shown from the "
                                   "start")
                ta = t0
            item = {**{k: v for k, v in it.items() if k not in ("at_word", "line", "occurrence", "until_word")},
                    "text": sub(it.get("text", "")), "at": round(ta, 4)}
            if it.get("until_word"):                   # an item that leaves early (a map label): its word's end
                same = it.get("until_line", it.get("line", o["line"])) == it.get("line", o["line"])
                tu = word_at(it.get("until_line", it.get("line", o["line"])), it["until_word"], end=True,
                             after=(it["at_word"], it.get("occurrence", 1)) if same and it.get("at_word") else None)
                if tu is not None:
                    item["until"] = round(tu, 4)
            items.append(item)
        first = min((it["at"] for it in items), default=t0)
        if first < t0:                                 # an item spoken before the overlay's word: it starts there
            tl.notes.append(f"overlay {o['id']!r}: starts {t0 - first:.2f}s early, on its first item")
            t0 = first
        props = dict(o.get("props") or {})
        given = dict(props)
        for k in [k for k in props if k.endswith("_at_word")]:   # e.g. meaning_at_word -> meaning_at (edit time),
            ta = word_at(props.pop(k[:-len("_word")] + "_line", None) or o["line"], props.pop(k))   # in <name>_at_line
            # when the word comes in a later line (round 2b: Athena's AT05, its outline on "Direct query" in p2.03)
            if ta is None:
                tl.warnings.append(f"overlay {o['id']!r}: {k} not found in the line; left at the start")
            props[k[:-len("_word")]] = round(ta if ta is not None else t0, 4)
        for k in [k for k in props if k.endswith("_until_word")]:   # chosen_until_word -> chosen_until: the end of
            frm = given.get(k[:-len("_until_word")] + "_at_word")    # that word, after its <name>_at_word (R267
            tu = word_at(o["line"], props.pop(k), end=True, after=(frm, 1) if frm else None)   # round 2: T6)
            if tu is None:
                tl.warnings.append(f"overlay {o['id']!r}: {k} not found in the line after its _at_word; left out")
            else:
                props[k[:-len("_word")]] = round(tu, 4)
        layer = {**props, "id": o["id"], "step": by_line[o["line"]]["step"], "layout": o["layout"],
                 "t0": round(t0, 4), "t1": round(end + ms.get("overlay_tail_s", 0.2) + o.get("exit_s", 0.5), 4),
                 "exit_s": o.get("exit_s", 0.5),        # the way out, as R185's reading time counts it
                 "items": items, "highlights": [], "variant": o.get("variant", "auto"), "plan_overlay": True}
        if o.get("box"):
            layer["box"] = o["box"]
        if o.get("stands_in"):                      # R675 (7): the step whose click opens the window it stands
            layer["stands_in"] = o["stands_in"]     # in for (stand_in_cards times it to that click)
        out.append(layer)
        tl.notes.append(f"overlay {o['id']!r} ({o['layout']}) {layer['t0']:.2f}-{layer['t1']:.2f}s, "
                        f"{len(items)} item(s)")
    out.sort(key=lambda x: x["t0"])
    for a, b in zip(out, out[1:]):                     # one overlay at a time (the plan's section 3)
        if b["t0"] < a["t1"]:
            tl.warnings.append(f"overlay {b['id']!r} starts at {b['t0']:.2f}s while {a['id']!r} is up (to "
                               f"{a['t1']:.2f}s): one at a time")
    return out


def correction_spans(run_dir, segs, tl=None):
    """R173: recording flaws covered with a clean picture of the same place (a correction layer, as David would build
    a correction sequence in Premiere). runs/<id>/corrections.json lists them in source terms: {"corrections": [{id,
    why, box: [x0, y0, x1, y1] (source px), src_t0, src_t1 (seconds: the flaw's first frame to the frame after its
    last), plate: a frame-sized PNG in the run folder (the clean picture, in source px)}]}. Each becomes the edit
    spans where the timeline shows those source frames, played or held (a freeze of a flawed frame is covered for as
    long as it holds): [{id, why, box, plate, t0, t1}] in edit seconds, drawn over the recording and under the
    cursor and marks, so it follows the camera."""
    p = Path(run_dir) / "corrections.json"
    if not p.exists():
        return []
    fps = tl.fps if tl is not None and getattr(tl, "fps", None) else 30.0
    out = []
    for c in json.loads(p.read_text(encoding="utf-8")).get("corrections", []):
        # the flaw as raw frames k0..k1 (inclusive): "frames", else the seconds' frames (a half-frame margin each side)
        k0, k1 = c.get("frames") or (round(c["src_t0"] * fps + 0.5), round(c["src_t1"] * fps - 0.5))
        frames = []                                       # edit frames that show raw k0..k1, worked out as the
        for s in segs:                                    # renderers place them (Fable, round 7): a clip from
            n_a = round(s["t"] * fps)                     # round(t * fps), its media from round(src_in * fps)
            if s["type"] == "clip":
                n_b = round((s["t"] + s["dur"]) * fps) + round((s.get("tail_s") or 0.0) * fps)   # a transition's
                i0, sp = round(s["src_in"] * fps), s["speed"]                                     # tail shows on
                lo = n_a + math.ceil((k0 - i0) / sp - 1e-9)
                hi = n_a + (k1 + 1 - i0) if sp == 1 else n_a + math.ceil((k1 + 1 - i0) / sp)
                lo, hi = max(lo, n_a), min(hi, n_b)       # [lo, hi): a sped-up piece gets a frame's margin
                if hi > lo:
                    frames.append([lo, hi])
            elif k0 <= round(s.get("src_t", -1.0) * fps) <= k1:   # a freeze of a flawed frame, for as long as it holds
                frames.append([n_a, round((s["t"] + s["dur"]) * fps)])
        frames.sort()
        merged = []
        for a, b in frames:                               # pieces that touch are one correction
            if merged and a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for i, (a, b) in enumerate(merged):
            out.append({"id": c["id"] + (f"_{i + 1}" if len(merged) > 1 else ""), "why": c["why"], "box": c["box"],
                        "plate": c["plate"], "t0": round(a / fps, 6), "t1": round(b / fps, 6),
                        "frames": [a, b]})                # edit frames [a, b): Premiere and the proxy alike
        if tl is not None:
            tl.notes.append(f"correction {c['id']} (R173): raw frames {k0}-{k1} in {len(merged)} span(s) of the edit, "
                            + ", ".join(f"frames {a}-{b - 1}" for a, b in merged))
    return out


# R322 (VIDEO_RULES P11): on a held frame the drawn pointer holds still; its move to the next target starts once the
# live picture resumes (round 1c's correction at 05:40: it swept from Select to the dialog's title over the frozen
# click picture in 0.5 s, which David took for a player glitch)
STILL_PX = 2.0                # P11's tolerance: easing and rounding, nothing a viewer sees as a move
DELAY_FLOOR_S = 0.25          # a delayed move squeezed in before the next click or move never takes under 0.25 s (the
DELAY_MAX_PX_S = 2000.0       # runner's shortest move is 0.4 s, R128's re-timed ones 0.3 s; shorter reads as a jump)
                              # nor goes faster than 2000 px/s, R128's cap for the moves it re-times
DELAY_GAP_S = 0.05            # and arrives this long before them, as marks.lay_out and R128 leave
SHAPE_DONE_S = 0.25           # a step's move to its click sets off this long after its mark's shape is complete (R128's
                              # and the lead-in's re-timing below): a drawing moved later keeps it
DRAWS = ("rect", "arrow")     # the gestures that draw a mark (R49): the mark itself, never delayed on its own


def held_spans(segs, corrections=(), fps=30.0):
    """R322, P11: where the picture is held, in edit seconds: each freeze (a hold segment: a beat, a click ring's hold,
    a line that outlasts its footage, a title card) and each correction (R173: a still plate over its box while the
    flawed frames play under it). [(t0, t1, what, box)], box None for the whole frame. Spans that overlap or touch
    (within half a frame) are one, the whole frame if either is."""
    raw = [(s["t"], s["t"] + s["dur"], "title card" if s.get("card") else "freeze", None)
           for s in segs if s["type"] == "hold" and s["dur"] > 1e-3]
    raw += [(c["t0"], c["t1"], f"correction {c['id']}", tuple(c["box"])) for c in corrections or []]
    out = []
    for a, b, what, box in sorted(raw, key=lambda x: (x[0], x[1])):
        if out and a <= out[-1][1] + 0.5 / fps:
            a0, b0, w0, x0 = out[-1]
            u = None if x0 is None or box is None else (min(x0[0], box[0]), min(x0[1], box[1]),
                                                          max(x0[2], box[2]), max(x0[3], box[3]))
            out[-1] = (a0, max(b0, b), w0 if what == w0 else f"{w0} and {what}", u)
        else:
            out.append((a, b, what, box))
    return out


def _along(m, t):
    """Where the move m alone has the pointer at time t (track.ts's cubic ease, clamped to the move)."""
    u = min(1.0, max(0.0, (t - m["t0"]) / max(1e-9, m["t1"] - m["t0"])))
    e = 4 * u ** 3 if u < 0.5 else 1 - (-2 * u + 2) ** 3 / 2
    return (m["from"]["x"] + (m["to"]["x"] - m["from"]["x"]) * e, m["from"]["y"] + (m["to"]["y"] - m["from"]["y"]) * e)


def seg_box(p, q, box):
    """True when the straight line from p to q passes through box (x0, y0, x1, y1): Liang-Barsky clipping."""
    lo, hi = 0.0, 1.0
    for d, b0, b1, s in ((q[0] - p[0], box[0], box[2], p[0]), (q[1] - p[1], box[1], box[3], p[1])):
        if abs(d) < 1e-9:
            if not b0 <= s <= b1:
                return False
            continue
        u0, u1 = sorted(((b0 - s) / d, (b1 - s) / d))
        lo, hi = max(lo, u0), min(hi, u1)
        if lo > hi:
            return False
    return True


def draws_here(moves, i, a, b):
    """R49 with P11: the pointer drawing a mark is the mark, not a move to the next target, so it is never delayed:
    a drawing gesture, and the approach into or the retreat out of a drawing that shows during the held span [a, b)
    (a mark drawn on a line's freeze, T5). An approach whose drawing comes after the span is a move to the next target
    (05:40's)."""
    m = moves[i]
    g = m.get("gesture")
    if g in DRAWS:
        return True
    j = i + 1 if g == "approach" else i - 1 if g == "retreat" else None
    if j is None or not 0 <= j < len(moves):
        return False
    d = moves[j]
    return d.get("gesture") in DRAWS and d["step"] == m["step"] and d["t0"] < b and d["t1"] > a


def moves_on_held(m, a, b, box):
    """True when the move m carries the pointer more than STILL_PX during [a, b) where box (None: the whole frame)
    covers it: the stretch of its straight path it travels then passes through the box."""
    lo, hi = max(a, m["t0"]), min(b, m["t1"])
    if hi <= lo:
        return False
    p, q = _along(m, lo), _along(m, hi)
    return math.dist(p, q) > STILL_PX and (box is None or seg_box(p, q, box))


def _next_click(clicks, m, t0):
    """The first click a move set off at t0 must arrive before: any after its original start, except one on its own
    starting point that comes before t0 (the click it leaves from, as 05:40's Select)."""
    at_from = lambda c: math.dist((c["at"]["x"], c["at"]["y"]), (m["from"]["x"], m["from"]["y"])) <= STILL_PX
    return min((c["t"] for c in clicks if c["t"] > m["t0"] + 1e-6 and not (c["t"] <= t0 + 1e-6 and at_from(c))),
               default=math.inf)


def _shift_drawing(moves, j, shift, clicks, layers, ms):
    """Move the mark drawn by moves[j] (an edit-drawn rect or arrow, with its retreat) and its layer `shift` s later,
    for the approach before it. Its hold keeps its end unless that leaves it under the house minimum. Returns None, or
    why it can't move (nothing is changed then)."""
    dr = moves[j]
    if dr.get("live"):
        return "its mark is drawn by the take itself (live), which the footage under it follows"
    ly = next((x for x in layers if x["step"] == dr["step"] and x["kind"] == dr["gesture"] and not x.get("live")
               and abs(x["draw0"] - dr["t0"]) < 2e-3 and abs(x["draw1"] - dr["t1"]) < 2e-3), None)
    if ly is None:
        return "no mark layer matches its drawing"
    k = j + 1 if j + 1 < len(moves) and moves[j + 1].get("gesture") == "retreat" and moves[j + 1]["step"] == dr["step"] \
        else j
    end = moves[k]["t1"] + shift
    after = moves[k + 1] if k + 1 < len(moves) else None
    if after:                                             # the step's own move on (to its click) sets off once the
        own_move = not after.get("gesture") and after["step"] == dr["step"]   # shape is complete, as R128 and the
        margin = SHAPE_DONE_S if own_move else min(DELAY_GAP_S, max(0.0, after["t0"] - moves[k]["t1"]))   # lead-in
        if end + margin > after["t0"] + 1e-6:             # re-timing place it (Fable r322 M2); any other, as it had
            return (f"the move after its mark's drawing ({after['step']}, {after['t0']:.2f}s) would set off "
                    f"{after['t0'] - end:.2f}s after it, under {margin:.2f}s")
    c = next((c for c in clicks if dr["t0"] - 1e-6 < c["t"] < end + DELAY_GAP_S), None)
    if c:
        return f"{c['step']}'s click ({c['t']:.2f}s) would come while its mark is drawn"
    d0, d1 = ly["draw0"] + shift, ly["draw1"] + shift
    c = next((c for c in clicks if d0 < c["t"] + mk.CLICK_RING_S and c["t"] - mk.R291_SEEN_S < d1), None)
    if c:
        return f"its mark would be drawn under {c['step']}'s click circle ({c['t']:.2f}s, R291)"
    hold = ms.get("click_hold_min_s", ms["min_hold_s"]) if ly.get("on_click") else ms["min_hold_s"]
    f0 = max(ly["fade0"], d1 + hold)
    f1 = f0 + ms["fade_s"] if f0 > ly["fade0"] + 1e-9 else ly["fade1"]
    # one mark at a time (R51): a release pushed later never passes another mark drawn from the old release on, a P5/P7
    # release for the next among them (Fable r322 L6; layers don't carry release_at_next, so it is read from the times)
    o = next((o for o in layers if o is not ly and o["kind"] != "highlight"
              and ly["fade0"] - 1e-3 <= o["draw0"] < f0 - 1e-6), None)
    if o:
        return (f"its release would run past the start of {o['step']}'s {o['kind']} ({o['draw0']:.2f}s): one mark at a "
                "time (R51, P5)")
    for x in moves[j:k + 1]:
        x["t0"], x["t1"] = round(x["t0"] + shift, 4), round(x["t1"] + shift, 4)
    ly["draw0"], ly["draw1"] = round(d0, 4), round(d1, 4)
    if f0 > ly["fade0"] + 1e-9:
        ly["fade0"], ly["fade1"] = round(f0, 4), round(f1, 4)
    return None


def _delay_run(moves, run, b, clicks, layers, ms):
    """R322: the moves run (consecutive indices, each carrying the pointer over the held span that ends at b) set off
    one after another once the live picture resumes (b, or the end of the move before them if that runs later: track.ts
    walks the moves in order), each keeping its duration (no longer than the runner's own for its length: a logged move
    that ran across a freeze was stretched by it) and the pause between them. Before the next click and the next move:
      - an approach whose own mark is drawn next takes the drawing later by as much as it needs to keep its own speed
        (_shift_drawing: Fable r322 M1, 05:40's approach keeps the runner's 0.97 s);
      - else the run is squeezed: the pauses to DELAY_GAP_S, the moves toward their floors (DELAY_FLOOR_S, or their
        length at DELAY_MAX_PX_S), never under;
      - else that approach's drawing comes later by the least that lets it run at its floor;
      - else nothing changes.
    Returns (why, None) when nothing changed, else (None, [what each move now takes])."""
    run_ = [moves[k] for k in run]
    first, last = run_[0], run_[-1]
    prev = moves[run[0] - 1] if run[0] > 0 else None
    start = max(b, prev["t1"]) if prev is not None else b
    pt = lambda p: (p["x"], p["y"])
    far = [math.dist(pt(m["from"]), pt(m["to"])) for m in run_]
    durs = [min(m["t1"] - m["t0"], mk.approach_s(pt(m["from"]), pt(m["to"]))) for m in run_]
    floors = [min(d_, max(DELAY_FLOOR_S, x / DELAY_MAX_PX_S)) for d_, x in zip(durs, far)]
    gaps = [max(0.0, n["t0"] - p["t1"]) for p, n in zip(run_, run_[1:])]     # the pauses between them, as they were
    tight = [min(g, DELAY_GAP_S) for g in gaps]
    after = lambda t: max(0.0, min(DELAY_GAP_S, t - last["t1"]))            # never more room than the run had
    clk = _next_click(clicks, first, start)
    lim_c = clk - after(clk) if clk < math.inf else math.inf
    nxt = moves[run[-1] + 1] if run[-1] + 1 < len(moves) else None
    lim_n = nxt["t0"] - after(nxt["t0"]) if nxt else math.inf
    span = f"{sum(far):.0f} px" if len(run) == 1 else f"{len(run)} moves, {sum(far):.0f} px"
    if clk <= start + 1e-6:                               # (Fable r322 L5: the click is inside the held span)
        return (f"a click lands at {clk:.2f}s, before it could set off at {start:.2f}s"
                + (" as the live picture resumes" if start == b else "")), None
    if lim_c - start < sum(floors) + sum(tight) - 1e-6:
        return (f"a click comes {clk - start:.2f}s after it could set off ({start:.2f}s), too soon for its {span} "
                f"(at least {sum(floors) + sum(tight):.2f}s)"), None

    def place(ds, gs, shift=0.0):
        t, out = start, []
        for m, d_, g, own_s in zip(run_, ds, gs + [0.0], durs):
            m["t0"], m["t1"] = round(t, 4), round(t + d_, 4)
            out.append(f"{d_:.2f}s" + (f", shortened from {own_s:.2f}s to fit" if d_ < own_s - 5e-3 else ""))
            t += d_ + g
        if shift > 0:
            out[-1] += f"; its {nxt['gesture']} mark is drawn {shift:.2f}s later to make room"
        return None, out

    room = min(lim_c, lim_n) - start
    if room >= sum(durs) + sum(gaps) - 1e-6:
        return place(durs, gaps)
    own = nxt is not None and last.get("gesture") == "approach" and nxt.get("gesture") in DRAWS \
        and nxt["step"] == last["step"]
    if own and lim_c - start >= sum(durs) + sum(gaps) - 1e-6:   # M1: the drawing's full shift first
        shift = start + sum(durs) + sum(gaps) + DELAY_GAP_S - nxt["t0"]
        if _shift_drawing(moves, run[-1] + 1, shift, clicks, layers, ms) is None:
            return place(durs, gaps, shift)
    if room >= sum(floors) + sum(tight) - 1e-6:           # squeezed: the pauses first, then the moves, evenly
        gs = gaps if room >= sum(durs) + sum(gaps) - 1e-6 else tight
        spare, give = room - sum(gs) - sum(floors), sum(durs) - sum(floors)
        f = 1.0 if give <= 1e-9 else min(1.0, max(0.0, spare / give))
        return place([fl + (d_ - fl) * f for d_, fl in zip(durs, floors)], gs)
    if not own:
        return (f"the next move ({nxt['step']}, {nxt['t0']:.2f}s) comes {nxt['t0'] - start:.2f}s after it could set "
                f"off ({start:.2f}s), too soon for its {span} (at least {sum(floors) + sum(tight):.2f}s)"), None
    shift = start + sum(floors) + sum(tight) + DELAY_GAP_S - nxt["t0"]
    why = _shift_drawing(moves, run[-1] + 1, shift, clicks, layers, ms)
    if why:
        return (f"its mark's drawing starts {nxt['t0'] - start:.2f}s after it could set off ({start:.2f}s), too soon "
                f"for its {span} (at least {sum(floors) + sum(tight):.2f}s), and can't come later: {why}"), None
    return place(floors, tight, shift)


def _held_move(moves, i, a, b, box, hidden):
    """True when moves[i] carries the pointer over the held span [a, b) (box: a correction's) and isn't a mark's own
    drawing there (draws_here), nor a plain move where the pointer is hidden (R47)."""
    m = moves[i]
    if m["t1"] <= a + 1e-6 or m["t0"] >= b - 1e-6 or draws_here(moves, i, a, b) or not moves_on_held(m, a, b, box):
        return False
    return bool(m.get("gesture")) or not any(h0 <= max(a, m["t0"]) and min(b, m["t1"]) <= h1 for h0, h1 in hidden)


def hold_still(moves, held, clicks, layers, ms, hidden=()):
    """R322, P11: on a held frame (held_spans: a freeze, or a correction whose box the pointer is in or crosses) the
    drawn pointer holds still. Each run of moves that would carry it there (consecutive moves, Fable r322 L3: two over
    one span move together), other than a mark's own drawing (draws_here), sets off as the live picture resumes instead
    (_delay_run), and the move after a delayed one starts from where it ends, as the planner's other re-timings chain
    them. A run that can't fit before the next click or move is left as it was, never made a jump, and noted. A plain
    move where the pointer is hidden (R47) is left alone. moves and layers are changed in place; returns the notes."""
    notes, moved = [], []
    kind = lambda m: m.get("gesture") or "move"
    for a, b, what, box in held:
        i = 0
        while i < len(moves):
            if not _held_move(moves, i, a, b, box, hidden):
                i += 1
                continue
            run = [i]
            while run[-1] + 1 < len(moves) and _held_move(moves, run[-1] + 1, a, b, box, hidden):
                run.append(run[-1] + 1)
            was = [(moves[k]["t0"], moves[k]["t1"]) for k in run]
            why, how = _delay_run(moves, run, b, clicks, layers, ms)
            for k, (t0, t1), h in zip(run, was, how or [None] * len(run)):
                m = moves[k]
                if why:
                    notes.append(f"R322: {m['step']}'s {kind(m)} ({t0:.2f} to {t1:.2f}s) still runs over the {what} "
                                 f"({a:.2f} to {b:.2f}s): {why}; left as it was, never a jump")
                else:
                    moved.append(k)
                    notes.append(f"R322: {m['step']}'s {kind(m)} sets off at {m['t0']:.2f}s, as the live picture "
                                 f"resumes after the {what} ({a:.2f} to {b:.2f}s), not at {t0:.2f}s; it takes {h}")
            i = run[-1] + 1
    for i in moved:                                       # the move after a delayed one sets off from where it ends
        if i + 1 < len(moves):                            # (as the retimed chain above: track.ts walks them in order)
            moves[i + 1]["from"] = dict(moves[i]["to"])
    return notes


def review_keep_out(run_dir, ex_dir, placed, ms, sub, keys, W, H, clicks=None, marks=None):
    """C6, G15 (R267 round 2: Athena's term chips sat under top-centre captions, and the overlay round's cards stop on
    that): where the overlay round's pieces will be, so captions keep off them as off the plan's own compositions.
    Times from exercises/<ex>/overlays_review.json (its dropped pieces left out), timed on this plan's lines as
    tools/overlay_review.py times them; places from the newest overlays_review_r*/cards.json that has the piece
    (a piece keeps its place between rounds), else checks.overlay_screen_box's. Full-frame cards are left out: their
    own line's captions sit on them. clicks, marks: the plan's (edit time; its mark layers), for a stand-in card's
    time (R675 (7)) and R166's wait, as the round times them. Returns [(t0, t1, box)] in edit s and output px, and
    notes."""
    from types import SimpleNamespace
    from pipeline.edit import checks
    rp = ex_dir / "overlays_review.json"
    if not rp.exists():
        return [], []
    doc = json.loads(rp.read_text(encoding="utf-8"))
    norm_boxes(doc)                                       # build 4a, item 8: boxes in order on load
    quiet = SimpleNamespace(notes=[], warnings=[])
    keep = [o for o in doc.get("overlays", []) if not (o.get("review") or {}).get("dropped") and not layer_problems(o)]
    layers = plan_overlays(rp, placed, ms, sub, quiet, doc={**doc, "overlays": keep})
    stand_in_cards(layers, {"cursor": {"clicks": clicks or []}})   # R675 (7): as the round times them
    after_draws(layers, marks or [])                      # R166: nothing arrives while a mark is drawn (the round's)
    checks.hold_for_reading(layers)                       # their R185 reading holds too, as the round's cards hold
    known = {}                                            # them (Fable r2 #5: SU15 and AT21 ran 3 s past the plan)
    for cp in sorted(Path(run_dir).glob("overlays_review_r*/cards.json"), key=lambda p_: p_.stat().st_mtime):
        for c in json.loads(cp.read_text(encoding="utf-8")):
            ly = c.get("layer") or c
            if ly.get("box"):
                known[ly["id"]] = ly["box"]
    out, frame = [], {"width": W, "height": H, "camera": keys}
    for ly in layers:
        if checks.full_frame(ly):
            continue
        ly = {**ly, "box": ly.get("box") or known.get(ly["id"])}
        out.append((ly["t0"], ly["t1"], checks.overlay_screen_box(ly, frame, ly["t0"] + 0.5)))
    return out, [f"captions keep off {len(out)} of the overlay round's pieces (overlays_review.json; C6, G15)"]


def plan_media(plan):
    """Every file the EditPass composition reads from its public dir (the run folder), relative paths: what a still
    or a proxy render must link in."""
    return ([plan["video"]] + [s["still"] for s in plan["segments"] if s.get("still")] +
            [n["src"] for n in plan["narration"]] + ["fonts/arialbi.ttf"] +
            ([plan["click_sound"]["src"]] if plan.get("click_sound") else []) +   # R137
            ([plan["powerup_sound"]["src"]] if plan.get("powerup_sound") else []) +   # R555
            [c["plate"] for c in plan.get("corrections") or []])                 # R173


def after_draws(layers, marks, gap=0.1, enter_s=0.5, item_s=0.4):
    """R166, R51: nothing arrives while a click ring or a mark is being drawn. An overlay whose entrance (t0 to t0 +
    enter_s), or an item whose arrival (at to at + item_s), overlaps a mark's draw waits until the draw ends, plus
    gap; R80's "on its word" yields by at most the draw's length (David's pick of the pin icon, 00:05:01 in round 1).
    A full-frame card (a chapter card: opaque, the whole frame) never waits: once the draw ends the mark is held, so
    waiting would put the card on the mark it covers, and the card plays over its own line (R272); it stays, and the
    note says so (checks.check_cards fails a mark under a card). Changes the layers in place; returns notes."""
    draws = sorted((m["draw0"], m.get("draw1", m["draw0"])) for m in marks if m.get("style") == "draw")

    def later(t, dur):
        for d0, d1 in draws:                           # sorted: a wait that lands in the next draw waits again
            if t < d1 and t + dur > d0:
                t = d1 + gap
        return round(t, 4)
    notes = []
    for ly in layers:
        if ly.get("full_frame") or ly.get("layout") == "chapter_card":   # (checks.full_frame; R267 round 2)
            if later(ly["t0"], enter_s) != ly["t0"]:
                notes.append(f"{ly['id']}: comes in while a mark is drawn and doesn't wait (a full-frame card would "
                             "only cover the mark after its draw); its line moves, not the card (R272)")
            continue
        t0 = later(ly["t0"], enter_s)
        moved = {"in": t0 - ly["t0"]} if t0 != ly["t0"] else {}
        prev = prev_orig = None
        for it in ly.get("items", []):                 # a wait never puts an item after one spoken later
            orig, at = it["at"], max(later(it["at"], item_s), t0)
            if prev is not None and orig > prev_orig and at <= prev:   # its word fell just after the draw: kept
                at = round(prev + 0.08, 4)             # after the pushed one, MOTION.staggerS apart (Fable's review)
            if at != it["at"]:
                moved[f"item {it.get('key', '')}"] = at - it["at"]
                it["at"] = at
            prev, prev_orig = at, orig
        for k in [k for k, v in ly.items() if k.endswith("_at") and isinstance(v, (int, float))]:
            v = max(later(ly[k], item_s), t0)
            if v != ly[k]:
                moved[k] = v - ly[k]
                ly[k] = v
        ly["t0"] = t0
        last = max([it["at"] for it in ly.get("items", [])] + [t0] +
                   [v for k, v in ly.items() if k.endswith("_at") and isinstance(v, (int, float))])
        if ly["t1"] < last + 1.0:                      # an item pushed late still holds before the exit
            ly["t1"] = round(last + 1.0, 4)
        if moved:
            notes.append(f"{ly['id']}: waits for a mark's draw (R166): " +
                         ", ".join(f"{k} +{v:.2f}s" for k, v in moved.items()))
    return notes


STAND_IN_AFTER_S = 0.9              # R675 (7): a card standing in for a window the take didn't record comes up as
#                                     the click's ring goes: the ring (RING_S, T8) and R651's 0.25 s hold after it
STAND_IN_DOUBLE_S = 0.22            # a double click's second ring starts this much later (checks_r643.RING_DOUBLE_GAP_S)


def stand_in_cards(layers, plan):
    """R675 (7) (David 2026-12-04; R574, R589, X9): an overlay standing in for a window the take didn't record (a
    page a URL action opens in the personal browser, a native dialog, another app's window), its manifest entry's
    `stands_in` naming the step whose click opens it, comes up as that click's ring goes, STAND_IN_AFTER_S after the
    click (a double click's second ring STAND_IN_DOUBLE_S later), not on its word nor over the ring: the piece's pop
    (its 'pop' item, else its first item, else its start: what Aside.tsx pops on) moves there, an item spoken before
    it to it, its start no later than it, its end at least 1 s after its last item. A step with no click in the plan:
    left on its word, with a warning. after_draws runs after it (R166: nothing arrives while a mark is drawn), and
    checks_r675.check_card_ring measures the result. Changes the layers in place; returns (notes, warnings)."""
    clicks = {}
    for c in sorted((plan.get("cursor") or {}).get("clicks") or [], key=lambda c: c["t"]):
        clicks.setdefault(c["step"], c)                # the step's first click opens the window
    notes, warns = [], []
    for ly in layers:
        sid = ly.get("stands_in")
        if not sid:
            continue
        c = clicks.get(sid)
        if c is None:
            warns.append(f"{ly['id']}: stands in for {sid}'s window, but {sid} has no click in the plan: left on its "
                         "word (R675 (7))")
            continue
        dbl = c.get("n") == 2                         # R548: a double click is the plan's "n": 2
        at = round(c["t"] + STAND_IN_AFTER_S + (STAND_IN_DOUBLE_S if dbl else 0.0), 4)
        items = ly.get("items") or []
        pop = next((it for it in items if it.get("key") == "pop"), items[0] if items else None)
        was = max(ly["t0"], pop["at"]) if pop else ly["t0"]
        for it in items:
            if it is pop or it["at"] < at:
                it["at"] = at
        ly["t0"] = round(min(ly["t0"], at), 4) if pop else at
        last = max([it["at"] for it in items] + [ly["t0"]])
        if ly["t1"] < last + 1.0:
            ly["t1"] = round(last + 1.0, 4)
        if abs(was - at) > 1e-3:
            notes.append(f"{ly['id']}: stands in for {sid}'s window: comes up {STAND_IN_AFTER_S:g} s after its click "
                         f"({c['t']:.2f}s), as the ring goes ({was - c['t']:+.2f} s on its word; R675 (7))")
    return notes, warns


R291_AFTER_S = 0.1                  # R291: a mark drawn after a click starts this long after the click's circle is gone
RING_CLOSE_S = 0.1                  # B4 (job F04B): ring_until "shows" ends a ring this long after the step's first change
                                    # (a window's close fade: 04-B's Drop Field window, three frames at 30 fps)
R291_BEFORE_S = 0.4                 # and a click target's mark is whole at least this long before it (the pointer then
                                    # moves to the click: the lead-in's own 0.3 s and a frame or so)


def cut_drag_arrows(layers, cut_times, fade_s):
    """A drag's arrow never fades over the picture after a cut (R108 review B2b, should 1: held drag_arrow_hold_s, 0.6 s
    for new exercises, an arrow can fade past the drop; the review's case, 04-E p1.03 at 35.50, is an R128 still cut,
    which cut_times leaves out, so it stays): a cut after the arrow is whole and before its fade ends ends the fade there (fade0 no earlier than draw1). B9's check (K15,
    checks_b625.check_drag_arrow) still measures the time it is whole. Changes layers in place; returns the notes."""
    notes = []
    for ly in layers:
        if not ly.get("drag_arrow"):
            continue
        nxt = next((t for t in sorted(cut_times) if ly["draw1"] < t < ly["fade1"] - 1e-6), None)
        if nxt is None:
            continue
        old = ly["fade1"]
        ly["fade1"] = round(nxt, 4)
        ly["fade0"] = round(min(ly["fade0"], max(ly["draw1"], nxt - fade_s)), 4)
        notes.append(f"{ly['step']}: its drag arrow's fade ends at the cut at {nxt:.2f}s, not {old:.2f}s (a drag's "
                     "arrow never carries over a cut, as a ring doesn't)")
    return notes


def ring_until_ends(executed, clicks, to_edit, fps):
    """B4 (R625, job F04B, 2026-11-18; opt-in): a step's "ring_until" ends its click's ring with the window or list the
    click closed, rather than playing on over what was under it (04-B's OK in the Drop Field window: the window is gone
    three frames after the click, and the ring grew on the empty view for half a second).

    "shows": RING_CLOSE_S after the step's first change (a window's close), or after its result when no first change
    was found; "result": at the step's result (a change that finishes later, e.g. a list that rolls up). Both are
    recording times (the log's expect_met, activity.first_active), mapped with to_edit (tl.to_edit_near); RING_CLOSE_S
    is added before the mapping, so it is shorter on screen in a sped-up clip (the one-frame floor bounds it).

    Only the step's last click before that end is shortened (R108 review, should 2: a second click, a drag's release
    or a repeat later in the step keeps its ring). Never later than the end a cut already set, never under one frame
    after the click. A step with no logged result, or with no click before the end, is left as it was, with a warning.
    executed: [(step, its logged state)]; clicks: the plan's clicks ({step, t, until?}, edit time), changed in place.
    Returns (notes, warnings)."""
    notes, warnings = [], []
    for st_, s_ in executed:
        how = st_.get("ring_until")
        if how not in ("shows", "result"):
            continue
        sid = st_["id"]
        if s_.get("result") is None:
            warnings.append(f"{sid}: ring_until {how!r} did nothing: the step has no logged result (B4)")
            continue
        src = s_.get("shows", s_["result"]) + RING_CLOSE_S if how == "shows" else s_["result"]
        end = round(to_edit(src), 4)
        mine = [c for c in clicks if c["step"] == sid and c["t"] < end]
        if not mine:
            warnings.append(f"{sid}: ring_until {how!r} did nothing: no click of the step before {end:.2f}s, "
                            f"where the ring would end (B4)")
            continue
        c = max(mine, key=lambda c_: c_["t"])
        u_ = max(end, round(c["t"] + 1.0 / fps, 4))
        if u_ < c.get("until", math.inf):
            c["until"] = u_
            notes.append(f"{sid}: its click's ring ends at {u_:.2f}s, {u_ - c['t']:.2f}s after the click, with what "
                         f"the click closed (ring_until {how}, B4)")
        else:
            notes.append(f"{sid}: ring_until {how} left its click's ring ending at {c['until']:.2f}s, where a cut "
                         f"already ends it (B4)")
    return notes, warnings


def r291_time(w, clicks, line_start, ms):
    """R291 (David, Redshift round 1, 10:11, 10:16, 11:22: "That should be like a global video rule"): a click's circle
    and a mark being drawn never show at the same time. w: a mark the edit draws (lay_out's {t_name, kind, style, ...},
    edit time; a live mark is drawn by the take and isn't moved here); clicks: the clicks' edit times, each circle up
    RING_S. A drawing that would overlap a circle moves. A click target's mark (on_click, or a drag's mark the take
    never drew, before_click: the field framed, then the press) is drawn earlier, whole and held its
    marks.click_hold_min_s (at least R291_BEFORE_S) before the click, as lay_out releases it on the click, but never
    before its own line starts (P6) and never after the click (what it frames may be gone: a menu item); any other
    mark waits until R291_AFTER_S after the circle has gone (a result named after the click: "It goes in Values").
    A click target's mark is placed against its own click (its release, t_release, is the click less
    release_after_s); an earlier click's circle in its way it waits out, if it can still be whole before its own
    (Fable's review: a dropdown's click before a drag's press). Changes w["t_name"]; returns the shift (s)."""
    if w["kind"] not in ("rect", "arrow") or w.get("style", "draw") != "draw" or w.get("stops"):
        return 0.0
    dur, lead = w.get("draw_s") or ms["draw_s"], ms["after_name_s"]
    before = bool(w.get("before_click") or w.get("on_click"))
    held = (max(R291_BEFORE_S, mk.click_hold(ms, w, ms.get("click_hold_min_s", ms["min_hold_s"]))) if before
            else R291_BEFORE_S)                          # R630: an option's mark, marks.option_hold_min_s
    own = w["t_release"] + ms["release_after_s"] if before and w.get("t_release") is not None else None
    t = w["t_name"]
    for _ in range(4):                                   # a move off one circle can land on a neighbouring click's
        d0 = t + lead
        hit = next((c for c in sorted(clicks) if d0 < c + mk.CLICK_RING_S + R291_AFTER_S and d0 + dur > c - held),
                   None)
        if hit is None:
            break
        early = hit - held - dur - lead
        if before and (own is None or abs(hit - own) < 0.05):   # its own click: never after it (the menu item is
            t = min(t, max(early, line_start - lead))    # gone then), as early as its line allows; the checks report
            break                                        # the rest
        later = hit + mk.CLICK_RING_S + R291_AFTER_S - lead
        if before and later + lead + dur > own - held:   # another click's circle it can't wait out and still be
            break                                        # whole before its own: left, the checks report it
        t = later
    shift = t - w["t_name"]
    w["t_name"] = round(t, 4)
    return shift


def overlay_area(o, W, H):
    """Where a plan overlay sits, frame px (x0, y0, x1, y1): its box, else the band along its edge (a composition placed
    by an edge: TermChip, ChoicePanel, WordBuild), else None (full screen, or not known)."""
    if o.get("box"):
        return xyxy(o["box"])
    return {"top": (0, 0, W, H * 0.25), "bottom": (0, H * 0.75, W, H), "left": (0, 0, W * 0.3, H),
            "right": (W * 0.7, 0, W, H)}.get(o.get("edge"))


def overlay_variants(overlays, keys, tl, run_dir, fps, W, H, layers):
    """R140: a panel contrasts with what it sits on. variant 'auto' becomes 'dark' over a light screen and 'light' over
    a dark one, from the mean brightness of the recording under its box (through the camera) as it appears. Also warns
    when a click target's mark is drawn under an overlay (the plan: none during a mark's draw, R51)."""
    from PIL import Image, ImageStat
    for o in overlays:
        if not o.get("plan_overlay"):
            continue
        for ly in layers:
            if ly["style"] == "draw" and o["t0"] < ly["draw1"] and ly["draw0"] < o["t1"]:
                tl.warnings.append(f"overlay {o['id']!r} is up while the {ly['kind']} mark of {ly['step']} is drawn "
                                   f"({ly['draw0']:.2f}s)")
                break
        if o.get("variant", "auto") != "auto":
            continue
        box = overlay_area(o, W, H) or (0, 0, W, H)
        t = min(o["t0"] + 0.5, o["t1"])
        s, cx, cy = cam.cam_at(keys, t, W, H)            # screen -> source: p = (q - W/2) / s + c
        x0, y0 = (box[0] - W / 2) / s + cx, (box[1] - H / 2) / s + cy
        x1, y1 = (box[2] - W / 2) / s + cx, (box[3] - H / 2) / s + cy
        src = tl.to_src(t)
        png = run_dir / "marks_ocr" / f"{int(round(src * fps)):06d}" / "frame.png"
        if not png.exists():
            png.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{src:.3f}", "-i", str(run_dir / "raw.mp4"),
                            "-frames:v", "1", str(png)], check=True)
        im = Image.open(png).convert("L")
        crop = im.crop((max(0, int(x0)), max(0, int(y0)), min(im.width, int(x1)), min(im.height, int(y1))))
        mean = ImageStat.Stat(crop).mean[0] if crop.width > 0 and crop.height > 0 else 128.0
        o["variant"] = "dark" if mean >= 128 else "light"
        tl.notes.append(f"overlay {o['id']!r}: {o['variant']} (the screen under it averages {mean:.0f} of 255, R140)")


def mark_extent(m):
    """A mark layer's drawn box in its own px: from and to, and a curved arrow's whole bow (its `ctrl`, the drag's
    curved arrow), so captions keep off all of it."""
    pts = [(m["from"]["x"], m["from"]["y"]), (m["to"]["x"], m["to"]["y"])]
    if m.get("ctrl"):
        pts = mk.curve_points(pts[0], (m["ctrl"]["x"], m["ctrl"]["y"]), pts[1])
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


SUBJECT_PAD_PX = 16                                       # a line's subject kept clear by this much (house spots only:
                                                          # David's own corner yields only to what it covers, build 2c)


class Why(tuple):
    """A keep_clear box (x0, y0, x1, y1) that says what it is (build 2b: a cue's off-centre reason names it) and, C12
    (R625), when it applies: `at`, the edit time of the camera view it was measured through, or a (from, to) span for
    a box fixed on the frame (a card, the oval's corner). None: not said (a box made elsewhere)."""
    def __new__(cls, box, why="", at=None):
        o = super().__new__(cls, tuple(box)[:4])
        o.why = why
        o.at = at
        return o


PIN_COVERS_MAX = 4                  # C12 (R625): a refused pin's reason names at most this many things, then "and N more"


def covers_what(cand, hard, cursor=(), stay=1):
    """C12 (R625, VIDEO_RULES C2; 05-B p4.16, 05-A p3.02 and 04-A p2.06, pins refused with "covers something that must
    stay clear", nothing named): what a caption spot would cover, by the test that refuses it (spot_clear's own:
    keep_clear's hard boxes, bottom centre's R477 edge allowance, a pointer that stays): [{"what", "box", "t"}], one
    entry for each thing (a box's reason), with the box of it the spot covers most of (output px, whole numbers) and
    when that box applies (Why.at: an edit time, or a [from, to] span; None where the box doesn't say). Empty: the spot
    is clear of everything hard. Says only; it decides nothing (spot_clear places)."""
    b = spot_box(cand)
    if cand[0] == "bottom-centre":                        # as spot_clear: touching an R477 region's edge isn't a cover
        edge = lambda r: ("(R477)" in (getattr(r, "why", "") or "")
                          and min(min(b[2], r[2]) - max(b[0], r[0]), min(b[3], r[3]) - max(b[1], r[1])) <= R477_EDGE_PX)
        hard = [r for r in hard if not edge(r)]
    best = {}
    for r in hard:
        if not _overlaps(b, r):
            continue
        what = getattr(r, "why", "") or "something kept clear"
        a_ = (min(b[2], r[2]) - max(b[0], r[0])) * (min(b[3], r[3]) - max(b[1], r[1]))
        if what not in best or a_ > best[what][0]:
            best[what] = (a_, r)
    out = []
    for what, (_, r) in best.items():
        at = getattr(r, "at", None)
        out.append({"what": what, "box": [int(round(v)) for v in r[:4]],
                    "t": ([round(v, 2) for v in at] if isinstance(at, (tuple, list)) else
                          round(at, 2) if at is not None else None)})
    on = [r for r in cursor if _overlaps(b, r)]
    if len(on) >= stay:
        out.append({"what": f"the pointer, which stays there {len(on) * 0.1:.1f} s of the cue (R133)",
                    "box": [int(round(v)) for v in on[0][:4]], "t": None})
    return out


def covers_text(covers):
    """C12 (R625): covers_what's list as words for a warning: "p2.06's click target (frame box 612,96 to 1310,240, at
    104.2 s); the rect mark of p2.07 (...)", at most PIN_COVERS_MAX things, then how many more."""
    def one(c):
        x0, y0, x1, y1 = c["box"]
        t = c.get("t")
        when = (f", from {t[0]:.1f} to {t[1]:.1f} s" if isinstance(t, list) else f", at {t:.1f} s" if t is not None
                else "")
        return f"{c['what']} (frame box {x0},{y0} to {x1},{y1}{when})"
    more = len(covers) - PIN_COVERS_MAX
    return "; ".join(one(c) for c in covers[:PIN_COVERS_MAX]) + (f"; and {more} more" if more > 0 else "")


def at_rest(keys, t, t0, t1):
    """Build 2b: t, or where the camera is moving at t, the nearest end of that move inside [t0, t1] (its end first,
    else its start): a caption is read against the view at rest, not one the camera sweeps through. A move that
    covers the whole of [t0, t1] leaves t as it is."""
    for a, b in zip(keys, keys[1:]):
        if a["t"] <= t < b["t"]:
            if (a["s"], a["x"], a["y"]) == (b["s"], b["x"], b["y"]):
                return t
            if b["t"] <= t1:
                return b["t"]
            if a["t"] >= t0:
                return a["t"]
            return t
    return t


MOVE_SEEN_S = 0.4                   # loop build 2c (Fable 2b #6): a camera move this long or longer is seen, so its middle
                                    # is read too; a shorter one is a sweep (checks_r52x: COVER_SAMPLES x STEP_S)


def _moves(keys):
    """The camera's moves, [(t start, t end)]: consecutive keys whose views differ."""
    return [(a["t"], b["t"]) for a, b in zip(keys, keys[1:]) if (a["s"], a["x"], a["y"]) != (b["s"], b["x"], b["y"])]


def view_times(keys, a, b, t0, t1):
    """Loop build 2c (Fable 2b #6): the views a caption shown from t0 to t1 is read against, for a box up from a to b,
    the same in the planner (keep_clear) and the checks (check_times): the view at rest (at_rest) at a, at b and at
    each camera key between, and the middle of each move at least MOVE_SEEN_S long whose middle lies in [a, b] (a slow
    zoom inside the cue puts what it sweeps under the caption for most of the move). [view time], unique."""
    if b < a:
        b = a
    out = [at_rest(keys, t, t0, t1) for t in [a] + [k["t"] for k in keys if a < k["t"] < b] + [b]]
    out += [(m0 + m1) / 2 for m0, m1 in _moves(keys) if m1 - m0 >= MOVE_SEEN_S and a <= (m0 + m1) / 2 <= b]
    return list(dict.fromkeys(out))


def check_times(keys, t0, t1, step):
    """Loop build 2c (Fable 2b #6): a check's samples of a cue shown from t0 to t1, every `step` s, as
    [(t, view t, seen)]: each sample reads the view at rest (at_rest), as the planner does, and each move at least
    MOVE_SEEN_S long whose middle lies in the cue adds its middle, seen=True (a cover there counts at once)."""
    n = max(1, int(math.ceil((t1 - t0 - 0.05) / step)))
    out = [(t0 + i * step, at_rest(keys, t0 + i * step, t0, t1), False) for i in range(n)]
    return out + [((m0 + m1) / 2, (m0 + m1) / 2, True) for m0, m1 in _moves(keys)
                  if m1 - m0 >= MOVE_SEEN_S and t0 <= (m0 + m1) / 2 <= t1]


def keep_clear(t0, t1, moves, clicks, targets, layers, keys, frame, subjects=(), screen_boxes=(), line_spans=(),
               target_until=None, changes=()):
    """What a caption shown from t0 to t1 must not cover, in output pixels: the cursor through the cue, click rings and
    the boxes of targets clicked around it, marks on screen during it, and the subject of the line being spoken (e.g.
    the notice a conditional step closes), all through the camera; screen_boxes are already in output pixels (overlay
    cards, R77). changes (R477, C2's read-ahead): what changes on the recording from the cue's first frame to its last
    ([(edit t it first changed, recording box, share of the frame)], pipeline.edit.changes.regions): a menu, submenu,
    dialog or tooltip that opens while the caption is up is kept clear from the caption's first frame (hard; a change
    over RESULT_SOFT_AREA of the frame soft, a region kept clear where it can be). R182: for every line spoken during
    the cue (line_spans: (start, end, step)), its click target and its marks, for the whole line, not only from a mark's draw to the click (a highlight's large region is soft); a target
    in target_until ({step: edit s}, a drag's press-to-drop box) only until then (round 1's S3 18: a 23.8 s line kept
    the drag's strip clear long after the drop, so the captions jumped over the heat map). Returns
    (hard, soft, cursor): soft is a whole dialog, kept clear where possible; cursor is the cursor's box at each 0.1 s
    of the cue, so a caption moves for a cursor that stays on it, not one passing through (R133,
    captions.cursor_stay_s)."""
    W, H = frame
    scr = lambda t, x, y: cam.to_screen(keys, t, (x, y), W, H)   # t: a view time (view_times): the camera at rest
    # (build 2b, 05-A r7 01:22: a zoom starting 0.26 s before the cue's end blew p1.08's column across the whole right
    # side), and a long move's middle (build 2c, Fable 2b #6: what a slow zoom inside the cue sweeps under it)
    vt = lambda a, b: view_times(keys, a, b, t0, t1)
    clear, soft, cursor, t = [], [], [], t0
    hard_ = lambda b, why, at=None: clear.append(Why(b, why, at))   # at (C12, R625): when the box applies, for a
    soft_ = lambda b, why, at=None: soft.append(Why(b, why, at))    # refused pin's reason (covers_what); places nothing
    target_until = target_until or {}
    for l0, l1, sid in line_spans:
        if l0 < t1 and t0 < l1:
            boxes = ([(targets[sid], False, f"{sid}'s click target")] if sid in targets
                     and t0 < target_until.get(sid, l1) else [])   # (a big one, the whole visual, soft below)
            boxes += [(mark_extent(m), m["kind"] == "highlight", f"the {m['kind']} mark of {sid}")
                      for m in layers if m["step"] == sid and not m.get("path")
                      for m in [m] + [{**m, **e} for e in m.get("extra") or []]]   # a highlight's other lit regions
            boxes = [(b_, s_ or (b_[2] - b_[0]) * (b_[3] - b_[1]) > 0.15 * W * H, w_) for b_, s_, w_ in boxes]   # a
            # big rectangle (the empty visual, a whole chart) is a region, as a highlight: kept clear where possible
            for b, is_soft, why in boxes:
                for tm in vt(t0, t1):
                    (x0, y0), (x1, y1) = scr(tm, b[0], b[1]), scr(tm, b[2], b[3])
                    (soft_ if is_soft else hard_)((x0 - 16, y0 - 16, x1 + 16, y1 + 16), why, tm)
    for s0, s1, b in screen_boxes:                        # (what starts as the cue ends, or ends as it starts, isn't
        if s0 < t1 and t0 < s1:                           # under it: round 2's Athena p2.42)
            hard_(tuple(b), "a card (or the oval's corner)", (max(s0, t0), min(s1, t1)))
    for s0, s1, b, *how in subjects:                      # "soft": a whole dialog (R123), kept clear where possible;
        if s0 < t1 and t0 < s1:                           # "padded": a big `about`, hard, whose box has its pad too
            for tm in vt(max(t0, s0), min(t1, s1)):
                (x0, y0), (x1, y1) = scr(tm, b[0], b[1]), scr(tm, b[2], b[3])
                g = SOFT_CLEAR_PX if how else SUBJECT_PAD_PX   # a box with its own pad already (a soft result's: none)
                (soft_ if "soft" in how else hard_)((x0 - g, y0 - g, x1 + g, y1 + g),
                                                    "the line's subject" + (" (a region)" if "soft" in how else ""), tm)
    for tc_, b, share in changes:                         # R477: what opens under the cue while it is up
        for tm in vt(max(t0, tc_), t1):
            (x0, y0), (x1, y1) = scr(tm, b[0], b[1]), scr(tm, b[2], b[3])
            (soft_ if share > RESULT_SOFT_AREA else hard_)((x0 - 8, y0 - 8, x1 + 8, y1 + 8),
                                                           "what opens or changes under it (R477)", tm)
    while t <= t1:
        p = _cursor_at(moves, t)
        if p:
            x, y = cam.to_screen(keys, t, (p["x"], p["y"]), W, H)
            cursor.append((x - 16, y - 16, x + 48, y + 72))
        t += 0.1
    for k in clicks:
        if t0 - 1.5 <= k["t"] <= t1 + 0.5:
            x, y = cam.to_screen(keys, k["t"], (k["at"]["x"], k["at"]["y"]), W, H)
            hard_((x - 60, y - 60, x + 60, y + 60), f"{k['step']}'s click ring", k["t"])
            b = targets.get(k["step"])
            if b:
                (x0, y0), (x1, y1) = (cam.to_screen(keys, k["t"], (b[0], b[1]), W, H),
                                      cam.to_screen(keys, k["t"], (b[2], b[3]), W, H))
                hard_((x0 - 16, y0 - 16, x1 + 16, y1 + 16), f"{k['step']}'s click target", k["t"])
    for m in layers:
        if m["draw0"] - 0.2 <= t1 and t0 <= m["fade1"]:
            a_ = max(t0, m["draw0"])                      # build 2c (Fable 2b #6): every view at rest while it is up,
            for tm in vt(a_, min(t1, m.get("fade0", m["fade1"]))):   # as checks_r52x reads it (was its first only)
                for k in [m] + m.get("path", [])[1:] + (m.get("extra") or []):   # a travelling arrow: wherever it
                    # goes; a highlight: each lit region (Fable r2 #6)
                    (ax, ay), (bx, by) = scr(tm, k["from"]["x"], k["from"]["y"]), scr(tm, k["to"]["x"], k["to"]["y"])
                    hard_((min(ax, bx) - 24, min(ay, by) - 24, max(ax, bx) + 24, max(ay, by) + 24),
                          f"the {m['kind']} mark of {m['step']}", tm)
    return clear, soft, cursor


def cue_changes(run_dir, segs, cues, W, H, style):
    """R477 (C2's read-ahead; Tableau Map round 1, 00:44: the Geographic Role submenu opened under a bottom-centre
    caption on hover, before the click the run log records, so the step's result saw nothing): for each cue, what
    changes on the recording from its first frame to its last, {(start, end): [(edit t, recording box, share)]}
    (pipeline.edit.changes.regions). captions.read_ahead false, or no recording: none. With AIDV_M07_CHECKS=1, also
    what opened under the cue before and is still up (regions_carried) and, C11 (R625), what opened in the gap since
    the cue before ended (checks_r52x.gap_regions: a window opening between two cues), for an exercise whose captions
    settings say gap_read_ahead (checks_r52x.gap_on; C11_GAP_ENV=0 leaves it out everywhere)."""
    from pipeline.edit import changes
    if not style.get("read_ahead", True):
        return {}
    try:
        frames = changes.load(run_dir)
    except Exception:                                     # no ffmpeg or an unreadable recording: as before
        frames = None
    if frames is None:
        return {}
    from pipeline.edit import m07
    if m07.on():                                          # loop build 5a: split by when each part opened, and what
        got = {k: [(t, b, share) for t, b, share, *_ in v]   # opened under an earlier cue and is still up at this
               for k, v in changes.regions_carried(frames, segs, cues, W, H).items()}   # one's first frame
        from pipeline.edit.checks_r52x import gap_on, gap_regions   # C11 (R625): and what opened in the gap
        if gap_on(style):                                 # before the cue (04-D r3: the Drop Field window, between two
                                                          # cues), the exercise's gap_read_ahead (R108 review B3, M3)
            for k, more in gap_regions(frames, segs, cues, W, H).items():
                have = got.setdefault(k, [])
                have += [(t, b, share) for t, b, share, *_ in more if not any(b == x[1] for x in have)]
        return got
    return {(round(c["start"], 3), round(c["end"], 3)): changes.regions(frames, segs, c["start"], c["end"], W, H)
            for c in cues}


C11_GAP_ENV = "AIDV_C11_GAP"  # C11 (R625, 2026-11-18): "0" leaves the gap's regions out of the read-ahead; on only for
                              # an exercise's captions.gap_read_ahead (R108 review B3, M3: on by default it moved 10
                              # cues on 6 passed videos; checks_r52x.gap_on)


def changes_for(read_ahead, t0, t1):
    """Loop build 2d (Fable 2c #1): R477's regions for a caption shown from t0 to t1, from cue_changes' map (keyed by
    each whole cue's start and end): the cue's own, else, for a split's half (R557) or any span inside one cue, the
    regions of the cue that holds it, all of them. A half was looked up by its own times and got none, so it sat on the
    window that opened under it (05-D 175.0 s, the Trend Lines Options window). The whole cue's set for each half: a
    window that opens under the first half is still open under the second, and one that opens under the second keeps
    the first off that spot too (no jump between the halves, Fable 2c #2). The planner and the checks read this one."""
    got = read_ahead.get((round(t0, 3), round(t1, 3)))
    if got is not None:
        return got
    out = []
    for (a, b), regs in read_ahead.items():
        if a - 1e-3 <= t0 and t1 <= b + 1e-3 and b - a > 1e-3:
            out += list(regs)
    return out



KEEP_SIDE_S = 1.5                   # C4: a cue this soon after the last one is the same stretch of talk (round 1's cue
                                    # gaps: 99% under 1.4 s); captions.keep_side_s overrides it
NARROWER = (24, 20, 16)             # C3: the side spots' narrower wraps, characters a line, tried before covering
NARROWER_LINES = 5                  # anything, up to this many lines
SOFT_CLEAR_PX = 0                   # C4: a caption's clearance beyond a box that carries its own pad (a whole dialog's
                                    # 8 px, a big `about`'s 6 px, both in the recording's px, so wider when zoomed). The
                                    # camera fits such a box inside title-safe, whose bottom is a two-line cue's top (y
                                    # 888, caption_band; the fit is rounded down), so any clearance past the pad put every
                                    # two-line cue under it into it (round 2b: 4 px here kept S3 p2.07 and Athena p2.19
                                    # off the Edit date format box, framed to y 887.9; 16 moved cues 16 px under it,
                                    # Argon's verify #35); the pad is 12 to 15 px on screen at those zooms


def caption_band(style):
    """K3, C1: the caption band's height at the bottom of the frame, output px: a bottom-centre cue of max_lines
    lines and its margin (two lines of Lucida Console 48: 192 px, from y 888). Title-safe's bottom is at least this
    (round 2: S3 5 and 6, rows behind a two-line caption inside a 100 px margin)."""
    return style["margin_bottom_px"] + style["max_lines"] * style["size_px"] * style["line_height"] + 2 * style["pad_y_px"]


def caption_spots(text, style, frame):
    """Premiere's nine caption positions for a cue's text, in the planner's order (the bottom row, then the top row,
    then the middle row): [(name, x, y, w, h, wrapped text)] in output px. Off bottom centre the text wraps narrower
    (R59: off_centre_max_chars, up to off_centre_max_lines). C3: bottom centre comes a second time, one line fuller
    (the most even split, within max_lines and the caption band), when the default wrap has room for another line:
    a one-line cue whose ends reach a click ring or the pointer fits there in two (round 2b: Athena p1.05's "Then at
    the bottom right, I'll click Next.", 1246 px wide, reached Next's ring at x 1431 and went bottom left while two
    lines, 698 px wide, were clear)."""
    W, H = frame
    size, mx, my = style["size_px"], style["margin_x_px"], style["margin_bottom_px"]
    flat = " ".join(text.split())
    wide = _wrap(flat, style["max_chars"])
    narrow = _wrap(flat, style.get("off_centre_max_chars", style["max_chars"]),
                   style.get("off_centre_max_lines", style["max_lines"]))
    k = wide.count("\n") + 2                              # one line more than the default wrap
    fuller = (_balanced(flat.split(" "), k) if k <= style["max_lines"]   # (a cue shorter than min_chars_to_break is
              and len(flat) >= style.get("min_chars_to_break", 20) else None)   # narrow already)

    def dims(t):
        lines = t.split("\n")
        return (max(len(l) for l in lines) * size * 0.6 + 2 * style["pad_x_px"],
                len(lines) * size * style["line_height"] + 2 * style["pad_y_px"])

    (w, h), (nw, nh) = dims(wide), dims(narrow)
    top = style["top_y_px"]
    more = []
    if fuller:
        fw, fh = dims("\n".join(fuller))
        more = [("bottom-centre", (W - fw) / 2, H - my - fh, fw, fh, "\n".join(fuller))]
    return [("bottom-centre", (W - w) / 2, H - my - h, w, h, wide)] + more + [
            ("bottom-left", mx, H - my - nh, nw, nh, narrow),
            ("bottom-right", W - mx - nw, H - my - nh, nw, nh, narrow),
            ("top-centre", (W - nw) / 2, top, nw, nh, narrow), ("top-left", mx, top, nw, nh, narrow),
            ("top-right", W - mx - nw, top, nw, nh, narrow), ("middle-left", mx, (H - nh) / 2, nw, nh, narrow),
            ("middle-right", W - mx - nw, (H - nh) / 2, nw, nh, narrow),
            ("middle-centre", (W - nw) / 2, (H - nh) / 2, nw, nh, narrow)]


SPOT_NAMES = ("bottom-centre", "bottom-left", "bottom-right", "top-centre", "top-left", "top-right", "middle-left",
              "middle-right", "middle-centre")
SPOT_SHORT = {"bc": "bottom-centre", "bl": "bottom-left", "br": "bottom-right", "tc": "top-centre", "tl": "top-left",
              "tr": "top-right", "ml": "middle-left", "mr": "middle-right", "mc": "middle-centre"}
OVERRIDE_MAX_LINES = 5              # R521 (C2): a caption override's line count, at most (NARROWER_LINES' limit)


def caption_override(raw, where=""):
    """R521 (C2): a line's caption override, {corner, lines, match} with corner one of Premiere's nine spots
    (SPOT_NAMES, or its short form bl, tl, ...; `spot` is the same field), lines its line count (1 to 5, optional),
    match a piece of text that limits it to the cues holding it (optional: every cue of the line). Returns the
    normalised dict, or raises SystemExit naming what is wrong (a plan never guesses a corner)."""
    if not isinstance(raw, dict):
        raise SystemExit(f"{where}: caption override {raw!r} is not an object ({{\"corner\": \"bottom-left\", "
                         "\"lines\": 4}})")
    name = str(raw.get("corner") or raw.get("spot") or "").strip().lower().replace("_", "-").replace(" ", "-")
    name = SPOT_SHORT.get(name, name.replace("center", "centre"))
    if name not in SPOT_NAMES:
        raise SystemExit(f"{where}: caption override corner {raw.get('corner') or raw.get('spot')!r} is not one of "
                         f"{', '.join(SPOT_NAMES)} (or {', '.join(SPOT_SHORT)})")
    out = {"corner": name}
    if raw.get("lines") is not None:
        n = raw["lines"]
        if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= OVERRIDE_MAX_LINES:
            raise SystemExit(f"{where}: caption override lines {n!r} is not a whole number from 1 to "
                             f"{OVERRIDE_MAX_LINES}")
        out["lines"] = n
    if raw.get("match"):
        out["match"] = " ".join(str(raw["match"]).split())
    if raw.get("break_before"):                           # F8 (Journey 2 04-A p2.14, C2/R521): a cue break forced
        out["break_before"] = " ".join(str(raw["break_before"]).split())   # before this text (captions' breaks), so a
        # long sentence goes as two cues narrow enough for a strip beside what it's about; each placed by its match
    if raw.get("over_changes"):                           # stage 3 (05-C C11, David): his corner may sit over what
        out["over_changes"] = True                        # changes under the cue (R477's regions), nothing else hard
    return out


def caption_overrides(doc, ex_dir):
    """R521 (C2): every step's caption override by step id. A step says it itself (`caption`: {corner, lines, match}),
    or the exercise's overlay data does, by line id (overlays_review.json's top-level `captions`: [{line, corner,
    lines, match}]); the step's own wins. Nothing given: {} (every plan as before)."""
    by_line = {}
    rp_ = Path(ex_dir) / "overlays_review.json"
    if rp_.exists():
        for i, e in enumerate(json.loads(rp_.read_text(encoding="utf-8")).get("captions") or []):
            if not isinstance(e, dict) or not e.get("line"):
                raise SystemExit(f"overlays_review.json captions[{i}]: no line id")
            by_line[e["line"]] = caption_override(e, f"overlays_review.json captions[{i}] ({e['line']})")
    out = {}
    for step in doc["steps"]:
        lid = (step.get("narration") or {}).get("line_id")
        given = by_line.pop(lid, None)
        if isinstance(step.get("caption"), list):     # stage 3 (05-B): several overrides on one line, each limited
            out[step["id"]] = [caption_override(c, f"step {step['id']} caption[{i}]")   # by its match; the first
                               for i, c in enumerate(step["caption"])]                   # that holds a cue places it
        elif step.get("caption") is not None:
            out[step["id"]] = caption_override(step["caption"], f"step {step['id']}")
        elif given:
            out[step["id"]] = given
    if by_line:
        raise SystemExit("overlays_review.json captions: no step voices line(s) " + ", ".join(sorted(by_line)))
    return out


def override_spot(c, style, frame, want, lines):
    """R521 (C2): the cue at the asked-for spot wrapped into `lines` balanced lines (fewer when the cue has fewer
    words), as caption_spots' tuple (name, x, y, w, h, text), placed as caption_spots places that spot. None: the cue
    can't be split so (one word)."""
    words = " ".join(c["text"].split()).split(" ")
    k = max(1, min(lines, len(words)))
    text = "\n".join(_balanced(words, k)) if k > 1 else " ".join(words)
    W, H = frame
    size, mx, my = style["size_px"], style["margin_x_px"], style["margin_bottom_px"]
    ls = text.split("\n")
    w = max(len(l) for l in ls) * size * 0.6 + 2 * style["pad_x_px"]
    h = len(ls) * size * style["line_height"] + 2 * style["pad_y_px"]
    row, col = want.split("-")
    x = {"left": mx, "right": W - mx - w, "centre": (W - w) / 2}[col]
    y = {"bottom": H - my - h, "top": style["top_y_px"], "middle": (H - h) / 2}[row]
    return want, x, y, w, h, text


def spot_box(cand):
    return cand[1], cand[2], cand[1] + cand[3], cand[2] + cand[4]


R477_EDGE_PX = 16                   # build 2d (Fable 2c #9): bottom centre isn't blocked by what opens under the cue
                                    # (R477) where it only touches the region's edge, overlapping it by no more than
                                    # this (output px, either way): its 8 px pad plus about one cell of
                                    # pipeline.edit.changes' grid (5 recording px) at the zoom. 04-A 141.8 s ("To leave
                                    # it out, I'll click Exclude."): the tooltip's box reached the one-line wrap's right
                                    # end by 11 px, pad included; the approved plan's bottom centre was clear of it


def spot_clear(cand, hard, soft, cursor, stay):
    """A caption spot covers nothing hard or soft, and the cursor doesn't stay on it (R133). Bottom centre (C3) only
    touching an R477 region's edge (R477_EDGE_PX) is clear of it (build 2d); the checks read this test too."""
    b = spot_box(cand)
    if cand[0] == "bottom-centre":
        edge = lambda r: ("(R477)" in (getattr(r, "why", "") or "")
                          and min(min(b[2], r[2]) - max(b[0], r[0]), min(b[3], r[3]) - max(b[1], r[1])) <= R477_EDGE_PX)
        hard = [r for r in hard if not edge(r)]
    return (not any(_overlaps(b, r) for r in hard + soft)
            and sum(1 for r in cursor if _overlaps(b, r)) < stay)


def keeps_side(prev, c, style):
    """C4 (R174): the cue follows the last in the same stretch of talk, so it keeps that cue's spot while it stays
    clear, across sentences too (round 1's S3 5 and 18: seven moves in 40 s, jumps over the heat map)."""
    return prev is not None and c["start"] - prev["end"] <= style.get("keep_side_s", KEEP_SIDE_S)


def place_captions(cues, clear_for, style, frame, blank_for=None, split=False):
    """Caption placement (R53): never cover anything the viewer needs; otherwise bottom centre. For each cue, collect
    what must stay clear (clear_for(start, end)) and take the first point of the 3x3 grid (Premiere's nine positions)
    that covers none of it: the bottom row, then the top row, then the middle row. Away from bottom centre the cue is
    wrapped narrower (R59: off_centre_max_chars, up to off_centre_max_lines) so it stays well clear. The cursor counts
    only where it stays on a spot for captions.cursor_stay_s of the cue (R133); without that setting any moment of it
    does, as before. Bottom centre is tried in its default wrap, then one line fuller (caption_spots, round 2b). C4: a
    cue in the same stretch of talk as the last tries that cue's spot first (at the narrower width it took, if it took
    one; bottom centre in either wrap), and the far side last. Before covering anything, the side spots in narrower
    wraps. Where no spot is clear of a soft area (a dialog filling the frame), the spot clear of the hard ones that
    covers least of it (round 1's S3 3: bottom centre, on the Open dialog's File name box); within SOFT_TIE of the
    least, C4's last side first (no jump, R174), then bottom centre (C3, build 2b). With blank_for (blank_under), a
    soft region whose part under a spot is blank on the recording doesn't block that spot (build 2b, 05-B r3 03:40).
    Every cue placed off bottom centre records why (placement_reason). split (R557, the plan's): a cue no spot clears
    is split in two (split_cut), each half on two lines, the second placed after the first (C4 holds between them)
    and the next cue after the second (build 2c, Fable 2b #5)."""
    stay = max(1, int(round(style.get("cursor_stay_s", 0.0) / 0.1)))   # cursor samples (one per 0.1 s) that block
    out, prev = [], None
    for c in cues:
        words = c.pop("_words", None)                     # the voice's word times (plan.place), for the split only
        orig = dict(c)
        placed = _place_one(c, prev, clear_for, style, frame, blank_for, stay)
        halves = (_split_place(orig, words, placed, prev, clear_for, style, frame, blank_for, stay)
                  if split and "no clear spot" in (placed.get("placement_warning") or "") else None)
        out += halves or [placed]
        prev = out[-1]
    return out


def _area(cand, rects):
    b = spot_box(cand)
    return sum(max(0, min(b[2], r[2]) - max(b[0], r[0])) * max(0, min(b[3], r[3]) - max(b[1], r[1])) for r in rects)


def _place_one(c, prev, clear_for, style, frame, blank_for, stay):
    """One cue's spot (place_captions' order); c is placed in place and returned."""
    area = _area
    spots = caption_spots(c["text"], style, frame)
    hard, soft, cursor = clear_for(c["start"], c["end"])
    if keeps_side(prev, c, style):                        # its spot first; the far side last (R174: no jump across)
        where = prev["pos"]["where"]
        far = {"left": "right", "right": "left"}.get(where.split("-")[1])
        spots.sort(key=lambda s_: (s_[0] != where, s_[0].split("-")[1] == far))
    cursor_free = lambda cand: sum(1 for r in cursor if _overlaps(spot_box(cand), r)) < stay
    narrower = () if style.get("split_half") else NARROWER   # R557: a split's half stays on two lines

    def soft_for(cand, c=c, soft_all=soft):               # build 2b: a soft region blank under the spot isn't there
        return [r for r in soft_all if not (blank_for and _overlaps(spot_box(cand), r)
                                            and blank_for(cand, r, c["start"], c["end"]))]
    pick, chars = None, None
    want = c.pop("prefer", None)                          # R413 (C8): a step's caption_spot, or R521 (C2): David's
    lines_ = c.pop("prefer_lines", None)                  # corner for the line, tried first; with a line count, that
    davids = c.pop("prefer_override", False) or bool(lines_)   # wrap at that spot (David: "lower left, four lines"),
    ov_cand = None                                        # over a soft area (the dialog the line is about) but never
    core = ([Why((r[0] + SUBJECT_PAD_PX, r[1] + SUBJECT_PAD_PX, r[2] - SUBJECT_PAD_PX, r[3] - SUBJECT_PAD_PX),
                 r.why, getattr(r, "at", None)) if getattr(r, "why", "") == "the line's subject" else r for r in hard]
            if want and davids else hard)                 # build 2c, 2d (Fable 2c #5): David's corner, with a line
    # count or without, is tested against what it covers, not the house pad round a line's subject
    if c.pop("prefer_over_changes", False) and want and davids:   # stage 3 (05-C C11): his corner over what changes
        core = [r for r in core if "(R477)" not in (getattr(r, "why", "") or "")]   # under the cue, by his call
    if want and lines_:                                   # a hard one, unless no spot at all is clear (below)
        cand = ov_cand = override_spot(c, style, frame, want, lines_)
        if spot_clear(cand, core, [], cursor, stay):      # build 2c: David's corner yields to what it covers, not
            # to the house pad round a line's subject (04-C p2.07: 6 px under "Weather Delay", inside the pad only)
            pick = cand
            c["caption_override"] = f"{want}, {cand[5].count(chr(10)) + 1} lines"
        else:                                             # still checked: something hard is there, so the house order
            covers = covers_what(cand, core, cursor, stay)   # C12 (R625): what it would cover, named (words only)
            c["placement_warning"] = (f"caption override {want}, {lines_} lines, covers something that must stay "
                                      "clear (R521: the corner's own wraps, else the house order)"
                                      + (": it would cover " + covers_text(covers) if covers else ""))
            c["pin_refused"] = {"asked": f"{want}, {lines_} line{'' if lines_ == 1 else 's'}", "covers": covers}
        want = None if pick else want                     # the corner alone, in its own wraps, is tried next
    works = len({tuple(round(v) for v in r) for r in cursor}) > 1   # the pointer moves in the frame
    may_yield = bool(want) and not davids and not works and blank_for is not None   # build 2b, narrowed in 2c (Fable
    # 2b #1): only a step's caption_spot with no pointer work yields to C3 where the line's subject under it isn't blank;
    # David's corner (R521) never, and with no blank test soft regions don't move a corner (as before build 2b)
    corner_soft = lambda cand: soft_for(cand) if may_yield else []   # (David: "even where that spot would be
    set_aside = None                                      # workable": over a soft area, never a hard one)
    corner_no = None                                      # C12 (R625): the step's corner something hard refused
    if want and not pick:
        pick = next((cand for cand in spots if cand[0] == want and spot_clear(cand, core, corner_soft(cand), cursor,
                                                                               stay)), None)
        for chars_ in narrower if not pick else ():       # narrower wraps of it before giving it up (round 3: p1.22's
            thin = dict(style, off_centre_max_chars=chars_, off_centre_max_lines=NARROWER_LINES)   # menu edge)
            pick = next((cand for cand in caption_spots(c["text"], thin, frame)
                         if cand[0] == want and spot_clear(cand, core, corner_soft(cand), cursor, stay)), None)
            if pick:
                chars = chars_
                break
        first = next((cand for cand in spots if cand[0] == want), None) if not pick else None   # C12 (R625): the
        covers = covers_what(first, core, cursor, stay) if first else []   # corner's default wrap, for the reason only
        if not pick and davids and not lines_:            # build 2d (Fable 2c #5): his corner alone blocked by
            c["placement_warning"] = (f"caption override {want} covers something that must stay clear (R521: "   # some-
                                      "the corner's own wraps, else the house order)"   # thing hard, said as the
                                      + (": it would cover " + covers_text(covers) if covers else ""))
            # form with lines says it (that form's warning stands when both fail)
            c["pin_refused"] = {"asked": want, "covers": covers}
        if not pick and may_yield and any(cand[0] == want and spot_clear(cand, hard, [], cursor, stay)
                                          for cand in spots):
            set_aside = want                              # clear but for the subject: set aside, and said
        if not pick and not davids and not set_aside and covers:   # C12 (R625): a step's caption_spot (R413) that
            corner_no = want                              # something hard or a staying pointer refuses: said on the
            c["corner_refused"] = (f"the step's caption corner {want} not taken: it would cover "   # cue (no plan
                                   f"{covers_text(covers)}")   # warning: the line check lists it)
    if pick and want and pick[0] == want and not c.get("caption_override"):
        if davids:                                        # R521: David's corner, recorded as his (the checks read it)
            c["caption_override"] = f"{want}, {pick[5].count(chr(10)) + 1} lines"
        else:
            c["placement_corner"] = want                  # build 2b: the step's own corner placed it (in the reason)
    if not pick and keeps_side(prev, c, style):           # C4: the last cue's side, at the default width, else at the
        pick = next((cand for cand in spots if cand[0] == prev["pos"]["where"]   # narrower width it took (round 2's
                     and spot_clear(cand, hard, soft_for(cand), cursor, stay)), None)   # S3: "through one manifest."
        for chars_ in narrower if not pick and prev["pos"].get("chars") else ():   # jumped to the top centre; Fable
            thin = dict(style, off_centre_max_chars=chars_, off_centre_max_lines=NARROWER_LINES)   # 2b #4 and r2 N5:
            pick = next((cand for cand in caption_spots(c["text"], thin, frame)   # the widest wrap that clears it,
                         if cand[0] == prev["pos"]["where"] and spot_clear(cand, hard, soft_for(cand), cursor, stay)),
                        None)                             # never narrower than the spot needs)
            if pick:
                chars = chars_
                break
    if not pick:
        pick = next((cand for cand in spots if spot_clear(cand, hard, soft_for(cand), cursor, stay)), None)
    for chars_ in narrower if not pick else ():           # C3 (round 2, S3 18): before covering anything, a side
        thin = dict(style, off_centre_max_chars=chars_, off_centre_max_lines=NARROWER_LINES)   # spot wrapped
        sides = [x for x in caption_spots(c["text"], thin, frame)   # narrower, into the room beside a wide
                 if not x[0].endswith("centre")]                      # visual (the empty canvas right of the
        sides.sort(key=lambda s_: [x[0] for x in spots].index(s_[0]))   # heat map), in the C4 order
        pick = next((cand for cand in sides if spot_clear(cand, hard, soft_for(cand), cursor, stay)), None)
        if pick:
            chars = chars_
            break
    if not pick:                                          # no spot clear of the soft ones: the least soft cover
        off_hard = [cand for cand in spots if not any(_overlaps(spot_box(cand), r) for r in hard)]
        free_ = [cand for cand in off_hard if cursor_free(cand)]
        least = min((area(cand, soft_for(cand)) for cand in free_), default=0)
        tie = lambda cand: area(cand, soft_for(cand)) <= SOFT_TIE * least   # build 2b, 2c (Fable 2b #3, #4): C4's
        same = [cand for cand in free_ if keeps_side(prev, c, style)        # last side first (a dialog the last cue
                and cand[0] == prev["pos"]["where"]]                        # sat on already, its tail stays: round
        centre = [cand for cand in free_ if cand[0] == "bottom-centre" and tie(cand)]   # 2's S3 "a data source."; no
        if same:                                          # jump, R174), then bottom centre within SOFT_TIE of the
            pick = min(same, key=lambda cand: area(cand, soft_for(cand)))   # least (C3), else the least (bottom
        elif centre:                                      # centre's two wraps: the one covering less, the default)
            pick = min(centre, key=lambda cand: area(cand, soft_for(cand)))
        elif off_hard:                                    # min keeps the order on a tie: the last spot, its side
            pick = min(off_hard, key=lambda cand: (not cursor_free(cand), area(cand, soft_for(cand))))
    if not pick and ov_cand is not None:                  # R521: no spot is clear of everything, so David's own
        pick = ov_cand                                    # corner and line count, as he asked (03-C 00:42: the full
        c["caption_override"] = f"{ov_cand[0]}, {ov_cand[5].count(chr(10)) + 1} lines"   # sheet's box left none)
        covers = covers_what(ov_cand, hard, cursor, stay)   # C12 (R625): what it sits on, named (words only)
        c["placement_warning"] = (f"no clear spot; the caption override's {ov_cand[0]} taken (R521), covering "
                                  f"{area(ov_cand, hard):.0f} px2 of what must stay clear"
                                  + (": " + covers_text(covers) if covers else ""))
        c.pop("pin_refused", None)                        # taken as asked, not refused
    if not pick and mark_first(style):                   # R629: nothing clear of everything; a click target and its
        pick, chars_m = _mark_clear_pick(c, spots, hard, soft_for, cursor_free, style, frame, narrower, prev)   # mark
        if pick:                                          # stay clear, the dialog takes the cover
            chars = chars_m or chars
            c["placement_warning"] = "; ".join(x for x in (c.get("placement_warning"),
                                                          f"no clear spot; {pick[0]} clears every click target and "
                                                          "mark, covering least of the dialog (R629)") if x)
    if not pick:                                          # nothing clear: the spot that covers least of it (hard
        pick = min(spots, key=lambda cand: (area(cand, hard), area(cand, soft_for(cand))))   # first)
        c["placement_warning"] = "; ".join(x for x in (c.get("placement_warning"),   # (an override's own,
                                                      f"no clear spot; {pick[0]} covers least") if x)   # kept: R521)
    if pick[0] != "bottom-centre":                        # build 2b (C3): why not bottom centre, named
        c["placement_reason"] = off_centre_reason(c, pick, prev, style, frame, hard, soft_for, cursor, stay)
    else:
        c.pop("placement_reason", None)
    if set_aside and pick[0] != set_aside:
        c["corner_set_aside"] = (f"the step's caption corner {set_aside} set aside: it covers the line's subject "
                                 "and no pointer works there (C3; R413 is for the pointer's work)")
    if corner_no and pick[0] == corner_no:                # C12: no spot was clear and it landed there all the same
        c.pop("corner_refused", None)
    name, x, y, bw, _, c["text"] = pick
    c["pos"] = {"where": name, "cx": round(x + bw / 2, 1), "y": round(y, 1), **({"chars": chars} if chars else {})}
    return c


MARK_FIRST_KEY = "mark_outranks_dialog"   # R629: the exercise's captions setting (06-A and each new exercise; absent:
                                          # today's fallback, so no passed video's cues move)
DIALOG_WHY = ("(R477)", "the line's subject")   # R629: keep-outs a caption may partly cover when nothing is clear (a
                                                # dialog that opens, what the line is about); every other hard one
                                                # (a click target, its mark, a click ring, a card or the oval) stays


def mark_first(style):
    """R629 (David, 2026-11-19, 06-A 03:51.3 and 06:09.5: two OK boxes under captions): on for an exercise whose
    captions settings say mark_outranks_dialog: true. The checks (checks_r52x caption_over) read it too."""
    return bool((style or {}).get(MARK_FIRST_KEY))


def dialogish(r):
    """R629: a keep-out the caption may partly cover where no spot is clear (DIALOG_WHY)."""
    why = getattr(r, "why", "") or ""
    return any(k in why for k in DIALOG_WHY)


FRAME_WIDE_SHARE = 0.5   # R629: a keep-out over at least this share of the frame (a click target logged as its whole
                         # window, zoomed: 06-A p2.18's OK, frame box -837,-294 to 2564,1556) no spot can clear


def strict_keep(hard, frame=(1920, 1080)):
    """R629: the keep-outs a caption never covers when it may partly cover a dialog: hard, not dialogish, and not
    frame-wide (no spot clears one of those, so it would rule out every spot and send the cue back to covering the
    mark; _mark_clear_pick weighs it with the dialog's)."""
    W, H = frame
    def wide(r):
        return (max(0, min(W, r[2]) - max(0, r[0])) * max(0, min(H, r[3]) - max(0, r[1]))
                >= FRAME_WIDE_SHARE * W * H)
    return [r for r in hard if not dialogish(r) and not wide(r)]


def _mark_clear_pick(c, spots, hard, soft_for, cursor_free, style, frame, narrower, prev):
    """R629: where no spot (nor narrower wrap) clears everything, the spot clear of every hard keep-out that isn't a
    dialog's (dialogish: a click target, its mark, a click ring, a card, the oval stay hard) that covers least of the
    dialog and the soft regions, the pointer's stay counted first; the nine spots in their default wrap, then the side
    spots in the narrower wraps (C3's order). C4's last spot wins a tie within SOFT_TIE. Returns (spot, chars) or
    (None, None): then the house's least-cover fallback, as before."""
    strict = strict_keep(hard, frame)
    rest = [r for r in hard if dialogish(r)]
    wide = [r for r in hard if not dialogish(r) and not any(r is s_ for s_ in strict)]   # Fable F06A r2 S3: a
    cands = [(cand, None) for cand in spots]              # frame-wide box is weighed, not free (below)
    if narrower:                                          # the three- and four-line side wraps R521 allows, as the
        flat = " ".join(c["text"].split())                # check offers them (checks_r52x.caption_spots_r521; Fable
        longest = max((len(w) for w in flat.split()), default=1)   # F06A S3); a split's half stays on two lines
        for n_ in (3, 4):
            ch_ = max(longest, math.ceil(len(flat) / n_) + 2)
            st_ = dict(style, off_centre_max_chars=ch_, off_centre_max_lines=n_)
            cands += [(x, ch_) for x in caption_spots(c["text"], st_, frame)
                      if not x[0].endswith("centre") and x[5].count(chr(10)) + 1 <= n_]
    for chars_ in narrower:
        thin = dict(style, off_centre_max_chars=chars_, off_centre_max_lines=NARROWER_LINES)
        cands += [(x, chars_) for x in caption_spots(c["text"], thin, frame) if not x[0].endswith("centre")]
    ok = [(cand, ch) for cand, ch in cands if not any(_overlaps(spot_box(cand), r) for r in strict)]
    if not ok:
        return None, None
    free = [x for x in ok if cursor_free(x[0])] or ok
    box_a = lambda cand: max(1.0, (spot_box(cand)[2] - spot_box(cand)[0]) * (spot_box(cand)[3] - spot_box(cand)[1]))
    ref = max(box_a(cand) for cand, _ in ok)              # a frame-wide box costs the share of the spot it covers
    share = lambda cand: ref * min(1.0, _area(cand, wide) / box_a(cand)) if wide else 0.0   # times one constant,
    base = min(share(cand) for cand, _ in free)           # less the least of it (Fable F06A r3 M1: a constant in the
    cost = lambda cand: _area(cand, rest) + _area(cand, soft_for(cand)) + share(cand) - base   # SOFT_TIE ratio kept
    # a cue on the dialog's middle at 00:58.5): one box over the whole frame weighs nothing, a left-55% one pushes right
    least = min(cost(cand) for cand, _ in free)
    if keeps_side(prev, c, style):
        same = [x for x in free if x[0][0] == prev["pos"]["where"] and cost(x[0]) <= SOFT_TIE * least + 1e-6]
        if same:
            return min(same, key=lambda x: cost(x[0]))
    return min(free, key=lambda x: cost(x[0]))


def off_centre_reason(c, pick, prev, style, frame, hard, soft_for, cursor, stay):
    """Build 2b (C3: bottom centre unless something there is in the way): why a cue was placed at pick, not bottom
    centre: what lies under bottom centre in each of its wraps (keep_clear's boxes say what they are), David's own
    corner, or C4's last side; an empty string when nothing names one (checks_r52x.check_caption_reason lists it)."""
    bits = []
    if c.get("caption_override"):
        bits.append(f"David's corner ({c['caption_override']}, R521)")
    elif c.get("placement_corner") == pick[0]:
        bits.append(f"the step's caption corner {pick[0]} (make_steps.py; R413 while the pointer works)")
    under = []
    for cand in caption_spots(c["text"], style, frame):
        if cand[0] != "bottom-centre":
            continue
        b = spot_box(cand)
        under += [getattr(r, "why", "") or "something kept clear" for r in hard if _overlaps(b, r)]
        under += [(getattr(r, "why", "") or "a region") + " (soft)" for r in soft_for(cand) if _overlaps(b, r)]
        if sum(1 for r in cursor if _overlaps(b, r)) >= stay:
            under.append("the pointer stays there (R133)")
    if under:
        bits.append("bottom centre covers " + ", ".join(dict.fromkeys(under)))
    elif keeps_side(prev, c, style) and prev["pos"]["where"] == pick[0]:
        bits.append(f"C4: keeps the last cue's {pick[0]}")
    return "; ".join(bits)


SOFT_TIE = 1.5                      # build 2b (C3): bottom centre over a soft region everywhere, within this of the least
BLANK_TOL = 40                      # build 2b (C3): grey levels from the region's median that still count as blank
BLANK_SHARE = 0.97                 # and this share of the grey copy's cells (5 px each) within it: nothing there


def blank_under(run_dir, segs, keys, W, H, style):
    """Build 2b (C3, 05-B r3 03:40 and 05-A r7 01:22: a crosstab's or chart's result region kept "clear where possible"
    spans most of the frame, so every spot touched it and the least-covering one, top left, won over a bottom centre
    with nothing under it): a test (cand, soft box, t0, t1) -> True where the part of the soft box under the spot is
    blank on the recording (pipeline.edit.changes' grey copy, through the camera at rest at the cue's start, middle
    and end): BLANK_SHARE of its cells within BLANK_TOL of their median. captions.blank_soft false, or no recording:
    None (soft regions block as before)."""
    if not style.get("blank_soft", True):
        return None
    from pipeline.edit import changes
    state = {}

    def frames():
        if "f" not in state:
            try:
                state["f"] = changes.load(run_dir)
            except Exception:
                state["f"] = None
        return state["f"]
    memo = {}
    gw, gh = changes.SIZE

    def test(cand, r, t0, t1):
        f = frames()
        if f is None:
            return False
        b = spot_box(cand)
        ix = (max(b[0], r[0]), max(b[1], r[1]), min(b[2], r[2]), min(b[3], r[3]))
        if ix[2] <= ix[0] or ix[3] <= ix[1]:
            return True
        key = (tuple(round(v) for v in ix), round(t0, 3), round(t1, 3))
        if key in memo:
            return memo[key]
        ok = True
        for tm in (t0 + 0.05, (t0 + t1) / 2, t1 - 0.05):
            tm = at_rest(keys, tm, t0, t1)
            src = changes.src_at(segs, tm)
            if src is None:
                continue
            i = min(len(f) - 1, max(0, int(round(src * changes.RATE))))
            sc, cx, cy = cam.cam_at(keys, tm, W, H)
            x0, x1 = cx + (ix[0] - W / 2) / sc, cx + (ix[2] - W / 2) / sc
            y0, y1 = cy + (ix[1] - H / 2) / sc, cy + (ix[3] - H / 2) / sc
            fx, fy = gw / W, gh / H
            a0, a1 = max(0, int(x0 * fx)), min(gw, int(math.ceil(x1 * fx)))
            b0, b1 = max(0, int(y0 * fy)), min(gh, int(math.ceil(y1 * fy)))
            if a1 <= a0 or b1 <= b0:
                continue
            import numpy as np
            cell = f[i, b0:b1, a0:a1].astype(int)
            med = int(np.median(cell))
            if (abs(cell - med) <= BLANK_TOL).mean() < BLANK_SHARE:
                ok = False
                break
        memo[key] = ok
        return ok
    return test


BOX_KEYS = ("box", "boxes", "extra", "fixed", "keep_clear")   # build 4a, item 8: the keys a step's boxes sit under


def norm_boxes(o, where="", fixed=None):
    """Build 4a, item 8 (05-B's formula box drew from the wrong corner): every [x0, y0, x1, y1] under a BOX_KEYS key,
    at any depth of a step list or overlay round, put in order (x0 < x1, y0 < y1), in place. Returns the paths it
    fixed. A {x, y, w, h} box with a negative w or h is turned the same way."""
    fixed = [] if fixed is None else fixed
    if isinstance(o, dict):
        if {"x", "y", "w", "h"} <= set(o) and all(isinstance(o[k], (int, float)) for k in "xywh") and (
                o["w"] < 0 or o["h"] < 0):
            if o["w"] < 0:
                o["x"], o["w"] = o["x"] + o["w"], -o["w"]
            if o["h"] < 0:
                o["y"], o["h"] = o["y"] + o["h"], -o["h"]
            fixed.append(where)
        for k, v in o.items():
            here = f"{where}.{k}" if where else str(k)
            if k in BOX_KEYS and _is_box(v) and (v[0] > v[2] or v[1] > v[3]):
                v[0], v[2] = min(v[0], v[2]), max(v[0], v[2])
                v[1], v[3] = min(v[1], v[3]), max(v[1], v[3])
                fixed.append(here)
            elif k in BOX_KEYS and isinstance(v, list) and v and all(_is_box(b) for b in v):
                for i, b in enumerate(v):
                    if b[0] > b[2] or b[1] > b[3]:
                        b[0], b[2] = min(b[0], b[2]), max(b[0], b[2])
                        b[1], b[3] = min(b[1], b[3]), max(b[1], b[3])
                        fixed.append(f"{here}[{i}]")
            else:
                norm_boxes(v, here, fixed)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            norm_boxes(v, f"{where}[{i}]", fixed)
    return fixed


def _is_box(v):
    return isinstance(v, list) and len(v) == 4 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


CARD_TEXT = (0.1, 0.25, 0.9, 0.72)   # build 4a: a full-frame chapter card's kicker and title (share of the frame)


def card_clear(clear_for, spans, W, H):
    """Build 4a, item 8 (05-B's first cue went top left, placed against the recording the Part 1 card hides): a cue
    that starts under a full-frame chapter card (spans: [(t0, t1)] of each R272 card, from its line's first word for
    card_s) is placed against the card: only the card's text keeps clear, plus whatever the recording has from the
    card's exit to the cue's end. Other cues: clear_for as it was."""
    box = (CARD_TEXT[0] * W, CARD_TEXT[1] * H, CARD_TEXT[2] * W, CARD_TEXT[3] * H)

    def under(t0, t1):
        k = next(((a, b) for a, b in spans if a - 1e-3 <= t0 < b), None)
        if k is None:
            return clear_for(t0, t1)
        named = Why(box, "the chapter card's text (R272)", (max(k[0], t0), min(k[1], t1)))   # C12 (R625): the same
        if t1 <= k[1]:                                    # box, saying what it is (a refused pin's reason names it)
            return [named], [], []
        clear, soft, cursor = clear_for(k[1], t1)
        return [named] + list(clear), soft, cursor
    return under


def lit_text_zoom(words, box, floor, fit, cap):
    """Build 4a, item 3 (05-A p2.16's AGG pill: K7 at 04:03 under a 1.19x shot): the least zoom at which a spotlight's
    lit text reaches K7's floor, by K7's own measure (OCR word heights in recording px, named_area's cache). words:
    [(text, x, y, w, h)] at the spotlight's full draw; box: its lit region; fit: the most zoom at which the lit region
    still fits the frame's safe area. Returns (zoom or None, text_h or None, why): None when no word is lit, or the
    text reads at full frame; capped at fit and cap (why says so)."""
    x0, y0, x1, y1 = box
    hs = sorted(w[4] for w in words if w[4] >= 4 and x0 <= w[1] + w[3] / 2 <= x1 and y0 <= w[2] + w[4] / 2 <= y1)
    if not hs:
        return None, None, "no lit words"
    h = hs[len(hs) // 2]
    if h >= floor:
        return None, h, "reads at full frame"
    from pipeline.edit import named_area
    z = named_area.zoom_to_pass(h, floor, cap=cap) or cap
    why = ""
    if z > fit:
        z, why = round(fit, 2), f"the lit region fits only {fit:.2f}x"
    return (z if z > 1.0 else None), h, why


def named_items(run_dir, narration, segs, doc, st, tl):
    """R565 (loop build 5c): named_area.areas' items (each line's named terms, numbers and `reads` on the recording,
    OCR cached per take) and line_jobs' mentions (found or not) for the camera's named beats (zoom.named_beats);
    (None, None) without a recording or on a fault of its own (said in the notes: the camera then plans as build 5b's,
    and the plan carries no `named_zoom`, so the check stops as build 5b's rather than listing every term unfound)."""
    if not (Path(run_dir) / "raw.mp4").exists():
        return None, None
    from pipeline.edit import named_area
    by_id = {s_["id"]: s_ for s_ in doc["steps"]}
    ignore = (st.get("checks") or {}).get("named_ignore", [])
    try:
        items, _ = named_area.areas(run_dir, narration, segs, by_id, named_area.cache_dir(run_dir), ignore)
        jobs = named_area.line_jobs(narration, by_id, ignore)
    except Exception as e:                                # noqa: BLE001
        tl.notes.append(f"R565 named beats not run (loop build 5c): {type(e).__name__}: {str(e)[-160:]}")
        return None, None
    return items, jobs


def named_subjects(run_dir, narration, segs, doc, st, tl):
    """C2, R182 (loop build 2): the on-screen boxes of the terms each line names, the numbers it says and its step's
    `reads`, found by OCR on the recording (pipeline.edit.named_area, cached per take), as hard keep_clear subjects
    for the whole line. captions.named_keep_clear false, or no recording: none."""
    if not st["captions"].get("named_keep_clear", True) or not (Path(run_dir) / "raw.mp4").exists():
        return []
    from pipeline.edit import named_area
    try:
        items, cache = named_area.areas(run_dir, narration, segs, {s_["id"]: s_ for s_ in doc["steps"]},
                                        named_area.cache_dir(run_dir),
                                        (st.get("checks") or {}).get("named_ignore", []))
    except Exception as e:                                # no ffmpeg or OCR: placed as before, and said
        tl.notes.append(f"named keep-clear not run (C2, loop build 2): {type(e).__name__}: {str(e)[-160:]}")
        return []
    tl.notes.append(f"named keep-clear (C2, loop build 2): {len(items)} named terms on screen; OCR cache "
                    f"{cache.stats['hit']} hit, {cache.stats['read']} read"
                    + (f"; the cache not written ({cache.stats['write_error']}): the next plan reads again"
                       if cache.stats.get("write_error") else ""))   # build 2c (Fable 2b #7): said, not swallowed
    return named_area.subjects_for(items)


OVAL_HANDOVER_S = 4.0              # pip.MIN_STAY_S: the oval is up from the body's first frame at least this long
OVAL_OUTRO_S = 1.8                  # pip.OUTRO_S (0.8) and a second's margin: the outro's oval takes over here


def oval_keep_out(ex_dir, st, W, H, T):
    """X6, R231 (loop build 2; evidence rows 15 and 22: 05-B's "no corner clear at the body's first frame", 05-C's
    final refused for the outro oval over p2.12's last caption): the oval's place is decided by pip.py after the
    captions, but two of its moments are fixed whatever it picks: it is up from the body's first frame (for at least
    MIN_STAY_S) and the outro's oval takes over in the last OUTRO_S. The captions there keep off the oval's home
    corner (pip.HOME[0], bottom right; its box grown by CLEAR_PX), so pip always has a corner clear of every caption at
    both moments. Only for an exercise with an avatar (a pip_*.json beside its steps); captions.oval_keep_clear false:
    none. [(t0, t1, screen box)] for keep_clear's screen boxes."""
    if not st["captions"].get("oval_keep_clear", True) or not any(Path(ex_dir).glob("pip_*.json")):
        return []
    from pipeline.edit import pip
    cx, cy = pip.corners(W, H)[pip.HOME[0]]
    g = pip.CLEAR_PX
    box = (cx - pip.OVAL_W / 2 - g, cy - pip.OVAL_H / 2 - g, cx + pip.OVAL_W / 2 + g, cy + pip.OVAL_H / 2 + g)
    return [(0.0, OVAL_HANDOVER_S, box), (max(0.0, T - OVAL_OUTRO_S), T + 1.0, box)]


SPLIT_AT = re.compile(r",\s+|;\s+|\s+(?=(?:and|but|so|then|while|which|where|because)\b)")
SPLIT_MIN_CHARS = 16                # R557: each half at least this long, or no split
SPLIT_MIN_S = 1.2                   # R557: and on screen at least this long (C1's reading time for two short lines)
SPLIT_OFF_OPENS = False             # build 2d (Fable 2c #1): True refuses a split where no spot clears either half and
                                    # a half would sit on what opens under the cue (R477). False (the default): such
                                    # halves are kept by R557's rule (each covers under half of what the whole cue
                                    # would), their "no clear spot" warning said: refused, the whole cue sat on more of
                                    # the same window on every module 05 case (05-D 172.2 s: 376,215 px2 whole against
                                    # 148,845 and 161,582 for the halves; 05-A 90.5 s: 167,388 against 68,734 and 0),
                                    # and A5 and C11 of David's items got worse (build2d/stills/items_*.jpg)


def split_cut(c, words=None):
    """R557: the cue's two halves [(text, start, end)] at its natural break nearest the middle (a comma, a semicolon,
    or before and/but/so/then/while/which/where/because), each at least SPLIT_MIN_CHARS long and on screen at least
    SPLIT_MIN_S; None where no break qualifies. Build 2c (Fable 2b #5): timed by the words' own times where the voice's
    are given (words: [(edit t, char offset in the cue's flat text)], plan.place), else by its share of the
    characters. The planner's split and the checks' (checks_r52x.split_halves) are this one."""
    flat = " ".join(c["text"].split())
    dur = c["end"] - c["start"]
    got = []
    for m in SPLIT_AT.finditer(flat):
        if not (SPLIT_MIN_CHARS <= m.start() and len(flat) - m.end() >= SPLIT_MIN_CHARS):
            continue
        a = flat[:m.start() + (1 if flat[m.start()] in ",;" else 0)].strip()
        b = flat[m.end():].strip()
        tm = next((t for t, off in words or () if off >= m.end()), None)   # the second half's first word, spoken
        if tm is None or not c["start"] < tm < c["end"]:
            tm = c["start"] + dur * len(a) / (len(a) + len(b))
        tm = round(tm, 3)
        if tm - c["start"] >= SPLIT_MIN_S and c["end"] - tm >= SPLIT_MIN_S:
            got.append((abs(m.start() - len(flat) / 2), a, b, tm))
    if not got:
        return None
    _, a, b, tm = min(got, key=lambda g: g[0])
    return [(a, c["start"], tm), (b, tm, c["end"])]


def half_style(txt, style):
    """R557: a split's half on two lines: its text wrapped at half its length (and its longest word), and the style
    that keeps it there (split_half: no narrower side wraps). The planner places with it and the checks test with it
    (Fable 2b #14)."""
    chars = max(max(len(w) for w in txt.split()), math.ceil(len(txt) / 2) + 2)
    return _wrap(txt, chars), dict(style, max_chars=chars, off_centre_max_chars=chars, off_centre_max_lines=2,
                                   split_half=True)


def half_spots(txt, style, frame):
    """The spots a split's half may take (caption_spots in half_style), for the checks."""
    text, st_ = half_style(txt, style)
    return caption_spots(text, st_, frame)


def cue_words(cues, words, display, start):
    """Build 2c (Fable 2b #5): each cue's spoken words as [(edit t, char offset in the cue's flat text)] (its `_words`,
    read by place_captions' split and dropped there), from the line's timed words (start, end, char span in display;
    edit time = start + the word's). A cue whose words can't be found in its text gets none (timed by characters)."""
    for c in cues:
        flat, pos, got = " ".join(c["text"].split()), 0, []
        for w in words:
            t = start + w["start"]
            if not c["start"] - 1e-3 <= t < c["end"] - 1e-3:
                continue
            tok = display[w["char"][0]:w["char"][1]]
            i = flat.find(tok, pos) if tok else -1
            if i < 0:
                got = None
                break
            got.append((round(t, 3), i))
            pos = i + len(tok)
        if got:
            c["_words"] = got


def _hard_cover(c, style, clear_for, why=None, strict=False, frame=(1920, 1080)):
    """The px2 of what must stay clear (keep_clear's hard boxes) that a placed cue covers; with why, only the boxes
    whose reason holds it (build 2d: "(R477)", what opens under the cue); strict (R629): only those no dialog's cover
    excuses (not dialogish: a click target, its mark, a ring, a card)."""
    lines = c["text"].split(chr(10))
    w = max(len(l) for l in lines) * style["size_px"] * 0.6 + 2 * style["pad_x_px"]
    h = len(lines) * style["size_px"] * style["line_height"] + 2 * style["pad_y_px"]
    b = (c["pos"]["cx"] - w / 2, c["pos"]["y"], c["pos"]["cx"] + w / 2, c["pos"]["y"] + h)
    hard = [r for r in clear_for(c["start"], c["end"])[0] if why is None or why in (getattr(r, "why", "") or "")]
    hard = strict_keep(hard, frame) if strict else hard
    return sum(max(0, min(b[2], r[2]) - max(b[0], r[0])) * max(0, min(b[3], r[3]) - max(b[1], r[1])) for r in hard)


def far_apart(a, b):
    """Build 2d (Fable 2c #2): two caption spots on opposite sides of the frame, left and right or top and bottom (a
    diagonal too): a caption that goes from one to the other inside one sentence crosses the frame."""
    (ra, ca), (rb, cb) = a.split("-"), b.split("-")
    return {ra, rb} == {"top", "bottom"} or {ca, cb} == {"left", "right"}


def _joint_spot(cut, order, clear_for, style, frame, blank_for, stay):
    """Build 2d (Fable 2c #2): the first spot in `order` that both of a split's halves can hold, each in its own two-line
    wrap (half_style) and by the planner's test (spot_clear: hard, soft unless blank there, the pointer): [(half's
    text, start, end, cand, its style, hard, soft_for, cursor)] for the two halves, or None."""
    tests = []
    for txt, t0, t1 in cut:
        text, st_ = half_style(txt, style)
        hard, soft, cursor = clear_for(t0, t1)
        soft_for = (lambda cand, soft=soft, t0=t0, t1=t1: [r for r in soft if not (
            blank_for and _overlaps(spot_box(cand), r) and blank_for(cand, r, t0, t1))])
        tests.append((text, t0, t1, caption_spots(text, st_, frame), st_, hard, soft_for, cursor))
    for name in order:
        got = []
        for text, t0, t1, spots, st_, hard, soft_for, cursor in tests:
            cand = next((x for x in spots if x[0] == name and spot_clear(x, hard, soft_for(x), cursor, stay)), None)
            if cand is None:
                break
            got.append((text, t0, t1, cand, st_, hard, soft_for, cursor))
        if len(got) == 2:
            return got
    return None


def _split_place(orig, words, whole, prev, clear_for, style, frame, blank_for, stay):
    """R557 (05-C 04:27, David 2026-11-11: a caption between a chart's two axes): a cue no spot clears, split at
    split_cut into two cues on two lines each, placed in order: the first after the cue before (C4), the second after
    the first, so C4 holds between the halves (build 2c, Fable 2b #5: placed alone, 14 of 33 pairs changed spot within
    one sentence). The first half tries the cue's own preferred corner (David's corner first, R521), the second only
    where the first took it. Build 2d (Fable 2c #2): where the halves land on different spots, a spot both can hold
    comes first (C4's last side, the first half's, then the house order); where none is and the second half would go to
    the far side of the frame (far_apart: left to right, top to bottom), the split isn't made: the whole cue stays as
    placed and its warning says so. Kept when both halves find a clear spot, or when each covers under half of what the
    whole cue covered (the axes either side); else None (the cue stays as placed, its warning standing). Each half is
    kept clear of what opens under its whole cue (changes_for, Fable 2c #1)."""
    cut = split_cut(orig, words)
    if not cut:
        return None
    halves = []
    for i, (txt, t0, t1) in enumerate(cut):
        text, st_ = half_style(txt, style)
        h = {k: v for k, v in orig.items() if k not in ("pos", "placement_warning", "text", "start", "end",
                                                         "caption_override", "placement_reason", "placement_corner",
                                                         "prefer", "prefer_lines", "prefer_override")}
        h.update(start=t0, end=t1, text=text)
        want = orig.get("prefer")
        if want and (i == 0 or halves[0]["pos"]["where"] == want):
            h["prefer"] = want
            if orig.get("prefer_override") or orig.get("prefer_lines"):
                h["prefer_override"] = True               # David's corner (R521), never set aside
        halves.append(_place_one(h, halves[-1] if halves else prev, clear_for, st_, frame, blank_for, stay))
    davids = orig.get("prefer_override") or orig.get("prefer_lines")
    if davids and any(h["pos"]["where"] != orig.get("prefer") for h in halves):
        return None                                       # build 2c (sweep): a cue on David's corner (R521) is split
        # only where both halves stay on it (05-D r4 01:55); else it stays there whole, as approved (03-B p2.04 and
        # 04-C p2.03 had gone to other spots)
    a, b = halves[0]["pos"]["where"], halves[1]["pos"]["where"]
    if a != b and not davids:                             # build 2d (Fable 2c #2): a spot both halves hold, first
        order = ([prev["pos"]["where"]] if keeps_side(prev, halves[0], style) else []) + [a] + list(SPOT_NAMES)
        if keeps_side(prev, halves[0], style):            # C4's far side last, as _place_one orders it
            far = {"left": "right", "right": "left"}.get(prev["pos"]["where"].split("-")[1])
            order.sort(key=lambda n: n.split("-")[1] == far and n != prev["pos"]["where"])
        joint = _joint_spot(cut, list(dict.fromkeys(order)), clear_for, style, frame, blank_for, stay)
        if joint:
            for h, (raw, t0, t1, cand, st_, hard, soft_for, cursor) in zip(halves, joint):
                name, x, y, bw, _, h["text"] = cand
                h["pos"] = {"where": name, "cx": round(x + bw / 2, 1), "y": round(y, 1)}
                for k in ("placement_warning", "placement_corner", "corner_set_aside", "corner_refused"):
                    h.pop(k, None)
                if orig.get("prefer") and name != orig["prefer"]:   # build 4a (2d's note 6): said, as _place_one does
                    h["corner_set_aside"] = (f"the step's caption corner {orig['prefer']} set aside: R557's split "
                                             f"needs a spot both halves hold ({name})")
                h["text"] = cand[5]
                if name != "bottom-centre":
                    h["placement_reason"] = off_centre_reason(dict(h, text=raw), cand, prev, st_, frame, hard,
                                                              soft_for, cursor, stay) or "R557: a spot both halves hold"
                else:
                    h.pop("placement_reason", None)
            a = b = joint[0][3][0]
        elif far_apart(a, b):                             # no spot holds both, and the second half would cross the
            note = (f"R557's split not made: its second half would go from {a} to {b}, across the frame "
                    "(build 2d), so the whole cue stays")
            whole["placement_warning"] = "; ".join(x for x in (whole.get("placement_warning"), note) if x)
            return None
    if mark_first(style) and any(_hard_cover(h, style, clear_for, strict=True, frame=frame) > 0 for h in halves):
        note = "R557's split not made: a half would cover a click target or its mark (R629), so the whole cue stays"
        whole["placement_warning"] = "; ".join(x for x in (whole.get("placement_warning"), note) if x)
        return None
    if any("no clear spot" in (h.get("placement_warning") or "") for h in halves):
        before = _hard_cover(whole, style, clear_for)     # neither half clear: kept only when each half covers under
        if not all(_hard_cover(h, style, clear_for) < 0.5 * before for h in halves):   # half of what the whole cue
            return None                                   # covered (the axes either side, R557)
        if SPLIT_OFF_OPENS and any(_hard_cover(h, style, clear_for, "(R477)") > 0 for h in halves):   # build 2d
            note = ("R557's split not made: a half would sit on what opens under the cue (R477), so the whole cue "
                    "stays")
            whole["placement_warning"] = "; ".join(x for x in (whole.get("placement_warning"), note) if x)
            return None
    for h in halves:
        h["split"] = "R557"
    return halves


def repeat_settings(st):
    """R304's values for an exercise: REPEATS under its edit_settings "repeats", the dissolve's length and type from
    cuts.section_transition (1.0 s, "Cross Dissolve") unless set."""
    rs = {**REPEATS, **(st.get("repeats") or {})}
    sec = (st.get("cuts") or {}).get("section_transition") or {}
    rs["dissolve_s"] = rs["dissolve_s"] or sec.get("s", 1.0)
    rs.setdefault("dissolve_type", sec.get("type", "Cross Dissolve"))
    return rs


def repeat_pieces(rest, keep_before_move, tail_s, merge_s=0.05):
    """R304: the rest's kept recording, [[src_in, src_out]]: each rest step from its pointer move (its start plus its
    cue without one) less keep_before_move to its result plus tail_s, the last to its result (the finished state, which
    the hold shows). The still waits between steps (the runner's viewer time and over-recording, the next cue) are cut,
    as the planner cuts them everywhere; pieces that touch are one. rest: the steps' beats (beats()), in order.

    A take recorded after the group was marked has no live marks on the rest (no lines), so its first move is the move
    to the click. One recorded with the rest's lines voiced (Athena's 2026-10-27 take) drew a live mark first, still
    footage under a gesture the edit leaves out (repeat_moves): such a step starts at its move to the click
    (click_move, when it comes before the action), so the gestures' seconds don't count toward speed_max_s (Fable
    L7)."""
    out = []
    for i, s in enumerate(rest):
        a = s.get("move", s.get("start", s["result"]) + s.get("cue", 0.0))
        if s.get("live") and s.get("click_move") is not None and s["click_move"] <= s.get("act", math.inf):
            a = s["click_move"]
        a -= keep_before_move
        z = s["result"] + (tail_s if i < len(rest) - 1 else 0.0)
        z = max(z, s.get("act", z))
        if out and a <= out[-1][1] + merge_s:
            out[-1][1] = max(out[-1][1], z)
        else:
            out.append([a, z])
    return out


def repeat_quiet(pace, next_meta=None):
    """R304, R25 (Fable L2): how far a repeat's sped-up picture may run on past its summarising line's last word. The
    next line starts pause_after_result after the finished state at the earliest, its first word next_meta's first
    word into its clip (REPEAT_FIRST_WORD_S without a voiced next line), and the heard silence from the summarising
    line's last word stays SILENCE_MARGIN_S under max_silence_s, as everywhere in the planner."""
    w0 = next_meta["words"][0]["start"] if next_meta and next_meta.get("words") else REPEAT_FIRST_WORD_S
    return pace["max_silence_s"] - pace["pause_after_result"] - w0 - SILENCE_MARGIN_S


def plan_repeat(tl, src_pos, pieces, t_go, speech_end, rs, quiet_s, still_after, sid, play="auto"):
    """R304 (VIDEO_RULES T9): a repeat group's rest, under its summarising line, appended to the timeline tl at its end.

    src_pos: the source time the picture has reached (the first item's end state); pieces: the rest's kept recording
    (repeat_pieces), whose last ends at the last rest step's result, the finished state; t_go: the summarising line's
    first word (edit s), where the rest starts; speech_end: its last word's end; rs: repeat_settings; quiet_s: how far
    the picture may run on past the line's last word before the finished state arrives (R25: the next line follows the
    finished state by pause_after_result, and the heard silence stays under max_silence_s); still_after: the still
    recording after the finished state (to the next step's own footage); play: the group's "auto", "speed" or
    "dissolve".

    Until t_go, the first item's end state (its still recording at 1x, then a freeze if that runs out). Then:
      * speed (the kept recording rs.speed_max_s, 20 s, or less): every piece at rs.speed (4x), hard cuts between them
        (still frames either side, so `still_cut`: no camera change there). A line shorter than that picture plays it
        faster, up to rs.speed_cap (6x), so the finished state arrives within quiet_s of the line's last word; past the
        cap, a warning (lengthen the line). Never slower than rs.speed: a longer line holds the end state instead.
      * dissolve (longer): the first item's end state dissolves (rs.dissolve_s, 1.0 s) to the finished state, the last
        rest step's result; nothing of the rest is shown. The outgoing picture plays on under the fade (the EditPass
        plays a clip's source past its end for tail_s; Premiere's handle is the same footage), so the lead stops the
        fade and a frame before the rest's first move (pieces[0][0]) and freezes from there; with less still
        recording than that, the fade is shortened to fit (Fable M1). Likewise the incoming clip (the finished state)
        fades in over still_after only: a shorter still recording after it shortens the fade (Fable N2).
    Either way the finished state is then held, at 1x as long as the recording is still and frozen after, for
    rs.hold_s (1.5 s) or to the line's last word, whichever is later. No speed label (R37).
    Returns {mode, speed, kept_s, t0, settled (the finished state's arrival), t1, src: [first, last], src_after, hold_s,
    transition (the dissolve's, for Premiere) or None}."""
    fps = tl.fps
    r0, r1 = pieces[0][0], pieces[-1][1]
    kept = sum(z - a for a, z in pieces)
    mode = play if play in ("speed", "dissolve") else ("speed" if kept <= rs["speed_max_s"] + 1e-6 else "dissolve")
    t_go = max(t_go, tl.T)
    need, still = t_go - tl.T, max(0.0, r0 - src_pos)
    lim, d, frames = still, 0.0, 0                    # lim: how much of the still recording the lead may show
    if mode == "dissolve":                            # Fable M1: the outgoing picture plays on under the fade (its
        full = max(1, round(rs["dissolve_s"] * fps))  # tail, Premiere's handle), so that must be still recording too:
        frames = max(1, min(full, int((still - 1.0 / fps) * fps + 1e-6)))   # the lead stops the fade and a frame
        d = frames / fps                                                     # before the rest's first move; less
        lim = max(0.0, still - d - 1.0 / fps)                                # still recording, a shorter fade
        if frames < full:
            tl.notes.append(f"{sid}: its dissolve is {d:.2f}s, not {full / fps:.2f}s: only {still:.2f}s of still "
                            "recording before the rest's first move to fade from (R304)")
        if still < 2.0 / fps:
            tl.warnings.append(f"{sid}: no still recording before the rest's first move: the dissolve's outgoing "
                               "frame may show it starting (R304)")
    show = min(need, lim)
    tl.clip(src_pos, src_pos + show)                  # the first item's end state, to the line's first word
    pos = src_pos + show
    if need > show + 1e-3:
        tl.hold(pos, need - show, f"{sid}: the summarising line starts after the still recording runs out (R304)")
    if mode == "dissolve" and (not tl.segs or tl.segs[-1]["type"] != "clip"):   # a dissolve runs from a clip (the
        tl.clip(pos, pos + 1.0 / fps)                 # EditPass fades the next one in over its tail): one frame of the
        pos += 1.0 / fps                              # freeze, its tail still footage before r0 (lim's frame)
    info = {"mode": mode, "kept_s": round(kept, 3), "recorded_s": round(r1 - r0, 3), "t0": round(tl.T, 4),
            "src": [round(r0, 4), round(r1, 4)], "transition": None, "speed": None}
    speech = speech_end - tl.T
    if mode == "speed":
        k = rs["speed"]
        if kept / k > speech + quiet_s:               # the picture would outrun the line: faster, to the cap
            k = min(rs["speed_cap"], kept / max(speech + quiet_s, 1e-3))
            tl.notes.append(f"{sid}: its summarising line ({speech:.2f}s) is shorter than its rest at "
                            f"{rs['speed']:g}x ({kept / rs['speed']:.2f}s): played at {k:.2f}x (R304, R25)")
            if kept / k > speech + quiet_s + 1e-3:
                tl.warnings.append(f"{sid}: its summarising line ({speech:.2f}s) is {kept / k - speech:.2f}s shorter "
                                   f"than its rest even at {k:g}x: lengthen the line (say what each gets, R304)")
        k = round(k, 3)
        for i, (a, z) in enumerate(pieces):
            if i or pos < a - 1e-3:
                tl.pending = "cut"                    # a still wait left out: still frames either side
            n0 = len(tl.segs)
            tl.clip(a, z, speed=k)
            if (i or pos < a - 1e-3) and len(tl.segs) > n0:
                tl.segs[n0]["still_cut"] = True
        info["speed"] = k
        settled = tl.T
        hold = max(rs["hold_s"], speech_end - settled)
        want = hold                                   # the finished state's footage after it arrives
        shown = min(want, still_after)
        tl.clip(r1, r1 + shown)                       # at 1x while the recording is still, continuing the last piece
        how = f"sped up {k:g}x"
    else:
        if still_after < d + 1.0 / fps - 1e-6:        # Fable N2, M1's mirror: the incoming clip fades in over its
            frames = max(1, int((still_after - 1.0 / fps) * fps + 1e-6))   # first d seconds, still recording too
            tl.notes.append(f"{sid}: its dissolve is {frames / fps:.2f}s, not {d:.2f}s: only {still_after:.2f}s of "
                            "still recording after the finished state before the next step's move (R304)")
            d = frames / fps
            if still_after < 2.0 / fps:
                tl.warnings.append(f"{sid}: no still recording after the finished state: the dissolve's incoming "
                                   "picture may show the next step starting (R304)")
        hold = max(rs["hold_s"], speech_end - (tl.T + d))
        want = d + hold                               # the incoming clip fades in over its first d seconds
        shown = max(min(want, still_after), d + 1.0 / fps)
        n0 = len(tl.segs)
        tl.pending = "cut"
        t_cut = tl.T
        tl.clip(r1, r1 + shown)
        seg, prev = tl.segs[n0], tl.segs[n0 - 1]
        seg.update(transition_in="cut", transition_frames=frames, still_cut=True)   # no camera change under it
        prev["tail_s"] = round(d, 4)                  # the outgoing picture plays on under the fade (its handle)
        settled = t_cut + d
        info["transition"] = {"t": round(t_cut, 4), "s": round(d, 4), "type": rs["dissolve_type"], "align": "start",
                              "repeat": sid, "skipped_s": round(r1 - pos, 3)}
        how = f"a {d:.2f}s dissolve to the finished state"
    if want > shown + 1e-3:                           # the recording moves on (the next step): a freeze for the rest
        tl.hold(r1 + shown, want - shown, f"{sid}: the finished state, held (R304)")
    info.update(settled=round(settled, 4), t1=round(tl.T, 4), hold_s=round(hold, 3), src_after=round(r1 + shown, 4))
    tl.notes.append(f"{sid}: the repeat's rest, {kept:.2f}s of recording ({r1 - r0:.2f}s with the waits), {how} from "
                    f"{info['t0']:.2f}s; the finished state from {settled:.2f}s, held {hold:.2f}s to {tl.T:.2f}s "
                    "(R304)")
    return info


def repeat_moves(moves, rest):
    """R304: no marks while a repeat's rest plays, so the pointer's drawing gestures logged for its steps (a take
    recorded with their lines voiced) are left out, an approach is a plain move, and the move after a gesture left
    out sets off from where the pointer was (no jump). rest: the rest's step ids."""
    out, dropped = [], False
    for m in moves:
        if m.get("step") in rest and m.get("gesture"):
            if m["gesture"] != "approach":
                dropped = True
                continue
            m = {k: v for k, v in m.items() if k not in ("gesture", "mark", "live")}
        if dropped and out:
            m = {**m, "from": dict(out[-1]["to"])}
        dropped = False
        out.append(m)
    return out


POINTER_MAX_PX_S = 2500.0     # P14 (R352): the fastest a move carries the pointer across the screen, on average
POINTER_FAIL_PX_S = 3500.0    # the check lists a move over this: over what the passed videos reach (3,379 px a second)
POINTER_MIN_S = 0.3           # a move's shortest, as R128's move to the click
POINTER_RETREAT_MIN_S = 0.15  # a retreat's shortest, as the runner logs it
POINTER_DRAW_MIN_S = 0.2      # a drawn shape under this is a flash, not a drawing (the check)
POINTER_ENTRY_PX = 40.0       # recording px outside the frame a move comes in from, so the pointer's body is out too
POINTER_SEEN_PX = 12.0        # less than this on screen isn't seen as a move


HOLD_FRAME_LEAD_S = 0.05      # R605: the frame held is this long before the drag's release
HOLD_FRAME_AFTER_S = 0.25     # and the hold ends this long after its word, unless the step says (after_s)
HOLD_FRAME_LAND_S = 0.7       # the step's footage runs this long past the release, so the drop is seen landing


OPTION_LOCATOR = re.compile(r"type:(MenuItem|ListItem)\b|role=(option|menuitem\w*)\b|"
                            r"getByRole\(\s*['\"](option|menuitem\w*)['\"]", re.I)   # R630: a menu or list option
OPTION_HOLD_LEAD_S = 0.07     # R630: the frame held is this long before the click (two frames: the pointer at rest)
OPTION_GAP_MARGIN_S = 0.05    # R630: the voice's pause after the click word stays this far under S14's cap


def option_mark(step):
    """R630: a click step whose mark on its own target is released on the click (a mark with `before_click`) and
    whose target is an option in a menu or list (the take's locator: UIA MenuItem or ListItem, a browser's option or
    menuitem role), the click closing the list it sits in. A step's `option_mark` (true or false) says so instead."""
    a = step.get("action") or {}
    if a.get("type") != "click" or not any(m.get("before_click") for m in step.get("marks") or []):
        return False
    if step.get("option_mark") is not None:
        return bool(step["option_mark"])
    t = a.get("target")
    return bool(OPTION_LOCATOR.search((t.get("locator") or "") if isinstance(t, dict) else str(t or "")))


def option_hold_weighed(s, r128, anchor_cm):
    """R630, R640 (job E1, 2026-12-02): whether the timeline weighs an option's hold for this step: never on an R128
    click (its live mark's own schedule times the click) nor on another live step (the take's mark: Fable F06A M2.3),
    except one anchored as a plain click (anchor_click_move with live_marks false: the take's gesture is left out and
    the edit draws the step's added box, so the click is held like any option's: an analysis's row whose take drew a
    live mark on it, R640). s: the step's beats; r128: its R128 schedule or None; anchor_cm: anchored on click_move."""
    return not r128 and (not s.get("live") or bool(anchor_cm))


R640_BEAT_S = 0.3       # R640: a step's click_after_name: the short beat from the end of the name to the click
R640_AFTER_S = 0.25     # R640: ... and the click this long before the words after the name ("and it opens")


def r640_name(step, meta, line, bts, line_start):
    """R640 (David, 2026-12-01; job E1's Fable review M1): a step's `click_after_name`: its click target's name in
    edit times, (start, end, the next word's start), or None (not asked, or no name with a word after it). The name
    runs from the click word over every word of it (option_name_pause), so a long one ("Param-ConditionalFormatting-
    Starter") is counted whole."""
    if not step.get("click_after_name") or not line or line.get("click_offset_s") is None:
        return None
    p_ = option_name_pause(meta, line)
    if p_ is None:
        return None
    w0, w1 = p_
    return (line_start + shifted(line["click_offset_s"], bts), line_start + shifted(w0["end"], bts),
            line_start + shifted(w1["start"] - 1e-6, bts))


def option_hold(step, ms, line_start, click_t, name=None):
    """R630 (David, 2026-11-19, 06-A 01:13.3: the box on Parameter... whole only the 0.6 s floor before its click): how
    much later an option's click must come so its mark, drawn from its line's start at the latest (P6: never before its
    line), is whole the exercise's marks.option_hold_min_s before it: s, 0 when it already is (or the setting is
    absent: passed videos keep their plans). Edit seconds; the mark drawn as plan's added marks are (draw_s, then held,
    released on the click). R640: with `name` (r640_name's), the mark is drawn on the name, not from the line's start
    (never in the lead-in), and the click comes R640_BEAT_S after the name's end at the earliest."""
    want = ms.get("option_hold_min_s")
    if not want or click_t is None or not option_mark(step):
        return 0.0
    m = next(m for m in step["marks"] if m.get("before_click"))
    draw = max(ms["draw_s"], float(m.get("draw_s") or 0.0))
    hold = mk.click_hold(ms, {"option": True}, ms.get("click_hold_min_s", ms["min_hold_s"]))
    if name is None:
        return max(0.0, line_start + draw + hold - click_t)
    base = max(line_start, name[0] + ms["after_name_s"])
    return max(0.0, base + draw + hold - click_t, name[1] + R640_BEAT_S - click_t)


def option_pre_beats(need, c0, anchor, start, bts, lead=None):
    """R630 (Fable F06A S1): the picture hold to insert at an option's click before place(), and R62's beats it takes
    in: (hold, absorbed [(at, beat_s)]). A beat place() would hold before the hold's frame (after the cue word's
    picture, `anchor`) moves the click as well, so the hold is that much shorter. A beat that falls inside the hold
    (from its frame to the held click) is taken in: the picture is frozen there already, so place() holds no picture
    for it (else the click would pass it and land a whole beat late, pt_F6's p1.14 1.41 s); the voice keeps its pause,
    so the hold is at least the beats it takes in. The beats' edit times from the voice (start + shifted)."""
    lead = OPTION_HOLD_LEAD_S if lead is None else lead
    if need <= 0:
        return 0.0, []
    tb = sorted((start + shifted(at - 1e-6, bts), at, bt) for at, bt in bts)
    h = need - sum(bt for t_b, _, bt in tb if anchor < t_b <= c0 - lead)
    if h <= 0:
        return 0.0, []
    took = [(at, bt) for t_b, at, bt in tb if anchor < t_b and c0 - lead < t_b < c0 + h]
    return round(max(h, sum(bt for _, bt in took)), 4), took


def option_name_pause(meta, line):
    """R630 (Fable F06A M1): the option's name's last word and the word after it, (w0, w1), or None: from the click
    word on, past every word of the name, never inside it ("Flight | Year"): a word timed in the same span, or the next
    capitalised word with no punctuation between (a name's words: Create Calculated Field)."""
    off = line.get("click_offset_s")
    ws = meta["words"]
    if off is None or len(ws) < 2:
        return None
    k = next((i for i, w in enumerate(ws) if w["start"] >= off - 0.02), None)
    if k is None:
        return None
    text = meta.get("display_text") or ""
    while k < len(ws) - 1:
        a_, b_ = ws[k], ws[k + 1]
        if b_["start"] < a_["end"] - 1e-6:
            k += 1
            continue
        ca, cb = a_.get("char"), b_.get("char")
        between = text[ca[1]:cb[0]] if ca and cb else " "
        if (cb and not any(ch in between for ch in ",.;:!?…") and text[cb[0]:cb[0] + 1].isupper()
                and b_["start"] - a_["end"] < 0.12):
            k += 1
            continue
        break
    if k >= len(ws) - 1:
        return None                                   # the name ends the line: nothing after it to move
    return ws[k], ws[k + 1]


def option_name_beats(meta, line, beats):
    """R630: R62's beats in the pause after the option's name (a beat's point can sit in the name's last word's timed
    tail, 06-A p2.02's 1.695 s in "Actions..." to 1.76 s)."""
    p_ = option_name_pause(meta, line)
    if p_ is None:
        return []
    w0, w1 = p_
    return [(a, b) for a, b in beats if w0["start"] < a <= w1["start"] + 0.02]


def option_voice_beat(meta, line, need, clip, cap, beats=()):
    """R630: the voice's share of an option's held click, (at_s, beat_s) in the line's audio or None: a pause in the
    first silence after the click word, so what the line says after the click (the dialog opening) stays with the
    picture, which holds before the click by `need`. Inside a sentence the pause, with the silence already there, stays
    under S14's cap (cap less OPTION_GAP_MARGIN_S; R572 stops a drop-out over it); the picture holds the rest. Where an
    R62 beat is already in that pause, its point: the caller lengthens that beat by beat_s, never a second one."""
    p_ = option_name_pause(meta, line)
    if p_ is None:
        return None
    w0, w1 = p_
    ws, text = meta["words"], meta.get("display_text") or ""
    k = next(i for i, w in enumerate(ws) if w is w0)
    gap = max(0.0, w1["start"] - w0["end"])
    gap_text = text[w0["char"][1]:w1["char"][0]] if w0.get("char") and w1.get("char") else ""
    ends = (any(b_["after"] == k for b_ in sentences.breaks(meta["display_text"], ws))   # a sentence ends there (a
            and re.search(r"[.?!]", gap_text.replace("...", "").replace("…", "")) is not None)   # menu
    # item's ellipsis, "Actions...,", isn't one)
    there = [(a, b) for a, b in beats if w0["start"] < a <= w1["start"] + 0.02]   # an R62 beat already in that pause
    room = need if ends else min(need, cap - OPTION_GAP_MARGIN_S - gap - sum(b for _, b in there))   # (its point
    # can sit in the name's last word's timed tail, 06-A p2.02's 1.695 s in "Actions..." to 1.76 s): counted
    if room <= 0.02:
        return None
    if there:                                         # that beat, lengthened by room (Fable F06A r2 S1: a second
        return max(a for a, _ in there), round(room, 4)   # beat 0.025 s on cut a sub-frame sliver of sound); the
    at = round((w0["end"] + w1["start"]) / 2, 4)      # caller takes it in first (option_name_beats)
    if clip is not None:
        try:
            from pipeline.narration import breaths as br
            bp = br.beat_point(clip, w0["start"], w1["start"])
            if bp is not None:
                at = round(min(max(w0["start"] + 0.1, bp), w1["start"] - 0.05), 4)
        except Exception:                             # noqa: BLE001 (no clip to measure: mid-pause, as R62's beats)
            pass
    return at, round(room, 4)


CLICK_HOLD_LEAD_S = 0.1             # R651: the held frame comes this long after the click (its own change shown), or
#                                     halfway to the result when that comes sooner


def click_hold_split(spans, forced, slow, act, result, hold_s, lead=CLICK_HOLD_LEAD_S, min_piece=0.0):
    """R651 (job K2, David's 2026-12-03 notes 6 and 17: "the circle that pulsates around the cursor disappears before
    movement happens"; "I think we can pause a little bit without having to reshoot anything"): a click step's
    `click_hold_s` freezes the frame just after its click for that long, so its ring ends on a still picture before
    the page moves on (the camera waits for the ring through cam.wait_for_rings, the pointer through hold_still). The
    span holding the frame (act + lead, the click's own change shown, or halfway to the result when that is sooner;
    the caller warns when the picture's first change, `shows`, comes before it) is split there and the new boundary is
    a freeze of hold_s, as R128's forced freezes are (spans: the step's [[src_in, src_out], ...]; forced: {boundary index: 0 a hard cut, s a freeze}; slow: the slow
    move's boundary index or None). Each piece of the split is at least min_piece long (a frame). Returns (spans,
    forced, slow, at, i): new lists; at is the held frame's source time and i the freeze's boundary index, both None
    when no span holds it (nothing changed: copies of the inputs)."""
    h = act + lead
    if result is not None and result > act:
        h = min(h, act + (result - act) / 2)
    edge = max(1e-3, min_piece)
    for i, (a, z) in enumerate(spans):
        if a + edge <= h <= z - edge:
            new = [list(x) for x in spans[:i]] + [[a, round(h, 4)], [round(h, 4), z]] + [list(x) for x in spans[i + 1:]]
            f2 = {(k + 1 if k >= i else k): v for k, v in forced.items()}
            f2[i] = hold_s
            sl = slow + 1 if slow is not None and slow >= i else slow
            return new, f2, sl, round(h, 4), i
    return [list(x) for x in spans], dict(forced), slow, None, None


def hold_frame_at(step, s, meta, bts, line_start, to_edit):
    """R605 (job FC, 07-A round 8): a step's `hold_frame` {"until_word", "after_s"}: the edit time of the frame to
    freeze and for how long, (t, dur), or a string saying what is wrong. The frame is a drag's last before its
    release: the carry's end (the take's last drag arrival, s["drop"]) plus the action's drop_dwell_s and
    drop_wiggle_s (the runner lets go after them), less HOLD_FRAME_LEAD_S, so a drop preview that shows only while
    the button is held is what stays up. The hold runs until after_s past the end of until_word in the step's line
    (its beats counted); dur is 0 or less where the word is over before the release."""
    hf = step["hold_frame"]
    a = step.get("action") or {}
    if a.get("type") != "drag" or s.get("drop") is None:
        return "is for a drag step the take has a drop for"
    text, word = meta["display_text"], hf["until_word"]
    found = list(re.finditer(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text, re.I))   # whole words, said once (Fable's
    if len(found) > 1:                                    # review of 2026-11-16, F2: "drag" took "dragged", "it" "its",
        return (f"until_word {word!r} is said {len(found)} times in its line: give a longer phrase "   # and a word
                "that is said once")                      # said twice its first, without a word)
    ws = [w for w in meta["words"] if found[0].start() <= w["char"][0] < found[0].end()] if found else []
    if not ws:
        return f"until_word {word!r} isn't in its line"
    src = s["drop"] + float(a.get("drop_dwell_s") or 0) + float(a.get("drop_wiggle_s") or 0) - HOLD_FRAME_LEAD_S
    t = to_edit(src)
    if t is None:
        return f"finds its release, at {src:.2f}s of the recording, cut from the edit"
    end = line_start + shifted(ws[-1]["end"], bts) + float(hf.get("after_s", HOLD_FRAME_AFTER_S))
    return t, end - t


def drawn_click_points(track, steps):
    """R354: a step's `pointer_at` [x, y], frame px: where its click is drawn, where the recorded point falls outside the
    shot (a large box, which can be clicked anywhere). The recording shows no pointer, so only the drawing moves."""
    at = {st_["id"]: st_["pointer_at"] for st_ in steps if st_.get("pointer_at")}
    drags = {st_["id"] for st_ in steps if (st_.get("action") or {}).get("type") == "drag"}
    press = {}
    for c in track["clicks"]:
        if c["step"] in at:
            c["at"] = {"x": at[c["step"]][0], "y": at[c["step"]][1]}
            press.setdefault(c["step"], c["t"])
    for sid, (x, y) in at.items():
        legs = [i for i, m in enumerate(track["moves"]) if m["step"] == sid]
        if sid in drags and sid in press:                 # job FC (07-A r8, David 2026-11-16: "the cursor just stays
            to_press = [i for i in legs if track["moves"][i]["t1"] <= press[sid] + 1e-3]   # in place"): a drag's
            carry = [i for i in legs if track["moves"][i]["t0"] >= press[sid] - 1e-3]      # pointer_at is its press
            if to_press:                                  # point. The move to the press ends there and the carry
                track["moves"][to_press[-1]]["to"] = {"x": x, "y": y}   # sets off from there; the carry's end is
            if carry:                                     # the drop, as logged (pinned to the press point, the
                track["moves"][carry[0]]["from"] = {"x": x, "y": y}     # drawn pointer never left the handle)
            continue
        if legs:
            track["moves"][legs[-1]]["to"] = {"x": x, "y": y}
            if legs[-1] + 1 < len(track["moves"]):        # the next move sets off from where it is drawn (Fable, R108)
                track["moves"][legs[-1] + 1]["from"] = {"x": x, "y": y}


def quiet_moves(moves, quiet):
    """R352, P14: a step whose live mark isn't drawn (live_marks False) leaves no path behind. The drawn pointer played
    that mark's legs anyway, squeezed by the footage the step's drops cut (01:24's 318 px in one frame): the legs and the
    move to the click become one direct move, over the time they took together. A later move of the step (a drag's carry)
    stays as it is (Fable, R108). quiet: those steps' ids."""
    legs = {}
    for m in moves:
        if m.get("step") in quiet:
            legs.setdefault(m["step"], []).append(m)
    merged = {}
    for sid, ms in legs.items():
        if any(x.get("gesture") for x in ms):             # up to and including the first with no gesture: the move to the click
            merged[sid] = ms[:next((i for i, x in enumerate(ms) if not x.get("gesture")), len(ms) - 1) + 1]
    out, done = [], set()
    for m in moves:
        sid = m.get("step")
        ms = merged.get(sid) or ()
        if not any(m is x for x in ms):
            out.append(m)
        elif sid not in done:
            done.add(sid)
            out.append({**{k: v for k, v in ms[0].items() if k not in ("gesture", "mark", "live")},
                        "t1": ms[-1]["t1"], "to": ms[-1]["to"]})
    return out


DUP_IOU = 0.7                 # P1: an edit-drawn rectangle and a take's live one this alike are one mark on one box
DUP_ON_WORD_S = 1.0           # the live one is kept while it is drawn this close to the edit's (on the mark's word)


def box_iou(a, b):
    """Intersection over union of two (x0, y0, x1, y1) boxes."""
    ix, iy = max(0.0, min(a[2], b[2]) - max(a[0], b[0])), max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - ix * iy
    return ix * iy / u if u > 0 else 0.0


def drop_duplicate_marks(want, logged_moves, ms):
    """P1, "nothing is marked a second time" (David 2026-11-09 on 04-B 02:04, "Add all members" boxed twice 0.4 s apart:
    "something in our code that is causing some double drawing"). A rectangle the edit draws (an added mark, or the
    edit's own copy of a take's mark it found no logged gesture for: the take logs a live mark by its place in the
    step's list, which may have changed since) on the same step and box as a rectangle the take drew live (IoU over
    DUP_IOU) is one mark too many. The live one stays where it is drawn within DUP_ON_WORD_S of the edit's (on the
    mark's word); where the line changed since the take and the live one is further off its word (04-C p1.03: 4.5 s
    early, on "It asks how to filter", David's 00:49; the edit's on "Years", his 00:54), the edit's stays and the live
    one goes, its legs merged as R352's live_marks False does (only for a step with one live shape: with more, rects or
    arrows, the live ones stay, as quiet_moves merges every live leg of the step: Fable's R108 #5). want: plan's marks to lay out; logged_moves: the take's moves in edit time. Returns (want kept,
    {steps whose live mark is dropped}, notes)."""
    pad = ms["rect_pad_px"]
    live, shapes = {}, {}
    for mv in logged_moves:
        if mv.get("live") and mv.get("gesture") == "rect":
            live.setdefault(mv["step"], []).append(mv)
        if mv.get("live") and mv.get("gesture") in ("rect", "arrow"):
            shapes[mv["step"]] = shapes.get(mv["step"], 0) + 1

    def rect(mv):
        return (min(mv["from"]["x"], mv["to"]["x"]), min(mv["from"]["y"], mv["to"]["y"]),
                max(mv["from"]["x"], mv["to"]["x"]), max(mv["from"]["y"], mv["to"]["y"]))

    kept, quiet, notes = [], set(), []
    for w in want:
        lv = live.get(w["step"], []) if w["kind"] == "rect" and w.get("style", "draw") == "draw" \
            and not w.get("drag_span") else []
        b = w["box"]
        wb = (b[0] - pad, b[1] - pad, b[2] + pad, b[3] + pad)
        hit = max(lv, key=lambda mv: box_iou(wb, rect(mv)), default=None)
        if hit is None or box_iou(wb, rect(hit)) <= DUP_IOU:
            kept.append(w)
            continue
        d0 = w["t_name"] + ms["after_name_s"]
        what = "added mark" if w.get("added") else "copy of the take's mark"
        if abs(hit["t0"] - d0) <= DUP_ON_WORD_S or shapes.get(w["step"], 0) > 1:
            notes.append(f"{w['step']}: its {what} at {d0:.2f}s repeats the take's live rectangle at {hit['t0']:.2f}s "
                         f"(IoU {box_iou(wb, rect(hit)):.2f}): not drawn, the live one kept (P1)")
            continue
        quiet.add(w["step"])
        kept.append(w)
        notes.append(f"{w['step']}: the take's live rectangle at {hit['t0']:.2f}s is {d0 - hit['t0']:+.2f}s off the "
                     f"{what} on its word at {d0:.2f}s, on the same box (IoU {box_iou(wb, rect(hit)):.2f}): the live "
                     "one isn't drawn, its legs become one move (P1)")
    return kept, quiet, notes


def held_past_click(t_name, t_release, c_t, ms):
    """P6 (David 2026-11-09, 04-B 01:34 to 01:37: the box on Month stayed after its menu closed): would an added mark on
    its step's click target, drawn on its word (t_name) and left to itself (the house hold, or past its release word
    t_release, None for none), still be up at the click c_t? Then it is a click target's mark, released on the click."""
    return max(t_name + ms["after_name_s"] + ms["draw_s"] + ms["hold_s"],
               (t_release if t_release is not None else 0.0) + ms["release_after_s"]) > c_t + 1e-3


def hold_to_click(layers, sid, c_t, old_t0, ms):
    """P6 (the 14:08 build, 03-A p2.08): lay_out cut a click target's mark's hold at its step's move to the click
    (old_t0); the lead-in pass then put that move after the drawing, just before the click, so the mark faded 0.78 s
    before the pointer set off, the pointer waiting on its own. Held to the click instead (as 04-B p1.08's box on
    Month), unless another mark is drawn before the click. Returns the layer held, or None."""
    for ly in layers:
        if ly["step"] != sid or not ly.get("on_click") or ly.get("live") or ly.get("style") != "draw" \
                or ly["draw1"] > old_t0 + 1e-6 or ly["fade0"] >= c_t - 1e-3 \
                or ly["fade0"] < old_t0 - ms["fade_s"] - 1e-3:   # cut by that move (not by an earlier one)
            continue
        if any(o is not ly and ly["fade0"] - 1e-6 <= o["draw0"] < c_t for o in layers):
            return None                                   # R51: one mark at a time
        ly["fade0"], ly["fade1"] = round(c_t, 4), round(c_t + ms["fade_s"], 4)
        return ly
    return None


def _frame_at(keys, t, W, H):
    """(zoom, the camera's frame in recording px) at edit time t."""
    s, x, y = cam.cam_at(keys, t, W, H)
    return s, (x - W / (2 * s), y - H / (2 * s), x + W / (2 * s), y + H / (2 * s))


def _in_box(p, box):
    return box[0] <= p[0] <= box[2] and box[1] <= p[1] <= box[3]


def _clip_path(p, q, box):
    """The stretch of the straight path p to q inside box, as fractions of the path, or None."""
    u0, u1 = 0.0, 1.0
    for d, lo, hi in ((q[0] - p[0], box[0] - p[0], box[2] - p[0]), (q[1] - p[1], box[1] - p[1], box[3] - p[1])):
        if abs(d) < 1e-9:
            if lo > 0 or hi < 0:
                return None
            continue
        a, z = sorted((lo / d, hi / d))
        u0, u1 = max(u0, a), min(u1, z)
    return (u0, u1) if u0 < u1 else None


def pointer_seen_px(m, keys, W, H):
    """P14: how far a move carries the pointer across the screen: the stretch of its path inside the frame as it sets off or
    as it arrives, whichever is the longer on screen (Fable, R108: not the arrival alone)."""
    p, q = (m["from"]["x"], m["from"]["y"]), (m["to"]["x"], m["to"]["y"])
    seen = 0.0
    for t in (m["t0"], m["t1"]):
        s, box = _frame_at(keys, t, W, H)
        u = _clip_path(p, q, box)
        if u:
            seen = max(seen, math.dist(p, q) * (u[1] - u[0]) * s)
    return seen


def _edge_start(m, keys, W, H):
    """Where a move that sets off out of frame comes in from: just outside the frame on its path, or None when where it rests
    or that point would show as it sets off or arrives."""
    _, box0 = _frame_at(keys, m["t0"], W, H)
    _, box1 = _frame_at(keys, m["t1"], W, H)
    p, q = (m["from"]["x"], m["from"]["y"]), (m["to"]["x"], m["to"]["y"])
    seen = _clip_path(p, q, box1)
    if not seen or seen[0] <= 0 or _in_box(p, box0) or _in_box(p, box1):
        return None
    u = max(0.0, seen[0] - POINTER_ENTRY_PX / max(1.0, math.dist(p, q)))
    start = (p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u)
    return None if _in_box(start, box0) or _in_box(start, box1) else {"x": round(start[0], 1), "y": round(start[1], 1)}


def pace_moves(moves, keys, clicks, layers, held, exempt, W, H, hidden=()):
    """R352, P14: the pointer is drawn, so it needn't carry the footage's cuts and speed-ups across the screen. Its path is one
    line, with no gap between moves (a drawn shape keeps its own start). A move that starts out of frame comes in from the
    frame's edge (where it rested can't be seen), and a move too fast for what the viewer sees of it sets off earlier and lands
    as before, on its click or its mark. It never sets off before the last click's ring has played, before a mark it drew has
    been released, across a held frame (R322) or out of a hidden span (R47); a retreat runs on after its arrow instead. Drawn
    shapes (R49) keep their times; a repeat's rest (exempt, its step ids) plays with its 4x picture. Returns (notes, warnings)
    in edit time; moves change in place."""
    notes, warnings = [], []
    for a, b in zip(moves, moves[1:]):                    # (the lead-in re-timing left one: round 2's 06:05.80, 103 px)
        if b.get("gesture") not in DRAWS:
            b["from"] = dict(a["to"])

    def set_off(i, m):
        """Takes the move as long as what's seen of it needs, where there's room. Returns the on-screen px."""
        px = pointer_seen_px(m, keys, W, H)
        if px < POINTER_SEEN_PX:
            return px
        retreat = m.get("gesture") == "retreat"
        need = max(POINTER_RETREAT_MIN_S if retreat else POINTER_MIN_S, px / POINTER_MAX_PX_S)
        if m["t1"] - m["t0"] >= need - 1e-3:
            return px
        if retreat:                                       # it follows its arrow at once: it runs on instead
            m["t1"] = round(min(moves[i + 1]["t0"] if i + 1 < len(moves) else math.inf, m["t0"] + need), 4)
            return px
        t0 = m["t0"]
        earliest = max([moves[i - 1]["t1"] if i else 0.0]
                       + [min(c["t"] + mk.ring_s(c), c.get("until", math.inf)) for c in clicks if c["t"] < m["t1"]]
                       + [ly["fade0"] for ly in layers if ly.get("style") == "draw" and ly.get("fade0", math.inf) <= m["t1"]]
                       + [min(b, t0) for a, b, *_ in held if a < t0]
                       + [min(h1, t0) for h0, h1 in hidden if h0 < t0])
        m["t0"] = round(min(t0, max(earliest, m["t1"] - need)), 4)
        return px

    for i, m in enumerate(moves):
        if m["step"] in exempt or m.get("gesture") in DRAWS \
                or any(h0 <= m["t0"] and m["t1"] <= h1 for h0, h1 in hidden):
            continue
        was, rest = m["t1"] - m["t0"], m["from"]
        start = _edge_start(m, keys, W, H)
        if start:
            m["from"] = start
        px = set_off(i, m)
        if start:                                         # set off earlier, the camera may not have closed in yet (Fable,
            _, box = _frame_at(keys, m["t0"], W, H)       # R108): where it rests and where it starts must still be unseen
            if _in_box((rest["x"], rest["y"]), box) or _in_box((start["x"], start["y"]), box):
                m["from"], start = rest, None
                px = set_off(i, m)
        now = m["t1"] - m["t0"]
        if start:
            notes.append(f"{m['step']}: the pointer comes in from the frame's edge at {m['t0']:.2f}s (R352)")
        if now > was + 1e-3:
            notes.append(f"{m['step']}: its pointer move at {m['t1']:.2f}s runs {was:.2f}s to {now:.2f}s (R352)")
        if px >= POINTER_SEEN_PX and px / max(now, 1e-3) > POINTER_FAIL_PX_S:
            warnings.append(f"{m['step']}: its pointer move {m['t0']:.2f} to {m['t1']:.2f}s carries {px:.0f} px across the "
                            f"screen in {now:.2f}s, with no room to set off earlier (R352)")
    return notes, warnings


RESULT_SLACK_QUIET_FRAMES = 3      # S4: the picture still this many frames before the slack window (pacing's
                                   # result_slack_quiet_frames overrides it)
RESULT_SLACK_FRAMES = 2            # R582 with R675 (9) (David 2026-12-04): a Tableau Desktop take's log can be late,
                                   # so its click's result is looked for this many frames before the logged click
                                   # (pacing's result_slack_frames overrides it); a browser take's log isn't: none
RESULT_MIN_PCT = 0.05              # R583 with R675 (9): a menu opening or a toggle counts as a click's result in every
                                   # take (pacing's result_min_pct overrides it; was pacing's activity_min_pct, 0.5)


def result_pacing(pace, doc, fps):
    """R582 and R583 as R675 (9) settles them: (slack in s, rmin in %, notes). The slack (result_slack_frames) holds
    only in a Tableau Desktop take (its step list's `desktop` block), RESULT_SLACK_FRAMES unless pacing sets it; a
    browser take gets none, whatever pacing says (a note says it was set and not used). rmin (result_min_pct) is
    RESULT_MIN_PCT in every take unless pacing sets it."""
    notes = []
    if doc.get("desktop"):
        frames = pace.get("result_slack_frames", RESULT_SLACK_FRAMES)
    else:
        frames = 0
        if pace.get("result_slack_frames"):
            notes.append(f"pacing's result_slack_frames ({pace['result_slack_frames']}) not used: a browser take's "
                         "log isn't late (R582 holds only in a Tableau Desktop take, R675 (9))")
    return frames / fps, pace.get("result_min_pct", RESULT_MIN_PCT), notes


def slack_is_own(act, fps, a0, slack, rmin, quiet=None):
    """FABLE_B's S4 (job FG, 2026-11-16), for pacing's result_slack_frames: True when the picture is still (no frame
    change over rmin) for `quiet` frames just before the slack window [a0 - slack, a0), so a change inside the window
    starts there: this action's, showing a frame before its logged time (the calibration, job A of tj1_r14). False
    when a change runs into the window from before it: the step before, still settling, which must not be taken for
    this step's result or first showing (the result landed on the click itself). The window's first frame is counted
    as activity.first_active and last_active count it."""
    k = RESULT_SLACK_QUIET_FRAMES if quiet is None else int(quiet)
    i0 = max(0, int((a0 - slack) * fps))
    return not bool((act[max(0, i0 - k):i0] > rmin).any())


def slack_result(act, fps, a0, result, slack, rmin, quiet=None):
    """A step's result as the picture shows it, with pacing's result_slack_frames (slack, in seconds; 0: off):
    (seen, own, early). seen: when the picture last changed over rmin between the action (a0, less the slack) and the
    logged result, never before the action; None when nothing changed, or when the only change is before the action
    and isn't this step's own (slack_is_own: S4), so the result stays at its logged time. own: whether a change in the
    slack window may be taken as this step's (True with no slack). early: how long before the action the refused
    change was, for the plan's note; None when nothing was refused."""
    seen = activity.last_active(act, fps, a0 - slack, result, rmin)
    own = not slack or slack_is_own(act, fps, a0, slack, rmin, quiet)
    early = None
    if seen is not None and seen <= a0 and not own:     # (a hit from a0 on is always after a0: frame i + 1's time)
        early, seen = round(a0 - seen, 4), None
    if seen is not None and slack:
        seen = max(seen, a0)
    return seen, own, early


def plan(run_dir, steps_path, gap=None, opt_extra=None):
    """The edit plan. R630: where an option's mark still comes out whole under the exercise's marks.option_hold_min_s
    before its click (drawn later than its line's start: the mark before it was still up, R51), the plan is made once
    more with each such click held later by what it lacked (opt_extra: {step: s}); one second pass at most."""
    short_out = {} if opt_extra is None else None         # R630: the first pass measures; the second says
    run_dir = Path(run_dir).resolve()
    if os.environ.get("AIDV_SURGICAL") == "1":            # speed (d), job FG: the inputs' fingerprints, taken before
        from pipeline.edit import surgical                # the planner reads anything (at_plan_end, below, uses them)
        surgical.at_plan_start(run_dir, steps_path)
    header, events = load_log(run_dir)
    cal = json.loads((run_dir / "calibration.json").read_text(encoding="utf-8"))
    doc = json.loads(Path(steps_path).read_text(encoding="utf-8"))
    box_fixes = norm_boxes(doc["steps"])              # build 4a, item 8: boxes in order whichever corner came first
    events, remapped, remap_warns = remap_take_marks(events, doc["steps"])   # P1: the take's mark places, today's list
    ex_dir = EXERCISES / doc["exercise"]
    lines = json.loads((ex_dir / "lines.json").read_text(encoding="utf-8"))
    voice = json.loads((Path(steps_path).parent / doc.get("voice_file", "voice.json")).read_text(encoding="utf-8"))
    # (S7's sentence-end floor, as the build and the line check read it)
    bad = added_marks_guard(doc, lines, lambda x: re.sub(r"\{(\w+)\}", lambda m_: doc.get("variables", {}).get(
        m_.group(1), m_.group(0)), x))
    if bad:                                               # R258: stop before anything is planned or written
        raise SystemExit("the plan stops: marks the edit can't place (R258)\n  " + "\n  ".join(bad))
    cap_over = caption_overrides(doc, ex_dir)             # R521 (C2): per-line caption corners and line counts
    st = json.loads((ex_dir / "edit_settings.json").read_text(encoding="utf-8"))
    sp = st["zoom"].get("safe_px")
    if sp and sp["bottom"] < caption_band(st["captions"]):   # K3: clear of the caption band, which a settings file
        sp["bottom"] = round(caption_band(st["captions"]), 1)   # can't get out of step with (round 2: S3 5, 6)
    pace, cuts, vt = st["pacing"], dict(st["cuts"]), st["viewer_time"]
    tlp = st.get("timelapse", {"realtime_max_s": float("inf")})
    if gap:
        cuts["gap_treatment"] = gap
    fps = cal["fps"]
    tv = lambda t: cal["offset_s"] + cal["scale"] * t
    b = beats(events, tv)
    joins = [tv(e["t_mono"]) for e in events if e["phase"] == "recording_joined"]   # R70: two recordings, one take
    act = activity.load(run_dir)
    dropped = {st_["id"] for st_ in doc["steps"] if st_.get("drop")}
    slack_s, rmin_pct, slack_notes = result_pacing(pace, doc, fps)   # R582, R583 (R675 (9)); slack_notes: S4's,
    #                               each result the slack window's guard left at its logged time (into tl.notes)
    for sid_, s in b.items():     # the result shows when the picture last changed before the runner saw it: its check
        if "result" in s and s.get("kind") != "scroll":   # polls, so the logged time can be a second late (a
                                                          # reply scroll's end is logged exactly)
            # job A of tj1_r14 (07-A's take of 2026-11-14): the calibration can put a click's change a frame BEFORE its
            # logged action, and a search from the action then finds nothing, so every result stayed at the polled
            # time, 1 s late, and every next line waited for it (14 S4/R502 stops). result_slack_frames searches that
            # far before the action and never puts the result before it: R675 (9), a Tableau Desktop take's default
            # (RESULT_SLACK_FRAMES), never a browser take's (result_pacing)
            a0 = s.get("act", s.get("start", s["result"]))
            slack = slack_s
            rmin = rmin_pct               # job A: a small change (a menu, a toggle) is its result too: R583, every
            # take's default since R675 (9) (RESULT_MIN_PCT). FABLE_B's S4 (job FG, 2026-11-16): a change inside the slack
            # window, before the action, is this step's only when the picture was still just before the window
            # (slack_is_own). When the step before is still settling into it, and nothing of this step's own shows
            # over rmin, taking it put the result on the click itself (the next line could start before its result is
            # on screen): the result then stays at its logged time, as it did before the slack, and a note says so
            seen, own, early = slack_result(act, fps, a0, s["result"], slack, rmin,
                                            pace.get("result_slack_quiet_frames"))
            if early is not None:
                slack_notes.append(f"{sid_}: the only change by its action ({a0:.2f}s src) ends {early:.2f}s before it "
                                   "and runs on from the step before (still settling), so it isn't this step's result; "
                                   f"the result stays at its logged time ({s['result']:.2f}s src; result_slack_frames)")
            if seen is not None and s.get("type1") is not None and sid_ in dropped:   # a typing step whose flicker
                seen = max(seen, s["type1"])      # is dropped (R183): its result is the finished text, not a flicker
            if seen is not None and seen < s["result"]:
                s["result_logged"], s["result"] = s["result"], round(seen, 4)
            first = (activity.first_active(act, fps, s["act"] - (slack if own else 0.0), s["result"], rmin)
                     if "act" in s and not (s.get("type1") is not None and sid_ in dropped) else None)   # C2: and
            if first is not None and slack:
                first = max(first, s["act"])
            if first is not None and first < s["result"]:   # it is on screen from its first change, which for a box
                s["shows"] = round(first, 4)              # that opens and then loads is long before the last (round
                # 2b: S3 p2.05's Edit date format box, 0.07 s after the click; its contents done 3.2 s after it). Not a
                # dropped flicker's (R183)

    tl = Timeline(fps, cuts)
    tl.notes.extend(slack_notes)
    tl.notes += [f"box put in order on load (x0 < x1, y0 < y1; build 4a): steps{p_}" for p_ in box_fixes]
    tl.notes.extend(remapped)
    tl.warnings.extend(remap_warns)
    # A step's `drop`: footage to leave out, each span given from one of the step's logged times to another (start,
    # move, arrive, act, result, end; a typing step's type0 and type1), plus offsets in seconds: what the take
    # recorded but the viewer shouldn't see (a loading box that flashes the screen dark, a browser's autofill
    # flickering over typed text: Section A round 6, David's notes 12 and 13)
    for st_ in doc["steps"]:
        for d in st_.get("drop") or []:
            s_ = b.get(st_["id"]) or {}
            a, z = s_.get(d["from"]), s_.get(d["to"])
            if a is None or z is None:
                tl.warnings.append(f"{st_['id']}: its drop names {d['from']!r} or {d['to']!r}, which the run log "
                                   "doesn't have; nothing left out")
                continue
            a, z = a + d.get("from_s", 0.0), z + d.get("to_s", 0.0)
            # Fable's review (round 6): a drop over the step's own click or result would leave the plan without them,
            # and one before its action would shift the picture under the line's cue word (the line is anchored on
            # footage played uncut): both are refused, not planned wrong
            inside = [k for k in ("act", "result") if s_.get(k) is not None and a <= s_[k] < z]
            # R341: a step left unvoiced by a shortened line (text None, not a repeat's rest) has no line anchored on
            # its footage, so its still waits before the action (the take's cue wait for the old line) may go too
            unvoiced = not (st_.get("narration") or {}).get("text") and not st_.get("repeat_of")
            # ...and a step whose live mark isn't drawn (live_marks False) may lose that mark's gesture: footage after
            # its first move, where the line's cue is anchored, so the anchor stays and the click only comes sooner
            gesture = st_.get("live_marks") is False and s_.get("move") is not None and a >= s_["move"]
            # (Fable, R108) never over a live mark that is still drawn: its layer follows the logged gesture
            drawn = s_.get("live") and st_.get("live_marks") is not False and s_.get("move") is not None
            if unvoiced and drawn and a < s_.get("click_move", s_.get("act", z)) and z > s_["move"]:
                unvoiced = False
            if inside or ("act" in s_ and a < s_["act"] and not (unvoiced or gesture)):
                tl.warnings.append(f"{st_['id']}: its drop {a:.2f}-{z:.2f}s " + (f"covers its {' and '.join(inside)}"
                                   if inside else "starts before its action") + "; nothing left out")
                continue
            if z > a:
                tl.drop.append((round(a, 4), round(z, 4), st_["id"], d.get("why", "")))
    tl.drop.sort()
    tl.fast, fast_warnings = speed_up_spans(doc["steps"], b)
    tl.warnings.extend(fast_warnings)
    tl.notes.extend(f"{sid}: {z - a:.2f}s of the take plays at {k:g}x ({why})" for a, z, k, sid, why in tl.fast)
    flashes = cal["flashes"]
    src_pos = flashes[0]["t_start"] + flashes[0]["frames"] / fps + cuts["after_flash_s"]   # the start flash is cut
    src_last = (flashes[-1]["t_start"] - cuts["after_flash_s"] if len(flashes) > 1          # so is the end flash
                else video_seconds(run_dir / "raw.mp4") - 0.1)        # a take that stopped early has none
    narration, caps, prev_line_end, prev_result, prev_part = [], [], None, None, None
    jumped = []                                           # W26 (N02): a line-only step's jump_to, (step, from, to)
    jump_stop = None                                      # its hold time: until the jump the picture is a still from
    for st_ in doc["steps"]:                              # there, so R25's wait never reads the footage after it
        jt_ = st_.get("jump_to") if st_.get("after") else None   # (Fable's review of jump_to, S1)
        t_ = (b.get(jt_.get("hold_after")) or {}).get(jt_.get("hold_at", "end")) if jt_ else None
        if t_ is not None:
            jump_stop = t_ + jt_.get("hold_s", 0.0)
            break
    prev_speech_end, prev_comma, prev_s = None, False, None
    # a video that opens on a graphic (the avatar's intro, R57) dissolves into the camera: the first line waits until
    # the dissolve is over, then the usual gap, so the avatar is gone before the voice starts (David, 2026-10-12)
    first_lead = pace["picture_before_line"]
    if doc.get("opens_on_graphic"):
        first_lead = max(first_lead, (cuts.get("section_transition") or {}).get("s", 1.0) + pace["gap_between_lines"])
    if doc.get("excerpt"):        # a few steps of a longer take (R98): the picture starts just before the first one,
        first = next((b[s_["id"]] for s_ in doc["steps"] if s_["id"] in b and not s_.get("after")), None)
        if first and "start" in first:                    # not at the take's start flash
            src_pos = max(src_pos, first["start"] - cuts.get("excerpt_lead_s", 3.0))
            tl.notes.append(f"excerpt: the picture starts at {src_pos:.2f}s of the take, before {first['id']}")

    def quiet_until(t_end, base, lead=0.0):
        """R25: the silence after a line runs past the default gap (base), up to max_silence_s, only while the
        picture changes; it ends a gap after the last change. The ceiling is heard silence, word to word (round 2,
        Athena 17: clip to clip, the clips' own silent edges added 0.6 s): the next clip, whose first word comes lead
        s in, starts by the last word plus the ceiling, a little under it. Only footage the edit can show counts, never
        the end flash past src_last."""
        s0 = tl.to_src(t_end) if t_end <= tl.T else src_pos + (t_end - tl.T)
        end_ = min(s0 + pace["max_silence_s"], src_last)
        if jump_stop is not None and not jumped:          # W26: a still from jump_stop until the jump
            if s0 >= jump_stop - 1e-6:
                return base
            end_ = min(end_, jump_stop)
        last = activity.last_active(act, fps, s0, end_, pace["activity_min_pct"])
        if last is None:
            return base
        cap = min(t_end + pace["max_silence_s"], prev_speech_end - lead + pace["max_silence_s"] - SILENCE_MARGIN_S)
        return max(base, min(cap, t_end + (last - s0) + pace["gap_between_lines"]))

    executed, section_cuts, r128_sched = [], [], {}
    held_s = {}                                           # R605: {step: s} a hold_frame froze before its release
    option_held = {}                                      # R630: {step: s} an option's click held later for its mark
    option_steps = set()                                  # R630: the steps whose option hold was weighed
    r640_at = {}                                          # R640: {step: (name's end, next word) from the name's start}
    voice_only = set()                                    # R630: (step, at) beats in the voice only (the picture
                                                          # holds before the click instead)
    # R304: repeat groups. The summarising line is placed as a line-only step; the rest's steps are planned together
    # when the loop reaches the first of them (plan_repeat), and are never `executed` (no marks, no beats of their own)
    try:
        rgroups = rp.groups(doc)
    except rp.RepeatError as e_:
        raise SystemExit(f"the plan stops: {e_} (R304)")
    rest_group = {x: g for g in rgroups for x in g["rest_ids"]}
    summary_group = {g["summary"]: g for g in rgroups}
    rset = repeat_settings(st)
    pending_repeat, repeat_spans, repeat_floor = {}, [], None   # (floor: the next line's earliest start)
    step_at = {st_["id"]: i for i, st_ in enumerate(doc["steps"])}

    def place(step, s, line, meta, bts, start, e_anchor, play_span=None):
        """Lay the step's line at start (edit s): the narration entry, its captions, and the R62 beats as holds."""
        nonlocal prev_line_end, prev_speech_end, prev_comma, prev_result
        key = line["key"]
        parts, a = [], 0.0                                          # the audio in pieces, one per beat
        for at, _ in bts + [(line["length_s"], 0.0)]:
            parts.append({"at": round(start + shifted(a, bts), 4), "in": round(a, 4), "out": round(at, 4)})
            a = at
        span = line["length_s"] + sum(bt for _, bt in bts)
        narration.append({"line_id": step["narration"]["line_id"], "step": step["id"], "key": key,
                          "src": f"audio/{wav_name(key)}",
                          "start": round(start, 4), "length": round(span, 4), "audio_s": line["length_s"],
                          "parts": parts, "beats": [[at, bt] for at, bt in bts],
                          "cue_word": line["cue_word"], "cue_at": round(e_anchor, 4),
                          "name_at": (round(start + shifted(line["click_offset_s"], bts), 4)
                                      if line.get("click_offset_s") is not None else None),
                          **timing.provenance(line)})   # R227: how its words were timed (nothing: the engine)
        words = [{**w, "start": shifted(w["start"], bts), "end": shifted(w["end"], bts)} for w in meta["words"]]
        ovs_ = cap_over.get(step["id"])               # R521 (C2): David's corner and line count for this line
        ovs_ = ovs_ if isinstance(ovs_, list) else [ovs_] if ovs_ else []   # (a list: several, each by its match)
        brk_ = set()                                  # F8: cue breaks an override forces (break_before), by the
        for o_ in ovs_:                               # display text's char offset of the word it starts at
            if o_.get("break_before"):
                at_ = meta["display_text"].find(o_["break_before"])
                if at_ < 0 or not any(w_["char"][0] == at_ for w_ in words):
                    raise SystemExit(f"step {step['id']}: caption break_before {o_['break_before']!r} doesn't start "
                                     "a word of its line's display text")
                brk_.add(at_)
        new_caps = captions(words, meta["display_text"], start, st["captions"], brk_)
        if step.get("caption_spot"):                  # R413 (C8): the step's own first choice of spot,
            for c_ in new_caps:                       # away from the pointer's work (place_captions)
                c_["prefer"] = step["caption_spot"]
        for c_ in new_caps:                           # R521 (C2): its cues holding `match`, else all of them
            ov_ = next((o for o in ovs_ if not o.get("match") or o["match"] in " ".join(c_["text"].split())), None)
            if ov_:
                c_["prefer"] = ov_["corner"]
                c_["prefer_override"] = True          # build 2c (Fable 2b #1): David's, never set aside like R413's
                if ov_.get("lines"):
                    c_["prefer_lines"] = ov_["lines"]
                if ov_.get("over_changes"):
                    c_["prefer_over_changes"] = True
        cue_words(new_caps, words, meta["display_text"], start)   # build 2c (Fable 2b #5): R557's halves by the voice
        caps.extend(new_caps)
        prev_line_end = start + span
        prev_speech_end = start + words[-1]["end"]
        prev_comma = meta["display_text"].rstrip().endswith(",")
        for at, bt in bts:               # R62: a beat after the cue word holds the picture; before it, the line
            t_b = start + shifted(at - 1e-6, bts)    # simply starts earlier over the footage before the move
            k = min(sentences.breaks(meta["display_text"], meta["words"]), key=lambda x: abs(x["at_s"] - at),
                    default={"before_text": meta["display_text"], "after_text": "", "before_mode": "?",
                             "after_mode": "?"})   # 05-C r1: a beat in a one-sentence line (no break) crashed min()
            tl.notes.append(f"{step['id']}: beat {bt:.2f}s at {t_b:.2f}s, \"{k['before_text'][-28:]} | "
                            f"{k['after_text'][:28]}\" ({k['before_mode']} -> {k['after_mode']}, R62)")
            if (step["id"], at) in voice_only:        # R630: the option's pause in the voice; its picture holds
                tl.notes[-1] += "; the voice's share of an option's held click (R630)"   # before the click
                continue
            if play_span and play_span[0] - 1e-3 <= t_b < play_span[1]:   # R128: between a mark's release and its
                tl.notes[-1] += "; the picture plays through it (R128: its click comes next)"   # click the footage
                continue                                # plays through the pause (Fable r2 #2: only there)
            if e_anchor < t_b < tl.T - 1e-3 and tl.insert_hold(t_b, bt, f"{step['id']}: mode switch"):
                prev_result = tl.to_edit(s["result"])
        (run_dir / "audio").mkdir(exist_ok=True)               # edges faded, a stitching burst silenced (no pop)
        dst = run_dir / "audio" / wav_name(key)
        side = dst.with_suffix(".json")                       # what the pass did, kept beside the clip
        if not dst.exists() or not side.exists():
            rep = {}
            fixed = clean_clip(CACHE / f"{key}.mp3", dst, report=rep, first_word_s=meta["words"][0]["start"],
                               first_word=meta["words"][0]["word"])   # R572: a syllable said before it, silenced
            side.write_text(json.dumps({"silenced": fixed, "changed": int(rep.get("changed", 0)),
                                        "clicks": [round(float(t), 3) for t, _ in rep.get("clicks", [])],
                                        "clicks_after": [round(float(t), 3) for t, _ in rep.get("clicks_after", [])],
                                        "stutter": rep.get("stutter")}),
                            encoding="utf-8")
        done = json.loads(side.read_text(encoding="utf-8"))
        for a_, z_ in done.get("silenced") or []:      # every plan says so, not only the one that cleaned the clip
            if a_ == 0 and done.get("stutter"):       # R572: the clone's syllable before the first word ("Ne-Next")
                tl.warnings.append(f"{step['id']}: a syllable before its first word silenced in its audio, 0 to {z_} s "
                                   "(R572: the clone's stutter, heard as a click): listen to the line's start before "
                                   "the round ships")
            elif a_ == 0:                             # R284: the previous text's tail before the first word
                tl.warnings.append(f"{step['id']}: a head burst silenced in its audio, 0 to {z_} s (R284): "
                                   "listen to the line's start before the round ships")
            else:
                tl.notes.append(f"{step['id']}: a stray burst silenced in its audio at {a_} to {z_} s (the next "
                                "line's onset from ElevenLabs' stitching)")
        if done.get("clicks"):               # R103, R106: the export marks each one on the full sequence
            narration[-1]["clicks"] = done["clicks"]
            tl.notes.append(f"{step['id']}: {len(done['clicks'])} click(s) repaired in its audio at {done['clicks']} s "
                            f"of the clip ({done.get('changed', 0)} samples)")
        if done.get("clicks_after"):
            narration[-1]["clicks_left"] = done["clicks_after"]
            tl.warnings.append(f"{step['id']}: click(s) left in its audio after the repair (R103); the export marks "
                               "them on the full sequence for David (R106)")

    for step in doc["steps"]:
        if step["id"] in rest_group:                  # R304: the rest of a repeat group, planned as one span with the
            g = rest_group[step["id"]]                # first of its steps; a stale line of its own is never used
            if step["id"] != g["rest_ids"][0]:
                continue
            sg = g["summary"]
            have = [(x, b[x]) for x in g["rest_ids"] if b.get(x) and "result" in b[x] and not b[x].get("skipped")]
            gone = [x for x in g["rest_ids"] if x not in dict(have)]
            if gone:
                tl.warnings.append(f"{sg}: its rest's steps {', '.join(gone)} are not in the run log, or skipped; "
                                   "the span is planned without them (R304)")
            if not have:
                continue
            pend = pending_repeat.get(sg)
            if pend is None:                          # its summarising line was left out (its step not in the run)
                t_ = (tl.T + first_lead if prev_line_end is None else
                      max(prev_line_end + pace["gap_between_lines"], (prev_result or 0.0) + pace["pause_after_result"]))
                pend = {"t_go": t_, "speech_end": t_, "voiced": False}
                tl.warnings.append(f"{sg}: no summarising line placed; its repeat's rest plays from {t_:.2f}s with "
                                   "no line over it (R304)")
            pieces = repeat_pieces([s_ for _, s_ in have], cuts["keep_before_move"], rset["tail_s"])
            pieces[0][0] = max(pieces[0][0], src_pos)             # never replay footage already shown
            pieces = [p for p in pieces if p[1] > p[0] + 1e-3]
            if not pieces:
                tl.warnings.append(f"{sg}: its repeat's rest was already shown; nothing planned for it (R304)")
                continue
            later = [b[x["id"]] for x in doc["steps"][step_at[g["rest_ids"][-1]] + 1:]
                     if not x.get("after") and b.get(x["id"]) and "start" in b[x["id"]]]
            nxt_t = (later[0].get("move", later[0]["start"]) - cuts["keep_before_move"]) if later else src_last
            still_after = max(0.0, min(nxt_t, src_last) - pieces[-1][1])
            nxt_meta = None                           # the next voiced line's first word (Fable L2: repeat_quiet)
            for x in doc["steps"][step_at[g["rest_ids"][-1]] + 1:]:
                ln = lines.get((x.get("narration") or {}).get("line_id")) if (x.get("narration") or {}).get("text") \
                    else None
                if ln:
                    try:
                        nxt_meta = timing.of(ln)
                    except (OSError, ValueError):     # (an alignment to redo: the house first word instead)
                        nxt_meta = None
                    break
            info = plan_repeat(tl, src_pos, pieces, pend["t_go"], pend["speech_end"], rset,
                               repeat_quiet(pace, nxt_meta), still_after, sg, g["play"])
            repeat_spans.append({"summary": sg, "steps": [x for x, _ in have], "items": g["items"],
                                 "first_item": g["first_item"], "value": g["value"], "line_voiced": pend["voiced"],
                                 **info})
            src_pos = info["src_after"]
            prev_result = info["settled"]             # the next line waits pause_after_result past the finished state,
            repeat_floor = info["settled"] + pace["pause_after_result"]   # S4's ceiling or not
            prev_s = {"id": g["rest_ids"][-1], "result": src_pos, "act": src_pos}   # its hold is never cut (R25's
            prev_part = step.get("part")                                            # still-tail cut stops there)
            continue
        line = voiced_line(lines, step)               # build 4a: a step made silent plays no old voice
        if line is None and stale_line(lines, step):
            tl.warnings.append(f"{step['id']}: lines.json still holds a voiced line for this step, which has no text "
                               "now: not played (the narration build prunes it; twice before: 03-D, 05-C)")
        meta = timing.of(line) if line else None      # R227: the times the line was built with
        bts = line_beats(meta, pace, CACHE / f"{line['key']}.mp3",                  # R62 beats, R181 at word
                         timing.pause_min(voice, line.get("words_from"))) if meta else []   # ends, S7's floor
        if meta and step.get("card_until") and step.get("card_s"):
            bts, more = card_beat(meta, bts, step["card_until"], step["card_s"])
            tl.notes.append(f"{step['id']}: " + (f"its card_until word {step['card_until']!r} isn't in the line"
                                                 if more is None else f"{more:.2f}s more before "
                                                 f"{step['card_until']!r}, after its chapter card (R272)"))
            if more is None:
                tl.warnings.append(tl.notes[-1])
            else:                                     # R572: a card wait inside a sentence is a drop-out (07-A's
                ws_ = meta["words"]                   # "Next, we'll | 1.76 s | tidy the top", 2026-11-14)
                k_ = next((i for i, w in enumerate(ws_) if i and re.sub(r"\W", "", w["word"])
                           == re.sub(r"\W", "", step["card_until"])), None)
                gap_ = (ws_[k_]["start"] - ws_[k_ - 1]["end"] + more) if k_ else 0.0
                tail_ = meta["display_text"][ws_[k_ - 1]["char"][1]:ws_[k_]["char"][0]] \
                    if k_ and "char" in ws_[k_] and "char" in ws_[k_ - 1] else "."
                if gap_ > pace.get("mid_sentence_max_s", MID_SENTENCE_MAX_S) and not re.search(r"[.!?]", tail_):
                    tl.warnings.append(f"{step['id']}: its chapter card's wait puts {gap_:.2f}s of silence inside a "
                                       f"sentence, before {step['card_until']!r} (R572: a drop-out; the precheck "
                                       "stops on it): make the card's words a sentence of their own and set "
                                       "card_until to the next sentence's first word")
        part_pause = pace["pause_at_part_boundary"] if prev_part not in (None, step.get("part")) else 0.0
        part_pause += step.get("pause_before_s", 0.0)  # R505: more silence before this line (a card read in it)
        if step.get("after"):
            # a line-only step (S7 p4.12b): it rides on the footage after its step's result, consuming none of its
            # own; the line follows the previous one (R25) and the next step's bridge shows the picture under it
            parent = b.get(step["after"])
            summary = step["id"] in summary_group     # R304: a repeat's summarising line
            if summary and not line and parent and "result" in parent and not parent.get("skipped"):
                # not voiced yet: the rest's span is timed on an estimate of the line, nothing placed for it
                n_w = len((step["narration"].get("text") or "").split())
                est = n_w / UNVOICED_WORDS_PER_S
                start = (tl.T + first_lead if prev_line_end is None else
                         max(prev_line_end + pace["gap_between_lines"],
                             (prev_result or 0.0) + pace["pause_after_result"])) + part_pause
                pending_repeat[step["id"]] = {"t_go": start, "speech_end": start + est, "voiced": False}
                tl.warnings.append(f"{step['id']}: its summarising line isn't voiced: its repeat's rest is timed on an "
                                   f"estimate, {n_w} words at {UNVOICED_WORDS_PER_S:g} a second ({est:.2f}s), and "
                                   "no line is placed (R304)")
                prev_line_end = prev_speech_end = start + est
                prev_comma, prev_part = False, step.get("part")
                continue
            if not parent or "result" not in parent or parent.get("skipped") or not line:
                tl.warnings.append(f"{step['id']}: its step {step['after']!r} is not in the run, or the line is not "
                                   "voiced; left out")
                continue
            s = {"id": step["id"], "kind": "none", "start": parent["result"], "act": parent["result"],
                 "result": parent["result"], "cue": 0.3, "rides": True}
            c = line.get("cue_offset_s")
            c = s["cue"] if c is None else shifted(c, bts)
            during = step.get("during")      # it fills the silence over its step's action (typing, R25), so it
            if prev_line_end is None:        # follows the last line at the plain gap, before the step's result
                start = tl.T + first_lead
            elif prev_comma:
                start = prev_speech_end + pace["comma_pause_s"] - meta["words"][0]["start"]
            elif during or summary:          # (a summarising line: the footage after it is the rest's, which plays
                start = prev_line_end + pace["gap_between_lines"]   # sped up or not at all, so no quiet_until)
            else:
                start = quiet_until(prev_line_end, prev_line_end + pace["gap_between_lines"], meta["words"][0]["start"])
            if not during:
                start = max(start, (prev_result or 0.0) + pace["pause_after_result"])
            start += part_pause
            if prev_line_end is not None:     # S4: quiet_until's picture-change silence and a part pause together ran
                ceiling = prev_speech_end - meta["words"][0]["start"] + pace["max_silence_s"] - SILENCE_MARGIN_S
                if start > ceiling:           # 2.8 s before S3's Part 3 card line (round 2); heard, word to word
                    start = max(ceiling, prev_line_end + pace["gap_between_lines"])
            if repeat_floor is not None:      # R304: never over a repeat's rest, whatever the silence
                start, repeat_floor = max(start, repeat_floor), None
            jt = step.get("jump_to")
            if jt:                            # W26 (N02, 2026-11-24): an extra credit's steps cut from the take (they
                # are left out of the step list). Up to this line's start the picture is the footage after the last
                # one shown, until jt's hold_after step's time (hold_at, its end by default), then held; at the line's
                # start it cuts to the take's footage from jt's step's time (at, its result by default), and the steps
                # the cut leaves out lose their cursor moves too (below)
                p_from, p_to = b.get(jt.get("hold_after")) or {}, b.get(jt.get("step")) or {}
                stop, go = p_from.get(jt.get("hold_at", "end")), p_to.get(jt.get("at", "result"))
                if stop is None or go is None:            # (Fable's review, S2: a jump not made would show the steps
                    raise SystemExit(f"step {step['id']}: its jump_to names a step or time the run log doesn't have "
                                     f"({jt}): without the jump the plan would show the steps it leaves out (W26)")
                stop, go = stop + jt.get("hold_s", 0.0), go + jt.get("s", 0.0)
                if go <= src_pos + 1e-3:                  # it leaves out, as a warning among many)
                    raise SystemExit(f"step {step['id']}: its jump_to goes back to footage already shown "
                                     f"({go:.2f}s, the picture is at {src_pos:.2f}s of the take) (W26)")
                stop = min(stop, go)                      # (C4)
                fill, cut_at = start - tl.T, src_pos
                if fill < -1e-3:                          # (C2)
                    tl.warnings.append(f"{step['id']}: its line starts {-fill:.2f}s before the footage before it "
                                       f"ends, so its jump comes at {tl.T:.2f}s, after the line's start (W26)")
                elif fill > 1e-3:
                    shown = max(0.0, min(fill, stop - src_pos))
                    tl.clip(src_pos, src_pos + shown)
                    cut_at = src_pos + shown              # (C3: what the clip laid, in edit time, then the hold)
                    tl.hold(cut_at, start - tl.T, f"{step['id']}: the still before its jump (W26)")
                tl.pending = "cut"                        # (a hard cut after the still: clip() drops a transition
                jumped.append((step["id"], round(cut_at, 4), round(go, 4)))   # after a hold)
                tl.notes.append(f"{step['id']}: its picture cuts from {cut_at:.2f}s of the take to {go:.2f}s "
                                f"({jt.get('step')}'s {jt.get('at', 'result')}) at {tl.T:.2f}s (W26: the steps "
                                "between are left out)")
                src_pos = go
            tl.notes.append(f"{step['id']}: a line-only step {'during' if during else 'after'} {step['after']}; its "
                            f"line starts at {start:.2f}s over the footage already playing")
            executed.append((step, s))
            prev_part = step.get("part")
            place(step, s, line, meta, bts, start, start + c)
            if summary:                      # R304: the rest starts on its first word, the end state held to its last
                pending_repeat[step["id"]] = {"t_go": start + meta["words"][0]["start"], "speech_end": prev_speech_end,
                                              "voiced": True}
            card = step.get("card_s")        # R272: a chapter card's line (card_s: the card's hold plus exit, from
            if card:                         # the line's first word) keeps the next line back until the card is
                end = start + meta["words"][0]["start"] + card + CARD_SLACK_S - pace["gap_between_lines"]
                                             # gone, so no card covers a line that names something on screen
                if end > prev_line_end:
                    tl.notes.append(f"{step['id']}: the next line waits {end - prev_line_end:.2f}s more for its "
                                    f"chapter card ({card} s, R272)")
                    prev_line_end = end
                prev_comma = False           # a run-on start would ignore the hold (Fable, R108)
            continue
        s = b.get(step["id"])
        if s and s.get("skipped"):
            tl.notes.append(f"{step['id']}: skipped in the take (only_if); left out with its line")
            continue
        if not s or "result" not in s:
            tl.warnings.append(f"{step['id']}: not in the run log, or no result; left out")
            continue
        kind = s["kind"]
        tls = {**tlp, **{k: v for k, v in (step.get("timelapse") or {}).items() if isinstance(v, (int, float))}}
        c = (line or {}).get("cue_offset_s")
        c = s["cue"] if c is None else shifted(c, bts)
        if kind in ("click", "hover", "type", "switch_tab", "drag"):   # typing starts with a move and a click into the box; a tab switch is a click; a drag, a press
            c += pace["move_after_cue_s"]
        # The anchor lands on the cue word: the start of the cursor move (announce, then act), or the navigation. A
        # step that draws a mark first was timed by the runner from the step start, which is where its line starts.
        r128 = None                                       # a click target's live mark: drawn while talking (R128)
        # job A of tj1_r14 (07-A, 2026-11-14): a step whose take drew a gesture the step no longer uses (live_marks
        # False; its added box drawn in the lead-in) is anchored as a plain click: the cue word on the move to the
        # click, its footage from there. Anchored on the take's drawing, each such line ended before its own click
        # and the silent spin-box steps that follow ran S4 over. Default off: only a step that sets it
        anchor_cm = bool(step.get("anchor_click_move") and step.get("live_marks") is False and "click_move" in s
                         and kind in ("click", "type", "drag"))
        if not anchor_cm and s.get("live") and line and line.get("click_offset_s") is not None and "act" in s and "click_move" in s \
                and kind in ("click", "type", "drag"):
            acts_ = [i for i, m_ in enumerate(step.get("marks", [])) if m_["target"].get("of") == "action"]
            ai = acts_[-1] if acts_ else None             # the mark drawn last before the click
            gs = s.get("gestures") or {}
            g = gs.get(ai) or {}
            last_drawn = max((x.get("draw1", 0.0) for x in gs.values()), default=0.0)
            if ai is not None and g.get("draw1", 0.0) < last_drawn - 1e-6:   # another live mark follows it: the cut
                tl.warnings.append(f"{step['id']}: its click target's mark isn't the last mark drawn, so the "
                                   "recorded hold plays as recorded (R128 not applied)")   # would take that gesture
                ai = None
            if ai is not None and {"approach0", "draw0", "draw1"} <= g.keys() and g["draw1"] <= s["click_move"] + 1e-6:
                name_off = shifted(line["click_offset_s"], bts)
                rc = r128_cuts(s, g, name_off, c, st["marks"], pace,     # still footage the edit leaves out, after
                               lambda a, z: activity.peak(act, fps, a, z) < pace["activity_min_pct"])   # the shape,
                if rc is None:                            # on the target, in a slow move, in the approach (round 2)
                    tl.warnings.append(f"{step['id']}: the picture changes while its click mark is held, so the "
                                       "recorded hold plays as recorded (R128 not applied)")
                else:                                     # the cue word lands so that the name lands on the release,
                    if rc["freeze"] and rc["freeze"][1] <= 1 / fps:   # or, late, the line starts with the gesture
                        rc["freeze"] = None
                    r128 = {"mark": ai, "draw1": g["draw1"], **rc}
                    if rc["late"] and rc["early"] > LATE_MAX_S:   # W2: the click comes too long after its name
                        tl.warnings.append(f"{step['id']}: its click mark is released {rc['early']:.2f}s after the name "
                                           "and the click follows: the words before the name are too short for the "
                                           "drawing (lengthen the lead-in, P6, W2)")
        if anchor_cm:
            anchor = s["click_move"]
        elif r128:
            anchor = r128["anchor"]
        elif s.get("live"):
            # the line sits where its mark's naming word lands on the recorded drawing, so a re-voiced line (new
            # wording or pauses) slides into place without a retake; otherwise the runner's timing (line at step start)
            mt = (line or {}).get("marks") or []
            t_draw, mi = s.get("draw", (None, None))
            at = shifted(mt[mi]["at_s"], bts) if t_draw is not None and mi is not None and mi < len(mt) else None
            anchor = (t_draw - at if at is not None else s["start"]) + c
        else:
            anchor = s["move"] if kind in ("click", "hover", "type", "switch_tab", "drag") else s["start"] + s["cue"]
        first_in = (anchor if anchor_cm else min(s.get("move", anchor), anchor)) - cuts["keep_before_move"]
        if step.get("late_start_s"):                      # R529 (01-A at 01:24): the footage starts later, never past
            first_in = min(first_in + step["late_start_s"], s.get("move", anchor))   # its first move, so a hold before
            tl.notes.append(f"{step['id']}: its footage starts {step['late_start_s']:g}s later (late_start_s): a hold "
                            "before it freezes the last result finished")              # it shows the last result finished
        V = max(vt.get(kind, 1.0), step.get("dwell", {}).get("min_s", 0.0))
        # a click that opens a tab shows the new, blank tab at once: stop at the click, freeze it for the ring
        opens_tab = kind == "click" and "act" in s and cam.is_nav_result(step, [e for e in events if e["step_id"] == step["id"]])
        after = 0.05 if opens_tab else cuts["keep_after_action"]
        spans = [[first_in, max(anchor, s.get("drop", s.get("act", anchor))) + after],   # a drag: to the drop
                 [s["result"] - cuts["keep_before_result"], s["result"] + V]]
        if step.get("hold_frame") and not line:           # (Fable's review of 2026-11-16, F3: it was dropped silently)
            raise SystemExit(f"step {step['id']}: hold_frame needs the step's voiced line (its until_word is timed "
                             "in it)")
        if step.get("hold_frame") and s.get("drop") is not None:   # R605 (job FC): the release and the drop landing
            a_ = step.get("action") or {}                 # play in this step's own footage, after its held frame (the
            spans[-1][1] = max(spans[-1][1], s["drop"] + float(a_.get("drop_dwell_s") or 0)   # take's result for a
                               + float(a_.get("drop_wiggle_s") or 0) + HOLD_FRAME_LAND_S)     # drag comes before them)
        if step.get("keep_wait_s"):                       # the wait's first seconds play under the line, which says what
            spans[0][1] = max(spans[0][1], min(s.get("act", anchor) + step["keep_wait_s"], spans[1][0]))   # they show (T1 cuts the rest)
            if line and anchor - c + line.get("length_s", 0.0) > spans[0][1]:   # (Fable, R108) a longer re-voiced line would run past it
                tl.warnings.append(f"{step['id']}: its line runs past keep_wait_s, onto the footage after the wait")
        lapse = None                                      # a live wait over realtime_max_s is time-lapsed (R39)
        if kind == "wait_claude" and tls.get("before_card_s"):   # what is on screen as Claude starts (a skill
            spans[0][1] = max(spans[0][1], s["act"] + tls["before_card_s"])   # loading) is named and marked at 1x
        if kind == "wait_claude" and spans[1][0] - spans[0][1] > tls["realtime_max_s"]:
            g = s["result"] - s["act"]
            sid_events = [e for e in events if e["step_id"] == step["id"]]
            seen = [tv(e["t_mono"]) for e in sid_events if e["phase"] == "prompt_seen"]
            done = [tv(e["t_mono"]) for e in sid_events if e["phase"] == "prompt_approved"]
            keeps = [(a - tls["prompt_before_s"], next((d for d in done if d >= a), a) + tls["prompt_after_s"])
                     for a in seen]
            card = None
            if g > tls["card_above_s"]:
                text = (step.get("timelapse") or {}).get("card_text") or tls["card_text"]
                title, _, sub = text.format(minutes=max(1, round(g / 60))).partition(": ")
                card = (tls["card_s"], title, sub)
            target = tls["long_lapse_s"] if card else tls["lapse_s"]
            if line:                                      # the lapse runs at least as long as what is left of its
                kept, pos = 0.0, spans[0][1]              # line when it starts, less the result at 1x and the
                for k0, k1 in sorted(keeps):              # prompts at 1x, which play on top of the lapse (else the
                    k0, k1 = max(k0, pos), min(k1, spans[1][0])   # picture outruns the line: 7 s of silence after
                    if k1 > k0:                                   # p5.15e in p5_take02)
                        kept, pos = kept + k1 - k0, k1
                target = max(target, line["length_s"] - (card[0] if card else 0.0)
                             - (spans[0][1] - (anchor - c)) - (spans[1][1] - spans[1][0]) - kept)

            lapse = (keeps, target, card)
        if kind == "wait_claude" and lapse is None:      # R39 in a wait short enough for the cut rules too: each
            sid_events = [e for e in events if e["step_id"] == step["id"]]   # approval plays at 1x (full_take02's
            seen = [tv(e["t_mono"]) for e in sid_events if e["phase"] == "prompt_seen"]   # p5.16d cut it out)
            done = [tv(e["t_mono"]) for e in sid_events if e["phase"] == "prompt_approved"]
            for a in seen:
                spans.append([a - tls["prompt_before_s"], next((d for d in done if d >= a), a) + tls["prompt_after_s"]])
            merged = []
            for sp in sorted(spans):
                if merged and sp[0] - merged[-1][1] <= cuts["cut_above_s"]:
                    merged[-1][1] = max(merged[-1][1], sp[1])
                else:
                    merged.append(list(sp))
            spans = merged
        elif kind == "scroll":                            # a reply read on camera: its holds at 1x, the scroll
            hold = tlp.get("scroll_hold_s", 2.0)          # sped up to fit its line (or scroll_s without one)
            spans = [[first_in, s["act"] + hold], [s["result"] - hold, s["result"] + V]]
            target = max(tlp.get("scroll_s", 15.0), (line["length_s"] - c - 2 * hold) if line else 0.0)
            lapse = ([], target, None, False)
        if spans[1:] and spans[1][0] - spans[0][1] <= cuts["cut_above_s"]:
            spans = [[spans[0][0], max(spans[0][1], spans[1][1])]]
        spans[0][0] = max(spans[0][0], src_pos)                           # never replay footage already shown
        # the cue word's edit offset into the step's first span. For an R128 step the anchor is an edit-time
        # quantity (draw1 plus the edit's hold, less the lead-in), and the draw's end always precedes the cut, so the
        # offset is the same whether the recorded hold is cut, frozen or left (Fable's review, round 4: a correction
        # here for an anchor "past the cut" put seven names 0.1 to 0.16 s before their release)
        a_off = anchor - spans[0][0]
        forced = {}                                       # span boundaries that are hard cuts (0) or freezes (s),
        if r128 and (r128["chunks"] or r128["freeze"]):   # whatever the gap. R128: the recorded hold is still
            pieces = [(a, z, 0.0) for a, z in r128["chunks"]] + (   # footage; the edit keeps just enough of it for
                [(r128["freeze"][0], r128["freeze"][0], r128["freeze"][1])] if r128["freeze"] else [])   # its own hold
            inside = sorted(p for p in pieces if spans[0][0] < p[0] <= p[1] < spans[0][1])   # and the click, or
            if len(inside) < len(pieces):                 # freezes it longer when the recording is short
                tl.warnings.append(f"{step['id']}: {len(pieces) - len(inside)} of its R128 cuts fall outside its "
                                   "footage (already shown); the mark's timing is off by them")
            if inside:
                pos, head = spans[0][0], []
                for i, (a, z, fz) in enumerate(inside):
                    head.append([pos, a])
                    forced[i] = fz
                    pos = z
                spans = head + [[pos, spans[0][1]]] + spans[1:]
            r128["chunks"] = [(a, z) for a, z, fz in inside if z > a]
            r128["freeze"] = next(((a, fz) for a, z, fz in inside if fz > 0), None)
        slow = None                                       # a pointer move the page made slow (s7_take02: 24 s inside
        if (kind in ("click", "hover", "type", "switch_tab") and not s.get("live") and not opens_tab and "arrive" in s  # the panel):
                and s["arrive"] - s["move"] > cuts.get("slow_move_s", 2.5)          # cut its still middle; the edit
                and spans[0][0] < s["move"] < s["arrive"] < spans[0][1]):        # draws the cursor move short
            spans = [[spans[0][0], s["move"] + 0.35], [s["arrive"] - 0.45, spans[0][1]]] + spans[1:]
            slow = 0
            tl.notes.append(f"{step['id']}: the pointer move took {s['arrive'] - s['move']:.1f}s in the take; "
                            "its middle is cut")
        hold_why = {}                                     # R651 (job K2): a click step's click_hold_s, the frame just
        ch = step.get("click_hold_s")                     # after its click held so the ring ends on a still picture
        if ch is not None:
            ch = float(ch)
            if not 0 < ch <= 2:                           # (the runner checks the schema; a finished take is not run
                tl.warnings.append(f"{step['id']}: click_hold_s {ch:g} is outside 0 to 2 s; not held (R651)")   # again)
            elif kind != "click" or "act" not in s or opens_tab:
                tl.warnings.append(f"{step['id']}: click_hold_s is for a click that stays on its page (R651); "
                                   "not held")
            else:
                spans, forced, slow, h_at, h_i = click_hold_split(spans, forced, slow, s["act"], s.get("result"), ch,
                                                                  min_piece=1.0 / fps)
                if h_at is None:
                    tl.warnings.append(f"{step['id']}: click_hold_s found no footage a frame or more on each side of "
                                       "the frame just after its click (cut or already shown); not held (R651)")
                else:
                    hold_why[h_i] = f"{step['id']}: the frame after the click held {ch:.2f}s (R651)"
                    tl.notes.append(f"{step['id']}: the frame {h_at - s['act']:.2f}s after its click held {ch:.2f}s, "
                                    "so its ring ends on a still picture (R651)")
                    if (h_at - s["act"]) + ch < mk.CLICK_RING_S:
                        tl.warnings.append(f"{step['id']}: click_hold_s {ch:.2f}s ends {h_at - s['act'] + ch:.2f}s "
                                           f"after the click, before its ring ({mk.CLICK_RING_S:g}s): the ring ends "
                                           "over a moving picture (R651)")
                    if s.get("shows") is not None and s["act"] < s["shows"] < h_at:   # (a check box's own tick is
                        tl.warnings.append(f"{step['id']}: the picture starts changing {s['shows'] - s['act']:.2f}s "
                                           f"after the click, before the held frame ({h_at - s['act']:.2f}s): look "
                                           "at it, it may be caught mid-change (R651)")   # one; a menu half-open not)
        # dead air (R25, think of a radio show): the next line starts gap_between_lines after this one, or runs
        # straight on after a comma; the silence runs longer, up to max_silence_s, only while the picture changes
        quiet_end = None
        if prev_line_end is None:
            e_req = first_lead + c
        else:
            if prev_comma:
                next_start = prev_speech_end + pace["comma_pause_s"] - (meta["words"][0]["start"] if meta else 0.0)
                quiet_end = next_start
            else:
                next_start = prev_line_end + pace["gap_between_lines"]
                quiet_end = quiet_until(prev_line_end, next_start, meta["words"][0]["start"] if meta else 0.0)
                if quiet_end > next_start + 1e-3:
                    tl.notes.append(f"{step['id']}: the picture changes after the last line, so the silence may run "
                                    f"{quiet_end - prev_line_end:.2f}s (R25)")
            e_req = max(next_start + part_pause + c, prev_result + pace["pause_after_result"] + part_pause + c)
            latest = quiet_end + part_pause                # the latest the line may start
            if meta and not prev_comma:                    # S4's ceiling is heard silence, word to word, a part pause
                ceiling = prev_speech_end - meta["words"][0]["start"] + pace["max_silence_s"] - SILENCE_MARGIN_S
                latest = max(min(latest, ceiling), next_start)   # included (round 2: Athena's p3.32 came 2.64 s after
                if e_req - c > latest + 1e-3:                    # the last word); it wins over the pause after a result
                    tl.notes.append(f"{step['id']}: starts {e_req - c - latest:.2f}s sooner than the pause after the "
                                    "last result asks, to keep the silence under the ceiling (S4)")
                    e_req = latest + c
            if repeat_floor is not None and e_req - c < repeat_floor - 1e-3:   # R304: never over a repeat's rest,
                tl.notes.append(f"{step['id']}: waits for the repeat's finished state, {repeat_floor - e_req + c:.2f}s "
                                "later than S4's ceiling asks (the summarising line is too short: R304)")
                e_req = repeat_floor + c                  # whatever the silence (the line check reports it)
            repeat_floor = None
            # still too late: cut into the last step's still tail. It shows the result the next footage opens on,
            # and the result keeps its pause_after_result (David cut 06a's tail this way for the run-on, R25)
            last = tl.segs[-1] if tl.segs else None
            late = tl.T + a_off - c - latest
            if late > 1e-3 and last and last["type"] == "clip" and not tl.pending and abs(last["src_out"] - src_pos) < 1e-3:
                rest = COMMA_RESULT_PAUSE_S if prev_comma else pace["pause_after_result"]   # R287 (4): mid-sentence,
                floor = max(last["src_in"], prev_s["result"] + rest, prev_s.get("act", 0.0) + 0.05)   # no result pause
                sp_ = last["speed"]                       # late is edit seconds; the tail may be sped up (R350)
                k = min(late, (last["src_out"] - floor) / sp_)
                if k > 1e-3 and activity.peak(act, fps, last["src_out"] - k * sp_, last["src_out"]) < pace["activity_min_pct"]:
                    last["src_out"], last["dur"] = round(last["src_out"] - k * sp_, 4), round(last["dur"] - k, 4)
                    tl.T -= k
                    tl.pending = "cut"
                    tl.notes.append(f"{step['id']}: cut {k:.2f}s of still picture from the end of {prev_s['id']} so "
                                    "the line starts on time (R25)")
        for j in [j for j in joins if src_pos < j <= spans[0][0]]:   # the Part 5 pause (R70): what follows is the
            owed = e_req - a_off - tl.T                    # second recording. The picture the last
            if owed > 1e-3:                                                 # line still needs comes from the first
                tl.bridge(src_pos, min(j, src_pos + owed), owed,            # recording's tail, not a freeze of the
                          f"{step['id']}: the first recording ends before the last line does")   # second's first
            src_pos, tl.pending = j, "cut"                                  # frame (full_take02: 12.8 s); the rest of
            section_cuts.append((step["id"], j))                            # the tail is left out
        dmin = e_req - a_off - tl.T
        dmax = None if quiet_end is None else latest + c - a_off - tl.T
        dvoice = (next_start + c - a_off - tl.T if line and prev_line_end is not None   # job Q1 (Y1's proposal 1): the
                  else None)                              # (a silent step's footage may still run under the last line)
        tl.bridge(src_pos, spans[0][0], dmin, f"{step['id']}: narration needs more picture than was recorded", dmax,
                  dvoice=dvoice)                          # voice's own time, kept where a speed-up or drop shortens it
        span_t = tl.T
        tl.clip(*spans[0])
        e_anchor = span_t + a_off
        if opens_tab:
            tl.hold(s["act"], cuts["ring_hold_s"], f"{step['id']}: the click ring, before the new tab")
        for i, (prev, nxt) in enumerate(zip(spans, spans[1:])):  # inside a typing step: the typing, sped up (R67)
            if i in forced and forced[i] > 0:             # R128: still footage either side, so neither is seen
                tl.hold(prev[1], forced[i], hold_why.get(i) or f"{step['id']}: the click mark's hold outlasts the "
                        "recording")
            elif i in forced:
                tl.pending = "cut"
            elif lapse:
                tl.timelapse(prev[1], nxt[0], *lapse)
            else:
                tl.bridge(prev[1], nxt[0], 0.0, f"{step['id']}: inside the step",
                          treatment="speed" if kind == "type" and i != slow else None)
            n0 = len(tl.segs)
            tl.clip(*nxt)
            if i in forced and len(tl.segs) > n0 and tl.segs[n0]["type"] == "clip":   # the first segment this added:
                tl.segs[n0]["still_cut"] = True           # a drop may split it (Fable, round 6). The mark is up
                                                          # across the cut: no camera change may hide here
        if r128:
            d1 = tl.to_edit(r128["draw1"])
            rel, clk = d1 + r128["hold"], tl.to_edit(s["act"])
            r128_sched[step["id"]] = {"mark": r128["mark"], "release": round(rel, 4), "click": round(clk, 4),
                                      "arrive": round(tl.to_edit_near(s.get("arrive", s["act"] - 0.3)), 4),
                                      "late": round(r128["early"], 4) if r128["late"] else None}
            cut_s = sum(z - a for a, z in r128["chunks"])
            tl.notes.append(f"{step['id']}: click mark drawn by {d1:.2f}s, held {r128['hold']:.2f}s and released "
                            + (f"{r128['early']:.2f}s after the name, at {rel:.2f}s, its gesture starting with its "
                               "own line (P6)" if r128["late"] else f"on the name at {rel:.2f}s")
                            + f"; the click at {clk:.2f}s, {clk - rel:.2f}s after the release"
                            + (f"; {cut_s:.2f}s of still recording cut ({cut_s - r128['cut_g']:.2f}s of the hold, the "
                               f"move and the wait on the target, {r128['cut_g']:.2f}s of the approach)" if cut_s else
                               f"; the picture frozen {r128['freeze'][1]:.2f}s to lengthen the recorded hold"
                               if r128["freeze"] else "") + " (R128)")
        prev_result = tl.to_edit(s["result"])
        src_pos = spans[-1][1]
        executed.append((step, s))
        prev_part, prev_s = step.get("part"), s
        opt_need, took, extra = 0.0, [], 0.0             # R630: an option's click held so its mark is whole
        if line and option_hold_weighed(s, r128, anchor_cm) and "act" in s:   # marks.option_hold_min_s before it
            c0 = tl.to_edit(s["act"])
            name640 = r640_name(step, meta, line, bts, e_anchor - c) if option_mark(step) else None
            opt_need = option_hold(step, st["marks"], e_anchor - c, c0, name640)
            if option_mark(step) and st["marks"].get("option_hold_min_s") and c0 is not None:
                option_steps.add(step["id"])              # (plan's second pass: what the drawing still lacked, R51's
                extra = (opt_extra or {}).get(step["id"], 0.0)   # one mark at a time having drawn it later)
                opt_need, took = option_pre_beats(opt_need + extra, c0, e_anchor, e_anchor - c, bts)   # (F06A S1)
                for at_, _ in took:                       # R62's beats inside the hold: the voice pauses, the
                    voice_only.add((step["id"], at_))     # picture is frozen there already
            if opt_need > 1 / fps:
                bts0 = list(bts)                          # (to give back if the hold can't go in)
                took_s = sum(bt for _, bt in took)        # the voice's share still owed past the beats taken in
                for at_, bt_ in option_name_beats(meta, line, bts):   # Fable F06A r2 S2: R62's beat in the pause
                    if opt_need - took_s <= 1 / fps or (at_, bt_) in took:   # after the name is the voice's share
                        continue                          # too, wherever it falls after the hold's frame (one
                    t_b_ = e_anchor - c + shifted(at_ - 1e-6, bts)   # after the held click held the picture a
                    if t_b_ <= max(e_anchor, c0 - OPTION_HOLD_LEAD_S):   # second time: the voice led, 06-A p1.04
                        continue                          # 0.35 s); one before it option_pre_beats took off the hold
                    took.append((at_, bt_))
                    took_s += bt_
                    voice_only.add((step["id"], at_))
                opt_need = round(max(opt_need, took_s + extra), 4)   # (Fable F06A r3 S2: what the mark lacked on
                # the first pass on top of a hold a taken-in beat had raised: need 0.35, beat 0.50, short 0.20 -> 0.70)
                v_need = opt_need - took_s                # R640: the voice waits only until the click comes
                if name640 is not None:                   # R640_AFTER_S before the words after the name
                    v_need = max(0.0, c0 + opt_need + R640_AFTER_S - name640[2])
                vb = (option_voice_beat(meta, line, v_need, CACHE / f"{line['key']}.mp3",
                                        pace.get("mid_sentence_max_s", MID_SENTENCE_MAX_S), bts)
                      if v_need > 1 / fps else None)
                cue_off = line.get("cue_offset_s")        # (Fable F06A nit: a pause before the cue word would
                if vb and cue_off is not None and vb[0] < cue_off:   # move the cue, already placed)
                    vb = None
                same = next(((a, b) for a, b in bts if abs(a - vb[0]) < 1e-6), None) if vb else None
                if same and same not in took:             # R62's beat in that pause holds its own picture before the
                    vb = None                             # hold: lengthening it would move the click twice
                if vb and same:                           # Fable F06A r2 S1: that beat lengthened, one pause
                    bts = sorted([x for x in bts if x != same] + [(same[0], round(same[1] + vb[1], 4))])
                    voice_only.add((step["id"], same[0]))
                elif vb and any(abs(at - vb[0]) < 0.02 for at, _ in bts):
                    vb = None
                elif vb:
                    bts = sorted(bts + [vb])
                    voice_only.add((step["id"], vb[0]))
                short_v = v_need - (vb[1] if vb else 0.0)   # R640: what the voice still runs ahead of the click
                say = tl.warnings.append if name640 is not None and short_v > 0.15 else tl.notes.append
                if vb:
                    if vb[1] < v_need - 1 / fps:          # (Fable F06A S2: capped inside a sentence)
                        say(f"{step['id']}: the voice waits {vb[1] + took_s:.2f}s of the click's "
                            f"{opt_need:.2f}s hold (S14's cap inside a sentence), so what follows comes "
                            f"{short_v:.2f}s ahead of the picture (R630" + (", R640)" if name640 else ")"))
                elif v_need > 1 / fps:
                    say(f"{step['id']}: no pause for the voice after the option's name, so what follows "
                        f"comes {v_need:.2f}s ahead of the picture (R630" + (", R640)" if name640 else ")"))
                if c0 - OPTION_HOLD_LEAD_S > e_anchor + 1e-3 and tl.insert_hold(   # (after the cue word's picture:
                        c0 - OPTION_HOLD_LEAD_S, opt_need,                         # the line is anchored there)
                        f"{step['id']}: its option's mark held before the click, R630"):
                    option_held[step["id"]] = round(opt_need, 4)
                    tl.notes.append(f"{step['id']}: its click held {opt_need:.2f}s later, so the mark on the option "
                                    "can be whole the house time before it (R630)"
                                    + (", after the whole name and a beat (R640)" if name640 else ""))
                else:
                    bts = bts0                            # no picture hold: no voice pause either
                    if vb:
                        voice_only.discard((step["id"], vb[0]))
                    for at_, _ in took:                   # and R62's beats it took in hold their picture again
                        voice_only.discard((step["id"], at_))
                    tl.warnings.append(f"{step['id']}: its option's click couldn't be held later (no footage at "
                                       f"{c0 - OPTION_HOLD_LEAD_S:.2f}s): its mark is whole under "
                                       f"{st['marks']['option_hold_min_s']:g}s before the click (R630)")
            else:
                opt_need = 0.0
        if line and step.get("click_after_name"):         # R640: the name's end and the next word, from its start,
            n640 = r640_name(step, meta, line, bts, 0.0)  # with the line's beats as placed (the measure below)
            if n640 is None or not option_mark(step):
                tl.warnings.append(f"{step['id']}: click_after_name, but " + (
                    "no name with a word after it in its line" if n640 is None else
                    "the step isn't planned as an option (option_mark, a before_click mark)") + " (R640)")
            else:
                r640_at[step["id"]] = (n640[1] - n640[0], n640[2] - n640[0])
                if step["id"] not in option_steps:        # (Fable's third review of job E1, S3: say why)
                    tl.warnings.append(f"{step['id']}: click_after_name, but its option hold wasn't weighed, so "
                                       "the click isn't held after the name: a live step needs anchor_click_move "
                                       "with live_marks false, the exercise marks.option_hold_min_s, the step an "
                                       "action (R640)")
        if line:
            place(step, s, line, meta, bts, e_anchor - c, e_anchor,   # (round 2: p3.04's click 0.5 s late)
                  (r128_sched[step["id"]]["release"], r128_sched[step["id"]]["click"] + 0.05) if r128 else None)
            if r128:                                      # late (P6): the name comes `early` before the release
                off = narration[-1]["name_at"] - r128_sched[step["id"]]["release"] + (r128["early"] if r128["late"]
                                                                                    else 0.0)
                if abs(off) > 1 / fps:
                    tl.warnings.append(f"{step['id']}: the name lands {off:+.3f}s from where R128 puts it "
                                       "(R128 arithmetic)")
            if step["id"] in option_held:                # R630: the hold went in before place(); the result moved
                prev_result = tl.to_edit(s["result"])
            hf = step.get("hold_frame")                   # R605 (job FC, 07-A r8): a drag's setup, the last frame
            if hf:                                        # before its release, frozen through a word of its line;
                got = hold_frame_at(step, s, meta, bts, e_anchor - c, tl.to_edit)   # every later cut moves out
                if isinstance(got, str):
                    raise SystemExit(f"step {step['id']}: hold_frame {got}")
                t_h, dur_h = got
                if dur_h <= 1 / fps:
                    tl.notes.append(f"{step['id']}: hold_frame holds nothing: \"{hf['until_word']}\" is said before "
                                    "the release (R605)")
                elif tl.insert_hold(t_h, dur_h, f"{step['id']}: its setup held through \"{hf['until_word']}\", "
                                                "R605"):
                    held_s[step["id"]] = round(dur_h, 4)
                    prev_result = tl.to_edit(s["result"])
                else:
                    raise SystemExit(f"step {step['id']}: hold_frame found no footage at {t_h:.2f}s to hold")

    trim_run_ons(narration, tl.warnings)                 # a run-on: the earlier line's silent tail stops at the next
    for gap, said, n in heard_silences(narration, pace["max_silence_s"]):   # what dead air is left, and where (S4,
        tl.warnings.append(f"{gap:.2f}s without narration before {n['step']} ({said:.1f}-{said + gap:.1f}s, word to "
                           f"word; the ceiling is {pace['max_silence_s']:.1f}s)")       # failed at the ceiling)
    mid_cap = pace.get("mid_sentence_max_s", MID_SENTENCE_MAX_S)
    for gap, said, n, n2 in mid_sentence_silences(narration, mid_cap):   # S14 (R502): inside a sentence, a comma's
        tl.warnings.append(f"{n2['step']}: {gap:.2f}s of silence inside the sentence {n['step']} began ({said:.1f}-"
                           f"{said + gap:.1f}s; a sentence split across two lines allows {mid_cap:.1f}s: S14, R502)")
    for over, at, n in heard_overlaps(narration):
        tl.warnings.append(f"{n['step']}: its first word, at {at:.2f}s, comes {over:.2f}s before the last line's last "
                           "word: the lines overlap (R25)")
    need = max(prev_line_end or 0, prev_result or 0) + pace["end_pad"] - tl.T   # picture under the last line, then out
    show = max(0.0, min(need, src_last - src_pos))
    tl.clip(src_pos, src_pos + show)
    tl.hold(src_pos + show, need - show, "end: narration runs past the recording")

    # R83: a cut of Claude's working time (from a prompt's send to Claude going idle) gets a visible transition on
    # the camera sequence, so the viewer knows time has passed; other cuts stay hard (R34), a time-lapse needs none
    transitions, wct, cands, busy = [], cuts.get("work_cut_transition"), {}, []
    if wct:
        send = None
        for step, s in executed:
            if s["kind"] == "click" and "Send message" in json.dumps(step["action"].get("target", {})):
                send = s["act"]
            elif s["kind"] == "wait_claude" and send is not None:
                busy.append((send, s["result"]))
                send = None
        cands, prev_src = {}, None                        # the cuts of each prompt's working time; one is chosen
        for seg in tl.segs:                               # once the marks are laid out (below)
            if seg["type"] == "clip" and prev_src is not None and seg["src_in"] - prev_src > 1.5 / fps:
                mid = (prev_src + seg["src_in"]) / 2
                k = next((i for i, (a, b) in enumerate(busy) if a <= mid <= b), None)
                if k is not None:
                    cands.setdefault(k, []).append({"t": seg["t"], "s": wct["s"], "type": wct["type"],
                                                    "align": wct["align"], "skipped_s": round(seg["src_in"] - prev_src, 3)})
            prev_src = seg["src_out"] if seg["type"] == "clip" else seg["src_t"]
    transitions += [sp["transition"] for sp in repeat_spans if sp.get("transition")]   # R304: a repeat's dissolve,
                                                                                       # for Premiere (the EditPass
                                                                                       # fades its clip in itself)
    track, _ = build_track(run_dir, cal, events)
    drawn_click_points(track, doc["steps"])               # R354: a click drawn inside the shot
    W, H = track["width"], track["height"]
    double = {st_["id"] for st_ in doc["steps"] if (st_.get("action") or {}).get("clicks") == 2}   # R548: two rings
    clicks = [{"step": c["step"], "t": round(tl.to_edit(c["t"]), 4), "at": c["at"],
               **({"n": 2} if c["step"] in double else {})} for c in track["clicks"]
              if tl.to_edit(c["t"]) is not None]
    in_cut = {step["id"] for step, _ in executed} | {x for sp in repeat_spans for x in sp["steps"]}   # an excerpt
                                                          # (a repeat's rest included): the other steps' moves are
    logged_moves = [{**m, "t0": round(tl.to_edit_near(m["t0"]), 4), "t1": round(tl.to_edit_near(m["t1"]), 4),
                     **({"live": True} if m.get("gesture") else {})}
                    for m in quiet_moves(repeat_moves(track["moves"], set(rest_group)),   # (R304: no marks in a repeat's rest)
                                         {st_["id"] for st_ in doc["steps"] if st_.get("live_marks") is False})   # (R352)
                    if (not doc.get("excerpt") or m.get("step") in in_cut)         # not in its footage
                    and not any(a_ - 1e-3 <= m["t0"] < z_ for _, a_, z_ in jumped)]   # (W26: a jump's
                                                          # left-out footage; Fable's review S3: by time, not step id)
    logged_moves = arrows_for_small(logged_moves, {st_["id"]: st_ for st_, _ in executed}, st["marks"],
                                    track["width"], track["height"], tl.notes,
                                    cal["geometry_measured"]["px_per_css"])
    hidden = []                                           # R47: no cursor in a live wait, except at its approvals
    for step, s in executed:
        if s["kind"] != "wait_claude":
            continue
        n = next((x for x in narration if x["step"] == step["id"]), None)     # through its line, which may run on
        a = tl.to_edit_near(s["act"]) + 0.3                                    # over the result (p2.09)
        z = max(tl.to_edit_near(s["result"]), n["start"] + n["length"] if n else 0.0)
        mine = [e for e in events if e["step_id"] == step["id"]]
        for e in mine:
            if e["phase"] == "cursor_move_start" and (e.get("detail") or {}).get("gesture") == "approve":
                done = next((x for x in mine if x["phase"] == "prompt_approved" and x["t_mono"] >= e["t_mono"]), e)
                s0, s1 = tl.to_edit_near(tv(e["t_mono"])) - 0.5, tl.to_edit_near(tv(done["t_mono"])) + 1.5
                if s0 > a:
                    hidden.append([round(a, 4), round(s0, 4)])
                a = max(a, s1)
        if z > a:
            hidden.append([round(a, 4), round(z, 4)])
    for step, s in executed:                              # and in a live step with no pointer: a reply read on camera,
        n = next((x for x in narration if x["step"] == step["id"]), None)       # a line over the result (s7_take06:
        if step.get("segment") == "live" and s["kind"] in ("scroll", "none") and n:   # the parked cursor sat on the
            hidden.append([round(n["start"], 4), round(n["start"] + n["length"], 4)])  # form at 3:15-3:57)
    for sp in repeat_spans:                               # R304: a dissolve shows none of the rest's pointer moves,
        if sp["mode"] == "dissolve":                      # so the cursor is hidden from it through the end state's
            hidden.append([sp["t0"], sp["t1"]])           # hold (sped up, it follows the clip)
    merged = []                                           # spans that touch become one, or the cursor blinks between
    for h in sorted(hidden):                              # them; so do spans with nothing for the cursor to do between
        idle = merged and not any(merged[-1][1] - 0.3 <= m["t0"] <= h[0] + 0.3 for m in logged_moves) \
            and not any(merged[-1][1] <= c["t"] <= h[0] for c in clicks)   # (a part boundary's pause in a reply)
        if merged and (h[0] <= merged[-1][1] + 0.5 or idle):
            merged[-1][1] = max(merged[-1][1], h[1])
        else:
            merged.append(list(h))
    hidden = merged
    live_steps = {sid for sid, s in b.items() if s.get("live")}
    for n in narration:                                   # a live mark put its draw and hold before the click, unless
        if n["cue_word"] and (n["step"] not in live_steps or n["step"] in r128_sched   # R128 re-timed it
                              or n["step"] in r640_at):   # (R640: a row anchored as a plain click is measured too)
            t_click = next((c["t"] for c in clicks if c["step"] == n["step"]), None)
            if t_click is not None:
                n["click_after_cue_s"] = round(t_click - n["cue_at"], 3)
                if n["name_at"] is not None:
                    n["click_after_name_s"] = round(t_click - n["name_at"], 3)
                    late = ((r128_sched.get(n["step"]) or {}).get("late") or 0.0   # P6 over R128: a short lead-in
                            ) + option_held.get(n["step"], 0.0)  # R630: an option's click held later on purpose
                    if n["step"] in r640_at:              # R640: after the whole name and a beat, before what follows
                        end_, nxt_ = (n["name_at"] + d_ for d_ in r640_at[n["step"]])
                        n["click_after_name_end_s"] = round(t_click - end_, 3)
                        if t_click < end_ + R640_BEAT_S - 2 / fps or t_click > nxt_ - R640_AFTER_S + 2 / fps:
                            tl.warnings.append(f"{n['step']}: click lands {t_click - end_:+.2f}s from the name's end "
                                               f"and {nxt_ - t_click:.2f}s before the words after it (R640 asks "
                                               f"{R640_BEAT_S:g}s after it and {R640_AFTER_S:g}s before them)")
                    elif not 0.0 <= n["click_after_name_s"] - late <= cuts["click_after_name_max_s"]:
                        tl.warnings.append(f"{n['step']}: click lands {n['click_after_name_s']:+.2f}s from the name "
                                           f"(take recorded with different narration timing?)")
    g = cal["geometry_measured"]
    ox, oy, k = g["viewport_origin_px"]["x"], g["viewport_origin_px"]["y"], g["px_per_css"]
    css_px = lambda b: (ox + b["x"] * k, oy + b["y"] * k, ox + (b["x"] + b["width"]) * k, oy + (b["y"] + b["height"]) * k)
    targets = {e["step_id"]: css_px(e["target_css_box"]) for e in events
               if e["phase"] == "action" and e.get("target_css_box")}
    for st_ in doc["steps"]:                              # R354: a click drawn anywhere in a large box: what matters
        if st_.get("pointer_at") and st_["id"] in targets:  # is where it lands, so captions aren't kept off the whole box
            x_, y_ = st_["pointer_at"]
            targets[st_["id"]] = (x_ - 40, y_ - 40, x_ + 40, y_ + 40)
    target_until = {step["id"]: round(tl.to_edit_near(s["drop"]) + 0.5, 4) for step, s in executed   # a drag's press-
                    if s["kind"] == "drag" and s.get("drop") is not None and step["id"] in targets}   # to-drop strip:
                                                          # captions keep off it until just after the drop (round 2)
    from pipeline.edit import m07                         # loop build 5a (K15): a drag's release comes its
    wiggles = ({st_["id"]: float(st_["action"].get("drop_wiggle_s") or 0)   # drop_wiggle_s after the carry ends,
                + float(st_["action"].get("drop_dwell_s") or 0)              # after drop_dwell_s (runner.up: the
                for st_ in doc["steps"] if st_["id"] in target_until          # dwell, then the wiggle, then the
                and ((st_.get("action") or {}).get("drop_wiggle_s")           # release; loop build 5c, 5a review 2)
                     or (st_.get("action") or {}).get("drop_dwell_s"))}
               if m07.on() else {})

    for sid_, d_ in held_s.items():                       # R605: a held frame puts the release that much later:
        if sid_ in target_until:                          # the drag's window (the camera's hold, K15) and the
            wiggles[sid_] = wiggles.get(sid_, 0.0) + d_   # drop check read it with the dwell
    # marks: when (the naming word in the placed line) and where (logged box, else OCR on the frame)
    ms = st["marks"]
    sub = lambda x: re.sub(r"\{(\w+)\}", lambda m_: doc["variables"].get(m_.group(1), m_.group(0)), x)
    placed = {n["step"]: n for n in narration}
    logged_boxes = {(e["step_id"], (e.get("detail") or {}).get("mark")): e.get("target_css_box")
                    for e in events if e["phase"] == "text_box" and (e.get("detail") or {}).get("role") != "subject"}
    subject_box = {e["step_id"]: css_px(e["target_css_box"]) for e in events if e["phase"] == "text_box"
                   and (e.get("detail") or {}).get("role") == "subject" and e.get("target_css_box")}
    subjects = [(placed[sid]["start"], placed[sid]["start"] + placed[sid]["length"], b)
                for sid, b in subject_box.items() if sid in placed]
    subjects += [(placed[st_["id"]]["start"], placed[st_["id"]]["start"] + placed[st_["id"]]["length"], targets[st_["id"]])
                 for st_, s_ in executed if s_["kind"] == "scroll" and st_["id"] in placed and st_["id"] in targets]
    want = []                                             # (a reply being read is a subject: captions keep off it)
    hl_want = []                                          # R122, R142: highlighter marks, scheduled after the others

    # overlays (R77, R79): a card in David's BulletPanel look, up from the step's line start to the end of
    # until_step's line; its list items appear on their words, and marks that target it become highlights on it
    overlays, by_overlay = [], {}
    for step, s in executed:
        o, n = step.get("overlay"), placed.get(step["id"])
        if not o or not n:
            continue
        until = placed.get(o.get("until_step", step["id"]), n)
        meta = timing.of(n)
        bts = [tuple(x) for x in n.get("beats", [])]
        items = []
        for it in o.get("items", []):
            w = mk.word_time(meta, sub(it["at_word"]), it.get("occurrence", 1))
            if w is None:
                tl.warnings.append(f"{step['id']}: overlay item word {it['at_word']!r} not found in the line; shown "
                                   "from the start")
                w = 0.0
            items.append({"text": sub(it["text"]), "at": round(n["start"] + shifted(w, bts), 4)})
        layer = {"id": o["id"], "step": step["id"], "layout": o["layout"], "title": sub(o.get("title") or ""),
                 "text": sub(o.get("text") or ""), "items": items, "edge": o.get("edge", "left"),
                 "t0": round(n["start"], 4), "t1": round(until["start"] + until["length"] + ms["overlay_tail_s"], 4),
                 "highlights": []}
        overlays.append(layer)
        by_overlay[o["id"]] = layer
        tl.notes.append(f"{step['id']}: overlay {o['id']!r} ({o['layout']}) {layer['t0']:.2f}-{layer['t1']:.2f}s")
    own = plan_overlays(ex_dir / "overlays.json", placed, ms, sub, tl)   # R134: the overlay plan's compositions
    si_notes, si_warns = stand_in_cards(own, {"cursor": {"clicks": clicks}})   # R675 (7): a stand-in card as its
    tl.notes += si_notes                                                     # click's ring goes
    tl.warnings += si_warns
    overlays += own

    def find_box(sid, key, target, t_name, added=False):
        """A mark target's box in frame px: the runner's logged box, else OCR of its text on the frame (with
        match_to, the box spans from one text to the other: a form, a tab strip). added (R258): a mark the take never
        made, so never the take's logged box, which pairs by the mark's place in the list."""
        if target.get("box"):                           # frame px, set after the take: another step's logged box
            return tuple(target["box"]), "fixed"        # (OCR can't read it), or the whole of what the line names
        lb = None if added else logged_boxes.get((sid, key))
        if lb and lb["width"] > 0 and lb["height"] > 0:
            return css_px(lb), "log"
        if target.get("match"):
            ob = target.get("ocr_band")
            band = (0, oy) if target.get("chrome") else ((ob[0] * H, ob[1] * H) if ob else None)
            for dt in (0, 1, 2, 3):                     # the page may still be loading: try later frames too
                src_t = tl.to_src(t_name + ms["ocr_after_name_s"] + dt)
                xb = target.get("ocr_xband")                # where across the frame (the Explorer, not the panel)
                box = mk.ocr_box(run_dir, src_t, sub(target["match"]), fps, band, target.get("whole_line", False),
                                 xband=(xb[0] * W, xb[1] * W) if xb else None)
                to = mk.ocr_box(run_dir, src_t, sub(target["match_to"]), fps, band,
                                xband=(xb[0] * W, xb[1] * W) if xb else None) if box and target.get("match_to") else None
                for inc in target.get("include", []) if box else []:   # more of the thing it names (R84: the
                    ib = mk.ocr_box(run_dir, src_t, sub(inc), fps, band,    # form's own tab row), near it
                                    xband=(box[0] - 60, box[2] + 60))
                    if ib:
                        box = (min(box[0], ib[0]), min(box[1], ib[1]), max(box[2], ib[2]), max(box[3], ib[3]))
                    else:
                        tl.warnings.append(f"{sid}: mark text {inc!r} to include not found; the box leaves it out")
                if box and target.get("chrome") == "tab_strip":   # R84: whole tabs, not their titles
                    png = run_dir / "marks_ocr" / f"{int(round(src_t * fps)):06d}" / "frame.png"
                    tabs = mk.whole_tabs(png, [box] + ([to] if to else []), ms["rect_pad_px"])
                    if tabs:
                        return tabs, "ocr, whole tabs"
                    tl.warnings.append(f"{sid}: no active tab found in the strip; the box frames the titles only")
                if box and target.get("match_to"):
                    box = (min(box[0], to[0]), min(box[1], to[1]), max(box[2], to[2]), max(box[3], to[3])) if to else None
                if box:
                    return box, "ocr"
        return None, None

    stop = []                                             # R258: added marks that can't be placed (after the loop)
    press_at = {c["step"]: c["at"] for c in clicks}       # where each click (a drag's press) landed, and when
    press_box = press_boxes(events, css_px)
    click_t = {c["step"]: c["t"] for c in clicks}
    lead_in, retimed = {}, []                             # steps whose added mark is drawn in the lead-in: click time
    named_in_time = set()                                 # of them, the P6 ones named in time (held_past_click)
    for step, s in executed:
        sm_ = step.get("marks", [])                       # P1 (David 2026-11-09, 04-B 02:04): the take logs a live mark
        for k_, g_ in (s.get("gestures") or {}).items():  # by its place in the step's list AT THE TAKE; a list changed
            ok_ = isinstance(k_, int) and k_ < len(sm_)   # since (an added mark moved behind it, R258's order; a mark
            if "draw1" in g_ and not (ok_ and sm_[k_]["target"].get("of") and not sm_[k_].get("added")):   # taken out)
                tl.warnings.append(                       # pairs them wrongly: the plan may draw a take's mark again
                    f"{step['id']}: the take drew its live mark {k_}, but the step's mark {k_} is "
                    + ("missing" if not ok_ else "an added mark" if sm_[k_].get("added") else "not the take's (no `of`)")
                    + ": its marks changed after the take, so the plan pairs them wrongly and may draw a take's mark "
                      "again (P1: drop_duplicate_marks keeps one)")
        for i, m in enumerate(step.get("marks", [])):
            if m["target"].get("of"):
                if "draw1" in ((s.get("gestures") or {}).get(i) or {}):
                    continue                              # drawn live by the runner: comes from the log below
                p_ = press_at.get(step["id"]) if m["target"]["of"] == "action" else None
                if p_ is None:                            # round 2 (S3 17): never dropped quietly
                    stop.append(f"{step['id']} mark {i} ({m['kind']} on {m['at_word']!r}): drawn live, but the take "
                                "logged no gesture for it (give it a fixed box as an added mark, R258)")
                    continue
                box_, where = drag_mark_box(press_box.get(step["id"]), p_, st["marks"]["kind_auto"]["arrow_max_px"] / 2)
                m = {**m, "target": {"box": box_},        # the take's drag draws no mark: the edit draws it,
                     "release_at": tl.to_edit_near(s["act"]) - ms["release_after_s"],   # released at the press,
                     "before_click": True,                # whole before it (R291: frame the field, then drag)
                     **({"press_point": True} if where == "on the press point" else {})}   # P4: the check holds it
                if where == "on the press point" and m["kind"] == "rect":   # to its label (Map round 1's "Prov")
                    tl.warnings.append(f"{step['id']}: the take drew no rect for {m['at_word']!r} and logged no element "
                                       "box the edit can frame: it draws a square on the press point, which frames "
                                       "part of what it names at most (P4: give the mark a fixed box)")
                tl.notes.append(f"{step['id']}: the take drew no {m['kind']} for {m['at_word']!r}; the edit draws it "
                                f"{where}, released at the press once its minimum hold is up (round 2)")
                if click_t.get(step["id"]) is not None:   # the take's move to the press comes after the drawing
                    lead_in[step["id"]] = click_t[step["id"]]   # (Fable 2b r2 N4: S3 p3.37's 27 px jump)
            n = placed.get(step["id"])
            meta = timing.of(n) if n else None
            w = mk.word_time(meta, sub(m["at_word"]), m.get("occurrence", 1)) if meta else None
            if w is None:
                if m.get("added"):
                    stop.append(f"{step['id']} mark {i} ({m['kind']} on {m['at_word']!r}): its word isn't in the "
                                "placed line")
                    continue
                tl.warnings.append(f"{step['id']}: mark word {m['at_word']!r} not found in the line; mark left out")
                continue
            bts = [tuple(x) for x in n.get("beats", [])]
            t_name = n["start"] + shifted(w, bts)
            tgt = step["action"].get("target") or {}
            if step["action"]["type"] == "type" and m["target"].get("locator") == tgt.get("locator"):
                done = [tl.to_edit_near(tv(e["t_mono"])) for e in events                # a mark on the text this
                        if e["step_id"] == step["id"] and e["phase"] == "type_end"]   # step types waits for the
                if done and t_name < done[0] + 0.2:                                     # typing to end: the box
                    tl.notes.append(f"{step['id']}: mark at {m['at_word']!r} waits {done[0] + 0.2 - t_name:.2f}s "
                                    "for the typing to end (the box was measured on the finished text)")
                    t_name = done[0] + 0.2                                              # grows as it fills (p5.15c)
            r = mk.release_time(meta, sub(m["at_word"]), m.get("occurrence", 1),
                                sub(m["until_word"]) if m.get("until_word") else None)
            if m["target"].get("overlay"):                # a highlight on the overlay card, not a mark on screen
                ov = by_overlay.get(m["target"]["overlay"])
                if not ov or sub(m["target"].get("match", "")) not in ov["text"]:
                    tl.warnings.append(f"{step['id']}: overlay highlight {m['target'].get('match')!r} has no overlay "
                                       "up, or the text is not on it; left out")
                    continue
                d0 = t_name + ms["after_name_s"]
                d1 = d0 + ms["fade_in_s"]
                f0 = max(d1 + ms["hold_s"], (n["start"] + shifted(r, bts) if r is not None else 0) + ms["release_after_s"])
                ov["highlights"].append({"match": sub(m["target"]["match"]), "draw0": round(d0, 4), "draw1": round(d1, 4),
                                         "fade0": round(f0, 4), "fade1": round(f0 + ms["fade_s"], 4)})
                tl.notes.append(f"{step['id']}: highlight on overlay {ov['id']!r} at {d0:.2f}s: "
                                f"\"{m['target']['match'][:40]}\"")
                continue
            added = bool(m.get("added"))
            box, how = find_box(step["id"], i, m["target"], t_name, added=added)
            if not box:
                if added:                                 # R258: asked for after the take, so never dropped quietly
                    stop.append(f"{step['id']} mark {i} ({m['kind']} on {m['at_word']!r}): no box; OCR found no "
                                f"{m['target'].get('match')!r} at {t_name:.2f}s (give a fixed frame-px box)")
                    continue
                tl.warnings.append(f"{step['id']}: no box for the {m['kind']} mark; left out")
                continue
            if m["kind"] == "highlight":                  # a large region: everything else dimmed (R142); and_boxes:
                boxes_ = merge_boxes([box] + [tuple(x) for x in m.get("and_boxes") or []],   # more lit regions
                                     2 * (ms.get("highlight") or {}).get("pad_px", 6) + 2)  # (P2, round 2)
                box = boxes_[0]
                hl_want.append({"step": step["id"], "t_name": t_name, "box": box, "extra": boxes_[1:],
                                "t_release": n["start"] + shifted(r, bts) if r is not None else None,
                                **({"added": True} if added else {}),
                                **({"zoom_min": float(m["zoom_min"])} if m.get("zoom_min") else {})})   # stage 3
                tl.notes.append(f"{step['id']}: {'added ' if added else ''}highlight at {t_name:.2f}s, box from "
                                f"{how}: {tuple(round(v) for v in box)}")
                continue
            own = {}                                      # the mark's own opt-ins: absent, nothing changes
            if added:
                own["added"] = True                       # R258: its own Premiere tracks
            if m.get("reads") or re.search(r"\d", m["at_word"] + (m["target"].get("match") or "")):
                own["reads"] = True                       # R283: a value the viewer must read ("34", "-2")
            if m.get("release_at_next"):
                own["release_at_next"] = True             # P5, P7: released as the next mark is named
            if m.get("arrow_len_px"):
                own["arrow_len_px"] = m["arrow_len_px"]
            if m.get("draw_s"):                           # its own draw time (S3's wells, named 1.04 s apart)
                own["draw_s"] = m["draw_s"]
            if m.get("together"):                         # R342, P13: small things named together, each its own
                own["together"] = True                    # mark, all drawn at once (marks.lay_out)
            if m.get("dir"):                              # the side an arrow comes from, set by the step (a term of
                own["dir"] = tuple(m["dir"])              # two words its head must reach both of: from above)
            if m.get("before_click"):                     # R291: drawn whole before the press, held as a click
                own["before_click"] = own["on_click"] = True   # target's mark and released on it
                if step["id"] in option_steps:            # R630: on a menu or list option, whole marks.option_hold_min_s
                    own["option"] = True                  # before the click (mk.click_hold); only where the timeline
                    # weighed its hold (not an R128 or live step: Fable F06A M2.3)
            if m.get("press_point"):                      # P4: a square on the press point, not a measured box
                own["press_point"] = True
            if m.get("zoom_min") and m["kind"] == "rect":   # job F04B: a box's own K7 zoom (as a highlight's, stage
                own["zoom_min"] = float(m["zoom_min"])    # 3), in place of the zoom its OCR'd text asks (loop build 5c)
            if m.get("frame_box") and m["kind"] == "rect":   # job K1 (David's 12-03 note 12 on 14: a box round a
                own["frame_box"] = tuple(float(v) for v in m["frame_box"])   # column running off the bottom of
                # the shot): the part of the box the camera frames, as drawn; the rest may run off the view
            fr = m.get("from")
            if m.get("drag_arrow"):                       # DAVID_NOTES 2026-11-07 s5 (03-C 01:51): a drag's curved
                c_p, drop_ = click_t.get(step["id"]), s.get("drop")   # arrow, source to target, whole just before
                if c_p is None or drop_ is None:          # the press and gone as the drop lands (marks.lay_out)
                    stop.append(f"{step['id']} mark {i} (drag_arrow on {m['at_word']!r}): the take logged no press "
                                "or no drop for this drag")
                    continue
                own["drag_span"] = (c_p, tl.to_edit_near(drop_))
                if m.get("at_drop"):                      # R607 (job FC): at the drop target as the pointer arrives,
                    a_ = step.get("action") or {}         # up until the release (the dwell, a held frame: R605)
                    own["drag_release"] = tl.to_edit_near(drop_ + float(a_.get("drop_dwell_s") or 0)
                                                          + float(a_.get("drop_wiggle_s") or 0))
                    if m.get("until_word") and r is not None:   # job FD (R607, 01-B frame 5975): a drop that shows
                        own["drag_hold_to"] = n["start"] + shifted(r, bts) + ms["release_after_s"]   # nothing where it
                        # lands (it opens a dialog): the arrow stays up until its until_word has been said
                if m.get("bend") is not None:
                    own["bend"] = float(m["bend"])
                t_name = min(t_name, c_p)                 # in order by when it is drawn
                if not (fr or {}).get("box"):             # its tail on the drag's own source: the element the press
                    fr = None                             # took hold of (not the action's press-to-drop strip)
                    p_ = press_at.get(step["id"])
                    own["from_box"] = tuple(drag_mark_box(press_box.get(step["id"]), p_,
                                                          st["marks"]["kind_auto"]["arrow_max_px"] / 2)[0]) if p_ else None
                    if own["from_box"] is None:
                        stop.append(f"{step['id']} mark {i} (drag_arrow on {m['at_word']!r}): no `from` box and the "
                                    "take logged no press for the drag's source")
                        continue
                    if mk.arrow_points(box, W, H, ms, frm=own["from_box"]) is None:
                        stop.append(f"{step['id']} mark {i} (drag_arrow on {m['at_word']!r}): the drag's source "
                                    f"{tuple(round(v) for v in own['from_box'])} is too close to its target "
                                    f"{tuple(round(v) for v in box)} for an arrow between them")
                        continue
            if fr:                                        # an arrow between two things: its tail at the other one
                own["from_box"] = tuple(fr["box"]) if fr.get("box") else targets.get(step["id"])
                if own["from_box"] is None:
                    stop.append(f"{step['id']} mark {i} (arrow on {m['at_word']!r}): its `from` is the step's click "
                                "target, and the take logged none for this step")
                    continue
                if mk.arrow_points(box, W, H, ms, frm=own["from_box"]) is None:
                    stop.append(f"{step['id']} mark {i} (arrow on {m['at_word']!r}): its `from` box "
                                f"{tuple(round(v) for v in own['from_box'])} is too close to its target "
                                f"{tuple(round(v) for v in box)} for an arrow between them")
                    continue
            tl.notes.append(f"{step['id']}: {'added ' if added else ''}{m['kind']} mark at {t_name:.2f}s, box from "
                            f"{how}: {tuple(round(v) for v in box)}"
                            + (f", from {tuple(round(v) for v in own['from_box'])}" if fr else ""))
            c_t, c_at = click_t.get(step["id"]), press_at.get(step["id"])
            g_ = ms["rect_pad_px"] if m["kind"] == "rect" else 0   # R567: on the box as drawn (marks pads a rect;
            # 07-A's drag presses on Map, Tree and Area sat 6 px past the step's box, inside the drawn one)
            if added and c_t is not None and c_at and box[0] - g_ <= c_at["x"] <= box[2] + g_ \
                    and box[1] - g_ <= c_at["y"] <= box[3] + g_ \
                    and t_name <= c_t + 0.5:              # named by the click (Athena p3.03's Value well, named 7 s
                                                          # after the click, sits where the clicked icon was)
                hold_c = mk.click_hold(ms, own, ms.get("click_hold_min_s", ms["min_hold_s"]))   # P6, as R128's: on
                # its own click target (R630: an option's, marks.option_hold_min_s; the timeline held its click for it)
                early = max(n["start"], c_t - ms["draw_s"] - hold_c) - ms["after_name_s"]   # it is drawn in the
                r640 = step["id"] in r640_at              # (R640: never in the lead-in; the timeline held the click)
                if early < t_name and not r640:           # lead-in, whole before the click, held as a click target's
                    t_name = early                        # mark and released on the click (round 2's Athena 13: from
                    own["on_click"] = True                # "Top" it was a stroke at the click, then framed the closed
                    m = {**m, "release_at": c_t - ms["release_after_s"]}   # menu; Fable 2b #1: held past it)
                    lead_in[step["id"]] = c_t
                    tl.notes.append(f"{step['id']}: its added mark on the click target is drawn from "
                                    f"{early + ms['after_name_s']:.2f}s, in the lead-in, and released on the click at "
                                    f"{c_t:.2f}s (P6)")
                    if n["start"] + ms["draw_s"] > c_t - hold_c + 1e-6:   # (Fable 2b #7: the lead-in can't hold it)
                        tl.warnings.append(f"{step['id']}: its added mark on the click target can't be whole "
                                           f"{hold_c:.1f}s before the click: the words before the name are too short "
                                           "(lengthen the lead-in, P6, W2)")
                elif not m.get("until_click") and (r640 or held_past_click(
                        t_name, n["start"] + shifted(r, bts) if r is not None else None, c_t, ms)):
                    # P6 (David 2026-11-09, 04-B 01:34 to 01:37: the box on Month stayed after its menu closed): named
                    # in time, so not drawn earlier, but its own release falls after the click: it is a click target's
                    # mark all the same, released on the click, and the take's move to the click comes after the
                    # drawing (the lead-in pass, which then holds the mark to the click: hold_to_click;
                    # marks.defer_overlapping moves a move running under the drawing first)
                    own["on_click"] = True
                    m = {**m, "release_at": c_t - ms["release_after_s"]}
                    lead_in[step["id"]] = c_t
                    named_in_time.add(step["id"])
                    tl.notes.append(f"{step['id']}: its added mark on the click target is released on the click at "
                                    f"{c_t:.2f}s, not after it (P6)")
            if m.get("until_click"):                      # R499 (P1: nothing is marked a second time; P5's marks grow
                c2 = click_t.get(m["until_click"])        # with the zoom): held through the camera's moves until a later
                p2 = press_at.get(m["until_click"])       # step clicks the same thing, as that click's mark; the later
                if c2 is None or c2 <= t_name or not p2 or not (box[0] <= p2["x"] <= box[2] and box[1] <= p2["y"] <= box[3]):
                    # step then draws none of its own and waives its target (the guard's `held`), so a hold that can't
                    # reach its click would leave that click unmarked: a stop, as R258's (Fable, R108)
                    stop.append(f"{step['id']} mark {i} ({m['kind']} on {m['at_word']!r}): its until_click "
                                f"{m['until_click']!r} has no click after it inside its box "
                                f"{tuple(round(v) for v in box)} (R499)")
                    continue
                else:
                    own["on_click"] = True                # a click target's mark: it fades as the pointer heads off
                    m = {**m, "release_at": c2 - ms["release_after_s"]}   # to the click (marks.lay_out), not before
                    tl.notes.append(f"{step['id']}: its mark is held until {m['until_click']}'s click at {c2:.2f}s "
                                    "(R499: not drawn a second time)")
            stops = []                                    # an overview arrow's further stops (R48, R63)
            for k, st_ in enumerate(m.get("then", []) if m.get("style") == "fade" and m["kind"] == "arrow" else []):
                ws = mk.word_time(meta, sub(st_["at_word"]), st_.get("occurrence", 1))
                sbox = find_box(step["id"], f"{i}.{k}", st_["target"], n["start"] + shifted(ws, bts))[0] \
                    if ws is not None else None
                if sbox is None:                          # it rests only on what is named and found (R63)
                    tl.warnings.append(f"{step['id']}: arrow stop {st_['at_word']!r} not found (word or box); skipped")
                    continue
                stops.append({"t_name": n["start"] + shifted(ws, bts), "box": sbox})
            want.append({"step": step["id"], "kind": m["kind"], "style": m.get("style", "draw"), "stops": stops,
                         "t_name": t_name, "t_release": m.get("release_at", n["start"] + shifted(r, bts) if r is not None
                                                              else None), "box": box,
                         **own})
    if stop:                                              # R258: an added mark the edit can't place stops the plan
        raise SystemExit("the plan stops: marks the edit can't place (R258)\n  " + "\n  ".join(stop))
    want, quiet_dup, dup_notes = drop_duplicate_marks(want, logged_moves, ms)   # P1: one mark on one box
    tl.notes += dup_notes
    if quiet_dup:                                         # a live mark off its word, dropped: its legs and the move to
        logged_moves = quiet_moves(logged_moves, quiet_dup)   # the click become one move (R352's way, live_marks False)
    def clear_side(sid, box, t, length=None):
        """P3 (round 2): the side an arrow on box comes from, at edit time t, or None for the frame centre's."""
        img = appear.frame(run_dir, tl.to_src(t), fps)
        if img is None:
            return None
        d, sc, centre = arrow_side(img, box, W, H, ms, length)
        if centre - sc < ARROW_CLEAR_GAIN:
            return None
        tl.notes.append(f"{sid}: its arrow comes from ({d[0]:+.2f}, {d[1]:+.2f}), the clear side ({sc:.0%} busy, "
                        f"the centre's {centre:.0%}, P3)")
        return d

    groups, chain = [], []                                # P2 (round 2, Athena 5: four marks in 3 s): marks chained
    for w_ in sorted(want, key=lambda x: x["t_name"]):    # by release_at_next whose names come faster than a mark's
        if chain and (w_["step"] != chain[-1]["step"] or not chain[-1].get("release_at_next")   # minimum on screen
                      or w_["t_name"] - chain[-1]["t_name"] >= ms["draw_s"] + ms["hold_s"]
                      or w_["kind"] not in ("rect", "arrow") or w_.get("stops") or w_.get("from_box")):
            groups.append(chain)
            chain = []
        if w_["kind"] in ("rect", "arrow") and not w_.get("stops") and not w_.get("from_box"):
            chain.append(w_)
    groups.append(chain)
    for g_ in [x for x in groups if len(x) > 1]:          # become one highlight that lights each of them
        boxes = merge_boxes([x["box"] for x in g_], st["marks"].get("highlight", {}).get("pad_px", 6) * 2 + 2)
        hl_want.append({"step": g_[0]["step"], "t_name": g_[0]["t_name"], "box": boxes[0], "extra": boxes[1:],
                        "t_release": g_[-1]["t_release"], **({"added": True} if any(x.get("added") for x in g_)
                                                             else {})})
        want = [x for x in want if not any(x is y for y in g_)]
        tl.notes.append(f"{g_[0]['step']}: {len(g_)} marks named {g_[-1]['t_name'] - g_[0]['t_name']:.2f}s apart "
                        "become one highlight on all of them (P2)")
    for w_ in want:                                       # an arrow comes from the clear side, not over a neighbour
        if w_["kind"] == "arrow" and not w_.get("stops") and not w_.get("from_box") and not w_.get("dir"):
            d_ = clear_side(w_["step"], w_["box"], w_["t_name"] + ms["after_name_s"], w_.get("arrow_len_px"))
            if d_:
                w_["dir"] = d_
    ring_at = [c["t"] for c in clicks]                    # R291: no mark drawn while a click's circle shows
    for w_ in want:
        if w_.get("drag_span"):                           # a drag's curved arrow is timed on its drag, whole
            continue                                      # R291_SEEN_S before the press (marks.drag_curve_times)
        n_ = placed.get(w_["step"])
        sh = r291_time(w_, ring_at, n_["start"] if n_ else 0.0, ms)
        if abs(sh) > 1e-3:
            tl.notes.append(f"{w_['step']}: its {w_['kind']} mark is drawn {abs(sh):.2f}s "
                            f"{'earlier' if sh < 0 else 'later'}, clear of a click's circle (R291)")
    broken = []                                           # R51, R258: a live shape an added gesture would start
    drag_ids = {step["id"] for step, s in executed if s["kind"] == "drag"}   # P14: a take move under an added drawing
    moves, layers, mark_warn = mk.lay_out(want, logged_moves, ms, W, H,   # goes after it, not a drag's carry; a
                                          names=[h["t_name"] for h in hl_want], broken=broken,   # highlight named next
                                          clicks=[{**c, "drag": True} if c["step"] in drag_ids else c for c in clicks])
    tl.warnings += mark_warn                              # releases a release_at_next too
    if ms.get("option_hold_min_s"):                       # R630: an option's mark drawn later than its line's start
        want_s = float(ms["option_hold_min_s"])           # (R51: the mark before it still up, 06-A p2.12 whole 0.94 s):
        for ly in layers:                                 # what it still lacks, for plan's second pass; on the second
            c_ = click_t.get(ly["step"])                  # pass (short_out None), said
            lack = want_s - (c_ - ly["draw1"]) if c_ is not None else 0.0
            if not (ly.get("option") and ly.get("on_click") and lack > 1 / fps):
                continue
            if short_out is not None and ly["step"] in option_steps:
                short_out[ly["step"]] = round(lack + 0.01, 4)
            else:
                tl.warnings.append(f"{ly['step']}: the mark on its option is whole only {c_ - ly['draw1']:.2f}s "
                                   f"before the click, under marks.option_hold_min_s's {want_s:g}s (R630)")
    steps_of = {st_["id"]: st_ for st_ in doc["steps"]}
    stretched = [b["why"] for b in broken               # every one stops, P3's and P4's redraws included (Fable's R108
                 if (steps_of.get(b["step"]) or {}).get("live_marks") is not False]   # M1, M2: P4's redraw re-aims the
    if stretched:                                         # added gesture too, and P3 doesn't always redraw; Themes round
        # 1, 04:37: David's "large orange rectangle"). A step whose live marks aren't drawn (R341) has no shape to stretch
        raise SystemExit("the plan stops: an added mark is drawn while the take draws another, which would start the "
                         "take's shape from the added one's corner (R51: one mark at a time). Name the added mark on "
                         "an earlier word, or drop it (R258):\n  " + "\n  ".join(stretched))
    for ly in layers:                                     # R291 after the layout: its R51 and busy-pointer waits can
        if ly["kind"] in ("rect", "arrow") and ly.get("style") == "draw":   # push a drawing back under a circle
            c_ = next((c for c in ring_at if ly["draw0"] < c + mk.CLICK_RING_S and c - mk.R291_SEEN_S < ly["draw1"]),
                      None)
            if c_ is not None:
                tl.warnings.append(f"{ly['step']}: its {ly['kind']} mark is drawn {ly['draw0']:.2f} to "
                                   f"{ly['draw1']:.2f}s, under or just before the click circle at {c_:.2f}s, after "
                                   "the layout's waits (R291)")
    releases = {(r["step"], r["mark"]): tl.to_edit_near(r["t"]) for r in track.get("releases", [])}
    steps_by = {st_["id"]: st_ for st_ in doc["steps"]}
    for mv in moves:                                      # live marks: the shape follows the logged drawing move
        if (steps_by.get(mv["step"]) or {}).get("live_marks") is False:   # R341: a shortened step's camera shows
            continue                                      # the how, so the take's live mark isn't drawn (opt-in)
        if mv.get("live") and mv.get("gesture") in ("rect", "arrow"):
            f0 = releases.get((mv["step"], mv.get("mark")), mv["t1"] + ms["hold_s"])
            sch = r128_sched.get(mv["step"])              # R128: a click target's mark is released on the name
            if sch and sch["mark"] == mv.get("mark"):
                f0 = sch["release"]
            layers.append({"step": mv["step"], "kind": mv["gesture"], "style": "draw", "live": True,
                           "mark": mv.get("mark"), "from": mv["from"], "to": mv["to"], "draw0": mv["t0"],
                           "draw1": mv["t1"], "fade0": round(f0, 4), "fade1": round(f0 + ms["fade_s"], 4)})
            sm_ = (steps_by.get(mv["step"]) or {}).get("marks") or []
            m_ = sm_[mv["mark"]] if isinstance(mv.get("mark"), int) and mv["mark"] < len(sm_) else None
            on_click = bool(m_) and m_["target"].get("of") == "action" and mv["step"] in targets   # (Fable r2 #1: only a
            if mv["gesture"] == "arrow" and on_click:     # mark on the click target, never one on its own box)
                d_ = (tuple(m_["dir"]) if m_.get("dir") else   # the step's own side first (cfbg r12's blind review:
                      clear_side(mv["step"], targets[mv["step"]], mv["t0"], m_.get("arrow_len_px")))   # P3: dir
                                                          # reached only added arrows (N02: and the length, C6)
                                                          # P3 (round 2, S3 10): a live arrow on its
                if d_:                                    # click target comes from the clear side; the footage under
                    tail, head = mk.arrow_points(targets[mv["step"]], W, H, ms, direction=d_,   # the gesture is
                                                 length=m_.get("arrow_len_px"))   # (N02: its length too)
                    redraw_gesture(moves, mv, layers[-1], tail, head)                         # still: the edit redraws it
            if mv["gesture"] == "rect" and on_click and m_["target"].get("box"):   # P4 (round 2, S3 16): the take drew it
                bx, p_ = m_["target"]["box"], ms["rect_pad_px"]   # round the words; the edit frames the step's box,
                xs, ys = (bx[0] - p_, bx[2] + p_), (bx[1] - p_, bx[3] + p_)   # corners in the recorded order (R128
                fx, fy = int(mv["from"]["x"] > mv["to"]["x"]), int(mv["from"]["y"] > mv["to"]["y"])   # may turn it
                redraw_gesture(moves, mv, layers[-1], (xs[fx], ys[fy]), (xs[1 - fx], ys[1 - fy]))   # round later)
                tl.notes.append(f"{mv['step']}: its live rectangle frames {tuple(bx)} (the step's box, P4)")
    click_at = {c["step"]: c["at"] for c in clicks}
    for sid_, sch in r128_sched.items():                  # R128: the cursor leaves the mark as it is released and
        mine = [mv for mv in moves if mv["step"] == sid_]  # arrives just before the click lands on the name (R23)
        app = next((mv for mv in mine if mv.get("gesture") == "approach" and mv.get("mark") == sch["mark"]), None)
        draw = next((mv for mv in mine if mv.get("gesture") in ("rect", "arrow") and mv.get("mark") == sch["mark"]), None)
        mv = max((x for x in mine if not x.get("gesture") and x["t0"] <= sch["click"] + 1e-3),
                 key=lambda x: x["t0"], default=None)
        pt = click_at.get(sid_)
        if draw and draw["gesture"] == "rect" and app and mv and pt and \
                cam.dist((draw["from"]["x"], draw["from"]["y"]), (pt["x"], pt["y"])) < \
                cam.dist((draw["to"]["x"], draw["to"]["y"]), (pt["x"], pt["y"])):
            # the rectangle is drawn the other way round, ending at the corner nearer the click, so the move after the
            # release is short (the footage under the gesture is still, so the direction is the edit's to choose)
            a_, c_ = dict(draw["from"]), dict(draw["to"])
            app["to"], draw["from"], draw["to"], mv["from"] = c_, c_, a_, a_
            ly = next((l for l in layers if l.get("live") and l["step"] == sid_ and l.get("mark") == sch["mark"]), None)
            if ly:
                ly["from"], ly["to"] = c_, a_
            tl.notes.append(f"{sid_}: its rectangle is drawn from the far corner, ending nearer the click (R128)")
        if mv:
            d = cam.dist((mv["from"]["x"], mv["from"]["y"]), (mv["to"]["x"], mv["to"]["y"]))
            t1 = sch["click"] - 0.05                      # the move takes 0.3 s, longer for a far target (2000 px/s
            t0 = min(sch["release"], t1 - max(0.3, d / 2000.0))   # at most), setting off before the release then
            t0 = max(t0, draw["t1"] + 0.25) if draw else t0   # but never before the shape is complete (no shape,
                                                          # a step whose live mark isn't drawn: Fable, R108: no wait)
            mv["t0"], mv["t1"] = round(t0, 4), round(t1, 4)
            if t0 < sch["release"] - 0.05:
                tl.notes.append(f"{sid_}: the pointer sets off for the click {sch['release'] - t0:.2f}s before the "
                                f"mark's release ({d:.0f} px to travel, R128)")
    for sid_, c_t in lead_in.items():                     # an added mark drawn in the lead-in (Fable 2b #1): the
        mine = [mv for mv in moves if mv["step"] == sid_]  # take's own move to the click comes after the drawing, as
        draw = max((x for x in mine if x.get("gesture") in ("rect", "arrow") and x["t1"] <= c_t + 1e-3),   # R128's
                   key=lambda x: x["t1"], default=None)                                           # does, never under it
        mv = max((x for x in mine if not x.get("gesture") and x["t1"] <= c_t + 0.05), key=lambda x: x["t0"],
                 default=None)                            # the move that ends at the click (a drag's press, not its carry)
        back = max((x for x in mine if x.get("gesture") == "retreat" and draw and x["t0"] >= draw["t1"] - 1e-3),
                   key=lambda x: x["t1"], default=None)   # an arrow's back-off after it (Fable 2b r2 N3)
        end = back or draw
        if draw and mv and mv["t0"] < end["t1"] + 0.25:
            if c_t - 0.05 < end["t1"] + 0.3:              # no room before the click: left as the take has it
                tl.warnings.append(f"{sid_}: its mark is drawn too close to the click for the pointer to move "
                                   "after it (lengthen the lead-in, P6, W2)")
                continue
            app = max((x for x in mine if x.get("gesture") == "approach" and x["t1"] <= draw["t0"] + 1e-3),
                      key=lambda x: x["t1"], default=None)
            if app:                                       # the drawing starts where its approach ended (it had been
                draw["from"] = dict(app["to"])            # chained from mid-way along the take's move: Athena p3.18)
            d = cam.dist((end["to"]["x"], end["to"]["y"]), (mv["to"]["x"], mv["to"]["y"]))
            t1 = c_t - 0.05
            if app and mv["t1"] <= app["t0"] + 1e-3 and sid_ in named_in_time:   # X4 (the 14:08 build, 04-C p2.04:
                # only the P6 steps named in time, so the lead-in steps before it plan as they did): the take's move had
                ret = {"step": sid_, "t0": round(max(end["t1"] + 0.25, t1 - max(0.3, d / 2000.0)), 4),   # reached the
                       "t1": round(t1, 4), "from": dict(end["to"]), "to": dict(mv["to"])}   # click target before the
                moves.append(ret)                         # approach set off: it stays, with the real mouse (its menu
                retimed.append(ret)                       # item lit under it), and the pointer comes back to the
                tl.notes.append(f"{sid_}: the pointer comes back to the click after the mark is drawn (P6, R128)")
                continue                                  # target after the drawing

            old_t0 = mv["t0"]
            mv["t0"], mv["t1"] = round(max(end["t1"] + 0.25, t1 - max(0.3, d / 2000.0)), 4), round(t1, 4)
            mv["from"] = dict(end["to"])
            retimed.append(mv)
            tl.notes.append(f"{sid_}: the pointer moves to the click after the mark is drawn (P6, R128)")
            if sid_ in named_in_time and old_t0 < mv["t0"] and hold_to_click(layers, sid_, c_t, old_t0, ms):
                tl.notes.append(f"{sid_}: its mark is held to the click at {c_t:.2f}s, as its move to the click is "
                                "(P6)")
    if retimed:                                           # the renderer walks the moves in order (track.ts cursorAt),
        moves.sort(key=lambda x: x["t0"])                 # and the move after a re-timed one sets off from where it
        for i_, x_ in enumerate(moves[:-1]):              # ends (Fable 2b r2 N1: p3.19's approach still left from
            if any(x_ is r_ for r_ in retimed):           # p3.18's corner, a 66 px jump)
                moves[i_ + 1]["from"] = dict(x_["to"])
    corrections = correction_spans(run_dir, tl.segs, tl)  # R173: recording flaws covered with a clean picture (the
    # timeline is final here); R322, P11: no move to the next target over a held frame, before the camera, captions
    # and hidden spans read the moves and the marks
    tl.notes += hold_still(moves, held_spans(tl.segs, corrections, fps), clicks, layers, ms, hidden)
    card_in = [n["start"] - CARD_SLACK_S for n in narration     # R272: a chapter card comes in on its line's first
               if (steps_by.get(n["step"]) or {}).get("card_s")]   # word; a dim up then lifts before it
    layers += highlights(hl_want, layers, ms, tl, card_in)
    for ly in layers:                                     # K3 (round 1's S3 15): a mark on a pane at the recording's
        if ly["kind"] != "highlight" and clamp_mark(ly, W, H, ms["stroke_px"]):   # edge is drawn inside the frame,
            tl.notes.append(f"{ly['step']}: its {ly['kind']} mark meets the recording's edge; drawn inside the frame")
    for mv in moves:                                      # never off it, and the pointer's gesture with it (a
        clamp_mark(mv, W, H, ms["stroke_px"])             # highlight's dim reaches the edge as it is: Fable r2 #10)
    near_top = set()                                      # R269 with K3: a rectangle on the page's top line drawn
    for ly in layers:                                     # inside the page, its gesture with it (Fable 2b #2)
        if ly["kind"] == "rect" and clamp_page_top(ly, oy, ms["stroke_px"]):
            near_top.add(ly["step"])
            tl.notes.append(f"{ly['step']}: its rect mark meets the page's top; drawn inside the page (R269)")
    for mv in moves:
        if mv["step"] in near_top and mv.get("gesture") in ("approach", "rect"):
            clamp_page_top(mv, oy, ms["stroke_px"])
    fit_frame_boxes(layers, {st_["id"]: st_ for st_, _ in executed}, tl)   # job K1 (R108 S4 to S6): frame_box as
    # the clamps left it, warned about only for the steps the take ran (delta review S1)
    for ly in layers:                                     # when the camera must show it: as the cursor sets off
        if ly["kind"] == "highlight":
            ly["need"] = ly["draw0"]
            continue
        app = [mv for mv in moves if mv["step"] == ly["step"] and mv.get("gesture") == "approach"
               and mv["t1"] <= ly["draw0"] + 1e-3]
        ly["need"] = round(max(app, key=lambda mv: mv["t1"])["t0"], 4) if app else ly["draw0"]
    # a drawn mark is the cursor's gesture (R49), so the cursor shows for it even where R47 hides it, as for an approval
    for mv in moves:
        if mv.get("gesture") in ("approach", "rect", "arrow", "retreat"):
            g0, g1 = mv["t0"] - 0.25, mv["t1"] + (0.4 if mv["gesture"] != "approach" else 0.0)
            cut = []
            for h0, h1 in hidden:
                if h1 <= g0 or h0 >= g1:
                    cut.append([h0, h1])
                    continue
                if h0 < g0:
                    cut.append([h0, round(g0, 4)])
                if h1 > g1:
                    cut.append([round(g1, 4), h1])
            hidden = cut
    hidden = [h for h in hidden if h[1] - h[0] > 0.5]     # a sliver between two gestures would only blink
    # R83: one transition per prompt, at its last cut of Claude's work before the result (David's round 2: one at his
    # own trim, none at the cut 10 s before it), preferably clear of marks and cursor gestures: the peel turns the
    # whole picture, the pen stroke with it (s7_take06 132.5 s, mid-way through p2.09's marks). If no cut is clear,
    # the last one, flagged: David keeps the ones he wants (2026-10-07).
    busy_spans = ([(ly["draw0"] - 0.2, ly["fade1"] + 0.2) for ly in layers]
                  + [(mv["t0"] - 0.2, mv["t1"] + 0.2) for mv in moves if mv.get("gesture")])
    sec = cuts.get("section_transition")                  # R34, R70: the join of a paused take sits at a part
    for sid_, j in section_cuts if sec else []:           # boundary, under the section dissolve
        t_j = next((seg["t"] for seg in tl.segs if seg["type"] == "clip" and seg["src_in"] > j - 1.5 / fps), None)
        if t_j is not None:
            transitions.append({"t": round(t_j, 4), "s": sec["s"], "type": sec["type"], "align": sec["align"],
                                "section": True, "before_step": sid_})
            tl.notes.append(f"transition: {sec['type']} at {t_j:.2f}s, where the second recording starts ({sid_}, R70)")
    for k in sorted(cands):                               # every prompt gets one; David keeps the ones he wants
        long_ = [c for c in cands[k] if c["skipped_s"] >= wct.get("min_skip_s", 0.0)]   # R90: a cut under 1 s
        if not long_:                                                                    # hides no time
            tl.notes.append(f"transition: none for the prompt sent at {busy[k][0]:.2f}s src, its cuts skip "
                            + ", ".join(f"{c['skipped_s']:.2f}" for c in cands[k]) + f"s (under {wct['min_skip_s']}s, R90)")
            continue
        clear = [c for c in long_ if not any(a < c["t"] + c["s"] and c["t"] - 0.2 < b for a, b in busy_spans)]
        tr = clear[-1] if clear else {**long_[-1], "crosses_mark": True}
        transitions.append(tr)
        tl.notes.append(f"transition: {tr['type']} at {tr['t']:.2f}s, the last "
                        + ("clear cut" if clear else "cut (every cut of this prompt's work falls on a mark or a gesture)")
                        + f" of Claude's work for its prompt ({tr['skipped_s']:.2f}s skipped, R83)")

    # camera: beats (boxes that must be on screen, and when) and full-frame needs (navigation), SPEC §7.2
    by_step = {}
    for e in events:
        by_step.setdefault(e["step_id"], []).append(e)
    beats_, fulls = [], []
    mark_beats = []                                       # (beat, layer): K3, R281's early framing below
    lit_floor = (st["zoom"].get("named_floor_px") if st["zoom"].get("lit_text_zoom", True)   # build 4a, item 3
                 and (Path(run_dir) / "raw.mp4").exists() else None)
    lit_ocr = None
    b5c_lit = (zoom_r565.REST_AIM_PX if zoom_r565.b5c_on() and (Path(run_dir) / "raw.mp4").exists() else None)
    pad = lambda bx, d: (bx[0] - d, bx[1] - d, bx[2] + d, bx[3] + d)
    mL, mT, mR, mB = cam.margins(st["zoom"])
    cap = cam.cap_of(st["zoom"])
    press = {c["step"]: c["at"] for c in clicks}
    click_at = {c["step"]: c["t"] for c in clicks}       # R295: a click target counts through its ring
    page_at = {}                                          # K2: the page path last logged in each tab
    for step, s in executed:
        sid = step["id"]
        V = max(vt.get(s["kind"], 1.0), step.get("dwell", {}).get("min_s", 0.0))
        mine = [ly for ly in layers if ly["step"] == sid]
        act = tl.to_edit_near(s["act"]) if "act" in s else None
        res = tl.to_edit_near(s["result"]) + V
        n = placed.get(sid)
        tab = (step["action"].get("target") or {}).get("tab")
        new_page = (act is not None and step["action"]["type"] not in ("navigate", "switch_tab")
                    and cam.opens_page(step, by_step.get(sid, []), page_at.get(tab)))
        path = next(((e.get("detail") or {}).get("path") for e in by_step.get(sid, []) if e["phase"] == "expect_met"),
                    None)
        if path:
            page_at[tab] = path
        if step["action"]["type"] == "navigate":
            fulls.append({"step": sid, "t0": min([tl.to_edit_near(s["start"])] + [ly["need"] for ly in mine]),
                          "t1": max([res] + [ly["fade1"] for ly in mine])})
        elif s["kind"] == "switch_tab" and act is not None:      # the pointer goes up to the tab strip (R40)
            fulls.append({"step": sid, "t0": tl.to_edit_near(s.get("move", s["act"])) - 0.2, "t1": res})
        elif (cam.is_nav_result(step, by_step.get(sid, [])) or (new_page and step.get("show_page"))) and act is not None:
            fulls.append({"step": sid, "t0": act, "delay": 0.35,      # after the click ring, unless a cut comes first;
                          "t1": max([res] + [ly["fade1"] for ly in mine if ly["draw0"] > act])})   # a page loaded in
            if new_page and step.get("show_page"):                    # the tab whose line is about it (K2, R281)
                tl.notes.append(f"{sid}: another page loads in the tab and its line is about it, so full frame from "
                                f"the click to {res:.2f}s (K2, R281)")
        elif new_page and act is not None:                            # R281: a page load alone is no reason to zoom
            tl.notes.append(f"{sid}: another page loads in the tab; the camera stays at its zoom (R281)")
        if s["kind"] == "drag" and sid in press and n:   # K8 (R274): a drag whose drop no zoom can keep inside
            k_ = cal["geometry_measured"]["px_per_css"]   # title-safe plays at full frame through its line, rather than
            by_ = step["action"].get("by") or {}          # a retake (round 1's S3 17 and 19: the heat map's corner)
            dx, dy = press[sid]["x"] + by_.get("x", 0) * k_, press[sid]["y"] + by_.get("y", 0) * k_
            carry = [m for m in moves if m["step"] == sid and not m.get("gesture")]   # a drag `to` a target: the
            if carry and not by_:                                                     # carry's end (Fable r2 #12)
                dx, dy = max(carry, key=lambda m: m["t1"])["to"]["x"], max(carry, key=lambda m: m["t1"])["to"]["y"]
            if min(dx - mL / cap, dy - mT / cap, W - dx - mR / cap, H - dy - mB / cap) < 0:
                fulls.append({"step": sid, "t0": n["start"], "by": True, "t1": max([n["start"] + n["length"], res]
                                                                                  + [ly["fade1"] for ly in mine])})
                tl.notes.append(f"{sid}: its drop at ({dx:.0f}, {dy:.0f}) can't sit inside title-safe at any zoom, so "
                                "its line plays at full frame (K8, R274)")
                continue
        if (step.get("zoom") or {}).get("mode") == "none":      # an overview (the dashboard tour, p5.14b): the whole
            framed = bool(step.get("whole")) and act is not None   # page through its line and its marks, no beats,
            fulls.append({"step": sid, "t0": min([n["start"] if n else (act if act is not None else res - V)]   # full by
                                                 + [ly["need"] for ly in mine]), "by": True,               # its start;
                          "t1": res if framed else max([res] + ([n["start"] + n["length"]] if n else [])  # a dialog it
                                                       + [ly["fade1"] for ly in mine])})                 # opens is
            if not framed:                                # framed from its result (round 2: S3 2, 21; Athena 1)
                continue
        line_end = placed[sid]["start"] + placed[sid]["length"] if sid in placed else None   # R295: each beat's
        if sid in subject_box and sid in placed:                                           # span (`until`)
            beats_.append({"step": sid, "t": placed[sid]["start"], "box": subject_box[sid], "until": line_end})
        zon = (step.get("zoom") or {}).get("on")         # R156: what a tight step's shot is on, where the run log has
        if zon and (zwarn_ := zoom_on_reach(step, st["zoom"], W, H)):   # R625 (V05B): a box too big for its level
            tl.warnings.append(zwarn_)
        if zon and sid in placed:                        # no box (a typed field); apart: framed on its own, even
            beats_.append({"step": sid, "t": placed[sid]["start"], "box": tuple(zon["box"]),   # inside a dialog
                           "apart": bool(zon.get("apart")), "until": line_end,               # framed whole; level
                           "level": zon.get("level")})                       # (R336): this shot's, not the step's
        for ly in mine:
            for k in ly.get("path", [])[1:]:
                beats_.append({"step": sid, "t": k["t"], "box": pad((min(k["from"]["x"], k["to"]["x"]),
                               min(k["from"]["y"], k["to"]["y"]), max(k["from"]["x"], k["to"]["x"]),
                               max(k["from"]["y"], k["to"]["y"])), ms["stroke_px"])})
            a, c = (ly["from"]["x"], ly["from"]["y"]), (ly["to"]["x"], ly["to"]["y"])
            # a mark in the browser chrome (the address bar, a tab): full frame while it shows (R40). Judged by the
            # rectangle's centre or the arrow's head, not the top edge: a rectangle's pad reaches 1 px above the page
            # on a target at the page's top (p2.19's analysis name in round 3: a needless full frame, R125)
            if (c[1] if ly["kind"] == "arrow" else (a[1] + c[1]) / 2) < oy:
                fulls.append({"step": sid, "t0": ly["need"], "t1": ly["fade1"]})
                continue
            t_need = ly["need"]
            if st["zoom"].get("safe_px"):                 # R123: never pan a mark out of view while it's up: a move
                up = [o["fade0"] for o in layers if o is not ly and o["draw0"] < ly["need"] <= o["fade1"] + 1e-6]
                if up:                                    # toward the next mark starts as the last one starts to fade
                    t_need = min(max(t_need, max(up) + st["zoom"]["pan_s"]), ly["draw1"])   # (a mark released as the
                                                          # next move starts, fade1 == need, counts as up: round 4)
            bt_ = {"step": sid, "t": t_need, "box": pad(mark_need_box(ly), ms["stroke_px"]),   # job K1 (note 12):
                                                          # a frame_box mark's framed part only is a need
                   "until": ly["fade1"], "arrive_by": ly["draw0"]}
            th = abs(c[1] - a[1]) - 2 * ms.get("rect_pad_px", 0)   # R283: a rectangle around text too small for a
            if (ly["kind"] == "rect" and ly.get("reads") and 0 < th   # phone at rest (a value, not a place's label)
                    and th * st["zoom"]["level"] < MARK_TEXT_MIN_PX):
                bt_["level"] = round(min(cam.cap_of(st["zoom"]), MARK_TEXT_PX / th), 2)    # comes with the zoom that
                tl.notes.append(f"{sid}: its mark frames text {th:.0f} px tall, {th * st['zoom']['level']:.0f} px at "
                                f"rest, so a {bt_['level']}x shot while it is up (R283)")   # makes it readable
            if ly.get("zoom_min"):                        # stage 3 (05-C p2.11, K7 on R556's lit number): not
                bt_["min_s"] = min(cap, ly["zoom_min"])   # held in a wider shot; framed afresh (camera.plan_shots)
            elif ((ly["kind"] == "highlight" and lit_floor)   # build 4a: a spotlight on small text gets K7's floor
                  or (ly["kind"] == "rect" and b5c_lit)):  # from K7's own measure (zoom_min, above, stays the
                try:                                      # override); loop build 5c: a box round small text too (K7)
                    from pipeline.edit import named_area
                    if lit_ocr is None:
                        lit_ocr = named_area.OcrCache(run_dir, named_area.cache_dir(run_dir))
                    t_src = named_area.src_at(tl.segs, ly["draw1"])
                    bx = (mark_need_box(ly) if ly.get("frame_box")   # job K1 (R108 S3): the framed part's text
                          else (ly["from"]["x"], ly["from"]["y"], ly["to"]["x"], ly["to"]["y"]))
                    fit = min((W - mL - mR) / max(bx[2] - bx[0], 1), (H - mT - mB) / max(bx[3] - bx[1], 1))
                    z_, h_, why_ = lit_text_zoom(lit_ocr.words([t_src])[named_area.OcrCache.key(t_src)], bx,
                                                 lit_floor if ly["kind"] == "highlight" and lit_floor else b5c_lit,
                                                 fit, cap)
                    if z_:
                        bt_["min_s"] = z_
                        if ly["kind"] == "rect":          # loop build 5c: a whole gives way to it (zoom.yield_wholes)
                            bt_["r565_mark"] = True
                        tl.notes.append(f"{sid}: its spotlight lights text {h_:.0f} px tall, under K7's {lit_floor} px "
                                        f"floor at full frame, so the camera is at least {z_}x while it is up (build "
                                        f"4a{'; ' + why_ if why_ else ''})")
                except Exception as e:                    # no recording, ffmpeg or OCR: framed as before, and said
                    tl.notes.append(f"{sid}: spotlight text not measured (build 4a): {type(e).__name__}: "
                                    f"{str(e)[-120:]}")
            beats_.append(bt_)
            mark_beats.append((bt_, ly))
        if sid in targets and "arrive" in s and step["action"]["type"] not in ("navigate", "switch_tab"):
            zon_ = (step.get("zoom") or {}).get("on")     # R340: an unvoiced click's zoom.on is what its shot holds,
            if zon_ and sid not in placed:                # not the whole of a target too big for the zoom (an editor
                b_, p_ = zon_["box"], press.get(sid)      # 585 px tall eased a must-read formula out to 1.42x), where
                pt_ = (step["action"].get("target") or {}).get("point")   # (2026-11-12, module 07 B: a hover has no
                if not p_ and step["action"]["type"] == "hover" and pt_:  # press: its point in its target's box, so
                    t_ = targets[sid]                                     # a silent hover along a submenu, on the
                    p_ = {"x": t_[0] + pt_.get("x", 0.5) * (t_[2] - t_[0]),        # whole window, isn't a full-frame beat
                          "y": t_[1] + pt_.get("y", 0.5) * (t_[3] - t_[1])}        # that a dialog's whole swallows, R479)
                if not (p_ and b_[0] <= p_["x"] <= b_[2] and b_[1] <= p_["y"] <= b_[3]):   # the box holds the click
                    tl.warnings.append(f"{sid}: " + ("no click point recorded" if not p_ else "its zoom.on box doesn't "
                                                     "hold its click") + "; framed on the whole target")
                    zon_ = None
            beats_.append({"step": sid, "t": tl.to_edit_near(s["arrive"]),
                           "box": tuple(zon_["box"]) if zon_ and sid not in placed else targets[sid],
                           "until": round(click_at[sid] + RING_S, 4) if sid in click_at else None,
                           "arrive_by": click_at.get(sid)})
        elif sid in targets and s["kind"] == "scroll":       # a reply read on camera: a band through the middle of
            x0, y0, x1, y1 = targets[sid]                       # the conversation, which the text scrolls through,
            half = (H / (step.get("zoom") or {}).get("max", st["zoom"]["level"]) - 2 * st["zoom"]["margin_px"]) / 2
            cy = (y0 + y1) / 2                                  # sized to fit at the step's zoom
            beats_.append({"step": sid, "t": tl.to_edit_near(s["act"]),
                           "box": (x0, max(y0, cy - half), x1, min(y1, cy + half))})
    cut_times = [round(seg["t"], 4) for prev, seg in zip(tl.segs, tl.segs[1:])
                 if ((seg["type"] == "clip" and (prev["type"] == "hold" or seg.get("transition_in") == "cut"))
                     or seg.get("card")) and not seg.get("still_cut")]   # an R128 cut joins identical frames with
                                                                        # the mark up: a camera jump there would show
    pic = activity.load(run_dir)                          # (act is a step's action time by now)
    # a cut that skips footage where nothing changed (or a freeze that plays on from its own frame) shows the same
    # picture on both sides: it hides no camera change, which would show as a snap (S3 at 00:04:05:25, 1.74x to
    # full frame over a 0.2 s cut). The camera zooms out there on its usual ramp; the click rings still stop there
    same = {round(seg["t"], 4) for prev, seg in zip(tl.segs, tl.segs[1:])
            if seg["type"] == "clip" and same_across(pic, fps, prev, seg, pace["activity_min_pct"])}
    cam_cuts = [t for t in cut_times if t not in same]
    for seg in tl.segs:                                   # a title card (R39) is full frame, from its first frame
        if seg.get("card"):
            fulls.append({"step": "card", "t0": seg["t"], "t1": seg["t"] + seg["dur"]})
    for t0, t1 in tl.lapses:                              # so is a live time-lapse: the whole IDE at work, the
        fulls.append({"step": "lapse", "t0": t0, "t1": t1})   # panel and the Explorer where files appear
    tight = {st_["id"]: st_["zoom"]["max"] for st_ in doc["steps"] if (st_.get("zoom") or {}).get("max")}
    cap = cam.cap_of(st["zoom"])                          # R42: no shot goes past the camera's cap, so a step that
    for step, _ in executed:                              # asks for more is told, not clipped quietly
        zm = tight.get(step["id"])
        if zm is not None and zm > cap + 1e-6 and st["zoom"].get("enabled", True):
            tl.warnings.append(f"{step['id']}: its zoom.max {zm}x is above the camera's cap of {cap}x (edit_settings "
                               f"zoom.max {st['zoom']['max']}, soft_factor x capture_px_per_output_px), so its shot "
                               f"stops at {cap}x (R42)")
    found = dialogs.found(executed, b, run_dir, fps, tl.notes) if st["zoom"].get("dialogs") == "auto" else {}
    wholes = whole_subjects(executed, [st_["id"] for st_ in doc["steps"]], b, placed, tl, run_dir, fps, st["zoom"],
                            find_box, W, H, oy, found)
    named_bt, named_recs = [], None                       # R565 (switch, loop build 5c): the planner zooms for a
    n_items = None                                        # name a line says, a control it clicks, a value it reads
    if zoom_r565.b5c_on():
        n_items, n_jobs = named_items(run_dir, narration, tl.segs, doc, st, tl)
    drag_win = {c["step"]: (c["t"], target_until[c["step"]] - 0.5 + wiggles.get(c["step"], 0.0) + cam.DROP_HOLD_S)
                for c in clicks if c["step"] in target_until}   # a drag's press to its drop hold's end (K15)
    ring_hold = cam.ring_hold_s(fps)                      # R651 (job L5, K4's proposal 1): the camera moves off a click
    #                                                       only once its ring has gone and RING_HOLD_AFTER_S more
    if n_items is not None:                               # None: not run (no recording, a fault): no named_zoom
        named_bt, named_recs = zoom_r565.named_beats(n_items, {s_["id"]: s_ for s_ in doc["steps"]}, wholes, fulls,
                                                     st["zoom"], W, H, targets, tl.notes, n_jobs, doc, drag_win)
    zoom_r565.yield_wholes(wholes, mark_beats, st["zoom"], doc, W, H, tl.notes,   # R565 (switch): small text first
                           named=named_bt, marks=[ly for ly in layers if "draw0" in ly and "draw1" in ly]
                           + [{"draw0": a_, "draw1": b_, "style": "drop"} for a_, b_ in drag_win.values()]
                           + ([{"draw0": c["t"], "draw1": c["t"] + mk.ring_s(c) + ring_hold, "style": "ring"}
                               for c in clicks]
                              if zoom_r565.b5c_on() else []))
    #                      loop build 5g: and clear of a click's ring (R301: wait_for_rings would hold the move past
    #                      it and the mark after, so the part came after its word: 06-A p1.03 "Angle" at 1.79x)
    #                      loop build 5e: a whole shown first gives way clear of a drag's press to its drop hold's
    #                      end too (K15: 06-E p2.02's move to "Rows" fell in the drop's hold, 1.17x at the word)
    reads = {st_["id"] for st_ in doc["steps"] if (st_.get("zoom") or {}).get("read")}   # R336: framed on their own,
    for bt in beats_:                                     # never merged into a dialog framed whole
        if bt["step"] in reads:
            bt["apart"] = True
    for w in wholes:                                      # R123: what a line refers to is shown whole: the dialog's
        if not w["framed"]:                               # own beats share its box, so the camera frames all of it
            continue                                      # (a panned dialog, R125: its beats are framed on their own)
        for bt in beats_:                                 # (not the opening step's own click before it appears:
            if (w["t0"] - st["zoom"]["pan_s"] <= bt["t"] <= w["t1"] and not bt.get("apart")   # round 2's S3 p1.05,
                    and not (bt["step"] == w["step"] and bt["t"] < w["t0"])):   # whose Next on the box before made
                                                                                # the union full frame to 105 s)
                u = cam._union([bt["box"], w["box"]])
                if w.get("top") and cam._fit(u, st["zoom"], W, H) < min(st["zoom"]["level"], w["read_level"]) - 1e-6:
                    continue                          # K14: the title and this beat don't read together: the beat's
                if w.get("r565_level") and cam._fit(u, st["zoom"], W, H) < w["r565_level"] - 1e-6:
                    continue                          # R565 (build 5c): a whole narrowed for a name keeps its zoom;
                                                      # a beat that would widen it past that is framed on its own
                swallowed = swallowed_beat(w, bt, u, st["zoom"], W, H)
                if swallowed:                         # P4, K3 (R479): told, not changed (the shot still holds both)
                    tl.warnings.append(swallowed)
                if zoom_r565.b5c_on() and "own_box" not in bt:   # loop build 5e (finding 8): its own box, for
                    bt["own_box"] = tuple(bt["box"])              # camera.no_blip's fold into the whole after
                bt.update(box=u, whole=True, t_end=w["t1"], fit=w["fit"],   # own shot (what the line is about first)
                          align=w.get("align"), **({"level": w["r565_level"]} if w.get("r565_level") else {}))
        beats_.append({"step": w["step"], "t": w["t0"], "box": w["box"], "whole": True, "t_end": w["t1"],
                       "fit": w["fit"], "align": w.get("align"), "until": w["t1"],
                       **({"level": w["r565_level"]} if w.get("r565_level") else {})})   # R565 (loop build 5c)
    subjects += [(w["shown"], w.get("r565_t1", w["t1"]) if zoom_r565.b5c_on() else w["t1"],   # captions keep off it
                  w.get("dialog") or (w.get("r565_box") if zoom_r565.b5c_on() else None) or w["box"], "soft")
                 for w in wholes]   # (loop build 5c: a whole R565 cut short or narrowed, to its own end, all of it)
                                                                            # where they can (K14: the whole dialog)
    abouts = about_subjects(executed, b, placed, tl, run_dir, fps, find_box, sub)   # what a line is about (round 2):
    for sp in repeat_spans:                               # R304: a summarising line is about where its rest acts (its
        boxes = [targets[x] for x in sp["steps"] if x in targets]   # steps' click targets): one shot holds it all
        if boxes:                                         # while the rest plays, and captions keep off it
            u = cam._union(boxes)
            abouts.append({"step": sp["summary"], "t0": sp["t0"], "t1": sp["t1"], "repeat": True,
                           "what": f"the repeat's items, {', '.join(sp['items'])} (R304)",
                           "box": [round(v, 1) for v in (u[0] - 6, u[1] - 6, u[2] + 6, u[3] + 6)]})
    for a_ in about_beats(abouts):                        # in frame as it starts, and captions never on it (one too
        beats_.append(a_)                                 # big for any zoom is panned to at the zoom, R125, R281:
                                                          # camera.py)
    for w in wholes:                                      # K5 (round 1's S3 7): as a dialog framed whole closes, the
        u = w.get("until")                                # camera goes back to rest on where its closing click landed,
        if not w["framed"] or u not in targets:           # unless another beat comes within REST_AFTER_S (no churn)
            continue
        if any(w["t1"] < bt["t"] <= w["t1"] + st["zoom"]["pan_s"] + REST_AFTER_S for bt in beats_):
            continue
        t_rest = round(w["t1"] + st["zoom"]["pan_s"] + 0.05, 4)
        beats_.append({"step": u, "t": t_rest, "box": targets[u], "rest": True, "until": t_rest})   # the
        # pan sets off as it closes, not before (round 2: S3 p3.28's swatches cut off by 34 px at their last frame)
        tl.notes.append(f"{u}: back to rest as {w['what'] or 'the dialog'} closes, at {w['t1']:.2f}s (K5)")
    claimed = {st_["id"] for st_ in doc["steps"] if st_["id"] in reads and (st_.get("zoom") or {}).get("on")}
    for bt, early in early_mark_beats(mark_beats, beats_, layers, clicks, sentence_starts(placed), st["zoom"]["pan_s"],
                                      claimed):
        beats_.append(bt)                                 # K3, R281: a mark's place in view as its sentence names it
        tl.notes.append(f"{bt['step']}: its mark's box in view from {bt['t']:.2f}s, the start of the sentence it is "
                        f"drawn in, {early:.1f}s before the cursor sets off to draw it (K3, R281)")
    beats_ += named_bt                                    # R565 (loop build 5c): apart, never in a whole's union
    tight_levels(beats_, tight, reads)                    # R42, R156: after every beat is in (its about and whole too)
    subjects += about_keep_out(abouts, W, H)
    subjects += [(placed[st_["id"]]["start"], placed[st_["id"]]["start"] + placed[st_["id"]]["length"], tuple(k_["box"]))
                 for st_ in doc["steps"] if st_["id"] in placed for k_ in st_.get("keep_in_frame") or []]   # R353: nor on these
    results = result_subjects(executed, placed, tl, run_dir, fps, W, H,   # what a click brought up: captions keep
                              skip={st_["id"] for st_ in doc["steps"]       # off it to its line's end (C2)
                                    if any(a.get("target") == "appears" for a in st_.get("about") or [])}, b_=b)
    subjects += [(r_["t0"], r_["t1"], r_["box"], *(("soft",) if r_.get("soft") else ())) for r_ in results]
    beats_ += line_subjects(executed, placed, beats_, abouts, wholes, targets, results, layers, tight,
                            ms["stroke_px"])           # R295: a tight hold ends with a line about more than it holds
    zc_ = zoom_r565.for_camera(st["zoom"], doc, W, H, mark_beats, beats_, tl.notes)
    rings = [(c["t"], min(c["t"] + mk.ring_s(c) + ring_hold, next((t for t in cut_times if t > c["t"]), math.inf)),
              (c["at"]["x"], c["at"]["y"])) for c in clicks]            # R301: no move while a click's circle shows;
    #                                                       R651 (job L5): nor until ring_hold after it (cam.ring_hold_s)
    if zoom_r565.b5c_on():                                # loop build 5e (finding 8): a closer shot a whole's shot
        zc_ = dict(zc_, fold_s=cam.FOLD_S, min_s_level=True,   # replaces within a second is folded into it
                   click_at={},                           # (no_blip); a beat's min_s is its level (K7); finding 7:
                   rings=[(r0, r1) for r0, r1, _ in rings])   # (F4, Fable finding 2: the circles wait_for_rings gets)
        for c in clicks:                                  # a beat too big for the rest is framed on its step's
            zc_["click_at"].setdefault(c["step"], []).append((c["t"], c["at"]["x"], c["at"]["y"]))   # click point
    k10_notes = []                                        # (into the plan's notes after plan_shots; R108 review)
    if cam.k10_on():                                      # K10 (R586; job Q1, 2026-12-05): the passes after the shots
        rings = cam.rings_from_box(rings, clicks, layers, targets, notes=k10_notes)   # hold the camera from the
        #                                                   click's own box's draw, through the click and its ring
        #                                                   (AIDV_K10_CAMERA=0: off)
    keys, cam_notes = cam.plan_shots(beats_, fulls, cam_cuts, zc_, W, H, oy, tl.T)
    cam_notes += k10_notes
    draws = [(ly["draw0"], ly["draw1"], mark_need_box(ly))   # job K1 (R108 S1): a frame_box mark's framed part,
             for ly in layers if "from" in ly and "to" in ly]   # as its beat (here and in mdraws below)
    keys = cam.wait_for_rings(keys, rings, draws, W, H, cam_notes, fps)
    if m07.on():                                          # loop build 5a (K15, R524): the camera holds after a drop,
        # the drops read as the check reads them (checks_r52x.drops, the release after the step's drop_wiggle_s)
        from pipeline.edit.checks_r52x import drops as drag_drops
        dd = drag_drops({"cursor": {"clicks": clicks, "moves": moves}, "segments": tl.segs,
                         "click_targets": [{"step": s_, "until": u_, **({"drop_wiggle_s": wiggles[s_]} if s_ in wiggles
                                                                        else {})} for s_, u_ in target_until.items()]})
        keys = cam.hold_after_drops(keys, dd, draws, W, H, cam_notes, fps,
                                    st["zoom"].get("drop_hold_s", cam.DROP_HOLD_S))
        if zoom_r565.b5c_on():                            # loop build 5c (5a review 3): a move the drop hold pushed
            again = []                                    # may now run under the next click's ring: the rings once
            k2 = cam.wait_for_rings(keys, rings, draws, W, H, again, fps)   # more, then the holds once more (their
            if k2 != keys:                                # fold keeps K15 whatever the rings did)
                keys = cam.hold_after_drops(k2, dd, draws, W, H, again, fps,
                                            st["zoom"].get("drop_hold_s", cam.DROP_HOLD_S))
                cam_notes += [n + " (after the drop holds)" for n in again if n not in cam_notes]
    for k0, k1 in zip(keys, keys[1:]):                    # a change on a cut lands on the cut's own frame
        if k1["t"] - k0["t"] < 1 / fps:
            fc = round(k1["t"] * fps)
            k0["t"], k1["t"] = round((fc - 1) / fps, 4), round(fc / fps, 4)
    if zoom_r565.b5c_on():                               # K6 (R537): one zoom, not two (loop build 5c)
        from pipeline.edit.checks_r52x import MARK_REST_S, _on_click_target   # (mdraws: no_blips' and R569's guards
        rest_ = st["zoom"].get("mark_rest_s", MARK_REST_S)  # below too)
        mdraws = [(ly["draw0"], ly["draw1"] + (rest_ if ly.get("style") == "draw"   # a ring, a mark's draw and its
                                               and not _on_click_target(ly, targets) else 0.0),   # rest (K16, not
                   mark_need_box(ly))                     # P6's on a click target) or a drop's
                  for ly in layers if "from" in ly and "to" in ly]   # hold (K15); 5g: each with its box (finding 5)
        keys = cam.no_stutter(keys, cam_cuts, cam_notes,  # job L5: with R651 on, the merge keeps R569's guards (a
                              cam.blip_guards(rings, mdraws, dd if m07.on() else (), 0.0,   # mark being drawn in the
                                              st["zoom"].get("drop_hold_s", cam.DROP_HOLD_S),   # middle shot, 18 p1.02)
                                              subjects=True) if cam.r651_on() else None, fps, W, H)
    keys = cam.no_snaps(keys, cam_cuts, cam_notes, fps, W, H)   # R558, K17: no snap off a cut (loop build 3)
    late_arr = []                                         # loop build 5g (finding 4): moves arriving later, listed
    if zoom_r565.b5c_on():                                # loop build 5e (Fable on 5c, finding 2): the last pass, no
        #                                                   move under 0.3 s and no shot held under 0.5 s between two
        #                                                   moves, never moving newly under a ring, a mark's draw and
        #                                                   its rest or a drop's hold (mdraws, above)
        serves_ = [((bt_.get("arrive_by") or (bt_["t"] + zoom_r565.NAMED_LEAD_S if bt_.get("named") else bt_["t"])),
                    tuple(bt_["box"]), bt_.get("until") or bt_.get("t_end"))
                   for bt_ in beats_ if bt_.get("box") and bt_.get("t") is not None]
        firsts_ = [(w_["t0"], w_["r565_whole_t1"], tuple(w_["box"])) for w_ in wholes
                   if w_.get("r565_whole_t1") is not None and w_.get("framed")]   # loop build 5g (Fable on 5e,
        keys = cam.no_blips(keys, cam_cuts, cam.blip_guards(rings, mdraws, dd, 0.0,   # findings 4 and 5)
                                                            st["zoom"].get("drop_hold_s", cam.DROP_HOLD_S),
                                                            subjects=True),
                            cam_notes, fps, serves=serves_, firsts=firsts_, late=late_arr, W=W, H=H)
        import os as os_                                  # R569 (David, 2026-11-14): one camera move between two
        if os_.environ.get("AIDV_R569_OFF") != "1":       # framings, at one speed; the passes' guards kept, a pair
            keys = cam.one_move(                          # a guard blocks left with a note (pipeline.edit.r569
                keys, sorted({t_ for sg_ in tl.segs if sg_.get("card")   # reports it); AIDV_R569_OFF=1: without it
                              for t_ in (sg_["t"], sg_["t"] + sg_["dur"] / 2, sg_["t"] + sg_["dur"])}
                             | set(cam.part_cuts(narration))),   # (a part's chapter card: never across it)
                cam.blip_guards(rings, mdraws, dd, 0.0, st["zoom"].get("drop_hold_s", cam.DROP_HOLD_S), subjects=True),
                cam_notes, fps, W, H,
                named=[(bt_["t"], bt_.get("until"), tuple(bt_["box"]), bt_.get("min_s")) for bt_ in named_bt
                       if bt_.get("box")],
                rest=cam.far_rest_of(st["zoom"]), pan_s=st["zoom"]["pan_s"], ramp_s=st["zoom"]["ramp_s"],
                lines=[n_["start"] for n_ in narration])
    for w_ in [w_ for w_ in wholes if w_.get("last")][-1:]:   # R610 (David, 2026-11-16; opt-in, a whole's "last"):
        keys = cam.last_move(keys, w_["t0"], tuple(w_["box"]), cam_notes, W, H,   # once the finished view is framed
                             w_.get("what") or "the whole view", w_["step"])       # whole, the camera stays there
    def r569_stops(ks):                                   # job Q1: R569's stops on the keys, as the precheck counts
        from pipeline.edit import r569 as r569_            # them (pipeline.edit.r569); the two waits below never add one
        return sum(bool(f["stop"]) for f in r569_.check({"width": W, "height": H, "fps": fps, "camera": ks,
                                                          "settings": {"zoom": st["zoom"]}, "narration": narration,
                                                          "segments": tl.segs, "notes": list(cam_notes)}))
    def cam_stops(ks):                                    # job Q1: R569's stops and the others a camera wait could
        return r569_stops(ks) + wait_stops_more(ks, W, H, fps, st["zoom"], layers, ms, oy,   # add (wait_stops_more)
                                                {s_["id"]: s_ for s_ in doc["steps"]}, named_recs)
    if cam.k6_draws_on():                                 # K6's planner part (job Q1): no mark drawn while the
        keys = cam.draws_kept(keys, [(ly["draw0"], ly["draw1"], mark_need_box(ly)) for ly in layers   # camera moves
                                     if "from" in ly and "to" in ly and ly.get("style") == "draw"], W, H, cam_notes, fps,
                              stops=cam_stops)
    if cam.y24_on():                                      # Y2's proposal 4 (job Q1): no later pass undoes the ring
        keys = cam.rings_kept(keys, rings, draws, W, H, cam_notes, tl.warnings, fps,   # wait; one left is a warning
                              stops=cam_stops)
    zoom_r565.verify_named(named_recs or [], keys, W, H, fulls, cam_notes)   # R565 (loop build 5c): framed or listed
    for c in clicks:                                      # a ring never carries over a cut onto another screen
        nxt = next((t for t in cut_times if t > c["t"]), None)
        if nxt is not None:
            c["until"] = nxt
    tl.notes += cut_drag_arrows(layers, cut_times, ms["fade_s"])   # nor a drag's arrow (R108 review B2b, should 1)
    # B4 (R625, job F04B, 2026-11-18; opt-in): a step's "ring_until" ends its click's ring with the window or list the
    # click closed (ring_until_ends). The camera's ring spans above (mk.ring_s) keep the full CLICK_RING_S on purpose:
    # the camera waits as for any ring, the stricter side (R108 review, should 3); the R301 check reads "until"
    b4_notes, b4_warnings = ring_until_ends(executed, clicks, tl.to_edit_near, fps)
    tl.notes += b4_notes
    tl.warnings += b4_warnings
    tl.notes += cam_notes
    from pipeline.edit import pointer_real as pr_     # B8 (R625, P20): a step's pointer_park parks or hides the drawn
    tl.notes += pr_.park_moves(moves, hidden, {st_["id"]: st_ for st_, _ in executed}, narration, end=tl.T,   # pointer,
                               clicks=clicks)            # never before a click in the rest (R108 review B2b, must 1)
    pace_notes, pace_warnings = pace_moves(moves, keys, clicks, layers, held_spans(tl.segs, corrections, fps),   # R352
                                           {x for sp in repeat_spans for x in sp["steps"]}, W, H, hidden)
    tl.notes += pace_notes
    tl.warnings += pace_warnings

    caps.sort(key=lambda c: c["start"])                   # a run-on line's last cue lingers into the next line's
    for c0, c1 in zip(caps, caps[1:]):                    # first: it ends where that one starts (overlapping cues
        if c0["end"] > c1["start"]:                       # come into Premiere merged plus a duplicate; R85)
            c0["end"] = c1["start"]
    overlay_variants(overlays, keys, tl, run_dir, fps, W, H, layers)   # R140: dark on light, light on dark
    cards = [(o["t0"], o["t1"], overlay_area(o, W, H) if o.get("plan_overlay")   # captions keep off the cards
              else mk.overlay_box(o["edge"], W, H))       # and the compositions (by box or edge band)
             for o in overlays if (overlay_area(o, W, H) if o.get("plan_overlay") else o.get("edge"))]
    more, more_notes = review_keep_out(run_dir, ex_dir, placed, ms, sub, keys, W, H, clicks,   # and the overlay
                                       marks=layers)                                  # round's
    cards += more                                                                      # pieces (round 2)
    tl.notes += more_notes
    line_spans = [(n["start"], n["start"] + n["length"], n["step"]) for n in narration]   # R182
    read_ahead = cue_changes(run_dir, tl.segs, caps, W, H, st["captions"])   # R477: what opens under each cue
    subjects += named_subjects(run_dir, narration, tl.segs, doc, st, tl)   # C2 (loop build 2): what each line names
    cards += oval_keep_out(ex_dir, st, W, H, tl.T)        # X6, R231 (loop build 2): the oval's hand-over corner
    clear_for = lambda t0, t1: keep_clear(t0, t1, moves, clicks, targets, layers, keys, (W, H), subjects, cards,
                                          line_spans, target_until, changes_for(read_ahead, t0, t1))   # build 2d
    by_sid = {s_["id"]: s_ for s_ in doc["steps"]}
    card_spans = [(n["start"], n["start"] + by_sid[n["step"]]["card_s"]) for n in narration
                  if (by_sid.get(n["step"]) or {}).get("card_s")]
    if card_spans:                                        # build 4a, item 8: a cue under the chapter card is placed
        clear_for = card_clear(clear_for, card_spans, W, H)   # against the card, not the recording it hides
    blank_for = blank_under(run_dir, tl.segs, keys, W, H, st["captions"])   # build 2b (C3): soft but blank
    caps = place_captions(caps, clear_for, st["captions"], (W, H), blank_for, split=True)   # R557: two shorter cues
    off = [c for c in caps if c["pos"]["where"] != "bottom-centre"]           # where no spot is clear
    if off:                                               # build 2b (C3): each off-centre cue's reason, in the notes
        tl.notes.append(f"captions off bottom centre (C3, build 2b): {len(off)}, "
                        f"{sum(1 for c in off if not c.get('placement_reason'))} with no reason named")
    tl.warnings += [f"caption at {c['start']:.1f}s: {c['placement_warning']}" for c in caps if c.get("placement_warning")]
    masks = []                                            # privacy findings David chose to blur (R56, SPEC §10)
    rep_p, dec_p = run_dir / "privacy_report.json", run_dir / "privacy_decisions.json"
    if rep_p.exists():                                    # David's choice per finding, else the pattern's standing
        decisions = json.loads(dec_p.read_text(encoding="utf-8")) if dec_p.exists() else {}   # decision (R127)
        for f in json.loads(rep_p.read_text(encoding="utf-8"))["findings"]:
            if decisions.get(f["id"], f.get("decision")) == "blur" and "src_t0" in f:
                masks.append({"id": f["id"], "why": f["pattern"], "box": f["box"],
                              "t0": round(tl.to_edit_near(f["src_t0"]), 4), "t1": round(tl.to_edit_near(f["src_t1"]), 4)})
    masks = bridge_masks(masks)                           # R127: the account name, for the whole video
    loud = None
    if st.get("loudness") and narration:                  # R177: the mix at YouTube's loudness, one shared amount
        from pipeline.edit import loudness
        mapping, loud = loudness.prepare(run_dir, [n["src"] for n in narration], st["loudness"])
        for n in narration:
            n["src"] = mapping[n["src"]]
        tl.notes.append(f"loudness (R177): voice {loud['voice_lufs_before']:.1f} -> {loud['voice_lufs_after']:.1f} LUFS "
                        f"(true peak {loud['voice_true_peak_dbtp']:.1f} dBTP); effects +{loud['effects_gain_db']:.1f} dB")
    if pace.get("mute_double_breaths", True):             # R181: no double breaths, found in the audio the viewer hears
        mute_double_breaths(run_dir, narration, tl)       # (after the loudness pass, as the check reads it)
    if zoom_r565.b5c_on() and (Path(run_dir) / "raw.mp4").exists():   # P3 (R522) in the planner, loop build 5c: a
        try:                                              # rect mark moves up to 6 px to clear the text its strokes
            from pipeline.edit import checks_r52x as cr_, named_area as na_   # touch, read as the check reads it
            rl_ = [ly for ly in layers if ly.get("kind") == "rect" and "from" in ly and "to" in ly]
            if rl_:
                cache_ = na_.OcrCache(run_dir, na_.cache_dir(run_dir))
                srcs_ = {id(ly): na_.src_at(tl.segs, ly.get("draw1", ly["draw0"]) + cr_.STROKE_OCR_AT_S) for ly in rl_}
                got_ = cache_.words([v for v in srcs_.values() if v is not None])
                cr_.clear_strokes(rl_, ms, lambda ly: got_.get(cache_.key(srcs_[id(ly)]), [])
                                  if srcs_[id(ly)] is not None else [], notes=tl.notes)
                fit_frame_boxes(rl_, {}, tl)              # job K1: a frame_box cut to the edges P3 moved
        except Exception as e:                            # noqa: BLE001
            tl.notes.append(f"P3's planner shift not run (loop build 5c): {type(e).__name__}: {str(e)[-160:]}")
    plan_doc = {"run_id": run_dir.name if doc.get("excerpt") else header["run_id"],    # an excerpt's own folder
                "steps_file": Path(steps_path).name, "gap_treatment": cuts["gap_treatment"],
                "fps": fps, "width": track["width"], "height": track["height"], "video": "raw.mp4", "page_top": oy,
                "durationInFrames": int(round(tl.T * fps)), "duration_s": round(tl.T, 3),
                "segments": tl.segs, "narration": narration,
                "cursor": {"moves": moves, "clicks": clicks, "hidden": hidden, "style": st["cursor"]},
                "camera": keys, "marks": {"layers": layers, "style": {k: ms[k] for k in (
                    "color", "stroke_px", "head_px", "corner_px", "overview_stroke_px", "overview_head_px",
                    "overview_arrow_color", "highlight") if k in ms}},
                "captions": {"burn": st["captions"]["burn_in_proxy"], "cues": caps,
                             "style": {k: st["captions"][k] for k in ("font", "size_px", "box_color", "box_opacity",
                                       "line_height", "pad_x_px", "pad_y_px", "text_stroke_px", "corner_radius_px") if k in st["captions"]}},
                "privacy_masks": masks, "corrections": corrections, "loudness": loud,
                "overlays": overlays, "transitions": transitions,
                **({"repeats": repeat_spans} if repeat_spans else {}),   # R304: each repeat's rest, as planned
                "wholes": wholes, "about": abouts,
                **({"late_arrivals": late_arr} if late_arr else {}),   # loop build 5g: the precheck counts them
                **({"named_zoom": named_recs} if named_recs is not None else {}),   # R565 (loop build 5c): K7's split
                "click_targets": [{"step": c["step"], "box": [round(v, 1) for v in targets[c["step"]]],
                                   **({"until": target_until[c["step"]]} if c["step"] in target_until else {}),
                                   **({"drop_wiggle_s": wiggles[c["step"]]} if c["step"] in wiggles else {})}
                                  for c in clicks if c["step"] in targets],   # R123's line check
                "caption_keep_out": {"subjects": [list(x) for x in subjects], "cards": [list(x) for x in cards],
                                     "results": results,
                                     "changes": [[k[0], k[1], tc_, [round(v, 1) for v in b_], share]   # R477
                                                 for k, v_ in read_ahead.items() for tc_, b_, share in v_]},
                "warnings": tl.warnings, "notes": tl.notes,
                "settings": st}
    holds_dir = run_dir / "holds"                  # freezes are stills cut from the recording (exact frame, any renderer)
    holds_dir.mkdir(exist_ok=True)
    for seg in tl.segs:
        if seg["type"] == "hold":
            n = int(round(seg["src_t"] * fps))
            seg["still"] = f"holds/hold_{n:06d}.png"
            out = run_dir / seg["still"]
            if not out.exists():
                subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(run_dir / "raw.mp4"), "-vf",
                                rf"select=eq(n\,{n})", "-frames:v", "1", str(out)], check=True)
    cs = st.get("click_sound") or {}                      # R137: a quiet click at every click the edit rings
    if loud and cs:                                       # R177: raised with the voice, so it sits where it did
        cs = dict(cs, peak_dbfs=round(click_sound.settings(cs)["peak_dbfs"] + loud["effects_gain_db"], 2))
    if cs.get("enabled") and clicks:
        wav = click_sound.write(run_dir / "audio" / click_sound.name(cs), cs)
        length = click_sound.settings(cs)["length_s"]
        sounded, free = [], -1.0                          # one at a time: a click on another's tail gets no sound,
        for c in sorted(clicks, key=lambda c: c["t"]):    # the same in Premiere and the proxy
            if c["t"] >= free and c["t"] < tl.T:
                sounded.append({"step": c["step"], "t": c["t"]})
                free = c["t"] + length
        plan_doc["click_sound"] = {"src": f"audio/{wav.name}", "peak_dbfs": click_sound.settings(cs)["peak_dbfs"],
                                   "length_s": length, "clicks": len(sounded), "at": sounded}
        if len(sounded) < len(clicks):
            tl.notes.append(f"click sound: {len(clicks) - len(sounded)} click(s) on another's tail left silent (R137)")
    ps = st.get("powerup_sound") or {}                    # R555 (G40): a power-up on each growth of the editor's text
    if loud:                                              # R177: raised with the voice, as the click is
        ps = dict(ps, peak_dbfs=round(powerup_sound.settings(ps)["peak_dbfs"] + loud["effects_gain_db"], 2))
    ups = powerup_sound.growths(doc["steps"], b, tl.to_edit, tl.T)
    if ps.get("enabled", True) and ups:
        wav = powerup_sound.write(run_dir / "audio" / powerup_sound.name(ps), ps)
        plan_doc["powerup_sound"] = {"src": f"audio/{wav.name}", "peak_dbfs": powerup_sound.settings(ps)["peak_dbfs"],
                                     "length_s": powerup_sound.settings(ps)["length_s"], "at": ups}
        tl.notes.append(f"power-up sound: {len(ups)} growth(s) of the editor's text (R555)")
    if overlays or any(seg.get("card") for seg in tl.segs):  # cards and overlays use David's Arial Bold Italic
        (run_dir / "fonts").mkdir(exist_ok=True)
        shutil.copyfile(FONT, run_dir / "fonts" / "arialbi.ttf")
    if short_out:                                         # R630: a second pass, each short option's click held
        again = plan(run_dir, steps_path, gap, opt_extra=dict(short_out))   # later by what its mark lacked
        again["notes"].append("R630: planned twice; option click(s) held longer for marks drawn late: "
                              + ", ".join(f"{k} +{v:.2f}s" for k, v in sorted(short_out.items())))
        (run_dir / "edit_plan.json").write_text(json.dumps(again, indent=2), encoding="utf-8")   # (the note)
        return again
    if os.environ.get("AIDV_SURGICAL") == "1":            # speed (d), job FG (David's "surgical changes"): a fix round
        from pipeline.edit import surgical                # keeps the last round's plan outside the changed steps.
        plan_doc = surgical.at_plan_end(run_dir, steps_path, plan_doc)   # Off (the default) this is never reached,
        caps = plan_doc["captions"]["cues"]               # and the plan is written exactly as before
    (run_dir / "edit_plan.json").write_text(json.dumps(plan_doc, indent=2), encoding="utf-8")
    (run_dir / "captions.srt").write_text(srt(caps), encoding="utf-8")
    return plan_doc


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    g = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--gap=")), None)
    p = plan(args[0], args[1], g)
    print(json.dumps({k: p[k] for k in ("duration_s", "warnings", "notes")}, indent=2))
