"""Two rounds of the same video compared by kind, for the review file's "Changed beyond your notes" (R313 item 1):
the lines' words, each caption's spot, the oval's stays (on and off, and their corners), the camera's moves (how many,
and the zoom levels per line), the marks (kind and box per line), the overlays, and the intro's and outro's stage.
Each item is keyed by the words of the line it falls in (a caption by its own words), never by its time, so a line
voiced shorter or cut shifts nothing after it; a reworded line keeps its items matched by its line id. Redshift's
round 3c moved 28 things David hadn't asked for (R301's wait for a click's circle put one caption at the top for 3 s
at 08:15, 25 captions went from bottom-right to bottom-centre, two of the oval's stays went to other corners) and the
review file didn't say (David, 2026-10-29: "Everything else remains unchanged?").

The intro and outro are compared the same way (bookends): the avatar's picture and moves, the cards and their rows,
the pop-ups, the series card and the call to action, each by what it is and timed against the avatar's own line, not
stage_plan.json value by value (Fable's M4: that listed 101 changes for a round David approved with no notes); --raw
gives the value-by-value list. The oval's stays include those the HeyGen renders draw themselves (stays).

    python tools/compare_rounds.py <before final folder> <after final folder> [--out=<file.md>]
        [--plan-before=<edit_plan.json>] [--plan-after=<edit_plan.json>] [--raw] [--no-stills]

A final folder is pipeline.edit.final_remotion's: final_props.json (the main body's plan without its narration, and
every layer over it: the caption titles, the oval's stays, the overlays), final_job.json (its paths lead to the
approved review folder's edit_plan.json: the narration and the planner's own camera keys, taken only when its
captions and marks are the body's), stage_plan.json and caption_titles.json (the intro's and outro's). --plan-before
and --plan-after name the plans when the folder's own can't be found. Times are MM:SS.s on the after round's final,
the before round's in brackets. Without --out the report goes to the screen, without stills.

Stills (R313 item 1: "with stills"; R249: a labelled contact sheet of real stills). With --out, each change listed
gets a pair: the before round's final at its moment beside the after round's at its own, labelled with the change in
words, which is before and which after, and each frame's time on its own final. What changed is outlined in magenta:
solid where it is on that frame (a caption's box, a mark's, the oval's, an overlay's card), dashed where the other
round has it. The sheets go in <out's folder>/<out's name>_stills/ (full-size frames in its frames/), each row of the
report links its sheet, and a list of them ends the report. A change repeated GROUP_MIN times or more (the same kind
and the same change: 24 captions from bottom-right to bottom-centre) gets EXAMPLES pairs, its first and last, and its
other rows link the sheet "like these". Each frame is taken where it shows the thing: a caption halfway through its
time up, a mark once drawn and before it fades, the oval and an overlay a second in (after their fade in), a line half
a second in, a camera move SETTLE_S after it ends. A change of timing alone (arrives, leaves, starts or is drawn
earlier or later) is shown at the moment between the two rounds' times, carried across by the line, where one round
shows the thing and the other doesn't yet (or any more). The frames come from each final's video: a Remotion final's
*_final_remotion.mp4, else a Premiere final's H.264 export (pipeline.edit.ppro.exports, refused when the project was
saved since); a round without one says "no video for stills" in the report and gets grey panels, the text unchanged.
--no-stills: the text only.
"""
import argparse
import glob
import hashlib
import json
import math
import re
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
from plan_timeline import box, mmss  # noqa: E402
from pipeline.config import tool  # noqa: E402
from pipeline.edit import camera as cam, pip  # noqa: E402

TOL_S = 0.5             # a move, mark or overlay this much earlier or later against its line is listed
STAY_TOL_S = 0.1        # the oval arriving or leaving 3 frames off is listed (S3 round 5's stays ended 0.13 s early)
PAN_PX = 40             # R302's smallest decisive move: a move's end this far from the other round's is "elsewhere"
MARK_PX = 3             # a mark's box this far off is "moved"; further than MARK_NEAR_PX, another mark
MARK_NEAR_PX = 60
SPOT = re.compile(r"\b(br|bl|tr|tl)\b")
OUTRO_FADE_S = 0.8      # pipeline.edit.stage's: the outro starts this long before the main body's end (final_quick
                        # layout's outro_at, on every Section B final)
MOVES = {"left": "the move to the left third", "box": "the zoom-down into the oval", "full": "the move to full frame"}

# the stills
HOLD_S = 1.0            # the oval and an overlay are shown this far in (after a fade in), or halfway when shorter
LINE_S = 0.5            # a line, this far in (its first caption is up)
MARK_HOLD_S = 0.5       # a mark, this far after it is drawn (or halfway to its fade, when sooner)
SETTLE_S = 0.3          # a camera move, this long after it ends
GAP_S = 0.1             # a timing change: this far inside the gap between the two rounds' times
GROUP_MIN = 4           # the same change this many times or more: one sheet of EXAMPLES, the rest "like these"
EXAMPLES = 2
SAME_PX = 4             # the other round's box this close to the frame's own isn't drawn again
PAD_PX = 12             # an outline sits this far outside the thing, so it doesn't cover it
LINE_PX = 6             # an outline's width on the full-size frame (about 3 px on a sheet)
INK, EDGE = (255, 0, 212), (0, 0, 0)    # magenta with a black edge: unlike the orange marks, the blue and white
                                        # pages, the dark captions
SHEET_W = 1920          # David's monitor is 1920 x 1080: a lone pair's frames are 944 px wide (side by side, the
ONE_W, GROUP_W = 944, 728   # sheet's width); a group sheet's two pairs 728 px, so it is 1080 tall at most
MARGIN, GUTTER = 12, 8
JPEG_Q = 90
KIND_NOUN = {"lines": "The words", "captions": "Caption", "oval": "The oval", "camera": "Camera", "marks": "Mark",
             "overlays": "Overlay", "intro and outro": "Intro and outro"}


class Row(str):
    """A report row; .still, when set, is what its pair of stills shows (pair())."""
    still = None


def row(text, still=None):
    r = Row(text)
    r.still = still
    return r


def pair(kind, a_at, b_at, group=None, what=None):
    """A row's stills. a_at, b_at: (seconds on that round's final, [(box, how)]) or None (the round has no such
    moment: a line it lacks); a box [x0, y0, x1, y1] in frame px, how "own" (the thing on that frame) or "other"
    (where the other round has it). group: rows with the same kind and group are the same change (what: it in
    words, for the sheet's title)."""
    return {"kind": kind, "a": a_at, "b": b_at, "group": group, "what": what}


def boxes(own, other):
    out = [(own, "own")] if own else []
    if other and (not own or max(abs(u - v) for u, v in zip(own, other)) >= SAME_PX):
        out.append((other, "other"))
    return out


def same_change(what):
    """A change's group: its words, when they name no line (a quote names one: a one-off)."""
    return what if what and '"' not in what else None


def rd(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def words(text):
    return re.sub(r"[^\w']+", " ", (text or "").lower()).strip()


def keyed(items, key):
    """{(key, n): item}, n counting the same key in time order (two lines both saying "Select Next.")."""
    seen, out = Counter(), {}
    for it in items:
        k = key(it)
        out[(k, seen[k])] = it
        seen[k] += 1
    return out


def short(text, n=70):
    text = " ".join((text or "").split())
    return text if len(text) <= n else text[:n - 3] + "..."


# --- one round ----------------------------------------------------------------------------------------------------

def strings(node):
    if isinstance(node, dict):
        for v in node.values():
            yield from strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v)
    elif isinstance(node, str):
        yield node


def approved_plan(job, body):
    """The approved review folder's edit_plan.json, found up the paths final_job.json names (the approved sequence's
    titles live in it), and taken only when its captions and marks are the body's: final_remotion.body_props keeps
    those as they are and drops the narration this compare keys on."""
    found = {d / "edit_plan.json" for s in strings(job) if re.match(r"[A-Za-z]:[\\/]", s) for d in Path(s).parents}
    for f in sorted((f for f in found if f.is_file()), key=lambda f: -len(f.parts)):   # the review folder's before
        plan = rd(f)                                                                    # the run's own
        if plan.get("durationInFrames") == body["durationInFrames"] and plan.get("marks") == body["marks"] and \
                (plan.get("captions") or {}).get("cues") == body["captions"]["cues"]:
            return f, plan
    return None, None


