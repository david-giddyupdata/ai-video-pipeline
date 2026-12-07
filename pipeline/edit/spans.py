"""What changed between two rounds of a final, as frame spans on the new round's final (R366): a fix round's changes
are checked on short renders of only what changed, each span padded PAD_S, and the whole video renders once when they
pass. This finds the spans: the frames where anything a viewer could see or hear differs from the last final.

It reads the props, not the videos, so the new round needs no render: the before round is a finished final folder
(final_props.json, final_job.json, final_report.json, stage_plan.json, caption_titles.json); the after round is its
final_props.json (a folder, a file or a dict) with its approved edit_plan.json (the narration the props leave out),
found up final_job.json's paths as tools/compare_rounds.py finds it, or named.

How (research/pipeline_r366/part2/investigate_D_spans.md):
  * the picture's spine: the main body's segments matched in order by what they show (a clip by its source in and
    out, a hold by its source time). A segment only one round has, or one held or played for a different length, is
    a change; every matched one carries its own offset, so a line voiced 0.96 s shorter shifts everything after it
    and changes nothing there.
  * every other kind matched by what it is, its times carried across by the spine (by its line, where the picture
    itself changed), with one frame of slack for the fractional shifts: each caption by its words and spot, each mark
    by its kind and box, the cursor's moves and clicks, the privacy blurs, corrections and framed boxes, the layers
    over the body (the overlays by their id and their card's content, never by their file: every layer's src names
    its round's folder), the oval's stays. The camera is compared as the view each frame shows (within CAM_PX on the
    frame), not as its keys, which the planner bisects differently each round.
  * the narration by line id: a line voiced again (its audio key), reworded, or of another length is a change over
    the whole line.
  * the intro's and the outro's stage (its items by kind, as compare_rounds.stage_items lists them; its layers and its
    captions on the stage's own clock): any change there is the whole intro [0, intro_end) or the whole outro
    [outro_at, end). The main body growing or shrinking alone moves the outro and changes nothing in it. The stage's
    items and captions are read from stage_plan.json and caption_titles.json beside the after round's props
    (plan_final writes them before any render); after props given as a dict are compared on their layers alone.
Each change is widened once to the events crossing it (a caption, a mark, a cursor move, an overlay, a camera move:
never again to what the widening reaches), padded pad_s, and spans closer than merge_s merged. A change of the whole
video's loudness makeup is no span: it is the result's .level note (a level offset, checked on the whole mix).

frame_map gives the same spine as a function, an after frame to the before frame showing the same picture (None in a
changed stretch), for the span render to compare each span's lead and lag with the last final.

    python -m pipeline.edit.spans diff <before final folder> <after final folder | after final_props.json>
        [--plan-before=<edit_plan.json>] [--plan-after=<edit_plan.json>] [--json=<out.json>]
"""
import argparse
import bisect
import glob
import hashlib
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import compare_rounds as CR  # noqa: E402
from pipeline.edit import camera as cam  # noqa: E402

PAD_S = 2.0             # R366: each span padded this much either side
MERGE_S = 4.0           # spans closer than this are one render
SLACK_F = 1             # a time this many frames from its carried counterpart is the same (fractional shifts snap
                        # one way or the other: r10 to r11 shifted 28.8 frames)
CAM_PX = 2.0            # the camera's view this close on the frame (px) is the same
LEVEL_DB = 0.5          # a makeup change this large or larger changes the whole video's level audibly
MOVE_PX = 0.5           # the view moving this much from one frame to the next is a camera move (for the widening)
STAGE_TRACKS = {"Cityscape", "Cards", "Avatar", "Series card", "Subscribe", "Call to action (url)",
                "Approved sequence and logo"}
NOT_LOOK = {"src", "from", "dur", "name", "track"}     # a layer's look is everything else


class Spans(list):
    """The spans, [{"a", "b", "why"}]; .level: the whole video's level change in words, or None."""
    level = None


def rd(x):
    return x if isinstance(x, dict) else json.loads(Path(x).read_text(encoding="utf-8"))


def px(v, nd=0):
    return round(float(v), nd) if v is not None else None


def pt(p):
    return (px(p["x"]), px(p["y"])) if p else None


# --- one round ------------------------------------------------------------------------------------------------------

def find_plan(props, folder, plan):
    """The approved edit_plan.json: the one named, else the one up final_job.json's paths with this body's captions
    and marks (compare_rounds.approved_plan)."""
    if plan is not None:
        return rd(plan)
    job = Path(folder) / "final_job.json" if folder else None
    if job and job.is_file():
        _, found = CR.approved_plan(rd(job), props["body"]["plan"])
        if found is not None:
            return found
    raise ValueError(f"{folder or 'the after props'}: no edit_plan.json with this body's captions and marks up "
                     "final_job.json's paths; name it (--plan-before / --plan-after)")


