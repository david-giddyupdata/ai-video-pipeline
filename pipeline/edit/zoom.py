"""R565: the camera's rest zoom for a desktop app (Tableau Desktop), and one phone floor, behind loop build 5's switch
(`pipeline.edit.m07.on()`, AIDV_M07_CHECKS=1; off, nothing here changes a plan).

The rest zoom (VIDEO_RULES K1's Part 2 row, K7): the camera zoom that puts the app's own sheet text at the phone floor,
with a margin. Tableau Desktop records at Qt scale 1.25 by default (R468) with the sheet's text at 12 pt (R469); its OCR
box at 1.00x was measured on every module 05 and 06 take (loop build 5b, `research/loop_speed/build5b/DONE.md`): 15 to
16 px for a word with no descender (a header, a legend item, a mark label's digits). The box scales with the take's
Qt scale (the step list's `desktop.scale`, which pipeline.desktop.take launches Tableau at): 15 * scale / 1.25 px, so
12 px at scale 1.0 (module 07, research/tj1_07/PLAN.md D11; loop build 5c measured 12.5 px on module 07's own scale 1.0
mapping stills, so the formula errs half a pixel small: towards more zoom). The rest aims the box at REST_AIM_PX (21),
not at the 20 px floor itself (Fable on 5b: 15 x 1.35 = 20.25 px fails on a half pixel of OCR): 1.40x at scale 1.25,
1.75x at scale 1.0. The app's own controls (the Data pane, the shelves, the Marks card) are smaller, about 12 px at 1.25
and 10 at 1.0: a step that names or clicks one still gets its closer shot (zoom.level, 2.2x), as before.

What the planner does with it (`for_camera`, `yield_wholes`, called by `pipeline.edit.plan` before
`camera.plan_shots`):
  - no shot rests wider than the rest zoom (`min_level` and `refit_min` raised to it), except where the line is about
    the whole: a `whole` (the step's own `whole`, or a dialog K14 frames whole), a `zoom: none` overview and K8's
    drags (the plan's full-frame needs), what a line is `about`, and a mark drawn round something too big for the
    rest zoom (the line points at the whole chart). Those keep the old floor (`wide_min_level`, marked `wide_ok`);
  - a whole too big for the rest zoom gives way to small text inside it: where a mark the planner already gives a
    closer zoom (a spotlight on small text, `min_s`, build 4a; a box round a value read, `level`, R283) starts while
    the whole is up, the whole's shot ends as that mark's begins (GOTCHAS: "a `whole` never zooms in"), so the value
    a line reads reaches the floor rather than sitting at 1.00x.
"""
import math
import re

from pipeline.edit import m07

FLOOR_PX = 20                     # R565: K7's one phone floor (OCR's box), names said, controls clicked, values read
AIM_PX = 26                       # K7's aim, listed under it
REST_AIM_PX = 21                  # the rest puts sheet text here: the floor plus a margin for OCR's half pixels
SHEET_TEXT_PX = {"tableau": 15.0}  # the app's sheet text's OCR box at 1.00x at MEASURED_SCALE (12 pt at 125%)
MEASURED_SCALE = {"tableau": 1.25}  # the Qt scale SHEET_TEXT_PX was measured at (R468's default)
DEFAULT_SCALE = {"tableau": 1.25}   # a step list without desktop.scale records at this (pipeline.desktop.tableau.SCALE)
WHOLE_YIELD_LEAD_S = 1.0          # a whole whose small-text mark starts within this of its own start isn't framed
WHOLE_FIRST_S = 1.5               # loop build 5e (Fable on 5c, finding 3): a whole is shown whole at least this long
#                                   before it gives way in time to a clicked or read part; with less, it narrows
WHOLE_SAME_GAP_S = 2.0            # a whole of the same box starting this soon after the last one's end continues it
#                                   (already shown whole: it may narrow at once, no whole, name, whole, name)
DIALOG_RE = re.compile(r"\bdialog\b|\bK14\b", re.I)


def is_dialog(w):
    """Loop build 5e (K14): a whole that is a dialog: K14's top-and-part verdict (`dialog`, `top`), one found in the
    take (pipeline.edit.dialogs: "the dialog ...'s click opened (K14 ...)"), or a step's whole its `what` calls a
    dialog or K14 (module 06 and 07's "the Actions dialog, whole (K14)")."""
    return bool(w.get("dialog") or w.get("top") or DIALOG_RE.search(w.get("what") or ""))


def _same_box(a, b, tol=2.0):
    return all(abs(p - q) <= tol for p, q in zip(a, b))


def share_kept(box, part):
    """The share of box's area (recording px) that part keeps."""
    i = (max(box[0], part[0]), max(box[1], part[1]), min(box[2], part[2]), min(box[3], part[3]))
    ar = lambda b: max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
    return ar(i) / ar(box) if ar(box) > 0 else 1.0