class Lines:
    """The narration lines in time order, each keyed by its words; anything else is placed against them."""

    def __init__(self, plan):
        ns = sorted(plan["narration"], key=lambda n: n["start"])
        self.n = [{"t0": n["start"], "t1": n["start"] + n["length"], "text": n.get("display_text") or n.get("text", ""),
                   "id": n.get("line_id")} for n in ns]
        for (k, i), n in keyed(self.n, lambda n: words(n["text"])).items():
            n["key"] = (k, i)

    def at(self, t):
        """(the line's key, "in", "before" or "after", t from the line's start): the line spoken at t, else the next
        one (the last, after the last). Items are matched on the key alone: a move just before a line in one round
        and just inside it in the other is the same move, a fraction of a second apart."""
        for n in self.n:
            if n["t0"] - 0.05 <= t <= n["t1"]:
                return n["key"], "in", t - n["t0"]
            if n["t0"] > t:
                return n["key"], "before", t - n["t0"]
        last = self.n[-1] if self.n else {"key": ("", 0), "t0": 0.0}
        return last["key"], "after", t - last["t0"]

    def by_key(self):
        return {n["key"]: n for n in self.n}


class Round:
    def __init__(self, folder, plan_path=None):
        self.dir = Path(folder)
        self.name = self.dir.name
        props = rd(self.dir / "final_props.json")
        self.fps = props["fps"]
        self.off = props["body"]["at"] / self.fps
        body = props["body"]["plan"]
        if plan_path:
            self.plan_path, plan = Path(plan_path), rd(plan_path)
        else:
            self.plan_path, plan = approved_plan(rd(self.dir / "final_job.json"), body)
            if plan is None:
                sys.exit(f"{self.dir}: no edit_plan.json up final_job.json's paths has this body's captions and "
                         "marks; name it with --plan-before / --plan-after")
        self.lines = Lines(plan)
        self.outro_at = (props["body"]["dur"] - round(OUTRO_FADE_S * self.fps)) / self.fps    # a main-body time
        self.layers = props["layers"]
        self.cues = body["captions"]["cues"]
        self.marks = (body.get("marks") or {}).get("layers") or []
        self.camera = [k for k in plan.get("camera") or [] if k["t"] >= 0]
        self.stage = rd(self.dir / "stage_plan.json") if (self.dir / "stage_plan.json").is_file() else {}
        ct = self.dir / "caption_titles.json"
        self.stage_cues = rd(ct)["cues"] if ct.is_file() else []
        # for the stills
        self.W, self.H = props.get("width", 1920), props.get("height", 1080)
        self.at = props["body"]["at"]
        self.n_frames = props.get("durationInFrames") or self.at + props["body"]["dur"]
        self.body_camera = [k for k in body.get("camera") or []]
        self.mark_look = (body.get("marks") or {}).get("style") or {}
        self.cap_layers = sorted((x for x in self.layers if x["track"] == "Caption titles"), key=lambda x: x["from"])

    def T(self, t):
        """A main-body time on this round's final."""
        return mmss(t + self.off)

    def stage_T(self, part, t):
        """A time on the intro's or the outro's clip, on this round's final (the intro is its first clip)."""
        return mmss(self.stage_F(part, t))

    # --- where things are on the final, for the stills

    def F(self, t):
        """A main-body time as seconds on this round's final."""
        return t + self.off

    def stage_F(self, part, t):
        return t if part == "intro" else self.off + self.outro_at + t

    def cue_box(self, cue):
        """(seconds on the final halfway through the body cue's time up, its box) from the Caption titles layer that
        draws it: the one at its from (within 2 frames) named as final_remotion names it (cue_layer_name), else the
        nearest there; the cue's own middle and no box when no layer is there."""
        f = self.at + round(cue["start"] * self.fps)
        want = cue_layer_name(cue.get("text") or "")
        near = [x for x in self.cap_layers if abs(x["from"] - f) <= 2]
        ly = next((x for x in near if x["name"] == want), near[0] if near else None)
        if ly is None:
            return self.F((cue["start"] + cue.get("end", cue["start"])) / 2), None
        return (ly["from"] + ly["dur"] // 2) / self.fps, layer_box(ly)

    def caption_box(self, t):
        """The box of the caption up at t (seconds on the final), or None."""
        f = math.floor(t * self.fps + 0.5)
        ly = next((x for x in self.cap_layers if x["from"] <= f < x["from"] + x["dur"]), None)
        return layer_box(ly) if ly else None

    def mark_box(self, m, t):
        """A mark's box on the frame at main-body time t: its source box through the body's camera there (the marks
        are drawn in the recording's space, under the camera: remotion/src/Marks.tsx), grown by what is drawn past
        its corners (half the stroke; an arrow's half head too), so the outline clears the ink."""
        x0, y0 = min(m["from"]["x"], m["to"]["x"]), min(m["from"]["y"], m["to"]["y"])
        x1, y1 = max(m["from"]["x"], m["to"]["x"]), max(m["from"]["y"], m["to"]["y"])
        p = cam.to_screen(self.body_camera, t, (x0, y0), self.W, self.H)
        q = cam.to_screen(self.body_camera, t, (x1, y1), self.W, self.H)
        s = cam.cam_at(self.body_camera, t, self.W, self.H)[0]
        g = (self.mark_look.get("stroke_px", 5) / 2 + (self.mark_look.get("head_px", 22) / 2 if m["kind"] == "arrow"
                                                       else 0)) * s
        return [p[0] - g, p[1] - g, q[0] + g, q[1] + g]

    def oval_box(self, spot):
        c = pip.corners(self.W, self.H).get(spot)
        return None if c is None else [c[0] - pip.OVAL_W / 2, c[1] - pip.OVAL_H / 2,
                                       c[0] + pip.OVAL_W / 2, c[1] + pip.OVAL_H / 2]

    def card_box(self, ly):
        """An overlay layer's box on the frame: the card's (cards/<id>.json, layer.box) in the overlays review folder
        whose overlay file this layer's frames were decoded from (final_remotion's Media.frames names them
        f/<sha256 of the file's path, 8 hex>_<its stem>/). None when it can't be found (a chapter card has no box)."""
        m = re.fullmatch(r"f/([0-9a-f]{8})_(.+?)/?", ly.get("src") or "")
        if not m:
            return None
        h, stem = m.groups()
        for f in self.dir.parent.glob(f"*/overlays/{glob.escape(stem)}.*"):
            if hashlib.sha256(str(f.resolve()).lower().encode("utf-8")).hexdigest()[:8] == h:
                try:
                    b = rd(f.parent.parent / "cards" / f"{ly['name'].split()[0]}.json")["layer"]["box"]
                    return [b["x"], b["y"], b["x"] + b["w"], b["y"] + b["h"]]
                except (OSError, KeyError, TypeError, ValueError):
                    return None
        return None

    def body_t(self, frame):
        return frame / self.fps - self.off

    def place(self, t):
        """Where t falls, in words: 'during "<line>"' or 'before "<line>"'."""
        k, how, _ = self.lines.at(t)
        n = self.lines.by_key().get(k)
        text = short(n["text"]) if n else ""
        return {"in": f'during "{text}"', "before": f'before "{text}"'}.get(how, "after the last line")


def cue_layer_name(text):
    """A caption title layer's name exactly as pipeline.edit.final_remotion.title_layers builds it: each line break a
    space, nothing else touched (a double space stays), the first 40 characters."""
    return "caption: " + text.replace("\n", " ")[:40]


def layer_box(ly):
    return [ly["at"][0], ly["at"][1], ly["at"][0] + ly["w"], ly["at"][1] + ly["h"]] if ly.get("at") else None


def when(a, ta, b, tb):
    """The after round's time, the before round's in brackets."""
    return f"{b.T(tb)} [{a.T(ta)}]"


def gap(a, b, ta, tb, start=True):
    """Main-body times (on a, on b) inside the gap between a thing's time on a (ta) and on b (tb), carried across by
    the line: the later start less GAP_S (start), where one round shows the thing and the other doesn't yet, or the
    earlier end plus GAP_S, where one does and the other doesn't any more; halfway when the gap is shorter."""
    A = counterpart(a, b, ta)                  # ta on b
    if A is None:
        return ta, tb
    eps = min(GAP_S, abs(A - tb) / 2)
    m = max(A, tb) - eps if start else min(A, tb) + eps
    back = counterpart(b, a, m)
    return (ta + (m - A) if back is None else back), m


def secs(d):
    return f"{abs(d):.1f} s {'later' if d > 0 else 'earlier'}"


# --- each kind ------------------------------------------------------------------------------------------------------

def align(a, b):
    """Pairs the lines only one round has by their line id (a reworded line) and gives the before round's the after
    round's key, so the marks, moves and stays in a reworded line are still matched. Returns the pairs."""
    ka, kb = a.lines.by_key(), b.lines.by_key()
    new = [kb[k] for k in kb if k not in ka]
    pairs = []
    for k in [k for k in ka if k not in kb]:
        twin = next((n for n in new if n["id"] and n["id"] == ka[k]["id"]), None)
        if twin:
            new.remove(twin)
            ka[k]["key"] = twin["key"]
            pairs.append((ka[k], twin))
    return pairs


def line_at(r, n):
    """A line's still: LINE_S in (its first caption up), the caption outlined."""
    if n is None:
        return None
    t = r.F(n["t0"] + min(LINE_S, (n["t1"] - n["t0"]) / 2))
    return t, boxes(r.caption_box(t), None)


def reworded_at(a, b, x, y):
    """A reworded line's stills: each round at the first caption of the line whose words the other's line lacks
    (halfway through its time up); a round whose captions the other has every one of, at the other's offset into the
    line (where it has moved on: Redshift's 01:44 line lost its last two sentences). Both at the line's start when
    the captions are the same."""
    def cues(r, n):
        return [c for c in r.cues if n["t0"] - 0.05 <= c["start"] < n["t1"]]
    ca, cb = cues(a, x), cues(b, y)
    ua = next((c for c in ca if words(c["text"]) not in {words(c["text"]) for c in cb}), None)
    ub = next((c for c in cb if words(c["text"]) not in {words(c["text"]) for c in ca}), None)
    if ua is None and ub is None:
        return line_at(a, x), line_at(b, y)

    def at(r, c, n, d):
        if c is not None:
            t, bx = r.cue_box(c)
            return t, boxes(bx, None)
        t = r.F(n["t0"] + d)
        return t, boxes(r.caption_box(t), None)
    mid = lambda c, n: (c["start"] + c.get("end", c["start"])) / 2 - n["t0"] if c else None   # noqa: E731
    return at(a, ua, x, mid(ub, y)), at(b, ub, y, mid(ua, x))


def lines(a, b, pairs):
    """The words: each reworded line, then the lines only one round has."""
    out = [(y["t0"], row(f'- {when(a, x["t0"], b, y["t0"])}  reworded: "{x["text"]}" → "{y["text"]}"',
                         pair("lines", *reworded_at(a, b, x, y)))) for x, y in pairs]
    ka, kb = a.lines.by_key(), b.lines.by_key()
    out += [(counterpart(a, b, ka[k]["t0"]) or ka[k]["t0"],
             row(f'- [{a.T(ka[k]["t0"])}]  dropped: "{ka[k]["text"]}"', pair("lines", line_at(a, ka[k]), None)))
            for k in ka if k not in kb]
    out += [(kb[k]["t0"], row(f'- {b.T(kb[k]["t0"])}  new: "{kb[k]["text"]}"', pair("lines", None, line_at(b, kb[k]))))
            for k in kb if k not in ka]
    return [r for _, r in sorted(out)]


def order(a, b, x, y, t="t0"):
    """A row's place: the after round's time, else the before round's carried onto the after round by its line."""
    if y:
        return y[t]
    c = counterpart(a, b, x[t])
    return x[t] if c is None else c


def cue_spot(c):
    return (c.get("pos") or {}).get("where", "bottom-centre")    # plan.ts: pos is optional (the default spot)


def stage_cue(r, c):
    """An intro or outro caption's still: halfway through its time up (its frames on the final), its box."""
    x = c.get("box")
    return ((c["start_frame"] + c["end_frame"]) // 2) / r.fps, ([x[0], x[1], x[0] + x[2], x[1] + x[3]] if x else None)


def captions(a, b):
    """Each caption by its own words: its spot in each round. A cue only one round has is a reworded line's."""
    ca = keyed(a.cues, lambda c: words(c["text"]))
    cb = keyed(b.cues, lambda c: words(c["text"]))
    rows, moves = [], Counter()
    for k in sorted(set(ca) & set(cb), key=lambda k: cb[k]["start"]):
        sa, sb = cue_spot(ca[k]), cue_spot(cb[k])
        if sa != sb:
            moves[(sa, sb)] += 1
            (ta, xa), (tb, xb) = a.cue_box(ca[k]), b.cue_box(cb[k])
            rows.append(row(f'- {when(a, ca[k]["start"], b, cb[k]["start"])}  {sa} → {sb}: "{short(cb[k]["text"])}"',
                            pair("captions", (ta, boxes(xa, xb)), (tb, boxes(xb, xa)), (sa, sb), f"{sa} → {sb}")))
    sa = keyed(a.stage_cues, lambda c: words(c["text"]))
    sb = keyed(b.stage_cues, lambda c: words(c["text"]))
    for k in sorted(set(sa) & set(sb), key=lambda k: sb[k]["start_frame"]):
        if sa[k].get("spot") != sb[k].get("spot"):
            x, y = sa[k].get("spot"), sb[k].get("spot")
            moves[(x, y)] += 1
            (ta, xa), (tb, xb) = stage_cue(a, sa[k]), stage_cue(b, sb[k])
            rows.append(row(f'- {mmss(sb[k]["start_frame"] / b.fps)} [{mmss(sa[k]["start_frame"] / a.fps)}]  the '
                            f'intro or outro: {x} → {y}: "{short(sb[k]["text"])}"',
                            pair("captions", (ta, boxes(xa, xb)), (tb, boxes(xb, xa)), ("stage", x, y),
                                 f"the intro's or outro's, {x} → {y}")))
    head = [f"{n} from {x} to {y}" for (x, y), n in moves.most_common()]
    only = (len(set(ca) - set(cb)) + len(set(sa) - set(sb)), len(set(cb) - set(ca)) + len(set(sb) - set(sa)))
    if any(only):
        head.append(f"{only[0]} cues only before and {only[1]} only after (reworded lines, under Lines)")
    return rows, sum(moves.values()), head


def stays(r):
    """The oval's stays as the viewer sees them, main-body times, in order: the Avatar box track's (each render's or
    the still's, the outro's carried one), and the two the stage's own clips draw on a HeyGen round (R237, R297): an
    intro render that carries the box's first stay (stage_plan.json intro_carries_first_stay, intro_render.carry:
    from the main body's first line to box_until_main_s, at the hand-over's intro spot) has no layer on the track, and
    an outro whose avatar opens in the oval (outro.avatar.start "box") draws the box from the outro's start until its
    first move, where the still's layer ran to that move. Without them, Redshift's r3c (the still) against r4b (the
    renders) listed the first stay as gone and the last as leaving 0.3 s early, on a round the viewer sees the same."""
    out = []
    for ly in sorted((x for x in r.layers if x["track"] == "Avatar box"), key=lambda x: x["from"]):
        m = SPOT.search(ly["name"])
        out.append({"spot": m.group(1) if m else "?", "t0": r.body_t(ly["from"]),
                    "t1": r.body_t(ly["from"] + ly["dur"])})
    sp = r.stage
    c = (sp.get("intro_render") or {}).get("carry") or {}
    if sp.get("intro_carries_first_stay") and c.get("box_until_main_s") is not None:
        spot = ((sp.get("pip") or {}).get("handover") or {}).get("intro_spot", "?")
        out.append({"spot": spot, "t0": c.get("main_from_s", 0.0), "t1": c["box_until_main_s"]})
    av = (sp.get("outro") or {}).get("avatar") or {}
    if out and av.get("start") == "box" and av.get("moves"):
        last = max(out, key=lambda s: s["t1"])
        if abs(last["t1"] - r.outro_at) < 0.5 / r.fps:                 # the track's stay ends where the outro starts
            last["t1"] = r.outro_at + min(m["at"] for m in av["moves"])
    return sorted(out, key=lambda s: s["t0"])


def stay_at(r, t):
    return next((s for s in stays(r) if s["t0"] <= t < s["t1"]), None)


def oval_at(r, t):
    s = stay_at(r, t)
    return f"{s['spot']} corner" if s else "off (voice only)"


def hold(s):
    """A stay's still: HOLD_S in, after its fade in (or halfway through a shorter one)."""
    return s["t0"] + min(HOLD_S, (s["t1"] - s["t0"]) / 2)


def oval_still(a, b, ta, tb, x, y, what=None):
    """The stills of a stay at (ta on a, tb on b): each frame's own stay at that time outlined, the other round's
    stay (x on a, y on b) dashed."""
    def at(r, t, mine, theirs):
        if t is None:
            return None
        s = stay_at(r, t)
        own = r.oval_box(s["spot"]) if s else None
        return r.F(t), boxes(own, r.oval_box(theirs["spot"]) if theirs else None) if own or theirs else []
    return pair("oval", at(a, ta, x, y), at(b, tb, y, x), same_change(what), what)


def counterpart(src, dst, t):
    """t on src's main body, at the same place against its line on dst's (None when dst lacks the line)."""
    k, _, d = src.lines.at(t)
    n = dst.lines.by_key().get(k)
    return None if n is None else n["t0"] + d


def oval(a, b):
    sa = keyed(stays(a), lambda s: a.lines.at(s["t0"])[0])
    sb = keyed(stays(b), lambda s: b.lines.at(s["t0"])[0])
    rows, n = [], 0
    for k in sorted(set(sa) | set(sb), key=lambda k: order(a, b, sa.get(k), sb.get(k))):
        x, y = sa.get(k), sb.get(k)
        if x and y:
            what = []
            if x["spot"] != y["spot"]:
                what.append(f"corner {x['spot']} → {y['spot']}")
            d0 = a.lines.at(x["t0"])[2] - b.lines.at(y["t0"])[2]
            if abs(d0) >= STAY_TOL_S:
                what.append(f"arrives {secs(-d0)}")
            ea, eb = a.lines.at(x["t1"]), b.lines.at(y["t1"])
            if ea[0] != eb[0]:
                what.append(f"now leaves {b.place(y['t1'])} (was {a.place(x['t1'])})")
            elif abs(ea[2] - eb[2]) >= STAY_TOL_S:
                what.append(f"leaves {secs(eb[2] - ea[2])}")
            if what:
                n += 1
                if x["spot"] != y["spot"]:                      # the corners, each stay a second in
                    ta, tb = hold(x), hold(y)
                elif what[-1].startswith(("now leaves", "leaves")):   # one round's oval gone, the other's still up
                    ta, tb = gap(a, b, x["t1"], y["t1"], start=False)
                else:                                            # one round's oval in, the other's not yet
                    ta, tb = gap(a, b, x["t0"], y["t0"])
                rows.append(row(f"- {when(a, x['t0'], b, y['t0'])} to {b.T(y['t1'])}  the {y['spot']} stay "
                                f"{b.place(y['t0'])}: " + "; ".join(what),
                                oval_still(a, b, ta, tb, x, y, "; ".join(what))))
        elif x:
            n += 1
            t = counterpart(a, b, x["t0"])
            there = f"; after, the oval is {oval_at(b, t)} there" if t is not None else ""
            ta = hold(x)
            rows.append(row(f"- [{a.T(x['t0'])} to {a.T(x['t1'])}]  a {x['spot']} stay {a.place(x['t0'])} is "
                            f"gone{there}", oval_still(a, b, ta, counterpart(a, b, ta), x, x)))
        else:
            n += 1
            t = counterpart(b, a, y["t0"])
            there = f"; before, the oval was {oval_at(a, t)} there" if t is not None else ""
            tb = hold(y)
            rows.append(row(f"- {b.T(y['t0'])} to {b.T(y['t1'])}  a new {y['spot']} stay {b.place(y['t0'])}{there}",
                            oval_still(a, b, counterpart(b, a, tb), tb, y, y)))
    ca, cb = Counter(s["spot"] for s in stays(a)), Counter(s["spot"] for s in stays(b))
    head = [f"{len(stays(a))} stays before ({', '.join(f'{v} {k}' for k, v in sorted(ca.items()))}), "
            f"{len(stays(b))} after ({', '.join(f'{v} {k}' for k, v in sorted(cb.items()))})"]
    return rows, n, head


def moves(r):
    """The camera's moves from the planner's own keys: from one key to the next where the view changes."""
    out = []
    for k0, k1 in zip(r.camera, r.camera[1:]):
        if (round(k0["s"], 3), round(k0["x"]), round(k0["y"])) != (round(k1["s"], 3), round(k1["x"]), round(k1["y"])):
            out.append({"t0": k0["t"], "t1": k1["t"], "s0": k0["s"], "s": k1["s"], "x": k1["x"], "y": k1["y"]})
    return out


def per_line(r, items, t):
    out = {}
    for it in items:
        out.setdefault(r.lines.at(it[t])[0], []).append(it)
    return out


def camera(a, b):
    ma, mb = per_line(a, moves(a), "t0"), per_line(b, moves(b), "t0")
    rows, n = [], 0
    zl = lambda ms: f"{len(ms)} move{'s' * (len(ms) != 1)} to " + ", ".join(f"{m['s']:.2f}x" for m in ms) if ms \
        else "no move"
    for k in sorted(set(ma) | set(mb), key=lambda k: order(a, b, (ma.get(k) or [None])[0], (mb.get(k) or [None])[0])):
        x, y = ma.get(k) or [], mb.get(k) or []
        at = when(a, x[0]["t0"], b, y[0]["t0"]) if x and y else b.T(y[0]["t0"]) if y else f"[{a.T(x[0]['t0'])}]"
        place = b.place(y[0]["t0"]) if y else a.place(x[0]["t0"])
        what, moment = [], None
        if len(x) != len(y) or [round(m["s"], 2) for m in x] != [round(m["s"], 2) for m in y]:
            what.append(f"{zl(x)} → {zl(y)}")
            ta = x[0]["t1"] + SETTLE_S if x else None          # each round's first move in the line, once it ends
            tb = y[0]["t1"] + SETTLE_S if y else None
            moment = (ta if ta is not None else counterpart(b, a, tb), tb if tb is not None else counterpart(a, b, ta))
        else:
            for p, q in zip(x, y):
                da, db = a.lines.at(p["t0"])[2], b.lines.at(q["t0"])[2]
                if abs(db - da) >= TOL_S:
                    what.append(f"the move to {q['s']:.2f}x starts {secs(db - da)}")
                    moment = moment or gap(a, b, p["t0"], q["t0"])  # one round on its way, the other not yet
                if abs(p["s"] - q["s"]) < 0.01 and ((p["x"] - q["x"]) ** 2 + (p["y"] - q["y"]) ** 2) ** 0.5 >= PAN_PX:
                    what.append(f"the move to {q['s']:.2f}x ends at ({round(q['x'])}, {round(q['y'])}), "
                                f"not ({round(p['x'])}, {round(p['y'])})")
                    moment = moment or (p["t1"] + SETTLE_S, q["t1"] + SETTLE_S)
        if what:
            n += 1
            w = "; ".join(what)
            rows.append(row(f"- {at}  {place}: " + w, pair(
                "camera", None if moment[0] is None else (a.F(moment[0]), []),
                None if moment[1] is None else (b.F(moment[1]), []), same_change(w), w)))
    head = [f"{len(moves(a))} moves before, {len(moves(b))} after"]
    return rows, n, head


def mark_box(m):
    return [m["from"]["x"], m["from"]["y"], m["to"]["x"], m["to"]["y"]]


def box_gap(p, q):
    return max(abs(u - v) for u, v in zip(mark_box(p), mark_box(q)))


def drawn(m):
    """A mark's still: MARK_HOLD_S after it is drawn, or halfway to its fade when that comes sooner."""
    return m["draw1"] + min(MARK_HOLD_S, max(0.0, (m.get("fade0", m["draw1"]) - m["draw1"]) / 2))


def mark_still(a, b, ta, tb, p, q, what=None):
    """The stills of a mark (p on a, q on b, either None when that round lacks it) at ta on a and tb on b: each
    frame's own mark outlined and the other's dashed, each through that frame's camera."""
    def at(r, t, mine, theirs):
        if t is None:
            return None
        return r.F(t), boxes(mine and r.mark_box(mine, t), theirs and r.mark_box(theirs, t))
    return pair("marks", at(a, ta, p, q), at(b, tb, q, p), same_change(what), what)


def marks(a, b):
    """Per line, each mark by kind and box: matched on the same kind and box, then the nearest box of its kind."""
    pa, pb = per_line(a, a.marks, "draw0"), per_line(b, b.marks, "draw0")
    rows, n = [], 0
    for k in sorted(set(pa) | set(pb), key=lambda k: order(a, b, (pa.get(k) or [None])[0], (pb.get(k) or [None])[0],
                                                              "draw0")):
        x, y = list(pa.get(k) or []), list(pb.get(k) or [])
        pairs = []
        for limit in (MARK_PX, MARK_NEAR_PX):
            for q in list(y):
                p = min((p for p in x if p["kind"] == q["kind"]), key=lambda p: box_gap(p, q), default=None)
                if p is not None and box_gap(p, q) < limit:
                    pairs.append((p, q))
                    x.remove(p)
                    y.remove(q)
        for p, q in pairs:
            what = []
            if box_gap(p, q) >= MARK_PX:
                what.append(f"its box {box(mark_box(p))} → {box(mark_box(q))}")
                ta, tb = drawn(p), drawn(q)                      # each once drawn
            da, db = a.lines.at(p["draw0"])[2], b.lines.at(q["draw0"])[2]
            if abs(db - da) >= TOL_S:
                what.append(f"drawn {secs(db - da)}")
                if len(what) == 1:
                    ta, tb = gap(a, b, p["draw0"], q["draw0"])  # one round's drawing, the other's not yet
            if what:
                n += 1
                w = "; ".join(what)
                rows.append(row(f"- {when(a, p['draw0'], b, q['draw0'])}  the {q['kind']} {b.place(q['draw0'])}: " + w,
                                mark_still(a, b, ta, tb, p, q, w)))
        for p in x:
            n += 1
            ta = drawn(p)
            rows.append(row(f"- [{a.T(p['draw0'])}]  a {p['kind']} around {box(mark_box(p))} {a.place(p['draw0'])} "
                            f"is gone", mark_still(a, b, ta, counterpart(a, b, ta), p, None)))
        for q in y:
            n += 1
            tb = drawn(q)
            rows.append(row(f"- {b.T(q['draw0'])}  a new {q['kind']} around {box(mark_box(q))} {b.place(q['draw0'])}",
                            mark_still(a, b, counterpart(b, a, tb), tb, None, q)))
    head = [f"{len(a.marks)} marks before, {len(b.marks)} after"]
    return rows, n, head


def cards(r):
    """The overlays the final draws (the approved round's picks), by their id (the name's first word)."""
    out = {}
    for ly in r.layers:
        if ly["track"].startswith("Review:"):
            out[ly["name"].split()[0]] = {"name": ly["name"], "t0": r.body_t(ly["from"]),
                                          "t1": r.body_t(ly["from"] + ly["dur"]), "box": r.card_box(ly)}
    return out


def card_still(a, b, ta, tb, x, y):
    """The stills of an overlay (x on a, y on b, either None) at ta on a and tb on b: its card's box, each round's own
    outlined, the other's dashed."""
    xa, xb = x and x["box"], y and y["box"]
    return pair("overlays", None if ta is None else (a.F(ta), boxes(xa, xb)),
                None if tb is None else (b.F(tb), boxes(xb, xa)))


def overlays(a, b):
    ca, cb = cards(a), cards(b)
    rows = []
    for k in sorted(set(ca) | set(cb), key=lambda k: order(a, b, ca.get(k), cb.get(k))):
        x, y = ca.get(k), cb.get(k)
        if x and y:
            what = []
            la, lb = a.lines.at(x["t0"]), b.lines.at(y["t0"])
            if la[0] != lb[0]:
                what.append(f"now starts {b.place(y['t0'])} (was {a.place(x['t0'])})")
            elif abs(lb[2] - la[2]) >= TOL_S:
                what.append(f"starts {secs(lb[2] - la[2])}")
            d = (y["t1"] - y["t0"]) - (x["t1"] - x["t0"])
            if abs(d) >= TOL_S:
                what.append(f"{abs(d):.1f} s {'longer' if d > 0 else 'shorter'}")
            if what:
                if what[0].startswith("now starts"):         # each a second in, in its own line
                    ta, tb = hold(x), hold(y)
                elif what[0].startswith("starts"):           # one round's card up, the other's not yet
                    ta, tb = gap(a, b, x["t0"], y["t0"])
                else:                                        # one round's card gone, the other's still up
                    ta, tb = gap(a, b, x["t1"], y["t1"], start=False)
                rows.append(row(f"- {when(a, x['t0'], b, y['t0'])}  {short(y['name'])}: " + "; ".join(what),
                                card_still(a, b, ta, tb, x, y)))
        elif x:
            ta = hold(x)
            rows.append(row(f"- [{a.T(x['t0'])}]  gone: {short(x['name'])}",
                            card_still(a, b, ta, counterpart(a, b, ta), x, None)))
        else:
            tb = hold(y)
            rows.append(row(f"- {b.T(y['t0'])}  new: {short(y['name'])}, {b.place(y['t0'])}",
                            card_still(a, b, counterpart(b, a, tb), tb, None, y)))
    return rows


def leaves(node, path=""):
    if isinstance(node, dict):
        for k, v in node.items():
            yield from leaves(v, f"{path}.{k}" if path else k)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from leaves(v, f"{path}[{i}]")
    else:
        yield path, node


def bookends_raw(a, b):
    """--raw: the intro's and outro's stage (stage_plan.json) value by value, but not file paths, the *_tails copies
    or the pip folder's name and length. (rows, count, head)"""
    def keep(path, v):
        return not (path.split(".")[0].endswith("_tails") or path in ("pip.dir", "pip.frames") or
                    (isinstance(v, str) and re.search(r"[\\/]", v)))
    la = {p: v for p, v in leaves(a.stage) if keep(p, v)}
    lb = {p: v for p, v in leaves(b.stage) if keep(p, v)}
    rows = []
    for p in sorted(set(la) | set(lb)):
        x, y = la.get(p), lb.get(p)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)) and abs(x - y) < 0.01:
            continue
        if x != y:
            rows.append(f"- {p}: {x} → {y}")
    return rows, len(rows), ["every value of stage_plan.json (--raw)"]