def derive_layout(props, stage=None, before=None):
    """The final's layout without a final_report.json, as final_quick lays it out: the body nested at body.at, the
    outro from OUTRO_FADE_S before the body's end, the end at durationInFrames, the intro to the stage's own intro_end
    (its clip starts the final), else the before round's, moved with the nest."""
    fps, at, n = props["fps"], props["body"]["at"], props["body"]["dur"]
    lay = {"nest_at": at, "outro_at": at + n - round(CR.OUTRO_FADE_S * fps), "N": n,
           "end": props.get("durationInFrames") or at + n}
    ie = ((stage or {}).get("times") or {}).get("intro_end")
    if ie is not None:
        lay["intro_end"] = round(ie * fps)
    elif before:
        lay["intro_end"] = before.layout["intro_end"] - before.layout["nest_at"] + at
    else:
        lay["intro_end"] = at
    return lay


class Side:
    """One round as the diff reads it."""

    def __init__(self, props, plan, layout, stage, stage_cues, run_dir):
        self.fps = props["fps"]
        self.at, self.N = props["body"]["at"], props["body"]["dur"]
        self.W, self.H = props.get("width", 1920), props.get("height", 1080)
        self.body = props["body"]["plan"]
        self.layers = props["layers"]
        self.plan = plan
        self.lines = CR.Lines(plan)
        self.by_id = {n["id"]: n for n in self.lines.n if n["id"]}
        self.layout = layout
        self.stage = stage              # stage_plan.json, None when the round has none beside its props
        self.stage_cues = stage_cues    # caption_titles.json's cues, None likewise
        self.run_dir = Path(run_dir) if run_dir else None
        self._views = None

    def F(self, t):
        """A main-body time as a frame on the final."""
        return self.at + round(t * self.fps)

    def views(self):
        """The camera's view on each main-body frame, as the frame's corners in output px (the recording's corners
        through the camera), as remotion/src/camera.ts draws it (pipeline.edit.camera.cam_at, one sweep)."""
        if self._views is None:
            keys = sorted(self.body.get("camera") or [], key=lambda k: k["t"])
            ts = [k["t"] for k in keys]
            W, H, out = self.W, self.H, []
            for f in range(self.N):
                t = f / self.fps
                i = bisect.bisect_right(ts, t) - 1
                if not keys:
                    s, x, y = 1.0, W / 2, H / 2
                elif i < 0 or i >= len(keys) - 1:
                    k = keys[0] if i < 0 else keys[-1]
                    s, x, y = k["s"], k["x"], k["y"]
                else:
                    a, b = keys[i], keys[i + 1]
                    u = (t - a["t"]) / (b["t"] - a["t"]) if b["t"] > a["t"] else 1.0
                    s, x, y = (a["s"] + (b["s"] - a["s"]) * u, a["x"] + (b["x"] - a["x"]) * u,
                               a["y"] + (b["y"] - a["y"]) * u)
                x, y = cam.clamp_centre(s, x, y, W, H)
                out.append((W / 2 - x * s, H / 2 - y * s, W / 2 + (W - x) * s, H / 2 + (H - y) * s))
            self._views = out
        return self._views


def load(folder=None, props=None, plan=None, layout=None, before=None, run_dir=None):
    """A Side from a final folder, or from props (dict or final_props.json) with whatever lies beside them. run_dir:
    the run whose overlays review folders hold the cards (card_of); by default the folder's parent, which is wrong for
    props kept outside the run (Fable, R108: every overlay then read as changed)."""
    if props is None:
        props = Path(folder) / "final_props.json"
    if not isinstance(props, dict):
        p = Path(props)
        p = p / "final_props.json" if p.is_dir() else p
        folder, props = p.parent, rd(p)
    folder = Path(folder) if folder else None

    def beside(name):
        return rd(folder / name) if folder and (folder / name).is_file() else None
    stage = beside("stage_plan.json")
    ct = beside("caption_titles.json")
    if layout is None:
        rep = beside("final_report.json") if before is None else None
        layout = (rep or {}).get("layout") or derive_layout(props, stage, before)
    else:
        layout = rd(layout)
        layout = layout.get("layout", layout)
    run_dir = Path(run_dir) if run_dir else folder.parent if folder else (before.run_dir if before else None)
    return Side(props, find_plan(props, folder, plan), layout, stage, None if ct is None else ct.get("cues") or [],
                run_dir)


# --- the picture's spine --------------------------------------------------------------------------------------------

def seg_key(s):
    if s["type"] == "hold":
        return ("hold", px(s.get("src_t"), 3))
    return (s["type"], px(s.get("src_in"), 3), px(s.get("src_out"), 3), s.get("speed", 1.0))


