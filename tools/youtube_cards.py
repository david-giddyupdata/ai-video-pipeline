"""R669 (David, 2026-12-04): YouTube cards. A playlist card at each line that points to the playlist or to something
added in an earlier video, timed where YouTube's card teaser, top right, covers nothing.

    python -X utf8 tools/youtube_cards.py <exercise> <final folder> [--dry]

<final folder>: the delivered final's folder, runs/<run>/final_remotion_rN (its final_props.json is the final's plan:
the main body's plan and where it sits, every caption box, the presenter's ovals, the overlays and cards).

The lines: each narration line of the main body that matches POINT ("the ... playlist", "an earlier video", "earlier
ones in this series", ...). The builds-on line (R657: "This video builds on ...") comes first; then the rest in time
order; at most MAX_CARDS (YouTube's limit), and none within TEASER_S of a card already placed (two teasers would meet).

The time: from the caption cue where the pointing words start, to the line's end, the first whole second (YouTube
Studio takes m:ss) from which the top right REGION (25% x 20% of the frame) stays clear for TEASER_S: no mark there
(a box, an arrow, a highlight's lit box, each where the camera puts it), no caption, no oval, no overlay or card. Failing
that, the first such second within AFTER_S after the line (`note` says so); then the first second in the line that is
clear at all (`clear_s` says for how long); then the cue's own second. A card with a `note` names what was in the way
(`blocked`). Times are on the final (the main body's time plus where it is nested).

Lines that may point back but may mean earlier in the same video (MAYBE: "the analysis from earlier") get no card:
they are listed under "maybe" with their time, for the dispatcher. A final from another exercise's run (its run id not
starting with the exercise's run_prefix), or an exercise with no folder, is refused before any work (check_pair).

Writes exercises/<ex>/youtube_cards.json: {"cards": [{"time_s", "studio", "playlist", "step", "why", "words",
"clear_s", ...}], "maybe": [...], ...}. The cards go on in YouTube Studio at upload (R669; not made here).
"""
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.edit import camera as cam  # noqa: E402

W, H = 1920, 1080
REGION = (W * 0.75, 0.0, float(W), H * 0.20)   # R669: the top right 25% x 20% (YouTube's card teaser)
TEASER_S = 5.0          # the teaser shows a few seconds; the region must stay clear this long from the card's time
MAX_CARDS = 5           # YouTube's limit per video
AFTER_S = 10.0          # no clear moment in the line: the first within this after it (flagged)
MARK_PAD_PX = 24        # a mark's stroke, an arrow's head, beyond its two points (screen px)
FRAME_STEP = 5          # a frames layer's alpha box: every 5th frame (and its last)
SKIP_TRACKS = ("Approved sequence and logo", "Cityscape")   # the body's own picture and the stage's backdrop

POINT = re.compile(r"\bplaylist\b|\b(?:an?|the) (?:earlier|previous|last) (?:video|one)s?\b|"
                   r"\bearlier (?:videos|ones)\b|\bprevious videos\b", re.I)
BUILDS_ON = re.compile(r"\bbuilds? on\b", re.I)
# U4's R108 review, S6: words that may point to an earlier video's work or to earlier in this one ("Let's start with
# the analysis from earlier." opens 13 and 15; "The filter from earlier applies." is this video's): listed under
# "maybe" for the dispatcher, never placed
MAYBE = re.compile(r"\bfrom earlier\b|\bearlier in (?:this|the) (?:series|journey|course)\b|\blast time\b", re.I)
PLAYLIST = re.compile(r"\b((?:Quick ?Sight|Tableau) Journey \d+) playlist\b", re.I)
SERIES = [(r"^qs27_1", "Quick Sight Journey 1"), (r"^qs27_2", "Quick Sight Journey 2"), (r"^qs27_3", "Quick Sight Journey 3"),
          (r"^tj1", "Tableau Journey 1"), (r"^tj2", "Tableau Journey 2")]


def mmss(s):
    return f"{int(s // 60)}:{s % 60:04.1f}"


def studio(s):
    return f"{int(s // 60)}:{int(round(s)) % 60:02d}"


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


# --- what is drawn, and where -----------------------------------------------------------------------------------------
def _alpha_box(png):
    from PIL import Image
    with Image.open(png) as im:
        if im.mode != "RGBA":
            return (0, 0) + im.size
        return im.getchannel("A").getbbox()


