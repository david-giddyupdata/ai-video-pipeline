"""The rulebook's index, regenerated from VIDEO_RULES.md (R512): every Part 1 rule by stage and how it is checked.

    python tools/rules_index.py            # -> D:\\Videos\\Global Assets\\VIDEO_RULES.index.yaml, and what didn't parse
    python tools/rules_index.py --check    # parse only: exit 1 when a rule fails to parse
    python tools/rules_index.py --misses   # David's review notes per rule, most missed first, with each rule's check
                                           # status (VIDEO_RULES.misses.yaml; writes nothing)

VIDEO_RULES.md stays the one source; this file is generated from it and never edited by hand. Made from the 2026-11-05
proposal (research/rules_revisit/make_index.py, left as it was). Each rule: id; stage (where in the order of work an
agent meets it); also (other stages that need it); line (the rule in one line); check (auto, review, editor, david,
process); status (built; to build; manual: a person or reviewer checks it; process: how a round runs); refs (R
numbers in RULES.md); house (where Part 2 sets its value); aid (a tail's "aid, still to judge" clauses: a built check
that helps the judge without making the rule "built", split_aid). tools/rules_checklist.py reads parse() for a stage's
checklist; the full text of each rule is parse()'s `text`, not written to the YAML.

The miss count (job Q2, 2026-12-05; research/qs2027/RULEBOOK_OPTIONS_20261205.md option 2): VIDEO_RULES.misses.yaml,
kept by hand beside the rulebook, tags each of David's review notes with the rule it shows was missed (`misses`), the
rule a note made or widened (`new`), or nothing (`none`). load_misses() reads and checks it (every id a current rule,
every note of every review tagged once at least); the index gains `misses: N` per rule and `misses_built: N` (those a
built check missed or only listed: a check's gap); --misses lists them, most missed first.
"""
import json
import re
import sys
from collections import OrderedDict, defaultdict
from pathlib import Path

SRC = Path(r"D:\Videos\Global Assets\VIDEO_RULES.md")
OUT = Path(r"D:\Videos\Global Assets\VIDEO_RULES.index.yaml")
MISSES = Path(r"D:\Videos\Global Assets\VIDEO_RULES.misses.yaml")
BUILT_CHECK = ("missed", "listed", "none")   # a miss's built check: let it through, only listed it, or none measures it
ID = r"[SWCPTXKGVF]\d+"

STAGES = OrderedDict([
    ("script", "1 The script and the voice"),
    ("take", "2 Mapping and the take"),
    ("edit", "3 The edit: cuts, marks, pointer and camera"),
    ("captions", "4 Captions"),
    ("overlays", "5 Overlays"),
    ("stage", "6 The avatar's stage and the oval"),
    ("sound", "7 Sound and the mix"),
    ("review", "8 Review and the round"),
])
BY_LETTER = {"W": "script", "C": "captions", "P": "edit", "T": "edit", "K": "edit", "G": "overlays", "V": "review",
             "S": "sound", "X": "edit", "F": "overlays"}