class Spine:
    """The two rounds' segments matched in order by what they show. carry(t): a before time on the after round's
    body, through the matched segment it falls in (None in a segment only the before round has); back(t): the
    reverse. changes: (after t0, after t1, why) for each segment that differs."""

    def __init__(self, A, B):
        self.fps = B.fps
        sa = sorted(A.body.get("segments") or [], key=lambda s: s["t"])
        sb = sorted(B.body.get("segments") or [], key=lambda s: s["t"])
        self.pairs, self.changes = [], []
        ops = SequenceMatcher(None, [seg_key(s) for s in sa], [seg_key(s) for s in sb], autojunk=False).get_opcodes()
        for op, i1, i2, j1, j2 in ops:
            if op == "equal":
                for x, y in zip(sa[i1:i2], sb[j1:j2]):
                    self.pairs.append((x["t"], x["t"] + x["dur"], y["t"], y["t"] + y["dur"]))
                    why = self.differs(x, y)
                    if why:
                        self.changes.append((y["t"], y["t"] + y["dur"], why))
                continue
            if j2 > j1:
                what = {"replace": "picture: a cut changed", "insert": "picture: a new piece"}[op]
                self.changes.append((sb[j1]["t"], sb[j2 - 1]["t"] + sb[j2 - 1]["dur"], what))
            else:                                   # pieces gone: the cut where they were
                t = sb[j1]["t"] if j1 < len(sb) else (sb[-1]["t"] + sb[-1]["dur"] if sb else 0.0)
                self.changes.append((t, t, "picture: a piece cut out"))
        self.a0 = [p[0] for p in self.pairs]
        self.b0 = sorted(p[2] for p in self.pairs)
        self.by_b = sorted(self.pairs, key=lambda p: p[2])

    def differs(self, x, y):
        fps = self.fps
        if abs(round(x["dur"] * fps) - round(y["dur"] * fps)) > SLACK_F:
            return f"picture: {'a hold' if x['type'] == 'hold' else 'a clip'} {x['dur']:.2f} s → {y['dur']:.2f} s"
        for k in ("transition_in", "transition_frames", "tail_s", "still_cut"):
            if x.get(k) != y.get(k):
                return f"picture: the cut's {k} {x.get(k)} → {y.get(k)}"
        return None

    @staticmethod
    def _through(t, starts, pairs, i0, i1, j0):
        i = bisect.bisect_right(starts, t + 1e-6) - 1
        for k in (i, i - 1):                      # t inside the segment, or on its end
            if 0 <= k < len(pairs):
                p = pairs[k]
                if p[i0] - 1e-6 <= t <= p[i1] + 1e-6:
                    return t - p[i0] + p[j0]
        return None

    def carry(self, t):
        return self._through(t, self.a0, self.pairs, 0, 1, 2)

    def back(self, t):
        return self._through(t, self.b0, self.by_b, 2, 3, 0)

    def nearest(self, t):
        """t carried by the nearest matched segment's offset (somewhere to put what has no counterpart)."""
        if not self.pairs:
            return t
        p = min(self.pairs, key=lambda p: 0 if p[0] <= t <= p[1] else min(abs(t - p[0]), abs(t - p[1])))
        return t - p[0] + p[2]


class Diff:
    """The two rounds, the spine, and the changes found: (a, b, why), a and b main-body seconds on the after round
    (body) or frames on the final (stage)."""

    def __init__(self, A, B):
        self.A, self.B = A, B
        self.spine = Spine(A, B)
        self.body = list(self.spine.changes)
        self.stage = []

    def by_line(self, t):
        """A before time at the same place in its line on the after round (the line matched by id, else words)."""
        k, _, d = self.A.lines.at(t)
        n = self.A.lines.by_key().get(k)
        if n is None:
            return None
        m = self.B.by_id.get(n["id"]) or self.B.lines.by_key().get(k)
        return None if m is None else m["t0"] + d

    def carry(self, t):
        """A before time on the after round: by the picture, else by its line (None when neither has it)."""
        if t is None:
            return None
        c = self.spine.carry(t)
        return c if c is not None else self.by_line(t)

    def place(self, t):
        """Where a before time lands on the after round, always (for what the after round lacks)."""
        c = self.carry(t)
        return c if c is not None else self.spine.nearest(t)

    def same_time(self, ta, tb):
        c = self.carry(ta)
        return c is not None and abs(round(c * self.B.fps) - round(tb * self.B.fps)) <= SLACK_F

    def add(self, t0, t1, why):
        self.body.append((min(t0, t1), max(t0, t1), why))


# --- the kinds over the main body -----------------------------------------------------------------------------------

def match(D, xs, ys, key, t0):
    """Items paired by key: in order when both rounds have as many of a key, else each after item with the nearest
    before item carried across. (pairs, before only, after only)"""
    ga, gb = {}, {}
    for x in sorted(xs, key=t0):
        ga.setdefault(key(x), []).append(x)
    for y in sorted(ys, key=t0):
        gb.setdefault(key(y), []).append(y)
    pairs, only_a, only_b = [], [], []
    for k in sorted(set(ga) | set(gb), key=str):        # a fixed order (set order varies with hashing)
        a, b = list(ga.get(k, [])), list(gb.get(k, []))
        if len(a) == len(b):
            pairs += list(zip(a, b))
            continue
        for y in b:
            if not a:
                only_b.append(y)
                continue
            x = min(a, key=lambda x: abs(D.place(t0(x)) - t0(y)))
            a.remove(x)
            pairs.append((x, y))
        only_a += a
    return pairs, only_a, only_b