def sheet_px(app, scale=None):
    """The app's sheet text's OCR box (px) at 1.00x when it records at Qt `scale` (None: the app's default); None for an
    app not measured. The box scales with the Qt scale (Tableau: 15 px at 1.25, 12 px at 1.0)."""
    a = (app or "").lower()
    px = SHEET_TEXT_PX.get(a)
    if not px:
        return None
    sc = float(scale) if scale else DEFAULT_SCALE[a]
    return px * sc / MEASURED_SCALE[a]


def rest_zoom(app, scale=None, aim=REST_AIM_PX):
    """The camera zoom (to 0.05, up) that puts the app's sheet text at `aim` px (the floor plus a margin) when it
    records at Qt `scale` (None: the app's default, 1.25 for Tableau): 1.40x at 1.25, 1.75x at 1.0; None for an app
    not measured."""
    px = sheet_px(app, scale)
    return None if not px else max(1.0, math.ceil(aim / px * 20 - 1e-9) / 20)   # loop build 5e (Fable on 5c,
    # finding 10): never under 1.00x (a take at scale 2.0 gave a "rest" of 0.9x, read by space_camera's floor)


def desktop_app(doc):
    """The step list's desktop app ("tableau"), None for a browser exercise."""
    return ((doc or {}).get("desktop") or {}).get("app")


def desktop_scale(doc):
    """The Qt scale the step list's take records at (`desktop.scale`, as pipeline.desktop.take launches it), None when
    unset (the app's default)."""
    return ((doc or {}).get("desktop") or {}).get("scale")


def rest_of(doc, z=None):
    """The video's rest zoom under R565 with the switch on (a desktop app's measured one at its take's scale), else
    None."""
    if not m07.on():
        return None
    return rest_zoom(desktop_app(doc), desktop_scale(doc))


def _fit(box, z, W, H):
    from pipeline.edit import camera as cam
    return cam._fit(box, z, W, H)


def for_camera(z, doc, W, H, mark_beats=(), beats=(), notes=None):
    """The zoom settings camera.plan_shots gets. Off (or a browser video): z itself. On, for a desktop app: a copy with
    `min_level` and `refit_min` raised to the rest zoom and `wide_min_level` the old floor, and the beats about a
    whole (`about`; a mark whose box doesn't fit at the rest zoom) marked `wide_ok`. z itself gets `rest` (the plan's
    settings record it; space_camera's floor reads it)."""
    r = rest_of(doc, z)
    if not r:
        return z
    z["rest"] = r
    zc = dict(z)
    old = z.get("min_level") or 1.0
    zc["wide_min_level"] = old
    zc["min_level"] = max(old, r)
    zc["refit_min"] = max(z.get("refit_min") or 1.0, r)
    wide = 0
    for bt in beats:
        if bt.get("about") and not bt.get("wide_ok"):
            bt["wide_ok"] = True
            wide += 1
    for bt, _ly in mark_beats:
        if not bt.get("wide_ok") and _fit(bt["box"], z, W, H) < r - 1e-6:
            bt["wide_ok"] = True
            wide += 1
    if notes is not None:
        notes.append(f"R565: the camera rests at {r}x at least ({desktop_app(doc)}'s 12 pt sheet text, "
                     f"{sheet_px(desktop_app(doc), desktop_scale(doc)):.1f} px at Qt scale "
                     f"{desktop_scale(doc) or DEFAULT_SCALE[desktop_app(doc).lower()]}, at {REST_AIM_PX} px), wider only for a whole, a zoom-none overview, K8's drags, what a line is about "
                     f"and a mark round something bigger ({wide} beat(s) about a whole)")
    return zc


