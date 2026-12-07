"""A file David reads to review or decide: every file or folder it names is a full absolute path, and every place in a
video is a time, not a step id.

    python -X utf8 tools/for_david_lint.py <file.md> [...]      # each finding, "ok" when none; exit 1 on a finding

Two rules David has had to repeat more than any other in this project's chats (docs/rule-checks-2026-12.md: "give the
full path or link", 14 messages, 2026-10-05 to 11-16; "I do not know what p2.10d means ... return the time I should
listen to", 2026-10-13, and again after it). They live in the machine-wide profile (david-profile.md: "give the full
absolute path to each item to open"; never a line id, R106 and the memory note "speak in timecodes"), and the
2026-12-02 morning report still pointed David at `E2\\DONE_E2.md`.

What counts as a file for David (is_for_david): REVIEW*.md, MORNING_REPORT*.md, MORNING_REVIEW*.md and *_FOR_DAVID*.md,
anywhere. A fresh reviewer's report is also named REVIEW_rN.md; it is linted too, since David opens those as well.

  relative path  a path in backticks or a Markdown link's target that has a folder separator and isn't absolute (no
                 drive letter, not /c/..., ~, %VAR%, $VAR, a URL). A command in backticks (it has a space and doesn't
                 start with a path) is left alone, and so is a path under a folder the same line names in full
                 (`...\\Review_qs2027_J2\\videos\\` then `J3\\videos\\` stays a finding: give it whole)
  step id        a step id (p2.10d, p1.01a) on a line with no time on it (0:53.3, 01:24, 00:03:55:23)

Run by the Claude Code hook ~/.claude/hooks/handoff_size.py on every Write or Edit of such a file (it pushes back at
once, as it does for a long handoff), and by hand on any file before it goes to David.
"""
import re
import sys
from pathlib import Path

FOR_DAVID = re.compile(r"^(REVIEW.*|MORNING_RE(PORT|VIEW).*|.*_FOR_DAVID.*)\.md$", re.I)
TICKS = re.compile(r"`([^`\n]+)`")
LINK = re.compile(r"\]\(([^)\s]+)\)")
ABS = re.compile(r"""^(?:[A-Za-z]:[\\/]|/[a-z]/|\\\\|~|%\w+%|\$\w+|\$\{|https?://|file:|mailto:|/)""")
PATHLIKE = re.compile(r"[\\/]")
FILEISH = re.compile(r"(?:\.[A-Za-z0-9]{1,5}|[\\/])$")      # ends in an extension or a separator
STEP = re.compile(r"(?<![\w.])p\d{1,2}\.\d{2}[a-z]{0,2}(?![\w.])")
TIME = re.compile(r"\b\d{1,2}:\d{2}(?:[:.]\d{1,2})*\b|\bf\d{3,6}\b|\bframe \d+")
CODE_FENCE = re.compile(r"^\s*```")


def is_for_david(p):
    return bool(FOR_DAVID.match(Path(p).name))


def _relative(tok):
    t = tok.strip().strip("\"'")
    if not t or " " in t and not PATHLIKE.match(t[:1] or "x"):
        return False                                     # a command or a phrase, not a path
    if ABS.match(t) or not PATHLIKE.search(t) or not FILEISH.search(t):
        return False
    if re.match(r"^[\w.-]+/[\w.-]+$", t) and not FILEISH.search(t.split("/")[-1]):
        return False
    return not re.match(r"^\w+\.\w+(/\w+)*$", t) or "." in t.split("/")[-1]


def findings(text):
    """[(line number, kind, what)] for a file's text."""
    out, fenced = [], False
    for i, line in enumerate(text.splitlines(), 1):
        if CODE_FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        for tok in TICKS.findall(line) + LINK.findall(line):
            if _relative(tok) and not any(ABS.match(a) for a in re.findall(r"`([^`]+)`", line)
                                          if a.strip().endswith(tok.strip().split("\\")[0].split("/")[0])):
                out.append((i, "relative path", f"`{tok}`: give the full absolute path David can open"))
        steps = STEP.findall(line)
        if steps and not TIME.search(line):
            out.append((i, "step id", f"{', '.join(dict.fromkeys(steps))} with no time on the line: say where it is "
                        "as a time on the video David opens (and what is on screen), not a step id"))
    return out


def finding(p):
    """The hook's message for a file, or None (not a file for David, missing, or clean)."""
    p = Path(p)
    if not is_for_david(p) or not p.is_file():
        return None
    got = findings(p.read_text(encoding="utf-8", errors="replace"))
    if not got:
        return None
    shown = "; ".join(f"line {n}: {what}" for n, _, what in got[:8]) + (f"; and {len(got) - 8} more" if len(got) > 8
                                                                        else "")
    return (f"FOR DAVID: {p} names things he can't open or find: {shown}. Fix them now (full absolute paths; times, "
            "not step ids), then carry on. Check: python -X utf8 D:/Videos/AIDrivenVideo/tools/for_david_lint.py "
            f"\"{p}\"")


def main(argv):
    bad = 0
    for a in argv:
        got = findings(Path(a).read_text(encoding="utf-8", errors="replace"))
        print(f"{a}: " + ("ok" if not got else f"{len(got)} finding(s)"))
        for n, kind, what in got:
            print(f"  {n}: {kind}: {what}")
        bad += bool(got)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    if not sys.argv[1:]:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