def timed(D, name, xs, ys, key, times, label):
    """One kind: each item matched by key (what it is and how it looks), its times carried across. A pair whose times
    differ, and each item only one round has, is a change over its time (both rounds' times on the after round)."""
    first = lambda it: times(it)[0]  # noqa: E731
    pairs, only_a, only_b = match(D, xs, ys, key, first)
    for x, y in pairs:
        ta, tb = times(x), times(y)
        if not all(D.same_time(p, q) for p, q in zip(ta, tb)):
            cs = [D.place(t) for t in ta]
            D.add(min(cs + tb), max(cs + tb), f"{name} {label(y)}: timing")
    gone = [(D.place(first(x)), x) for x in only_a]
    for y in only_b:                                 # a gone and a new one of the same name close by: changed
        near = min(gone, key=lambda g: abs(g[0] - first(y)), default=None)
        if near and abs(near[0] - first(y)) <= 1.0:
            gone.remove(near)
            cs = [D.place(t) for t in times(near[1])] + times(y)
            D.add(min(cs), max(cs), f"{name} {label(y)}: changed")
        else:
            D.add(min(times(y)), max(times(y)), f"{name} {label(y)}: new")
    for c, x in gone:
        cs = [D.place(t) for t in times(x)]
        D.add(min(cs), max(cs), f"{name} {label(x)}: gone")


def box_s(b):
    return "[" + ", ".join(str(round(v)) for v in b) + "]"


def strip(node, drop=("t0", "t1", "at", "start", "end", "t")):
    """A card's content without its times (and without measured values, keys starting "_", or timecodes)."""
    if isinstance(node, dict):
        return {k: strip(v, drop) for k, v in node.items()
                if k not in drop and not k.startswith("_") and not k.endswith("_tc")}
    if isinstance(node, list):
        return [strip(v, drop) for v in node]
    return node


def card_of(S, ly, cache={}):
    """An overlay layer's card (cards/<id>.json's layer, without its times) from the overlays review folder whose file
    the layer's frames were decoded from (its src: f/<sha256 of the file's path, 8 hex>_<stem>/, as
    compare_rounds.Round.card_box finds it). None when it can't be found."""
    m = re.fullmatch(r"f/([0-9a-f]{8})_(.+?)/?", ly.get("src") or "")
    if not m or S.run_dir is None:
        return None
    k = (str(S.run_dir), ly["src"], ly["name"])
    if k not in cache:
        cache[k] = None
        h, stem = m.groups()
        found = list(S.run_dir.glob(f"*/overlays/{glob.escape(stem)}.*"))
        # R634: a pruned run keeps the cards but not the rendered clips: try each review folder's path the clip had
        found += [d / "overlays" / f"{stem}{ext}" for d in S.run_dir.glob("*/") if (d / "cards").is_dir()
                  for ext in (".mov", ".webm", ".png")]
        for f in found:
            if hashlib.sha256(str(f.resolve()).lower().encode("utf-8")).hexdigest()[:8] == h:
                card = f.parent.parent / "cards" / f"{ly['name'].split()[0]}.json"
                if card.is_file():
                    cache[k] = strip(rd(card).get("layer") or {})
                break
    return cache[k]


def body_layer(S, ly):
    lay = S.layout
    if ly["track"] in STAGE_TRACKS:
        return False
    if ly["track"] == "Caption titles":
        return lay["nest_at"] <= ly["from"] < lay["outro_at"]
    return True


def layer_look(ly):
    """(a layer's look, the frames of its keyframes from its start): everything but its file and times, its
    keyframes' values without their frames (an oval's fade out keyed 1393 frames in or 1392 is the same fade on a
    stay one frame shorter: the frames are compared as times)."""
    look, keys = {}, []
    for k, v in ly.items():
        if k in NOT_LOOK:
            continue
        if isinstance(v, list) and v and all(isinstance(x, list) and len(x) == 2 for x in v):
            look[k] = [x[1] for x in v]
            keys += [x[0] for x in v]
        else:
            look[k] = v
    return json.dumps(look, sort_keys=True), keys


def layers(D):
    """The layers over the main body (the captions as drawn, the overlays, the oval's stays), each by its track and
    name (an overlay by its id) and its look (everything but its file and its times; an overlay's card content too),
    its times carried across."""
    def items(S):
        out = []
        for ly in S.layers:
            if not body_layer(S, ly):
                continue
            review = ly["track"].startswith("Review:")
            look, keys = layer_look(ly)
            if review:
                card = card_of(S, ly)          # no card found: its file (a miss renders more, never less: Fable)
                look += "|" + (json.dumps(card, sort_keys=True) if card is not None else (ly.get("src") or ly["name"]))
            frames = [ly["from"], ly["from"] + ly["dur"]] + [ly["from"] + k for k in keys]
            out.append({"name": ly["name"], "key": (ly["track"], ly["name"].split()[0] if review else ly["name"], look),
                        "t": [(f - S.at) / S.fps for f in frames]})
        return out
    timed(D, "layer", items(D.A), items(D.B), lambda it: it["key"], lambda it: it["t"],
          lambda it: '"' + CR.short(it["name"], 50) + '"')