def narrowed(box, beats, z, W, H, top=False, hold=()):
    """Loop build 5c (no whiplash): the part of a whole's box (recording px) that the view at the beats' zoom holds
    with every beat's box in it, as near the whole's middle as that allows: (part, zoom), or (None, zoom) where the
    beats don't fit together at it. The camera then frames the whole once, at that zoom, rather than the whole, the
    name, the whole, the next name (R509's whiplash on 06-A's first plan-try). top (loop build 5e, K14: a dialog
    keeps its top, its title, and the part being worked in): the part starts at the box's top, (None, zoom) where the
    beats don't fit under it. hold (loop build 5e): boxes the part must hold too at that zoom, not asking for it (the
    step's marks drawn while the whole is up: the camera's shot holds them, so a part without them is framed wider
    than its names need: 06-A p1.04's rect mark, "Color" at 2.215x where it asked 2.35x)."""
    from pipeline.edit import camera as cam
    zneed = max(max(b.get("min_s") or 0, b.get("level") or 0) for b in beats)
    u = cam._union([b["box"] for b in beats] + [tuple(h) for h in hold])
    if _fit(u, z, W, H) < zneed - 1e-6:
        return None, zneed
    if z.get("safe_px"):                              # camera._fit inverted: the box the view at zneed fits
        mL, mT, mR, mB = cam.margins(z)
        sw, sh = (W - mL - mR) / zneed - 2, (H - mT - mB) / zneed - 2
    else:
        sw, sh = W / zneed - 2 * z["margin_px"] - 2, H / zneed - 2 * z["margin_px"] - 2

    def place(a0, a1, u0, u1, size, lo, hi):
        c = (a0 + a1) / 2 - size / 2                  # centred on the whole, then moved to hold the names
        c = min(max(c, u1 - size), u0)
        return max(lo, min(c, hi - size)) if hi - lo >= size else lo
    x0 = place(box[0], box[2], u[0], u[2], sw, 0, W)
    y0 = place(box[1], box[3], u[1], u[3], sh, 0, H)
    if top:                                           # K14: from the dialog's top (its title) down
        if u[3] > box[1] + sh + 1e-6:
            return None, zneed
        y0 = box[1]
    part = (max(box[0], x0), max(box[1], y0), min(box[2], x0 + sw), min(box[3], y0 + sh))
    part = (min(part[0], u[0]), min(part[1], u[1]), max(part[2], u[2]), max(part[3], u[3]))
    return part, zneed


def clear_cut(cut, pan, t0, last, marks, rest=1.0):
    """Loop build 5e: a whole shown first gives way with a move [cut, cut + pan] clear of every mark's draw (R301, K10)
    and a drawn mark's rest after it (K16): moved later, up to `last`, or earlier where the whole still gets
    WHOLE_FIRST_S from t0. Returns the cut, or None (no room: the whole is narrowed instead)."""
    wins = sorted((ly["draw0"], ly["draw1"] + (rest if ly.get("style") == "draw" else 0.0)) for ly in marks
                  if ly.get("draw0") is not None and ly.get("draw1") is not None)
    hit = lambda c: next(((a, b) for a, b in wins if c < b - 1e-6 and c + pan > a + 1e-6), None)
    c = cut
    for _ in range(len(wins) + 1):                    # later, past each mark in the way, while there's time
        w = hit(c)
        if w is None:
            return round(c, 4)
        if w[1] > last + 1e-6:
            break
        c = w[1]
    c = cut
    for _ in range(len(wins) + 1):                    # else earlier, before each mark, keeping the whole's 1.5 s
        w = hit(c)
        if w is None:
            return round(c, 4) if c - t0 >= WHOLE_FIRST_S - 1e-6 else None
        c = w[0] - pan
        if c - t0 < WHOLE_FIRST_S - 1e-6:
            return None
    return None