def anchor(sp, part):
    """Where the avatar's line starts on the intro's or the outro's clip: its render's voice_at_s less the clip's trim
    (avatar.trimBeforeS, the clip starting that far into the render; the stills' rounds wrote no outro_trim_s). None
    when the stage plan doesn't say."""
    g = sp.get(f"{part}_render") or {}
    trim = ((sp.get(part) or {}).get("avatar") or {}).get("trimBeforeS", sp.get(f"{part}_trim_s"))
    return None if g.get("voice_at_s") is None or trim is None else g["voice_at_s"] - trim


def picture(g):
    """The avatar as the viewer meets it: the still picture, or the render's engine and where it was made."""
    if not g:
        return None
    if "still" in (g.get("engine"), g.get("source")):
        return "the still"
    return f"the {g.get('engine')} render" + (f" ({g['source']})" if g.get("source") else "")


def stage_items(sp, part):
    """What a viewer meets on the intro's or the outro's stage, {key: (what, clip seconds, {facet: (kind, value)})}:
    the avatar (its picture, its line's clip, the left third's pose), each of its moves, the series card, each pop-up
    (R294's asides), the roadmap or recap card and each row, the Part 1 card, the call to action (the subscribe
    animation or clip, the url write-on). A facet's kind: "line", a time on the clip compared against the avatar's
    line (each is timed on his words, or on the nest that follows them); "time", as it is (the series card's seconds
    from the start, a length); "px", a place within PAN_PX; "is" and "flag", as they are. Not compared: check frames,
    sounds (each item's own), the clips' lengths and trims, the derived times and transients, the oval's spot and
    person_x (the oval's stays are under The oval), the avatar's exit (the end of the box's first stay, there too)."""
    p, out = sp.get(part) or {}, {}
    g, av = sp.get(f"{part}_render") or {}, (sp.get(part) or {}).get("avatar") or {}
    q = av.get("quick") or {}
    if g or av:
        out[("avatar",)] = ("the avatar", 0.0, {"picture": ("is", picture(g)),
                                                "its line voiced again": ("flag", g.get("audio_key")),
                                                "the left third's place": ("px", (q.get("leftX"),)),
                                                "the left third's scale": ("is", q.get("leftScale"))})
    seen = Counter()
    for m in sorted(av.get("moves") or [], key=lambda m: m["at"]):
        out[("move", m["to"], seen[m["to"]])] = (MOVES.get(m["to"], f"the move to {m['to']}"), m["at"],
                                                 {"start": ("line", m["at"]), "length": ("time", m.get("dur"))})
        seen[m["to"]] += 1
    s = p.get("series")
    if s:
        out[("series",)] = ("the series card", s.get("t0", 0.0), {
            "look": ("is", f"{s.get('composition')} {s.get('variant')}"),
            "words": ("is", " / ".join([s.get("title", "")] + list(s.get("lines") or []))),
            "in": ("time", s.get("t0")), "out": ("time", s.get("t1"))})
    seen = Counter()
    for x in sorted(p.get("asides") or [], key=lambda x: x["t0"]):
        out[("aside", x["icon"], seen[x["icon"]])] = (f"the {x['icon']} pop-up", x["t0"], {
            "in": ("line", x["t0"]), "out": ("line", x.get("t1")), "place": ("px", (x.get("cx"), x.get("cy"))),
            "size": ("px", (x.get("size"),)), "look": ("is", x.get("variant")),
            # Fable's M2 (R108, 2026-11-04): what a pop-up shows, so a span render sees a changed table, fill or mark
            "content": ("is", " | ".join(f"{k}={x[k]}" for k in ("mark", "fillS", "years", "table", "term", "meaning",
                                                                "rows", "op") if x.get(k) is not None) or None)})
        seen[x["icon"]] += 1
    c = p.get("card")
    if c:
        f = {"in": ("line", c.get("t0")), "look": ("is", c.get("variant"))}
        if c.get("expand"):
            f["its growth into the Part 1 card"] = ("line", c["expand"].get("at"))
        out[("card",)] = ("the roadmap card" if part == "intro" else "the recap card", c.get("t0", 0.0), f)
        seen = Counter()
        for row in c.get("rows") or []:
            out[("row", row["text"], seen[row["text"]])] = (f'the row "{row["text"]}"', row.get("tick", row.get("at")),
                                                            {"in": ("line", row.get("at")), "tick": ("line", row.get("tick")),
                                                             "level": ("is", row.get("level"))})
            seen[row["text"]] += 1
    ch = p.get("chapter")
    if ch:
        out[("chapter",)] = ("the chapter card", ch.get("t0", 0.0), {
            "words": ("is", f"{ch.get('kicker', '')}: {ch.get('title', '')}"), "look": ("is", ch.get("variant")),
            "in": ("line", ch.get("t0"))})
    if part == "outro":
        a, cta = p.get("subscribeAnim"), sp.get("cta") or {}
        sub, url = cta.get("subscribe") or {}, cta.get("url") or {}
        if a:
            out[("subscribe",)] = ("the subscribe animation", a.get("t0", 0.0), {
                "look": ("is", a.get("variant")), "words": ("is", a.get("text")), "in": ("line", a.get("t0")),
                "the bell": ("line", a.get("bell")), "the thumb": ("line", a.get("thumb")), "out": ("line", a.get("t1"))})
        elif sub:                                       # R232's QuickArch03 clip, placed against the words
            out[("subscribe",)] = ("the subscribe clip", sub.get("t0", 0.0), {"in": ("line", sub.get("t0")),
                                                                               "length": ("time", sub.get("s"))})
        if url:
            out[("url",)] = ("the url write-on", url.get("t0", 0.0), {"in": ("line", url.get("t0")),
                                                                      "out": ("line", url.get("t1"))})
    return out