def kinds(D):
    """The main body's own kinds: captions, marks, the cursor, privacy blurs, corrections, framed boxes, and any
    overlay or transition the plan draws itself."""
    a, b = D.A.body, D.B.body
    cap = lambda c: (c.get("text"), CR.cue_spot(c), px((c.get("pos") or {}).get("cx")),  # noqa: E731
                     px((c.get("pos") or {}).get("y")))
    timed(D, "caption", a["captions"]["cues"], b["captions"]["cues"], cap, lambda c: [c["start"], c["end"]],
          lambda c: '"' + CR.short(c.get("text"), 40) + '"')
    ma, mb = (a.get("marks") or {}).get("layers") or [], (b.get("marks") or {}).get("layers") or []
    mark = lambda m: (m["kind"], m.get("style"), pt(m["from"]), pt(m["to"]))  # noqa: E731
    timed(D, "mark", ma, mb, mark, lambda m: [m["draw0"], m["draw1"], m.get("fade0", m["draw1"]),
                                              m.get("fade1", m["draw1"])],
          lambda m: f"{m['kind']} {box_s(CR.mark_box(m))}")
    ca, cb = a.get("cursor") or {}, b.get("cursor") or {}
    timed(D, "cursor move", ca.get("moves") or [], cb.get("moves") or [],
          lambda m: (m.get("gesture"), pt(m["from"]), pt(m["to"])), lambda m: [m["t0"], m["t1"]],
          lambda m: f"to ({round(m['to']['x'])}, {round(m['to']['y'])})")
    timed(D, "click", ca.get("clicks") or [], cb.get("clicks") or [], lambda c: pt(c["at"]),
          lambda c: [c["t"]] + ([c["until"]] if c.get("until") is not None else []),
          lambda c: f"at ({round(c['at']['x'])}, {round(c['at']['y'])})")
    timed(D, "cursor hidden", ca.get("hidden") or [], cb.get("hidden") or [], lambda h: "hidden",
          lambda h: [h["t0"], h["t1"]] if isinstance(h, dict) else list(h[:2]), lambda h: "")
    timed(D, "privacy blur", a.get("privacy_masks") or [], b.get("privacy_masks") or [],
          lambda m: (m.get("why"), tuple(px(v) for v in m["box"])), lambda m: [m["t0"], m["t1"]],
          lambda m: f"{m.get('why', '')} {box_s(m['box'])}")
    fr = lambda c, S: [f / S.fps for f in c["frames"]] if c.get("frames") else [c["t0"], c["t1"]]  # noqa: E731
    xa = [dict(c, _t=fr(c, D.A)) for c in a.get("corrections") or []]
    xb = [dict(c, _t=fr(c, D.B)) for c in b.get("corrections") or []]
    timed(D, "correction", xa, xb, lambda c: (tuple(c["box"]), c.get("plate")), lambda c: c["_t"],
          lambda c: box_s(c["box"]))
    timed(D, "framed box", a.get("wholes") or [], b.get("wholes") or [],
          lambda w: (w.get("what"), tuple(w.get("box") or []), w.get("fit"), w.get("framed")),
          lambda w: [w.get("shown", w["t0"]), w["t1"]], lambda w: f"{w.get('what', '')}")
    for k in ("overlays", "transitions"):            # the plan's own (none on a layered final: they are layers)
        times = lambda o: [o[f] for f in ("t", "t0", "start", "t1", "end") if isinstance(o.get(f), (int, float))]  # noqa: E731,E501
        xs, ys = [o for o in a.get(k) or [] if times(o)], [o for o in b.get(k) or [] if times(o)]
        timed(D, k[:-1], xs, ys, lambda o: json.dumps(strip(o), sort_keys=True), times, lambda o: str(o.get("id", "")))
    for k, what in (("captions", "the captions' look"), ("marks", "the marks' look"), ("cursor", "the cursor's look")):
        if ((a.get(k) or {}).get("style")) != ((b.get(k) or {}).get("style")):
            D.add(0.0, D.B.N / D.B.fps, f"{what} changed (every frame)")


