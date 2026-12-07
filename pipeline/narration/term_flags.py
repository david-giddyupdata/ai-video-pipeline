"""Two flaggers for the script stage's fresh reviewer (RULEBOOK_OPTIONS_20261205 option 3, "only as flags, never as
passes"; job Q1). Each marks a line for the reviewer to look at. A flag never says a line is wrong, and no flag never
says a line is fine: the rules (W10, W12, W13, W38, W67, W68) stay judged on every line.

(a) unexplained(): a symbol, code name or abbreviation not explained at or before its first appearance in the video
    (the `${visualDimensions}` case: David's notes 62, 87 and 92 on 21, LAC-A, 2026-12-04 and 05: "that dollar sign does
    not appear within the code that we've written ... Don't they just appear in parameters?"). What it looks for, in
    the order heard (the intro, each step's line with its variants and the cards drawn over it, the outro; a card goes
    with the line its manifest names; text a step types or pastes isn't read, see _terms):
    - a code name: camelCase (sumOver, visualDimensions) or a name in capitals with an underscore (PRE_FILTER), or a
      function called in code a card shows (`sum(`, `ifelse(`);
    - a symbol: a dollar sign, braces, square brackets, as said ("a dollar sign") or shown on a card (`$`, `{`, `[`);
    - an abbreviation in capitals (LAC-A, KPI, AWS), less the everyday ones (EVERYDAY), a heading's run of capital
      words, and a word the user guide mostly writes in lower case (_abbreviations).
    "Explained" (at its first appearance's line and cards, or anything before):
    - a code name is named with its kind ("the sumOver function", "a built-in parameter called visualDimensions",
      "The level we need is named PRE_FILTER", "I'll name it PopTotal"), or a sentence starts with it and a defining
      verb ("GeoLevelParam is the parameter ..."), or the next sentence starts "That function ..." ("It starts with
      ifelse. That function checks ...");
    - a symbol is said or shown in a sentence that names the kind of thing it marks (KIND: "it's typed with a dollar
      sign and braces" beside "like any parameter"; "the Customer ID field goes in square brackets"), or in one with a
      pronoun right after a sentence that does ("GeoLevelParam is the parameter behind the control. In the formula, it
      has a dollar sign and braces."); braces are also explained when every name they hold in that code is named with
      its kind ("the Sales field");
    - an abbreviation is expanded in a sentence that says it (the words' first letters spell it: "level-aware
      calculation, aggregate, or LAC-A"), or set beside its words (", or LAC-W", "(RLS)"), or a sentence says what it
      stands for ("... for short", "stands for").
    Old 21 (r8, before note 87): "A dollar sign and visualDimensions in braces stand for whatever the visual is grouped
    by." names neither as a parameter, so the dollar sign and visualDimensions are each flagged at p5.22, with card
    LAC07's `[${visualDimensions}]` named beside them. Not looked for: a plain-English term the course hasn't defined;
    that, and whether an explanation found is enough or right, is the reviewer's.

(b) unguided(): a phrase the narration uses once that AWS's Quick Sight user guide never uses (the "on a plain field"
    case: David's note 89 on 22, LAC-W: "That is confusing."). A phrase that sounds like a product term but isn't one
    is W38's risk ("the product's own terms"), so the flagger looks only at a product noun (NOUNS: field, filter,
    visual, level, ...) with one or two modifiers before it in one clause ("plain field", "aggregated value"), where
    the modifiers are words the guide uses (a data word such as "population" isn't a term), not a verb, a
    superlative, a quantity or a generic word (GENERIC: new, same, whole, first, large, ...), not a name (a capital
    letter) or a possessive; the phrase (singular or plural) is nowhere in the guide and the video's lines say it
    once. A card that shows the phrase too is named with it. Measured 2026-12-05: old 22 (r11) 1 flag, "plain field";
    old 21 (r8) 2; the 31 qs27 videos 0 to 5 each.

    unexplained(doc, av=None, cards=(), guide=GUIDE)   [flag dicts] in the order heard
    unguided(doc, av=None, cards=(), guide=GUIDE)   [flag dicts]; one "not run" flag when the guide is missing
    cards_for(ex_dir)                     [(card id, line id, at_word, text)] from the exercise's overlays_review.json
    flags_for(steps_path, doc=None, av=None, guide=GUIDE)   both, for tools/rules_checklist.py's script checklist

A flag dict: {"flagger": "a" | "b", "id": the line (step id, "intro", "outro"), "where": "line" | "line [<case>]" |
"card <id>", "term": what was flagged, "kind", "why", "sentence"; (a) adds "also": the moment's other places that show
it}.
"""
import collections
import functools
import json
import re
from pathlib import Path

