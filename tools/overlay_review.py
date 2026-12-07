"""The overlay build's harness (R149 to R154; docs/OVERLAY_BUILD_PLAN_qs1a.md): cards, checks, renders and the
Premiere review project for an exercise's overlays (Section A's by default).

    python tools/overlay_review.py init runs/<run_id>/layers_rN exercises/<ex>/overlays_review.json
           --out=overlays_review_r1 --work=research/overlay_build/<prefix> [--steps=...] [--art=...]
                                                          # a new exercise's review round: <run>/<out>/round.json
    python tools/overlay_review.py precheck runs/<run_id> exercises/<ex>/overlays_review.json [--out=...] [--no-named]
                                                          # R366: straight after the plan, no layers, no render: what
                                                          # cards, check and stage 8's overlay checks would stop on
    python tools/overlay_review.py cards                  # manifest -> timed cards, variants, collision report
    python tools/overlay_review.py check <key>            # one builder's version: lint, types, stills, checks
    python tools/overlay_review.py render [<key> ...]     # final clips of every version that passed (one bundle)
    python tools/overlay_review.py judge-input            # what Claude's judge reads -> <work>/judge_input.json
    python tools/overlay_review.py xml [--require-picks]  # the source round's full XML + the review tracks, markers
    python tools/overlay_review.py build                  # Premiere builds the review project, then the markers

Every subcommand but init takes --review=<review folder> (the folder init made: its round.json names the run, the
source round, the manifest, the steps file, the art and the work folder). Without it the harness runs Section A's
round 4 exactly as before (the constants below). With it, configure() sets the constants from round.json, and any
write outside the review folder, the work folder and the Remotion review tree's entries/, public/ and _tsc/ is
refused (writable()), so a constant missed here can't write into Section A's approved overlays_review_r4. The work
folder (research/overlay_build/<prefix>) holds what isn't put beside the project David opens: the blind key
(builders_key.json; init copies Section A's when there is none), picks.json, clip_index.json, judge_input.json, and
overlay_build.py's brief, costs, scoreboard and replies. It is one exercise's: init refuses another exercise's work
folder (Section A's qs1a, one whose work.json or a round names another manifest, one holding pieces this manifest
hasn't) and marks a new one as this manifest's (work.json).

Two contracts the stage needs, checked by `cards` before it writes a card: no piece id that another exercise's
manifest uses (remotion/review/items/ is shared: another exercise's A01 would overwrite Section A's A01.*.tsx); and
a chapter card at the main body's first line, the earliest chapter card and the first in cards.json, on the picked
track (pipeline.edit.stage.nest_card and pipeline.edit.pip.opening_card read it; R141, R231).

Claude's picks (R245, the one-shot, in place of R163's picks by David in the review project). After every version is
checked, a fresh Claude subagent judges, as R190's reviews are run (free, no outside call). Its input, written by
`judge-input` to <work>/judge_input.json: each piece on the picked track with more than one passing builder version,
its card (cards/<piece>.json: what it shows, its line, its times) and, per version, its check report
(checks/<key>.json: status, warnings, the measured checks) and contact sheet (checks/<key>/sheet.png: the version
over the real frames at its key times), with the rulebook to judge by (VIDEO_RULES.md, section 8: G1 to G21). The
versions are named blind, by their clips' names (A01.Builder-A; a judge favours its own vendor, GOTCHAS), each sheet
copied to <work>/judge/<name>.png. Its output: <work>/picks.json, {"<piece>": "<version>", ..., "_about": "who
picked, when, by what"}, a version being its blind name or its key (A01.argon); `xml` reads it, resolving a blind
name through the clip index that `render` writes. Each pick and its reason also go into exercises/<ex>/ONE_SHOT.md.
`xml --require-picks` stops on a piece of the picked track with several builder versions and no pick, or a pick
that names none of its clips.

The manifest (exercises/qs1_section_a/overlays_review.json) uses the overlays.json schema that pipeline/edit/plan.py
reads (plan_overlays), so a pick copies straight into the edit later; each entry adds a `review` block (where it
came from, what it shows, its route and track). A one-off piece has layout "piece" and props {piece, ...}; its
versions are remotion/review/items/<id>.<builder>.tsx, each exporting `Piece: React.FC<{o: PieceLayer}>`. A
library composition renders as version "lib". Each review round has a folder of its own (REVIEW: its cards,
checks, frame cache, clips, sounds and project), so a new round never changes media a project David has opened uses
(R61). Round 4 sits on round 8 of the edit (SOURCE_ROUND); each round's times come from its own plan, so nothing is taken
from an earlier round. Times are edit time, seconds on the full sequence (equal to the source round's plan time); reports
give timecodes.
"""
import argparse
import os
import threading
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.config import ARCHIVE_RUNS, run_dir, run_path  # noqa: E402

RUN = run_dir("qs1a_20261014_full_take01")               # runs/, else its archive on G: (moved 2026-10-29)
SOURCE_ROUND = RUN / "premiere_r10"                       # round 8 as built (premiere_r9 replaced before David saw it)
REVIEW = RUN / "overlays_review_r4"                       # review round 4, on round 8 (round 3: overlays_review_r3,
                                                          # on round 7; round 2: overlays_review_r2, on round 6;
                                                          # round 1: overlays_review_r1, on round 5)
OUT = REVIEW                                              # the project, clips and sounds
ROUND_N = int(REVIEW.name.rsplit("_r", 1)[1])            # the review round's number (its markers' "Changed:")
MEDIA = [OUT / "overlays"]
MANIFEST = ROOT / "exercises" / "qs1_section_a" / "overlays_review.json"
STEPS = ROOT / "exercises" / "qs1_section_a" / "steps_full.json"
REMOTION = ROOT / "remotion"
ITEMS = REMOTION / "review" / "items"
ENTRIES = REMOTION / "review" / "entries"
PUBLIC = REMOTION / "review" / "public"                   # art the pieces use (staticFile), copied in by name
ART = ROOT / "research" / "overlay_ideas" / "qs1a" / "art"
VIDEO_LIB = ROOT.parent / "Global Assets" / "motion-library" / "video"   # generated clips (R153)
BLIND_KEY = ROOT / "research" / "overlay_build" / "qs1a" / "builders_key.json"   # builder -> letter; not beside the
                                                                                 # project David opens
WORK = BLIND_KEY.parent                                   # the blind key, picks, clip index (and the builders' files)
SECTION_A_MANIFEST, SECTION_A_WORK = MANIFEST, WORK       # whose work folder qs1a is, whatever configure() sets
GUARD = None                 # with --review: the folders this round may write in (writable()); None: no guard
CONFIGURED = None             # with --review: the review folder whose round.json set the constants above


def _abs(p):
    """A round.json path: relative to AIDrivenVideo, or absolute. A run's path ("runs/<name>/...", or absolute under
    runs/) that isn't there any more is where the run is now (config.run_path: an archived run, Section A's on G:); so is
    one whose runs/<name>.MOVED.md pointer says the copy under runs/ is partial (config.run_dir; Section A's rebuild,
    R397, restored part of it to D: on 2026-11-03)."""
    p = Path(p)
    q = p if p.is_absolute() else ROOT / p
    run = p.relative_to(ROOT / "runs").parts[:1] if p.is_absolute() and p.is_relative_to(ROOT / "runs") else \
        p.parts[1:2] if p.parts[:1] == ("runs",) else ()
    moved = bool(run) and (ROOT / "runs" / f"{run[0]}.MOVED.md").exists()
    if (not q.exists() or moved) and (p.is_absolute() or p.parts[:1] == ("runs",)):
        q = run_path(p)
    return q.resolve()


def _rel(p):
    """A path as round.json keeps it: relative to AIDrivenVideo where it is inside it, posix; a run moved to the
    archive (config.ARCHIVE_RUNS) as "runs/<name>/...", as it was recorded before the move (_abs finds it there). A run
    behind a junction (runs/<name> pointing at G:\\aidv_runs\\<name> since 2026-12-03) is "runs/<name>/..." too, by the
    junction's own target, however the path was given (job Q1, Q2's note: round.json had recorded absolute G: paths)."""
    p = Path(p).resolve()
    for base, head in ((ROOT, ()), (ARCHIVE_RUNS, ("runs",))):
        try:
            return Path(*head, p.relative_to(base)).as_posix()
        except ValueError:
            pass
    for d in (p, *p.parents):
        j = ROOT / "runs" / d.name
        if d.name and j.exists() and j.resolve() == d:
            return Path("runs", d.name, p.relative_to(d)).as_posix()
    return p.as_posix()


def round_of(folder):
    """A review folder's round number, from its name (overlays_review_r4 -> 4)."""
    m = re.search(r"_r(\d+)$", Path(folder).name)
    if not m:
        raise SystemExit(f"{folder}: a review folder is named <name>_r<N> (overlays_review_r1), for its round number")
    return int(m.group(1))


def configure(review=None):
    """The constants from a review folder's round.json (init writes it); None keeps Section A's round 4. Once
    configured, writable() refuses every write outside the review folder, the work folder and the Remotion review
    tree's generated folders."""
    global RUN, SOURCE_ROUND, REVIEW, OUT, ROUND_N, MEDIA, MANIFEST, STEPS, ART, BLIND_KEY, WORK, GUARD, CONFIGURED
    if review is None:
        return
    review = Path(review).resolve()
    rj_p = review / "round.json"
    if not rj_p.exists():
        raise SystemExit(f"{rj_p} not found: make the round with `overlay_review.py init` first")
    rj = json.loads(rj_p.read_text(encoding="utf-8"))
    RUN, SOURCE_ROUND = _abs(rj["run"]), _abs(rj["source_round"])
    REVIEW = OUT = review
    ROUND_N = int(rj.get("round") or round_of(review))
    MEDIA = [OUT / "overlays"]
    MANIFEST, STEPS, ART = _abs(rj["manifest"]), _abs(rj["steps"]), _abs(rj["art"])
    WORK = _abs(rj["work"])
    BLIND_KEY = WORK / "builders_key.json"
    GUARD = (REVIEW, WORK, ENTRIES.resolve(), PUBLIC.resolve(), (REMOTION / "review" / "_tsc").resolve())
    CONFIGURED = review


def writable(path):
    """path, if this round may write it: with --review, only inside the review folder, the work folder and the
    Remotion review tree's entries/, public/ and _tsc/ (never another round's folder, Section A's approved
    overlays_review_r4 above all); without it, anything, as before. Two writes stay outside it on purpose:
    tools/overlay_sounds.write adds a sound kind it hasn't made yet to the shared library (Global
    Assets/motion-library/sounds, R153; the copy into overlays/sounds/ is guarded), and overlay_build.py writes the
    builders' files into the shared remotion/review/items/, which contract 1 (no piece id of another exercise's)
    protects. Neither is a route into a round's folder."""
    if GUARD is not None:
        p = Path(path).resolve()
        if not any(p == g or g in p.parents for g in GUARD):
            raise SystemExit(f"refusing to write {p}: outside this round's folders ({', '.join(map(str, GUARD))})")
    return path

ALLOWED_IMPORTS = re.compile(r"^(react|remotion|@remotion/(paths|shapes|layout-utils|transitions)|"
                             r"\.\./\.\./src/(camera|overlays/(kit|pieces|pinned|geo|tokens\.json|vendor/.+)))$")
LINT = [  # (pattern, problem): one look across builders (the plan's lint, from both reviews)
    (r"\bspring\s*\(", "spring(): use prog() and the tokens' easing (R131: no overshoot but the asides)"),
    (r"['\"`]#[0-9a-fA-F]{3,8}\b", "a hex colour: take colours from look(o.variant) or ACCENT"),
    (r"\bfontFamily\s*:", "fontFamily: use FONT.heading, FONT.body, FONT.wordList or FONT.data (R143, R148)"),
    (r"\bMath\.random\s*\(|\bDate\.now\s*\(", "randomness or the clock: every frame must render the same"),
    (r"\buseEffect\s*\(|\bsetTimeout\s*\(|\bsetInterval\s*\(", "effects or timers: draw from the frame alone"),
]


def tc(t, fps=30):
    f = round(t * fps)
    return f"{f // (3600 * int(fps)):02d}:{f // (60 * int(fps)) % 60:02d}:{f // int(fps) % 60:02d}:{f % int(fps):02d}"


def plan_path():
    """The plan the review sits on: the source round's copy (its export wrote it), else the run's current plan."""
    p = SOURCE_ROUND / "edit_plan.json"
    return p if p.exists() else RUN / "edit_plan.json"


def load_plan():
    return json.loads(plan_path().read_text(encoding="utf-8"))


def write_json(path, obj):
    """Atomic: written beside, then swapped in, so a check running at the same time never reads half a file."""
    import time
    writable(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}_{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
    for attempt in range(20):                             # Windows refuses a swap while a reader has the file open
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.1)
    os.replace(tmp, path)


# ------------------------------------------------------------------------------------------------ real frames
def frames_of(times, plan):
    """EditPass stills at full size for these edit times (cached in REVIEW/frames/f_<frame>.png): one bundle, the
    media hard-linked into a slim public dir, as pipeline/edit/linecheck.py does."""
    fps, N = plan["fps"], plan["durationInFrames"]
    want = sorted({max(0, min(N - 1, round(t * fps))) for t in times})
    import hashlib                                        # one cache per plan: a re-planned edit (another round's
    sig = hashlib.sha256(json.dumps(plan, sort_keys=True).encode("utf-8")).hexdigest()[:10]   # camera, marks,
    out = REVIEW / "frames" / sig                         # corrections) never reuses the last plan's frames
    writable(out).mkdir(parents=True, exist_ok=True)

    class Frames(dict):                                   # a frame past the ends reads as the nearest real one
        def __missing__(self, f):
            return dict.__getitem__(self, max(0, min(N - 1, f)))

    result = Frames({f: out / f"f_{f:06d}.png" for f in want})
    if all(p.exists() for p in result.values()):
        return result
    with FileLock(out / ".lock"):                         # one renderer at a time; the others wait, then reuse
        _render_frames([f for f in want if not (out / f"f_{f:06d}.png").exists()], plan, out)
    return result