def yield_wholes(wholes, mark_beats, z, doc, W, H, notes=None, named=(), marks=None):
    """R565 (K7 at the rest): a whole too big for the rest zoom ends its shot where a small-text mark inside it starts
    (a mark the planner gives a closer zoom: `min_s`, build 4a; `level`, R283), so that mark is framed at its zoom; one
    starting within WHOLE_YIELD_LEAD_S of the whole's start leaves the whole unframed. Loop build 5c: so does any
    framed whole (on any video, the switch on) to a control its line clicks or a value it reads under the floor
    (named: named_beats' "frame" beats), where the whole's own zoom leaves it under REST_AIM_PX. Returns the wholes
    changed (each keeps `r565_t1`, its old end). Off, or a browser video without named beats: nothing."""
    r = rest_of(doc, z)
    named = [bt for bt in named if bt.get("named_kind") == "frame"] if b5c_on() else []
    if not r and not named:
        return []
    changed = []
    b5e = b5c_on()
    shown = []                                        # loop build 5e: (box, end) of the wholes framed so far
    first_end = None                                  # loop build 5e: where the last whole shown whole first gave way
    from pipeline.edit.camera_churn import CHURN_WINDOW_S
    import os
    own_on = os.environ.get("AIDV_R565_OWN") == "1"   # V03A (2026-11-15): a fit "own" whole (R125) is framed at its
    #                                                   own size (camera.own_shot: the padded box fills the frame, no
    #                                                   title-safe margin), so its names are judged at that zoom (03-A's
    #                                                   Excluded 2 shot: 2.03x own, 1.57x title-safe). Off: as before
    for w in wholes:
        fit = _fit(tuple(w["box"]), z, W, H)
        if own_on and w.get("fit") == "own":
            b_ = w["box"]
            fit = max(fit, min(W / max(1.0, b_[2] - b_[0]), H / max(1.0, b_[3] - b_[1])))
        if not w.get("framed"):
            continue
        orig = tuple(w["box"])
        cont = b5e and any(_same_box(orig, b0) and -1e-6 <= w["t0"] - e <= WHOLE_SAME_GAP_S for b0, e in shown)
        end0 = w["t1"]                                # loop build 5g (Fable on 5e, finding 1): `shown` takes only a
        #                                               whole shown whole (below), not one narrowed or dropped: a run of
        #                                               steps on one dashboard whose first had no time is shown whole
        #                                               at the first step that has time
        at = max(1.0, min(fit, z.get("level") or fit))   # the zoom the whole is framed at (full frame at least)
        small = [bt for bt, _ly in mark_beats if (r and fit < r - 1e-6) or bt.get("r565_mark")] + list(named)
        small = sorted((bt for bt in small
                        if max(bt.get("min_s") or 0, bt.get("level") or 0) > at + 0.02
                        and w["t0"] - 1e-6 <= bt["t"] < w["t1"]), key=lambda bt: bt["t"])
        if not small:
            shown.append((orig, end0))                # shown whole for its whole span
            continue
        nb = [b_ for b_ in small if b_.get("named") or b_.get("r565_mark")]
        dialog = b5e and is_dialog(w)
        churn = b5e and first_end is not None and w["t0"] - first_end < CHURN_WINDOW_S
        pan_ = z.get("pan_s", 0.5)
        mv_ = max(pan_, z.get("ramp_s", pan_))       # the move's own length: a zoom ramps (camera.plan_shots)
        first_cut = (clear_cut(small[0]["t"] - pan_, mv_, w["t0"], small[0]["t"] - mv_ + NAMED_LEAD_S,   # (arrives
                               #   by the word, where verify_named and the check read it: NAMED_LEAD_S after the beat)
                               [ly for _b, ly in mark_beats] if marks is None else marks,
                               z.get("mark_rest_s", 1.0))
                     if b5e and not cont and not churn and small[0]["t"] - pan_ - w["t0"] >= WHOLE_FIRST_S - 1e-6
                     else None)               # (5e: its move clear of the marks' draws and rests, R301 and K16)
        if first_cut is not None:
            nb = []                                   # loop build 5e (finding 3): time to show it whole first: it
        #                                               gives way in time (5b's way, below), never narrowed; not
        #                                               within R509's window of the last whole shown first (whole,
        #                                               part, whole, part is R509's whiplash: 06-C 00:36)
        unfit = None                                  # loop build 5g: why it couldn't narrow (finding 2's reason)
        if nb and len(nb) == len(small):              # loop build 5c: names only: the whole narrows to their part
            part, zneed = narrowed(w["box"], nb, z, W, H, top=dialog,   # (5e: a dialog keeps its top, K14, and
                                   hold=[bt_["box"] for bt_ in [b_ for b_, _ly in mark_beats] + list(named)
                                         if b5e and bt_ not in nb   # the part holds the marks and names up in it
                                         and bt_["t"] <= w["t1"] + 1e-6   # then: a mark framed early, R281, too)
                                         and (bt_.get("until") or bt_["t"]) >= w["t0"] - 1e-6
                                         and orig[0] <= (bt_["box"][0] + bt_["box"][2]) / 2 <= orig[2]
                                         and orig[1] <= (bt_["box"][1] + bt_["box"][3]) / 2 <= orig[3]])
            if part is None:
                unfit = ("its clicked or read names don't fit under its title at their zoom (K14)" if dialog
                         else "its clicked or read names don't fit together at their zoom")
            if part is not None:
                w["r565_box"] = list(w["box"])
                w["box"] = [round(v, 1) for v in part]
                if zneed > (z.get("level") or 0) + 1e-6:  # past the camera's level: the whole's beats ask for it
                    w["r565_level"] = zneed
                if b5e:                               # loop build 5e: the share of its box kept, and why, for the
                    w["r565_share"] = round(share_kept(w["r565_box"], part), 3)   # precheck's list
                    w["r565_why"] = ("the same box as the whole just before (shown whole there)" if cont else
                                     f"another whole was shown whole first {w['t0'] - first_end:.1f} s before "
                                     f"(R509: whole, part, whole, part is whiplash)" if churn else
                                     f"no time to show it whole first: its first clicked or read name comes "
                                     f"{max(0.0, small[0]['t'] - w['t0']):.1f} s in"
                                     + (", and a click's ring, a mark's draw and rest or a drag's drop hold leave no room for the move before it"
                                        if small[0]["t"] - pan_ - w["t0"] >= WHOLE_FIRST_S - 1e-6 else ""))
                    if dialog:
                        w["r565_dialog"] = True
                w["until"] = None
                changed.append(w)
                if notes is not None:
                    notes.append(f"{w['step']}: R565: its whole narrows to {tuple(round(v) for v in part)} at "
                                 f"{zneed}x" + (" from its top (K14)" if dialog else "") + ", the part holding "
                                 + ", ".join(f"{b_['step']}'s \"{b_['named']}\"" if b_.get("named") else
                                             f"{b_['step']}'s box round small text" for b_ in nb)
                                 + f" (clicked or read), which the whole at {at:.2f}x would leave under {FLOOR_PX} px"
                                 + (f" ({w['r565_share']:.0%} of its box kept: {w['r565_why']}; loop build 5e)"
                                    if b5e else ""))
                continue
        bt = small[0]
        w["r565_t1"] = w["t1"]
        cut = first_cut if first_cut is not None else round(bt["t"] - z.get("pan_s", 0.5), 4)
        if cut - w["t0"] < WHOLE_YIELD_LEAD_S:
            w["framed"] = False
            how = "isn't framed whole"
            if b5e:                                   # loop build 5g (Fable on 5e, finding 2): dropped altogether,
                w["r565_dropped"] = True              # listed in the precheck as "0% kept", with its reason (a
                w["r565_share"] = 0.0                 # dialog's under K14)
                roomy = bt["t"] - pan_ - w["t0"] >= WHOLE_FIRST_S - 1e-6   # time to show it whole first: what
                w["r565_why"] = ((unfit or "a mark round small text in it needs its own zoom")   # stopped it
                                 + f"; the first comes {max(0.0, bt['t'] - w['t0']):.1f} s in: "
                                 + ("not shown whole first: the same box as the whole just before, shown whole "
                                    "there" if roomy and cont else
                                    f"not shown whole first: R509, another whole was shown whole first "
                                    f"{w['t0'] - first_end:.1f} s before" if roomy and churn else
                                    "not shown whole first: a click's ring, a mark's draw and rest or a drag's drop "
                                    "hold leave no room for the move before it" if roomy else
                                    "no time to show it whole first"))
                if dialog:
                    w["r565_dialog"] = True
        else:
            w["t1"] = cut
            how = f"is framed whole until {cut:.2f}s"
            if b5e:
                w["r565_whole_t1"] = cut              # loop build 5e: shown whole first, then the part (finding 3)
                first_end = cut
            shown.append((orig, end0))                # loop build 5g: shown whole (first), so the next step on the
            #                                           same box within WHOLE_SAME_GAP_S narrows (5e's reading)
        w["until"] = None                             # its closing click no longer brings the camera back (K5)
        changed.append(w)
        if notes is not None:
            notes.append(f"{w['step']}: R565: its whole {how}: {bt['step']}'s "
                         + (f"\"{bt['named']}\" (clicked or read)" if bt.get("named") else "mark")
                         + f" at {bt['t']:.2f}s frames small "
                         f"text (at {max(bt.get('min_s') or 0, bt.get('level') or 0)}x), which the whole at {at:.2f}x would "
                         f"leave under {FLOOR_PX} px")
    return changed