def narration(D):
    """Each line by its line id: voiced again (its audio key), reworded, another length, its pieces placed otherwise,
    or starting elsewhere against the picture: a change over the whole line."""
    A, B = D.A, D.B
    fps = B.fps
    na = {n.get("line_id"): n for n in A.plan.get("narration") or []}
    nb = {n.get("line_id"): n for n in B.plan.get("narration") or []}
    f = lambda t: round(t * fps)  # noqa: E731
    for lid in set(na) | set(nb):
        x, y = na.get(lid), nb.get(lid)
        if x is None:
            D.add(y["start"], y["start"] + y["length"], f"narration {lid}: new")
            continue
        if y is None:
            D.add(D.place(x["start"]), D.place(x["start"] + x["length"]), f"narration {lid}: gone")
            continue
        why = []
        if x.get("key") != y.get("key"):
            why.append("voiced again")
        if (x.get("display_text") or x.get("text")) != (y.get("display_text") or y.get("text")):
            why.append("reworded")
        if abs(f(x["length"]) - f(y["length"])) > SLACK_F:
            why.append(f"{x['length']:.2f} s → {y['length']:.2f} s")
        pa = [(f(p["at"] - x["start"]), f(p["in"]), f(p["out"])) for p in x.get("parts") or []]
        pb = [(f(p["at"] - y["start"]), f(p["in"]), f(p["out"])) for p in y.get("parts") or []]
        if len(pa) != len(pb) or any(abs(u - v) > SLACK_F for p, q in zip(pa, pb) for u, v in zip(p, q)):
            why.append("its pieces placed otherwise")
        if not why and not D.same_time(x["start"], y["start"]):
            why.append("starts elsewhere against the picture")
        if why:
            c = D.place(x["start"])
            D.add(min(c, y["start"]), max(c + x["length"], y["start"] + y["length"]),
                  f"narration {lid}: " + ", ".join(why))


def camera(D):
    """The view on each frame of the after round's body against the before round's at the same picture: each corner
    of the frame within CAM_PX of the range the before round's corner covers one frame either side (a move's keys
    snap to frames one way or the other after a fractional shift). A run of frames outside it is a change."""
    A, B, fps = D.A, D.B, D.B.fps
    va, vb = A.views(), B.views()
    run, worst = None, 0.0

    def close(run, worst):
        D.add(run[0] / fps, (run[1] + 1) / fps, f"the camera's view up to {worst:.0f} px elsewhere")
    changed = [(round(t0 * fps), round(t1 * fps)) for t0, t1, _ in D.spine.changes]   # body frames, as frame_map's
    for f in range(B.N):
        # inside a stretch the spine already found changed, back() maps past the before piece's end (Fable, R108)
        tb = None if any(a <= f < b for a, b in changed) else D.spine.back(f / fps)
        d = 0.0
        if tb is not None:
            g = round(tb * A.fps)
            near = [va[k] for k in (g - 1, g, g + 1) if 0 <= k < len(va)]
            if near:                    # each corner outside what the before round shows one frame either side
                d = max(max(0.0, min(v[i] for v in near) - p, p - max(v[i] for v in near)) for i, p in enumerate(vb[f]))
        if d > CAM_PX:
            if run and f - run[1] <= 2:
                run[1], worst = f, max(worst, d)
            else:
                if run:
                    close(run, worst)
                run, worst = [f, f], d
    if run:
        close(run, worst)


def camera_moves(S):
    """The after round's camera moves as [first, last] main-body frames, for the widening."""
    v, out = S.views(), []
    for f in range(1, len(v)):
        if max(abs(p - q) for p, q in zip(v[f], v[f - 1])) > MOVE_PX:
            if out and f - 1 <= out[-1][1]:
                out[-1][1] = f
            else:
                out.append([f - 1, f])
    return out


# --- the intro and the outro ----------------------------------------------------------------------------------------

