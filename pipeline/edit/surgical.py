"""Surgical fix rounds (the loop's speed item (d); job FG, 2026-11-16; David's "surgical changes").

Behind a switch: AIDV_SURGICAL=1 in the environment. Off (the default) this module is never imported and
plan.plan() writes exactly what it always wrote.

The trouble it answers: a fix round changes one step (a mark, a caption's words, a line voiced again), the planner
plans the whole video again, and decisions far from the fix come out a little differently (a camera pass, a caption's
corner, a hold). Each difference is one more changed span to render, check and look at, in a part of the video
nobody asked to change.

On, plan.plan() still plans the whole video (that takes seconds). Before it writes edit_plan.json it hands the fresh
plan to at_plan_end(), which:

1. reads the LOCK: the plan of the last round built (the run's newest layers_rN/edit_plan.json, or the file named
   by AIDV_SURGICAL_LOCK), with the fingerprints of the inputs it was planned from (its own "surgical" record; a
   plan made before the switch gets them with `python -m pipeline.edit.surgical seed`);
2. finds the CHANGED STEPS by comparing fingerprints, never from a hand-made list (so a fix can't be locked out by
   forgetting to name it): each step's own dict in the steps file, its line in lines.json (text, clip, timing
   words), the overlay pieces on its line (overlays_review.json) and where the run's overlay rounds placed them
   (overlays_review_r*/cards.json: captions keep off them); a step added or removed counts. A change to
   anything exercise-wide (the steps file outside its steps, the voice file, overlays.json, the settings) is no fix
   to one step: the full plan is used. A fix made in the planner's CODE changes no input: name its steps in
   AIDV_SURGICAL_ALSO=<step id>,<step id> and they are planned fresh too. The fingerprints are taken when the
   plan starts and again when it ends: an input written meanwhile gives the full plan, with no fingerprints;
3. cuts a WINDOW round each changed step, from a seam before it to a seam after it. A seam is a cut both plans have
   (the same footage either side) that lies in silence (no line is speaking) and where both plans agree on
   everything that is up across it or starts at it (camera, pointer, marks, captions, keep-outs);
4. MERGES: outside the windows the locked plan's items, untouched; inside, the fresh plan's, moved to where the
   window sits in the locked plan. An unchanged step with an item on one side of a window's edge in the lock and
   the other in the fresh plan (it would come twice, or not at all) is planned fresh too: the windows are found
   again with it. What names no step and lies so (where the pointer is hidden, a keep-out) has no step to plan
   fresh: the full plan;
5. ABSORBS a change of length in the NEAREST pause of the window, so nothing after it moves: a window that came out
   shorter has a hold made that much longer in the pause the line that changed ends in (else the next pause, then
   those before): a hold already there, the hold the locked plan starts with after the window, or where the
   recording is still a new hold at a cut or in a split clip; never where a camera or pointer move, a mark's draw
   or fade or a click's ring is in progress or just ending, and only while the silence there stays under the
   ceiling. One that came out longer
   has that much taken from a silent hold inside it where nothing else happens, while the pause keeps the planner's
   shortest. Where neither fits, everything after the
   window moves by the change (pipeline.edit.spans follows such a shift: it changes nothing there). A fix to a
   PAUSE is never absorbed: where the fresh plan sets two lines of the window closer or further apart than the
   lock has them, that change of length is the fix, and what follows moves by it.

Anything it can't do safely (no seam in reach, an input it doesn't know, a track it can't move, audio gone from
disk, a new heard silence) is not guessed at: the fresh plan is written, whole, with a warning that says why. The
plan's "surgical" record says what was done: the lock, the changed steps, each window with its seams, the hold made
longer or shorter and the shift after it, and where the fresh plan differed outside the windows and the lock was
kept: the steps (locked_out_steps; a click's target is its step's) and what names no step, the camera, the picture,
the keep-outs (locked_out_other).
A warning in the plan names both: that is what a fix in the planner's code looks like.

What it saves is after the plan: pipeline.edit.spans finds only the true change, the span render (R366, R434)
renders only that, and its frame sheets show only that.

    python -m pipeline.edit.surgical seed <edit_plan.json> <steps.json as planned> [--exercise-dir=<dir>] [--run=<dir>]
                                                   # give a plan made before the switch its fingerprints: of the
                                                   # inputs as they are NOW, so only BEFORE the fix is made. Refused
                                                   # when an input was written after the plan (--inputs-unchanged:
                                                   # seed anyway); the run (its overlay rounds' card places) is the
                                                   # plan's folder, or the folder above a layers_rN
    python -m pipeline.edit.surgical show <edit_plan.json>     # a plan's record, in words
"""
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ENV, ENV_LOCK, ENV_ALSO = "AIDV_SURGICAL", "AIDV_SURGICAL_LOCK", "AIDV_SURGICAL_ALSO"
KEY = "surgical"                   # the plan's own record
EPS = 1e-6
TOL_S = 0.0025                     # two plans' times are "the same": each is rounded to 4 decimals, and sums of them
FRAME_S = 1 / 30 + 0.002           # ... and what is up across a seam, or a camera key beside it, may sit a frame
                                   # apart in the two plans: the planner snaps camera keys to frames and rounds
                                   # some times to 10 ms, so after a shift by a fraction of a frame they land a
                                   # little differently (pipeline.edit.spans gives the same frame of slack)
SAME_S = 0.001                     # a window this close to its old length has not changed length
TOL_PX = 0.6
MAX_SEAM_TRIES = 40                # seams tried each way from a change before the full plan is used
MAX_SEAM_REACH_S = 60.0            # ... and none further from the change than this
ABSORB_MARGIN_S = 0.5              # a hold is made longer only while the gap between the two lines stays this far
                                   # under max_silence_s (the heard silence is longer than the gap: the clips' edges)
MAKEUP_DB = 0.3                    # the windows' voice may be levelled this far from the lock's (R177's make-up
                                   # is measured on the whole voice, to 0.1 dB); further: the full plan
LOCKED_OUT_S = 0.02                # a step's items this close in both plans are no difference worth a warning
STATIC = ("run_id", "steps_file", "gap_treatment", "fps", "width", "height", "video", "page_top", "settings")
UNSUPPORTED = ("overlays", "transitions", "corrections", "repeats")   # rare tracks with times this merge doesn't move
OTHER = ("durationInFrames", "duration_s", "loudness", "warnings", "notes", "privacy_masks", "click_targets", KEY)
INF = float("inf")
LEVELLED = re.compile(r"\.ld[0-9a-f]{8}(?=\.wav$)")
# C12 (R625): a cue's refused pin or corner and its placement warning name when what it would cover applies, in edit
# time (plan.covers_text: "at 104.2 s", "from 98.0 to 101.5 s"; pin_refused's covers[].t). A shift is no difference
# (review A of X05, C12-1: a re-voiced line moved every later refused-pin cue into locked_out)
CAPTION_TIMED = ("placement_warning", "pin_refused", "corner_refused")
TIMED_WORDS = re.compile(r"(?<=\bat )\d+(?:\.\d+)?(?= s\b)|(?<=\bfrom )\d+(?:\.\d+)?(?= to )"
                         r"|(?<= to )\d+(?:\.\d+)?(?= s\b)")
EXERCISES = Path(__file__).resolve().parents[2] / "exercises"      # pipeline.config.EXERCISES
DUP_S = 0.01                       # (the merge's own check that nothing at a seam is taken from both plans)


class Fallback(Exception):
    """The merge can't be done safely: the fresh plan is used, whole, and the plan says why."""


# --- fingerprints: what a plan was planned from -----------------------------------------------------------------

