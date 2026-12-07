"""The narration script for David's approval, rendered from a steps file (which stays the source of truth).

    python -m pipeline.narration.script exercises/<ex>/steps_full.json   # -> exercises/<ex>/script_full.md

Lists every line part by part with its action, what it needs that isn't built yet (runner.missing), its labels,
highlights and marks, the prompts as they appear on screen, and, for lines written after the run (R33)
or the exploration (Part 5), the points they must cover. A lint checks the draft against NARRATION §9: sentence
length (R29), cue and click words (R23), label, highlight and mark words present in the line; a click line's
confirming clause (W2, R312 item 3: confirm()); the words before a click target's name, against what its mark needs
(P6, R312 item 9: lead_ins()); runs of steps that look like a repeat and aren't marked, and a repeat's summarising
line that doesn't name what's left (R304: repeat_lint()). A marked repeat group is shown as one: the first item in
full, the summarising line, and the rest's items with how they play (repeat_text()).

The rules pass's checks (R453, research/rules_revisit/SCRIPT_CHECKS.md): W34, another video or the course named
(structure()); W2 narrowed to a control's noun with no result (confirm()); W35, a kept default named (defaults_named());
W25, a hyphenated name's spoken form (hyphens()); W31, a code name's pause (code_pauses()); W6, the frame and the
intro's length (episode_frame(), intro_talk()); W27, a sentence with no verb or a colon list of the steps' own targets
(fragments(), R508). The exercise's intro and outro (its avatar_*.json) are shown in the
script and linted with the body. Every finding has a check id; a step's `lint` ({check id: reason}) keeps one seen,
listed apart under "Lint: seen and kept" (split_waived()).

An exercise folder without a BRIEF.md isn't scripted (R313 item 6, CREATE_A_VIDEO stage 0: S3 had none, so the
manual's manifest commentary never reached its script); the exercises scripted before the rule are listed by name
(BRIEF_BEFORE_R313), not passed over silently.
"""
import json
import re
import sys
from pathlib import Path

from pipeline import repeats as rp
from pipeline.config import EXERCISES, RUNS
from pipeline.driver.runner import NOT_BUILT, load_steps, missing
from pipeline.narration import timing
from pipeline.narration.respell import load_terms, respell

WORDS_PER_S = 2.17            # Andrew at -15%, measured on take 05's eight lines (label pauses included)
MAX_SENTENCE_WORDS = 25       # R29
# R313 item 6: the exercises scripted before the rule that have no BRIEF.md (Section A worked from the docx directly;
# S3 had none). Every other exercise folder needs one before it is scripted
BRIEF_BEFORE_R313 = ("build_an_interactive_dashboard", "qs1_section_a", "qs1_section_b_s3", "qs1a_reel")
# R312 item 9 (P6, R128): what a click target's live mark needs before the target's name, when no rehearsal has
# measured it. APPROACH_EST_S: from the approach's start to the drawing's start (the runner's approach_s, 0.4 to
# 1.0 s by distance, then 0.05 s): the median of draw1 - approach0, less the 0.8 s draw, over the 260 click marks of
# the five voiced rehearsals (Athena 2026-10-26 02 to 04, S3 2026-10-26 08, Redshift 2026-10-28 07: 1.38 s).
# LEAD_WORDS_PER_S: words before the click word over its click_offset_s, pooled over Section B's 194 click lines
# voiced as written (Eleven v4, the label pause before the label included); Andrew's WORDS_PER_S is a whole line's,
# and Section B's whole lines run 2.3 to 2.5 words a second, slower than their lead-ins
APPROACH_EST_S = 0.58
LEAD_WORDS_PER_S = 2.74
DRAW_S, CLICK_HOLD_MIN_S = 0.8, 0.6          # edit_settings.json "marks" draw_s and click_hold_min_s, when not set
# P6's slack: the rule asks for "about 2 s", and the lead is a word count over a pooled rate or one take's
# click_offset_s, both noisier than a tenth of a second. A lead-in this much short or less isn't listed (Fable's M2:
# without it a third of every approved video's click lines warned, several by 0.02 s, and the real cases, 1 s short
# and more, sat in a list of thirty). About the house click_after_name_s (0.35 s)
LEAD_TOLERANCE_S = 0.25
NEED_LABEL = {
    "action:type": "typing", "action:paste": "paste", "action:key": "key press", "action:scroll": "reading scroll",
    "action:switch_tab": "tab switch", "action:none": "narration-only step", "action:wait_claude": "wait for Claude",
    "action:approve_prompt": "approve a prompt", "action:wait": "wait", "expect:text_in_frame": "panel text check",
    "expect:claude_idle": "Claude-idle check", "expect:new_tab": "new-tab check",
    "frame:claude_panel": "targets in the Claude panel", "tab:dashboard": "the dashboard tab",
    "highlights": "text highlights", "narration:after_run": "narration written after the run",
    "timelapse": "time-lapse", "segment:generated": "generated steps (Part 5)", "locator:todo": "a locator to confirm",
}
STATUS = {"approved": "approved", "draft": "draft", "pending_post_run": "written after the run"}

# The rules pass's script checks (R453; research/rules_revisit/SCRIPT_CHECKS.md, each pattern measured there on the
# 13 Quick Sight videos' 828 lines). Every one warns; a step's `lint` waives one by its check id, with the reason
# W2, narrowed (#3): a click line's result said in the words after its target's name
RESULT_VERBS = re.compile(
    r"\b(opens?|appears?|shows?|loads?|closes?|becomes?|takes?|goes|reads?|asks?|lands?|changes?|turns?|fills?|lists?|"
    r"drops?|expands?|collapses?|updates?|sorts?|moves?|adds?|joins?|rises?|gets?|has|have|is|are|names?|makes?|"
    r"ranks?|pops?|slides?|switch(es)?|starts?)\b", re.I)
CLOSING = re.compile(r"\b(close|closes|collapse|collapses|dismiss|cancel)\b", re.I)
# SCRIPT_CHECKS #3's narrow form: the words after the name are a control's noun, with or without where it is (Table
# round 2's "the Properties icon", Athena's "the three dots"); other words after a name aren't checked. A radio button
# or a checkbox is its own result (the choice shows), so it isn't checked either
CONTROL = re.compile(r"\s*(the\s+)?(icons?|buttons?|tabs?|signs?|arrows?|dots|links?|menus?)\b", re.I)
CHOICE = re.compile(r"\b(radio button|check ?box|option button)\b", re.I)
NEXT_PICK = re.compile(r"(and|then|from|in|under)\b")    # lower case: the sentence goes on ("and choose Add data.")
# W34 (#1; R443): a video stands alone. "This video" / "this video" is the video itself and isn't matched
STRUCTURE = re.compile(
    r"\b(Addendum|Section [A-D]\b|Journey \d|chapter \d|lesson|module|course download|the course\b|"
    r"(first|second|third|last|previous|earlier|next|later|upcoming|future|another|other|following|preceding|prior)"
    r"\s+(videos?|exercises?|lessons?|episodes?)\b|(?!(?:A|An|The|This|That|Each|Every|Any|One|Our|Your)\s)"
    r"[A-Z][\w-]*\s+video\b|videos\b|last time|next time|"
    r"as we saw (before|earlier)|our last video|(we'll|we will) cover (it|that|this) later)")
