"""R304 (VIDEO_RULES T9): repeated steps are shown once, then summarised.

A repeat group is the same steps done for several items with the same value (Athena's four whole-number columns, each
clicked, its new row's dropdown opened, Integer chosen). In the steps file:

  * the first item's steps, shown and said in full like any steps;
  * a summarising line: a line-only step (`after` the first item's last step) whose `repeat` describes the group
    ({"what", "value", "first": {"item", "steps"}, "rest": [{"item", "steps"}, ...], "play"}); its line says what's
    left and what each gets ("We'll do the same for distance, flights and weather_delay. Each becomes Integer."; for
    one item left, "... and similarly, we'll do X again.");
  * the rest of the items' steps, right after it, each `repeat_of` the summarising step, with no narration of their
    own (text null), no marks, labels, `about`, `whole` or `values`.

The take records every repeat: the runner runs a step without a line at its own pace (pipeline.driver.runner: the
default cue, no live marks), and pipeline.s1.narration_lengths leaves out a rest step's stale lines.json entry. The
planner (pipeline.edit.plan, plan_repeat) plays the rest's recording sped up (about 4x, when its kept recording is 20 s
or less) or dissolves to the finished state (longer), under the summarising line, ending on a hold of the finished
state. The script (pipeline.narration.script) shows the group, and its lint lists runs of steps that look like a repeat
and aren't marked (candidates()).

    from pipeline.repeats import repeat_group       # in an exercise's make_steps.py, after its steps are built
"""
import re

REPEAT_KEYS_DROPPED = ("marks", "highlights", "about", "whole", "values", "not_pointed", "overlay", "zoom", "show_page",
                       "card_s", "card_until")       # what a rest step loses: the edit draws nothing for it


class RepeatError(ValueError):
    pass


def repeat_group(steps, sid, text, first, rest, value=None, what=None, play=None, line_id=None, **extra):
    """Marks a repeat group in `steps` (the list a make_steps.py builds, in order) and returns the summarising step.

    sid, text: the summarising line-only step's id and its line, which says what's left and what each gets ("We'll do
    the same for distance, flights and weather_delay. Each becomes Integer."). first: (item, [step ids]) shown and
    said in full; rest: [(item, [step ids]), ...], the items the line names, in the order their steps follow. value:
    what each item gets (for the script and its lint); what: the group in a few words; play: "speed" or "dissolve" to
    force one ("auto", the default, picks by the rest's length). line_id: the summarising line's id (default: the
    first step's line id prefix plus sid). extra: more fields for the summarising step (notes, marks, about).

    The summarising step goes right after the first item's last step (`after` it). Each rest step keeps its action,
    expect and the runner's own fields (the take records it), loses its line (text, cue and click words, labels) and
    what the edit draws for a line (REPEAT_KEYS_DROPPED), and gets `repeat_of`. The rest's steps must already follow
    the first item's, in the order given. Raises RepeatError on ids it can't find or out of order."""
    by_id = {s["id"]: s for s in steps}
    f_item, f_ids = first
    rest = [(item, list(ids)) for item, ids in rest]
    missing = [i for i in list(f_ids) + [i for _, ids in rest for i in ids] if i not in by_id]
    if missing:
        raise RepeatError(f"repeat {sid}: no step {', '.join(missing)}")
    last = by_id[f_ids[-1]]
    lid = last["narration"]["line_id"]
    prefix = lid[:-len(last["id"]) - 1] if lid.endswith("." + last["id"]) else lid.rsplit(".", 2)[0]
    summary = {"id": sid, "manual_step": last.get("manual_step"), "part": last["part"], "segment": last["segment"],
               "action": {"type": "none"}, "expect": {"kind": "none"},
               "narration": {"line_id": line_id or f"{prefix}.{sid}", "text": text, "cue_word": None,
                             "click_word": None, "status": "draft", "source": "clone"},
               "after": f_ids[-1],
               "repeat": {**({"what": what} if what else {}), **({"value": value} if value else {}),
                          "first": {"item": f_item, "steps": list(f_ids)},
                          "rest": [{"item": item, "steps": ids} for item, ids in rest],
                          **({"play": play} if play else {})}}
    if summary["manual_step"] is None:
        summary.pop("manual_step")
    summary.update(extra)
    for _, ids in rest:
        for i in ids:
            s = by_id[i]
            n = s["narration"]
            for k in ("labels", "variants", "points", "spoken"):
                n.pop(k, None)
            n.update(text=None, cue_word=None, click_word=None)
            for k in REPEAT_KEYS_DROPPED:
                s.pop(k, None)
            s["repeat_of"] = sid
            s["notes"] = (s["notes"] + " " if s.get("notes") else "") + (
                f"R304: one of the rest of {sid}'s repeat group; recorded, not narrated (the edit speeds it up or "
                "dissolves over it)")
    steps.insert(steps.index(last) + 1, summary)
    groups({"steps": steps})                          # the result must read back as a group
    return summary