GUIDE = Path(r"<DOCUMENTS_DIR>/Learning-David-Pc/Quick Suite/docs/"
             r"Amazon Quick Documentation/2026-11-18/amazon-quicksuite-user.txt")

# ------------------------------------------------------------------------------------------------- the order heard
TEXT_KEYS = {"kicker", "title", "term", "meaning", "label", "main", "detail", "text", "items", "lines", "caption"}
SENTENCE = re.compile(r"(?<=[.!?])[\"')\]]*\s+(?=[A-Z0-9\"'(${\[])")


def _card_strings(props):
    out = []
    for k, v in (props or {}).items():
        if k not in TEXT_KEYS:
            continue
        for s in (v if isinstance(v, list) else [v]):
            if isinstance(s, str) and s.strip():
                out.append(s.strip())
    return out


def cards_for(ex_dir):
    """[(card id, line id, at_word, text)]: each card in the exercise's overlay manifest with the text it shows, its
    strings joined by "; " (a term and its meaning read as one sentence). [] without a manifest."""
    p = Path(ex_dir) / "overlays_review.json"
    if not p.exists():
        return []
    out = []
    for o in json.loads(p.read_text(encoding="utf-8")).get("overlays") or []:
        text = "; ".join(_card_strings(o.get("props")))
        if text:
            out.append((o.get("id", "?"), o.get("line"), o.get("at_word"), text))
    return out


def moments(doc, av=None, cards=()):
    """[{"id", "texts": [(where, text)]}] in the order heard: the intro, each step (its line, its variants, the cards
    its line id carries), the outro. A card whose line isn't found comes last. Text a step types or pastes isn't
    read (see _terms)."""
    frame = {s["id"]: s for s in (av or {}).get("steps", []) if (s.get("narration") or {}).get("text")}
    by_line, out = {}, []

    def add(sid, step):
        n = step.get("narration") or {}
        texts = [("line", n["text"])] if n.get("text") else []
        texts += [(f"line [{c}]", t) for c, t in (n.get("variants") or {}).items() if t]
        out.append({"id": sid, "texts": texts})
        if n.get("line_id"):
            by_line[n["line_id"]] = out[-1]

    if "intro" in frame:
        add("intro", frame["intro"])
    for s in doc.get("steps", []):
        add(s["id"], s)
    for sid, s in frame.items():
        if sid != "intro":
            add(sid, s)
    for cid, line, _, text in cards:
        m = by_line.get(line)
        if m is None:
            out.append({"id": f"card {cid}", "texts": [(f"card {cid}", text)]})
        else:
            m["texts"].append((f"card {cid}", text))
    return [m for m in out if m["texts"]]


def sentences(text):
    return [s.strip() for s in SENTENCE.split(text) if s.strip()]


# -------------------------------------------------------------------------------------------- (a) unexplained
KIND = (r"(?:functions?|parameters?|fields?|arguments?|keywords?|levels?|calculations?|settings?|options?|operators?|"
        r"variables?|partitions?|dimensions?|measures?|lists?|formulas?|controls?|datasets?|analys[ie]s|sheets?|"
        r"visuals?|tables?|files?|columns?)")
