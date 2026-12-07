"""R532 (VIDEO_RULES F1, G36) and R533 (G37): the frame's space and the marks' contrast, measured on rendered frames.

R532, "use the space": the frame's space goes to what the viewer must read now; no card keeps an empty band that
something on it could use. R533: the marks a picture is about stand out from what is right behind them, by at least
3:1 (WCAG 1.4.11, non-text contrast).

    python -X utf8 -m pipeline.edit.space card <frame.png> --box=x0,y0,x1,y1 [--bg=#RRGGBB] [--inset=N] [--json]
    python -X utf8 -m pipeline.edit.space fit --pic=x0,y0,x1,y1 --free=x0,y0,x1,y1
    python -X utf8 -m pipeline.edit.space contrast "#RRGGBB" "#RRGGBB"
    python -X utf8 -m pipeline.edit.space marks <frame.png> --mark=#RRGGBB [--tol=24] [--box=x0,y0,x1,y1] [--json]

card      G36: a card's largest empty band, rows or columns inside its inner box (the box less `inset`) that hold
          nothing: no edge in them (an edge is a step over EDGE_TOL between neighbouring pixels, so a gradient or a
          soft shadow on the card counts as empty) and their median within BG_TOL of the card's colour (the commonest
          colour of the inner box's rim when --bg isn't given). Each band is a share of the inner height (rows) or
          width (columns); the worst over BAND_MAX fails. Also the content's bounding box (rows and columns with
          edges) and the fill (its area over the inner box's area).
fit       F1: a picture's scale against the largest that fits its free area, keeping its proportions (1.0: as large as
          it can be). Under FIT_LIST is listed.
contrast  the WCAG contrast ratio of two colours.
marks     G37: the pixels within --tol of the mark's colour (inside --box), against the colour right around them (a
          ring RING px wide outside the mark's pixels): the ratio of the mark's median to the ring's median fails
          under MARK_MIN; the ratio against the ring's pixels nearest the mark in luminance (its closest tenth) under
          MARK_MIN is listed.

Starting values (to tune on the six round 2s and module 04, R532's measures): BAND_MAX 0.25 (DAVID_NOTES rule 1:
02-D's empty top failed and 03-C's K1 passed on the 2026-11-07 art), MARK_MIN 3.0 (R533), FIT_LIST 0.8.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

BAND_MAX = 0.25     # G36: an empty band over this share of the card's inner height or width fails
EDGE_TOL = 18       # a step between neighbouring pixels (largest channel) over this is an edge
EDGE_FRAC = 0.002   # a row or column with at most this share of edge pixels holds nothing
BG_TOL = 40         # an empty row's median within this of the card's colour (largest channel)
INSET_FRAC = 0.03   # the inner box: the card less this share of its shorter side, when no inset is given
MARK_MIN = 3.0      # G37 (R533): WCAG 1.4.11's non-text contrast
FIT_LIST = 0.8      # F1: a picture under this share of the largest that fits is listed
RING = 3            # px around a mark's pixels read as what is right behind it


def load(img):
    """An RGB uint8 array from a path, a PIL image or an array (alpha dropped)."""
    if isinstance(img, (str, Path)):
        img = Image.open(img)
    if isinstance(img, Image.Image):
        img = np.asarray(img.convert("RGB"))
    a = np.asarray(img)
    if a.ndim == 3 and a.shape[2] == 4:
        a = a[:, :, :3]
    return a.astype(np.uint8)


def parse_box(s):
    return tuple(int(round(float(v))) for v in str(s).split(","))


def parse_rgb(s):
    s = s.strip().lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))


def hexrgb(c):
    return "#%02X%02X%02X" % tuple(int(v) for v in c)


def _lum(c):
    """WCAG relative luminance of an sRGB colour (0..255 each)."""
    c = np.asarray(c, dtype=float) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * c[..., 0] + 0.7152 * c[..., 1] + 0.0722 * c[..., 2]


def contrast_ratio(c1, c2):
    """WCAG contrast ratio, 1.0 to 21.0."""
    l1, l2 = float(_lum(c1)), float(_lum(c2))
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def _runs(flags):
    """The longest run of True in a 1-D bool array: (length, start, end exclusive)."""
    best, start, cur = (0, 0, 0), None, 0
    for i, f in enumerate(list(flags) + [False]):
        if f:
            if start is None:
                start = i
            cur = i - start + 1
            if cur > best[0]:
                best = (cur, start, i + 1)
        else:
            start = None
    return best


def _rim_colour(a):
    """The commonest colour (quantized to 8 levels a channel) on the rim of the region, as its median there."""
    h, w = a.shape[:2]
    k = max(2, min(h, w) // 40)
    rim = np.concatenate([a[:k].reshape(-1, 3), a[-k:].reshape(-1, 3),
                          a[:, :k].reshape(-1, 3), a[:, -k:].reshape(-1, 3)])
    q = (rim // 8).astype(np.int32)
    keys = q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
    vals, counts = np.unique(keys, return_counts=True)
    top = vals[np.argmax(counts)]
    return tuple(int(v) for v in np.median(rim[keys == top], axis=0))


def card_bands(img, box, bg=None, inset=None, band_max=BAND_MAX):
    """G36 on one frame: the card's largest empty band of rows and of columns, its content box and fill.

    Known limit (Fable's R108 review, 2026-11-09): a row is empty only when it holds no edge AND its colour is the
    card's (within BG_TOL of the rim's commonest colour), so a flat panel of another colour (an empty coloured header)
    counts as content: on a card with coloured panels, pass the panel's colour as bg or read the band by eye."""
    a = load(img)
    x0, y0, x1, y1 = [int(v) for v in box]
    if inset is None:
        inset = int(round(INSET_FRAC * min(x1 - x0, y1 - y0)))
    ix0, iy0, ix1, iy1 = x0 + inset, y0 + inset, x1 - inset, y1 - inset
    ix0, iy0 = max(ix0, 0), max(iy0, 0)
    ix1, iy1 = min(ix1, a.shape[1]), min(iy1, a.shape[0])
    inner = a[iy0:iy1, ix0:ix1].astype(np.int16)
    h, w = inner.shape[:2]
    if h < 4 or w < 4:
        raise ValueError(f"card box {box} less inset {inset} is empty on a {a.shape[1]}x{a.shape[0]} frame")
    bgc = tuple(bg) if bg is not None else _rim_colour(inner)
    dx = np.abs(np.diff(inner, axis=1)).max(axis=2) > EDGE_TOL        # h x (w-1)
    dy = np.abs(np.diff(inner, axis=0)).max(axis=2) > EDGE_TOL        # (h-1) x w
    edge = np.zeros((h, w), bool)
    edge[:, 1:] |= dx
    edge[:, :-1] |= dx
    edge[1:, :] |= dy
    edge[:-1, :] |= dy
    row_med = np.median(inner, axis=1)                                 # h x 3
    col_med = np.median(inner, axis=0)                                 # w x 3
    bga = np.array(bgc, dtype=np.int16)
    row_empty = (edge.mean(axis=1) <= EDGE_FRAC) & (np.abs(row_med - bga).max(axis=1) <= BG_TOL)
    col_empty = (edge.mean(axis=0) <= EDGE_FRAC) & (np.abs(col_med - bga).max(axis=1) <= BG_TOL)
    rl, rs, re_ = _runs(row_empty)
    cl, cs, ce = _runs(col_empty)
    rows_with = np.where(~row_empty)[0]
    cols_with = np.where(~col_empty)[0]
    if len(rows_with) and len(cols_with):
        content = (ix0 + int(cols_with[0]), iy0 + int(rows_with[0]), ix0 + int(cols_with[-1]) + 1,
                   iy0 + int(rows_with[-1]) + 1)
        fill = ((content[2] - content[0]) * (content[3] - content[1])) / float(w * h)
    else:
        content, fill = None, 0.0
    band_rows = rl / float(h)
    band_cols = cl / float(w)
    worst = max(band_rows, band_cols)
    out = {
        "box": [x0, y0, x1, y1], "inner": [ix0, iy0, ix1, iy1], "bg": hexrgb(bgc),
        "band_rows": round(band_rows, 3), "band_rows_at": [iy0 + rs, iy0 + re_] if rl else None,
        "band_cols": round(band_cols, 3), "band_cols_at": [ix0 + cs, ix0 + ce] if cl else None,
        "worst": round(worst, 3), "worst_kind": "rows" if band_rows >= band_cols else "columns",
        "content": list(content) if content else None, "fill": round(fill, 3),
        "band_max": band_max, "verdict": "FAIL" if worst > band_max else "ok",
    }
    return out