def line_only(step):
    return bool(step.get("after") or step.get("during"))


def groups(doc):
    """The steps file's repeat groups, in order: [{"summary": id, "first": [ids], "rest": [[ids], ...], "items": [the
    rest's items], "first_item", "value", "what", "play", "rest_ids": [ids]}]. Raises RepeatError where a group doesn't
    read as one (R304): its summarising step not a line-only step after the first item's last step; the first item's
    steps not right before it (line-only steps among them allowed); the rest's steps not right after it, in order, each
    `repeat_of` it, with no line and no marks; an item with a different number of steps from the first; a step
    `repeat_of` a group that doesn't list it."""
    steps = doc["steps"]
    pos = {s["id"]: i for i, s in enumerate(steps)}
    out, listed = [], set()
    for i, s in enumerate(steps):
        g = s.get("repeat")
        if not g:
            continue
        sid = s["id"]
        f_ids = list(g["first"]["steps"])
        if s.get("action", {}).get("type") != "none" or not s.get("after") or s.get("during"):
            raise RepeatError(f"{sid}: a repeat's summarising line is a line-only step (action none, `after`, no "
                              "`during`)")
        if s["after"] != f_ids[-1]:
            raise RepeatError(f"{sid}: its `after` ({s['after']}) isn't the first item's last step ({f_ids[-1]})")
        bad = [x for x in f_ids if x not in pos]
        if bad:
            raise RepeatError(f"{sid}: its first item names steps not in the file: {', '.join(bad)}")
        before = [x["id"] for x in steps[pos[f_ids[0]]:i] if not line_only(x)]
        if before != [x for x in f_ids if not line_only(steps[pos[x]])]:
            raise RepeatError(f"{sid}: the first item's steps {f_ids} aren't the steps right before it ({before})")
        rest = [list(r["steps"]) for r in g["rest"]]
        want = [x for ids in rest for x in ids]
        got = [x["id"] for x in steps[i + 1:i + 1 + len(want)]]
        if got != want:
            raise RepeatError(f"{sid}: the rest's steps {want} aren't the steps right after it ({got})")
        for r, ids in zip(g["rest"], rest):
            if len(ids) != len(f_ids):
                raise RepeatError(f"{sid}: item {r['item']!r} has {len(ids)} steps, the first item "
                                  f"{g['first']['item']!r} {len(f_ids)}: a repeat does the same steps")
        for x in want:
            st = steps[pos[x]]
            if st.get("repeat_of") != sid:
                raise RepeatError(f"{x}: one of {sid}'s rest, so it needs \"repeat_of\": \"{sid}\"")
            if (st.get("narration") or {}).get("text") or st.get("marks") or line_only(st):
                raise RepeatError(f"{x}: one of {sid}'s rest has a line, marks or `after`: the rest is recorded, "
                                  "not narrated (R304)")
        listed |= set(want)
        out.append({"summary": sid, "first": f_ids, "first_item": g["first"]["item"], "rest": rest,
                    "items": [r["item"] for r in g["rest"]], "value": g.get("value"), "what": g.get("what"),
                    "play": g.get("play", "auto"), "rest_ids": want})
    stray = [s["id"] for s in steps if s.get("repeat_of") and s["id"] not in listed]
    if stray:
        raise RepeatError(f"{', '.join(stray)}: `repeat_of` a group whose summarising step doesn't list it")
    return out


def rest_of(doc):
    """{rest step id: its group}, for every repeat group in the steps file (groups())."""
    return {x: g for g in groups(doc) for x in g["rest_ids"]}


def summary_lint(doc):
    """R304: a summarising line says what's left and what each gets: each rest item and the group's value named in
    its text (case aside). [(summary step id, message)]"""
    out = []
    by_id = {s["id"]: s for s in doc["steps"]}
    for g in groups(doc):
        text = (by_id[g["summary"]]["narration"].get("text") or "")
        low = text.lower()
        gone = [it for it in g["items"] if it.lower() not in low]
        if gone:
            out.append((g["summary"], f"the summarising line doesn't name {', '.join(repr(x) for x in gone)}: it says "
                        "what's left (R304)"))
        if g["value"] and g["value"].lower() not in low:
            out.append((g["summary"], f"the summarising line doesn't say what each gets ({g['value']!r}, R304)"))
    return out


