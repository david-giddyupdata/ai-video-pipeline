"""K14 (R450): a dialog that opens is a new shot, whole if it reads on a phone, else its top and the part worked in.

    found(executed, b, run_dir, fps)             the dialogs the take shows a click opening, for steps with no `whole`
    verdict(run_dir, src_t, box, z, W, H, fps)   whole or top: the dialog's text height against the phone floor

Opt-in per exercise: edit_settings `zoom.dialogs: "auto"` (Pivot Table on; the videos made before keep their plans,
so the CSC13 gate and compare_builds stay as they were). Then:

  * Found from the take, not only from a step's `whole` (Table round 2's 00:50, 01:13 and 03:37 were each set by
    hand): after each click, the frame before it and the frame before the next step's first move are compared
    (pipeline.edit.appear). A modal's shade darkens the page (the factor under DIALOG_SHADE): that is a dialog; a menu,
    which shades nothing, isn't (DIALOG_SHADE). It stays open while the page stays shaded and the frame shows its title
    strip; the step that acted just before it was gone is the one whose click closed it (until_step).
  * Whole or top: the dialog's words are read by OCR on the frame where it is fully drawn; their median height in
    source px times the zoom that frames the box whole (no closer than the rest level) is the text's height on the
    output. At or over the floor (zoom.dialog_floor_px, else DIALOG_FLOOR_PX) the dialog is framed whole,
    zooming out below the rest level if that's what it takes (R450: "zoom out a little if that does it"). Under it,
    the shot keeps the dialog's top (its title: from the box's top to the first OCR line's foot) and the part being
    worked in, at the rest level; a beat in the dialog that can't share the shot with the title at a readable zoom is
    framed on its own (K1's order: what the line is about first).

A step's own `whole` with a `fit` is David's or the script's call and is kept as written; one without `fit` gets the
verdict in an opted-in exercise.
"""
import os
import shutil
import statistics

from pipeline.edit import appear

# The floor a whole dialog's text is held to, as this measure reads it (the median OCR word height of the dialog's
# words, lower-case words included, so it reads lower than K11's 20 px on a named label): calibrated on what David
# passed, Table round 3's New sheet and Edit title dialogs framed whole at 1.72x and 1.70x (R450): 17.2 and 16.95 px.
# An exercise may set zoom.dialog_floor_px
DIALOG_FLOOR_PX = 16.8          # just under the lower of the two passed, 16.95 px
TITLE_PAD_PX = 10             # below the title line's foot, in source px
TITLE_MIN_FRAC = 0.12         # no OCR line found: the top 12% of the box, at least TITLE_MIN_PX
TITLE_MIN_PX = 60
TITLE_SIDE_PX = 40            # either side of the title's words, in source px
SAME_TOL = 12.0               # the title strip is unchanged: mean |difference| under this (0-255)
DIALOG_SHADE = 0.95           # a modal's shade: the page darker than this (Table's take02: Quick Sight's New sheet box
                              # 0.90, its Edit title and data bars boxes 0.40, Create dataset 0.55; menus and panes 1.00)


def shade(run_dir, src_before, src_after, fps):
    """The page's brightness factor from one frame to the other (appear's k): under DIALOG_SHADE a modal's shade
    came up. None when a frame is past the recording's end."""
    import numpy as np
    a, b = appear.frame(run_dir, src_before, fps), appear.frame(run_dir, src_after, fps)
    if a is None or b is None:
        return None
    la, lb = a.mean(axis=2), b.mean(axis=2)
    bright = la > 120
    return float(np.median(lb[bright] / la[bright])) if bright.any() else 1.0


def title_strip(box, title_bottom=None):
    """The dialog's top: from its top edge to the title line's foot (title_bottom, source px), else TITLE_MIN_FRAC."""
    x0, y0, x1, y1 = box
    foot = title_bottom + TITLE_PAD_PX if title_bottom else y0 + max(TITLE_MIN_PX, TITLE_MIN_FRAC * (y1 - y0))
    return (x0, y0, x1, min(y1, max(y0 + 20, foot)))