STAGE_OF = {                       # the exceptions to BY_LETTER (the 2026-11-05 proposal's)
    "S4": "edit",      # dead air: the plan's gaps, closed with words
    "S5": "edit",      # the beat at a mode change: the plan
    "S6": "script",    # the spoken pause before a label: the voice file
    "S7": "script",    # sentence ends: the voice build
    "S9": "overlays",
    "X4": "take", "X5": "take",
    "X12": "take",     # R625 (D15): a scroll that brings something into view is a mapped step with its line
    "X6": "stage", "X7": "stage",
    "C7": "stage",
    "G20": "edit",     # chapter cards are the plan's
    "G22": "stage", "G23": "stage", "G27": "stage", "G29": "stage", "G30": "stage",
    "G36": "stage",    # R532: the opening art and the outro's finished product sit on the stage's cards
    "T6": "overlays", "T7": "overlays",
    "P9": "overlays", "P17": "overlays",
    "X13": "take",     # job U5's proposal (job V2): the colours are picked during the take, not by its letter's edit
    "W57": "overlays", # job U5's proposal (job V2): map art is the overlays' (and the stage's, ALSO), not the script's
}
ALSO = {
    "W2": ["edit"], "W3": ["edit"], "W6": ["stage"], "W7": ["overlays"], "W21": ["edit"], "W26": ["overlays"],
    "W33": ["overlays"], "S4": ["script"], "T9": ["script"], "T10": ["script"], "P1": ["script"], "P6": ["script"],
    "K11": ["take"], "K7": ["take"], "X1": ["take"], "X2": ["take"], "X3": ["take"], "G13": ["edit"],
    "C2": ["overlays"], "C6": ["overlays"], "G15": ["captions"], "G23": ["captions"], "X7": ["captions"],
    "S8": ["edit"], "S13": ["edit"], "S12": ["edit"], "W25": ["sound"], "W30": ["sound"], "W31": ["sound"],
    "W32": ["sound"], "F1": ["edit", "stage", "captions"], "G36": ["overlays"], "G37": ["stage"],
    "W44": ["overlays"], "W45": ["take", "overlays"], "X12": ["script"], "V9": ["take"],   # R621, R622, R625
    "W57": ["stage"],  # job U5's proposal (job V2): the intro art sits on the stage's cards
    "W40": ["edit"],   # job U5's proposal (job V2): R588's timing (a silent step's key said within a second of the
}                      # press) shows only in the edit
# a Part 1 line that isn't a rule's continuation, though not indented (the overlay section's sub-headings)
NOT_CONTINUED = ("#", "- ", "Does", "Size", "Contrast", "Colour", "Placement", "Motion")


def bullets(part1):
    """[(first line number, [lines])]: each Part 1 rule's bullet, its indented lines joined on."""
    out, cur = [], None
    for no, line in enumerate(part1.splitlines(), 1):
        if re.match(rf"^- \*\*{ID}\b", line):
            if cur:
                out.append(cur)
            cur = (no, [line])
        elif cur is not None and line.startswith("  "):
            cur[1].append(line)
        else:
            if cur:
                out.append(cur)
            cur = None
    if cur:
        out.append(cur)
    return out


AID = re.compile(r"^aid\b", re.I)


def split_aid(check):
    """(the check note without its aid clauses, [aid clauses]). A tail's clause (between top-level semicolons) that
    starts "aid" ("aid, still to judge: `saved_names.py` before voicing") names a built check that helps whoever
    judges the rule but doesn't measure it: the rule's kinds and status come from its other clauses, so it stays
    "to judge" on its stage's checklist with its full text, instead of shrinking to a "partly measured" line (job U5's
    proposal, W36 and W38; job V2). Semicolons inside parentheses or backticks don't split."""
    parts, cur, depth, tick = [], "", 0, False
    for ch in check:
        if ch == "`":
            tick = not tick
        elif not tick and ch == "(":
            depth += 1
        elif not tick and ch == ")":
            depth = max(0, depth - 1)
        if ch == ";" and depth == 0 and not tick:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    parts.append(cur.strip())
    aid = [p for p in parts if AID.match(p)]
    return "; ".join(p for p in parts if p and not AID.match(p)), aid


def one_line(bold, rest):
    one = bold.rstrip(":").strip().removesuffix(".")
    first = re.split(r"(?<=[.;:])\s", rest, maxsplit=1)[0].strip()
    if one.endswith(","):                      # the bold part stops mid-sentence: finish the sentence
        one = (one[:-1] + " " + first).strip().rstrip(".;:")
    elif len(one) < 25:                        # a short label: add the rule's first clause
        one = (one + ": " + first).strip()
    if len(one) > 170:
        one = one[:167].rsplit(" ", 1)[0] + " ..."
    return re.sub(r"\s+", " ", one)