def _frames_box(folder):
    files = sorted(Path(folder).glob("*.png"))
    boxes = [b for b in (_alpha_box(f) for f in files[::FRAME_STEP] + files[-1:]) if b]
    if not boxes:
        return None
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def layer_boxes(props, public):
    """[(f0, f1, box, name)] on the final's frames for every layer drawn over the main body's picture. A caption has
    its box; an image or a frames folder, the box of what it draws (its alpha); a layer that moves or scales (the
    stage's avatar, the outro's web address) counts as the whole frame."""
    out, cache = [], {}
    for lay in props["layers"]:
        if lay["track"] in SKIP_TRACKS:
            continue
        f0, f1 = lay["from"], lay["from"] + lay["dur"]
        if "at" in lay:
            x, y = lay["at"]
            box = (x, y, x + lay["w"], y + lay["h"])
        elif "scale" in lay or "center" in lay or lay.get("w", W) != W or lay.get("h", H) != H:
            box = (0, 0, W, H)
        else:
            src = Path(public) / lay["src"]
            if src not in cache:
                cache[src] = (_frames_box(src) if lay["kind"] == "frames" else
                              _alpha_box(src) if src.suffix.lower() == ".png" else (0, 0, W, H)) if src.exists() \
                    else (0, 0, W, H)
            box = cache[src]
        if box:
            out.append((f0, f1, tuple(box), f"{lay['track']}: {lay['name']}"))
    return out


def mark_box(m, keys, t):
    """The screen box of a mark at body time t (a highlight: its lit box), padded."""
    a = cam.to_screen(keys, t, (m["from"]["x"], m["from"]["y"]), W, H)
    b = cam.to_screen(keys, t, (m["to"]["x"], m["to"]["y"]), W, H)
    return (min(a[0], b[0]) - MARK_PAD_PX, min(a[1], b[1]) - MARK_PAD_PX,
            max(a[0], b[0]) + MARK_PAD_PX, max(a[1], b[1]) + MARK_PAD_PX)


class Frame:
    """What covers REGION at a final frame."""

    def __init__(self, props, public):
        self.fps = props["fps"]
        self.at = props["body"]["at"]
        self.plan = props["body"]["plan"]
        self.keys = self.plan.get("camera") or []
        self.layers = [x for x in layer_boxes(props, public) if overlaps(x[2], REGION)]
        self.marks = [m for m in self.plan.get("marks", {}).get("layers", []) if m.get("draw0") is not None]
        self.end = props["durationInFrames"]

    def blockers(self, f):
        out = [name for f0, f1, _, name in self.layers if f0 <= f < f1]
        t = (f - self.at) / self.fps
        for m in self.marks:
            if m["draw0"] <= t <= (m.get("fade1") if m.get("fade1") is not None else 1e9):
                if overlaps(mark_box(m, self.keys, t), REGION):
                    out.append(f"mark: {m.get('kind')} for {m.get('step')} (body {mmss(t)})")
        return out

    def clear_for(self, f, upto):
        """Frames from f that REGION stays clear, counted up to `upto` frames."""
        n = 0
        while n < upto and f + n < self.end and not self.blockers(f + n):
            n += 1
        return n


# --- the lines --------------------------------------------------------------------------------------------------------
def body_plan_with_narration(final, props):
    """The layers round's edit_plan.json the final was made from (its marks and captions the props' own), for the
    narration the props leave out; newest round first."""
    run = Path(final).parent
    body = props["body"]["plan"]
    rounds = sorted(run.glob("layers_r*/edit_plan.json"), key=lambda p: int(re.sub(r"\D", "", p.parent.name) or 0),
                    reverse=True)
    for p in rounds:
        plan = json.loads(p.read_text(encoding="utf-8"))
        if plan.get("marks") == body.get("marks") and plan.get("captions", {}).get("cues") == \
                body.get("captions", {}).get("cues"):
            return plan, p
    raise SystemExit(f"no layers round in {run} has the final's marks and captions: give the final it was made from")


def pointing_lines(plan):
    out = []
    for n in plan.get("narration", []):
        text = n.get("display_text") or ""
        m = POINT.search(text)
        if m:
            end = n["start"] + (n.get("length") or n.get("audio_s") or 0)
            out.append({"step": n["step"], "start": n["start"], "end": end, "text": text, "match": m,
                        "builds_on": bool(BUILDS_ON.search(text))})
    return out


def maybe_lines(plan, off):
    """S6: the lines POINT doesn't take that MAYBE does, each with its time on the final (no card placed)."""
    out = []
    for n in plan.get("narration", []):
        text = n.get("display_text") or ""
        m = None if POINT.search(text) else MAYBE.search(text)
        if m:
            out.append({"step": n["step"], "time_s": round(n["start"] + off, 2), "studio": studio(n["start"] + off),
                        "words": m.group(0), "text": " ".join(text.split()),
                        "why": "may point to an earlier video's work, or to earlier in this one: a card if it is the "
                               "first, none if the second (the dispatcher's call)"})
    return out


def check_pair(exercise, final, root=ROOT):
    """N4: refuse a final from another exercise's run (its run id starts with the exercise's run_prefix), and a
    missing exercise folder, before any work."""
    ex = Path(root) / "exercises" / exercise
    if not ex.is_dir():
        raise SystemExit(f"no exercise folder {ex}")
    steps = ex / "steps_full.json"
    prefix = json.loads(steps.read_text(encoding="utf-8")).get("run_prefix") if steps.exists() else None
    run = Path(final).resolve().parent.name
    if prefix and not run.startswith(prefix + "_"):
        raise SystemExit(f"{final} is from run {run}, not one of {exercise}'s (its runs start {prefix}_): "
                         "give the exercise's own final")
    return prefix