DEF_VERB = (r"(?:is|are|was|means?|stands? for|adds?|returns?|computes?|counts?|takes?|holds?|represents?|gives?|"
            r"works?|runs?|finds?|calculates?|checks?|compares?|averages?|sums?|lists?|names?|keeps?|picks?)")
NAMING = r"(?:name|names|named|call|calls|called|rename|renamed)"
CODE_NAME = re.compile(r"(?<![\w$-])(?:[a-z]+(?:[A-Z][a-z0-9]*)+|[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+)(?![\w-])")
CALL = re.compile(r"(?<![\w$])([a-z][A-Za-z0-9_]*)\s*\(")
BRACED = re.compile(r"(?<!\$)\{([^{}$]+)\}")
SYMBOLS = (("dollar sign", re.compile(r"\bdollar signs?\b", re.I), "$"),            # (name, said, shown)
           ("braces", re.compile(r"\b(?:curly )?braces\b|\bcurly brackets\b", re.I), "{"),
           ("square brackets", re.compile(r"\b(?:square )?brackets\b", re.I), "["))
MARKS = {"$": r"parameters?",                     # what each symbol marks in a formula: the word that explains it
         "{": r"(?:fields?|parameters?|names?)",
         "[": r"(?:fields?|dimensions?|partitions?|levels?|lists?|group-by)"}
WEB = re.compile(r"\.(?:com|org|net|io|aws)\b", re.I)          # GiddyUpData.com: an address, not a code name
ABBR = re.compile(r"(?<![\w$])([A-Z]{2,}[0-9]*(?:-[A-Z0-9]+)?)(?![\w])")
EVERYDAY = {"ID", "IDS", "OK", "US", "UK", "TV", "AM", "PM", "PC", "USA"}
PRONOUN = re.compile(r"\b(?:it|its|it's|they|them|their|this|these)\b", re.I)
SHORT_FOR = re.compile(r"\b(?:for short|short for|stands? for|abbreviat\w*|shown as|code for)\b", re.I)
SMALL = {"of", "and", "the", "for", "in", "a", "an", "to", "on", "or"}


def _named(x, sents):
    """True when one of `sents` names x with its kind, or defines it (see the module's doc)."""
    q = re.escape(x)
    pats = [rf"(?<![\w$]){q}\}}?\s+{KIND}\b",
            rf"\b{KIND}\s+(?:(?:{NAMING}|such as|like)\s+)?\$?\{{?{q}(?![\w])",
            rf"\b{KIND}\b[^.!?]{{0,40}}\b{NAMING}\s+{q}(?![\w])",
            rf"\b{NAMING}\s+(?:it|them|this)\s+{q}(?![\w])",
            rf"(?<![\w$]){q}\}}?,\s+(?:a|an|the)\s+(?:[\w'-]+\s+){{0,4}}{KIND}\b"]
    for i, s in enumerate(sents):
        if any(re.search(p, s) for p in pats):
            return True
        if re.match(rf"^\W*(?:the\s+)?\$?\{{?{q}\}}?\W*\s+(?:-\s+)?{DEF_VERB}\b", s, re.I):
            return True
        if re.search(rf"(?<![\w$]){q}\W*$", s) and i + 1 < len(sents) and re.match(
                rf"^(?:that|this|the|it's a|its)\s+{KIND}\b", sents[i + 1], re.I):
            return True
    return False


def _symbol_said(sents, spoken, char):
    """True when a sentence that says or shows the symbol names what it marks (MARKS), or has a pronoun right after a
    sentence that does."""
    marks = MARKS[char]
    for i, s in enumerate(sents):
        if not (spoken.search(s) or char in s):
            continue
        if re.search(rf"\b{marks}\b", s, re.I):
            return True
        if i and PRONOUN.search(s) and re.search(rf"\b{marks}\b", sents[i - 1], re.I):
            return True
    return False