CLASS_TALK = re.compile(r"\b(your instructor|instructor|class key|classroom|workshop|cohort|homework)\b", re.I)
# W35 (#4; R444): a kept default named before the dialog's commit click (W16 holds where a line names one on purpose)
DEFAULT_NAMED = re.compile(
    r"\b(stays? (at|on|as)|is (already )?(selected|checked|chosen)|already (selected|set|checked|chosen|on)|"
    r"the default\b|by default|left (at|as|on)|leave (?:(?:it|them) )?(at|as|on))", re.I)
DEFAULTS_PASSED = re.compile(r"\b(accept|keep) the defaults\b", re.I)
COMMIT = {"Create", "Add", "OK", "Next", "Continue", "Done", "Apply", "Select", "Save", "Connect", "Finish"}
# W25's hyphen (#5; R338, R389): a name with a hyphen, both sides a name ("C-Calcs", "Uploaded-MonthlySummary"), not
# a compound ("in-memory", "four-digit")
HYPHEN_NAME = re.compile(r"(?<![\w-])(?:[A-Z]\w*|[A-Za-z])-[A-Z]\w*(?![\w-])")
SAID_AS_WORDS = {"Uploaded-MonthlySummary"}       # W25's own example of a name said as the words
# W31 (#6; R383): a function or field name at a sentence's start; the spoken pause after it
CODE_NAME = re.compile(r"^(?:[a-z]+[A-Z]\w*|\w+_\w+|[a-z]+\(\))(?![\w-])")
PAUSE = re.compile(r"\s(-|–)(\s|$)|,|\.\.\.|…|<break")
# W6 (R30, R448): the episode frame, and the talk before the roadmap sentence: the series card (to 6.28 s), the avatar
# label (about 3 s) and the opening pop-ups (3 s each, G29) need about 12.5 s with one pop-up, 13.5 s with two
INTRO_MIN_S = {0: 12.5, 1: 12.5, 2: 13.5}
INTRO_WORDS_PER_S = 2.75      # an intro not voiced as written: Table's intro in David's clone, 77 words in 28.0 s
ROADMAP = re.compile(r"\b(in|into) (two|three|four|five|\d) (parts|steps|stages)\b", re.I)
GREETING = re.compile(r"^(Hi|Hello|Hey|Welcome)\b")
# W27's fragments (R508; research/rules_checks_20261106/PROGRESS.md, measured on every exercise's 1,075 lines): a
# sentence with no verb, found with a closed list at this scale (no parser here): auxiliaries and contractions, the
# verbs these scripts use with their -s and -ed forms, irregular forms, any other -ed word, and an -s word that
# follows no determiner or preposition ("Every row now ranks 1."). A missing verb only costs a warning a writer reads
FRAG_AUX = set("""am is are was were be been being do does did done have has had can could will would shall should
may might must let let's here's there's that's it's what's who's where's thanks thank""".split())
FRAG_VERBS = set("""click double-click right-click choose select pick drag drop fill show open close add see look make use
build start go come get put keep set find give take turn move change type press read say need want try work hold hover
point sort filter group connect create rename name tell know mean think apply save run load appear become begin end
stay leave lose follow lead call ask answer help bring check zoom scroll expand collapse drill switch reach hit include
list sit lie stand mark hide reveal remove delete replace edit format color size label count sum average compare
split join combine notice watch wait finish return place match fit belong happen remain seem feel play repeat
publish share export import write enter paste copy cut undo redo update refresh land rise fall grow jump plan offer
live shoot climb listen arrive mislead redraw preview free shift disappear depend pop recover rank measure""".split())
FRAG_IRREGULAR = set("""goes went gone shown chosen taken made built came got gave found kept said told knew seen left held
led began begun ran brought thought set put cut let hit fell fallen rose risen grew grown sat stood lost meant does has
drawn drew written wrote""".split())
FRAG_NOUN_BEFORE = set("""the a an its their our your his her these those each every all some any no two three four five
six seven eight nine ten eleven twelve eighteen twenty both many few several more most another same different of to in
on at by for with from into onto under over across along per than as""".split())   # "the lists": a noun follows
FRAG_CONTRACTION = re.compile(r"(n't|'ll|'re|'ve|'m|'d)$")
FRAG_COUNTED = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|\d+)\s+\w+$", re.I)   # "three regions:"
FRAG_SENTENCE = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[A-Z0-9\"'(])")   # a lower-case word after "U.S." goes on


def _verb_forms(v):
    if v.endswith("y") and v[-2] not in "aeiou":
        return {v, v[:-1] + "ies", v[:-1] + "ied"}
    if v.endswith(("s", "sh", "ch", "x", "z")):
        return {v, v + "es", v + "ed"}
    if v.endswith("e"):
        return {v, v + "s", v + "d"}
    if len(v) <= 4 and re.search(r"[^aeiou][aeiou][pgtnm]$", v):       # drop, plan: dropped, planned
        return {v, v + "s", v + "ed", v + v[-1] + "ed"}
    return {v, v + "s", v + "ed"}


FRAG_VERB_FORMS = set().union(*(_verb_forms(v) for v in FRAG_VERBS)) | FRAG_IRREGULAR


def words(text):
    return [w.strip(".,;:!?\"'()") for w in text.split()]


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def lint(step):
    out = lint_text(step, step["narration"].get("text"))
    for case, alt in step["narration"].get("variants", {}).items():
        out += [f"[{case}] {m}" for m in lint_text(step, alt)]
    return out


def lint_text(step, text):
    n, out = step["narration"], []
    if not text:
        return out
    ws = words(text)
    for s in sentences(text):
        if len(s.split()) > MAX_SENTENCE_WORDS:
            out.append(f"sentence of {len(s.split())} words (R29): \"{s[:60]}...\"")
    cue, click = n.get("cue_word"), n.get("click_word")
    for name, w in (("cue word", cue), ("click word", click)):
        if w and w not in ws:
            out.append(f"{name} {w!r} is not a word of the line")
    if cue and click and cue in ws and click in ws and ws.index(click) < ws.index(cue):
        out.append(f"click word {click!r} first occurs before the cue word {cue!r} (R23 matches the first one)")
    for label in n.get("labels", []):
        if label not in text:
            out.append(f"label {label!r} is not in the line")
    for h in step.get("highlights", []):
        if h["cue_word"] not in ws:
            out.append(f"highlight cue {h['cue_word']!r} is not a word of the line")
    for m in step.get("marks", []):
        if "{" not in m["at_word"] and m["at_word"] not in text:
            out.append(f"mark word {m['at_word']!r} is not in the line")
        u = m.get("until_word")
        if u and "{" not in u and u not in text:
            out.append(f"mark until_word {u!r} is not in the line")
    return out


def line_only(step):
    """A line the edit places over another step's picture (`after`, `during`): the runner does nothing for it."""
    return bool(step.get("after") or step.get("during"))