def parse(text=None):
    """{"rules": {id: {...}}, "merged": {id: {...}}, "failed": [(line no, first 80 chars)], "missing": [ids]} from the
    rulebook's text. A rule's `text` is its whole bullet, as the rulebook says it (the checklist quotes it)."""
    text = text if text is not None else SRC.read_text(encoding="utf-8")
    part1, part2 = text.split("# Part 2:", 1)
    rules, merged, failed = OrderedDict(), OrderedDict(), []
    for no, lines in bullets(part1):
        body = " ".join(s.strip() for s in lines)
        mp = re.match(rf"^- \*\*({ID})\*\*\s*\((.*?)\): now part of ({ID})", body)
        if mp:
            merged[mp.group(1)] = dict(id=mp.group(1), was=mp.group(2), into=mp.group(3))
            continue
        m = re.match(rf"^- \*\*({ID})\s+(.*?)\*\*(.*)$", body)
        if not m:
            failed.append((no, body[:80]))
            continue
        rid, bold, rest = m.group(1), m.group(2).strip(), m.group(3).strip()
        tails = re.findall(r"\*(R\d+[^*]*)\*", body)            # the italic tail: the last *...* that starts with R
        tail = tails[-1] if tails else ""
        refs = sorted(set(re.findall(r"R\d+", tail)), key=lambda r: int(r[1:]))
        cm = re.search(r"\.\s+((?:auto|review|editor|David|the|aid)\b.*)$", tail)
        check = cm.group(1).rstrip(".").strip() if cm else ""
        judged, aid = split_aid(check)                # job U5's proposal (job V2): an "aid, still to judge" clause
        cl = judged.lower()                           # names a built check that helps the judge; it isn't "auto"
        kinds = [k for k in ("auto", "review", "editor", "david") if re.search(r"\b" + k + r"\b", cl)]
        if re.search(r"\breader\b|\bchecker\b", cl) and "review" not in kinds:   # W36 to W38: "the second reader"
            kinds.append("review")
        if "build stops" in cl or "narration build" in cl:
            kinds = ["auto"] + [k for k in kinds if k != "auto"]
        if rid.startswith("V") and not kinds:         # job U5's proposal (job V2): a V rule keeps its own kinds (V10:
            kinds = ["process"]                       # the editor's), so one a person judges reaches a checklist
        status = ("to build" if re.search(r"to build|not built", cl) else "built" if "auto" in kinds else
                  "process" if kinds == ["process"] else "manual")
        if not kinds or not refs:
            failed.append((no, f"{rid}: no {'check' if not kinds else 'R numbers'} found in its italic tail"))
        stage = STAGE_OF.get(rid, BY_LETTER[rid[0]])
        rules[rid] = dict(id=rid, stage=stage, also=ALSO.get(rid, []), line=one_line(bold, rest), check=kinds,
                          check_note=check, status=status, refs=refs, house="", text=body[2:], at=no, aid=aid)
    house = defaultdict(list)
    for line in part2.splitlines():
        m = re.match(rf"^\| (?:[^|(]*\()?({ID}(?:, {ID})*)\)? \| (.*?) \| (.*?) \| (.*?) \|$", line)
        m3 = None if m else re.match(rf"^\| [^|(]*\(({ID}(?:, {ID})*)\) \| (.*?) \| (.*?) \|$", line)
        if m or m3:                                    # a first cell "V2", or "The independent reviewer (V2)" in a
            ids, where = (m.group(1), m.group(3)) if m else (m3.group(1), m3.group(2))   # 3-cell row (Fable I1)
            for rid in ids.split(", "):
                house[rid].append(re.sub(r"`", "", where).strip())
    for rid, where in house.items():
        if rid in rules:
            rules[rid]["house"] = "; ".join(where)
    named = set(re.findall(rf"^- \*\*({ID})\b", part1, re.M))
    return {"rules": rules, "merged": merged, "failed": failed,
            "missing": sorted(named - set(rules) - set(merged), key=lambda r: (r[0], int(r[1:])))}


JUDGED = {"review", "editor", "david"}