# ------------------------------------------------------------------ R565, loop build 5c: the planner zooms for names
NAMED_PAD = 8                     # recording px round a named term's box in its camera beat
NAMED_LEAD_S = 0.3                # named_area.NAME_LEAD_S: the check reads a term this long after its word starts


def b5c_on():
    """Build 5c's planner and check split, with the switch on (AIDV_B5C_OFF=1: builds 5a and 5b alone, for build 5c's
    own before-and-after measure)."""
    import os
    return m07.on() and os.environ.get("AIDV_B5C_OFF") != "1"


POINT_ACTIONS = ("click", "drag", "double_click", "right_click", "hover")   # a control the line acts on
UI_TEXT_PX = {"tableau": 12.0}    # the app's own controls' text (menus, the Marks card) at 1.00x at MEASURED_SCALE (5b)


def _in_box(h, box, pad=8):
    cx, cy = (h[0] + h[2]) / 2, (h[1] + h[3]) / 2
    return box[0] - pad <= cx <= box[2] + pad and box[1] - pad <= cy <= box[3] + pad


def mark_boxes(step, term):
    """The target boxes (recording px) of the step's own marks drawn on the term (`at_word` holds it)."""
    t = term.lower()
    out = []
    for m in step.get("marks") or []:
        aw = (m.get("at_word") or "").lower()
        box = ((m.get("target") or {}).get("box"))
        if aw and (t in aw or aw in t) and box:
            out.append(box)
    return out