def aside_box(item):
    """A pop-up's box on the stage's frame (its centre and size), or None for anything else."""
    place, size = item[2].get("place", (None, None))[1], item[2].get("size", (None, None))[1]
    if not place or not size or None in place + size:
        return None
    (cx, cy), (s,) = place, size
    return [cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2]


def facet(name, kind, p, q, va, vb):
    """One facet's change in words, or None: a "line" time against each round's line start (va, vb) by TOL_S, a
    "time" by TOL_S, a "px" place by PAN_PX, anything else when it differs."""
    if p == q:
        return None
    if p is None or q is None or (kind == "px" and None in p + q):
        return f"{name} {p} → {q}" if kind != "flag" else name
    if kind == "line":
        d = (q - vb) - (p - va)
        return f"{name} {secs(d)}" if abs(d) >= TOL_S else None
    if kind == "time":
        return f"{name} {secs(q - p)}" if abs(q - p) >= TOL_S else None
    if kind == "px":
        return f"{name} {list(p)} → {list(q)}" if max(abs(u - v) for u, v in zip(p, q)) >= PAN_PX else None
    if kind == "flag":
        return name
    return f"{name}: {p} → {q}"


def bookends(a, b):
    """The intro's and outro's stage by kind (stage_items), as a viewer would notice it, like the rest: an item is
    matched by what it is (a row by its words, a pop-up by its icon, a move by where it goes), and its times are
    taken against the avatar's line (anchor), so a render that opens his mouth 0.4 s later moves nothing that follows
    his words. Fable's M4: the value-by-value diff (--raw) listed 101 changes for Redshift's r3c against r4b, a round
    David approved with no notes (check frames, derived times, flags), where the viewer sees the avatar's picture
    change and nothing else. The line's own start is listed when it moves by TOL_S or more. (rows, count, head)"""
    rows, head = [], []
    for part in ("intro", "outro"):
        ia, ib = stage_items(a.stage, part), stage_items(b.stage, part)
        va, vb = anchor(a.stage, part), anchor(b.stage, part)

        def st(ta, tb, x=None, y=None):     # clip seconds on each round (or None) -> the row's stills
            xa, xb = x and aside_box(x), y and aside_box(y)
            return pair("intro and outro", None if ta is None else (a.stage_F(part, ta), boxes(xa, xb)),
                        None if tb is None else (b.stage_F(part, tb), boxes(xb, xa)))

        def seen(item, v):                  # where an item shows: the avatar speaking, anything else LINE_S in
            return (v or 0.0) + LINE_S if item[2].get("picture") else item[1] + LINE_S
        if va is not None and vb is not None:
            head.append(f"the {part}'s line starts at {b.stage_T(part, vb)} [{a.stage_T(part, va)}]")
            if abs(vb - va) >= TOL_S:                       # one round speaking, the other not yet
                rows.append((part, vb, row(f"- {b.stage_T(part, vb)} [{a.stage_T(part, va)}]  the {part}: the "
                                           f"avatar's line starts {secs(vb - va)}",
                                           st(min(va, vb) + GAP_S, min(va, vb) + GAP_S))))
        else:
            va = vb = 0.0
        for k in set(ia) | set(ib):
            x, y = ia.get(k), ib.get(k)
            if x and y:
                what = [w for f, (kind, q) in y[2].items()
                        for w in [facet(f, kind, x[2].get(f, (kind, None))[1], q, va, vb)] if w]
                what += [facet(f, kind, p, None, va, vb) for f, (kind, p) in x[2].items() if f not in y[2]]
                if what:
                    rows.append((part, y[1] - vb, row(f"- {b.stage_T(part, y[1])} [{a.stage_T(part, x[1])}]  the "
                                                      f"{part}: {y[0]}: " + "; ".join(what),
                                                      st(seen(x, va), seen(y, vb), x, y))))
            elif x:
                rows.append((part, x[1] - va, row(f"- [{a.stage_T(part, x[1])}]  the {part}: {x[0]} is gone",
                                                  st(seen(x, va), seen(x, va) - va + vb, x, None))))
            else:
                rows.append((part, y[1] - vb, row(f"- {b.stage_T(part, y[1])}  the {part}: {y[0]} is new",
                                                  st(seen(y, vb) - vb + va, seen(y, vb), None, y))))
    rows.sort(key=lambda r: (r[0] != "intro", r[1]))
    return [r for _, _, r in rows], len(rows), (["; ".join(head) + " (each time below is taken against it, the "
                                                 "series card's on the clock)"] if head else [])