def click_name(text, click, labels):
    """(the target's name as the line says it, the text after it) for the click word's first occurrence (R23 matches
    the first): the whole label when the click word is in one ("I'll click Create data source." names "Create data
    source", with nothing after it), else the click word. None when the click word isn't a word of the line."""
    at = next((m for m in re.finditer(r"\S+", text) if m.group(0).strip(".,;:!?\"'()") == click), None)
    if at is None:
        return None
    start = at.start() + at.group(0).index(click)
    name, end = click, start + len(click)
    for lb in sorted(labels, key=len, reverse=True):
        occ = next((m for m in re.finditer(re.escape(lb), text) if m.start() <= start < m.end()), None)
        if occ:
            name, end = lb, max(end, occ.end())
            break
    return name, text[end:]


def confirm(steps):
    """R312 item 3 (W2, R24): a click line ends on a short clause that confirms the result as it appears. Warns on a
    click step whose line has no words after the target it names, unless a line-only step right after it says the
    result (Redshift's p1.03a: "Redshift is Amazon's data warehouse ..."). Not warned: a line that ends on a comma (the
    next step's line goes on with the sentence, and that line is checked: "I'll click Data," then "and choose Add data.
    A box asks ..."), and a click followed by a typing step (its result is the box the next line types into: "goes
    under Database name." then "I'll enter dev."; a paste is a typing step, typing_mode "paste") or by a key press
    (Enter into the field it clicked: Fable's L4). A variant (R71) is checked as its own text.

    Narrowed by the rules pass (R453, SCRIPT_CHECKS.md #3; Table round 2's 03:28, R452: "I'll click the Properties
    icon" passed because words followed the name): the words after the name up to the first , . ; : ! ? must hold a
    result verb (RESULT_VERBS), or more words must follow that stop ("..., and the pane opens."). Not checked: a line
    said briefly because the step was taught before (the step's `brief`, W13), a click that closes or collapses
    something (CLOSING), and a line whose next line goes on with a menu path (NEXT_PICK: "and choose ...", "then
    ..."). [(step id, message)]"""
    out = []
    for i, s in enumerate(steps):
        n = s["narration"]
        if s["action"]["type"] != "click" or not n.get("click_word") or line_only(s) or s.get("brief"):
            continue
        nxt = steps[i + 1] if i + 1 < len(steps) else None
        if nxt and (line_only(nxt) or nxt["action"]["type"] in ("type", "key")):
            continue
        if nxt and NEXT_PICK.match(nxt["narration"].get("text") or ""):
            continue
        for case, text in [(None, n.get("text"))] + list(n.get("variants", {}).items()):
            got = click_name(text, n["click_word"], n.get("labels", [])) if text else None
            if got is None or got[1].rstrip().endswith(",") or CLOSING.search(
                    text[max(0, text.find(got[0]) - 12):]):        # the click's own verb or name, not "Close to the top"
                continue
            head, *tail = re.split(r"[,.;:!?]", got[1], maxsplit=1)
            tail = tail[0] if tail else ""
            if re.search(r"\w", tail) or RESULT_VERBS.search(head) or CHOICE.search(got[0] + head):
                continue
            name = got[0]
            if re.fullmatch(r"(\s+[A-Z0-9][\w-]*)+\s*", head):    # the name goes on past the click word: "Amazon S3"
                name, head = name + head.rstrip(), ""
            if re.search(r"\w", head) and not CONTROL.match(head):
                continue                     # words after the name that aren't a control's noun: left to the reader
            if CONTROL.fullmatch(head.rstrip()) and not re.match(r"\s*the\b", head):   # "the three dots": the name
                name, head = name + head.rstrip(), ""
            say = (f"nothing after {name!r} confirms the click's result" if not re.search(r"\w", head) else
                   f"{head.strip()!r} after {name!r} says where, not what the click does")
            out.append((s["id"], (f"[{case}] " if case else "") + say +
                        ", and no line-only step follows (W2, R312, R452): end on a short clause as it appears "
                        "(\"..., and a box asks for a name.\"), or mark the step `brief` if it was taught before (W13)"))
    return out


def rehearsed_gestures(prefix, rehearsals=None):
    """R312 item 9: each click target mark's approach and drawing as the voiced rehearsals measured them,
    {(step id, mark index): (seconds, rehearsal name)}, the newest that measured each. A rehearsal's rehearse.json
    says whose it is and how it was timed: a --fast one (the runner's defaults, no lines.json) draws no live marks.
    The times are its runlog.jsonl's: from the approach's cursor_move_start to the shape's cursor_arrive (draw1 -
    approach0, as plan.click_mark_timing reads the take's)."""
    out = {}
    root = rehearsals or RUNS / "_rehearse"
    pat = re.compile(re.escape(prefix) + r"_\d{8}_\d+")
    for d in sorted((p for p in root.glob(f"{prefix}_*") if pat.fullmatch(p.name)), key=lambda p: p.name,
                    reverse=True):
        try:
            meta = json.loads((d / "rehearse.json").read_text(encoding="utf-8"))
            log = (d / "runlog.jsonl").read_text(encoding="utf-8").splitlines()
        except (OSError, ValueError):
            continue
        if str(meta.get("timing", "")).startswith("fast"):
            continue
        legs = {}
        for e in map(json.loads, filter(None, log)):
            det = e.get("detail")
            if not isinstance(det, dict) or not det.get("gesture"):
                continue
            k = (e.get("step_id"), det.get("mark"))
            if e.get("phase") == "cursor_move_start" and det["gesture"] == "approach":
                legs.setdefault(k, {})["approach0"] = e["t_mono"]
            elif e.get("phase") == "cursor_arrive" and det["gesture"] in ("rect", "arrow"):
                legs.setdefault(k, {})["draw1"] = e["t_mono"]
        for k, g in legs.items():
            if {"approach0", "draw1"} <= g.keys() and k not in out:
                out[k] = (round(g["draw1"] - g["approach0"], 3), d.name)
    return out