def for_stage(idx, stage, judged_only=True):
    """The rules a stage's reader meets (its own, then `also`); judged_only: those no check measures (status manual
    or to build) that a reviewer, the editor or David judges: a stage's checklist (R512)."""
    rs = [r for r in idx["rules"].values() if r["stage"] == stage] + \
         [r for r in idx["rules"].values() if stage in r["also"]]
    if judged_only:
        rs = [r for r in rs if r["status"] in ("manual", "to build") and set(r["check"]) & JUDGED]
    return rs


def partly_measured(idx, stage):
    """The stage's rules with a built check and a reviewer's look besides (W3: "auto; review")."""
    return [r for r in for_stage(idx, stage, judged_only=False) if r["status"] == "built" and set(r["check"]) & JUDGED]


def note_numbers(spec):
    """{1, 2, ...} from a review's "notes" field ("1-21", "42-47, 49-85"); ValueError on a part that isn't a number
    or a range, or a range that runs backwards ("4-1")."""
    out = set()
    for part in str(spec).split(","):
        part = part.strip()
        if not part:
            continue
        a, _, b = part.partition("-")
        a, b = int(a), int(b or a)
        if b < a:
            raise ValueError(f"the range {part!r} runs backwards")
        out |= set(range(a, b + 1))
    return out


def load_misses(idx, path=None):
    """{"misses": {id: [entry]}, "new": {id: [entry]}, "none": [entry], "reviews": {...}, "failed": [str]} from the
    misses file. An entry is a dict with review, note and date (and built_check, why, r, then). Failed: an id that
    isn't a rule of today's book (a merged id names the rule to file it under), an entry without review, note or date,
    a review or note the file's `reviews` doesn't hold, an entry whose date isn't its review's, a miss whose
    built_check isn't one of BUILT_CHECK, a note filed twice under one rule, a note under `none` that a rule also
    tags, a review's note that no section tags, and a section of the wrong shape (misses and new are mappings of
    rule id to a list, none a list). PyYAML is needed to read the file; without it the misses aren't read (a failure)."""
    empty = lambda why: {"misses": {}, "new": {}, "none": [], "reviews": {}, "failed": [f"not read: {why}"]}
    try:
        import yaml
    except ImportError:
        return empty("no PyYAML (pip install pyyaml)")
    path = Path(path) if path else MISSES
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except (OSError, yaml.YAMLError) as e:          # V1: a reader that raises reports, never passes silently
        return empty(e)
    if not isinstance(data, dict):
        return empty("not a mapping")
    shapes = {"reviews": dict, "misses": dict, "new": dict, "none": list}
    wrong = [f"{k} isn't a {t.__name__ if t is list else 'mapping'}" for k, t in shapes.items()
             if not isinstance(data.get(k) or t(), t)]
    if wrong:
        return empty("; ".join(wrong))
    reviews = data.get("reviews") or {}
    out = {"misses": {}, "new": {}, "none": [], "reviews": reviews, "failed": []}
    fail = out["failed"].append
    notes = {}
    for name, rv in reviews.items():
        if not isinstance(rv, dict) or "notes" not in rv or "date" not in rv:
            fail(f"review {name}: no notes or date")
            continue
        try:
            notes[name] = note_numbers(rv["notes"]) - {int(n) for n in rv.get("absent") or []}
        except (TypeError, ValueError) as e:
            fail(f"review {name}: notes {rv['notes']!r} or absent {rv.get('absent')!r} isn't a list of numbers ({e})")
    seen = set()

    def entry_ok(where, e):
        if not isinstance(e, dict) or not all(k in e for k in ("review", "note", "date")):
            fail(f"{where}: an entry without review, note and date: {e!r}")
            return False
        if e["review"] not in notes:
            fail(f"{where}: review {e['review']} isn't in the file's reviews")
            return False
        if not str(e["note"]).isdigit():
            fail(f"{where}: {e['review']} note {e['note']!r} isn't a number")
            return False
        if int(e["note"]) not in notes[e["review"]]:
            fail(f"{where}: {e['review']} has no note {e['note']}")
            return False
        if str(e["date"]) != str(reviews[e["review"]]["date"]):
            fail(f"{where}: {e['review']} note {e['note']}: date {e['date']} isn't its review's "
                 f"({reviews[e['review']]['date']})")
            return False
        seen.add((e["review"], int(e["note"])))
        return True

    for section in ("misses", "new"):
        for rid, entries in (data.get(section) or {}).items():
            rid = str(rid)
            if rid not in idx["rules"]:
                into = idx["merged"].get(rid, {}).get("into")
                fail(f"{section} {rid}: " + (f"a merged id: file it under {into} (keep {rid} as `then`)" if into
                                             else "not a rule of today's book"))
                continue
            kept, keys = [], set()
            for e in entries or []:
                if not entry_ok(f"{section} {rid}", e):
                    continue
                key = (e["review"], int(e["note"]))
                if key in keys:
                    fail(f"{section} {rid}: {e['review']} note {e['note']} filed twice")
                    continue
                keys.add(key)
                if section == "misses" and e.get("built_check") not in BUILT_CHECK:
                    fail(f"misses {rid}: {e['review']} note {e['note']}: built_check must be one of "
                         f"{', '.join(BUILT_CHECK)}, not {e.get('built_check')!r}")
                    continue
                kept.append(e)
            out[section][rid] = kept
    ruled = {(e["review"], int(e["note"])) for sec in ("misses", "new") for es in out[sec].values() for e in es}
    for e in data.get("none") or []:
        if not entry_ok("none", e):
            continue
        if (e["review"], int(e["note"])) in ruled:
            fail(f"none: {e['review']} note {e['note']} is also tagged with a rule (none means no rule)")
            continue
        out["none"].append(e)
    for name, nos in notes.items():
        for no in sorted(nos):
            if (name, no) not in seen:
                fail(f"{name} note {no}: not tagged (misses, new or none)")
    return out


