"""R409 (David, 2026-11-03, Conditional Formatting: Background round 1, 05:16: "the rectangles that we use should be
better fitted to the text that we're putting on those rectangles"): a term panel's text measured as the browser lays it
out, so its width comes from its text and its height is computed, never hand-set.

The panel is TermChip's stacked layout (remotion/src/overlays/TermChip.tsx when it wraps; TermCard.tsx, R406, always):
the term in its chip (the text plus 2 x 20 px), the meaning under it, wrapped at the panel's inner width, w - INNER
(16 + 32 px of padding and two 2 px rules). Text is measured with PIL on the Windows fonts the overlays use (Segoe UI
Semibold for the term, Segoe UI for the meaning, Courier New Bold for a term that is data, R143; all at 56 px, kit's
SIZE.label and SIZE.body), one line every LINE px (kit's lh: 56 x 1.15). Chromium may shape a few px wider than PIL, so
a line counts as fitting only with SLACK px to spare (Fable's R108 review, M3).

    panel(term, meaning, w) -> {"lines", "content", "empty", "h"}   # ValueError: a panel R409 refuses
    fitted(term, meaning, max_inner) -> w                           # the narrowest w for the meaning wrapped at max_inner
"""
from functools import lru_cache

from PIL import ImageFont

FONTS = {"heading": "C:/Windows/Fonts/seguisb.ttf", "body": "C:/Windows/Fonts/segoeui.ttf",
         "data": "C:/Windows/Fonts/courbd.ttf"}
SIZE = 56                      # tokens.type.sizePx label and body
LINE = round(SIZE * 1.15)      # kit.lh: 64
CHIP_X = 2 * 20                # LAYOUT.chip.padPx[1] + 4, each side
CHIP_H = LINE + 2 * 4          # LAYOUT.chip.padPx[0], above and below
INNER = 16 + 32 + 2 * 2        # the panel's padding left and right, and its two rules
PAD_Y = 14 + 14 + 2 * 2        # its padding above and below, and its two rules
GAP = 10                       # the row gap between the chip and the meaning
SLACK = 12                     # a line fits with this many px to spare (Chromium's shaping against PIL's)
EMPTY_MAX = 30                 # R409: the most a panel may leave empty past its longest line (beyond its padding)


@lru_cache(maxsize=None)
def _font(kind):
    return ImageFont.truetype(FONTS[kind], SIZE)


def width(text, kind="body"):
    """The text's advance in px at 56 px."""
    return _font(kind).getlength(text)


def _greedy(text, inner):
    """Greedy by words, each line fitting inner - SLACK px (one word wider than that is a line alone): the browser's own
    wrap at that inner width."""
    lines = []
    for word in text.split():
        if lines and width(lines[-1] + " " + word) <= inner - SLACK:
            lines[-1] += " " + word
        else:
            lines.append(word)
    return lines


def wrap(text, inner):
    """The meaning's lines, balanced (R451, G31): as many lines as a greedy wrap at inner px gives, at the narrowest
    inner width that still gives that many, so no last line of a word or two sits under a full one (Chromium's
    text-wrap: balance, done here so the panel is sized to the lines: fitted() then makes the panel that narrow, and
    the browser's greedy wrap at that width draws these same lines; CSS balance alone narrows the lines but not the
    panel, R409, Fable's R108 review F1)."""
    lines = _greedy(text, inner)
    if len(lines) < 2:
        return lines
    lo = int(max(width(w_) for w_ in text.split()) + SLACK)     # the narrowest that holds every word
    hi = int(inner)
    if lo >= hi:
        return lines
    while lo < hi:                                              # the line count only grows as the width shrinks
        mid = (lo + hi) // 2
        if len(_greedy(text, mid)) <= len(lines):
            hi = mid
        else:
            lo = mid + 1
    return _greedy(text, hi)


def panel(term, meaning, w, data=False):
    """The panel at width w: its meaning's lines, its content width (the chip or the longest line), the px left empty
    past it inside the padding, and its height. ValueError when the term's chip is wider than the panel's inside (it
    would wrap inside its chip) or when more than EMPTY_MAX px are left empty (R409)."""
    inner = w - INNER
    chip = width(term, "data" if data else "heading") + CHIP_X
    if chip > inner - SLACK:
        raise ValueError(f"the term {term!r} needs {chip:.0f} px, more than the panel's {inner:.0f} inside "
                         f"(w {w}; at least {chip + INNER + SLACK:.0f})")
    lines = wrap(meaning, inner)
    wide = [x for x in lines if width(x) > inner - SLACK]       # a word alone wider than the inside (Fable's M1, 11-04)
    if wide:
        raise ValueError(f"the meaning's {wide[0]!r} needs {width(wide[0]):.0f} px, more than the panel's {inner:.0f} "
                         f"inside (w {w}): a wider panel, or a shorter word")
    content = max([chip] + [width(x) for x in lines])
    empty = inner - content
    if empty > EMPTY_MAX:
        raise ValueError(f"the panel at w {w} leaves {empty:.0f} px empty past its text (R409: at most {EMPTY_MAX}): "
                         f"w {fitted(term, meaning, inner, data)} fits it")
    return {"lines": lines, "content": round(content, 1), "empty": round(empty, 1),
            "h": PAD_Y + CHIP_H + GAP + LINE * len(lines)}


def fitted(term, meaning, max_inner, data=False):
    """The narrowest panel width for the meaning wrapped at max_inner px inside (its longest line or the chip, plus
    INNER and SLACK): panel() at this width keeps the same lines."""
    chip = width(term, "data" if data else "heading") + CHIP_X
    lines = wrap(meaning, max_inner)
    return int(-(-(max([chip] + [width(x) for x in lines]) + INNER + SLACK) // 1))