def words_at(plan, line):
    """Body time where the pointing words start: the caption cue (of the line's cues) holding them; failing that, the
    same share of the line as of its text."""
    cues = [c for c in plan.get("captions", {}).get("cues", []) if line["start"] - 0.05 <= c["start"] < line["end"]]
    joined, spans = "", []
    for c in cues:
        t = " ".join(c["text"].split())
        spans.append((len(joined), len(joined) + len(t), c["start"]))
        joined += t + " "
    m = POINT.search(joined)
    if m:
        for a, b, t in spans:
            if a <= m.start() < b + 1:
                return t
    share = line["match"].start() / max(1, len(line["text"]))
    return line["start"] + share * (line["end"] - line["start"])


def playlist_of(text, exercise):
    m = PLAYLIST.search(text)
    if m:
        return re.sub(r"(?i)quick ?sight", "Quick Sight", m.group(1))
    return next((name for pat, name in SERIES if re.match(pat, exercise)), "the series playlist")


# --- the cards --------------------------------------------------------------------------------------------------------
def place(exercise, final):
    final = Path(final)
    props = json.loads((final / "final_props.json").read_text(encoding="utf-8"))
    fr = Frame(props, final / "public")
    plan, plan_path = body_plan_with_narration(final, props)
    off = fr.at / fr.fps
    lines = pointing_lines(plan)
    order = [x for x in lines if x["builds_on"]][:1]
    order += [x for x in lines if x not in order]
    cards, skipped = [], []
    teaser_f = int(round(TEASER_S * fr.fps))
    for ln in order:
        why = ("the builds-on line (R657)" if ln["builds_on"] else
               "points to the playlist" if "playlist" in ln["match"].group(0).lower() else
               f"points to an earlier video ({ln['match'].group(0)!r})")
        if len(cards) >= MAX_CARDS:
            skipped.append({"step": ln["step"], "why": f"over YouTube's {MAX_CARDS} cards"})
            continue
        t_words = words_at(plan, ln) + off
        t_end = ln["end"] + off
        best = after = short = None
        s = math.ceil(t_words)
        while s < t_end + AFTER_S and s < fr.end / fr.fps:
            n = fr.clear_for(int(round(s * fr.fps)), teaser_f)
            if n >= teaser_f:
                if s < t_end:
                    best = (s, n)
                else:
                    after = (s, n)
                break
            if n and short is None and s < t_end:
                short = (s, n)
            s += 1
        # a teaser that covers nothing just after the line beats one in the line that a mark or caption runs into
        pick, note = ((best, None) if best else
                      (after, f"not clear in the line; {after[0] - t_end:.1f} s after it") if after else
                      (short, f"clear only {short[1] / fr.fps:.1f} s") if short else
                      ((math.ceil(t_words), 0), "never clear in the line"))
        t = pick[0]
        near = next((c for c in cards if abs(c["time_s"] - t) < TEASER_S), None)
        if near:
            skipped.append({"step": ln["step"], "why": f"within {TEASER_S:g} s of the card at {near['studio']}"})
            continue
        card = {"time_s": float(t), "studio": studio(t), "playlist": playlist_of(ln["text"], exercise),
                "step": ln["step"], "why": why, "words": ln["match"].group(0),
                "line": [round(ln["start"] + off, 2), round(t_end, 2)], "words_at": round(t_words, 2),
                "clear_s": round(pick[1] / fr.fps, 2)}
        if note:
            card["note"] = note
            first = int(round(math.ceil(t_words) * fr.fps))     # what was in the corner as the words began
            card["blocked"] = sorted(set(fr.blockers(first) + fr.blockers(first + teaser_f // 2)))[:6]
        cards.append(card)
    cards.sort(key=lambda c: c["time_s"])
    return {"exercise": exercise, "final": str(final), "plan": str(plan_path), "nest_at_s": round(off, 3),
            "length_s": round(fr.end / fr.fps, 2), "region": [round(v) for v in REGION], "teaser_s": TEASER_S,
            "max_cards": MAX_CARDS, "made": datetime.now().isoformat(timespec="seconds"), "rule": "R669",
            "cards": cards, "skipped": skipped, "maybe": maybe_lines(plan, off)}


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) != 2:
        print(__doc__)
        return 2
    exercise, final = args
    check_pair(exercise, final)
    out = place(exercise, final)
    for c in out["cards"]:
        print(f"{c['studio']}  ({mmss(c['time_s'])}, clear {c['clear_s']:.1f} s)  {c['playlist']}  {c['step']}: "
              f"{c['why']}" + (f"  [{c['note']}: {', '.join(c['blocked'])}]" if c.get("note") else ""))
    for s in out["skipped"]:
        print(f"skipped {s['step']}: {s['why']}")
    if not out["cards"]:
        print("no line points to the playlist or an earlier video")
    for m in out["maybe"]:
        print(f"maybe {m['studio']}  {m['step']}: {m['words']!r} in {m['text']!r} (no card: the dispatcher's call)")
    if "--dry" not in argv:
        dest = ROOT / "exercises" / exercise / "youtube_cards.json"
        dest.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        print(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