def _sha(o):
    return hashlib.sha1(json.dumps(o, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                        ).hexdigest()[:16]


def _less(o, drop=("status",)):
    """A dict without the keys that change with no effect on the plan (a line's status: draft, approved)."""
    return {k: v for k, v in o.items() if k not in drop} if isinstance(o, dict) else o


def card_places(run_dir):
    """{piece id: its box} from the run's overlay rounds, as plan.review_keep_out reads them: each
    overlays_review_r*/cards.json, oldest first, a later file's place for a piece standing."""
    known = {}
    for cp in sorted(Path(run_dir).glob("overlays_review_r*/cards.json"), key=lambda p_: p_.stat().st_mtime):
        try:
            cards = json.loads(cp.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for c in cards if isinstance(cards, list) else []:
            ly = (c.get("layer") or c) if isinstance(c, dict) else {}
            if ly.get("box") and ly.get("id") is not None:
                known[str(ly["id"])] = ly["box"]
    return known


def fingerprints(steps_path, ex_dir=None, run_dir=None):
    """{"global": {part: hash}, "steps": {step id: hash}, "order": [step ids]} for a steps file as it is on disk
    with what the planner reads beside it: lines.json, overlays.json, overlays_review.json and whether there is an
    avatar from the exercise's folder (ex_dir; the planner's is exercises/<the steps file's "exercise">), the voice
    file from the steps file's own folder, and (run_dir) where the run's overlay rounds placed each piece. A step's
    hash covers its own dict, its line's entry in lines.json, the overlay round's pieces and caption overrides on
    its line and those pieces' places."""
    steps_path = Path(steps_path)
    doc = json.loads(steps_path.read_text(encoding="utf-8"))
    if ex_dir is None:
        ex_dir = EXERCISES / str(doc.get("exercise"))
        ex_dir = ex_dir if ex_dir.is_dir() else steps_path.parent
    ex_dir = Path(ex_dir)

    def read(path):
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    lines = read(ex_dir / "lines.json") or {}
    review = read(ex_dir / "overlays_review.json")
    review = review if isinstance(review, dict) else {}
    pieces = [p for k in ("overlays", "captions") for p in (review.get(k) or []) if isinstance(p, dict)]
    places = card_places(run_dir) if run_dir is not None else {}
    steps, placed = {}, set()
    for st in doc["steps"]:
        nar = st.get("narration") if isinstance(st.get("narration"), dict) else {}
        lid = nar.get("line_id")
        mine = [p for p in pieces if lid and p.get("line") == lid]
        at = {str(p["id"]): places[str(p["id"])] for p in mine if p.get("id") is not None and str(p["id"]) in places}
        placed |= set(at)
        steps[st["id"]] = _sha({"step": {**_less(st), **({"narration": _less(nar)} if nar else {})},
                                "line": _less(lines.get(lid)) if lid else None, "pieces": mine,
                                **({"places": at} if at else {})})
    used = {(st.get("narration") or {}).get("line_id") for st in doc["steps"]
            if isinstance(st.get("narration"), dict)}
    glob = {"the steps file outside its steps": _sha({k: v for k, v in doc.items() if k != "steps"}),
            "the voice file": _sha(read(steps_path.parent / (doc.get("voice_file") or "voice.json"))),
            "overlays.json": _sha(read(ex_dir / "overlays.json")),
            "overlays_review.json outside its pieces": _sha({k: v for k, v in review.items()
                                                             if k not in ("overlays", "captions")}),
            "overlay pieces on no step's line": _sha([p for p in pieces if p.get("line") not in used]),
            "whether there is an avatar (pip_*.json)": _sha(any(ex_dir.glob("pip_*.json"))),
            "the overlay rounds' places for pieces on no step's line": _sha({k: v for k, v in sorted(places.items())
                                                                              if k not in placed})}
    return {"global": glob, "steps": steps, "order": [st["id"] for st in doc["steps"]]}


def input_files(steps_path, ex_dir=None, run_dir=None):
    """The files fingerprints() reads, those that exist."""
    steps_path = Path(steps_path)
    doc = json.loads(steps_path.read_text(encoding="utf-8"))
    if ex_dir is None:
        ex_dir = EXERCISES / str(doc.get("exercise"))
        ex_dir = ex_dir if ex_dir.is_dir() else steps_path.parent
    ex_dir = Path(ex_dir)
    files = [steps_path, steps_path.parent / (doc.get("voice_file") or "voice.json"), ex_dir / "lines.json",
             ex_dir / "overlays.json", ex_dir / "overlays_review.json", *sorted(ex_dir.glob("pip_*.json"))]
    if run_dir is not None:
        files += sorted(Path(run_dir).glob("overlays_review_r*/cards.json"))
    return [f for f in files if f.is_file()]


def changed_steps(old, new, also=()):
    """The step ids whose inputs differ between two fingerprints, in the new order, then the removed ones, then
    `also` (steps named by hand: a fix in the planner's code). Raises Fallback when something exercise-wide changed."""
    diff = sorted(k for k in set(old["global"]) | set(new["global"]) if old["global"].get(k) != new["global"].get(k))
    if diff:
        raise Fallback("an exercise-wide input changed (" + ", ".join(diff) + "): not a fix to one step")
    if [s for s in old["order"] if s in new["steps"]] != [s for s in new["order"] if s in old["steps"]]:
        raise Fallback("the steps are in another order: not a fix to one step")
    out = [s for s in new["order"] if old["steps"].get(s) != new["steps"][s]]
    out += [s for s in old["order"] if s not in new["steps"]]
    unknown = [s for s in also if s not in new["steps"] and s not in old["steps"]]
    if unknown:
        raise Fallback(f"{ENV_ALSO} names no step of this exercise: {', '.join(unknown)}")
    return out + [s for s in also if s not in out]


# --- a plan's tracks: where the items are, and which of their fields are times on the edited timeline -----------

def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class Track:
    """One list of timed items in a plan. times: the fields that are times on the edited timeline (the first is the
    item's anchor: where it starts, which decides the plan it is taken from); nested: (list field, time field) for
    times inside an item's own list; step: the field naming the item's step, where it has one."""

    def __init__(self, name, path, times, nested=(), step=None):
        self.name, self.path, self.times, self.nested, self.step = name, path, times, nested, step

    def items(self, plan):
        o = plan
        for k in self.path:
            o = o.get(k) if isinstance(o, dict) else None
            if o is None:
                return []
        return o

    def put(self, plan, items):
        o = plan
        for k in self.path[:-1]:
            o = o.setdefault(k, {})
        o[self.path[-1]] = items

    def fields(self, item):
        """[(holder, key)] for each time the item carries (None and absent ones left out)."""
        out = []
        for f in self.times:
            if (f in item if isinstance(item, dict) else f < len(item)) and _num(item[f]):
                out.append((item, f))
        for lst, f in self.nested:
            for sub in item.get(lst) or []:
                if _num(sub.get(f)):
                    out.append((sub, f))
        return out

    def anchor(self, item):
        return item[self.times[0]]

    def span(self, item):
        v = [box[f] for box, f in self.fields(item)]
        if self.name == "segments":
            v.append(item["t"] + item["dur"])
        if self.name == "narration":
            v.append(item["start"] + item["length"])
        return min(v), max(v)

    def moved(self, item, fn):
        """A copy with every time through fn(t); a time fn leaves alone keeps its exact value."""
        out = copy.deepcopy(item)
        for box, f in self.fields(out):
            t = fn(box[f])
            if t != box[f]:
                box[f] = round(t, 4)
        return out

    def bare(self, item):
        """The item without its times (what it is, wherever it sits)."""
        out = copy.deepcopy(item)
        for box, f in self.fields(out):
            box[f] = 0
        if self.name == "narration" and isinstance(out.get("src"), str):
            out["src"] = LEVELLED.sub("", out["src"])     # (R177's level is in the clip's name: not what the line is)
        if self.name == "captions":                       # C12's reasons: their edit times out (CAPTION_TIMED)
            for k in CAPTION_TIMED:
                if isinstance(out.get(k), str):
                    out[k] = TIMED_WORDS.sub("t", out[k])
                elif isinstance(out.get(k), dict):
                    for c in out[k].get("covers") or []:
                        if isinstance(c, dict) and "t" in c:
                            c["t"] = None
        return out


TRACKS = [
    Track("segments", ("segments",), ("t",)),
    Track("narration", ("narration",), ("start", "cue_at", "name_at"), nested=(("parts", "at"),), step="step"),
    Track("moves", ("cursor", "moves"), ("t0", "t1"), step="step"),
    Track("clicks", ("cursor", "clicks"), ("t", "until"), step="step"),
    Track("hidden", ("cursor", "hidden"), (0, 1)),
    Track("camera", ("camera",), ("t",)),
    Track("marks", ("marks", "layers"), ("draw0", "draw1", "fade0", "fade1", "need"), step="step"),
    Track("captions", ("captions", "cues"), ("start", "end")),
    Track("wholes", ("wholes",), ("t0", "t1", "shown", "r565_t1", "r565_whole_t1"), step="step"),
    Track("about", ("about",), ("t0", "t1")),
    Track("named_zoom", ("named_zoom",), ("t", "beat_t"), step="step"),
    Track("late_arrivals", ("late_arrivals",), ("t0", "t1", "planned")),
    Track("keep_subjects", ("caption_keep_out", "subjects"), (0, 1)),
    Track("keep_cards", ("caption_keep_out", "cards"), (0, 1)),
    Track("keep_results", ("caption_keep_out", "results"), ("t0", "t1"), step="step"),
    Track("keep_changes", ("caption_keep_out", "changes"), (0, 1, 2)),
    Track("click_sound", ("click_sound", "at"), ("t",), step="step"),
    Track("powerup_sound", ("powerup_sound", "at"), ("t",), step="step"),
]
BY_NAME = {t.name: t for t in TRACKS}
TOP = {t.path[0] for t in TRACKS}
OWN_CHECK = ("camera",)                                 # checked its own way at a seam


# --- seams ----------------------------------------------------------------------------------------------------------

def _src_out(s):
    return s.get("src_t") if s["type"] == "hold" else s.get("src_out")


def _src_in(s):
    return s.get("src_t") if s["type"] == "hold" else s.get("src_in")


def seams(plan):
    """{key: time} of the moments a merge might cut at, keyed so the same moment is found in two plans: each cut
    between two segments (by the footage either side), each line's start and its end (by its id), and the video's
    two ends ("start", "end"). A key that comes twice in a plan is left out."""
    segs, out, twice = plan["segments"], {}, set()

    def add(k, t):
        if k in out:
            twice.add(k)
        out[k] = t
    for a, b in zip(segs, segs[1:]):
        if _num(_src_out(a)) and _num(_src_in(b)):
            add(("cut", a["type"], round(_src_out(a), 3), b["type"], round(_src_in(b), 3)), b["t"])
    for n in plan.get("narration") or []:
        add(("line", n["line_id"], "start"), n["start"])
        add(("line", n["line_id"], "end"), n["start"] + n["length"])
    for k in twice:
        out.pop(k)
    out["start"] = 0.0
    out["end"] = segs[-1]["t"] + segs[-1]["dur"]
    return out


def _same_item(tr, a, ta, b, tb, tol=TOL_S):
    """Two items of a track are the same thing seen from two plans: every time the same distance from its seam
    (within tol), and everything else equal."""
    fa, fb = tr.fields(a), tr.fields(b)
    if len(fa) != len(fb) or any(f != g for (_, f), (_, g) in zip(fa, fb)):
        return False
    if any(abs((x[f] - ta) - (y[g] - tb)) > tol for (x, f), (y, g) in zip(fa, fb)):
        return False
    return tr.bare(a) == tr.bare(b)


def _same_view(a, b):
    """Two camera keys show the same view (everything but their time)."""
    if (a is None) != (b is None):
        return False
    if a is None:
        return True
    if set(a) != set(b):
        return False
    for k in a:
        if k == "t":
            continue
        if _num(a[k]) and _num(b[k]):
            if abs(a[k] - b[k]) > (1e-3 if k == "s" else TOL_PX):
                return False
        elif a[k] != b[k]:
            return False
    return True


def _keys_round(plan, t):
    keys = plan.get("camera") or []
    before = [k for k in keys if k["t"] < t - EPS]
    after = [k for k in keys if k["t"] >= t - EPS]
    return (before[-1] if before else None), (after[0] if after else None)


def _camera_ok(old, t_o, new, t_n):
    """Both plans' camera is the same curve across the seam: the key before it and the key at or after it show the
    same views in both; and where the camera is moving between them, they sit the same distance from the seam
    (where it holds one view across the seam, or has no key on one side, it is still: the keys may sit anywhere)."""
    (b_o, a_o), (b_n, a_n) = _keys_round(old, t_o), _keys_round(new, t_n)
    if not _same_view(b_o, b_n) or not _same_view(a_o, a_n):
        return False
    if b_o is None or a_o is None or _same_view(b_o, a_o):
        return True
    return all(abs((x["t"] - t_o) - (y["t"] - t_n)) <= FRAME_S for x, y in ((b_o, b_n), (a_o, a_n)))


def _camera_still(plan, a, b):
    """The camera holds one view from a to b (the keys round them and between them all show the same)."""
    keys = plan.get("camera") or []
    ks = [k for k in keys if k["t"] <= a + EPS][-1:] + [k for k in keys if a + EPS < k["t"] < b - EPS] \
        + [k for k in keys if k["t"] >= b - EPS][:1]
    return all(_same_view(x, y) for x, y in zip(ks, ks[1:]))


def _pointer_at(plan, t):
    moves = BY_NAME["moves"].items(plan)
    done = [m for m in moves if m["t1"] <= t + EPS]
    if done:
        return done[-1]["to"]
    return moves[0]["from"] if moves else None


def _pointer_moving(plan, a, b):
    return any(m["t0"] < b - EPS and m["t1"] > a + EPS for m in BY_NAME["moves"].items(plan))


def _speaking(plan, a, b):
    """A line is speaking somewhere in (a, b); a == b: across that moment."""
    return any(n["start"] < b - EPS and n["start"] + n["length"] > a + EPS for n in plan.get("narration") or [])


def _round(narration, t):
    """(from the end of the last line over by t, to the start of the first line from t on); None where there is none."""
    ends = [n["start"] + n["length"] for n in narration if n["start"] + n["length"] <= t + TOL_S]
    starts = [n["start"] for n in narration if n["start"] >= t - TOL_S]
    return (t - max(ends) if ends else None), (min(starts) - t if starts else None)


def seam_problem(old, t_o, new, t_n, lock=None):
    """None when (t_o in the locked plan, t_n in the fresh one) is a seam the merge may cut at; else why not.

    A seam lies in silence in both plans; both plans' camera is the same curve across it and the pointer rests in
    the same place; everything that is up across it (a segment of the picture, a mark, a caption, a keep-out, a
    pointer move) is the same thing in both, the same distance from it; and the part of its pause that the locked
    plan gives is the fresh plan's too, so the pause comes out as the fresh plan has it and a pause the fix changed
    is never left to the lock. lock: "before" (the seam starts a window: the locked plan runs up to it), "after"
    (it ends one: the locked plan runs on from it), None (both parts must be the same)."""
    for plan, t, who in ((old, t_o, "the locked plan"), (new, t_n, "the fresh plan")):
        for n in plan.get("narration") or []:
            if n["start"] + EPS < t < n["start"] + n["length"] - EPS:
                return f"{n['line_id']} is speaking there in {who}"
    if not _camera_ok(old, t_o, new, t_n):
        return "the camera differs across it"
    a, b = _pointer_at(old, t_o), _pointer_at(new, t_n)
    if (a is None) != (b is None) or (a and (abs(a["x"] - b["x"]) > TOL_PX or abs(a["y"] - b["y"]) > TOL_PX)):
        return "the pointer rests in another place"
    for tr in TRACKS:
        if tr.name in OWN_CHECK:
            continue

        def across(plan, t):
            xs = [x for x in tr.items(plan) if tr.span(x)[0] < t - TOL_S and tr.span(x)[1] > t + TOL_S]
            return sorted(xs, key=lambda x: (round(tr.anchor(x) - t, 1), json.dumps(tr.bare(x), sort_keys=True),
                                             tr.anchor(x) - t))
        xs, ys = across(old, t_o), across(new, t_n)
        tol = TOL_S if tr.name == "segments" else FRAME_S      # (the picture must join exactly)
        if len(xs) != len(ys) or not all(_same_item(tr, x, t_o, y, t_n, tol) for x, y in zip(xs, ys)):
            return f"what is up across it differs ({tr.name})"
    (a_o, b_o), (a_n, b_n) = _round(old.get("narration") or [], t_o), _round(new.get("narration") or [], t_n)
    for side, x, y in (("before", a_o, a_n), ("after", b_o, b_n)):
        if lock in (None, side) and ((x is None) != (y is None) or (x is not None and abs(x - y) > FRAME_S)):
            return f"the pause {side} it is not the fresh plan's (the lock's would stand where the fix changed it)"
    return None


def to_edit_near(segs, src_t):
    """plan.Timeline.to_edit_near on a plan's segments: source time to edited time; cut footage maps to the cut."""
    for s in segs:
        if s["type"] == "clip" and s["src_in"] <= src_t < s["src_out"]:
            return s["t"] + (src_t - s["src_in"]) / s["speed"]
    later = [s for s in segs if s["type"] == "clip" and s["src_in"] >= src_t]
    return min(later, key=lambda s: s["src_in"])["t"] if later else segs[-1]["t"] + segs[-1]["dur"]


def step_extents(plan, steps, beats=None):
    """(lo, hi) on the plan's timeline of everything that belongs to these steps: their lines, moves, clicks, marks,
    wholes and results, and (beats: {step: {"start", "act", "result", "end", ...}} in source time) their footage.
    None when the plan has nothing of them."""
    steps, v = set(steps), []
    for tr in TRACKS:
        if tr.step:
            for x in tr.items(plan):
                if x.get(tr.step) in steps:
                    v += tr.span(x)
    for sid in steps:
        for k in ("start", "act", "result", "end"):
            t = ((beats or {}).get(sid) or {}).get(k)
            if _num(t):
                v.append(to_edit_near(plan["segments"], t))
    return (min(v), max(v)) if v else None


def find_window(old, new, lo_o, hi_o, lo_n, hi_n):
    """The seams round a change: (key before, key after), the nearest seam both plans have, at or before it and at
    or after it in both, that the merge may cut at. Raises Fallback when there is none in reach."""
    bo, bn = seams(old), seams(new)
    common = [k for k in bo if k in bn]
    tried = []

    def pick(cands, what):
        for k in cands[:MAX_SEAM_TRIES]:
            why = None if k in ("start", "end") else seam_problem(old, bo[k], new, bn[k], lock=what)
            if why is None:
                return k
            tried.append(f"{what} it at {bo[k]:.2f} s: {why}")
        raise Fallback(f"no seam {what} the change at {lo_o:.2f} to {hi_o:.2f} s"
                       + (" (" + "; ".join(tried[-3:]) + ")" if tried else ""))

    before = sorted((k for k in common if bo[k] <= lo_o + EPS and bn[k] <= lo_n + EPS
                     and (k == "start" or lo_o - bo[k] <= MAX_SEAM_REACH_S)), key=lambda k: -bo[k])
    after = sorted((k for k in common if k == "end" or (bo[k] >= hi_o - EPS and bn[k] >= hi_n - EPS
                                                        and bo[k] - hi_o <= MAX_SEAM_REACH_S)), key=lambda k: bo[k])
    return pick(before, "before"), pick(after, "after")


# --- the merge --------------------------------------------------------------------------------------------------

def _gap_at(narration, t):
    """The gap between lines round time t: from the end of the last line that has ended by t to the start of the
    first that starts at or after it. None at the video's ends."""
    ends = [n["start"] + n["length"] for n in narration if n["start"] + n["length"] <= t + TOL_S]
    starts = [n["start"] for n in narration if n["start"] >= t - TOL_S]
    return (min(starts) - max(ends)) if ends and starts else None


def step_order(old_order, new_order):
    """One order of both plans' steps: the new one, each removed step after the step it followed."""
    out = list(new_order)
    for i, s in enumerate(old_order):
        if s not in out:
            before = [x for x in old_order[:i] if x in out]
            out.insert(out.index(before[-1]) + 1 if before else 0, s)
    return out


def _windows(old, new, changed, beats, order=None):
    """A window round each changed step, joined where they meet: [{steps, k0, k1, o0, o1, n0, n1}] in time order.
    A step one plan has nothing of (a line added or removed, with no footage of its own) is placed there between
    the steps before and after it in `order` that both plans have."""
    bo, bn = seams(old), seams(new)

    def both(sid):
        return step_extents(old, [sid], beats), step_extents(new, [sid], beats)
    wins = []
    for sid in changed:
        eo, en = both(sid)
        if eo is None or en is None:
            if not order or sid not in order:
                raise Fallback(f"the changed step {sid} can't be placed in " + ("either plan" if eo is en else
                               "the locked plan" if eo is None else "the fresh plan")
                               + " (nothing of it there, and its footage times aren't known)")
            i = order.index(sid)
            prev = next((e for e in map(both, reversed(order[:i])) if None not in e), None)
            nxt = next((e for e in map(both, order[i + 1:]) if None not in e), None)
            around = [((prev[j][0] if prev else 0.0), (nxt[j][1] if nxt else (bo, bn)[j]["end"])) for j in (0, 1)]
            eo, en = [(min(a[0], e[0]), max(a[1], e[1])) if e else a for a, e in zip(around, (eo, en))]
        # (the seam after it: more than TOL_S after the step's last item. One with no length at the step's very end,
        # a click sound where its line ends, would lie outside a window that ends there: _in.)
        last = [max((tr.anchor(x) for tr in TRACKS if tr.step for x in tr.items(p) if x.get(tr.step) == sid),
                    default=-INF) + TOL_S + 2 * EPS for p in (old, new)]
        k0, k1 = find_window(old, new, eo[0], max(eo[1], last[0]), en[0], max(en[1], last[1]))
        wins.append({"steps": [sid], "k0": k0, "k1": k1})
    wins.sort(key=lambda w: bo[w["k0"]])
    joined = []
    for w in wins:
        if joined and bo[w["k0"]] < bo[joined[-1]["k1"]] - EPS:
            last = joined[-1]
            last["steps"] += [s for s in w["steps"] if s not in last["steps"]]
            if bo[w["k1"]] > bo[last["k1"]]:
                last["k1"] = w["k1"]
        else:
            joined.append(w)
    for w in joined:
        w["o0"], w["o1"], w["n0"], w["n1"] = bo[w["k0"]], bo[w["k1"]], bn[w["k0"]], bn[w["k1"]]
        if w["n1"] < w["n0"] - EPS or w["o1"] < w["o0"] - EPS:
            raise Fallback("a window's seams are out of order in one plan")
        w["delta"] = (w["n1"] - w["n0"]) - (w["o1"] - w["o0"])
        w["lo_o"], w["hi_o"] = (-INF if w["k0"] == "start" else w["o0"]), (INF if w["k1"] == "end" else w["o1"])
        w["lo_n"], w["hi_n"] = (-INF if w["k0"] == "start" else w["n0"]), (INF if w["k1"] == "end" else w["n1"])
    for a, b in zip(joined, joined[1:]):
        if b["n0"] < a["n1"] - EPS:
            raise Fallback("two windows overlap in the fresh plan and not in the locked one")
    return joined


def _in(wins, t, lo, hi):
    """Time t is inside a window (lo, hi: "lo_o", "hi_o" on the locked plan's clock, "lo_n", "hi_n" on the fresh
    one's): what is anchored there comes from the fresh plan."""
    return any(w[lo] - TOL_S <= t < w[hi] - TOL_S for w in wins)


def _stepped(plan):
    """(track, step, anchor time) of everything in the plan that belongs to a step: the items that name one, and each
    caption under the step whose line is being said (or was last said) when it starts."""
    for tr in TRACKS:
        if tr.step:
            for x in tr.items(plan):
                yield tr.name, x.get(tr.step), tr.anchor(x)
    nar = sorted(plan.get("narration") or [], key=lambda n: n["start"])
    for c in BY_NAME["captions"].items(plan):
        said = [n for n in nar if n["start"] <= c["start"] + TOL_S]
        if said:
            yield "captions", said[-1].get("step"), c["start"]


def _strays(old, new, wins, steps):
    """The steps outside `steps` whose items inside the windows are not the same ones in the two plans, on some
    track: the fresh plan put an item of theirs on the other side of a seam (a mark drawn later, a click sooner).
    Kept from the lock where the lock has it and taken from the fresh plan where that has it, it would come twice;
    the other way round, not at all. "The same ones": the step's items of a track counted off in time order, the
    same numbers inside the windows in both plans (two items changing places across a seam are as many inside, and
    not the same); where the plans give the step different numbers of items on the track, as many inside. In the
    fresh plan's order of time, then the lock's."""
    inside, total, order = {}, {}, []
    for which, plan, lo, hi in ((1, new, "lo_n", "hi_n"), (0, old, "lo_o", "hi_o")):
        for name, sid, t in sorted(_stepped(plan), key=lambda e: e[2]):
            if sid is None or sid in steps:
                continue
            k = (name, sid)
            n = total.setdefault(k, [0, 0])
            if _in(wins, t, lo, hi):
                inside.setdefault(k, ([], []))[which].append(n[which])
                if sid not in order:
                    order.append(sid)
            n[which] += 1
    odd = {sid for (name, sid), (a, b) in inside.items()
           if (a != b if total[name, sid][0] == total[name, sid][1] else len(a) != len(b))}
    return [sid for sid in order if sid in odd]


def _outside(tr, plan, wins, lo, hi):
    """How many of a track's items lie outside the windows, by place: before the first window, between each two,
    after the last."""
    n = [0] * (len(wins) + 1)
    for x in tr.items(plan):
        t = tr.anchor(x)
        if not _in(wins, t, lo, hi):
            n[sum(1 for w in wins if t >= w[hi] - TOL_S)] += 1
    return n


def _bags(tr, plan, wins, lo, hi):
    """(what the track's items outside the windows are, what those inside them are): each item without its times,
    counted."""
    bags = Counter(), Counter()
    for x in tr.items(plan):
        bags[_in(wins, tr.anchor(x), lo, hi)][json.dumps(tr.bare(x), sort_keys=True)] += 1
    return bags


def _quiet_stretch(new, a, b):
    """Time may be taken out of (a, b): nothing is said in it, the pointer is at rest, the camera holds, and no item
    of any track starts, ends or turns inside it."""
    if _speaking(new, a, b) or _pointer_moving(new, a, b) or not _camera_still(new, a, b):
        return False
    return not any(a + EPS < box[f] < b - EPS for tr in TRACKS for x in tr.items(new) for box, f in tr.fields(x))


def _turning(plan, p):
    """Something is mid-change across moment p: the camera is moving, the pointer is, a mark is being drawn or is
    fading, a click's ring is up. A hold made longer at p moves everything from p on later and leaves what is before
    it, so the change would run that much slower (a move the planner never makes); one that ENDS exactly at p too
    (its end is moved, its start is not). One that starts exactly at p just starts later."""
    keys = plan.get("camera") or []
    if any(a["t"] < p - EPS <= b["t"] and not _same_view(a, b) for a, b in zip(keys, keys[1:])):
        return True
    if any(m["t0"] < p - EPS <= m["t1"] for m in BY_NAME["moves"].items(plan)):
        return True
    for m in BY_NAME["marks"].items(plan):
        for a, b in (("draw0", "draw1"), ("fade0", "fade1")):
            if _num(m.get(a)) and _num(m.get(b)) and m[a] < p - EPS <= m[b]:
                return True
    return any(_num(c.get("until")) and c["t"] < p - EPS <= c["until"] for c in BY_NAME["clicks"].items(plan))


def _pauses(narration, a, b):
    """{(line before, line after): the gap between them} for the lines of [a, b) with the line before them and the
    line after them."""
    nar = sorted(narration, key=lambda n: n["start"])
    inside = [i for i, n in enumerate(nar) if a - TOL_S <= n["start"] < b - TOL_S]
    if inside:
        seq = nar[max(inside[0] - 1, 0):inside[-1] + 2]
    else:
        seq = [n for n in nar if n["start"] < a - TOL_S][-1:] + [n for n in nar if n["start"] >= b - TOL_S][:1]
    return {(x["line_id"], y["line_id"]): y["start"] - (x["start"] + x["length"]) for x, y in zip(seq, seq[1:])}


def pause_changed(old, new, w):
    """The two lines whose pause the fresh plan changed in window w (more than a frame apart from the lock's, the
    same two lines following each other in both), or None. Such a change of length is the fix itself."""
    po, pn = _pauses(old.get("narration") or [], w["o0"], w["o1"]), _pauses(new.get("narration") or [], w["n0"], w["n1"])
    return next((k for k in pn if k in po and abs(pn[k] - po[k]) > FRAME_S), None)


def _focus(old, new, w):
    """Where window w's change of length comes from: the end (in the fresh plan) of its last line that is not the
    lock's, voiced again to another length or new. None when every line in it is the lock's."""
    was = {n["line_id"]: n["length"] for n in old.get("narration") or []}
    ends = [n["start"] + n["length"] for n in new.get("narration") or []
            if w["n0"] - TOL_S <= n["start"] < w["n1"] - TOL_S
            and abs(was.get(n["line_id"], -INF) - n["length"]) > SAME_S]
    return max(ends) if ends else None


def _decide(old, new, wins, absorb, still):
    """Each window's way with its change of length: w["mode"] and what it needs (see the module's point 5).

    Shorter (a hold of that length is needed): the moments of the window where a hold may go are its end, each
    line's end and start in it, each cut in it and each camera key in it (where a move starts, the hold before it
    can be longer), where they are quiet (nothing said, the pointer at rest, no camera move, mark draw or fade or
    click ring in progress: _turning). There:
    a hold already there is made longer; at a cut, the hold the locked plan starts with after the window starts
    sooner, or a new hold freezes the next clip's first frame; inside a clip at normal speed the clip is split and
    the frame held, as the planner splits one; the last two only where the recording is still. The NEAREST pause
    takes it: the pause the line that changed ends in (_focus; no line changed: the window's end), then the pauses
    after it, then those before; in one pause a hold already there before a new one, a new one at a cut before a
    split clip, then the moment nearest the line's end.
    Longer: taken from a silent hold of the window where nothing else happens, the nearest in the same order. Else
    what follows moves.

    Only a change of length that comes from what is said or shown is absorbed. Where the fresh plan changed a pause
    of the window itself (pause_changed), the new pause is the fix: a hold made longer there would undo it, one made
    longer beside it would change a pause nobody asked about. What follows moves by the change."""
    for w in wins:
        d = w["delta"]
        w.update(mode="same", adj=0.0, adj_at=None, seg=None, src_t=None, how="the same length")
        if abs(d) <= SAME_S:
            w["delta"] = 0.0
            continue
        if w["k1"] == "end":
            w.update(mode="shift", how="it runs to the video's end, which comes that much "
                                       + ("later" if d > 0 else "sooner"))
            continue
        w.update(mode="shift", how=("longer" if d > 0 else "shorter") + ": what follows moves by the change")
        if not absorb:
            continue
        paced = pause_changed(old, new, w)
        if paced:
            w["how"] += f" (the pause between {paced[0]} and {paced[1]} was changed: that is the fix, not absorbed)"
            continue
        segs = [s for s in new["segments"] if s["t"] >= w["n0"] - TOL_S and s["t"] < w["n1"] - TOL_S]   # the window's
        said = sorted(n["start"] for n in new.get("narration") or [])
        focus = _focus(old, new, w)
        focus = w["n1"] if focus is None else focus

        def pause_no(t):                                  # which pause between two lines t is in
            return sum(1 for u in said if u < t - TOL_S)

        def nearest(t, kind=0):                           # (see above; kind: 0 a hold already there, 1 a new hold
            return (t < focus - TOL_S, abs(pause_no(t) - pause_no(focus)), kind, abs(t - focus))   # at a cut, 2 a split)
        if d < 0:                                         # shorter: a hold made longer, or a new one
            pts = {w["n1"]} | {s["t"] for s in segs if s["t"] > w["n0"] + TOL_S}
            for n in new.get("narration") or []:
                pts |= {t for t in (n["start"], n["start"] + n["length"]) if w["n0"] + TOL_S < t <= w["n1"] + EPS}
            pts |= {k["t"] for k in new.get("camera") or [] if w["n0"] + TOL_S < k["t"] <= w["n1"] + EPS}
            found = []
            for p in sorted(pts):
                if _speaking(new, p, p) or _pointer_moving(new, p, p) or _turning(new, p):
                    continue
                at_end = abs(p - w["n1"]) <= TOL_S
                inside = next((s for s in segs if s["t"] < p - TOL_S and s["t"] + s["dur"] > p + TOL_S), None)
                ending = next((s for s in segs if abs(s["t"] + s["dur"] - p) <= TOL_S), None)
                starting = (next((s for s in old["segments"] if s["t"] >= w["o1"] - TOL_S), None) if at_end else
                            next((s for s in segs if abs(s["t"] - p) <= TOL_S), None))
                hold = next((s for s in (inside, ending) if s is not None and s["type"] == "hold"), None)
                if hold is not None:
                    found.append((nearest(p), dict(
                        mode="lengthen", adj=-d, adj_at=p, seg=hold,
                        how="shorter: a hold in it is that much longer, nothing after it moves")))
                elif inside is not None:
                    src_t = inside["src_in"] + (p - inside["t"]) * inside["speed"]
                    if inside["speed"] == 1.0 and still is not None and still(src_t):
                        found.append((nearest(p, 2), dict(
                            mode="split", adj=-d, adj_at=p, seg=inside, src_t=round(src_t, 4),
                            how="shorter: a hold where the recording is still, nothing after it moves")))
                elif starting is not None and at_end and starting["type"] == "hold":
                    found.append((nearest(p), dict(
                        mode="extend_old", adj=-d, adj_at=p, seg=starting,
                        how="shorter: the hold after it starts that much sooner, nothing after it moves")))
                elif starting is not None and starting["type"] == "clip" and still is not None \
                        and still(starting["src_in"]):
                    found.append((nearest(p, 1), dict(
                        mode="insert", adj=-d, adj_at=p, seg=starting, src_t=starting["src_in"],
                        how="shorter: a hold at a cut where the recording is still, nothing after it moves")))
            if found:
                w.update(min(found, key=lambda e: e[0])[1])
        else:                                             # longer: taken from a silent hold where nothing happens
            for h in sorted((s for s in segs if s["type"] == "hold"), key=lambda h: nearest(h["t"])):
                end = min(h["t"] + h["dur"], w["n1"])
                if end - h["t"] < d - EPS:
                    continue
                for a in (end - d, h["t"]):
                    if _quiet_stretch(new, a, a + d):
                        w.update(mode="cut", adj=-d, adj_at=a, seg=h,
                                 how="longer: taken from a silent hold in it, nothing after it moves")
                        break
                if w["mode"] == "cut":
                    break


def _build(old, new, wins):
    """The merged plan's timed items for windows already decided. Returns (plan, {id(merged item): the plan it
    came from}, {id(merged item): the item it was})."""
    cum = 0.0
    for w in wins:
        w["cum0"], w["out0"] = cum, w["o0"] + cum
        w["d0"] = w["out0"] - w["n0"]
        if w["mode"] == "shift":
            cum += w["delta"]
        w["cum1"], w["out1"] = cum, w["o1"] + cum

    def wmap(w, t):                                       # a fresh time on window w's clock, on the output
        out = t + w["d0"]
        if w["adj"] > 0 and t >= w["adj_at"] - EPS:
            out += w["adj"]
        elif w["adj"] < 0 and t > w["adj_at"]:
            out -= min(-w["adj"], t - w["adj_at"])
        return out

    def win_old(t):
        return next((w for w in wins if w["lo_o"] - TOL_S <= t < w["hi_o"] - TOL_S), None)

    def win_new(t):
        return next((w for w in wins if w["lo_n"] - TOL_S <= t < w["hi_n"] - TOL_S), None)

    def mo(t, anchor):                                    # a locked-plan time, on the output
        for w in wins:
            if w["o0"] + EPS < t < w["o1"] - EPS:         # inside a window: the far end of an item across a seam
                if anchor < w["o0"]:
                    return wmap(w, t - w["o0"] + w["n0"])
                return t + w["cum1"]
        c = 0.0
        for w in wins:
            if t >= w["o1"] - EPS:
                c = w["cum1"]
        return t + c

    def mn(t, w):                                         # a fresh time of an item of window w, on the output
        for v in wins:
            if v["n0"] - EPS <= t <= v["n1"] + EPS:
                return wmap(v, t)
        past = [v for v in wins if v["n1"] < t]
        if past and t > w["n1"]:
            return past[-1]["out1"] + (t - past[-1]["n1"])
        return wmap(w, t)

    out = copy.deepcopy(new)
    prov, orig = {}, {}
    for tr in TRACKS:
        xs, ys = tr.items(old), tr.items(new)
        if not xs and not ys:
            continue
        seg_fix, splits = {}, {}
        if tr.name == "segments":
            for w in wins:
                if w["mode"] in ("lengthen", "cut"):
                    seg_fix[id(w["seg"])] = ("dur", w["adj"])
                elif w["mode"] == "extend_old":
                    seg_fix[id(w["seg"])] = ("sooner", w["adj"])
                elif w["mode"] == "split":
                    seg_fix[id(w["seg"])] = ("split", w)

        def place(x, src):
            if src is old:
                a = tr.anchor(x)
                m = tr.moved(x, lambda t: mo(t, a))
            else:
                w = win_new(tr.anchor(x))
                m = tr.moved(x, lambda t: mn(t, w))
            fix = seg_fix.get(id(x))
            if fix and fix[0] == "split":
                splits[id(m)] = fix[1]
            elif fix:
                m["dur"] = round(m["dur"] + fix[1], 4)
                if fix[0] == "sooner":
                    m["t"] = round(m["t"] - fix[1], 4)
            prov[id(m)], orig[id(m)] = src, x
            return m

        kept = [x for x in xs if win_old(tr.anchor(x)) is None]
        took = [y for y in ys if win_new(tr.anchor(y)) is not None]
        in_order = all(tr.anchor(a) <= tr.anchor(b) + EPS for lst in (xs, ys) for a, b in zip(lst, lst[1:]))
        if in_order:
            merged = sorted([place(x, old) for x in kept] + [place(y, new) for y in took], key=tr.anchor)
        else:
            # a list with its own order (marks by step, keep-outs as they were found, named zooms by line): the
            # locked plan's order stands for what is kept, and each fresh item goes where the fresh plan has it:
            # after the kept item that is the same thing as the last one before it in the fresh plan's list
            def what(x):
                return json.dumps(tr.bare(x), sort_keys=True)
            places = {}
            for i, x in enumerate(kept):
                places.setdefault(what(x), []).append(i)
            after, last = {}, -1
            for y in ys:
                if win_new(tr.anchor(y)) is not None:
                    after.setdefault(last, []).append(y)
                elif places.get(what(y)):
                    last = places[what(y)].pop(0)
            merged = [place(y, new) for y in after.get(-1, [])]
            for i, x in enumerate(kept):
                merged.append(place(x, old))
                merged += [place(y, new) for y in after.get(i, [])]
        if tr.name == "segments":
            fps, parts = new["fps"], []

            def hold_at(t, dur, src_t):
                h = {"type": "hold", "t": round(t, 4), "dur": round(dur, 4), "src_t": src_t,
                     "still": f"holds/hold_{int(round(src_t * fps)):06d}.png"}
                prov[id(h)], orig[id(h)] = None, None
                return h
            for m in merged:
                w = splits.get(id(m))
                if m["dur"] < 1e-3:                       # a hold all taken
                    continue
                if w is None:
                    parts.append(m)
                    continue
                head_s = w["adj_at"] + w["d0"] - m["t"]   # a clip split as the planner splits one: the part before,
                head = {k: v for k, v in m.items() if k != "tail_s"}   # the frame held, the rest (its tail's own)
                head["dur"], head["src_out"] = round(head_s, 4), w["src_t"]
                rest = {"type": "clip", "t": round(m["t"] + head_s + w["adj"], 4), "dur": round(m["dur"] - head_s, 4),
                        "src_in": w["src_t"], "src_out": m["src_out"], "speed": m["speed"], "transition_in": None,
                        **({"tail_s": m["tail_s"]} if "tail_s" in m else {})}
                prov[id(head)], orig[id(head)] = prov[id(m)], orig[id(m)]
                prov[id(rest)], orig[id(rest)] = prov[id(m)], orig[id(m)]
                parts += [head, hold_at(m["t"] + head_s, w["adj"], w["src_t"]), rest]
            merged = parts
            for w in wins:
                if w["mode"] == "insert":
                    t = w["adj_at"] + w["d0"]
                    at = next((i for i, m in enumerate(merged) if m["t"] >= t + w["adj"] - TOL_S), len(merged))
                    merged.insert(at, hold_at(t, w["adj"], w["src_t"]))
        tr.put(out, merged)
    return out, prov, orig


def _pace_problems(plan, wins, old, new, ceiling, floor):
    """The windows whose hold made longer leaves a silence too long, or whose hold made shorter leaves a pause too
    short: [(window, why)]."""
    nar = plan.get("narration") or []
    had = {(f[2], f[3]) for p in (old, new) for f in _heard(p) or []}
    heard = [f for f in (_heard(plan) or []) if (f[2], f[3]) not in had]
    bad = []
    for w in wins:
        if w["adj"] > 0:
            mid = w["d0"] + w["adj_at"] + w["adj"] / 2
            gap = _gap_at(nar, mid)
            if gap is None:
                bad.append((w, "no line on one side of the pause there (the video's start or end), so no ceiling "
                               "to keep it under"))
            elif gap > ceiling - ABSORB_MARGIN_S + EPS:
                bad.append((w, f"the pause there would be {gap:.2f} s (the ceiling {ceiling:.1f} s less "
                               f"{ABSORB_MARGIN_S} s)"))
            elif any(f[1] - EPS <= mid <= f[1] + f[0] + EPS for f in heard):
                bad.append((w, "the silence heard there would be over the ceiling"))
        elif w["adj"] < 0:
            gap = _gap_at(nar, w["d0"] + w["adj_at"])
            if gap is not None and gap < floor - EPS:
                bad.append((w, f"the pause there would be {gap:.2f} s (under {floor:.2f} s)"))
    return bad


def _heard(plan):
    """The plan's heard silences at or over its ceiling (S4), or None when they can't be measured (no word times)."""
    try:
        from pipeline.edit import s4_heard
        return s4_heard.plan_findings(plan)
    except Exception:                                     # noqa: BLE001
        return None


def _swap_in_place(old_list, drop, fresh):
    """old_list with the items drop() names replaced by the fresh ones, one for one and in order; fresh ones left
    over go after the last one replaced (at the end if none was), and places left over close up."""
    out, fresh, last = [], list(fresh), None
    for x in old_list:
        if not drop(x):
            out.append(x)
        elif fresh:
            out.append(fresh.pop(0))
            last = len(out)
    at = len(out) if last is None else last
    out[at:at] = fresh
    return out


def merge(old, new, changed, beats=None, absorb=True, still=None, order=None):
    """The locked plan with the fresh plan's windows round the changed steps. Returns (plan, record). Raises
    Fallback when it can't be done safely.

    beats: {step: source times} from the take's log (plan.beats), to place a step that has no line, mark or click;
    absorb False: a change of length always moves what follows; still(src_t): the recording is still at that
    source time (a new hold may freeze it), None: never a new hold; order: every step id in order (step_order), to
    place a step only one plan has."""
    for k in STATIC:
        if old.get(k) != new.get(k):
            raise Fallback(f"the plans differ in {k!r}: not the same video, take or settings")
    for plan, who in ((old, "the locked plan"), (new, "the fresh plan")):
        for k in UNSUPPORTED:
            if plan.get(k):
                raise Fallback(f"{who} has {k}, which this merge can't move")
        unknown = sorted(set(plan) - set(STATIC) - TOP - set(OTHER) - set(UNSUPPORTED))
        if unknown:
            raise Fallback(f"{who} has a track this merge doesn't know ({', '.join(unknown)})")
    for top in sorted(TOP - {"click_sound", "powerup_sound"}):   # (the sounds' file and level are the lock's, below)
        lists = {t.path[1] for t in TRACKS if t.path[0] == top and len(t.path) > 1}
        if lists and isinstance(old.get(top), dict) and isinstance(new.get(top), dict):
            rest = sorted(k for k in set(old[top]) | set(new[top]) if k not in lists
                          and old[top].get(k) != new[top].get(k))
            if rest:
                raise Fallback(f"the plans differ in {top}'s {', '.join(rest)}: not a fix to one step")
    pace = (new.get("settings") or {}).get("pacing") or {}
    ceiling = pace.get("max_silence_s", 2.0)
    floor = max(pace.get("gap_between_lines", 0.4), pace.get("pause_after_result", 0.5),
                pace.get("mode_switch_beat_s", 0.5))
    steps, drawn = list(changed), []
    while True:                                           # (each turn adds a step: it ends)
        wins = _windows(old, new, steps, beats, order)
        stray = _strays(old, new, wins, steps)
        if not stray:
            break
        drawn += stray
        steps += stray
    for plan, lo, hi, who in ((old, "lo_o", "hi_o", "the locked plan"), (new, "lo_n", "hi_n", "the fresh plan")):
        for tr in TRACKS:                                 # everything of a window's step is in its window
            if tr.step:
                out_of = sorted({str(x.get(tr.step)) for x in tr.items(plan) if x.get(tr.step) in steps
                                 and not _in(wins, tr.anchor(x), lo, hi)})
                if out_of:
                    raise Fallback(f"{tr.name}: {who} has an item of {', '.join(out_of)} outside the window round "
                                   "that step (it starts on a seam)")
    for tr in TRACKS:                                     # what names no step (the picture and the camera are held by
        if tr.step or tr.name in ("segments", "camera", "captions"):   # the seams; captions go with their line's
            continue                                      # step): as many outside the windows, place by place
        n_o, n_n = _outside(tr, old, wins, "lo_o", "hi_o"), _outside(tr, new, wins, "lo_n", "hi_n")
        if n_o != n_n:
            raise Fallback(f"{tr.name}: the plans don't have as many items outside the windows (before, between and "
                           f"after them: {n_o} in the locked plan, {n_n} in the fresh one): one is on the other side "
                           "of a window's edge (it would come twice, or not at all), or the planner's code changed "
                           "out there")
        o_out, o_in = _bags(tr, old, wins, "lo_o", "hi_o")   # as many, and not the same ones: two that changed places
        n_out, n_in = _bags(tr, new, wins, "lo_n", "hi_n")
        if ((o_out - n_out) & (n_in - o_in)) or ((n_out - o_out) & (o_in - n_in)):
            raise Fallback(f"{tr.name}: an item is outside the windows in one plan and inside them in the other (it "
                           "would come twice, or not at all)")
    _decide(old, new, wins, absorb, still)
    for _ in range(len(wins) + 1):
        out, prov, orig = _build(old, new, wins)
        bad = _pace_problems(out, wins, old, new, ceiling, floor)
        if not bad:
            break
        for w, why in bad:
            w.update(mode="shift", adj=0.0, adj_at=None, seg=None,
                     how=("longer" if w["delta"] > 0 else "shorter") + f": what follows moves by the change ({why})")
    segs = out["segments"]
    for a, b in zip(segs, segs[1:]):
        if abs(a["t"] + a["dur"] - b["t"]) > TOL_S:
            raise Fallback(f"the picture doesn't join at {b['t']:.2f} s ({a['t'] + a['dur']:.4f} then {b['t']:.4f})")

    def cut_of(a, b):                                     # (as seams() names a cut)
        return (a["type"], round(_src_out(a), 3), b["type"], round(_src_in(b), 3)) \
            if _num(_src_out(a)) and _num(_src_in(b)) else None
    cuts = {cut_of(a, b) for p in (old, new) for a, b in zip(p["segments"], p["segments"][1:])}
    real = [m for m in segs if prov.get(id(m)) is not None]      # (a hold the merge made holds its neighbour's frame)
    said, want = sorted(n["line_id"] for n in out.get("narration") or []), \
        sorted(n["line_id"] for n in new.get("narration") or [])
    if said != want:                                      # every line of the fresh plan, once
        odd = sorted(set(said) ^ set(want)) or sorted({x for x in said if said.count(x) > 1})
        raise Fallback("the merged plan's lines would not be the fresh plan's, each once (" + ", ".join(odd[:6]) + ")")
    for a, b in zip(real, real[1:]):                      # where the two plans' pictures meet: a cut one of them
        if prov[id(a)] is not prov[id(b)] and cut_of(a, b) is not None and cut_of(a, b) not in cuts \
                and abs(_src_out(a) - _src_in(b)) > TOL_S:       # has, or footage that runs on
            raise Fallback(f"the footage doesn't run on at {b['t']:.2f} s (a seam where the plans cut the "
                           "recording differently)")
    for w in wins:                                        # nothing at a seam taken from both plans
        for tr in TRACKS:
            for t_o, t_n, kept_before in ((w["o0"], w["n0"], True), (w["o1"], w["n1"], False)):
                xs = [x for x in tr.items(old) if abs(tr.anchor(x) - t_o) <= DUP_S
                      and (tr.anchor(x) < t_o - TOL_S) == kept_before]
                ys = [y for y in tr.items(new) if abs(tr.anchor(y) - t_n) <= DUP_S
                      and (tr.anchor(y) < t_n - TOL_S) != kept_before]
                if any(_same_item(tr, x, t_o, y, t_n) for x in xs for y in ys):
                    raise Fallback(f"{tr.name}: what starts at the seam at {t_o:.2f} s can't be told apart in the "
                                   "two plans")

    # what isn't a list of timed items
    fps, total = new["fps"], (wins[-1]["cum1"] if wins else 0.0)
    if abs(total) > 1e-9:
        T = segs[-1]["t"] + segs[-1]["dur"]
        out["durationInFrames"], out["duration_s"] = int(round(T * fps)), round(T, 3)
    else:
        out["durationInFrames"], out["duration_s"] = old["durationInFrames"], old["duration_s"]
    out["loudness"] = copy.deepcopy(old.get("loudness"))
    for k in ("click_sound", "powerup_sound"):            # the locked plan's file and level; where each sounds, merged
        if old.get(k) and out.get(k):
            out[k] = {**{f: v for f, v in old[k].items() if f != "at"}, "at": out[k]["at"]}
            if "clicks" in out[k]:
                out[k]["clicks"] = len(out[k]["at"])
        elif old.get(k) is None and k in old and not (out.get(k) or {}).get("at"):
            out[k] = None
    targets = {id(p): {t["step"]: t for t in p.get("click_targets") or []} for p in (old, new)}
    out["click_targets"] = []
    for c in BY_NAME["clicks"].items(out):
        src = prov[id(c)]
        t = copy.deepcopy(targets[id(src)].get(c["step"]))
        if t:
            if _num(t.get("until")) and c["t"] != orig[id(c)]["t"]:   # moved as its click moved
                t["until"] = round(t["until"] + (c["t"] - orig[id(c)]["t"]), 4)
            out["click_targets"].append(t)
    cues = out["captions"]["cues"] if out.get("captions") else []
    for c0, c1 in zip(cues, cues[1:]):                    # at a seam: a cue ends where the next plan's first starts
        if prov[id(c0)] is not prov[id(c1)] and c0["end"] > c1["start"]:
            c0["end"] = c1["start"]

    # the warnings and notes: the locked plan's, with the fresh plan's for the steps of the windows
    in_window = {s for w in wins for s in w["steps"]}
    for tr in TRACKS:
        if tr.step:
            in_window |= {m.get(tr.step) for m in tr.items(out) if prov.get(id(m)) is new}
    in_window.discard(None)
    ids = sorted({x.get(tr.step) for p in (old, new) for tr in TRACKS if tr.step for x in tr.items(p)
                  if x.get(tr.step)} | in_window, key=len, reverse=True)

    def about(text):
        return next((s for s in ids if text.startswith(s) and not text[len(s):len(s) + 1].isalnum()), None)
    cap_at = re.compile(r"caption at [\d.]+s: ")

    def cap_warn(c):                                      # (plan.plan's words)
        return f"caption at {c['start']:.1f}s: {c['placement_warning']}"
    old_caps = {cap_warn(c) for c in BY_NAME["captions"].items(old) if c.get("placement_warning")
                and any(w["lo_o"] - TOL_S <= c["start"] < w["hi_o"] - TOL_S for w in wins)}
    new_caps = {cap_warn(orig[id(c)]): cap_warn(c) for c in cues if c.get("placement_warning") and prov[id(c)] is new}
    for k in ("warnings", "notes"):
        mine = list(old.get(k) or [])
        fresh = [new_caps.get(x, x) for x in new.get(k) or []      # the fresh plan's, in its own order
                 if x in new_caps or (not cap_at.match(x) and about(x) in in_window)]
        out[k] = _swap_in_place(mine, lambda x: x in old_caps or (not cap_at.match(x) and about(x) in in_window),
                                fresh)
        if k == "warnings" and wins:                      # a warning of the whole plan the lock didn't have is kept
            out[k] += [x for x in new.get(k) or [] if not cap_at.match(x) and about(x) is None and x not in mine]
    record = {"changed_steps": list(changed), "drawn_in_steps": drawn, "windows": [
        {"steps": w["steps"], "locked": [round(w["o0"], 4), round(w["o1"], 4)],
         "fresh": [round(w["n0"], 4), round(w["n1"], 4)], "out": [round(w["out0"], 4), round(w["out1"], 4)],
         "length_change_s": round(w["delta"], 4), "hold_change_s": round(w["adj"], 4),
         "shift_after_s": round(w["cum1"] - w["cum0"], 4), "how": w["how"]} for w in wins],
        "locked_out_steps": locked_out(old, new, wins), "locked_out_other": locked_out_other(old, new, wins)}
    return out, record


def _step_items(plan, keep=lambda t: True):
    """{step: [(track, the item without its times, its times from the step's first)]} for the items that name a step,
    each caption under the step whose line is speaking when it starts, and each click's target (click_targets: no
    track of its own, the merge takes it with its step's click). keep(anchor time): which items count."""
    out = {}
    for tr in TRACKS:
        if tr.step:
            for x in tr.items(plan):
                if keep(tr.anchor(x)):
                    out.setdefault(x.get(tr.step), []).append((tr.name, tr.bare(x),
                                                               [box[f] for box, f in tr.fields(x)]))
    clicked = {}
    for c in BY_NAME["clicks"].items(plan):
        clicked.setdefault(c.get("step"), []).append(c["t"])
    for t in plan.get("click_targets") or []:
        if any(keep(u) for u in clicked.get(t.get("step")) or []):
            out.setdefault(t.get("step"), []).append(("click_targets", {k: v for k, v in t.items() if k != "until"},
                                                      [t["until"]] if _num(t.get("until")) else []))
    nar = sorted(plan.get("narration") or [], key=lambda n: n["start"])
    tr = BY_NAME["captions"]
    for c in tr.items(plan):
        said = [n for n in nar if n["start"] <= c["start"] + TOL_S]
        if said and keep(c["start"]):
            out.setdefault(said[-1]["step"], []).append((tr.name, tr.bare(c), [c["start"], c["end"]]))
    for sid, items in out.items():
        base = min(t for _, _, ts in items for t in ts) if any(ts for _, _, ts in items) else 0.0
        out[sid] = sorted(((name, json.dumps(bare, sort_keys=True), [t - base for t in ts])
                           for name, bare, ts in items), key=lambda e: (e[0], e[2][:1], e[1]))
    return out


def locked_out(old, new, wins):
    """The steps with something outside every window where the fresh plan differs from the locked one (the lock was
    kept there): what a fix in the planner's code would change. Compared by what each step's items outside the
    windows are and when they come after the first of them, so a plain shift is no difference (a step half inside a
    window is compared by its other half); and by the pause before each step's line (a hold names no step): a step
    is named too where that pause, between two lines outside the windows, is more than a frame from the lock's.
    Not where a window lies inside the pause (a changed step with no line of its own): the merged pause there is
    the fresh plan's, by the seams' own rule."""
    a = _step_items(old, lambda t: not _in(wins, t, "lo_o", "hi_o"))
    b = _step_items(new, lambda t: not _in(wins, t, "lo_n", "hi_n"))
    out = []
    for sid in sorted(set(a) | set(b), key=lambda s: (str(s))):
        if sid is None:
            continue
        x, y = a.get(sid, []), b.get(sid, [])
        same = len(x) == len(y) and all(p[0] == q[0] and p[1] == q[1] and len(p[2]) == len(q[2]) and all(
            abs(s - t) <= LOCKED_OUT_S for s, t in zip(p[2], q[2])) for p, q in zip(x, y))
        if not same:
            out.append(sid)
    step_of = {n["line_id"]: n.get("step") for p in (old, new) for n in p.get("narration") or []}
    outside = {n["line_id"] for n in old.get("narration") or [] if not _in(wins, n["start"], "lo_o", "hi_o")} \
        & {n["line_id"] for n in new.get("narration") or [] if not _in(wins, n["start"], "lo_n", "hi_n")}
    po, pn = (_pauses(p.get("narration") or [], -INF, INF) for p in (old, new))
    at = [{n["line_id"]: n["start"] for n in p.get("narration") or []} for p in (old, new)]

    def window_between(x, y):
        return any(at[i][x] - TOL_S <= w[a] and w[b] <= at[i][y] + TOL_S
                   for i, (a, b) in enumerate((("o0", "o1"), ("n0", "n1"))) for w in wins)
    for (x, y), gap in pn.items():
        if (x, y) in po and abs(gap - po[(x, y)]) > FRAME_S and x in outside and y in outside \
                and step_of[y] not in out and not window_between(x, y):
            out.append(step_of[y])
    return out


def _close(a, b, tol):
    """Two values are the same thing, their numbers within tol."""
    if _num(a) and _num(b):
        return abs(a - b) <= tol
    if isinstance(a, dict) and isinstance(b, dict):
        return set(a) == set(b) and all(_close(a[k], b[k], tol) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_close(x, y, tol) for x, y in zip(a, b))
    return a == b


def locked_out_other(old, new, wins):
    """Where the fresh plan differs from the locked one outside every window in what names no step (the lock was
    kept there too): the camera, the picture's segments, where the pointer is hidden, what a line is about, the late
    arrivals, the keep-outs. [{"track", "items", "from", "to", "steps"}]: how many items one plan has and the other
    doesn't, between which times on the merged plan, and the steps whose lines are said there in the lock (to name in
    AIDV_SURGICAL_ALSO). What a fix in the planner's code changes there; locked_out names the steps, this the rest.

    Each fresh item is looked for among the lock's on the lock's clock: the same thing (its numbers within TOL_S), its
    times within a frame (after a shift the planner's frame rounding lands some a frame off). The fresh plan's clock
    is set to the lock's at the video's start, at each window's two ends, and at each line both plans have outside
    the windows; a time between two of those is tried as what is before it moved and as what comes after it did. So
    a pause the fresh plan changed out there shows as that pause, not as everything after it.
    (Captions are left to locked_out, which compares them under the line they are said with.)"""
    def out_of(t, lo, hi):
        return not _in(wins, t, lo, hi)
    was = {n["line_id"]: n["start"] for n in old.get("narration") or [] if out_of(n["start"], "lo_o", "hi_o")}
    sync = [(-INF, 0.0)] + [e for w in wins for e in ((w["n0"], w["o0"] - w["n0"]), (w["n1"], w["o1"] - w["n1"]))] \
        + [(n["start"], was[n["line_id"]] - n["start"]) for n in new.get("narration") or []
           if n["line_id"] in was and out_of(n["start"], "lo_n", "hi_n")]
    sync.sort(key=lambda e: e[0])

    def to_lock(t):                                       # a fresh time, on the lock's clock: (as what is before it
        before = [d for at, d in sync if at <= t + EPS][-1]   # moved, as what comes after it did)
        return t + before, t + next((d for at, d in sync if at > t + EPS), before)

    def to_out(t):                                        # a lock time outside the windows, on the merged plan
        return t + ([0.0] + [w["cum1"] for w in wins if t >= w["o1"] - EPS])[-1]
    said = sorted(old.get("narration") or [], key=lambda n: n["start"])

    def step_at(t):
        before = [n for n in said if n["start"] <= t + TOL_S]
        return (before[-1] if before else said[0]).get("step") if said else None
    out = []
    for tr in TRACKS:
        if tr.step or tr.name == "captions":
            continue
        a = [(tr.bare(x), [box[f] for box, f in tr.fields(x)]) for x in tr.items(old)
             if out_of(tr.anchor(x), "lo_o", "hi_o")]
        b = [(tr.bare(y), [to_lock(box[f]) for box, f in tr.fields(y)]) for y in tr.items(new)
             if out_of(tr.anchor(y), "lo_n", "hi_n")]
        left, odd_new = list(range(len(a))), []
        for bare, ts in b:
            hit = next((i for i in left if len(a[i][1]) == len(ts)
                        and all(min(abs(t - u) for u in us) <= FRAME_S for t, us in zip(a[i][1], ts))
                        and _close(a[i][0], bare, TOL_S)), None)
            if hit is None:
                odd_new.append(ts[0][0] if ts else 0.0)
            else:
                left.remove(hit)
        odd = odd_new + [a[i][1][0] if a[i][1] else 0.0 for i in left]
        if odd:
            steps = []
            for t in sorted(odd):
                if step_at(t) is not None and step_at(t) not in steps:
                    steps.append(step_at(t))
            out.append({"track": tr.name, "items": max(len(odd_new), len(left)), "from": round(to_out(min(odd)), 2),
                        "to": round(to_out(max(odd)), 2), "steps": steps})
    return out


# --- the planner's side ---------------------------------------------------------------------------------------------

def lock_path(run_dir):
    """The plan to lock to: AIDV_SURGICAL_LOCK, else the run's newest layers_rN/edit_plan.json (by N)."""
    named = os.environ.get(ENV_LOCK)
    if named:
        return Path(named)
    best = None
    for p in Path(run_dir).glob("layers_r*/edit_plan.json"):
        m = re.fullmatch(r"layers_r(\d+)", p.parent.name)
        if m and (best is None or int(m.group(1)) > best[0]):
            best = (int(m.group(1)), p)
    return best[1] if best else None


def side_path(plan_path):
    return Path(plan_path).with_name(Path(plan_path).stem + ".surgical.json")


def lock_fingerprints(path, plan):
    """A locked plan's fingerprints: its own record, else the file `seed` wrote beside it."""
    fp = (plan.get(KEY) or {}).get("fingerprints")
    if fp is None and side_path(path).is_file():
        fp = json.loads(side_path(path).read_text(encoding="utf-8")).get("fingerprints")
    return fp


def privacy_masks(run_dir, segs):
    """The plan's privacy masks, as plan.plan() makes them, on these segments (R56, R127)."""
    from pipeline.edit.plan import bridge_masks
    run_dir = Path(run_dir)
    rep_p, dec_p = run_dir / "privacy_report.json", run_dir / "privacy_decisions.json"
    masks = []
    if rep_p.exists():
        decisions = json.loads(dec_p.read_text(encoding="utf-8")) if dec_p.exists() else {}
        for f in json.loads(rep_p.read_text(encoding="utf-8"))["findings"]:
            if decisions.get(f["id"], f.get("decision")) == "blur" and "src_t0" in f:
                masks.append({"id": f["id"], "why": f["pattern"], "box": f["box"],
                              "t0": round(to_edit_near(segs, f["src_t0"]), 4),
                              "t1": round(to_edit_near(segs, f["src_t1"]), 4)})
    return bridge_masks(masks)


def _beats(run_dir):
    """Each step's source times from the take's log, as the planner reads them; None when they can't be read."""
    try:
        from pipeline.edit.plan import beats
        from pipeline.post.s1_report import load_log
        _, events = load_log(Path(run_dir))
        cal = json.loads((Path(run_dir) / "calibration.json").read_text(encoding="utf-8"))
        return beats(events, lambda t: cal["offset_s"] + cal["scale"] * t)
    except Exception:                                     # noqa: BLE001
        return None


def _still(run_dir, fps, frames=3, pct=0.05):
    """still(src_t): the recording doesn't change for `frames` frames either side of that source time; None when
    its activity can't be read."""
    try:
        from pipeline.edit import activity
        act = activity.load(run_dir)
    except Exception:                                     # noqa: BLE001
        return None

    def still(src_t):
        i = int(round(src_t * fps))
        return not bool((act[max(0, i - frames):i + frames] > pct).any())
    return still


_AT_START = {}                                            # {(run, steps file): fingerprints, or why there are none}


def _key(run_dir, steps_path):
    return str(Path(run_dir).resolve()), str(Path(steps_path).resolve())


def at_plan_start(run_dir, steps_path):
    """plan.plan()'s first call, with the switch on: the inputs' fingerprints BEFORE the planner reads them (a plan
    takes minutes, and another session may write lines.json or the steps file meanwhile). Never raises."""
    try:
        _AT_START[_key(run_dir, steps_path)] = fingerprints(steps_path, run_dir=run_dir)
    except Exception as e:                                # noqa: BLE001
        _AT_START[_key(run_dir, steps_path)] = e


def _fp_diff(a, b):
    return sorted(k for k in set(a["global"]) | set(b["global"]) if a["global"].get(k) != b["global"].get(k)) \
        + [f"step {k}" for k in sorted(set(a["steps"]) | set(b["steps"]), key=str)
           if a["steps"].get(k) != b["steps"].get(k)] + (["the steps' order"] if a["order"] != b["order"] else [])


def at_plan_end(run_dir, steps_path, fresh):
    """plan.plan()'s last call, with the switch on: the plan to write. The fresh plan with its fingerprints when
    there is no lock yet, or when the merge can't be done safely (a warning says why); else the merged plan.
    The fingerprints are the ones at_plan_start took; taken again here, they must be the same (an input written
    while the plan was made: nobody can say which the planner read, so the plan carries none)."""
    run_dir = Path(run_dir)
    began = _AT_START.pop(_key(run_dir, steps_path), None)
    try:
        ended = fingerprints(steps_path, run_dir=run_dir)
    except Exception as e:                                # noqa: BLE001
        ended = e
    rec = {}

    def full(why, warn=True):
        out = dict(fresh)
        k = "warnings" if warn else "notes"
        out[k] = list(fresh.get(k) or []) + [f"surgical ({ENV}=1): this is the full plan: {why}"]
        out[KEY] = {**rec, "full_plan": why}
        print(f"surgical: the full plan is used: {why}")
        return out

    for fp in (began, ended):
        if isinstance(fp, Exception):
            return full(f"the inputs' fingerprints can't be taken ({type(fp).__name__}: {fp}); this plan carries "
                        "none, so the next round is the full plan too")
    if began is not None and began != ended:
        return full("an input was written while the plan was made (" + ", ".join(_fp_diff(began, ended)[:6])
                    + "): nobody can say which the planner read. This plan carries no fingerprints, so the next "
                    "round is the full plan too; plan again")
    rec["fingerprints"] = ended
    lp = lock_path(run_dir)
    if lp is None or not Path(lp).is_file():
        return full(f"no round to lock to yet (no layers_rN/edit_plan.json in the run, no {ENV_LOCK}); it carries "
                    "the fingerprints the next round's lock needs", warn=False)
    rec["lock"] = str(lp)
    also = [s.strip() for s in (os.environ.get(ENV_ALSO) or "").split(",") if s.strip()]
    try:
        old = json.loads(Path(lp).read_text(encoding="utf-8"))
        old_fp = lock_fingerprints(lp, old)
        if old_fp is None:
            raise Fallback(f"the lock ({lp}) has no fingerprints: it was planned with the switch off. This plan "
                           "has them, so the next round can lock to it (a lock whose inputs have not been touched "
                           "since it was planned can be given its own: `python -m pipeline.edit.surgical seed`)")
        changed = changed_steps(old_fp, rec["fingerprints"], also)
        old = {k: v for k, v in old.items() if k != KEY}
        new = json.loads(json.dumps({k: v for k, v in fresh.items() if k != KEY}))   # as it would be read back from
        #                                                   disk (the planner's plan still holds tuples, the lock lists)
        a, b = (old.get("loudness") or {}).get("makeup_db"), (new.get("loudness") or {}).get("makeup_db")
        if changed and _num(a) and _num(b) and abs(a - b) >= MAKEUP_DB - 1e-9:
            raise Fallback(f"the voice's make-up gain moved from {a:+.1f} to {b:+.1f} dB (R177 measures the whole "
                           "voice): lines levelled two ways would sit side by side")
        plan, record = merge(old, new, changed, _beats(run_dir), still=_still(run_dir, fresh["fps"]),
                             order=step_order(old_fp["order"], rec["fingerprints"]["order"]))
        plan["privacy_masks"] = privacy_masks(run_dir, plan["segments"])
        missing = sorted({n["src"] for n in plan["narration"] if not (run_dir / n["src"]).is_file()}
                         | {plan[k]["src"] for k in ("click_sound", "powerup_sound")
                            if plan.get(k) and not (run_dir / plan[k]["src"]).is_file()})
        if missing:
            raise Fallback(f"audio the locked plan plays is gone from the run ({', '.join(missing[:3])})")
        had = {(f[2], f[3]) for p in (old, new) for f in _heard(p) or []}
        silent = [f for f in _heard(plan) or [] if (f[2], f[3]) not in had]
        if silent:
            raise Fallback("the merge would leave a heard silence over the ceiling ("
                           + "; ".join(f"{f[2]} to {f[3]}: {f[0]:.2f} s" for f in silent) + ")")
    except Fallback as e:
        return full(str(e))
    except Exception as e:                                # noqa: BLE001  (a plan this merge wasn't written for: the
        return full(f"the merge failed ({type(e).__name__}: {e})")   # switch never stops the planner)
    try:
        for seg in plan["segments"]:                      # a hold's still, as the planner cuts it
            if seg["type"] == "hold" and not (run_dir / seg["still"]).exists():
                from pipeline.config import tool
                (run_dir / seg["still"]).parent.mkdir(exist_ok=True)
                n = int(round(seg["src_t"] * plan["fps"]))
                subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(run_dir / "raw.mp4"), "-vf",
                                rf"select=eq(n\,{n})", "-frames:v", "1", str(run_dir / seg["still"])], check=True)
                if not (run_dir / seg["still"]).exists():
                    raise OSError(f"ffmpeg wrote no {seg['still']}")
    except Exception as e:                                # noqa: BLE001  (the fresh plan's own stills are all cut)
        return full(f"a new hold's still couldn't be cut from the recording ({type(e).__name__}: {e})")
    if record["windows"] and _num(a) and _num(b) and a != b:
        plan["notes"].append(f"surgical: the windows' lines are levelled with {b:+.1f} dB of make-up and the locked "
                             f"plan's with {a:+.1f} dB (R177 measures the whole voice; under {MAKEUP_DB} dB apart)")
    if record["locked_out_steps"]:
        plan["warnings"].append(
            f"surgical ({ENV}=1): the fresh plan differs from the lock at {len(record['locked_out_steps'])} step(s) "
            f"outside the windows, and the lock was kept there: {', '.join(map(str, record['locked_out_steps'][:20]))}"
            + (" ..." if len(record["locked_out_steps"]) > 20 else "") + f" (a fix in the planner's code? name its "
            f"steps in {ENV_ALSO}, or plan with the switch off)")
    if record["locked_out_other"]:
        plan["warnings"].append(
            f"surgical ({ENV}=1): outside the windows the fresh plan differs from the lock in what names no step, and "
            "the lock was kept there: " + "; ".join(
                f"{e['track']} ({e['items']} item(s), {e['from']:.2f} to {e['to']:.2f} s, at "
                f"{', '.join(map(str, e['steps'][:6]))}{' ...' if len(e['steps']) > 6 else ''})"
                for e in record["locked_out_other"])
            + f" (a fix in the planner's code? name those steps in {ENV_ALSO}, or plan with the switch off)")
    if record["drawn_in_steps"]:
        plan["notes"].append(
            f"surgical ({ENV}=1): planned fresh with the changed steps, because the fresh plan has an item of theirs "
            "on the other side of a window's edge than the lock: " + ", ".join(map(str, record["drawn_in_steps"])))
    words = "; ".join(f"{', '.join(w['steps'])}: {w['out'][0]:.2f} to {w['out'][1]:.2f} s ({w['how']})"
                      for w in record["windows"]) or "no step's inputs changed: the locked plan stands"
    plan["notes"].append(f"surgical ({ENV}=1): locked to {Path(lp).parent.name}/{Path(lp).name}; {words}")
    plan[KEY] = {**rec, **record}
    print(f"surgical: locked to {lp}; {words}")
    return plan