def lead_ins(doc, exercises=None, rehearsals=None):
    """R312 item 9 (P6, R128; CREATE_A_VIDEO stage 3): a click line needs about 2 s of words before its target's name,
    for the pointer's approach from the cue word, the mark's draw and its hold before the click. Warns on a click
    step with a click target mark (target.of "action", the last one, as the planner takes it) whose words before the
    click word (where R23 and plan.click_mark_timing time the name) are shorter than the approach and draw, plus
    marks.click_hold_min_s: on such a line the gesture starts before the line, and the planner shortens it on still
    footage or lets the mark be released late (P6). Redshift's five original field lines were the case ("Under
    Port," then "I'll enter 5439."). The approach and draw: the newest voiced rehearsal's (rehearsed_gestures), else
    APPROACH_EST_S plus marks.draw_s; the words: the line's click_offset_s in lines.json when it was voiced as
    written, else the words before the click word at LEAD_WORDS_PER_S. Fable's M2: a lead-in short by
    LEAD_TOLERANCE_S or less isn't listed ("about 2 s", from noisy measures). Whatever follows the click (a paste, a
    key press, typing) doesn't matter: P6 is about the time before the click word, which the mark needs either way
    (Fable's re-check took back the paste exemption its M2 had suggested). [(step id, message)]"""
    ex_dir = (exercises or EXERCISES) / doc["exercise"]
    lines_path = ex_dir / doc.get("lines_file", "lines.json")
    lines = json.loads(lines_path.read_text(encoding="utf-8")) if lines_path.exists() else {}
    st_path = ex_dir / "edit_settings.json"
    ms = json.loads(st_path.read_text(encoding="utf-8")).get("marks", {}) if st_path.exists() else {}
    draw, floor = ms.get("draw_s", DRAW_S), ms.get("click_hold_min_s", ms.get("hold_s", CLICK_HOLD_MIN_S))
    measured = rehearsed_gestures(doc["run_prefix"], rehearsals) if doc.get("run_prefix") else {}
    variables = doc.get("variables", {})
    sub = lambda s: re.sub(r"\{(\w+)\}", lambda m: variables.get(m.group(1), m.group(0)), s)
    out, steps = [], doc["steps"]
    for i, s in enumerate(steps):
        n = s["narration"]
        click, text = n.get("click_word"), n.get("text")
        acts = [j for j, m in enumerate(s.get("marks", [])) if m.get("target", {}).get("of") == "action"]
        if not click or not text or not acts or line_only(s) or click not in words(text):
            continue
        if (s["id"], acts[-1]) in measured:
            gesture, run = measured[(s["id"], acts[-1])]
            g_src = f"rehearsal {run}"
        else:
            gesture, g_src = APPROACH_EST_S + draw, f"estimated, {APPROACH_EST_S:g} s approach + {draw:g} s draw"
        voiced = lines.get(n["line_id"], {})
        if voiced.get("text") == sub(text) and voiced.get("click_offset_s") is not None:
            lead, l_src = voiced["click_offset_s"], "lines.json"
        else:
            before = words(text).index(click)
            lead, l_src = before / LEAD_WORDS_PER_S, (f"{before} word{'' if before == 1 else 's'} at "
                                                           f"{LEAD_WORDS_PER_S:g} a second, not voiced as written")
        need = gesture + floor
        if lead < need - LEAD_TOLERANCE_S - 1e-6:
            out.append((s["id"], f"{lead:.2f} s of words before the click word {click!r} ({l_src}), "
                        f"{need - lead:.2f} s short of the {need:.2f} s its mark needs (approach and draw "
                        f"{gesture:.2f} s, {g_src}; {floor:g} s hold): lengthen the lead-in (P6, R312; "
                        "CREATE_A_VIDEO stage 3)"))
    return out


def repeat_lint(doc):
    """R304 (VIDEO_RULES T9): runs of steps that look like a repeat and aren't marked (pipeline.repeats.candidates:
    three or more items given the same steps and the same value, only the item acted on differing; Athena's four
    Integer columns, not Redshift's five connection fields, each typed its own value), and a marked group whose
    summarising line doesn't name what's left or what each gets (repeats.summary_lint). Warnings: whether a run is
    shown once and summarised is the script's call. [(step id, message)]"""
    out = []
    for c in rp.candidates(doc):
        k = c["k"]
        out.append((c["steps"][0], f"a repeat not marked (R304)? {len(c['runs'])} items get the same "
                    f"{k} step{'s' if k > 1 else ''} with the same value ({c['value']}), only the item differing: "
                    f"{', '.join(c['items'])} ({c['steps'][0]} to {c['steps'][-1]}). Show the first in full, then a "
                    "line saying what's left and what each gets (pipeline.repeats.repeat_group)"))
    return out + rp.summary_lint(doc)


def texts(step):
    """[(prefix, text)]: the line and each variant (R71), as lint() checks them."""
    n = step["narration"]
    return [(f"[{c}] " if c else "", t) for c, t in [(None, n.get("text"))] + list(n.get("variants", {}).items()) if t]


def avatar_doc(doc, exercises=None):
    """The exercise's intro and outro (its avatar_*.json), linted with the body as one script (SCRIPT_CHECKS gap 2:
    three of W34's eight hits were in an intro or outro). None when the folder has none."""
    files = sorted(((exercises or EXERCISES) / doc["exercise"]).glob("avatar_*.json"))
    docs = [(p, json.loads(p.read_text(encoding="utf-8"))) for p in files]
    mine = [x for x in docs if x[1].get("exercise") == doc["exercise"]] or docs
    if len(mine) > 1:
        raise SystemExit(f"{len(mine)} avatar files for {doc['exercise']} ({', '.join(p.name for p, _ in mine)}): the "
                         "script lints one intro and outro; move the old ones aside")
    return {**mine[0][1], "_file": mine[0][0].name} if mine else None


def terms_for(doc, exercises=None):
    """The exercise's pronunciation terms for its voice's engine; [] where the voice file is missing (a test)."""
    ex = (exercises or EXERCISES) / doc["exercise"]
    try:
        engine = json.loads((ex / doc.get("voice_file", "voice.json")).read_text(encoding="utf-8"))["engine"]
        return load_terms(doc["exercise"], engine, doc.get("pronunciation_file", "pronunciation.json"))
    except (OSError, KeyError, ValueError):
        return []