# ------------------------------------------------------------------- candidate repeats not marked (script lint)
LITERAL = re.compile(r"""(?P<q>"[^"]*"|'[^']*')|(?<==)(?P<a>[^\]\s'"=>)]+)""")
MAX_RUN = 8                    # steps in one item's run, at most, that the lint looks for
MIN_RUNS = 3                   # R304: three or more items


def shape(step):
    """A step's action as (shape, literals, values): its type and target with every quoted string and attribute value
    taken out (the selector pattern); those literals in order, a typed text among them; and which of them are values,
    words the viewer sees chosen or typed (a quoted string: a label, an option's text; a typed text), as opposed to an
    attribute value (an element id, a role). Two steps that differ only in what they act on have the same shape and
    differ in one literal."""
    a = step.get("action") if isinstance(step.get("action"), dict) else {}
    tgt = a.get("target") if isinstance(a.get("target"), dict) else {}
    lits, vals = [], []

    def take(m):
        if m.group("q"):
            vals.append(len(lits))
        lits.append((m.group("q") or m.group("a")).strip("'\""))
        return "?"
    loc = LITERAL.sub(take, tgt.get("locator") or "")
    os_ = a.get("os") if isinstance(a.get("os"), dict) else {}
    if os_:
        vals.append(len(lits))
        lits.append(str(os_.get("item") or os_.get("button") or ""))
    kind = a.get("type")
    if kind == "type":
        vals.append(len(lits))
        lits.append(a.get("text") or "")
    frame = tgt.get("frame")
    return (kind, loc, frame, a.get("typing_mode"), bool(a.get("focused")), bool(a.get("select_all")),
            a.get("key"), bool(os_)), lits, vals


def _pairs(r1, r2):
    """The literal substitutions that turn run r1 into run r2 (each a list of shape()), or None where their shapes
    differ."""
    out = set()
    for (s1, l1, _), (s2, l2, _) in zip(r1, r2):
        if s1 != s2 or len(l1) != len(l2):
            return None
        out |= {(a, b) for a, b in zip(l1, l2) if a != b}
    return out


def _shared_value(runs):
    """A value (shape()'s values: a quoted label or option text, a typed text) the same in every run at the same
    place: what each item gets, the last such (a run's chosen value comes last: Athena's "Integer", after its
    dropdown's "Select a data type"). None when the runs share none (clicks through different controls, fields named
    one by one, each with nothing chosen)."""
    first, found = runs[0], None
    for j, (_, lits, vals) in enumerate(first):
        for v in vals:
            if all(r[j][1][v] == lits[v] for r in runs[1:]):
                found = lits[v]
    return found


def candidates(doc, min_runs=MIN_RUNS, max_run=MAX_RUN):
    """R304's lint: runs of steps that look like a repeat and aren't marked. min_runs (3) or more consecutive runs of
    k steps each, every step of a run with the same action shape as the same step of the next (shape(): action type,
    selector pattern) and the whole run differing from the next in one literal only, the item acted on (one
    substitution, wherever it appears), and the runs sharing a value (a quoted label or option, a typed text: the same
    chosen or typed value). Items that each get a different value (Redshift's five connection fields: each its own
    element and its own text typed) differ in two literals and aren't repeats; nor are clicks through different
    controls with nothing chosen. Line-only steps are passed over; a marked group's steps are left out. The smallest k
    that makes a chain wins. [{"steps": [ids], "runs": [[ids]], "items": [the item in each run], "value", "k"}]"""
    marked = set()
    for g in groups(doc):
        marked |= set(g["first"]) | set(g["rest_ids"]) | {g["summary"]}
    acts = [s for s in doc["steps"] if not line_only(s) and s["id"] not in marked]
    sh = [shape(s) for s in acts]
    out, i = [], 0
    while i < len(acts):
        found = None
        for k in range(1, max_run + 1):
            runs, subs = [sh[i:i + k]], []
            if len(runs[0]) < k:
                break
            while True:
                j = i + k * len(runs)
                nxt = sh[j:j + k]
                if len(nxt) < k:
                    break
                p = _pairs(runs[-1], nxt)
                if not p or len(p) != 1 or (subs and next(iter(p))[0] != subs[-1][1]):
                    break
                subs.append(next(iter(p)))
                runs.append(nxt)
            value = _shared_value(runs) if len(runs) >= min_runs else None
            if value is not None:
                found = (k, len(runs), [subs[0][0]] + [b for _, b in subs], value)
                break
        if found:
            k, n, items, value = found
            ids = [s["id"] for s in acts[i:i + k * n]]
            out.append({"steps": ids, "k": k, "items": items, "value": value,
                        "runs": [ids[r * k:(r + 1) * k] for r in range(n)]})
            i += k * n
        else:
            i += 1
    return out