# --- commands ---------------------------------------------------------------------------------------------------

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    args = [a for a in argv if not a.startswith("--")]
    opts = dict((a[2:].split("=", 1) + [""])[:2] for a in argv if a.startswith("--"))
    if len(args) == 3 and args[0] == "seed":
        side, folder = side_path(args[1]), Path(args[1]).resolve().parent
        run_dir = opts.get("run") or (folder.parent if re.fullmatch(r"layers_r\d+", folder.name) else folder)
        planned = Path(args[1]).stat().st_mtime
        later = [f for f in input_files(args[2], opts.get("exercise-dir") or None, run_dir)
                 if f.stat().st_mtime > planned + 1.0]
        if later and "inputs-unchanged" not in opts:
            print("not seeded: written after the plan was, so the plan may not have been planned from them:\n  "
                  + "\n  ".join(str(f) for f in later)
                  + "\nA fix already made would be filed as the lock's own input: its step would look unchanged and "
                  "the fix would be lost. Plan this round with the switch on as it is: it is the full plan, it "
                  "carries its fingerprints, and the next round locks to it. (Only if nothing in those files has "
                  "changed since the plan: --inputs-unchanged.)")
            return 1
        side.write_text(json.dumps({"fingerprints": fingerprints(args[2], opts.get("exercise-dir") or None, run_dir),
                                    "seeded_from": str(Path(args[2]).resolve()), "run": str(run_dir)}, indent=1),
                        encoding="utf-8")
        print(f"fingerprints of {args[2]} (the inputs as they are now; the overlay rounds' places from {run_dir}) "
              f"written beside the plan: {side}")
        return 0
    if len(args) == 2 and args[0] == "show":
        rec = json.loads(Path(args[1]).read_text(encoding="utf-8")).get(KEY)
        if not rec:
            print("this plan has no surgical record (planned with the switch off)")
            return 0
        print(f"lock: {rec.get('lock', 'none')}")
        if rec.get("full_plan"):
            print(f"the full plan: {rec['full_plan']}")
        print(f"changed steps: {', '.join(rec.get('changed_steps') or []) or 'none'}")
        for w in rec.get("windows") or []:
            print(f"  window {w['out'][0]:.2f} to {w['out'][1]:.2f} s ({', '.join(w['steps'])}): {w['how']}; length "
                  f"{w['length_change_s']:+.3f} s, hold {w['hold_change_s']:+.3f} s, what follows "
                  f"{w['shift_after_s']:+.3f} s")
        if rec.get("locked_out_steps"):
            print(f"the fresh plan differed, and the lock was kept, at: {', '.join(map(str, rec['locked_out_steps']))}")
        for e in rec.get("locked_out_other") or []:
            print(f"the fresh plan's {e['track']} differed, and the lock was kept: {e['items']} item(s), "
                  f"{e['from']:.2f} to {e['to']:.2f} s (at {', '.join(map(str, e['steps']))})")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