def stage(D):
    """The intro's and the outro's stage on their own clocks (the intro from the final's start, the outro from
    outro_at): their items by kind (compare_rounds.stage_items), their layers, their captions, their lengths. Any
    change: (part, why)."""
    A, B = D.A, D.B
    fps = B.fps
    out = []
    f = lambda t: round(t * fps)  # noqa: E731

    def same(kind, p, q):
        if p == q:
            return True
        if p is None or q is None:
            return False
        if kind in ("line", "time"):
            return abs(f(p) - f(q)) <= SLACK_F
        if kind == "px":
            return None not in p + q and max(abs(u - v) for u, v in zip(p, q)) <= CAM_PX
        return False
    if A.stage is not None and B.stage is not None:
        for part in ("intro", "outro"):
            ia, ib = CR.stage_items(A.stage, part), CR.stage_items(B.stage, part)
            for k in sorted(set(ia) | set(ib), key=str):
                x, y = ia.get(k), ib.get(k)
                if not x or not y:
                    out.append((part, f"{(x or y)[0]} {'gone' if x else 'new'}"))
                    continue
                for fa in sorted(set(x[2]) | set(y[2])):
                    kind, p = x[2].get(fa, (None, None))
                    kind, q = y[2].get(fa, (kind, None))
                    if not same(kind, p, q):
                        out.append((part, f"{y[0]}: {fa}"))
    la, lb = A.layout, B.layout

    def part_of(S, frame):
        return "outro" if frame >= S.layout["outro_at"] else "intro"

    def in_body(S, frame):                     # a caption in the body is the body's (kinds() compares it), not the
        return S.layout["nest_at"] <= frame < S.layout["outro_at"]   # intro's on absolute frames (Fable, R108)

    def rel(S, frame):
        return frame - S.layout["outro_at"] if part_of(S, frame) == "outro" else frame

    def stage_layers(S):
        return [ly for ly in S.layers if not body_layer(S, ly)]
    groups = [("layer", stage_layers(A), stage_layers(B), lambda S, ly: (ly["track"], ly["name"], layer_look(ly)[0]),
               lambda S, ly: [ly["from"], ly["from"] + ly["dur"]] + [ly["from"] + k for k in layer_look(ly)[1]])]
    if A.stage_cues is not None and B.stage_cues is not None:
        groups.append(("caption", A.stage_cues, B.stage_cues,
                      lambda S, c: (c.get("text"), tuple(c.get("box") or []), c.get("spot")),
                      lambda S, c: (c["start_frame"], c["end_frame"])))
    for name, xs, ys, key, tm in groups:
        if name == "caption":
            xs = [c for c in xs if not in_body(A, tm(A, c)[0])]
            ys = [c for c in ys if not in_body(B, tm(B, c)[0])]
        ka = CR.keyed(sorted(xs, key=lambda it: tm(A, it)[0]), lambda it: (part_of(A, tm(A, it)[0]),) + key(A, it))
        kb = CR.keyed(sorted(ys, key=lambda it: tm(B, it)[0]), lambda it: (part_of(B, tm(B, it)[0]),) + key(B, it))
        for k in sorted(set(ka) | set(kb), key=str):
            x, y = ka.get(k), kb.get(k)
            part = k[0][0]
            what = '"' + CR.short(str(k[0][2] if name == "layer" else k[0][1]), 40) + '"'
            if x is None or y is None:
                out.append((part, f"{name} {what} {'gone' if y is None else 'new'}"))
            elif any(abs(rel(A, p) - rel(B, q)) > SLACK_F for p, q in zip(tm(A, x), tm(B, y))):
                out.append((part, f"{name} {what}: timing"))
    if abs(la["intro_end"] - lb["intro_end"]) > SLACK_F:
        out.append(("intro", f"its length {la['intro_end']} → {lb['intro_end']} frames"))
    if abs((la["end"] - la["outro_at"]) - (lb["end"] - lb["outro_at"])) > SLACK_F:
        out.append(("outro", f"its length {la['end'] - la['outro_at']} → {lb['end'] - lb['outro_at']} frames"))
    for part, why in out:
        a, b = (0, lb["intro_end"] - 1) if part == "intro" else (lb["outro_at"], lb["end"] - 1)
        D.stage.append((a, b, f"the {part}: {why}"))


def level(A, B):
    """The whole video's loudness makeup change in words, or None."""
    la, lb = A.body.get("loudness") or {}, B.body.get("loudness") or {}
    out = []
    for k, what in (("makeup_db", "the voice's makeup gain"), ("effects_gain_db", "the effects' gain"),
                    ("target_lufs", "the loudness target")):
        x, y = la.get(k), lb.get(k)
        if x != y and x is not None and y is not None:
            d = abs(y - x)
            out.append(f"{what} {x} → {y} ({d:.1f} {'LU' if k == 'target_lufs' else 'dB'}, "
                       + ("the whole video's level changes)" if d >= LEVEL_DB else f"under {LEVEL_DB})"))
    return "; ".join(out) or None


# --- the spans ------------------------------------------------------------------------------------------------------

def events(D):
    """What a change is widened to, once (final frames, inclusive): the after round's captions, marks (drawn to
    faded), cursor moves, overlays and camera moves."""
    B, out = D.B, []
    b = B.body
    for c in b["captions"]["cues"]:
        out.append((B.F(c["start"]), B.F(c["end"]) - 1))
    for m in (b.get("marks") or {}).get("layers") or []:
        out.append((B.F(m["draw0"]), B.F(m.get("fade1", m["draw1"]))))
    for m in (b.get("cursor") or {}).get("moves") or []:
        out.append((B.F(m["t0"]), B.F(m["t1"])))
    for ly in B.layers:
        if ly["track"].startswith("Review:"):
            out.append((ly["from"], ly["from"] + ly["dur"] - 1))
    for f0, f1 in camera_moves(B):
        out.append((B.at + f0, B.at + f1))
    return out