def attach_misses(idx, m):
    """Each rule's `misses` (notes that show it was missed), `misses_built` (of those, the ones a built check let
    through or only listed) and `new_notes` (notes that made or widened it), from load_misses()."""
    for rid, r in idx["rules"].items():
        ms = m["misses"].get(rid, [])
        r["misses"] = len(ms)
        r["misses_built"] = sum(1 for e in ms if e.get("built_check") in ("missed", "listed"))
        r["new_notes"] = len(m["new"].get(rid, []))
    return idx


def misses_listing(idx, m):
    """The --misses listing: every rule a note tags, most missed first (then the check's gaps, then the notes that made
    it), with its check status and stage; then the rules missed twice or more that no built check measures (status
    manual or to build): the next checks to build."""
    attach_misses(idx, m)
    rs = [r for r in idx["rules"].values() if r["misses"] or r["new_notes"]]
    rs.sort(key=lambda r: (-r["misses"], -r["misses_built"], -r["new_notes"], r["id"][0], int(r["id"][1:])))
    tagged = {(e["review"], int(e["note"])) for sec in ("misses", "new") for es in m[sec].values() for e in es}
    tagged |= {(e["review"], int(e["note"])) for e in m["none"]}
    n_miss = sum(len(es) for es in m["misses"].values())
    n_new = sum(len(es) for es in m["new"].values())
    out = [f"Misses per rule ({MISSES.name}): {len(tagged)} notes in {len(m['reviews'])} reviews; {n_miss} misses "
           f"of {sum(1 for es in m['misses'].values() if es)} rules, {n_new} notes that made or widened a rule, "
           f"{len(m['none'])} none",
           "  'gap' counts the misses a built check let through (missed) or found and only listed (listed).",
           f"  {'rule':<5} {'misses':>6} {'gap':>4} {'new':>4}  {'status':<9} {'stage':<9} line"]
    for r in rs:
        out.append(f"  {r['id']:<5} {r['misses']:>6} {r['misses_built']:>4} {r['new_notes']:>4}  {r['status']:<9} "
                   f"{r['stage']:<9} {r['line'][:80]}")
    nxt = [r for r in rs if r["misses"] >= 2 and r["status"] in ("manual", "to build")]
    out.append("Missed twice or more, and its check is manual or still to build (a 'to build' rule may have a part "
               "built: its gap is what that part let through): the next checks to build:")
    out += [f"  {r['id']} ({r['misses']} misses, {r['status']}, gap {r['misses_built']}): {r['line'][:80]}"
            for r in nxt] or ["  none"]
    return "\n".join(out)