def typed_names(doc, exercises=None):
    """The hyphenated names we type, in this video or any other of the series (C-Calcs is typed in Row vs Aggregate
    and named in every Section C video after it): every exercise's steps_full.json type steps, variables filled in.
    W25: a typed name's hyphen is spoken "dash"; SAID_AS_WORDS are the names the rule itself says are said as words."""
    out = set()
    docs = [doc]
    series = doc["exercise"].split("_")[0] + "_"         # qs1_...: the Quick Series, not the workshop video
    for p in sorted((exercises or EXERCISES).glob(f"{series}*/steps_full.json")):
        try:
            docs.append(json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    for d in docs:
        v = d.get("variables", {})
        sub = lambda s: re.sub(r"\{(\w+)\}", lambda m: str(v.get(m.group(1), m.group(0))), s)
        for s in d.get("steps", []):
            if s.get("action", {}).get("type") == "type":
                out |= {m.group(0) for m in HYPHEN_NAME.finditer(sub(s["action"].get("text") or ""))}
    return out - SAID_AS_WORDS


def spoken_at(text, terms, override, d0, d1):
    """The spoken form of text[d0:d1] (respell's pieces mapped back), None under a whole-line `spoken` override."""
    if override:
        return None
    spoken, pieces, _ = respell(text, terms)
    out = []
    for a, b, s0, s1, resp in pieces:
        if b <= d0 or a >= d1:
            continue
        out.append(spoken[s0:s1] if resp else spoken[s0 + max(d0, a) - a: s0 + min(d1, b) - a])
    return "".join(out)


def structure(step):
    """W34 (#1, R443): another video or the course's structure named, or talk tied to a live class (W5's words)."""
    out = []
    for pre, text in texts(step):
        hits = [m.group(0) for m in STRUCTURE.finditer(text) if m.group(0).lower() != "this video"]
        hits += [m.group(0) for m in CLASS_TALK.finditer(text)]
        if hits:
            out.append((step["id"], "W34", pre + f"names {', '.join(repr(h) for h in dict.fromkeys(hits))}: a video "
                        "stands alone, so what it starts from is \"made earlier\", not another video's or the course's "
                        "(W34, R443)"))
    return out


def defaults_named(steps):
    """W35 (#4, R444): a kept default named before the dialog's commit click, in this line or the next two. A line
    naming one on purpose (W16) waives it: `"lint": {"W35": "W16: ..."}`."""
    out = []
    for i, s in enumerate(steps):
        commit = {x["narration"].get("click_word") for x in steps[i:i + 3]} & COMMIT
        for pre, text in texts(s):
            m = DEFAULT_NAMED.search(text)
            if m and commit and not DEFAULTS_PASSED.search(text):
                out.append((s["id"], "W35", pre + f"{m.group(0)!r} names a kept default before "
                            f"{sorted(commit)[0]!r}: a dialog kept at its defaults is passed in a few words (\"We'll "
                            "accept the defaults here and click Create.\", W35, R444)"))
    return out


def hyphens(steps, terms, typed):
    """W25 (#5; R338, R389): a hyphen in a name the viewer types is spoken "dash" ("C dash Calcs"); a name the product
    makes by joining words with one is said as the words ("Uploaded Monthly Summary"). Typed: the name is in what
    a video of the series types (typed_names). Read through the pronunciation file, as the voice gets it."""
    out = []
    for s in steps:
        for pre, text in texts(s):
            for m in HYPHEN_NAME.finditer(text):
                said = spoken_at(text, terms, s["narration"].get("spoken") if not pre else None, m.start(), m.end())
                if said is None:
                    continue
                name = m.group(0)
                dash, hyphen = (re.search(rf"\b{w}\b", said, re.I) for w in ("dash", "hyphen"))
                if name in typed and not dash:
                    out.append((s["id"], "W25", pre + f"{name!r} is typed in the series, so its hyphen is spoken "
                                f"\"dash\"; the voice gets {said!r} (W25, R338): fix its pronunciation entry, or keep "
                                "\"hyphen\" on purpose with a `lint` W25 reason"))
                elif name not in typed and (dash or hyphen):
                    out.append((s["id"], "W25", pre + f"{name!r} isn't a name the series types, so it's said as the "
                                f"words; the voice gets {said!r} (W25, R389)"))
                elif name not in typed and "-" in said:
                    out.append((s["id"], "W25", pre + f"{name!r} has no pronunciation entry, so the voice decides how "
                                "to say its hyphen: add one that says the words (W25)"))
    return out


def code_pauses(steps, terms):
    """W31 (#6, R383): a function or field name that starts a sentence gets a short spoken pause after it ("sumOver -
    adds"), checked by David's ear. Warns when the spoken text has none; a line ending on a comma is a list going on
    (LAC's "flights_overall_total,") and isn't checked."""
    out = []
    for s in steps:
        for pre, text in texts(s):
            if text.rstrip().endswith(","):
                continue
            for sent in sentences(text):
                m = CODE_NAME.match(sent)
                if not m:
                    continue
                at = text.index(sent)
                nxt = re.match(r"\s*\S+\s*", text[at + m.end():])
                said = spoken_at(text, terms, s["narration"].get("spoken") if not pre else None, at,
                                 at + m.end() + (nxt.end() if nxt else 0))   # the name and the word after it
                if said is not None and not PAUSE.search(said):
                    out.append((s["id"], "W31", pre + f"{m.group(0)!r} starts a sentence with no spoken pause after it "
                                f"(the voice gets {said!r}): add one in the pronunciation file (\"sumOver adds\": "
                                "\"sumover - adds\"), then David checks it by ear (W31, R383)"))
    return out


def has_verb(sent):
    """True when the sentence holds a verb, as far as FRAG_* can tell (W27, R508)."""
    toks = [(t.strip(".,;:!?\"'()").lower().replace("’", "'"), t) for t in sent.split()]
    for i, (t, raw) in enumerate(toks):
        if not t:
            continue
        prev = toks[i - 1][0] if i else ""
        if t in FRAG_AUX or FRAG_CONTRACTION.search(t):
            return True
        if t in FRAG_VERB_FORMS:
            if t.endswith("s") and t not in FRAG_VERBS | FRAG_IRREGULAR and prev in FRAG_NOUN_BEFORE:
                continue
            return True
        if t.endswith("ed") and len(t) > 4:
            return True
        if (t.endswith("s") and not t.endswith(("ss", "us", "is", "'s", "s'")) and len(t) > 3 and i > 0
                and prev not in FRAG_NOUN_BEFORE and not raw.endswith(",") and raw[:1].islower()):
            return True
    return False


def spoken_sentences(lines):
    """[(step id, sentence)] for [(step id, text)] in the order they're heard: a sentence goes on across steps where a
    line ends on a comma, semicolon or colon, or the next starts lower-case ("... a minus sign shows there too," then
    "and I'll click it."), and is given to the step it starts in. A line with no end mark before a capital starts no
    sentence of its own, so "Back to the regions" then "Then I'll click it." are two (Fable's review S1)."""
    out, chunk, starts = [], "", []

    def flush():
        cuts = [0] + [m.end() for m in FRAG_SENTENCE.finditer(chunk)] + [len(chunk)]
        for a, b in zip(cuts, cuts[1:]):
            if chunk[a:b].strip():
                out.append((next(sid for off, sid in reversed(starts) if off <= a), chunk[a:b].strip()))

    for sid, text in lines:
        text = text.strip()
        if chunk and not text[:1].islower() and (re.search(r"[.!?][\"')\]]*$", chunk)
                                                  or not re.search(r"[,;:]$", chunk)):
            flush()
            chunk, starts = "", []
        chunk += (" " if chunk else "")
        starts.append((len(chunk), sid))
        chunk += text
    if chunk:
        flush()
    return out


def click_targets(steps):
    """The names the body's click lines click, as each line says them (click_name), lower-cased."""
    out = set()
    for s in steps:
        n = s["narration"]
        for _, text in texts(s):
            got = click_name(text, n["click_word"], n.get("labels") or []) if n.get("click_word") else None
            if got:
                out.add(got[0].lower())
    return out


def colon_list(sent, targets, labels):
    """The items of a list after a colon that stands in for the steps (W27: "Connect to Data, Microsoft Excel, and
    then MonthlySummary"): every item one of the body's click targets, or two or more on-screen labels joined by
    "then". None for a colon that explains a word after a full clause ("a connection to data: a file, a database or a
    server"; "three regions: West, Central, and East", a counted noun), or a list that holds a verb."""
    if ":" not in sent:
        return None
    head, tail = sent.split(":", 1)
    tail = tail.strip().rstrip(".!?")
    if FRAG_COUNTED.search(head.strip()):
        return None
    items = [re.sub(r"^(?:(?:and|or|then|the)\s+)+", "", x.strip(), flags=re.I)
             for x in re.split(r",|\s+(?:and|or)\s+", tail) if x.strip()]
    items = [x for x in items if x]
    named = [x for x in items if x.lower() in targets | labels]
    if len(items) < 2 or any(has_verb(x) for x in items if x not in named):   # a name ("Connect to Data") isn't a verb
        return None
    if all(x.lower() in targets for x in items) or (len(named) >= 2 and re.search(r"\bthen\b", tail, re.I)):
        return items
    return None


def fragments(steps, frame=()):
    """W27 (R508): every spoken line is a complete sentence. Warns on a sentence with no verb ("Back to the regions.";
    a question is W30's and isn't checked) and on a list after a colon standing in for the steps (colon_list). The
    body is read as heard (spoken_sentences: a sentence split across steps is one sentence); the intro and outro
    (`frame`, the avatar file's steps) each alone, against the body's click targets and labels; a variant (R71) alone,
    less a lower-case start or an open end that the steps around it finish."""
    targets = click_targets(steps)
    labels = {x.lower() for s in steps for x in (s["narration"].get("labels") or []) if x}
    units = [(sid, "", sent) for sid, sent in spoken_sentences(
        [(s["id"], s["narration"]["text"]) for s in steps if s["narration"].get("text")])]
    for s in frame:
        units += [(s["id"], "", sent) for _, sent in spoken_sentences([(s["id"], s["narration"]["text"])])]
    for s in list(steps) + list(frame):
        for case, alt in (s["narration"].get("variants") or {}).items():
            got = spoken_sentences([(s["id"], alt)])
            got = [g for k, g in enumerate(got) if not (k == 0 and g[1][:1].islower()) and
                   not (k == len(got) - 1 and not re.search(r"[.!?][\"')\]]*$", g[1]))]
            units += [(sid, f"[{case}] ", sent) for sid, sent in got]
    names = sorted({x for s in steps for x in (s["narration"].get("labels") or []) if x}, key=len, reverse=True)
    out = []
    for sid, pre, sent in units:
        bare = sent                                     # a label inside the sentence is a name, not its verb
        for x in names:                                 # ("Back to Sort Ascending."); a sentence's first word stays
            bare = bare[:1] + re.sub(rf"(?<!\w){re.escape(x)}(?!\w)", "X", bare[1:])
        if not sent.rstrip().endswith("?") and not has_verb(bare):
            out.append((sid, "W27", pre + f"{sent!r} has no verb: a bare phrase sounds like shorthand out loud; say "
                        "what's happening in a full sentence (\"Back to the regions.\" became \"This collapses the view "
                        "back to the regions level.\", W27, R508)"))
        items = colon_list(sent, targets, labels)
        if items:
            out.append((sid, "W27", pre + f"the list after the colon ({', '.join(items)}) is the steps' own targets in "
                        "shorthand: say what was done in full clauses (\"First, we connected to the Excel file, "
                        "starting from Connect to Data.\", W27, R508)"))
    return out


def roadmap_at(intro, stage):
    """Where the intro's roadmap sentence starts (a character index), from the stage's own hook for it (the quick
    design's left_move, else opening.move_left: {word, nth}), else the sentence that says how many parts. None if
    neither is found."""
    m = ROADMAP.search(intro)                         # the sentence that says how many parts, first (Fable's 6: the
    if m:                                             # stage's move is LAC's "First", a sentence later)
        return next((intro.index(s) for s in sentences(intro)
                     if intro.index(s) <= m.start() < intro.index(s) + len(s)), m.start())
    hook = (stage.get("quick") or {}).get("left_move") or (stage.get("opening") or {}).get("move_left")
    if hook and hook.get("word"):
        hits = [m.start() for m in re.finditer(r"(?<![\w'])" + re.escape(hook["word"]) + r"(?![\w'])", intro,
                                               re.I)]                 # as the stage counts it: "we'll" is a "We'll"
        if len(hits) >= hook.get("nth", 1):
            return hits[hook.get("nth", 1) - 1]
    return None


def intro_talk(av, exercises=None):
    """W6's intro length: {s, need_s, pop_ups, roadmap, from}, the seconds of talk before the roadmap sentence (the
    voiced words' when lines.json holds the intro as written, else its words at INTRO_WORDS_PER_S), and the least the
    opening needs for its pop-ups (the stage's quick asides, the avatar label not counted). None without an intro or a
    roadmap sentence to find."""
    steps = {s["id"]: s for s in av.get("steps", [])}
    intro = (steps.get("intro") or {}).get("narration", {}).get("text")
    stage = av.get("stage") or {}
    at = roadmap_at(intro, stage) if intro else None
    if at is None:
        return None
    pops = [a for a in (stage.get("quick") or {}).get("asides", []) if a.get("art") != "avatar_label"]
    t, src = None, None
    lines_path = (exercises or EXERCISES) / av["exercise"] / "lines.json"
    line = (json.loads(lines_path.read_text(encoding="utf-8")) if lines_path.exists() else {}).get(
        steps["intro"]["narration"].get("line_id"), {})
    if line.get("text") == intro and line.get("key"):
        try:
            t = next(w["start"] for w in timing.of(line)["words"] if w["char"][0] >= at)
            src = "as voiced"
        except (OSError, KeyError, StopIteration, ValueError):
            t = None
    if t is None:
        t, src = len(intro[:at].split()) / INTRO_WORDS_PER_S, f"estimated at {INTRO_WORDS_PER_S:g} words a second"
    return {"s": t, "need_s": INTRO_MIN_S[min(len(pops), 2)], "pop_ups": len(pops), "roadmap": intro[at:at + 30],
            "from": src}


def episode_frame(av, exercises=None):
    """W6 (R30, R448): the intro opens at the promise ("In this video, ...") with no greeting and switches to doing on
    "So, let's get started."; the outro opens "Let's recap."; and the talk before the roadmap sentence runs at least
    INTRO_MIN_S for the opening's pop-ups (the stage's quick asides, the avatar label not counted): from the voiced
    words when lines.json holds the intro as written, else its words at INTRO_WORDS_PER_S. Only for the house frame
    (the stage's design "quick", every Quick Series video); the workshop video has its own."""
    if (av.get("stage") or {}).get("design") != "quick":
        return []
    out, steps = [], {s["id"]: s for s in av.get("steps", [])}
    intro = (steps.get("intro") or {}).get("narration", {}).get("text")
    outro = (steps.get("outro") or {}).get("narration", {}).get("text")
    if intro:
        if GREETING.match(intro) or not intro.startswith("In this video"):
            out.append(("intro", "W6", "the intro opens at the promise, \"In this video, ...\", with no greeting (W6)"))
        if "So, let's get started." not in intro:
            out.append(("intro", "W6", "the intro has no \"So, let's get started.\" before the walk-through (W6)"))
        talk = intro_talk(av, exercises)
        if talk and talk["s"] < talk["need_s"] - 1e-6:
            n = talk["pop_ups"]
            floor = (f"the least W6 gives (for two; {n} opening pop-ups here)" if n > 2 else
                     f"the least with {n} opening pop-up{'' if n == 1 else 's'}")
            out.append(("intro", "W6", f"{talk['s']:.1f} s of talk before the roadmap (\"{talk['roadmap']}...\", "
                        f"{talk['from']}): {talk['need_s']:g} s is {floor}, for the series card, the avatar label "
                        "and the pop-ups' 3 s each (W6, G29, R448)"))
    if outro and not outro.startswith("Let's recap."):
        out.append(("outro", "W6", "the outro opens \"Let's recap.\", mirroring the roadmap (W6)"))
    return out


def findings(doc, exercises=None, rehearsals=None):
    """Every lint finding in script order, intro to outro, [(step id, check id, message)]: each line's own (lint:
    "W1" for a sentence's length, "words" for cue, click, label and mark words), W2's (confirm), P6's (lead_ins),
    T9's (repeat_lint), and the rules pass's (R453): W34 (structure), W35 (defaults_named), W25's hyphen (hyphens),
    W31 (code_pauses), W6 (episode_frame), W27 (fragments, R508), R639 (saved_names.lint: a saved item's row clicked
    says its on-screen name), W62 (join_lint, R664: "join" only in a step about joining datasets), W32 (comma_lint,
    R410: a pair of commas round a short alternative or aside, a flag). The intro and outro (avatar_doc) get the line
    checks too."""
    steps, terms = doc["steps"], terms_for(doc, exercises)
    av = avatar_doc(doc, exercises)
    frame = [s for s in (av or {}).get("steps", []) if s.get("narration", {}).get("text")]
    every = steps + frame
    found = [(s["id"], "W1" if m.split("] ")[-1].startswith("sentence of") else "words", m)
             for s in every for m in lint(s)]
    found += [(sid, "W2", m) for sid, m in confirm(steps)]
    found += [(sid, "P6", m) for sid, m in lead_ins(doc, exercises, rehearsals)]
    found += [(sid, "T9", m) for sid, m in repeat_lint(doc)]
    found += [f for s in every for f in structure(s)] + defaults_named(steps)
    found += hyphens(every, terms, typed_names(doc, exercises)) + code_pauses(every, terms)
    found += fragments(steps, frame)                    # W27, R508: a bare phrase or a colon list of the steps
    from pipeline.narration import comma_lint           # W32 (R410): a short alternative or aside set off by a
    found += comma_lint.lint(steps, frame)              # pair of commas (", or early,"): a flag, never a stop
    from pipeline.narration import saved_names          # R639 (rule-checks 2026-12): a saved item's row clicked
    found += saved_names.lint(doc, terms)               # says its on-screen name, a hyphen spoken "dash"
    from pipeline.narration import join_lint            # W62 (R664): "join" only for the dataset join (a listing)
    found += join_lint.lint(every, doc.get("exercise"))
    found += episode_frame({**av, "exercise": doc["exercise"]}, exercises) if av else []
    order = {"intro": -1, **{s["id"]: i for i, s in enumerate(steps)}, "outro": len(steps)}
    return sorted(found, key=lambda f: order.get(f[0], len(steps) + 1))


def split_waived(doc, found, exercises=None):
    """(open, waived): a finding whose step's `lint` names its check is seen and kept, with the step's reason
    ([(step id, check, message, reason)])."""
    av = avatar_doc(doc, exercises) or {}
    waive = {s["id"]: s.get("lint", {}) for s in doc["steps"] + av.get("steps", [])}
    open_, kept = [], []
    for sid, check, msg in found:
        why = waive.get(sid, {}).get(check)
        (kept.append((sid, check, msg, why)) if why else open_.append((sid, check, msg)))
    return open_, kept


def lints(doc, exercises=None, rehearsals=None):
    """The open lint findings, [(step id, message)] in script order (findings, less what a step's `lint` waives)."""
    return [(sid, m) for sid, _, m in split_waived(doc, findings(doc, exercises, rehearsals), exercises)[0]]


def patch_of(exercise, exercises=None):
    """A take patch's master: the exercise its video.json names in `patch_of` (job Q3, Q2's route), else None."""
    vj = (exercises or EXERCISES) / exercise / "video.json"
    try:
        m = json.loads(vj.read_text(encoding="utf-8")).get("patch_of")
    except (OSError, ValueError, AttributeError):
        return None
    return m if isinstance(m, str) and m.strip() else None


def need_brief(exercise, exercises=None):
    """R313 item 6: refuses an exercise folder without a BRIEF.md (CREATE_A_VIDEO stage 0), unless it was scripted
    before the rule (BRIEF_BEFORE_R313). A take patch's folder (its video.json's `patch_of` names its master, job Q3)
    is briefed by its master's: the master must be another real exercise folder with a BRIEF.md, or one scripted
    before the rule; a patch of a patch, or of a folder that isn't there, is refused."""
    root = exercises or EXERCISES
    folder = root / exercise
    if exercise in BRIEF_BEFORE_R313 or (folder / "BRIEF.md").exists():
        return
    master = patch_of(exercise, root)
    if master and master != exercise and (root / master).is_dir() and not patch_of(master, root) and (
            master in BRIEF_BEFORE_R313 or (root / master / "BRIEF.md").exists()):
        return
    why = (f" (its video.json's patch_of names {master!r}, which isn't another exercise folder with a BRIEF.md or "
           "one scripted before R313)") if master else ""
    raise SystemExit(f"{folder}: no BRIEF.md{why}. An exercise isn't scripted without one (R313): write it first, "
                     "from the manual's section for the exercise (CREATE_A_VIDEO stage 0, \"Read the exercise\")")


def mark_text(m):
    """A mark as the script lists it. R258: a mark added in the edit (the take never made it) says so, with what it
    holds to and, for an arrow between two things, where it starts."""
    s = f"{m.get('style', 'draw')} {m['kind']} on *{m['at_word']}*"
    if not m.get("added"):
        return s
    t, fr = m["target"], m.get("from") or {}
    s += f" until *{m['until_word']}*" if m.get("until_word") else ""
    s += f", box {t['box']}" if t.get("box") else f", found by OCR as \"{t.get('match')}\"" if t.get("match") else ""
    s += f", from {fr['box']}" if fr.get("box") else ", from the click target" if fr.get("of") else ""
    s += ", released at the next name" if m.get("release_at_next") else ""
    return s + " · **added in the edit (R258)**"


def seconds(step):
    n = step["narration"]
    if not n.get("text"):
        return 0.0
    return len(n["text"].split()) / WORDS_PER_S


def mmss(s):
    return f"{int(s // 60)}:{int(round(s % 60)):02d}"


def describe_action(step):
    a = step["action"]
    kind = a["type"]
    if kind == "type":
        kind = "paste" if a.get("typing_mode") == "paste" else "type"
    what = {"none": "no action (the line plays over the picture)", "wait_claude": "wait for Claude",
            "paste": "paste formatted text" if a.get("html") else "paste a prompt", "type": "type", "scroll": "scroll Claude's reply",
            "switch_tab": "switch tab", "key": f"press {a.get('key')}"}.get(kind, kind)
    if a.get("os"):                                 # R112: a click in a Windows dialog
        o = a["os"]
        return f"{o.get('item') and 'select' or 'click'} `{o.get('item') or o.get('button')}` in the {o['window']} dialog"
    if kind in ("click", "hover", "drag"):
        loc = a["target"]["locator"]
        what += "" if loc.startswith("TODO") else f" `{loc}`"
    return what


def repeat_text(doc, g, by_id, exercises=None):
    """R304: a marked repeat group as the script shows it, under its summarising line, for David's approval: what is
    shown and said in full, the items the line names, each item's steps (recorded, not narrated) and how the edit plays
    them (the exercise's edit_settings "repeats" over the planner's house values, plan.REPEATS). Markdown lines."""
    from pipeline.edit.plan import repeat_settings
    p = (exercises or EXERCISES) / doc["exercise"] / "edit_settings.json"
    rs = repeat_settings(json.loads(p.read_text(encoding="utf-8")) if p.exists() else {})
    span = lambda ids: ids[0] if len(ids) == 1 else f"{ids[0]} to {ids[-1]}"
    play = {"speed": f"sped up {rs['speed']:g}x (forced for this group)",
            "dissolve": "as a dissolve to the finished state (forced for this group)"}.get(
        g["play"], f"sped up about {rs['speed']:g}x if their recording is {rs['speed_max_s']:g} s or less, else as a "
                   f"{rs['dissolve_s']:g} s dissolve to the finished state")
    out = [f"**Repeat (R304){': ' + g['what'] if g['what'] else ''}.** Shown and said in full: *{g['first_item']}* "
           f"({span(g['first'])}). Then the line above, over the rest: "
           + ", ".join(f"*{it}*" for it in g["items"]) + (f", each set to *{g['value']}*" if g["value"] else "")
           + f". The take records them; the video doesn't narrate them or mark anything: they play {play}, then the "
           f"finished state holds {rs['hold_s']:g} s, or to the line's last word if that is later.", ""]
    out += [f"- *{it}* ({span(ids)}): " + "; ".join(describe_action(by_id[x]) for x in ids)
            for it, ids in zip(g["items"], g["rest"])]
    return out + [""]


def render(doc, steps_name):
    voice = json.loads((EXERCISES / doc["exercise"] / doc.get("voice_file", "voice.json")).read_text(encoding="utf-8"))
    terms = load_terms(doc["exercise"], voice["engine"], doc.get("pronunciation_file", "pronunciation.json"))
    parts = doc.get("parts", {})
    steps = doc["steps"]
    groups = {g["summary"]: g for g in rp.groups(doc)}     # R304: a repeat's rest is shown under its summarising line
    rest = {x for g in groups.values() for x in g["rest_ids"]}
    by_id = {s["id"]: s for s in steps}
    counts = {k: sum(1 for s in steps if s["narration"]["status"] == k and s["id"] not in rest) for k in STATUS}
    total = sum(seconds(s) for s in steps)
    gaps = {}
    for s in steps:
        for need, by in missing(s):
            gaps.setdefault((by, need), []).append(s["id"])
    found, kept = split_waived(doc, findings(doc))
    av = avatar_doc(doc) or {}
    frame = {x["id"]: x for x in av.get("steps", []) if x.get("narration", {}).get("text")}

    out = [f"# Narration script: {doc['exercise'].replace('_', ' ')}", "",
           f"Rendered from `{steps_name}` (version {doc['version']}) by `python -m pipeline.narration.script`. "
           "Don't edit this file: notes go to Claude, who changes the steps file and renders it again.", "",
           f"- **Lines:** {counts['approved']} approved, {counts['draft']} draft, "
           f"{counts['pending_post_run']} written after the run or the exploration (their points are below).",
           f"- **Voiced so far:** about {mmss(total)} at Andrew's pace, before the live footage (time-lapses, "
           "title card, 1x permission prompts).",
           ""]
    out += ["## Not built yet", "", "| Builds it | Capability | Steps |", "|---|---|---|"]
    order = list(NOT_BUILT)
    for (by, need), ids in sorted(gaps.items(), key=lambda kv: (kv[0][0], order.index(kv[0][1]))):
        span = ids[0] if len(ids) == 1 else f"{len(ids)} steps: {', '.join(ids)}"
        out.append(f"| {by} | {NEED_LABEL.get(need, need)} | {span} |")
    out.append("")
    if found:
        out += ["## Lint", ""] + [f"- **{sid}** ({chk}): {msg}" for sid, chk, msg in found] + [""]
    if kept:                                            # R453: a step's `lint` waiver, seen and kept
        out += ["## Lint: seen and kept", ""] + [f"- **{sid}** ({chk}): {msg} *Kept: {why}*"
                                                  for sid, chk, msg, why in kept] + [""]

    def frame_line(sid, title):                         # SCRIPT_CHECKS gap 2: the intro and outro in the script
        if sid not in frame:
            return []
        text = frame[sid]["narration"]["text"]
        said = respell(text, terms, frame[sid]["narration"].get("spoken"))[0]
        return [f"## {title}", "", f"*From `{av['_file']}`.*", "", f"> {text}", ""] + \
            ([f"<sub>Spoken: {said}</sub>", ""] if said != text else [])

    out += frame_line("intro", "Intro")

    for part in sorted({s["part"] for s in steps}):
        ps = [s for s in steps if s["part"] == part]
        manual = sorted({s["manual_step"] for s in ps if s.get("manual_step")})
        span = f" (doc steps {manual[0]} to {manual[-1]})" if len(manual) > 1 else \
            f" (doc step {manual[0]})" if manual else ""
        title = parts.get(str(part), "")
        out += [f"## Part {part}: {title}{span}", "", f"Voiced about {mmss(sum(seconds(s) for s in ps))}.", ""]
        for s in ps:
            if s["id"] in rest:                       # listed under its summarising line (repeat_text)
                continue
            n = s["narration"]
            head = f"**{s['id']}** · {describe_action(s)}"
            if s["segment"] != "scripted":
                head += f" · *{s['segment']}*"
            if s.get("only_if"):
                head += " · *conditional*"
            if n["status"] != "draft":
                head += f" · {STATUS[n['status']]}"
            need = missing(s)
            if need:
                head += " · needs " + ", ".join(f"{NEED_LABEL.get(x, x)} ({by})" for x, by in need)
            out.append(head)
            out.append("")
            if n.get("text"):
                out.append(f"> {n['text']}")
                out.append("")
                spoken = respell(n["text"], terms, n.get("spoken"))[0]
                if spoken != n["text"]:
                    out += [f"<sub>Spoken: {spoken}</sub>", ""]
            extras = []
            if n.get("labels"):
                extras.append("labels: " + ", ".join(f"*{x}*" for x in n["labels"]))
            for h in s.get("highlights", []):
                extras.append(f"highlight \"{h['match']}\" on *{h['cue_word']}*")
            for m in s.get("marks", []):
                extras.append(mark_text(m))
            for case, alt in n.get("variants", {}).items():
                extras.append(f"*{case}* variant (R71): {alt}")
            if extras:
                out += [f"- {e}" for e in extras] + [""]
            if s["action"]["type"] == "type":
                out += ["```text", s["action"]["text"], "```", ""]
            if n.get("points"):
                out += ["Must cover, if it happens:", ""] + [f"- {p}" for p in n["points"]] + [""]
            if s.get("notes"):
                out += [f"<sub>{s['notes']}</sub>", ""]
            if s["id"] in groups:
                out += repeat_text(doc, groups[s["id"]], by_id)
    out += frame_line("outro", "Outro")
    return "\n".join(out).rstrip() + "\n"


def main(path):
    path = Path(path)
    need_brief(json.loads(path.read_text(encoding="utf-8"))["exercise"])     # R313 item 6, before anything else
    doc = load_steps(path)
    md = path.with_name("script_" + path.stem.removeprefix("steps_") + ".md")
    md.write_text(render(doc, path.name), encoding="utf-8")
    found, kept = split_waived(doc, findings(doc))
    print(md, f"({len(found)} lint findings, {len(kept)} seen and kept)")
    for sid, chk, m in found:
        print(f"  {sid} ({chk}): {m}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