def _expands(abbr, sents):
    letters = re.sub(r"[^A-Z0-9]", "", abbr).lower()
    for s in sents:
        if not re.search(rf"(?<![\w$]){re.escape(abbr)}(?![\w])", s):
            continue
        if SHORT_FOR.search(s) or re.match(rf"^\W*(?:the\s+)?{re.escape(abbr)}\s+{DEF_VERB}\b", s):
            return True
        if re.search(rf"\w[\w\s-]*(?:,\s*or|\()\s*{re.escape(abbr)}(?![\w])", s):   # "... window calculation, or LAC-W"
            return True
        rest = re.sub(rf"(?<![\w$]){re.escape(abbr)}(?![\w])", " ", s).lower()     # its own letters don't count
        ws = [w for w in re.split(r"[^A-Za-z0-9]+", rest) if w]
        allowed = max(1, len(letters) // 2)       # "Super-fast Parallel In-memory ...": SPICE skips two words
        for i in range(len(ws)):
            if ws[i][0] != letters[0]:
                continue
            k, skips = 0, 0
            for w in ws[i:i + 2 * len(letters) + 2]:
                if w[0] == letters[k]:
                    k += 1
                elif w not in SMALL:
                    skips += 1
                if k == len(letters) or skips > allowed:
                    break
            if k == len(letters) and skips <= allowed:
                return True
    return False


def _abbreviations(text, cased=None):
    """The abbreviations in a text: capitals (LAC-A, KPI, AWS), less EVERYDAY ones, a heading's run of capital words
    ("CHANGE VISUAL TYPE", "+ ADD DATA", "GROUP BY": interface text, not abbreviations), and, with the user guide's
    case-kept word counts, a word the guide writes mostly in lower case (the VALUE and SIZE wells, a switch that's ON):
    the guide writes SPICE, AWS and CSV in capitals, so those stay."""
    out = []
    for m in ABBR.finditer(text):
        w = m.group(1)
        if w in EVERYDAY:
            continue
        before, after = text[:m.start()].rstrip(" +"), text[m.end():]
        if re.search(r"(?<![\w$])[A-Z]{2,}[0-9]*$", before) or re.match(r"[ ]+[A-Z]{2,}(?![a-z])", after):
            continue
        if cased is not None and "-" not in w and cased[w] < cased[w.lower()] + cased[w.capitalize()]:
            continue
        out.append(w)
    return out


def _terms(where, text, cased=None):
    """[(term, kind)] in one line or card, as it shows: code names, functions called (on a card), symbols,
    abbreviations. Text a step types or pastes isn't read: (a) is about what a line says and a card shows (a SQL
    query's or a JSON spec's every name would be listed), and code typed isn't an explanation either."""
    if where == "typed":
        return []
    code = where.startswith("card")
    out = [(m.group(0), "code name") for m in CODE_NAME.finditer(text) if not WEB.match(text, m.end())]
    if code:
        out += [(m.group(1), "function") for m in CALL.finditer(text)]
    for name, spoken, char in SYMBOLS:
        if spoken.search(text) or (code and char in text):
            out.append((name, "symbol"))
    out += [(w, "abbreviation") for w in _abbreviations(text, cased)]
    return list(dict.fromkeys(out))


def _evidence(m):
    return [s for w, t in m["texts"] if w != "typed" for s in sentences(t)]


def _shows(term, kind, text):
    if kind == "symbol":
        name, spoken, char = next(x for x in SYMBOLS if x[0] == term)
        return bool(spoken.search(text)) or char in text
    return term in text


def unexplained(doc, av=None, cards=(), guide=GUIDE):
    """Flagger (a): [flag dicts] for each symbol, code name or abbreviation at its first appearance with no
    explanation at or before it (the module's doc). The user guide (guide=None: not read) tells a word shown in
    capitals from an abbreviation; without it every capitals word outside a heading's run is looked at."""
    try:
        cased = guide_index(str(guide))[2] if guide else None
    except OSError:
        cased = None
    seen, said, out = set(), [], []
    for m in moments(doc, av, cards):
        said = said + _evidence(m)
        for where, text in m["texts"]:
            for term, kind in _terms(where, text, cased):
                key = (term.lower() if kind == "symbol" else term, kind == "function" and "code name" or kind)
                if key in seen:
                    continue
                seen.add(key)
                if kind in ("code name", "function"):
                    ok, why = _named(term, said), ("not named with its kind (\"the X function\", \"a parameter "
                                                   "called X\") or defined (\"X is ...\") at or before it")
                elif kind == "symbol":
                    name, spoken, char = next(x for x in SYMBOLS if x[0] == term)
                    braced = [b.strip() for _, t in m["texts"] for b in BRACED.findall(t)] if char == "{" else []
                    ok = _symbol_said(said, spoken, char) or (bool(braced) and all(_named(b, said) for b in braced))
                    why = ("said or shown with no word for what it marks (a parameter, a field, a level) in its "
                           "sentence, at or before it")
                else:
                    ok, why = _expands(term, said), "not expanded (W68) or said what it stands for, at or before it"
                if ok:
                    continue
                sent = next((s for s in sentences(text) if _shows(term, kind, s)), text)
                also = [w for w, t in m["texts"] if w != where and w != "typed" and _shows(term, kind, t)]
                out.append({"flagger": "a", "id": m["id"], "where": where, "term": term, "kind": kind, "why": why,
                            "sentence": sent, "also": also})
    return out


# --------------------------------------------------------------------------------------------- (b) unguided
TOKEN = re.compile(r"[a-z0-9_]+(?:['-][a-z0-9_]+)*")
WORDS = re.compile(r"[A-Za-z0-9_]+(?:['’-][A-Za-z0-9_]+)*")
CLAUSE = re.compile(r"[,;:()\"“”]|(?<=[.!?])\s")
# the product's nouns a pseudo-term is built on ("data", "join" and the adverb "well" left out: "data" mostly modifies
# the next word, "a common data problem"; "joins" is mostly a verb, which W62's join_lint lists anyway; "well" is
# mostly the adverb, the plural "wells" stays)
NOUNS = set("""field fields filter filters visual visuals measure measures dimension dimensions parameter parameters
calculation calculations dataset datasets aggregate aggregates aggregation aggregations partition partitions level levels
table tables column columns row rows value values formula formulas function functions wells sheet sheets analysis
analyses dashboard dashboards control controls chart charts axis legend source sources total totals argument
arguments expression expressions query queries key keys type types setting settings option options""".split())
GENERIC = set("""new same other whole first second third fourth fifth last next previous empty selected single extra own
different separate each every this that its our the a an another current right left top bottom middle original final
entire only both more most all any some no one two three four five six seven eight nine ten eleven twelve twenty
hundred thousand million dozen several many few these those their your my his her which what whose whatever whichever
such large small big high low exact full real actual usual earlier later old individual once equals""".split())
STOP = set("""a an the of to in on at by for with from into onto and or but so if then than as is are was were be been
being it its it's this that we i you they them him her us me not no do does did have has had can will would should may
must just also now about under over across along per via within without inside outside below above beside near after
before between through during""".split())
MORE_VERBS = set("""draw draws drew fetch fetches fetched give gives build builds take takes bring brings""".split())


@functools.lru_cache(maxsize=2)
def guide_index(path=str(GUIDE)):
    """(the guide's words in lower case as one string, " a b c ", lines kept apart by "|"; their counts; the counts
    of its words as written, case kept: "SPICE" and "spice" apart). About a second for the 4.8 MB guide."""
    toks, cased = [], collections.Counter()
    for ln in open(path, encoding="utf-8").read().split("\n"):
        toks += TOKEN.findall(ln.lower().replace("\u2019", "'")) + ["|"]
        cased.update(re.findall(r"[A-Za-z0-9]+", ln))
    return " " + " ".join(toks) + " ", collections.Counter(toks), cased


def _verbs():
    from pipeline.narration.script import FRAG_VERB_FORMS           # the script lint's verbs (W27), and a few more
    return FRAG_VERB_FORMS | MORE_VERBS


def _plain_modifier(x, vocab, verbs):
    """A modifier that can make a pseudo-term: a word the guide uses, not a stop word, a verb, a generic or counting
    word, a superlative or a comparative ("newer", "larger": a word the guide has without its "-er")."""
    if x in GENERIC or x in STOP or x in verbs or not x.replace("-", "").isalpha() or vocab[x] == 0:
        return False
    if x.endswith("est") or (x.endswith("er") and (vocab[x[:-2]] or vocab[x[:-1]])):
        return False
    return True


def phrases(text, vocab):
    """[(phrase, the clause it is in)]: a product noun with one or two modifiers before it (the module's doc)."""
    verbs, out = _verbs(), []
    for clause in CLAUSE.split(text):
        ms = list(WORDS.finditer(clause))
        low = [m.group(0).lower().replace("’", "'") for m in ms]
        for i, w in enumerate(low):
            if w not in NOUNS or (i and ms[i].group(0)[:1].isupper()):     # "the Sales Field": a name, not a noun
                continue
            for n in (1, 2):
                if i - n < 0:
                    continue
                mods, raw = low[i - n:i], ms[i - n:i]
                if not all(_plain_modifier(x, vocab, verbs) for x in mods):
                    continue
                after = clause[raw[-1].end():raw[-1].end() + 1]
                if any(r.group(0)[:1].isupper() or CODE_NAME.fullmatch(r.group(0)) for r in raw) or (
                        after and after in "'’"):          # a name, a code name (a's), a possessive
                    continue
                out.append((" ".join(mods + [w]), clause.strip()))
    return out


def _plural(p):
    head, _, noun = p.rpartition(" ")
    other = noun[:-1] if noun.endswith("s") else noun + "s"
    return f"{head} {other}"


def unguided(doc, av=None, cards=(), guide=GUIDE):
    """Flagger (b): [flag dicts] for each phrase the narration says once that the user guide never uses (the
    module's doc). A missing guide gives one "not run" flag."""
    try:
        norm, vocab, _ = guide_index(str(guide))
    except OSError as e:
        return [{"flagger": "b", "id": "-", "where": "-", "term": "-", "kind": "not run", "why": f"the user guide "
                 f"wasn't read ({type(e).__name__}: {e}): this flagger didn't run", "sentence": ""}]
    ms = moments(doc, av)
    lines = [(m["id"], t) for m in ms for w, t in m["texts"] if w.startswith("line")]
    said = collections.Counter()
    for _, t in lines:
        w = TOKEN.findall(t.lower().replace("’", "'"))
        for n in (2, 3):
            for i in range(len(w) - n + 1):
                said[" ".join(w[i:i + n])] += 1
    out, done = [], set()
    for sid, t in lines:
        for p, clause in phrases(t, vocab):
            if (sid, p) in done or said[p] != 1 or f" {p} " in norm or f" {_plural(p)} " in norm:
                continue
            if any(q != p and f" {q} " in f" {p} " for q, _ in phrases(t, vocab)
                   if said[q] == 1 and f" {q} " not in norm and f" {_plural(q)} " not in norm):
                continue                              # the shorter phrase inside it is flagged instead
            done.add((sid, p))
            on = [cid for cid, _, _, text in cards if p in text.lower()]
            out.append({"flagger": "b", "id": sid, "where": "line", "term": p, "kind": "phrase", "sentence": clause,
                        "why": "said once in the video and nowhere in the Quick Sight user guide"
                               + (f"; also on card {', '.join(on)}" if on else "")})
    return out


# ------------------------------------------------------------------------------------------------- the checklist
def flags_for(steps_path, doc=None, av=None, guide=GUIDE):
    """(a)'s and (b)'s flags for a steps file: its exercise folder's cards (overlays_review.json beside it)."""
    steps_path = Path(steps_path)
    doc = doc or json.loads(steps_path.read_text(encoding="utf-8"))
    cards = cards_for(steps_path.parent)
    return unexplained(doc, av, cards, guide) + unguided(doc, av, cards, guide)