# --- the report -----------------------------------------------------------------------------------------------------

def compare(a, b, raw=False):
    """(markdown lines, {kind: count of changes}). raw: the intro and outro value by value (bookends_raw)."""
    out = [f"# What changed from {a.name} to {b.name}, by kind\n",
           f"Every item is matched by the line it falls in (a caption by its own words), not by its time. Times are "
           f"MM:SS.s on {b.name}'s final, {a.name}'s in brackets. Plans: `{a.plan_path}`, `{b.plan_path}`.\n"]
    counts = {}
    rows = lines(a, b, align(a, b))
    counts["lines"] = len(rows)
    out += ["## Lines (the words)\n"] + (rows or ["No change."]) + [""]
    for kind, title, fn in (("captions", "Captions (each cue's spot)", captions),
                            ("oval", "The oval (its stays and corners)", oval),
                            ("camera", "Camera (its moves and zoom levels, per line)", camera),
                            ("marks", "Marks (kind and box, per line)", marks)):
        rows, n, head = fn(a, b)
        counts[kind] = n
        out += [f"## {title}\n"] + (["; ".join(head) + ".\n"] if head else []) + (rows or ["No change."]) + [""]
    rows = overlays(a, b)
    counts["overlays"] = len(rows)
    out += ["## Overlays\n"] + (rows or ["No change."]) + [""]
    rows, n, head = (bookends_raw if raw else bookends)(a, b)
    counts["intro and outro"] = n
    out += ["## The intro and outro (" + ("stage_plan.json, every value" if raw else "the stage, by kind") + ")\n"]
    out += (["; ".join(head) + ".\n"] if head else []) + (rows or ["No change."]) + [""]
    out.insert(2, "**Changes:** " + ", ".join(f"{k} {v}" for k, v in counts.items()) + "\n")
    return out, counts