def clicked_or_read(step, term, read=False, hits=None):
    """R565's "a control it clicks, a value it reads" (loop build 5c): named_area.must_read's `read` (a value, a quoted
    term, the clicked label, a pointing word), or the step's own label where the step acts on it (a hover on a menu
    item opens its submenu: Tableau's Quick Table Calculation), or a term the step's own mark is drawn on (its
    `at_word` holds the term: the line points at it, K7's "a mark around small text")."""
    if read:
        return True
    t = term.lower()
    labels = (step.get("narration") or {}).get("labels") or []
    if (step.get("action") or {}).get("type") in POINT_ACTIONS and labels and labels[0].lower() == t:
        return True
    for m in step.get("marks") or []:
        aw = (m.get("at_word") or "").lower()
        box = (m.get("target") or {}).get("box")
        if aw and (t in aw or aw in t) and (hits is None or not box or any(_in_box(h, box) for h in hits)):
            return True                               # (with hits: one inside the mark, the term it is drawn on;
    return False                                      # 06-C p1.02b's "Text" on the Marks card isn't its pill's)


def ui_px(doc):
    """The desktop app's own control text's OCR box at 1.00x at the take's Qt scale (Tableau: 12 px at 1.25, 9.6 at
    1.0), None for a browser video: the height a clicked label is taken at when OCR missed it on the recording."""
    a = (desktop_app(doc) or "").lower()
    if a not in UI_TEXT_PX:
        return None
    sc = float(desktop_scale(doc) or DEFAULT_SCALE[a])
    return UI_TEXT_PX[a] * sc / MEASURED_SCALE[a]


def about_whole(step, t, box, wholes, fulls, pan_s=0.5):
    """K7's exemption (R565: "wider only where the line is about the whole"): why a mention at edit time t of a term at
    box (recording px) is said while the line is about the whole, or None. The step's own `whole` (the author's: this
    line is about the whole), a `zoom: none` overview, a framed whole (a dialog K14 frames whole, a step's whole) whose
    box holds the term while it is up, or a full-frame need then (an overview, K8's drags, a card)."""
    if step.get("whole"):
        w = step["whole"]
        return f"its step's whole ({(w.get('what') if isinstance(w, dict) else None) or 'the whole'})"
    if (step.get("zoom") or {}).get("mode") == "none":
        return "its step's zoom none (an overview)"
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    for w in wholes:
        if (w.get("framed") and w["t0"] - pan_s <= t <= w.get("r565_t1", w["t1"])
                and w["box"][0] <= cx <= w["box"][2] and w["box"][1] <= cy <= w["box"][3]):
            return f"{w['step']}'s whole ({w.get('what') or 'framed whole'})"
    for f in fulls:
        if f["t0"] <= t < f["t1"]:
            return f"full frame then ({f.get('step')})"
    return None


def before_drag(step_id, t, drags):
    """K15 (R524) outranks a name's zoom: a named beat whose word falls in a drag's press-to-hold (drags: {step: (press,
    end)}, end = the drop's release plus the 0.8 s hold, edit s) is framed just before the press instead (the camera
    then holds still through the carry and drop); verify_named lists the name if that shot doesn't reach it."""
    d = (drags or {}).get(step_id)
    if d and d[0] - 0.1 < t < d[1]:
        return round(d[0] - 0.1, 4)
    return t


def own_shot(step):
    """Job FC (07-A round 8, David 2026-11-16: "we draw this rectangle around Border, and then we end up immediately
    zooming back out ... that can all just happen at the same zoom and pan level"): a step's `zoom.named_beat: false`
    says its own shot (its zoom.on, its whole) frames what its line names, so named_beats makes no closer beat for it.
    Opt-in per step; K7 isn't waived: verify_named and the named check still measure the term in that shot."""
    return (step.get("zoom") or {}).get("named_beat") is False