def still_open(run_dir, src_before, k_open, src_open, src_later, strip, fps):
    """The dialog is still up at src_later: the page is still under its shade (the brightness against the frame
    before it opened is nearer k_open than 1: a white title strip alone can't tell, the page behind is white too, which
    kept Table's Edit title box "open" 80 s in the first try) and its title strip looks as it did when it opened."""
    import numpy as np
    k = shade(run_dir, src_before, src_later, fps)
    if k is None or k > (1.0 + k_open) / 2:
        return False
    a, b = appear.frame(run_dir, src_open, fps), appear.frame(run_dir, src_later, fps)
    x0, y0, x1, y1 = (int(round(v)) for v in strip)
    if a is None or b is None or x1 <= x0 or y1 <= y0:
        return False
    return float(np.abs(a[y0:y1, x0:x1] - b[y0:y1, x0:x1]).mean()) < SAME_TOL


def found(executed, b, run_dir, fps, notes=None):
    """{step id: whole spec} for the dialogs the take shows a click opening, on steps with no `whole` of their own:
    {"what", "target": "appears", "until_step", "auto": True}. A dialog opened inside another step's whole window
    (a hand-set one) is left to it."""
    order = [s["id"] for s, _ in executed]
    kinds = {s["id"]: s["action"]["type"] for s, _ in executed}
    acting = lambda x: kinds.get(x) not in (None, "none") and "act" in b.get(x, {})
    out, covered, base = {}, set(), {}
    for i, (step, s) in enumerate(executed):
        sid = step["id"]
        if step.get("whole"):
            covered.add(sid)
            until = step["whole"].get("until_step")
            if until in order:
                covered |= set(order[i:order.index(until)])
            continue
        if sid in covered or kinds[sid] != "click" or "act" not in s or "result" not in s:
            continue
        nxt = next((b[x] for x in order[i + 1:] if "move" in b.get(x, {}) or "act" in b.get(x, {})), None)
        if nxt is None:
            continue
        after = min(nxt.get("move", nxt.get("act")), s["result"] + 3.0)
        before = base.get(sid, s["act"] - 0.15)      # a click that closed one dialog may open the next (a wizard's
        k = shade(run_dir, before, after, fps)       # Next): against the page before the first, which it still shades
        if k is None or k >= DIALOG_SHADE:
            continue                                            # no shade came up: not a dialog
        box, how = appear.appeared(run_dir, before, after, fps)
        if box is None:
            continue
        strip = title_strip(box)
        until = None
        for j, x in enumerate(order[i + 1:], start=i + 1):      # the first later step that finds it gone: closed by
            bx = b.get(x, {})                                   # the step that acted just before
            if not ("move" in bx or "act" in bx):
                continue
            if not still_open(run_dir, before, k, after, bx.get("move", bx.get("act", 0)) - 0.15, strip, fps):
                until = next((y for y in reversed(order[i + 1:j]) if acting(y)), None)
                break
        if until is None:
            continue                                            # never seen closing, or closed by its own click
        out[sid] = {"what": f"the dialog {sid}'s click opened (K14, found in the take: {how})", "target": "appears",
                    "until_step": until, "auto": True}
        covered |= set(order[i:order.index(until)])
        base[until] = before                                    # its closing click is tested against the page too
        if notes is not None:
            notes.append(f"{sid}: a dialog opened (the page's shade {k:.2f}), closed by {until}'s click (K14)")
    return out