def snap(D, pad_s, merge_s):
    """The changes as final frames, each widened once to the events crossing it, padded, merged."""
    B = D.B
    fps, end = B.fps, B.layout["end"]
    raw = sorted([(B.F(t0), max(B.F(t0), B.F(t1) - (1 if t1 > t0 else 0)), why) for t0, t1, why in D.body] +
                 D.stage)
    ev = events(D)
    pad, gap = round(pad_s * fps), round(merge_s * fps)
    spans = []
    for a, b, why in raw:
        cross = [e for e in ev if e[0] <= b and e[1] >= a]
        a, b = min([a] + [e[0] for e in cross]), max([b] + [e[1] for e in cross])
        spans.append([max(0, a - pad), min(end - 1, b + pad), [why]])
    spans.sort(key=lambda s: s[0])
    out = []
    for s in spans:
        if out and s[0] - out[-1][1] < gap:
            out[-1][1] = max(out[-1][1], s[1])
            out[-1][2] += s[2]
        else:
            out.append(s)
    res = Spans()
    for a, b, whys in out:
        n = Counter(whys)
        res.append({"a": a, "b": b, "why": [w + (f" (x{n[w]})" if n[w] > 1 else "") for w in dict.fromkeys(whys)]})
    return res


def changed_spans(before_dir, after_props, after_plan=None, before_plan=None, after_layout=None, pad_s=PAD_S,
                  merge_s=MERGE_S, after_run=None):
    """The frame spans on the after round's final where anything seen or heard differs from the before round's final:
    [{"a": first frame, "b": last frame (inclusive), "why": [...]}], sorted and merged; .level: the whole video's
    level change in words, or None. before_dir: a finished final folder; after_props: a props dict, a
    final_props.json or its folder; the plans: dicts or paths (default: found up final_job.json's paths);
    after_layout: final_report.json's "layout" (a dict or the file; default: derived from the props); after_run: the
    after round's run folder (its overlays review folders hold the cards), needed when its props sit outside it."""
    A = load(before_dir, plan=before_plan)
    B = load(props=after_props, plan=after_plan, layout=after_layout, before=A, run_dir=after_run)
    D = Diff(A, B)
    narration(D)
    kinds(D)
    layers(D)
    camera(D)
    stage(D)
    res = snap(D, pad_s, merge_s)
    res.level = level(A, B)
    return res


def frame_map(before_dir, after_props, after_plan=None, before_plan=None, after_run=None):
    """f(after frame) -> the before round's frame showing the same picture, or None: inside a stretch the picture
    spine found changed (a piece only the after round has, a hold held longer), or where no before frame shows it.
    The main body through its matched segment's offset; the intro before body.at as it is (the intro's clip starts
    both finals), the outro after the body by the body's length change (its outro_at's), each None when that part of
    the stage changed. The span render compares each span's lead and lag with the last final's frames through it,
    so a span that moved more than it should is caught. Arguments as changed_spans'."""
    A = load(before_dir, plan=before_plan)
    B = load(props=after_props, plan=after_plan, before=A, run_dir=after_run)
    D = Diff(A, B)
    stage(D)
    intro = any(why.startswith("the intro") for _, _, why in D.stage)
    outro = any(why.startswith("the outro") for _, _, why in D.stage)
    changed = [(B.F(t0), B.F(t1)) for t0, t1, _ in D.spine.changes]
    la, lb = A.layout, B.layout

    def f(frame):
        if frame < 0 or frame >= lb["end"] or (intro and frame < lb["intro_end"]) or \
                (outro and frame >= lb["outro_at"]):
            return None
        if frame < B.at:                                  # the intro, before the body
            return frame if frame < A.at else None
        if frame >= B.at + B.N:                           # the outro, after the body
            return frame - lb["outro_at"] + la["outro_at"]
        if any(a <= frame < b for a, b in changed):
            return None
        t = D.spine.back((frame - B.at) / B.fps)
        return None if t is None else A.at + round(t * A.fps)
    return f


# --- the command ----------------------------------------------------------------------------------------------------

def show(spans, fps):
    out = []
    for s in spans:
        out.append(f"{CR.mmss(s['a'] / fps)} to {CR.mmss((s['b'] + 1) / fps)}  frames {s['a']}-{s['b']} "
                   f"({(s['b'] - s['a'] + 1) / fps:.1f} s)")
        out += [f"    {w}" for w in s["why"]]
    total = sum(s["b"] - s["a"] + 1 for s in spans) / fps
    out.append(f"{len(spans)} span{'s' * (len(spans) != 1)}, {total:.1f} s in all")
    out.append(f"level: {spans.level}" if spans.level else "level: no change")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pipeline.edit.spans", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("diff", help="the changed spans from a before final to an after final (or its props)")
    d.add_argument("before")
    d.add_argument("after")
    d.add_argument("--plan-before")
    d.add_argument("--plan-after")
    d.add_argument("--json")
    a = ap.parse_args(argv)
    after = Path(a.after)
    folder = after if after.is_dir() else after.parent
    rep = folder / "final_report.json"
    layout = rep if rep.is_file() and "layout" in rd(rep) else None
    spans = changed_spans(a.before, after, after_plan=a.plan_after, before_plan=a.plan_before, after_layout=layout)
    fps = rd(after / "final_props.json" if after.is_dir() else after)["fps"]
    print("\n".join(show(spans, fps)))
    if a.json:
        Path(a.json).write_text(json.dumps({"fps": fps, "spans": list(spans), "level": spans.level}, indent=1),
                                encoding="utf-8")
        print(f"-> {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