def named_beats(items, by_id, wholes, fulls, z, W, H, targets=None, notes=None, jobs=(), doc=None, drags=None):
    """R565 (K7: a name a line says, a control it clicks, a value it reads reach 20 px, at the rest too; loop build
    5c): camera beats for the named terms under the floor, from named_area.areas' items (each mention's OCR boxes in
    recording px, at its word and at its sentence's end). A term's height is its smallest hit at its word's frame, as
    check_named measures it; its need is the zoom that puts it at REST_AIM_PX (a margin over the floor).
      - "frame": a control the line clicks or a value it reads (named_area.must_read): a beat with `min_s` (and `level`
        past the camera's level), `apart`, so the camera frames it, and a whole gives way to it (yield_wholes' named);
      - "whole": a term only mentioned while the line is about the whole (about_whole): no beat; the check lists it;
      - "said": any other term the line says: framed as "frame" (no whole holds it then);
      - "unreachable": past the camera's cap at any zoom: no beat; the check lists it with the reason.
    "Clicked or read" is clicked_or_read (a hover on a menu item and a term the step's mark is drawn on count). jobs
    (named_area.line_jobs, all mentions): a clicked or read term OCR didn't find at its word (the take's frame changed
    within the cache's 0.2 s: a menu closing as its item is clicked) is framed on the step's click target at the app's
    control text height (ui_px), where the step has one and the video is a desktop app's.
    Returns (beats, recs): recs ({step, term, t, src_px, need, kind, result, why}) become the plan's `named_zoom` after
    verify_named; check_named and named_area's K7 read them, so what the planner can't reach is listed there, not
    stopped. Off (or build 5c off): ([], [])."""
    if not b5c_on():
        return [], []
    from pipeline.edit import camera as cam
    from pipeline.edit import named_area
    cap = cam.cap_of(z)
    beats, recs, seen = [], [], set()
    for it in items:
        if it.get("kind") == "region":                # "the values the line reads": named_area's K7 judges those
            continue
        step = by_id.get(it["step"]) or {}
        word = [b for t, b in it["boxes"] if abs(t - it["t"]) < 1e-6] or [b for _, b in it["boxes"]]
        if not word:
            continue
        key = (it["step"], it["term"].lower(), round(it["t"], 2))
        if key in seen:
            continue
        seen.add(key)
        src_h = min(b[3] - b[1] for b in word)        # the smallest hit, as check_named measures it
        hits_ = list(word)
        inside = [h for h in word if any(_in_box(h, mb) for mb in mark_boxes(step, it["term"]))]
        word = inside or word                         # framed: the hit the step's mark is drawn on, where it has one
        tgt = (targets or {}).get(it["step"])
        if len(word) > 1 and tgt:                     # several hits: the one nearest the step's click target
            tc_ = ((tgt[0] + tgt[2]) / 2, (tgt[1] + tgt[3]) / 2)
            word = sorted(word, key=lambda b: math.hypot((b[0] + b[2]) / 2 - tc_[0], (b[1] + b[3]) / 2 - tc_[1]))
        b = word[0]
        rec = {"step": it["step"], "term": it["term"], "t": round(it["t"], 2), "src_px": round(src_h, 1),
               "box": [round(v, 1) for v in b], "read": bool(it.get("read"))}
        recs.append(rec)
        if src_h >= REST_AIM_PX:
            rec.update(kind="said", need=1.0, result="reads", why="reads at full frame")
            continue
        need = named_area.zoom_to_pass(src_h, REST_AIM_PX, cap=cap)
        whole = about_whole(step, it["t"], b, wholes, fulls, z.get("pan_s", 0.5))
        kind = "frame" if clicked_or_read(step, it["term"], it.get("read"), hits_) else ("whole" if whole else "said")
        rec.update(kind=kind, need=need)
        if kind == "whole":
            rec.update(result="whole", why=f"named while the line is about the whole: {whole} (K7: wider only there)")
            continue
        if need is None:
            rec.update(result="unreachable", why=f"{src_h:.0f} px on the recording: no zoom up to the camera's cap "
                                                 f"({cap}x) brings it to {FLOOR_PX} px")
            continue
        if own_shot(step):                            # job FC: no closer beat; verify_named measures the term in
            rec["own_shot"] = True                    # the step's own shot (under the floor there: "held", a stop)
            continue
        t_word = before_drag(it["step"], round(it["t"] - NAMED_LEAD_S, 4), drags)
        bt = {"step": it["step"], "t": t_word, "box": (b[0] - NAMED_PAD, b[1] - NAMED_PAD, b[2] + NAMED_PAD,
                                                         b[3] + NAMED_PAD),
              "min_s": need, "apart": True, "until": round(min(it["s1"], it["t"] + 1.5), 4), "named": it["term"],
              "named_kind": kind}
        if need > (z.get("level") or 0) + 1e-6:
            bt["level"] = need
        kif = [k["box"] for k in step.get("keep_in_frame") or []]   # job FA (David 2026-11-16, 01-A p1.03: the
        if kif:                                       # named shot on "Rows" cut the dragged Dest pill at the frame's
            u = cam._union([bt["box"], *kif])         # edge): the step's K12 boxes join the named beat's box where the
            lv = max(bt.get("level") or 0, z.get("level") or 0, need)   # union still fits at its zoom, so the shot
            fits = lambda s_: (u[2] - u[0]) * s_ <= W * 0.9 and (u[3] - u[1]) * s_ <= H * 0.9   # holds both; else
            if fits(lv) or fits(need):                # as before. Round 8 (the pill's end still ran off at the drop):
                bt["box"] = tuple(u)                  # also where the union fits only at the term's own zoom, under
                if notes is not None:                 # the rest level: K1 puts in frame before the rest zoom, and the
                    notes.append(                     # shot fits the box at or over `need` (its min_s, K7's floor)
                        f"{it['step']}: the named shot on {it['term']!r} widened to keep_in_frame's box"
                        + ("" if fits(lv) else f" (wider than {lv}x so it fits; the term's floor needs {need}x)"))
        rec["beat_t"] = t_word
        beats.append(bt)
    upx = ui_px(doc)
    for j in jobs if upx else ():                     # clicked or read, not found by OCR at its word: its target
        key = (j["step"], j["term"].lower(), round(j["t"], 2))
        step = by_id.get(j["step"]) or {}
        tgt = (targets or {}).get(j["step"])
        if (key in seen or j.get("kind") == "region" or not tgt
                or not clicked_or_read(step, j["term"], j.get("read"))):
            continue
        seen.add(key)
        need = named_area.zoom_to_pass(upx, REST_AIM_PX, cap=cap)
        rec = {"step": j["step"], "term": j["term"], "t": round(j["t"], 2), "src_px": round(upx, 1),
               "box": [round(v, 1) for v in tgt], "read": bool(j.get("read")), "kind": "frame", "need": need,
               "unread": True}
        recs.append(rec)
        if need is None:
            rec.update(result="unreachable", why=f"not read by OCR at its word; the app's control text ({upx:.0f} px) "
                                                 f"is past the camera's cap ({cap}x)")
            continue
        if own_shot(step):                            # job FC: as above
            rec["own_shot"] = True
            continue
        t_word = before_drag(j["step"], round(j["t"] - NAMED_LEAD_S, 4), drags)
        bt = {"step": j["step"], "t": t_word, "box": tuple(tgt), "min_s": need, "apart": True,
              "until": round(min(j["s1"], j["t"] + 1.5), 4), "named": j["term"], "named_kind": "frame"}
        if need > (z.get("level") or 0) + 1e-6:
            bt["level"] = need
        rec["beat_t"] = t_word
        beats.append(bt)
    if notes is not None and recs:
        n = {k: sum(1 for r in recs if r.get("result") == k) for k in ("whole", "unreachable")}
        notes.append(f"R565 (loop build 5c): {len(beats)} named term(s) under {REST_AIM_PX} px get a beat at their "
                     f"zoom ({sum(1 for b in beats if b['named_kind'] == 'frame')} clicked or read, "
                     f"{sum(1 for b in beats if b['named_kind'] == 'said')} said); {n['whole']} named while the line "
                     f"is about the whole and {n['unreachable']} past the cap, listed by the check")
    return beats, recs