# --- the stills -----------------------------------------------------------------------------------------------------

def final_video(folder):
    """(the final's video, None), or (None, why not): a Remotion final's *_final_remotion.mp4, else a Premiere final's
    H.264 export of its "<run> final" sequence (pipeline.edit.ppro.exports; refused when the project was saved since,
    as it would show the old edit)."""
    folder = Path(folder)
    mp4 = sorted(folder.glob("*_final_remotion.mp4"))
    if mp4:
        return mp4[0], None
    prproj = sorted(folder.glob("*_final.prproj"))
    if not prproj:
        return None, "no *_final_remotion.mp4 and no Premiere project in its folder"
    try:
        from pipeline.edit.ppro import exports
        ex = exports.Exports(prproj[0])
        names = ex.names()
        seq = ex.seq(next((n for n in names if n.endswith(" final")), names[0]))
        if seq.mp4 is None:
            return None, "its Premiere export has no H.264"
        return seq.mp4, None
    except Exception as e:                      # no exports, stale, deleted: the text stands without stills
        return None, f"its Premiere export: {str(e).splitlines()[0][:200]}"


def grab(video, t, fps, size, n_frames):
    """(the final's frame at t seconds, full size, as an RGB PIL image, or None; its frame number): the nearest
    frame, k = floor(t * fps + 0.5) (JS Math.round, as Remotion and exports.Seq place it), seeking to half a frame
    before it so the first frame decoded is k. Read as BT.709 limited range: Remotion's finals are tagged so, and
    Premiere's exports are that, untagged."""
    from PIL import Image
    w, h = size
    k = min(max(int(math.floor(t * fps + 0.5)), 0), n_frames - 1)
    ss = ["-ss", f"{(k - 0.5) / fps:.6f}"] if k > 0 else []
    vf = (f"scale={w}:{h}:in_color_matrix=bt709:in_range=tv:out_range=pc:flags=bicubic+accurate_rnd+full_chroma_int,"
          "format=rgb24")
    p = subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin", *ss, "-i", str(video), "-frames:v", "1", "-an",
                        "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    if p.returncode or len(p.stdout) < w * h * 3:
        return None, k
    return Image.frombytes("RGB", (w, h), p.stdout[:w * h * 3]), k