def fit_scale(pic, free, list_under=FIT_LIST):
    """F1: the picture's size against the largest that fits the free area, proportions kept (1.0: as large as can be)."""
    pw, ph = pic[2] - pic[0], pic[3] - pic[1]
    fw, fh = free[2] - free[0], free[3] - free[1]
    if pw <= 0 or ph <= 0 or fw <= 0 or fh <= 0:
        raise ValueError(f"empty box: pic {pic}, free {free}")
    k_max = min(fw / float(pw), fh / float(ph))           # how much bigger it could be
    scale = 1.0 / k_max
    return {"pic": list(pic), "free": list(free), "scale": round(scale, 3), "could_grow": round(k_max, 3),
            "list_under": list_under, "verdict": ("listed" if scale < list_under else "ok")}


def _dilate(mask, r):
    """mask grown by r px in every direction; nothing wraps round the image's edges (padded, not rolled: a mark on
    one edge put ring pixels on the opposite edge, Fable's R108 review of 2026-11-09)."""
    h, w = mask.shape
    p = np.pad(mask, r, constant_values=False)
    out = mask.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dy or dx:
                out |= p[r + dy:r + dy + h, r + dx:r + dx + w]
    return out


def mark_contrast(img, mark, tol=24, box=None, ring=RING, min_ratio=MARK_MIN):
    """G37: the mark's pixels (within tol of its colour) against what is right around them."""
    a = load(img)
    ox, oy = 0, 0
    if box is not None:
        x0, y0, x1, y1 = [int(v) for v in box]
        a = a[y0:y1, x0:x1]
        ox, oy = x0, y0
    ai = a.astype(np.int16)
    m = np.abs(ai - np.array(mark, dtype=np.int16)).max(axis=2) <= tol
    n = int(m.sum())
    if n < 4:
        return {"mark": hexrgb(mark), "pixels": n, "verdict": "not found", "box": list(box) if box else None}
    near = np.abs(ai - np.array(mark, dtype=np.int16)).max(axis=2) <= tol * 2   # anti-aliased edges of the mark
    ringm = _dilate(m, ring) & ~near
    if int(ringm.sum()) < 4:
        return {"mark": hexrgb(mark), "pixels": n, "verdict": "no surround", "box": list(box) if box else None}
    mark_med = np.median(a[m], axis=0)
    ring_px = a[ringm]
    ring_med = np.median(ring_px, axis=0)
    ratio = contrast_ratio(mark_med, ring_med)
    lm = float(_lum(mark_med))
    lr = _lum(ring_px.astype(float))
    closest = ring_px[np.argsort(np.abs(lr - lm))[:max(1, len(ring_px) // 10)]]
    worst = contrast_ratio(mark_med, np.median(closest, axis=0))
    ys, xs = np.where(m)
    verdict = "FAIL" if ratio < min_ratio else ("listed" if worst < min_ratio else "ok")
    return {"mark": hexrgb(mark), "mark_seen": hexrgb(mark_med), "behind": hexrgb(ring_med),
            "ratio": round(ratio, 2), "ratio_closest_tenth": round(worst, 2), "pixels": n,
            "mark_box": [ox + int(xs.min()), oy + int(ys.min()), ox + int(xs.max()) + 1, oy + int(ys.max()) + 1],
            "min": min_ratio, "verdict": verdict}


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pipeline.edit.space", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("card")
    c.add_argument("frame")
    c.add_argument("--box", required=True)
    c.add_argument("--bg")
    c.add_argument("--inset", type=int)
    c.add_argument("--json", action="store_true")
    f = sub.add_parser("fit")
    f.add_argument("--pic", required=True)
    f.add_argument("--free", required=True)
    k = sub.add_parser("contrast")
    k.add_argument("a")
    k.add_argument("b")
    m = sub.add_parser("marks")
    m.add_argument("frame")
    m.add_argument("--mark", required=True)
    m.add_argument("--tol", type=int, default=24)
    m.add_argument("--box")
    m.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "card":
        r = card_bands(args.frame, parse_box(args.box), parse_rgb(args.bg) if args.bg else None, args.inset)
        if args.json:
            print(json.dumps(r))
        else:
            print(f"{r['verdict']}: largest empty band {r['worst']:.0%} of the inner {'height' if r['worst_kind'] == 'rows' else 'width'}"
                  f" (rows {r['band_rows']:.0%} at y {r['band_rows_at']}, columns {r['band_cols']:.0%} at x {r['band_cols_at']});"
                  f" content {r['content']}, fill {r['fill']:.0%}; card colour {r['bg']}; limit {r['band_max']:.0%}")
        return 1 if r["verdict"] == "FAIL" else 0
    if args.cmd == "fit":
        r = fit_scale(parse_box(args.pic), parse_box(args.free))
        print(f"{r['verdict']}: the picture is {r['scale']:.0%} of the largest that fits (it could grow {r['could_grow']:.2f}x)")
        return 0
    if args.cmd == "contrast":
        print(f"{contrast_ratio(parse_rgb(args.a), parse_rgb(args.b)):.2f}:1")
        return 0
    if args.cmd == "marks":
        r = mark_contrast(args.frame, parse_rgb(args.mark), args.tol, parse_box(args.box) if args.box else None)
        if args.json:
            print(json.dumps(r))
        elif "ratio" in r:
            print(f"{r['verdict']}: marks {r['mark_seen']} on {r['behind']}: {r['ratio']}:1 (the closest tenth "
                  f"{r['ratio_closest_tenth']}:1; {r['pixels']} px in {r['mark_box']}; min {r['min']}:1)")
        else:
            print(f"{r['verdict']}: {r}")
        # 1 a fail, 2 nothing measured ("not found": a wrong --mark or --tol; "no surround"), so a script can't read
        # a mark it never found as a pass (Fable's R108 review, 2026-11-09)
        return {"FAIL": 1, "not found": 2, "no surround": 2}.get(r["verdict"], 0)


if __name__ == "__main__":
    sys.exit(main())