class FileLock:
    """A lock across processes (several builders' checks run at once): a file made exclusively, removed after;
    a lock older than 15 minutes is a crashed holder's and is broken."""

    def __init__(self, path):
        self.path = path

    def __enter__(self):
        import time
        while True:
            try:
                os.close(os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > 900:
                        self.path.unlink(missing_ok=True)
                except FileNotFoundError:
                    pass
                time.sleep(0.5)

    def __exit__(self, *exc):
        self.path.unlink(missing_ok=True)


def _render_frames(todo, plan, out):
    if todo:
        pub = REVIEW / f"_public_frames_{os.getpid()}_{threading.get_ident()}"   # one per caller: checks run at once
        shutil.rmtree(writable(pub), ignore_errors=True)
        writable(out)
        from pipeline.edit.plan import plan_media
        for rel in plan_media(plan):
            src, dst = RUN / rel, pub / rel
            if src.exists() and not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                try:
                    dst.hardlink_to(src)
                except OSError:
                    shutil.copy2(src, dst)
        jobs = out / f"_jobs_{os.getpid()}_{threading.get_ident()}.json"
        jobs.write_text(json.dumps([{"frame": f, "out": f"f_{f:06d}.png"} for f in todo]), encoding="utf-8")
        from pipeline.edit import render_tmp             # R625: the renderer's temp folders removed here (04-C)
        try:
            with render_tmp.own("frames") as tmp:
                subprocess.run(["node", "scripts/stills.mjs", str(plan_path()), str(pub), str(out), str(jobs),
                                "1"], cwd=REMOTION, check=True, capture_output=True, env=render_tmp.env(tmp))
        finally:
            shutil.rmtree(pub, ignore_errors=True)
            jobs.unlink(missing_ok=True)


# ------------------------------------------------------------------------------------------------------ cards
class Log:
    def __init__(self):
        self.warnings, self.notes, self.fixes = [], [], []   # fixes: the card rules' (round_lints.fix_cards)


def screen_area(layer, plan, t):
    """The screen box (x, y, w, h) a piece covers, for the collision report: pipeline.edit.checks.overlay_screen_box
    (the whole frame for a chapter card, its box, its pinned target's screen box widened by a typical piece, or the
    title-safe band its edge implies). A chapter card read as a band at the top until round 2, so over_marks missed
    the "Interactive sheet" mark under Athena's Part 3 card (round 1, finding 9)."""
    from pipeline.edit import checks as ck
    x0, y0, x1, y1 = ck.overlay_screen_box(layer, plan, t)
    return x0, y0, x1 - x0, y1 - y0


def variant_area(layer, plan, t):
    """Where R140's brightness is read for a piece's variant: its screen area, but a full-frame card's from the top
    band as before (96, 54 to 1824, 354), so fix B's whole-frame area leaves the chapter cards' look as it was."""
    from pipeline.edit import checks as ck
    return (96, 54, plan["width"] - 192, 300) if ck.full_frame(layer) else screen_area(layer, plan, t)


def brightness(png, area):
    from PIL import Image, ImageStat
    x, y, w, h = (int(v) for v in area)
    im = Image.open(png).convert("L")
    return ImageStat.Stat(im.crop((x, y, min(im.width, x + w), min(im.height, y + h)))).mean[0]


def foreign_ids(manifest=None):
    """The piece ids other exercises' overlay manifests use, {id: manifest}: every exercise's versions live in the one
    remotion/review/items/ folder (<id>.<builder>.tsx), so an id two exercises share overwrites one's pieces with the
    other's. Manifests in this manifest's own exercise folder aren't another exercise's."""
    mine = Path(manifest or MANIFEST).resolve()
    out = {}
    for p in sorted((ROOT / "exercises").glob("*/overlays_review*.json")):
        if p.resolve().parent == mine.parent:
            continue
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:      # an unreadable manifest can't be shown not to clash
            raise SystemExit(f"can't read {p} to check its piece ids against this manifest's: {e}")
        for o in doc.get("overlays", []):
            out.setdefault(o["id"], p)
    return out


def opening_contract(layers, meta, track_of, plan):
    """What the stage needs of the cards, or None when it holds: a chapter card at the main body's first line (the
    source round's first narration line), on the picked track, the earliest chapter card and the first in the cards,
    since pipeline.edit.stage.nest_card takes the first in cards.json and pipeline.edit.pip.opening_card the earliest
    (R141: chapter cards at section changes; R231: the zoom down into the oval over the Part 1 card)."""
    first = plan["narration"][0]
    chapters = [ly for ly in layers if ly.get("layout") == "chapter_card"]
    if not chapters:
        return (f"no chapter card in the manifest's timed cards: the stage and the pip need one at the main body's "
                f"first line, {first['line_id']} (R141, R231)")
    c0 = min(chapters, key=lambda ly: ly["t0"])
    if c0 is not chapters[0]:
        return (f"the first chapter card in the cards ({chapters[0]['id']}) isn't the earliest ({c0['id']}): the "
                "stage's nest_card and the pip's opening_card would take different cards; order the manifest by time")
    if meta[c0["id"]].get("line") != first["line_id"]:
        return (f"the first chapter card, {c0['id']}, is on {meta[c0['id']].get('line')}, not the main body's first "
                f"line {first['line_id']}: the stage and the pip open on it (R141, R231)")
    if track_of.get(c0["id"], "picked") != "picked":
        return f"the first chapter card, {c0['id']}, is on the {track_of[c0['id']]!r} track, not the picked one"
    return None


def cmd_cards(_):
    plan = load_plan()
    doc = json.loads(STEPS.read_text(encoding="utf-8"))
    full = json.loads(MANIFEST.read_text(encoding="utf-8"))
    other = foreign_ids()                                 # contract 1: remotion/review/items/ is shared
    clash = sorted({o["id"] for o in full["overlays"]} & other.keys())
    if clash:
        raise SystemExit("piece ids another exercise's manifest uses (their versions share remotion/review/items/; "
                         "rename them in " + _rel(MANIFEST) + "): " +
                         "; ".join(f"{i} ({_rel(other[i])})" for i in clash))
    layers, meta, _, by_id, log = time_cards(plan, doc, full, stop_now, live=REVIEW / "_tmp" / "manifest.json")
    fps = plan["fps"]
    frames = frames_of([ly["t0"] + 0.5 for ly in layers], plan)
    cards = []
    for ly in layers:
        review = meta[ly["id"]].get("review", {})
        if ly.get("variant", "auto") == "auto":            # R140: dark on a light screen, light on a dark one
            png = frames[max(0, min(plan["durationInFrames"] - 1, round((ly["t0"] + 0.5) * fps)))]
            mean = brightness(png, variant_area(ly, plan, ly["t0"] + 0.5))
            ly["variant"] = "dark" if mean >= 128 else "light"
            ly["_brightness"] = round(mean)
        ly.pop("plan_overlay", None)
        card = {"layer": ly, "review": review, "t0_tc": tc(ly["t0"], fps), "t1_tc": tc(ly["t1"], fps),
                "items_tc": [{"key": it.get("key"), "text": it.get("text"), "at_tc": tc(it["at"], fps)}
                             for it in ly.get("items", [])]}
        write_json(REVIEW / "cards" / f"{ly['id']}.json", card)
        cards.append(card)
    write_json(REVIEW / "cards.json", cards)
    frames_of([t for c in cards for _, t in check_times(c["layer"])], plan)   # every check's frames, cached once
    report = collisions(cards, plan, by_id)
    writable(REVIEW / "collisions.md").write_text(report, encoding="utf-8")
    for w in log.warnings:
        print("warning:", w)
    print(f"{len(cards)} cards -> {REVIEW / 'cards'}; collisions -> {REVIEW / 'collisions.md'}")


def stop_now(message):
    raise SystemExit(message)


def time_cards(plan, doc, full, stop, live=None):
    """`cards` up to its first frame: the manifest `full` (David's dropped pieces left out, R163, R168) timed on the
    plan with the steps doc's words, its holds and outlines set, then everything `cards` stops on before a card is
    written (contract 2, R272's two, the gate), each stop given to stop(message) in that order: `cards` raises on the
    first (stop_now), `precheck` (R366) collects them all. live: where `cards` keeps the manifest it timed (REVIEW/_tmp);
    without one nothing is written. Returns (layers, meta, track_of, by_id, log)."""
    from pipeline.edit import plan as planner
    sub = lambda x: re.sub(r"\{(\w+)\}", lambda m_: doc["variables"].get(m_.group(1), m_.group(0)), x)
    placed = {n["step"]: n for n in plan["narration"]}
    log = Log()
    kept = dict(full, overlays=[o for o in full["overlays"] if not o.get("review", {}).get("dropped")])
    if live:
        write_json(live, kept)
    layers = planner.plan_overlays(live, placed, plan["settings"]["marks"], sub, log,
                                   doc=None if live else json.loads(json.dumps(kept)))
    si_notes, si_warns = planner.stand_in_cards(layers, plan)   # R675 (7): a card for a window the take didn't record
    for n in si_notes:                                    # comes up as its click's ring goes (then R166 below)
        print("note:", n)
    log.warnings += si_warns
    for n in planner.after_draws(layers, plan.get("marks", {}).get("layers", [])):   # R166: not during a draw
        print("note:", n)
    from pipeline.edit import checks as ck                # R185: the last part stays long enough to read; the next
    track_of = {o["id"]: o.get("review", {}).get("track", "picked") for o in kept["overlays"]}   # piece on the
    for n in ck.hold_for_reading([ly for ly in layers if track_of.get(ly["id"]) == "picked"],   # track waits up to
                                 plan=plan):  # 1 s; a hold stops at the next camera move if it covers (round 2)
        print("note:", n)
        if n.startswith("R185 flag"):
            log.warnings.append(n)
    for n in planner.after_draws(layers, plan.get("marks", {}).get("layers", [])):   # a held-back entrance can land
        print("note (after R185):", n)                                              # in a draw: R166 again
    for n in ck.release_outlines(layers):                 # T6: a choice panel's outline goes on the next option's word
        print("note:", n)
    meta = {o["id"]: o for o in kept["overlays"]}
    from pipeline.edit import round_lints as rl            # loop build 1: a term chip or keys card into title-safe
    log.fixes = rl.fix_cards(layers, plan, meta,           # (G15), off a caption's box (G15), to its sentence's end
                             only={ly["id"] for ly in layers if track_of.get(ly["id"]) == "picked"})   # (G26)
    for f in log.fixes:
        print("fixed by rule:", f["what"])
    fps, N = plan["fps"], plan["durationInFrames"]
    end = (N - 1) / fps
    for ly in layers:                     # word-timed props (meaning_at_word -> meaning_at) are plan_overlays' own
        if ly["t1"] > end:                                # a piece running past the sequence ends with it
            log.warnings.append(f"{ly['id']}: its exit ran past the sequence end; cut at {tc(end, fps)}")
            ly["t1"] = round(end, 4)
        timed = [(k, v) for k, v in ly.items() if k.endswith("_at") and isinstance(v, (int, float))]
        timed += [(f"item {it.get('key', i)}", it["at"]) for i, it in enumerate(ly.get("items", []))]
        for k, t in timed:
            if not (ly["t0"] - 1e-3 <= t <= ly["t1"] - 0.3):
                log.warnings.append(f"{ly['id']}: {k} at {tc(t, fps)} is outside the piece ({tc(ly['t0'], fps)} to "
                                    f"{tc(ly['t1'], fps)}, less its exit): it would never show")
    broken = opening_contract(layers, meta, track_of, plan)   # contract 2, before any card is written
    if broken:
        stop(broken)
    loose = [ly["id"] for ly in layers if ly.get("dim") and not (ly.get("layout") == "aside" and ly.get("frame") == "card"
                                                                  and ly.get("box"))]
    if loose:                             # R368: Aside draws the dim only behind a card with a box, and `check` takes it
        stop(f"R368: dim is for an aside's card with a box (frame 'card', box), and {', '.join(loose)} isn't one: "
             "Aside would draw no dim and `check` would still measure as if it did (Fable, R108)")
    by_id = {s["id"]: s for s in doc["steps"]}
    picked = [ly for ly in layers if track_of.get(ly["id"]) == "picked"]
    drift = [f"{ly['id']} on {ly['step']}: up {ly['t1'] - ly['t0']:.2f} s ({tc(ly['t0'], fps_)} to {tc(ly['t1'], fps_)}), "
             f"its line planned for card_s {by_id[ly['step']]['card_s']} s"
             for fps_ in [plan["fps"]] for ly in picked if ly.get("layout") == "chapter_card"
             and (by_id.get(ly["step"]) or {}).get("card_s")
             and abs((ly["t1"] - ly["t0"]) - by_id[ly["step"]]["card_s"]) > 0.05]
    if drift:                             # R272: make_steps.py's card_s restates the card's hold, the overlay tail
        stop("R272: a chapter card's length and its line's card_s disagree (make_overlays.py's hold_s "
             "and exit_s against make_steps.py's CARD_S / CARD1_S; plan again after setting one):\n  "
             + "\n  ".join(drift))   # and its exit: two places, so a drift stops here, named
    under = ck.check_cards(plan, picked, by_id)       # R272: a chapter card over its own line only
    if under:
        stop("R272: a chapter card over a line that isn't its own (make_steps.py's card_line, card_s "
             "and card_until):\n" + "\n".join(f"  {f['tc']} {f['what']}" for f in under))
    stops, listed = overlay_gate(plan, picked, by_id, meta)   # R267 round 2: G13, T6, K9 stop the round
    log.warnings += listed
    if stops:
        stop("R267 round 2 (VIDEO_RULES G13, G15, T6, K9): an overlay over what a line is about or under "
             "a caption, an outline never released, or a value's label cut off with no tag "
             "(make_overlays.py: placement, until_word, chosen_until_word, a tag; the plan's caption "
             "placement; or review.waive with the reason):\n" + "\n".join(f"  {s}" for s in stops))
    return layers, meta, track_of, by_id, log


def overlay_gate(plan, picked, by_id, meta, named_boxes=(), more=()):
    """R267 round 2 (fix G; R261: a check that only informs is a check nobody acts on): what stops `cards` before a
    card is written, (stops, listed). Stops: an overlay over a click target, a mark or what a line is about (G13, by
    its box, pin or the whole frame); one under a caption's own box as the plan placed it (G15: the plan's captions
    don't know the round's overlays, so the fix may be in the captions); a choice panel's outline never released
    (T6); a value named with its label cut off and no tag beside it (K9). Listed instead: a G13 or G15 finding on a
    piece whose area is only guessed from its edge (`check` measures its drawn extent and fails it there), and any
    finding the piece's review block waives with a reason (review.waive {"G13": "why"}, as for the measured
    checks). `precheck` (R366) adds stage 8's: named_boxes (checks.check_named's, the terms a line names where the
    recording shows them) for G13, and more, other findings sorted the same way (R300's)."""
    from pipeline.edit import checks as ck
    by = {ly["id"]: ly for ly in picked}
    stops, listed = [], []
    g15 = ck.overlay_captions(plan, picked) if (plan.get("captions") or {}).get("cues") else []
    for f in ck.check_overlay_cover(plan, picked, named_boxes) + g15 + ck.check_outlines(picked) + \
            ck.check_value_labels(plan, by_id, picked) + list(more):
        ly = by.get(f.get("id")) or {}
        waive = ((meta.get(f.get("id")) or {}).get("review") or {}).get("waive") or {}
        if f["rule"] in waive:
            listed.append(f"{f['tc']} {f['rule']} waived ({waive[f['rule']]}): {f['what']}")
        elif f["rule"] in ("G13", "G15") and not (ly.get("box") or ly.get("pin") or ck.full_frame(ly)):
            listed.append(f"{f['tc']} {f['rule']} (its area is a guess from its edge; `check` measures it): "
                          f"{f['what']}")
        else:
            stops.append(f"{f['tc']} {f['rule']}: {f['what']}")
    return stops, listed


def collisions(cards, plan, by_id=None):
    """One overlay at a time on the main track, no overlay over a click mark's draw (R51), none over a mark's box and
    no highlighter dim beside one (R255); round 2's: none over a click target, a mark or what a line is about (G13),
    none under a caption's own box (G15), outlines released (T6), values' labels in frame or tagged (K9, with by_id,
    the steps by id). Reported here; `cards` stops on them (overlay_gate) and `check` fails G13 and G15 on what a
    version draws."""
    fps = plan["fps"]
    main = sorted((c for c in cards if c["review"].get("track", "picked") == "picked"), key=lambda c: c["layer"]["t0"])
    lines = ["# Overlay collisions (reported, not enforced)", "", "Times are timecodes on the full sequence.", ""]
    lines.append("## One at a time (main track)")
    n = 0
    for a, b in zip(main, main[1:]):
        if b["layer"]["t0"] < a["layer"]["t1"]:
            n += 1
            lines.append(f"- {a['layer']['id']} ({a['t0_tc']} to {a['t1_tc']}) is still up when {b['layer']['id']} "
                         f"starts at {b['t0_tc']}")
    lines += [] if n else ["- none"]
    lines += ["", "## Arriving during a click mark's draw (R51, R166)"]
    n = 0
    draws = [m for m in plan.get("marks", {}).get("layers", []) if m.get("style") == "draw"]
    for c in main:                                    # an entrance or an item's arrival, not the hold: a piece may
        ly = c["layer"]                               # stay up while marks are drawn beside it
        ev = [("its entrance", ly["t0"], ly["t0"] + 0.5)] + \
             [(f"item {it.get('key', '')}", it["at"], it["at"] + 0.4) for it in ly.get("items", [])]
        hit = [f"{name} at {tc(a, fps)} with the {m['kind']} of {m['step']} drawn at {tc(m['draw0'], fps)}"
               for name, a, b in ev for m in draws if a < m.get("draw1", m["draw0"]) and b > m["draw0"]]
        if hit:
            n += 1
            lines.append(f"- {ly['id']} ({c['t0_tc']} to {c['t1_tc']}): " + "; ".join(hit))
    lines += [] if n else ["- none"]
    lines += ["", "## Over a mark's box (R255: the overlay keeps clear of the marked area)"]
    lines += over_marks(main, plan) or ["- none"]
    lines += ["", "## A highlighter dim beside an overlay (R255, P2: a rectangle or an arrow beside an overlay)"]
    lines += dims_beside(main, plan) or ["- none"]
    from pipeline.edit import checks as ck                # R185, after the cards' holds
    picked = [c["layer"] for c in main]
    lines += ["", "## Over a click target, a mark or what a line is about (G13; `cards` stops on these)"]
    lines += [f"- {f['tc']} {f['what']}" for f in ck.check_overlay_cover(plan, picked)] or ["- none"]
    lines += ["", "## Under a caption's own box (G15: the cues as placed, not a band; `cards` stops on these)"]
    lines += ([f"- {f['tc']} {f['what']}" for f in ck.overlay_captions(plan, picked)]
              if (plan.get("captions") or {}).get("cues") else []) or ["- none"]
    lines += ["", "## A choice panel's outline (T6)"]
    lines += [f"- {f['tc']} {f['what']}" for f in ck.check_outlines(picked)] or ["- none"]
    lines += ["", "## A value's row and column labels (K9)"]
    lines += ([f"- {f['tc']} {f['what']}" for f in ck.check_value_labels(plan, by_id, picked)]
              if by_id and plan.get("narration") else []) or ["- none"]
    lines += ["", "## Up long enough to read (R185)"]
    short = ck.display_time([c["layer"] for c in main])
    lines += [f"- {f['tc']} {f['what']}" for f in short] or ["- none"]
    return "\n".join(lines) + "\n"


def _up_together(ly, m, step=0.2):
    """The times (edit s) both the overlay layer ly and the mark m are up, every step seconds, ends included."""
    a, b = max(ly["t0"], m["draw0"]), min(ly["t1"], m["fade1"])
    if b <= a:
        return []
    n = max(1, int((b - a) / step))
    return [a + (b - a) * k / n for k in range(n + 1)]


def over_marks(main, plan):
    """R255: each overlay on the main track that covers a drawn mark's box (a rectangle, an arrow's tail to head) while
    both are up, through the camera (the marks are drawn on the recording; the overlays sit on the screen). The
    highlighter's dim is the next section's. Reported, not enforced (R149: David judges overlays in Premiere)."""
    from pipeline.edit import checks as ck
    W, H, keys, fps = plan["width"], plan["height"], plan.get("camera") or [], plan["fps"]
    pad = (plan.get("marks", {}).get("style") or {}).get("stroke_px", 5)
    marks = [m for m in plan.get("marks", {}).get("layers", []) if m.get("kind") != "highlight"]
    out = []
    for c in main:
        ly, hit = c["layer"], []
        for m in marks:
            for t in _up_together(ly, m):
                x, y, w, h = screen_area(ly, plan, t)
                if ck._overlap((x, y, x + w, y + h), ck._screen_box(keys, t, ck._mark_box(m), W, H, pad=pad)):
                    hit.append(f"the {'added ' if m.get('added') else ''}{m['kind']} of {m['step']} (up "
                               f"{tc(m['draw0'], fps)} to {tc(m['fade1'], fps)}), from {tc(t, fps)}")
                    break
        if hit:
            out.append(f"- {ly['id']} ({c['t0_tc']} to {c['t1_tc']}) covers " + "; ".join(hit))
    return out


def dims_beside(main, plan):
    """R255, P2: a highlighter (the spotlight dim) up while an overlay on the main track is: beside an overlay the
    mark is a rectangle or an arrow, since the dim would darken the graphic. Reported, not enforced (R149)."""
    fps = plan["fps"]
    dims = [m for m in plan.get("marks", {}).get("layers", []) if m.get("kind") == "highlight"]
    out = []
    for c in main:
        ly = c["layer"]
        hit = [f"{m['step']} ({tc(m['draw0'], fps)} to {tc(m['fade1'], fps)})" for m in dims if _up_together(ly, m)]
        if hit:
            out.append(f"- {ly['id']} ({c['t0_tc']} to {c['t1_tc']}) is up with the highlighter of " + "; ".join(hit)
                       + ": use a rectangle or an arrow there")
    return out


# ----------------------------------------------------------------------------------------------- precheck (R366)
PRECHECK_STEPS = {"cards": "`cards` would stop (before any card is written)",
                  "check": "`check` would fail (every version, from its card alone)",
                  "checks": "Stage 8's overlay checks with the named boxes would find (`pipeline.edit.checks "
                            "--only=overlays`)",
                  "voice": "The voice would be cut short (S12, R415: `pipeline.edit.checks --only=voice`; S13's "
                           "edits on a word's tail are listed below), or pause too long inside a sentence split "
                           "across two lines (S14, R502), or click, drop out or say words twice (R572: "
                           "pipeline.edit.r572)",
                  "boxes": "A box would come after the click or drag on its target, frame a fragment of a named "
                           "title, tab or chart, or cut its text (R567: pipeline.edit.r567)",
                  "lint": "The round's lints would stop it (pipeline.edit.round_lints: the oval's anchors in "
                          "lines.json, R258 and R51's mark order, two camera keys under 0.5 s apart, a zoom shorter "
                          "than its beat)",
                  "stage": "The avatar's stage would stop the final (stage.precheck_quick: its checks that need no "
                           "placement or render, with --avatar; R366)"}
LEFT_TO_RENDER = ["R140: each card's variant, light or dark, from the frame's brightness (`cards`' EditPass stills)",
                  "`check`'s render: R80 (each item changes on its word), R179 (7:1 contrast, nothing see-through), "
                  "R187 (rows and columns lined up), G13 and G15 on the drawn extent, the frame's edge and title-safe, "
                  "the transparency and the finished exit",
                  "`check`'s type check (tsc)"]


def precheck_findings(run, plan, doc, full, manifest, ex_dir, out, avatar=None, named=True, second_reader=True,
                      named_reader=None, timings=None):
    """R366's precheck on a plan held in memory (R625, proposal A1: `precheck` and `tools/video_round.py plan-try`
    run this one function, so a plan-try runs every check the round's precheck stops on, R584). run: the take's
    folder (its recording and logs are read, nothing is written there); plan, doc, full: the plan, the steps doc and
    the overlay manifest as read; manifest: the manifest's path (its exercise's ids aren't another exercise's);
    ex_dir: the exercise's folder (lines.json, pip_*.json); out: where the named frames are kept; avatar: the avatar
    steps file, or None; named False: the named boxes skipped (--no-named); named_reader: a stand-in for
    checks.check_named, called (run, plan, out, second_reader) and returning (findings, named boxes), or raising
    NotRun("needs <what>") where it can't read them: the check is then listed as not run, never silently skipped;
    timings: a dict that receives each part's seconds.
    Returns {"found": [(step, text)] (the stops, each under the PRECHECK_STEPS key that would have stopped on it),
    "listed": [text], "lints": [...], "fixes": [...], "named": the named boxes, "layers": every timed piece, "seen":
    the pieces on the picked track and the plan's own, "x6_tracker": the tracker's line or None, "not_run": [text]}."""
    import time as _time
    from pipeline.edit import checks as ck
    run, ex_dir, out = Path(run), Path(ex_dir), Path(out)
    found, listed, said, not_run = [], [], set(), []      # found: (step, text); said: every line given so far
    clock = [_time.perf_counter()]

    def lap(name):                                        # the seconds since the last lap, under this part's name
        now = _time.perf_counter()
        if timings is not None:
            timings[name] = round(timings.get(name, 0.0) + now - clock[0], 2)
        clock[0] = now

    def add(step, text, line=None):
        found.append((step, text))
        said.update(ln.strip() for ln in text.splitlines())
        if line:                                          # the finding as the gate words it, without the keys before it
            said.add(line)

    other = {i: p for i, p in foreign_ids(manifest).items()   # contract 1; a copy of a manifest kept elsewhere has
             if p.resolve().parent != ex_dir.resolve()}       # its steps' exercise as its own
    clash = sorted({o["id"] for o in full["overlays"]} & other.keys())
    if clash:
        add("cards", "piece ids another exercise's manifest uses: " +
            "; ".join(f"{i} ({_rel(other[i])})" for i in clash))
    layers, meta, track_of, by_id, log = time_cards(plan, doc, full, lambda m: add("cards", m))
    listed += log.warnings
    listed += [f"fixed by rule ({f['rule']}): {f['what']}" for f in log.fixes]
    lap("cards")
    from pipeline.edit import round_lints as rl
    lints = rl.precheck_lints(run, plan, doc, ex_dir, layers=layers)   # loop build 1: a stop unless listed,
    #                                                     its fix named (layers: R569's chapter cards part two moves)
    lap("lints")
    from pipeline.edit import named_area as na                # loop build 2: C2 named, K7 named (no render: the
    lints += na.precheck_lints(run, plan, doc)                # take's own frames, OCR cached per take)
    lap("named_area")
    from pipeline.edit import checks_r643 as k4               # job K4 (David's review of 2026-12-03): R643 (a thing
    lints += k4.precheck_lints(run, plan, doc, out, cards=layers)   # on screen the line names, no mark on it; P1's
    #                                                         full-screen cards from the round, job Q1) and R650 (a
    lap("r643")                                               # caption over the panel the step works in) stop;
    #                                                         R651 (a click's ring cut short), R653 (a gap in a name)
    #                                                         are listed
    for f in lints:
        line = f"{(f['tc'] + ' ') if f['tc'] else ''}{f['rule']}: {f['what']}"
        (add("lint", line) if f.get("stop", True) else listed.append(line))
    libs = library()
    for ly in layers:                                     # `check`, as tools/rebuild/list_keys.py lists its versions
        if meta[ly["id"]]["layout"] == "piece":
            keys = [p.name[:-4] for p in sorted(ITEMS.glob(f"{ly['id']}.*.tsx"))] or [f"{ly['id']}.MISSING"]
        else:
            keys = [f"{ly['id']}.lib"]
        for key in keys:
            lib = libs.get(ly["layout"]) if key.endswith(".lib") else None
            f = REMOTION / lib["file"] if lib else ITEMS / f"{key}.tsx"
            for p in lint(f.read_text(encoding="utf-8"), lib=bool(lib)) if f.exists() else [f"no file {f}"]:
                add("check", f"{key}: {p}")
        waive = meta[ly["id"]].get("review", {}).get("waive") or {}
        for m in ck.display_time([ly]) + ck.check_outlines([ly]):   # the same on every version: once a piece
            line = f"{m['tc']} {m['rule']}: {m['what']}"
            if m["rule"] in waive:
                listed.append(f"{m['tc']} {m['rule']} waived ({waive[m['rule']]}): {m['what']}")
            elif line not in said:
                add("check", f"{', '.join(keys)}: {line}", line)
        for m in ck.past_sentence(plan, [ly], others=layers):   # G26 (R492): never leaving mid-sentence; under 1 s
                                                          # past listed; G25's hand-over to the next piece exempt
            line = f"{m['tc']} {m['rule']}: {m['what']}"
            if m["rule"] in waive:
                listed.append(f"{m['tc']} {m['rule']} waived ({waive[m['rule']]}): {m['what']}")
            elif m["stop"]:
                add("check", f"{', '.join(keys)}: {line}", line)
            else:
                listed.append(line)
    lap("versions")
    named_boxes, x6_tracker = [], None
    if named:                                             # stage 8: the named boxes, off the recording
        out.mkdir(parents=True, exist_ok=True)
        nf, named_boxes, why = named_or_not_run(named_reader or ck.check_named, run, plan, out, second_reader)
        if why:                                           # R625 (A1): said, never silently skipped
            not_run.append(why)
            listed.append(why)
        from pipeline.edit import checks_designed as cdz  # job Q1 (K9, R643): a value a zoomed line names, read on
        for stop, line in cdz.k9_precheck(nf, plan, doc, run):   # screen, with no `values` entry stops here, before
            (add("checks", line, line) if stop else listed.append(line))   # any render; listed on a passed video,
        #                                                   waived by the step's lint ("K9")
        from pipeline.edit import m07
        if m07.on():                                      # R565 (loop build 5b): K7's one 20 px floor stops the
            for f in nf:                                  # round here, before any render; on a passed video, and
                if f["check"] in ("named", "mark_frames") and f["rule"].startswith("K7"):   # the aim, listed
                    line = f"{f['tc']} {f['rule']}: {f['what']}"
                    (add("checks", line, line) if f["rule"] == "K7" else listed.append(line))
    plan_own = [o for o in plan.get("overlays") or [] if o.get("plan_overlay")]   # as run_edit: the plan's own too
    seen = [ly for ly in layers if track_of.get(ly["id"]) == "picked"] + plan_own
    lap("named_frames")
    stops, more = overlay_gate(plan, seen, by_id, meta, named_boxes,
                               ck.check_overlay_building(run, plan, seen) + ck.display_time(plan_own))
    listed += more
    for s in stops:
        if s not in said:
            add("checks", s)
    from pipeline.edit import checks_designed_overlays as cdo   # job Q1 (sub_O): T7's hold (R603) and G25's
    for m in cdo.run(plan, seen, want=("finished_hold", "handover_gap"), by_id=by_id,   # hand-over gap, listed
                     reviews={i: mt.get("review") or {} for i, mt in meta.items()}):     # (G28 reads the round's
        listed.append(f"{m['tc'] or '(no time)'} {m['rule']}: {m['what']}")           # stills: run_edit's)
    lap("overlay_gate")
    v_stops, v_listed = voice_edge_findings(run, plan)   # S13 (R418), S12 (job Q1, Y1's proposals 2 and 3)
    for s in v_stops:
        add("voice", s)
    listed += v_listed
    for m in ck.check_voice_cut(run, plan):            # S12 (R415): a line whose played part ends before its
        add("voice", f"{m['tc']} {m['rule']}: {m['what']}")   # recording does, unless the tail is silence
    for m in ck.check_mid_sentence(plan):              # S14 (R502): a long silence inside a sentence split across
        add("voice", f"{m['tc']} {m['rule']}: {m['what']}")   # two lines
    for m in ck.check_heard_silence(plan):             # S4 (build 4a): heard silence at or over the ceiling, on the
        add("voice", f"{m['tc']} {m['rule']}: {m['what']}")   # plan's word timing (a step made silent leaves its gap)
    from pipeline.edit import r572                     # R572 (S15, 2026-11-14): a syllable before a line's first
    for m in r572.plan_findings(run, plan):            # word (a click), a drop-out inside a sentence, words said
        line = f"{(m['tc'] + ' ') if m.get('tc') else ''}{m['rule']} {m['check']}: {m['what']}"   # twice: a stop;
        (add("voice", line) if m.get("stop", True) else listed.append(line))   # a clip with no verdict: listed
    lap("voice")
    from pipeline.edit import r567                     # R567 (2026-11-14): a box whole before the click or drag on
    try:                                               # its target; a box round a named term's visible whole, never
        boxes = r567.check(run, plan, by_id={s["id"]: s for s in doc["steps"]})   # across its text
    except Exception as e:                             # not measured: a stop, so the round can't pass unchecked
        boxes = []
        add("boxes", f"R567 not run: {type(e).__name__}: {str(e)[-200:]}")
    for m in boxes:                                    # its stops stop the round; "R567 listed" ones are listed
        line = f"{(m['tc'] + ' ') if m.get('tc') else ''}{m['rule']} {m['check']}: {m['what']}"
        (add("boxes", line) if m.get("stop") else listed.append(line))
    lap("boxes")
    if avatar:                                         # R366: the avatar stage's checks that need no render
        import tempfile
        from pipeline.edit import avatar as av, stage as stg
        adoc = json.loads(Path(avatar).read_text(encoding="utf-8"))
        for seq, lid, uw, why in av.stale_carries(adoc):   # R479: the steps file's carry against the line as voiced
            add("stage", f"{seq}'s carry_into ({lid}, until {uw!r}): {why}; the stage's render would stop on it "
                         "(R205: set until_word to the word the carry stops before)")
        chapter = next((ly for ly in sorted(layers, key=lambda x: x.get("t0", 0))
                        if ly.get("layout") == "chapter_card"), None)
        ends = [round(c["end"] * plan["fps"]) for c in (plan.get("captions") or {}).get("cues") or []]
        with tempfile.TemporaryDirectory(prefix="aidv-stage-precheck-") as tmp:
            got = stg.precheck_quick(run, adoc, plan, chapter, ends, tmp, named=named_boxes,
                                     cards=[ly for ly in layers if track_of.get(ly["id"]) == "picked"])
        if got["stop"]:
            add("stage", got["stop"])
        listed += [f"R294 (W7, the stage's own review stops on it): {f['what']}" for f in got["still"]]
        listed += got["notes"]
        x6_tracker = (got.get("corners") or {}).get("tracker")   # R565 (the switch): the corners' further stops
    else:                                                # and the tracker's line are in got's notes
        from pipeline.edit import m07
        if m07.on() and any(ex_dir.glob("pip_*.json")):  # R565 (loop build 5b): the oval's corner from the
            from pipeline.edit import pip as pip_                # plan, before any render, without --avatar too
            cr = pip_.precheck_corners(plan, ex_dir, named_boxes,   # the picked cards too (loop build 5c); the
                                       cards=[ly for ly in layers if track_of.get(ly["id"]) == "picked"],
                                       run_dir=run)                 # run: its recording for R625's A3 (listed)
            for s_ in cr["stops"]:
                add("stage", s_)
            listed += cr["listed"]
            x6_tracker = cr["tracker"]
            if x6_tracker:
                listed.append(f"tracker (X6, R565): {x6_tracker}")
    lap("stage")
    return {"found": found, "listed": listed, "lints": lints, "fixes": log.fixes, "named": named_boxes,
            "layers": layers, "seen": seen, "x6_tracker": x6_tracker, "not_run": not_run}


class NotRun(Exception):
    """A check the plan-try can't run from what is on disk (R625, A1): its message says what it needs."""


def voice_edge_findings(run, plan, passed=None):
    """The round's precheck lines for a voice edit on a word (job Q1, Y1's proposals 2 and 3; 21's r9: the run-on trim
    cut p4.19's "dots" 0.03 s before its end, and the precheck only listed it): (stops, listed).
    - S13 (R418, checks.check_voice_edges): the plan's own edit (a trim, a beat's split, a butt) in a word's decay
      stops when louder than checks.EDGE_STOP_DB (-30 dB, R680 (3)), and is listed at or under it; a clip's own end
      (the voicing build's trims, one finding for them all) stays listed, as before.
    - S12, S13 (checks.check_run_on, on the plan's word timing): a last word cut, or a next line whose clip starts on
      it, stops.
    On a passed video (checks.passed_video) each stop is listed instead, "<rule> listed"."""
    from pipeline.edit import checks as ck
    passed = ck.passed_video(plan) if passed is None else passed
    stops, listed = [], []
    as_listed = lambda m, line: line.replace(f" {m['rule']}:", f" {m['rule']} listed:", 1)
    for m in ck.check_voice_edges(run, plan):
        line = f"{m['tc']} {m['rule']}: {m['what']}"
        if m.get("edit") == "plan" and not m["rule"].endswith(" listed"):   # R680 (3): at or under
            (listed.append(as_listed(m, line)) if passed else stops.append(line))   # checks.EDGE_STOP_DB, listed
        else:
            listed.append(line)
    for m in ck.check_run_on(plan):
        line = f"{m['tc']} {m['rule']}: {m['what']}"
        (listed.append(as_listed(m, line)) if passed else stops.append(line))
    return stops, listed


def named_or_not_run(reader, run, plan, out, second_reader=True):
    """The named frames' (findings, named boxes, None) from reader (checks.check_named, or a plan-try's stand-in), or
    ([], [], the line that says the check wasn't run and what it needs) when the reader raises NotRun (R625, A1: a
    check the plan-try can't run is listed as not run, never silently skipped)."""
    try:
        nf, boxes = reader(run, plan, out, second_reader=second_reader)
        return nf, boxes, None
    except NotRun as e:
        return [], [], ("K7 and K9 on the named frames (checks.check_named: a named term or a mark's text under "
                        f"20 px, R565) not run in plan-try: {e}; G13 is judged without the named boxes and the "
                        "oval's corners without them")


def precheck_report(got, plan, where, named=True):
    """overlay_precheck.md's lines for precheck_findings' result. where: the sentence naming the plan, the manifest
    and the steps it was run on."""
    found, listed = got["found"], got["listed"]
    L = [f"# Overlay precheck: {plan['run_id']}", "",
         f"{where}; {len(got['layers'])} pieces timed, {len(got['seen'])} on the picked track; "
         + (f"{len(got['named'])} named boxes off the recording." if named else "named boxes skipped (--no-named).")
         + " Times are timecodes on the full sequence.", ""]
    for k, head in PRECHECK_STEPS.items():
        fs = [t for s, t in found if s == k]
        L += [f"## {head} ({len(fs)})", ""] + ([f"- {t}" for t in fs] or ["- none"]) + [""]
    L += ["## Listed, not stopping", ""] + ([f"- {w}" for w in dict.fromkeys(listed)] or ["- none"]) + [""]
    L += ["## Left to the round (needs the overlay drawn)", ""] + [f"- {x}" for x in LEFT_TO_RENDER] + [""]
    return L


def cmd_precheck(a):
    """R366: the overlay round's checks that need no render, run straight after the plan, before the layers exist:
    what `cards` stops on (time_cards, every stop collected, not only the first); what `check` fails on from a card
    alone (R185's display time, T6, the lint of each version's file); and stage 8's overlay checks with the named
    boxes (pipeline.edit.checks --only=overlays: G13 against the terms a line names where the recording shows them,
    G15, T6, K9, R300), read off the recording through the camera, not a render, and sorted as the gate sorts (a
    waived finding, or a G13 or G15 on a piece whose area is a guess, is listed). A line one step already gave isn't
    repeated. What needs the overlay drawn stays with the round (LEFT_TO_RENDER). Writes <out>/overlay_precheck.md
    and .json (out: the plan's checks/ by default, where the line check keeps the same named frames); exits 1 on any
    stop, each under the step that would have stopped on it. The checks themselves are precheck_findings' (R625, A1:
    `tools/video_round.py plan-try` runs the same function on its plan in memory)."""
    from pipeline.edit import round_lints as rl
    run = Path(a.run).resolve()
    pp = Path(a.plan).resolve() if a.plan else run / "edit_plan.json"
    manifest = Path(a.manifest).resolve()
    steps = Path(a.steps).resolve() if a.steps else manifest.parent / "steps_full.json"   # as init
    out = Path(a.out).resolve() if a.out else pp.parent / "checks"
    plan = json.loads(pp.read_text(encoding="utf-8"))
    doc = json.loads(steps.read_text(encoding="utf-8"))
    full = json.loads(manifest.read_text(encoding="utf-8"))
    got = precheck_findings(run, plan, doc, full, manifest, steps.parent, out, avatar=a.avatar, named=not a.no_named,
                            second_reader=not a.no_second_reader)
    found, listed = got["found"], got["listed"]
    L = precheck_report(got, plan, f"R366, straight after the plan: `{_rel(pp)}` with `{_rel(manifest)}` and "
                                   f"`{_rel(steps)}`", named=not a.no_named)
    out.mkdir(parents=True, exist_ok=True)
    (out / "overlay_precheck.md").write_text("\n".join(L), encoding="utf-8")
    write_json(out / "overlay_precheck.json", {"plan": _rel(pp), "manifest": _rel(manifest), "steps": _rel(steps),
                                               "stops": [{"step": s, "text": t} for s, t in found],
                                               "listed": list(dict.fromkeys(listed)),
                                               "named_boxes": len(got["named"]), "lints": got["lints"],
                                               "fixes": got["fixes"], "x6_tracker": got["x6_tracker"]})
    for s, t in found:
        print(f"STOP ({PRECHECK_STEPS[s].split(' would')[0]}): {t}")
    print(f"{len(found)} stop(s), {len(dict.fromkeys(listed))} listed"   # loop build 5e: each listed kind counted
          + (f" ({rl.listed_kinds(listed)})" if listed else "") + f"; report -> {out / 'overlay_precheck.md'}")
    return 1 if found else 0


# ------------------------------------------------------------------------------------------------------ check
LIB_IMPORTS =re.compile(r"^(react|remotion|@remotion/(paths|shapes|layout-utils|transitions)|\.\./camera|\.\./track|"
                         r"\./(kit|pieces|pinned|geo|tokens\.json|vendor/.+|data/.+))$")


def library():
    return json.loads((REMOTION / "review" / "library.json").read_text(encoding="utf-8"))["layouts"]


MIN_PX = json.loads((REMOTION / "src" / "overlays" / "tokens.json").read_text(encoding="utf-8"))["type"]["minPx"]
DIM_ALPHA = round(255 * json.loads((REMOTION / "src" / "overlays" / "tokens.json").read_text(encoding="utf-8"))["color"]
                  ["dimOpacity"])                     # R368: a card's full-frame dim, at its full strength


def undim(im):
    """R368: a dimmed card's still with its dim taken out of the alpha (at full strength, as at mid-hold): what the
    card itself draws, for the measures that read solid or visible pixels (Fable's R108 review: the shadow over the
    dim crossed 128, and the dim alone counted as visible)."""
    out = im.copy()
    out.putalpha(im.getchannel("A").point(lambda v: max(0, round((v - DIM_ALPHA) * 255 / (255 - DIM_ALPHA)))))
    return out
COLOUR_WORDS = r"white|black|red|green|blue|gray|grey|orange|yellow|purple|pink|brown|navy|teal|gold|silver|cyan|magenta"
LINT_MORE = [  # holes Fable's harness review found (R108)
    (r"""['"`]#['"`]\s*\+|\+\s*['"`]#""", "a hex colour built by concatenation: colours from look(o.variant) or ACCENT"),
    (r"\b(rgba?|hsla?)\(\s*\d", "a literal rgb()/hsl() colour: colours from look(o.variant) or ACCENT (kit's rgba(hex, a) "
                                "with a token is fine)"),
    (rf"""(color|background|backgroundColor|fill|stroke|borderColor)\s*:\s*['"`]({COLOUR_WORDS})['"`]""",
     "a named colour: colours from look(o.variant) or ACCENT"),
    (rf"""['"`][^'"`\n]*\bsolid\s+({COLOUR_WORDS})\b""", "a named colour in a border: colours from look(o.variant)"),
    (r"(?<![\w-])font\s*:", "the font: shorthand: use FONT.* and fontSize"),
    (r"""\bfontSize\s*:\s*['"`]\s*([0-9]|[1-3][0-9]|4[0-7])(\.\d+)?px""", "a fontSize under 48 px (R161)"),
    (r"\bfontSize\s*:[^,}\n]*\*\s*0?\.\d", "a fontSize scaled down: nothing under 48 px (R161)"),
    (r"""\bimport\s+['"]|\brequire\s*\(|\bimport\s*\(""", "a side-effect, require() or dynamic import"),
]


def strip_comments(src):
    """The code without // and /* */ comments (a comment that names a banned word isn't the banned thing)."""
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    return re.sub(r"(^|[^:'\"`\\])//[^\n]*", r"\1", src, flags=re.M)


def lint(src, lib=False):
    code = strip_comments(src)
    problems = [why for pat, why in LINT + LINT_MORE if re.search(pat, code)]
    for m in re.finditer(r"fontSize\s*:\s*(\d+)", code):
        if int(m.group(1)) < MIN_PX:
            problems.append(f"fontSize {m.group(1)}: nothing under {MIN_PX} px at 1080p (tokens type.minPx, R161)")
    for m in re.finditer(r"""from\s+['"]([^'"]+)['"]""", code):
        mod = m.group(1)
        rest = re.sub(r"^(\.\./)+|^\./", "", mod)
        if not (LIB_IMPORTS if lib else ALLOWED_IMPORTS).match(mod) or ".." in rest.split("/"):
            problems.append(f"import from {mod!r}: only react, remotion, @remotion/paths|shapes|layout-utils|"
                            "transitions, and ../../src/camera or ../../src/overlays/(kit|pieces|pinned|geo|tokens|vendor)")
    if not lib and not re.search(r"export\s+const\s+Piece\b", code):
        problems.append("no `export const Piece: React.FC<{o: PieceLayer}>`")
    return list(dict.fromkeys(problems))


def tsc_errors(rel):
    """Type errors in one file (and what it imports), from a tsconfig of its own: quicker than the whole project,
    and another builder's broken file can't show up here. A type check that doesn't run is an error, not a pass."""
    cfg = REMOTION / "review" / "_tsc" / (re.sub(r"[^\w.-]", "_", rel) + ".json")
    writable(cfg).parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text(json.dumps({"extends": "../../tsconfig.json", "compilerOptions": {"noEmit": True},
                               "files": ["../../" + rel, "../../remotion-env.d.ts"], "include": []}), encoding="utf-8")
    r = subprocess.run(["npx", "tsc", "-p", cfg.relative_to(REMOTION).as_posix(), "--pretty", "false"],
                       cwd=REMOTION, capture_output=True, text=True, shell=True)
    out = (r.stdout or "") + (r.stderr or "")
    errs = [ln for ln in out.splitlines() if re.search(r"\(\d+,\d+\): error TS", ln)]
    if r.returncode and not errs:
        errs = [f"the type check didn't run: {out.strip()[-400:]}"]
    return errs, out


def entry_for(keys, name, layouts=None):
    """A generated entry: the library compositions (review/library.json) whose files exist, or only `layouts`, and
    the builders' items `keys`."""
    ENTRIES.mkdir(parents=True, exist_ok=True)
    lib = {k: v for k, v in library().items() if (REMOTION / v["file"]).exists() and (layouts is None or k in layouts)}
    lines = ["// Written by tools/overlay_review.py; don't edit.", "import {registerRoot} from 'remotion';",
             "import {AnyFC, ReviewRoot, setItems} from '../ReviewClip';"]
    lines += [f"import {{{v['export']} as L{i}}} from '../../{v['file'][:-4]}';" for i, (k, v) in enumerate(lib.items())]
    lines += [f"import {{Piece as P{i}}} from '../items/{k}';" for i, k in enumerate(keys)]
    lines.append("setItems({" + ", ".join(f"{k}: L{i} as AnyFC" for i, k in enumerate(lib)) + "}, {" +
                 ", ".join(f"{json.dumps(k)}: P{i} as AnyFC" for i, k in enumerate(keys)) + "});")
    lines.append("registerRoot(ReviewRoot);")
    p = writable(ENTRIES / f"{name}.ts")
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def sync_public(cards):
    """The art files the cards name (props.art: file names in ART, Section A's research/overlay_ideas/qs1a/art/),
    copied into the review bundle's public dir."""
    writable(PUBLIC).mkdir(parents=True, exist_ok=True)
    for c in cards:
        art = c["layer"].get("art")
        names = [n for n in (art.values() if isinstance(art, dict) else []) if isinstance(n, str)]
        vid = c["layer"].get("video")                     # a generated clip (Aside's video mode), from the library
        if isinstance(vid, dict) and vid.get("main"):
            names.append(vid["main"])
        for name in names:
            src = next((d / name for d in (ART, VIDEO_LIB) if (d / name).exists()), None)
            # a re-made picture under the same name is copied again: copying only a missing name rendered round 1's
            # goal and hint cards in N24's round 2 (2026-11-27), the new box fitted around the old picture
            if src and (not (PUBLIC / name).exists() or sha256_of(src) != sha256_of(PUBLIC / name)):
                shutil.copy2(src, writable(PUBLIC / name))


def run_render(entry, jobs, plan):
    jp = REVIEW / "_tmp" / f"jobs_{entry.stem}.json"
    write_json(jp, {"common": {"fps": plan["fps"], "width": plan["width"], "height": plan["height"],
                               "durationInFrames": plan["durationInFrames"], "camera": plan.get("camera")},
                    "jobs": jobs})
    from pipeline.edit import render_tmp                 # R625: the renderer's temp folders removed here (04-C)
    with render_tmp.own("review") as tmp:
        r = subprocess.run(["node", "review/render.mjs", str(entry.relative_to(REMOTION)).replace("\\", "/"),
                            str(jp), str(PUBLIC)], cwd=REMOTION, capture_output=True, text=True,
                           env=render_tmp.env(tmp))
    res = {}
    for ln in (r.stdout or "").splitlines():
        try:
            o = json.loads(ln)
            res[o["key"]] = o
        except (json.JSONDecodeError, KeyError):
            pass
    if r.returncode and not res:
        raise SystemExit(f"render failed: {(r.stderr or r.stdout)[-3000:]}")
    return res


def check_times(ly):
    """The times a version is looked at: in, each item's word just before and after, mid-hold, out."""
    t0, t1 = ly["t0"], ly["t1"]
    ts = [("in", min(t1, t0 + 0.6))]
    items = ly.get("items", [])
    for i, it in enumerate(items):
        nxt = items[i + 1]["at"] if i + 1 < len(items) else t1 - 0.6
        ts += [(f"item{i}_{it.get('key', i)}_before", max(t0, it["at"] - 0.05)),
               (f"item{i}_{it.get('key', i)}_after", min(t1, it["at"] + 0.12)),   # R80: on its word, within 0.1 s
               (f"item{i}_{it.get('key', i)}_late", min(t1, it["at"] + 0.35))]    # a thin line drawing on starts faint
        # settled: entrances (0.5 s) and the part's own fade done, before the next part or the exit (the measured
        # checks look here and at mid-hold, never at a fade: Fable's round 8 review); none when the next part comes
        # within 0.45 s, since it would land in this one's fade
        s_ = min(t1 - 0.6, it["at"] + 0.9, nxt - 0.05)
        if s_ - it["at"] >= 0.45:
            ts.append((f"item{i}_{it.get('key', i)}_set", s_))
    ts += [("hold", (max([t0] + [it["at"] for it in ly.get("items", [])]) + t1) / 2), ("out", max(t0, t1 - 0.04))]
    return ts


def cmd_check(a):
    from PIL import Image, ImageChops, ImageDraw
    key = a.key
    pid = key.split(".")[0]
    card = json.loads((REVIEW / "cards" / f"{pid}.json").read_text(encoding="utf-8"))
    ly = card["layer"]
    is_lib = key.endswith(".lib")                         # a library composition: its file in review/library.json
    f = REMOTION / library()[ly["layout"]]["file"] if is_lib else ITEMS / f"{key}.tsx"
    plan = load_plan()
    fps = plan["fps"]
    rep = {"key": key, "piece": pid, "file": str(f), "problems": [], "warnings": [], "stills": [],
           "sha256": sha256_of(f), "layer": layer_hash(ly)}
    if not f.exists():
        rep["problems"].append(f"no file {f}")
    else:
        rep["problems"] += lint(f.read_text(encoding="utf-8"), lib=is_lib)
        mine, _ = tsc_errors(f.relative_to(REMOTION).as_posix())
        rep["problems"] += [f"type error: {ln}" for ln in mine]
    if not rep["problems"]:
        times = check_times(ly)
        out = REVIEW / "checks" / key
        shutil.rmtree(writable(out), ignore_errors=True)
        sync_public([card])
        jobs = [{"key": key, "version": "lib" if is_lib else key, "layer": ly, "clip": None,
                 "stills": [{"frame": round(t * fps), "out": str(out / f"raw_{name}.png")} for name, t in times]}]
        entry = entry_for([] if is_lib else [key], f"check-{key}", layouts=[ly["layout"]] if is_lib else [])
        res = run_render(entry, jobs, plan).get(key, {"ok": False, "error": "no result"})
        if not res["ok"]:
            rep["problems"].append(f"render error: {res.get('error')}")
        else:
            bg = frames_of([t for _, t in times], plan)
            raw = {name: Image.open(out / f"raw_{name}.png").convert("RGBA") for name, _ in times}
            for name, t in times:
                frame = Image.open(bg[round(t * fps)]).convert("RGBA")
                frame.alpha_composite(raw[name])
                p = out / f"{name}.png"
                frame.convert("RGB").save(p)
                rep["stills"].append({"name": name, "tc": tc(t, fps), "file": str(p)})
            full = ly.get("full_frame") or ly.get("layout") == "chapter_card"
            visible = lambda im: sum(im.getchannel("A").histogram()[9:])          # pixels with alpha above 8
            see = DIM_ALPHA + 9 if ly.get("dim") else 1   # R368: a card's dim is the screen, seen through
            hold = undim(raw["hold"]) if ly.get("dim") else raw["hold"]   # the card itself at mid-hold
            for name, im in raw.items():
                clear = sum(im.getchannel("A").histogram()[:see]) / (im.width * im.height)
                if not full and clear < 0.25 and name not in ("out",):
                    rep["problems"].append(f"{name}: only {clear:.0%} of the frame is transparent (not an overlay?)")
            if visible(hold) < 200:
                rep["problems"].append("nothing is visible at mid-hold")
            if visible(raw["out"]) > 2000:
                rep["problems"].append(f"still visible at its last frame {tc(ly['t1'], fps)}: the exit isn't finished")
            for i, it in enumerate(ly.get("items", [])):
                k = f"item{i}_{it.get('key', i)}"
                changed = lambda b: sum(ImageChops.difference(raw[k + "_before"], raw[k + b]).convert("L")
                                        .histogram()[25:]) >= 300
                if not changed("_after") and not changed("_late"):
                    rep["problems"].append(f"item {it.get('key', i)!r} ({it.get('text')!r}): nothing changes at its "
                                           f"word, {tc(it['at'], fps)} (R80)")
                elif not changed("_after"):
                    rep["warnings"].append(f"item {it.get('key', i)!r}: barely visible 0.1 s after its word "
                                           f"{tc(it['at'], fps)}; clear by 0.35 s (a slow draw-on?)")
            # R179, R187, R185: the measured checks (pipeline.edit.checks) on the stills at each item's word and
            # mid-hold: text at 7:1 with nothing see-through behind it, rows and columns lined up, no last line of one
            # or two words under a full one (R451, G31), the last part up long enough. A false alarm is waived in the
            # manifest's review block ("waive": {"R187": "why"}).
            from pipeline.edit import checks as ck
            waive = card["review"].get("waive") or {}
            look = [(n, t) for n, t in times if n.endswith("_set") or n == "hold"]
            ocrd = ck.ocr_many([out / f"{n}.png" for n, _ in look])
            measured = ck.see_through(out / "raw_hold.png", dict(times)["hold"], "mid-hold: ") if not full else []
            for n, t in look:
                comp, alpha = out / f"{n}.png", out / f"raw_{n}.png"
                measured += ck.text_contrast(comp, alpha, t, words=ocrd[str(comp)])
                measured += ck.alignment(comp, alpha, t, words=ocrd[str(comp)])
                measured += ck.balanced_wrap(comp, alpha, t, words=ocrd[str(comp)])   # R451, G31
            measured += ck.display_time([ly])
            # R267 round 2: T6, a choice panel's outline released; G13 and G15 on what the version draws (its solid
            # pixels at mid-hold, not the card's box or edge band): clear of click targets, marks and what a line is
            # about, and of every caption's own box as the plan placed it (not the old fixed band from y 870)
            measured += ck.check_outlines([ly])
            bbox = hold.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()   # solid, not shadow
            areas = {ly["id"]: bbox} if bbox and not full else None
            measured += ck.check_overlay_cover(plan, [ly], areas=areas)
            measured += ck.overlay_captions(plan, [ly], areas=areas)
            seen_m = set()
            for m in measured:                            # one line per word or row, at its first still
                k = (m["rule"], m["what"])
                if k in seen_m:
                    continue
                seen_m.add(k)
                line = f"{m['rule']} {m['tc'] or ''}: {m['what']}"
                if m["rule"] in waive:
                    rep["warnings"].append(f"waived ({waive[m['rule']]}): {line}")
                else:
                    rep["problems"].append(line)
            rep["measured"] = measured
            if bbox and not full:
                # G15: inside title-safe, a failure, not a warning (S3's storm chip ran off the frame and passed);
                # touching the frame's edge (text cut off) is never waived, the rest may be in review.waive "G15"
                if bbox[0] <= 0 or bbox[1] <= 0 or bbox[2] >= plan["width"] or bbox[3] >= plan["height"]:
                    rep["problems"].append(f"G15: touches the frame's edge at mid-hold (cut off): {bbox}")
                elif bbox[0] < 90 or bbox[2] > plan["width"] - 90 or bbox[1] < 50:    # title-safe 96/54, 6 px slack
                    line = f"G15: outside title-safe at mid-hold: {bbox}"
                    (rep["warnings"].append(f"waived ({waive['G15']}): {line}") if "G15" in waive
                     else rep["problems"].append(line))
            from PIL import ImageFont
            font = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 26)
            sheet = Image.new("RGB", (960 * 2, 540 * ((len(times) + 1) // 2)), (20, 20, 20))
            for i, s in enumerate(rep["stills"]):
                im = Image.open(s["file"]).resize((960, 540))
                d = ImageDraw.Draw(im)
                d.rectangle((0, 0, 960, 38), fill=(20, 20, 20))
                d.text((10, 3), f"{s['name']}   {s['tc']}", font=font, fill=(255, 220, 0))
                sheet.paste(im, ((i % 2) * 960, (i // 2) * 540))
            sheet.save(out / "sheet.png")
            rep["sheet"] = str(out / "sheet.png")
    rep["status"] = "pass" if not rep["problems"] else "fail"
    write_json(REVIEW / "checks" / f"{key}.json", rep)
    print(json.dumps({k: rep[k] for k in ("key", "status", "problems", "warnings")} | {"sheet": rep.get("sheet")},
                     indent=1, ensure_ascii=False))
    return 0 if rep["status"] == "pass" else 1


# ----------------------------------------------------------------------------------------------------- render
def passing():
    keys = []
    cards = {c["layer"]["id"]: c["layer"] for c in json.loads((REVIEW / "cards.json").read_text(encoding="utf-8"))}
    for p in sorted((REVIEW / "checks").glob("*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        if r.get("status") == "pass" and Path(r["file"]).exists() and r.get("sha256") == sha256_of(Path(r["file"])) \
                and r["piece"] in cards and r.get("layer") == layer_hash(cards[r["piece"]]):
            keys.append(r["key"])                         # a file edited, or a card re-timed, since its check: again
    return keys


def layer_hash(ly):
    """What a clip is rendered from besides the code: the whole card layer (times, items, variant, props)."""
    import hashlib
    return hashlib.sha256(json.dumps(ly, sort_keys=True).encode("utf-8")).hexdigest()


def sha256_of(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() if Path(path).exists() else None


def cmd_render(a):
    plan = load_plan()
    fps, N = plan["fps"], plan["durationInFrames"]
    cards = {c["layer"]["id"]: c for c in json.loads((REVIEW / "cards.json").read_text(encoding="utf-8"))}
    log = REVIEW / "render_log.json"
    done = json.loads(log.read_text(encoding="utf-8")) if log.exists() else {}
    built = sorted(OUT.glob("*_full.prproj"))
    if built:                   # R61: a built project uses these clips (David may have it open); fixes go to a new round
        raise SystemExit(f"{built[0]} is built; this round's clips aren't re-rendered (R61). Start the next review "
                         "round for changes (`init` and --review; Section A's: REVIEW, SOURCE_ROUND at the top of "
                         "this file)")
    writable(OUT / "overlays")
    if a.keys:
        keys = a.keys
    else:                       # every version that passed its check, unless its clip is already of this very file
        files = {json.loads(p.read_text(encoding="utf-8"))["key"]: json.loads(p.read_text(encoding="utf-8"))["file"]
                 for p in (REVIEW / "checks").glob("*.json")}
        ok = passing()
        stale = sorted(r["key"] for r in (json.loads(p.read_text(encoding="utf-8"))
                                          for p in (REVIEW / "checks").glob("*.json"))
                       if r.get("status") == "pass" and r["piece"] in cards and r["key"] not in ok
                       and r.get("sha256") == sha256_of(Path(r["file"])))
        if stale:               # passed, same file, but its card was re-timed since (Fable's R108 review, item 1)
            print(f"check again first (the card changed since the check): {' '.join(stale)}")
        left_out = sorted(p for p in cards if not any(pid_of(k) == p for k in ok))
        if left_out:            # the round would build without them, saying only "N of N clips rendered" (2026-10-30)
            raise SystemExit(f"{' '.join(left_out)}: no version has a current passing check, so the round would be built "
                             "without them: check again any listed above, fix the rest (checks/<key>.json), or take a "
                             "piece out of the manifest; render --keys renders named versions regardless")
        keys = [k for k in ok if pid_of(k) in cards and (a.all or not done.get(k, {}).get("ok")
                or done[k].get("sha256") != sha256_of(files[k])
                or done[k].get("layer") != layer_hash(cards[pid_of(k)]["layer"]))]   # an item's time counts too
        print(f"{len(keys)} version(s) to render ({len(ok) - len(keys)} already rendered from the same file)")
    sync_public(list(cards.values()))
    items = [k for k in keys if not k.endswith(".lib")]
    index_p = WORK / "clip_index.json"   # clip name -> version key; kept with the blind key, not beside the project
    index = json.loads(index_p.read_text(encoding="utf-8")) if index_p.exists() else {}
    jobs = []
    for k in keys:
        ly = cards[pid_of(k)]["layer"]
        a_, b_ = round(ly["t0"] * fps), min(N - 1, round(ly["t1"] * fps))
        name = blind_name(k)                              # refuses a builder the blind key doesn't know
        for old in [n for n, v in index.items() if v == k and n != name]:   # a renamed version's old clip goes
            (OUT / "overlays" / f"{old}.mov").unlink(missing_ok=True)       # (this round's only: R61)
            index.pop(old)
        index[name] = k
        (OUT / "overlays").mkdir(parents=True, exist_ok=True)
        jobs.append({"key": k, "version": "lib" if k.endswith(".lib") else k, "layer": ly, "stills": [],
                     "clip": {"a": a_, "b": b_, "out": str(OUT / "overlays" / f"{name}.mov")}})
    write_json(index_p, index)
    layouts = sorted({cards[pid_of(k)]["layer"]["layout"] for k in keys if k.endswith(".lib")})
    try:
        res = run_render(entry_for(items, "wave", layouts=layouts), jobs, plan)
    except SystemExit as e:                               # one file can break a whole bundle: then one at a time
        print(f"the wave's bundle failed ({str(e)[:300]}); rendering each version on its own")
        res = {}
        for j in jobs:
            k = j["key"]
            lib = k.endswith(".lib")
            try:
                res.update(run_render(entry_for([] if lib else [k], f"one-{k}", layouts=[j["layer"]["layout"]]
                                                if lib else []), [j], plan))
            except SystemExit as e1:
                res[k] = {"key": k, "ok": False, "error": str(e1)[:2000]}
    for k, r_ in res.items():                             # what each clip was made from, for the next pass
        rep = json.loads((REVIEW / "checks" / f"{k}.json").read_text(encoding="utf-8"))
        ly = cards[pid_of(k)]["layer"]
        r_.update({"sha256": sha256_of(rep["file"]), "t0": ly["t0"], "t1": ly["t1"], "layer": layer_hash(ly)})
    old = done
    old.update(res)
    write_json(log, old)
    bad = [k for k, r in res.items() if not r["ok"]]
    print(f"{len(res) - len(bad)} of {len(jobs)} clips rendered -> {OUT / 'overlays'}" +
          (f"; failed: {bad}" if bad else ""))


# -------------------------------------------------------------------------------------------- xml and build
def cmd_xml(a=None):
    """The source round's full sequence with the review tracks above its own (its Caption titles track keeps its name
    and index, since the panel inserts the titles by name). Clips on a track never overlap: each track is
    lane-packed. --require-picks (Claude's picks, R245): stop, before anything is written, on a piece of the picked
    track with several builder versions and no pick in the work folder's picks.json, or a pick naming none of its
    clips."""
    from pipeline.edit import premiere as pm
    writable(OUT)
    plan = load_plan()
    fps, W, H, N = plan["fps"], plan["width"], plan["height"], plan["durationInFrames"]
    (src,) = [p for p in SOURCE_ROUND.glob("*_full.xml") if p.name != "captions_full.xml"]
    tree = ET.parse(src)
    root = tree.getroot()
    full = next(s for s in root.iter("sequence") if (s.findtext("name") or "").endswith(" full"))
    video = full.find("./media/video")
    ids = pm.Ids()
    ids.n = max([int(m) for m in re.findall(r'id="clipitem-(\d+)"', src.read_text(encoding="utf-8"))] or [0]) + 1000
    nfile = [max([int(m) for m in re.findall(r'id="file-(\d+)"', src.read_text(encoding="utf-8"))] or [0]) + 1000]

    def file_el(parent, path, frames):
        nfile[0] += 1
        f = pm.sub(parent, "file", id=f"file-{nfile[0]}")
        pm.sub(f, "name", Path(path).name)
        pm.sub(f, "pathurl", pm.pathurl(path))
        pm.rate(f, fps)
        pm.sub(f, "duration", frames)
        sc = pm.sub(pm.sub(pm.sub(f, "media"), "video"), "samplecharacteristics")
        pm.rate(sc, fps)
        for k, v in (("width", W), ("height", H), ("anamorphic", "FALSE"), ("pixelaspectratio", "square"),
                     ("fielddominance", "none")):
            pm.sub(sc, k, v)

    cards = {c["layer"]["id"]: c for c in json.loads((REVIEW / "cards.json").read_text(encoding="utf-8"))}
    picks_p = WORK / "picks.json"                       # names the picked model: kept with the blind key
    picks = json.loads(picks_p.read_text(encoding="utf-8")) if picks_p.exists() else {}
    letters = blind()
    index_p = WORK / "clip_index.json"
    index = json.loads(index_p.read_text(encoding="utf-8")) if index_p.exists() else {}
    # Where each clip goes: a piece's card names its track ("picked" unless it's an alternate, a map extra, a video
    # prop...). On the picked track a piece shows one version: its library composition, else picks.json's choice,
    # else its first builder version; every other builder version goes to that builder's own track, named by the
    # blind letter in builders_key.json (Fable's review: David's picks, not Claude's, are the keep rate).
    clips, seen = {}, set()
    for mov in [m for d in MEDIA for m in sorted(d.glob("*.mov"))]:   # this round's clip wins over the last round's
        if mov.stem in seen:
            continue
        seen.add(mov.stem)
        if mov.stem not in index:                         # only clips render made and indexed (no stale names)
            print(f"left out (not in the clip index): {mov.name}")
            continue
        key = index[mov.stem]
        if pid_of(key) not in cards:                      # a piece David dropped (R163, R168): its clip stays (R154)
            print(f"left out (no card: dropped from the manifest): {mov.name}")
            continue
        clips.setdefault(pid_of(key), []).append((key, mov))
    rlog_p = REVIEW / "render_log.json"
    rlog = json.loads(rlog_p.read_text(encoding="utf-8")) if rlog_p.exists() else {}
    stale = [k for kms in clips.values() for k, _ in kms
             if rlog.get(k, {}).get("layer") != layer_hash(cards[pid_of(k)]["layer"])]
    if stale:                   # a clip rendered from another card would sit at the new time with its items off their
        raise SystemExit("clips rendered from an older card (check and render them again): " + " ".join(stale))  # words
    if getattr(a, "require_picks", False):
        unpicked = missing_picks(clips, cards, picks, index)
        if unpicked:
            raise SystemExit(f"--require-picks: {len(unpicked)} piece(s) of the picked track need a pick in {picks_p} "
                             "(the judge's output; `judge-input` lists what it reads):\n  " + "\n  ".join(unpicked))

    # R155: captions sit above every overlay, so the review tracks go in below the caption tracks (the panel finds
    # "Caption titles" by name, wherever it is)
    first_caption = next(i for i, el in enumerate(video) if el.tag == "track"
                         and el.get("MZ.TrackName") in ("Captions", "Caption titles"))
    added = [0]

    def review_track(parent, label):
        el = pm.sub(parent, "track", **{"MZ.TrackName": label})
        if parent is video:
            parent.remove(el)
            parent.insert(first_caption + added[0], el)
            added[0] += 1
        return el
    by_track, report, markers = {}, [], []
    for pid, kms in clips.items():
        c = cards.get(pid)
        if not c:
            continue
        track = c["review"].get("track", "picked")
        keys = [k for k, _ in kms]
        # the shown version: the library's, else David's or the integrator's pick, else the first by blind letter
        # (never by model name, so no builder is favoured)
        shown = next((k for k in keys if k.endswith(".lib")), None) or pick_key(picks.get(pid), index) or \
            sorted(keys, key=lambda k: blind_name(k))[0]
        if len([k for k in keys if not k.endswith(".lib")]) > 1 and pid not in picks:
            report.append(f"note: {pid} has no pick in picks.json; showing {blind_name(shown)}")
        for key, mov in kms:
            builder = key.split(".", 1)[1]
            letter = "Integrator" if builder == "claude" else letters.get(builder, builder)
            if track == "picked":
                t = "picked" if key == shown else ("Integrator" if builder == "claude" else f"Builder {letter}")
            else:                                         # alternates and extras keep each builder apart too
                t = track if builder == "lib" else (f"{track}, Integrator" if builder == "claude"
                                                    else f"{track}, Builder {letter}")
            by_track.setdefault(t, []).append((c, key, mov))
    order = ["picked"] + sorted(t for t in by_track if t.startswith("Builder ")) + \
            [t for t in by_track if t != "picked" and not t.startswith("Builder ")]
    for name in order:
        if name not in by_track:
            continue
        lanes = []
        for c, key, mov in sorted(by_track[name], key=lambda x: x[0]["layer"]["t0"]):
            ly = c["layer"]
            a_, b_ = round(ly["t0"] * fps), min(N, round(ly["t1"] * fps) + 1)
            lane = next((ln for ln in lanes if ln["end"] <= a_), None)
            if lane is None:
                label = "Review: " + name + (f" {len(lanes) + 1}" if lanes else "")
                lane = {"end": 0, "el": review_track(video, label), "label": label}
                lanes.append(lane)
            ci = pm.clipitem(lane["el"], ids, f"{pid_of(key)} {c['review'].get('what', '')}"[:60], a_, b_, 0,
                             b_ - a_, b_ - a_, fps, alpha="straight")
            file_el(ci, mov, b_ - a_)
            lane["end"] = b_
            if name == "picked":
                builder = key.split(".", 1)[1]
                who = ("a library composition" if key.endswith(".lib")
                       else "Claude's own version (the integrator)" if builder == "claude"
                       else f"Builder {letters.get(builder, builder)}'s version" +
                       (f" ({MODEL_NAMES[builder]})" if REVEALED and builder in MODEL_NAMES else ""))
                more = (" Other versions and alternates are on the Review tracks above, switched off."
                        if len(clips.get(pid_of(key), [])) > 1 or by_track.keys() - {"picked"} else "")
                change = c["review"].get(f"r{ROUND_N}_change")   # what this round changed, in David's words
                markers.append({"t": round(ly["t0"], 3), "name": f"Overlay: {c['review'].get('what', ly['id'])}"[:60],
                                "comment": f"From {plain_source(c['review'].get('source', 'the plan'))}. Shown: {who}."
                                           + (f" Changed: {change}" if change else "") + more})
        for ln in lanes:
            pm.sub(ln["el"], "enabled", "TRUE" if name == "picked" else "FALSE")
            pm.sub(ln["el"], "locked", "FALSE")
        report.append(f"{name}: {len(by_track[name])} clip(s) on {len(lanes)} track(s)")

    # The sound pass (R158: it stays): each shown overlay's sounds, one track per kind so David can set a kind's
    # level (and no track is near empty, note 7), all on. Sounds are made in code (tools/overlay_sounds).
    import importlib.util
    spec = importlib.util.spec_from_file_location("overlay_sounds", ROOT / "tools" / "overlay_sounds.py")
    snd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(snd)
    audio = full.find("./media/audio")
    evs = {}
    for c, key, mov in by_track.get("picked", []):
        for t, kind in sound_events(c["layer"]):
            evs.setdefault(kind, set()).add((round(t, 4), kind, c["layer"]["id"]))   # two versions, one sound
    peak = ((plan.get("click_sound") or {}).get("peak_dbfs")     # the click's level (R137, R177)
            or -24.0 + ((plan.get("loudness") or {}).get("effects_gain_db") or 0.0))
    for kind in sorted(evs):
        label, picked, enabled = f"Review: sounds, {kind}", sorted(evs[kind]), True
        lanes = []
        for t, kind, pid in picked:
            c = cards[pid]
            src_wav = writable(OUT / "overlays" / "sounds" / snd.write(kind, peak).name)   # under overlays/: the
                                                                                            # build bins it
            if not src_wav.exists():
                src_wav.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(snd.write(kind, peak), src_wav)
            with __import__("wave").open(str(src_wav)) as w:
                nf = max(1, int(w.getnframes() / w.getframerate() * fps))   # floored: never past the media's end
            a_ = round(t * fps)
            if a_ >= N:
                continue
            b_ = min(N, a_ + nf)
            lane = next((ln for ln in lanes if ln["end"] <= a_), None)
            if lane is None:
                lane = {"end": 0, "el": pm.sub(audio, "track", **{"MZ.TrackName": label + (f" {len(lanes) + 1}"
                                                                                           if lanes else "")})}
                lanes.append(lane)
            ci = pm.clipitem(lane["el"], ids, f"{kind} {c['layer']['id']}", a_, b_, 0, b_ - a_, nf, fps,
                             premiereChannelType="mono")
            ci.remove(ci.find("alphatype"))
            nfile[0] += 1
            fe = pm.sub(ci, "file", id=f"file-{nfile[0]}")
            pm.sub(fe, "name", src_wav.name)
            pm.sub(fe, "pathurl", pm.pathurl(src_wav))
            pm.rate(fe, fps)
            pm.sub(fe, "duration", nf)
            au = pm.sub(pm.sub(fe, "media"), "audio")
            sc = pm.sub(au, "samplecharacteristics")
            pm.sub(sc, "depth", 16)
            pm.sub(sc, "samplerate", 48000)
            pm.sub(au, "channelcount", 1)
            st = pm.sub(ci, "sourcetrack")
            pm.sub(st, "mediatype", "audio")
            pm.sub(st, "trackindex", 1)
            lane["end"] = b_
        for ln in lanes:
            pm.sub(ln["el"], "enabled", "TRUE" if enabled else "FALSE")
            pm.sub(ln["el"], "locked", "FALSE")
        if picked:
            report.append(f"{label}: {len(picked)} sound(s) on {len(lanes)} track(s)" + ("" if enabled else ", off"))
    OUT.mkdir(parents=True, exist_ok=True)
    out = OUT / src.name
    if (OUT / f"{src.stem}.prproj").exists():             # David may have opened this round's project: a new
        raise SystemExit(f"{OUT} already holds a built project; review rounds don't overwrite (R61)")   # round
    tree.write(writable(out), encoding="UTF-8", xml_declaration=True)
    shutil.copy2(SOURCE_ROUND / "caption_titles.json", writable(OUT / "caption_titles.json"))
    write_json(OUT / "markers.json", {"sequence": full.findtext("name"), "markers": markers})
    print("\n".join(report) + f"\n-> {out}")


def pick_key(pick, index):
    """A picks.json value as a version key: a key as it is (A01.argon), or a clip's blind name (A01.Builder-A, as
    Claude's blind judge names versions) through the clip index."""
    return index.get(pick, pick) if isinstance(pick, str) else pick


def missing_picks(clips, cards, picks, index=None):
    """The picked track's pieces that lack a usable pick: several builder versions (a library composition shows as it
    is) and no pick, or a pick that names none of the piece's clips (then no version would show)."""
    index = index or {}
    out = []
    for pid, kms in sorted(clips.items()):
        c = cards.get(pid)
        keys = sorted(k for k, _ in kms)
        if not c or c["review"].get("track", "picked") != "picked" or any(k.endswith(".lib") for k in keys):
            continue
        if pid not in picks:
            if len(keys) > 1:
                out.append(f"{pid}: {len(keys)} versions ({', '.join(keys)}) and no pick")
        elif pick_key(picks[pid], index) not in keys:
            out.append(f"{pid}: its pick {picks[pid]!r} is none of its clips ({', '.join(keys)})")
    return out


def cmd_judge_input(_):
    """What Claude's judge reads (the module docstring's "Claude's picks"), blind: each piece on the picked track with
    more than one passing builder version, its card, and per version (by its clip's blind name) the check's status,
    warnings and measured checks and a copy of its contact sheet -> <work>/judge_input.json, <work>/judge/*.png.
    Reports the picks already in <work>/picks.json against it."""
    cards = {c["layer"]["id"]: c for c in json.loads((REVIEW / "cards.json").read_text(encoding="utf-8"))}
    by_piece = {}
    for k in passing():
        by_piece.setdefault(pid_of(k), []).append(k)
    picks_p = WORK / "picks.json"
    picks = json.loads(picks_p.read_text(encoding="utf-8")) if picks_p.exists() else {}
    index_p = WORK / "clip_index.json"
    index = json.loads(index_p.read_text(encoding="utf-8")) if index_p.exists() else {}
    pieces, todo = [], []
    for pid, keys in sorted(by_piece.items()):
        c = cards[pid]
        if c["review"].get("track", "picked") != "picked" or any(k.endswith(".lib") for k in keys) or len(keys) < 2:
            continue
        versions = []
        for k in sorted(keys, key=blind_name):
            rep = json.loads((REVIEW / "checks" / f"{k}.json").read_text(encoding="utf-8"))
            sheet = None
            if rep.get("sheet") and Path(rep["sheet"]).exists():
                sheet = WORK / "judge" / f"{blind_name(k)}.png"
                writable(sheet).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(rep["sheet"], sheet)
            versions.append({"version": blind_name(k), "sheet": str(sheet) if sheet else None,
                             "status": rep.get("status"), "warnings": rep.get("warnings", []),
                             "measured": [{f: m.get(f) for f in ("rule", "tc", "what")}
                                          for m in rep.get("measured", [])]})
        ly = c["layer"]
        pieces.append({"piece": pid, "what": c["review"].get("what"),
                       "source": plain_source(c["review"].get("source", "")), "layout": ly.get("layout"),
                       "on_screen": f"{c['t0_tc']} to {c['t1_tc']}", "items": c.get("items_tc", []),
                       "versions": versions})
        if pick_key(picks.get(pid), index) not in keys:
            todo.append(pid)
    rulebook = ROOT.parent / "Global Assets" / "VIDEO_RULES.md"
    doc = {"task": "For each piece, pick the version that best meets the rulebook's graphics rules (Part 1, section "
                   "8: G1 to G21; R245: Claude's picks), from its contact sheet and its checks. Write the picks to "
                   f"{picks_p} as {{\"<piece>\": \"<version>\", ..., \"_about\": \"who picked, when, by what\"}} "
                   "and each pick's reason to the exercise's ONE_SHOT.md.",
           "rulebook": str(rulebook), "review": str(REVIEW), "picks": str(picks_p), "pieces": pieces}
    write_json(WORK / "judge_input.json", doc)
    print(f"{len(pieces)} piece(s) to judge -> {WORK / 'judge_input.json'}; {len(todo)} without a pick yet"
          + (f": {' '.join(todo)}" if todo else ""))


def work_conflict(work, manifest):
    """Why `work` can't be this manifest's work folder, or None: it is another exercise's (Section A's qs1a; one whose
    work.json, or a round under runs/, names another manifest), or it already holds pieces this manifest hasn't
    (picks.json, clip_index.json, scoreboard.json). A new exercise's costs, scoreboard and picks would otherwise mix
    into another's (Fable's wave 1 review, D1)."""
    work, manifest = Path(work).resolve(), Path(manifest).resolve()
    if work == SECTION_A_WORK.resolve() and manifest != SECTION_A_MANIFEST.resolve():
        return (f"{_rel(work)} is Section A's work folder ({_rel(SECTION_A_MANIFEST)}); give this exercise its own, "
                "research/overlay_build/<prefix>")
    mark = work / "work.json"
    if mark.exists():
        owner = json.loads(mark.read_text(encoding="utf-8")).get("manifest")
        if not owner or _abs(owner) != manifest:
            return f"{_rel(work)} is {owner or 'an unnamed manifest'}'s work folder (its work.json)"
    for rj_p in sorted((ROOT / "runs").glob("*/overlays_review_*/round.json")):
        try:
            rj = json.loads(rj_p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if rj.get("work") and _abs(rj["work"]) == work and _abs(rj.get("manifest") or ".") != manifest:
            return f"{_rel(work)} is the work folder of {_rel(rj_p.parent)}, a round of {rj.get('manifest')}"
    ids = {o["id"] for o in json.loads(manifest.read_text(encoding="utf-8"))["overlays"]}
    held = {}
    for name, pieces in (("picks.json", lambda d: [k for k in d if not k.startswith("_")]),
                         ("clip_index.json", lambda d: [pid_of(v) for v in d.values()]),
                         ("scoreboard.json", lambda d: [pid_of(k) for k in d])):
        if (work / name).exists():
            for i in pieces(json.loads((work / name).read_text(encoding="utf-8"))):
                held.setdefault(i, set()).add(name)
    foreign = sorted(set(held) - ids)
    if foreign:
        files = sorted(set().union(*(held[i] for i in foreign)))
        return (f"{_rel(work)} already holds pieces this manifest hasn't ({' '.join(foreign[:12])}"
                f"{' ...' if len(foreign) > 12 else ''}, in {', '.join(files)}): another exercise's work folder")
    return None


def cmd_init(a):
    """A new review round's folder and its round.json (the inputs the constants come from with --review), and the work
    folder, given Section A's blind key when it has none (the same letter for the same builder in every video)."""
    import time
    src = Path(a.source_round).resolve()
    if not (src / "edit_plan.json").exists() or not [p for p in src.glob("*_full.xml") if p.name != "captions_full.xml"]:
        raise SystemExit(f"{src}: not a layers round's export (edit_plan.json and <run>_full.xml)")
    if not (src / "caption_titles.json").exists():
        print(f"warning: {src} has no caption_titles.json; xml copies it into the review folder")
    run = src.parent
    manifest = Path(a.manifest).resolve()
    steps = Path(a.steps).resolve() if a.steps else manifest.parent / "steps_full.json"
    for p in (manifest, steps):
        if not p.exists():
            raise SystemExit(f"{p} not found")
    review = Path(a.out) if Path(a.out).is_absolute() else run / a.out
    review = review.resolve()
    n = round_of(review)
    work = Path(a.work).resolve()
    art = Path(a.art).resolve() if a.art else ROOT / "research" / "overlay_ideas" / work.name / "art"
    why = work_conflict(work, manifest)                   # one exercise's costs, scoreboard and picks per folder
    if why:
        raise SystemExit(f"--work: {why}")
    held =[p.name for p in (review / "cards.json", review / "checks", review / "overlays") if p.exists()] + \
        [p.name for p in review.glob("*.prproj")]
    if held:                                              # R61: a round David may have opened is never written again
        raise SystemExit(f"{review} already holds a round ({', '.join(held)}): a new round gets a new folder (R61)")
    rj = {"round": n, "run": _rel(run), "source_round": _rel(src), "manifest": _rel(manifest), "steps": _rel(steps),
          "art": _rel(art), "work": _rel(work)}
    rj_p = review / "round.json"
    if rj_p.exists():
        old = json.loads(rj_p.read_text(encoding="utf-8"))
        if {k: v for k, v in old.items() if k != "made"} == rj:
            print(f"{rj_p}: already made with these inputs")
            return 0
        raise SystemExit(f"{rj_p} exists with other inputs; a new round gets a new folder")
    global GUARD
    GUARD = (review, work)
    write_json(rj_p, dict(rj, made=time.strftime("%Y-%m-%d %H:%M:%S")))
    mark = work / "work.json"                             # whose folder it is (Section A's qs1a is known by name)
    if work != SECTION_A_WORK.resolve() and not mark.exists():
        write_json(mark, {"manifest": _rel(manifest), "made": time.strftime("%Y-%m-%d %H:%M:%S")})
    key = work / "builders_key.json"
    if not key.exists():
        write_json(key, json.loads(BLIND_KEY.read_text(encoding="utf-8")))
        print(f"{key}: Section A's blind key ({_rel(BLIND_KEY)})")
    if not art.exists():
        print(f"note: no art folder yet ({art}); pieces that name art (props.art) need it")
    clash = sorted({o["id"] for o in json.loads(manifest.read_text(encoding="utf-8"))["overlays"]}
                   & foreign_ids(manifest).keys())
    if clash:
        print("warning: piece ids another exercise's manifest uses (cards will stop): " + " ".join(clash))
    print(f"round {n} -> {rj_p}\n  then: python tools/overlay_review.py cards --review={review}")
    return 0


MODEL_WORDS = r"Fable|Opus|Sonnet|Haiku|Gemini|GPT|Grok|Astra|Argon|Sol|Luna|Claude|Kling|DeepSeek|Kimi"
REVEALED = True                 # the blind test ended with David's picks (R163): markers may name each builder's model
MODEL_NAMES = {"argon": "Gemini 4 Argon", "opus": "Claude Opus 5.5", "sol": "GPT-6.1 Sol", "astra": "GPT-6 Astra",
               "fable": "Claude Fable 5.1", "claude": "Claude, the integrator"}


def plain_source(src):
    """A piece's source without the ideas run's model credits, e.g. 'shortlist A12 (Fable, Opus; ...)' -> 'shortlist
    A12': in a marker beside 'Builder A' a model's name invites a guess at who built it (the blind test)."""
    return re.sub(rf"\s*\((?=[^)]*\b({MODEL_WORDS}))[^)]*\)", "", src).strip()


def pid_of(key):
    return key.split(".")[0]


def sound_events(ly):
    """The candidate sounds for a shown overlay, (edit time, kind): a whoosh under a chapter card, a pop as a chip,
    panel, aside or piece arrives, a tick per checklist item, word, region or pin, a flip per card, and the lock where
    a padlock shuts. One kind per overlay keeps the pass quiet (David's Quick Series has almost none)."""
    lay, items = ly.get("layout"), ly.get("items", [])
    if ly.get("sound_each"):                              # R158: a list whose every item ticks in (A14, A16)
        return [(it["at"], ly["sound_each"]) for it in items]
    if lay == "chapter_card":
        return [(ly["t0"], "whoosh")]
    if lay in ("checklist", "word_build", "region_map"):
        return [(it["at"], "tick") for it in items]
    if lay in ("flip_card", "calendar_flip"):
        return [(it["at"], "flip") for it in items]
    if lay == "mini_diagram":
        return [(it["at"] + (0.3 if it.get("kind") == "lock" else 0), "lock" if it.get("kind") == "lock" else "pop")
                for it in items if it.get("kind") != "arrow"]           # the padlock shuts 0.3 s after its word
    if lay == "map_pins":
        return [(it["at"], "tick") for it in items if it.get("kind") in ("pin", "city", "ticks")]
    if lay == "choice_panel":
        return [(it["at"], "pop") for it in items]
    if lay == "source_flow":                              # a pop as each part arrives, not on its text changes
        return [(it["at"], "pop") for it in items if it.get("key") in ("source", "dataset", "branch", "upload")]
    return [(items[0]["at"] if items else ly["t0"], "pop")]


def blind():
    return json.loads(BLIND_KEY.read_text(encoding="utf-8")) if BLIND_KEY.exists() else {}


def blind_name(key):
    """A clip's file name, which Premiere shows in its bins: the builder's blind letter, never its model."""
    pid, builder = key.split(".", 1)
    if builder == "lib":
        return key
    if builder == "claude":                               # the integrator's own pieces (not in the calibration)
        return f"{pid}.Integrator"
    letters = blind()
    if builder not in letters:
        raise SystemExit(f"{key}: builder {builder!r} isn't in the blind key ({BLIND_KEY}); refusing to name its clip")
    return f"{pid}.Builder-{letters[builder]}"


def cmd_build(_):
    from pipeline.edit.ppro import markers as mk, project
    project.build(writable(OUT))
    (xml,) = [p for p in OUT.glob("*_full.xml") if p.name != "captions_full.xml"]
    m = json.loads((OUT / "markers.json").read_text(encoding="utf-8"))
    if m["markers"]:
        print(json.dumps(mk.add(OUT / f"{xml.stem}.prproj", m["sequence"], m["markers"]), ensure_ascii=False))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    rv = "the review folder `init` made (its round.json); none: Section A's round 4"
    ap.add_argument("--review", default=None, help=rv)
    common = argparse.ArgumentParser(add_help=False)      # --review after the subcommand too
    common.add_argument("--review", default=argparse.SUPPRESS, help=rv)
    sp = ap.add_subparsers(dest="cmd", required=True)
    i = sp.add_parser("init", help="a new exercise's review round: round.json")
    i.add_argument("source_round", help="runs/<run_id>/layers_rN (an older run's premiere_rN too), the round the review sits on")
    i.add_argument("manifest", help="exercises/<ex>/overlays_review.json")
    i.add_argument("--out", required=True, help="the review folder, in the run (overlays_review_r1) or absolute")
    i.add_argument("--work", required=True, help="research/overlay_build/<prefix>: blind key, picks, builders' files")
    i.add_argument("--steps", help="default: steps_full.json beside the manifest")
    i.add_argument("--art", help="default: research/overlay_ideas/<the work folder's name>/art")
    pc = sp.add_parser("precheck", help="R366: the overlay checks that need no render, straight after the plan")
    pc.add_argument("run", help="runs/<run_id>: its plan, recording and run log")
    pc.add_argument("manifest", help="exercises/<ex>/overlays_review.json")
    pc.add_argument("--plan", help="default: the run's edit_plan.json")
    pc.add_argument("--steps", help="default: steps_full.json beside the manifest")
    pc.add_argument("--out", help="the report's folder; default: the plan's checks/ (the line check's named frames)")
    pc.add_argument("--no-named", action="store_true", help="no named boxes (no OCR): G13 against named terms skipped")
    pc.add_argument("--no-second-reader", action="store_true", help="the named boxes from Windows OCR alone (R227)")
    pc.add_argument("--avatar", help="exercises/<ex>/avatar_*.json: the avatar stage's checks too (R366)")
    sp.add_parser("cards", parents=[common])
    c = sp.add_parser("check", parents=[common])
    c.add_argument("key")
    r = sp.add_parser("render", parents=[common])
    r.add_argument("keys", nargs="*")
    r.add_argument("--all", action="store_true", help="render every passing version again")
    sp.add_parser("judge-input", parents=[common], help="what Claude's judge reads -> <work>/judge_input.json")
    x = sp.add_parser("xml", parents=[common])
    x.add_argument("--require-picks", action="store_true",
                   help="stop on a picked-track piece with several versions and no pick in <work>/picks.json")
    sp.add_parser("build", parents=[common])
    a = ap.parse_args(argv)
    if a.cmd == "init":
        return cmd_init(a)
    if a.cmd == "precheck":                               # no round yet: it runs before the layers
        return cmd_precheck(a)
    configure(a.review)
    return {"cards": cmd_cards, "check": cmd_check, "render": cmd_render, "judge-input": cmd_judge_input,
            "xml": cmd_xml, "build": cmd_build}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main() or 0)
