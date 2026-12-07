"""W62 (R664, David 2026-12-04): "join" names the product's dataset join (Quick Sight's join of two datasets, Tableau's
join of two tables), so a line uses the word only for that feature. A field added to a visual "is added to" it, or the
line names the well it lands in; it never "joins" it: "Region joins the table" sounds like a join of two datasets
(21 at 1:54.1; 22 at 10:14.2 and 12:45.7).

A listing (job U4, never a stop): every "join", "joins", "joined" or "joining" in a spoken line (the line and each
variant) outside a step about joining datasets. A step is about joining datasets when:

- its line, any sentence of it or a variant, names the feature's own things (JOIN_CONTEXT: a dataset or data source,
  tables, a file, a join type, key or clause, the Join dialog, box or tab, the physical layer, a union, a relationship,
  a blend), or
- its exercise is about joins (JOIN_EXERCISE: an id holding "join", as qs27_3a_joins and tj2_04d_join).

A line that uses the word for the feature anyway (or for something the rule allows) waives it with its reason in the
step's `"lint": {"W62": "..."}` (R453's field, read by script.split_waived).

    lint(steps, exercise)   [(step id, "W62", message)] in step order
"""
import re

JOIN_WORD = re.compile(r"\bjoin(?:s|ed|ing)?\b", re.I)
JOIN_CONTEXT = re.compile(
    r"\b(?:datasets?|data ?sources?|tables|files?|(?:left|right|inner|outer|full) joins?|"
    r"join (?:types?|keys?|clauses?|dialog|box|tab|configuration)|join \d+|physical layer|unions?|unioned|"
    r"relationships?|blend(?:s|ed|ing)?)\b", re.I)
JOIN_EXERCISE = re.compile(r"join", re.I)


def _texts(step):
    n = step.get("narration") or {}
    return [(f"[{c}] " if c else "", t) for c, t in [(None, n.get("text"))] + list((n.get("variants") or {}).items())
            if t]


def _sentence(text, at):
    """The sentence of `text` holding character `at`."""
    starts = [0] + [m.end() for m in re.finditer(r"(?<=[.!?])\s+", text)]
    s = max(i for i in starts if i <= at)
    nxt = [i for i in starts if i > at]
    return text[s:(nxt[0] if nxt else len(text))].strip()


def about_joins(step, exercise=None):
    """True when the step is about joining datasets (the module's two tests)."""
    if exercise and JOIN_EXERCISE.search(exercise):
        return True
    return any(JOIN_CONTEXT.search(t) for _, t in _texts(step))


def lint(steps, exercise=None):
    """[(step id, "W62", message)]: each join word in a line outside a step about joining datasets."""
    out = []
    for s in steps:
        if about_joins(s, exercise):
            continue
        for pre, text in _texts(s):
            for m in JOIN_WORD.finditer(text):
                out.append((s["id"], "W62", pre + f"{m.group(0)!r} in \"{_sentence(text, m.start())}\": 'join' names "
                            "the dataset join (W62, R664); a field added to a visual \"is added to\" it (\"..., and "
                            "it's added to the pivot table\"), or say the well it lands in; a step that means the "
                            "feature says so in its `lint` (W62)"))
    return out