def to_yaml(idx):
    q = lambda s: json.dumps(s, ensure_ascii=False)                      # JSON-quoted scalars are valid YAML
    out = ["# VIDEO_RULES.index.yaml: the index of VIDEO_RULES.md Part 1 (R512). GENERATED by",
           "# AIDrivenVideo/tools/rules_index.py from VIDEO_RULES.md, the one source: never edit this file, edit the",
           "# rulebook and run the tool. Fields: id; stage (where in the order of work an agent meets it); also (other",
           "# stages that need it); line (the rule in one line); check (auto, review, editor, david, process); status",
           "# (built, to build, manual = a person or reviewer checks it, process = how a round runs); refs (R numbers",
           "# in RULES.md); aid (a built check that helps the judge, the rule still judged); house (where Part 2 sets",
           "# its value); misses (David's review notes that show it was missed, VIDEO_RULES.misses.yaml; misses_built:",
           "# of those, the ones a built check let through or only listed); at (its line in the rulebook's Part 1).",
           "stages:"] + [f"  {k}: {q(v)}" for k, v in STAGES.items()] + ["rules:"]
    for rid, r in idx["rules"].items():
        out += [f"  - id: {rid}", f"    stage: {r['stage']}"]
        if r["also"]:
            out.append(f"    also: [{', '.join(r['also'])}]")
        out += [f"    line: {q(r['line'])}", f"    check: [{', '.join(r['check'])}]"]
        if r["check_note"] and r["check_note"] not in ("auto", "review", "editor", "review; editor", "auto; review",
                                                       "auto; editor"):
            out.append(f"    check_note: {q(r['check_note'])}")
        out += [f"    status: {q(r['status'])}", f"    refs: [{', '.join(r['refs'])}]"]
        if r.get("aid"):                              # a built check that helps the judge (split_aid)
            out.append(f"    aid: {q('; '.join(r['aid']))}")
        if r["house"]:
            out.append(f"    house: {q(r['house'])}")
        if r.get("misses"):                           # the miss count (attach_misses), only where a note tags it
            out.append(f"    misses: {r['misses']}")
            if r.get("misses_built"):
                out.append(f"    misses_built: {r['misses_built']}")
        out.append(f"    at: {r['at']}")
    if idx["merged"]:
        out.append("merged:   # retired ids, kept so old citations land")
        for rid, mm in idx["merged"].items():
            out += [f"  - id: {rid}", f"    was: {q(mm['was'])}", f"    into: {mm['into']}"]
    return "\n".join(out) + "\n"


def main(argv):
    idx = parse()
    rs = idx["rules"].values()
    print(f"{len(idx['rules'])} rules ({len(idx['merged'])} merged ids):",
          ", ".join(f"{sum(1 for r in rs if r['status'] == s)} {s}" for s in ("built", "to build", "manual", "process")))
    for k in STAGES:
        print(f"  {k}: {len([r for r in rs if r['stage'] == k])} rules, {len(for_stage(idx, k))} for its checklist")
    for no, what in idx["failed"]:
        print(f"  did not parse, Part 1 line {no}: {what}")
    for rid in idx["missing"]:
        print(f"  named in Part 1 but not indexed: {rid}")
    m = None
    if MISSES.exists():
        m = load_misses(idx)
        attach_misses(idx, m)
        for what in m["failed"]:
            print(f"  misses file: {what}")
    else:
        print(f"  no misses file ({MISSES}): the index carries no miss counts")
    if "--misses" in argv:                            # a listing: reads, writes nothing
        if m is None:
            return 1
        print(misses_listing(idx, m))
    elif "--check" not in argv:
        OUT.write_text(to_yaml(idx), encoding="utf-8", newline="\n")
        print(OUT)
    return 1 if idx["failed"] or idx["missing"] or (m and m["failed"]) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