def padded(b, size, pad=PAD_PX):
    """An outline's rectangle: the box grown by pad, kept on the frame, whole px."""
    w, h = size
    return [max(0, math.floor(b[0] - pad)), max(0, math.floor(b[1] - pad)),
            min(w - 1, math.ceil(b[2] + pad)), min(h - 1, math.ceil(b[3] + pad))]


def outline(img, bxs, width=LINE_PX):
    """Draw each box on the full-size frame: "own" solid magenta, "other" dashed, both with a black edge; a dashed
    line never crosses the frame's own thing (a caption that moved a little would be struck through)."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    own = [padded(b, img.size) for b, how in bxs if how == "own"]
    base = img.copy() if own and len(own) < len(bxs) else None
    for b, how in sorted(bxs, key=lambda x: x[1] == "own"):     # the dashed first, then the own over them
        r = padded(b, img.size)
        if r[2] < r[0] or r[3] < r[1]:                          # wholly off the frame: a close shot left it out of view
            continue
        if how == "own":
            if base is not None:                                   # put back what the dashes drew inside it
                img.paste(base.crop((r[0], r[1], r[2] + 1, r[3] + 1)), (r[0], r[1]))
            d.rectangle([r[0] - 2, r[1] - 2, r[2] + 2, r[3] + 2], outline=EDGE, width=width + 4)
            d.rectangle(r, outline=INK, width=width)
            continue
        dash, space = 6 * width, 4 * width
        for (x0, y0), (x1, y1) in (((r[0], r[1]), (r[2], r[1])), ((r[0], r[3]), (r[2], r[3])),
                                   ((r[0], r[1]), (r[0], r[3])), ((r[2], r[1]), (r[2], r[3]))):
            n = max(abs(x1 - x0), abs(y1 - y0))
            for s in range(0, n + 1, dash + space):
                e = min(n, s + dash)
                p = (x0 + (x1 - x0) * s / max(n, 1), y0 + (y1 - y0) * s / max(n, 1))
                q = (x0 + (x1 - x0) * e / max(n, 1), y0 + (y1 - y0) * e / max(n, 1))
                d.line([p, q], fill=EDGE, width=width + 4)
                d.line([p, q], fill=INK, width=width)


def font(size, bold=False):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(f"C:/Windows/Fonts/{'arialbd' if bold else 'arial'}.ttf", size)
    except OSError:
        return ImageFont.load_default(size)


def wrap(text, f, width, most=3):
    out, line = [], ""
    for w in text.split():
        t = f"{line} {w}".strip()
        if not line or f.getlength(t) <= width:
            line = t
        else:
            out.append(line)
            line = w
    out += [line] if line else []
    if len(out) > most:
        out = out[:most]
        while out[-1] and f.getlength(out[-1] + " …") > width:
            out[-1] = out[-1].rsplit(" ", 1)[0] if " " in out[-1] else out[-1][:-1]
        out[-1] += " …"
    return out


def times_of(r):
    """A row's times, as the report gives them ("08:17.7 [08:24.9]")."""
    return r[2:].partition("  ")[0]


def words_of(r):
    """A row's words after its times."""
    return r[2:].partition("  ")[2]


