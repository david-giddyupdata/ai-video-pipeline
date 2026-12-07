"""R639 and R640: a click on a saved item's row in a list (an analysis in the Analyses list, a dataset in the
datasets list) says the item's on-screen name, with its hyphens spoken "dash", and waits for the whole name.

David repeated R639 across Quick Sight 2027 Journey 1 ("I've actually already mentioned this on some previous videos",
2026-12-01, 05 at frame 1600) and job E4's scan found it broken in 20 of the 26 Journey 2 and 3 videos
(research/qs2027/E4/SCAN.md). Its "Enforced by" was "not yet a lint"; this module is that lint, run where it stops
the mistake (docs/rule-checks-2026-12.md):

  R639  the step's line (its display text) holds the saved item's name as its row shows it (case, spaces, hyphens and
        underscores aside), and a hyphen in the name is spoken "dash" (R338) in what the voice gets.
        Stops the narration build for a line about to be voiced (pipeline.narration.build: before anything is paid
        for); listed by the script lint (pipeline.narration.script) and stopped on by the round's precheck
        (pipeline.edit.round_lints.r639_r640) for a line already voiced.
  R640  the click on the row lands after the whole name and a beat: the plan's click at or after the name's last
        word's end plus plan.R640_BEAT_S (two frames' slack, as the planner's own warning). The round's precheck
        stops on it, before any render.

What a saved item's row is: a click whose locator names the item in one of Quick Sight's lists of saved things
(ROWS: the Analyses list's tiles and cards, the datasets list's rows, the theme list, the data source list's
connections, the dataset picker's radio rows). A step's `lint` waives either rule with a reason:
`"lint": {"R639": "..."}` or `{"R640": "..."}` (R453's field). On a video David passed, the precheck lists them.
"""
import re

# (locator fragment, how the item's name is given in the locator): the lists of saved things a viewer opens again
ROWS = (
    ("start_tile_analysis", "title"),                     # the Analyses list (start page, Recents)
    ("assets-card", "has-text"),                          # the assets page's cards
    ("enhanced_table_view_row_name_dataset", "context"),  # the datasets list's rows
    ("theme-pane-theme-item", "context"),                 # the themes pane's saved themes
    ("list-item-connection", "has-text"),                 # a data source in the connections list
    ("parameter-list-item", "has-text"),                  # a saved parameter in the parameters list
)
_ATTR = {
    "title": re.compile(r"""\[title=["']([^"']+)["']\]"""),
    "context": re.compile(r"""\[data-automation-context=["']([^"']+)["']\]"""),
    "has-text": re.compile(r""":has-text\(["']([^"']+)["']\)"""),
}
_SELECT = re.compile(r"""\[aria-label=["']Select ([^"']+)["']\]""")   # the dataset picker's radio row ("Select X")
HYPHEN = re.compile(r"\w-\w")
DASH = re.compile(r"\bdash\b", re.I)
SKIP_ACTIONS = ("drag",)


def norm(s):
    """Case, spaces, hyphens, underscores and dots aside: "C-Calcs" matches "c calcs" and "C_Calcs"."""
    return re.sub(r"[\s_\-.]+", " ", (s or "").lower()).strip()


def saved_name(step):
    """The saved item's name a step clicks in a list of saved things, as its row shows it, or None."""
    a = step.get("action") or {}
    if a.get("type") not in ("click", "dblclick", "double_click"):
        return None
    loc = (a.get("target") or {}).get("locator") or ""
    for frag, how in ROWS:
        if frag in loc:
            m = _ATTR[how].search(loc)
            return m.group(1).strip() if m else None
    m = _SELECT.search(loc)
    return m.group(1).strip() if m else None


def name_span(text, name):
    """(start, end) of the name in the display text (norm()'s equivalence), or None."""
    want = norm(name).split()
    if not want:
        return None
    toks = [(m.start(), m.end(), norm(m.group(0))) for m in re.finditer(r"[^\s,.;:!?()\"]+", text or "")]
    flat = []                                             # each token split as norm() splits it, kept with its span
    for a, b, t in toks:
        for part in t.split():
            flat.append((a, b, part))
    for i in range(len(flat) - len(want) + 1):
        if [p for _, _, p in flat[i:i + len(want)]] == want:
            return flat[i][0], flat[i + len(want) - 1][1]
    return None


def spoken_of(text, sp, pieces, d0, d1):
    """The spoken form of text[d0:d1] from respell's pieces (a whole-line `spoken` override: the whole of it)."""
    out = []
    for a, b, s0, s1, resp in pieces:
        if b <= d0 or a >= d1:
            continue
        out.append(sp[s0:s1] if resp else sp[s0 + max(d0, a) - a: s0 + min(d1, b) - a])
    return "".join(out)


def r639_line(step, text, sp=None, pieces=None):
    """R639's findings for one step's line: [message]. text: its display text (variables filled in); sp, pieces: what
    the voice gets (respell's), or None to skip the "dash" half."""
    name = saved_name(step)
    if not name or not text:
        return []
    span = name_span(text, name)
    if span is None:
        return [f"clicks {name!r} in a list of saved items, but its line doesn't say that name: \"{text[:90]}\" "
                f"(R639: a line that opens something saved earlier says its on-screen name, \"I'll click {name}\", not "
                "\"our analysis\" or \"the starter\")"]
    if sp is None or not HYPHEN.search(name):
        return []
    said = spoken_of(text, sp, pieces or [], *span)
    if said and not DASH.search(said):
        return [f"says {name!r} but the voice gets {said!r}: a hyphen in the name is spoken \"dash\" (R639, R338; "
                f"\"C dash Calcs\"): give it a pronunciation entry"]
    return []


def lint(doc, terms=None):
    """The script lint's R639 findings over a steps doc: [(step id, "R639", message)]. terms: the pronunciation terms
    (the "dash" half needs them; None skips it)."""
    from pipeline.narration.respell import respell
    v = doc.get("variables", {})
    sub = lambda s: re.sub(r"\{(\w+)\}", lambda m: str(v.get(m.group(1), m.group(0))), s or "")
    out = []
    for s in doc.get("steps", []):
        n = s.get("narration") or {}
        text = sub(n.get("text"))
        if not text or not saved_name(s):
            continue
        sp, pieces = (None, None)
        if terms is not None:
            sp, pieces, _ = respell(text, terms, n.get("spoken"))
        out += [(s["id"], "R639", m) for m in r639_line(s, text, sp, pieces)]
    return out


def name_end(words, text, name):
    """The edit time the name's last word ends, from a plan line's words ({word, start, end, char: [a, b]}), or None."""
    span = name_span(text, name)
    if span is None:
        return None
    ends = [w["end"] for w in words if w.get("char") and w["char"][0] < span[1] and w["char"][1] > span[0]]
    return max(ends) if ends else None