def words_in(run_dir, src_t, box, fps):
    """OCR words [(text, x, y, w, h)] in source px inside the box, on the source frame at src_t."""
    from PIL import Image

    from pipeline.edit import linecheck as lc
    if appear.frame(run_dir, src_t, fps) is None:               # cached as runs/<id>/appear/<frame>.png
        return []                                               # past the recording's end (Fable's K14 #4)
    png = run_dir / "appear" / f"{int(round(src_t * fps)):06d}.png"
    tmp = run_dir / "appear" / f"_k14_{png.stem}_{os.getpid()}"   # this process's own (job L5, the third R108
    #   pass): two plan-tries of one run, or a plan-try and a round, must not empty each other's crop mid-OCR
    shutil.rmtree(tmp, ignore_errors=True)
    tmp.mkdir()
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    try:
        Image.open(png).crop((x0, y0, x1, y1)).save(tmp / "a.png")
        ws = lc.ocr(tmp).get("a.png", [])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return [(t, x + x0, y + y0, w, h) for t, x, y, w, h in ws]


def verdict(words, box, z, W, H):
    """K14 for a dialog's box and its OCR words: {"whole": bool, "text_px", "level", "fit", "box", "why"}.
    whole: framed whole at `level` (the box's own fit, no closer than the rest level), fit "zoom" when that is below
    the rest level; top: the title strip framed at the rest level, fit "whole", the box the strip's."""
    from pipeline.edit import camera as cam
    floor = z.get("dialog_floor_px") or DIALOG_FLOOR_PX
    per = 1.0 / (z.get("capture_px_per_output_px") or 1.0)
    rest = z["level"]
    hs = [h for t, x, y, w, h in words if any(c.isalpha() for c in t)]
    if not hs:
        return {"whole": True, "text_px": None, "level": min(rest, cam._fit(box, z, W, H)), "box": box,
                "fit": "zoom" if cam._fit(box, z, W, H) < rest - 1e-6 else "whole",
                "why": "no words read in it: framed whole (K14)"}
    h = statistics.median(hs)
    lvl = min(rest, cam._fit(box, z, W, H))
    if h * lvl * per >= floor - 1e-6:
        return {"whole": True, "text_px": round(h * lvl * per, 1), "level": round(lvl, 3), "box": box,
                "fit": "zoom" if lvl < rest - 1e-6 else "whole",
                "why": f"its text is {h * lvl * per:.1f} px framed whole at {lvl:.2f}x, at or over the {floor:g} px "
                       "floor (K14, K11)"}
    upper = [(x, y, w, hh) for t, x, y, w, hh in words            # the title: the topmost line of words in the
             if any(c.isalpha() for c in t) and y < box[1] + 0.35 * (box[3] - box[1])]   # box's top third
    top = min((y for _, y, _, _ in upper), default=None)
    line = [u for u in upper if u[1] - top < 0.6 * u[3]] if upper else []
    strip = title_strip(box, max(y + hh for _, y, _, hh in line) if line else None)
    if line:                                     # as wide as the title's words, not the dialog: a dialog whose width
        strip = (max(box[0], min(x for x, _, _, _ in line) - TITLE_SIDE_PX), strip[1],   # sets its zoom would
                 min(box[2], max(x + w for x, _, w, _ in line) + TITLE_SIDE_PX), strip[3])   # otherwise frame its
    slvl = min(rest, cam._fit(strip, z, W, H))                    # strip no closer than the whole (Fable's K14 #1)
    if slvl <= lvl + 1e-3:
        return {"whole": True, "text_px": round(h * lvl * per, 1), "level": round(lvl, 3), "box": box,
                "fit": "zoom" if lvl < rest - 1e-6 else "whole",
                "why": f"its text is {h * lvl * per:.1f} px framed whole at {lvl:.2f}x, under the {floor:g} px floor, "
                       "but its top frames no closer: whole (K14)"}
    return {"whole": False, "text_px": round(h * lvl * per, 1), "level": round(slvl, 3),
            "read_level": round(floor / (h * per), 3), "box": strip, "dialog": box, "fit": "whole",
            "why": f"its text would be {h * lvl * per:.1f} px framed whole at {lvl:.2f}x, under the {floor:g} px floor: "
                   f"its top and the part worked in, the title at {slvl:.2f}x (K14)"}