def plan_sheets(rows):
    """[(rows shown, rows like them)] in report order: the same change (kind and group) GROUP_MIN times or more is one
    sheet, where its first row is, of EXAMPLES spread from its first to its last, the rest "like these"; every other
    row its own sheet."""
    key = [(r.still["kind"], r.still["group"]) if r.still.get("group") is not None else (r.still["kind"], "one", i)
           for i, r in enumerate(rows)]
    groups = {}
    for k, r in zip(key, rows):
        groups.setdefault(k, []).append(r)
    out, done = [], set()
    for k, r in zip(key, rows):
        rs = groups[k]
        if len(rs) < GROUP_MIN:
            out.append(([r], []))
        elif k not in done:
            done.add(k)
            pick = sorted({round(j * (len(rs) - 1) / max(EXAMPLES - 1, 1)) for j in range(EXAMPLES)})
            out.append(([rs[j] for j in pick], [x for j, x in enumerate(rs) if j not in pick]))
    return out


def sheet_title(shown, rest):
    s = shown[0].still
    noun = KIND_NOUN.get(s["kind"], s["kind"])
    if not rest and len(shown) == 1:
        return f"{noun}: {words_of(shown[0])}"
    n = len(shown) + len(rest)
    return (f"{noun}: {s.get('what') or words_of(shown[0])}, {n} times. {len(shown)} shown; {len(rest)} more like these "
            f"at " + ", ".join(times_of(r).split(" [")[0] for r in rest) + " (each in the report)")


def panel(size, text):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", size, (96, 96, 96))
    f = font(max(18, size[1] // 16), True)
    d = ImageDraw.Draw(img)
    w = f.getlength(text)
    d.text(((size[0] - w) / 2, size[1] / 2 - f.size / 2), text, font=f, fill=(235, 235, 235))
    return img


def make_sheet(path, title, shown, a, b, videos, frames_dir):
    """One contact sheet: the title, then per row its pair, before left and after right, each headed BEFORE/AFTER, the
    round and the frame's time on its final; each frame full size (outlined) in frames_dir. Returns the full-size
    files [(before, after)] (None where a side has no frame)."""
    from PIL import Image, ImageDraw
    fw = ONE_W if len(shown) == 1 else GROUP_W
    fh = round(fw * a.H / a.W)
    ft, fl, fg, fn = font(26, True), font(22), font(21, True), font(21)
    tl = wrap(title, ft, SHEET_W - 2 * MARGIN)
    labels = [wrap(words_of(r), fl, SHEET_W - 2 * MARGIN, 1) if len(shown) > 1 else [] for r in shown]
    lh_t, lh_l, lh_g = 32, 28, 28
    H = MARGIN + len(tl) * lh_t + 4 + sum(len(lb) * lh_l + lh_g + fh + MARGIN for lb in labels) + MARGIN // 2
    sheet = Image.new("RGB", (SHEET_W, H), (255, 255, 255))
    d = ImageDraw.Draw(sheet)
    y = MARGIN
    for t in tl:
        d.text((MARGIN, y), t, font=ft, fill=(0, 0, 0))
        y += lh_t
    x0 = (SHEET_W - 2 * fw - GUTTER) // 2
    files = []
    for j, (r, lb) in enumerate(zip(shown, labels)):
        y += 4 if j == 0 else 0
        for t in lb:
            d.text((x0, y), t, font=fl, fill=(40, 40, 40))
            y += lh_l
        got = []
        for side, (rnd, at, x) in enumerate(((a, r.still["a"], x0), (b, r.still["b"], x0 + fw + GUTTER))):
            video, why = videos[side]
            head, colour = ("BEFORE", (150, 60, 0)) if side == 0 else ("AFTER", (0, 90, 170))
            img, k, f = None, None, None
            if video is None:
                pic = panel((fw, fh), "no video for stills")
            elif at is None:
                pic = panel((fw, fh), "no such moment in this round")
            else:
                img, k = grab(video, at[0], rnd.fps, (rnd.W, rnd.H), rnd.n_frames)
                if img is None:
                    pic = panel((fw, fh), "no frame there")
                else:
                    outline(img, at[1])
                    f = frames_dir / f"{path.stem}_{j + 1}_{head.lower()}.jpg"
                    img.save(f, quality=JPEG_Q)
                    pic = img.resize((fw, fh), Image.Resampling.LANCZOS)
            d.text((x, y), head, font=fg, fill=colour)
            tag = f"  {rnd.name}  " + (mmss(k / rnd.fps) if k is not None else "")
            d.text((x + fg.getlength(head), y), tag, font=fn, fill=(0, 0, 0))
            sheet.paste(pic, (x, y + lh_g))
            got.append(f)
        files.append(tuple(got))
        y += lh_g + fh + MARGIN
    sheet.save(path)
    return files


def add_stills(md, a, b, folder, link=None):
    """The before-and-after stills of every row that has them (Row.still), on contact sheets in folder: each row is
    linked to its sheet, a note on the stills goes under the counts, and a list of the sheets ends the report. link:
    the folder as the report links it (its name: the report sits beside it). Returns the new markdown lines."""
    folder = Path(folder)
    link = link or quote(folder.name)
    rows = [r for r in md if isinstance(r, Row) and r.still]
    videos = [final_video(r.dir) for r in (a, b)]
    lacking = [f"{r.name} ({why})" for r, (v, why) in zip((a, b), videos) if v is None]
    note = ("**Stills:** before left, after right; outlined in magenta, solid: the thing on that frame, dashed: where "
            "the other round has it. Each frame's time is on its own final.")
    if lacking:
        note += " No video for stills: " + "; ".join(lacking) + "."
    if not rows:
        return md[:3] + [note + " Nothing changed to show.\n"] + md[3:]
    if all(v is None for v, _ in videos):
        return md[:3] + [note + " The changes are listed without stills.\n"] + md[3:]
    (folder / "frames").mkdir(parents=True, exist_ok=True)
    plans = plan_sheets(rows)
    names = [f"{i:02d}_{re.sub(r'[^a-z0-9]+', '_', shown[0].still['kind'])}.png"
             for i, (shown, _) in enumerate(plans, 1)]
    with ThreadPoolExecutor(4) as pool:          # each frame is an ffmpeg seek; four sheets at once
        made = list(pool.map(lambda p: make_sheet(folder / p[1], sheet_title(*p[0]), p[0][0], a, b, videos,
                                                  folder / "frames"), zip(plans, names)))
    links, index = {}, ["## Stills\n", f"Sheets in `{folder}`; full-size frames, outlined, in its `frames/`.\n"]
    for (shown, rest), name, files in zip(plans, names, made):
        for r in shown:
            links[id(r)] = f"[stills]({link}/{name})"
        for r in rest:
            links[id(r)] = f"[like these]({link}/{name})"
        full = "; ".join(", ".join(f"[{side}]({link}/frames/{quote(f.name)})" for side, f in zip(("before", "after"),
                                                                                                 fs) if f)
                         for fs in files if any(fs))
        index.append(f"- [{name}]({link}/{name}): {sheet_title(shown, rest)}" + (f". Full size: {full}" if full else ""))
    out = [f"{line}  {links[id(line)]}" if id(line) in links else line for line in md]
    return out[:3] + [note + f" {len(plans)} sheets, in `{folder}`.\n"] + out[3:] + index + [""]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--out")
    ap.add_argument("--plan-before")
    ap.add_argument("--plan-after")
    ap.add_argument("--raw", action="store_true", help="the intro and outro value by value, not by kind")
    ap.add_argument("--no-stills", action="store_true", help="the text only (R313 item 1 asks for the stills)")
    a = ap.parse_args(argv)
    before, after = Round(a.before, a.plan_before), Round(a.after, a.plan_after)
    md, counts = compare(before, after, a.raw)
    if a.out:
        out = Path(a.out)
        if not a.no_stills:
            md = add_stills(md, before, after, out.parent / f"{out.stem}_stills")
        out.write_text("\n".join(md) + "\n", encoding="utf-8")
        print(f"{a.out}: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    else:
        sys.stdout.write("\n".join(md) + "\n")
        if not a.no_stills:
            print("(no stills: they go beside a report written with --out)", file=sys.stderr)
    return counts


if __name__ == "__main__":
    main()