def meets_floor(px, floor=None):
    """Loop build 5e (Fable on 5c, finding 4): K7's floor as every check rounds it: whole px (OCR boxes are whole
    recording px times the zoom; named_area.check_named_size's `round(h, 1) >= floor - 0.5`), so 19.96 px is 20 in
    the planner's verify_named as in the checks."""
    return round(px, 1) >= (FLOOR_PX if floor is None else floor) - 0.5


def verify_named(recs, keys, W, H, fulls=(), notes=None):
    """After the camera is planned (with its later passes): each beat's term's zoom at its word; one the camera didn't
    bring to the floor is "unreachable" with the reason (a full-frame need, a shot another beat holds), so the check
    lists it rather than stopping on what the planner couldn't reach. Returns recs."""
    from pipeline.edit import camera as cam
    for r in recs:
        if r.get("kind") not in ("frame", "said") or r.get("result"):
            continue
        s = cam.cam_at(keys, r["t"], W, H)[0] if keys else 1.0
        px = r["src_px"] * s
        r["zoom"] = round(s, 3)
        if meets_floor(px):                           # loop build 5e (finding 4): as the checks round it
            r["result"] = "framed"
            continue
        full = next((f for f in fulls if f["t0"] <= r["t"] < f["t1"]), None)
        r["result"] = "unreachable" if full or not b5c_on() else "held"   # loop build 5e (finding 4): held by
        #   another beat's shot is a stop (the planner's to fix: frame the beat apart), not listed; a full-frame need
        #   (an overview, K8's drag, a card) stays listed
        r["why"] = (f"the camera is at {s:.2f}x at its word ({px:.0f} px), "
                    + (f"held at full frame by {full.get('step')} (an overview, K8's drag or a card)" if full else
                       "its step sets zoom.named_beat false and its own shot is no closer" if r.get("own_shot") else
                       "held by another beat's shot (a dialog, a mark, a click nearby)")
                    + f"; {r['need']}x would reach it")
        if notes is not None:
            notes.append(f"{r['step']}: R565: \"{r['term']}\" not framed: {r['why']} "
                         + ("(a stop in the check: loop build 5e)" if r["result"] == "held" else "(listed by the check)"))
    return recs


def named_split(recs, step_id, term, t=None):
    """The check's side of the split (check_named, named_area's K7): the planner's record for step and term (the one
    nearest t), or None (a plan made without build 5c, or a term the planner's OCR found no box for)."""
    m = [r for r in recs or () if r["step"] == step_id and r["term"].lower() == term.lower()]
    if not m:
        return None
    return min(m, key=lambda r: abs(r["t"] - t)) if t is not None else m[0]
