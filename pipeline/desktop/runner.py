"""The step runner for a desktop app's take (R466): the browser runner's own step timing (cue words, click words,
marks, over-recording, the run log's events), with the app driven through Windows UI Automation and the real mouse.

DesktopRunner subclasses pipeline.driver.runner.Runner, so a Tableau step is paced, logged and read by the edit
exactly as a Quick Sight step is. Only what touches the page is replaced, through a small stand-in for Playwright's
page (DesktopPage: its mouse and keyboard are real input, R467) and a locator that finds controls by UI Automation.
Coordinates in the log are the capture monitor's pixels (the flash fills the monitor, so the report calibrates to
origin 0, 0 at scale 1); the app draws at its own scale (R468).

Locators (the step's target, expect and marks):
    uia=<spec>        a control (pipeline.desktop.uia)
    pill=<uia spec>   visible once a pill sits in that shelf: enough saturated pixels inside its box (Tableau's pills
                      aren't exposed to UI Automation, but are the only colour on a shelf)
"""
import math
import time

import numpy as np
from PIL import ImageGrab

from pipeline.config import CAPTURE_MONITOR_X, FRAME
from pipeline.desktop import inputs, tableau, uia
from pipeline.driver.runner import CLICK_AFTER_NAME, PAUSE_BEFORE_CLICK, Runner

DROP_FIND_AFTER_S = 0.6    # G4: a drag with via rests this long at via before its drop target is looked for
DROP_FIND_TIMEOUT_S = 3.0  # and waits this long more for it to show
PILL_MIN_PX = 400          # saturated pixels that make a pill (one small pill is about 2,500 at 125%)
PILL_SAT = 0.35            # HSV saturation of a pill's colour (shelves, labels and the background are grey)
WHEEL_GAP_S = 0.12         # S-5: between a hover step's wheel notches (the list is seen to move, not jump)
WHEEL_SETTLE_S = 0.4       # and after the last, before the step's expect is looked for (Qt eases a scroll)
WIGGLE_PX = 3              # a drag's drop_wiggle_s: the circle's radius round the drop point (02-D's mapping)
WIGGLE_HZ = 2.0            # and its turns a second


class NotOurs(RuntimeError):
    """A press or a key would land in a window that isn't the take's own app (Fable review r1, finding 1)."""


def _pid_of(hwnd):
    import win32gui
    import win32process
    root = win32gui.GetAncestor(hwnd, 2) if hwnd else 0             # GA_ROOT: the top-level window
    return win32process.GetWindowThreadProcessId(root)[1] if root else None


def ensure_ours(pid, point=None):
    """Real input only into the take's own app: its window in front and, for a press, under the pointer."""
    import win32gui
    fg = win32gui.GetForegroundWindow()
    if _pid_of(fg) != pid:
        raise NotOurs(f"the window in front ({win32gui.GetWindowText(fg)[:50]!r}) isn't the take's Tableau")
    if point is not None:
        under = win32gui.WindowFromPoint((int(point[0]), int(point[1])))
        if _pid_of(under) != pid:
            raise NotOurs(f"the window under the pointer ({win32gui.GetWindowText(under)[:50]!r}) isn't the take's")


def open_dialogs(pid, main):
    """The titles of the app's visible top-level windows other than `main` (untitled ones, tooltips and menus, not
    said). A dialog left open is modal: a drag into the view does nothing (02-C's Edit Reference Line, S2's runs 07
    and 08, 2026-11-15), so a drop target that never shows names them. Never raises: it only words an error."""
    try:
        import win32gui
        return [t for h in uia.windows(pid) if h != main and (t := win32gui.GetWindowText(h).strip())]
    except Exception:
        return []


class Mouse:
    """Playwright's page.mouse, in capture-monitor px, as real input. Every call checks the guard (R467); every press
    checks that the take's own app is in front and under the pointer."""

    def __init__(self, guard, pid):
        self.guard, self.pid = guard, pid
        self.next_button = "left"                      # a step's action.button, for its one click (DesktopRunner)
        self.next_clicks = 1                           # a step's action.clicks: 2 is a double-click (05-A)
        self.next_keys = ()                            # a click step's action.modifiers, held through it (06-E)
        self.drag_button = "left"                      # a drag step's action.button (right: Drop Field, 02-C)
        self.drag_keys = ()                            # a drag step's action.modifiers, held through it (02-C)
        self.drop_wiggle_s = 0.0                       # a drag step's action.drop_wiggle_s (02-D): see up()
        self.drop_dwell_s = 0.0                        # a drag step's action.drop_dwell_s (D4, 07-A): see up()
        self.pressed = False                           # the button held by a drag (released on any exit)
        self.held_keys = []                            # the modifiers pressed for it (released after the button)

    def _check(self):
        if self.guard:
            self.guard.check()

    def move(self, x, y, steps=1):
        self._check()
        inputs.move(CAPTURE_MONITOR_X + x, y)

    def down(self, **_):
        self._check()
        ensure_ours(self.pid, inputs.pos())
        for k in self.drag_keys:                       # Control before the press: Tableau reads it as the drag starts
            inputs.key_down(k)
            self.held_keys.append(k)
        inputs.down(self.drag_button)
        self.pressed = self.drag_button

    def up(self, **_):
        if self.pressed and self.drop_dwell_s > 0:    # D4: the pointer still at the drop point, the button held, so
            self.dwell(self.drop_dwell_s)              # Tableau's grey drop preview shows before the release
        if self.pressed and self.drop_wiggle_s > 0:   # 02-D: the drop target takes it only after moves over it
            self.wiggle(self.drop_wiggle_s)
        self.release()                                 # let go first, wherever the drag ended (Fable r2, 1)
        self._check()

    def wiggle(self, seconds, radius=WIGGLE_PX):
        """The real pointer circles `radius` px round where it is for `seconds`, the button still held, then comes
        back to the point (02-D, 2026-11-06): a multi-layer Marks card in Tableau 2026.3 refused a field dropped on a
        layer's Size or Label button after the eased move and a still hold (five tries in the mapping, every height of
        the button, holds of 0.15 to 1.0 s), and took it after a second of small moves over the button. The recording
        doesn't show it: the real pointer is hidden and the drawn one rests at the drop point."""
        x0, y0 = inputs.pos()
        t0 = time.perf_counter()
        while (u := time.perf_counter() - t0) < seconds:
            self._check()
            a = u * 2 * math.pi * WIGGLE_HZ
            inputs.move(x0 + radius * math.cos(a), y0 + radius * math.sin(a))
            time.sleep(1 / 60)
        inputs.move(x0, y0)

    def wheel(self, notches):
        """The wheel turned `notches` where the pointer rests (S-5, a hover step's action.wheel; negative: down the
        list), one notch every WHEEL_GAP_S so the list is seen to move; the guard and the window under the pointer
        checked before each (R467)."""
        one = 1 if notches > 0 else -1
        for i in range(abs(notches)):
            self._check()
            ensure_ours(self.pid, inputs.pos())
            inputs.wheel(one)
            time.sleep(WHEEL_GAP_S)

    def dwell(self, seconds):
        """The button held and the pointer still for `seconds` before a drop (D4, 2026-11-12, module 07): a sheet or
        object dragged onto a dashboard or story canvas lands where Tableau's grey preview shows, which it draws only
        once the pointer rests over a spot; the viewer sees the preview before the release. The guard is checked as it
        waits (R467)."""
        t0 = time.perf_counter()
        while (left := seconds - (time.perf_counter() - t0)) > 0:
            self._check()
            time.sleep(min(0.05, left))

    def release(self, quiet=False):
        """The left button up if a drag still holds it: a failed drag never leaves it down for David's next press.
        The flag clears only once the release is sent (a refused SendInput is tried again on the way out); `quiet`
        (the step's finally) logs a refusal instead of hiding the step's own error (Fable r3, 2)."""
        if self.pressed:
            try:
                inputs.up(self.pressed if self.pressed in ("left", "right") else "left")
                self.pressed = False
            except OSError as e:
                if not quiet:
                    raise
                print(f"[desktop] the {self.pressed} button may still be down: {e}", flush=True)
        while self.held_keys and not self.pressed:     # the modifiers after the button (a copy drop needs Control
            k = self.held_keys[-1]                     # held at the release), never left down for David's keys
            try:
                inputs.key_up(k)
                self.held_keys.pop()
            except OSError as e:
                if not quiet:
                    raise
                print(f"[desktop] {k} may still be down: {e}", flush=True)
                break

    def release_keys(self):
        """The drag's modifiers up with the button still held (G4's cancel, Fable g12 S1): Escape sent under a held
        Control is Ctrl+Esc (the Start menu), under Alt Alt+Esc (the next window), so they go first."""
        while self.held_keys:
            inputs.key_up(self.held_keys[-1])
            self.held_keys.pop()

    def click(self, x, y, **_):
        self.move(x, y)
        ensure_ours(self.pid, inputs.pos())
        button, self.next_button = self.next_button, "left"
        count, self.next_clicks = self.next_clicks, 1
        keys, self.next_keys = self.next_keys, ()
        try:
            inputs.click(button=button, count=count, keys=keys)
        except OSError as e:                   # a refused key-up: release() (each step's end, the take's exit) tries
            self.held_keys.extend(k for k in getattr(e, "keys", ()) if k not in self.held_keys)   # again (Fable S4)
            raise


class Keyboard:
    def __init__(self, guard, pid):
        self.guard, self.pid = guard, pid

    def _check(self):
        if self.guard:
            self.guard.check()
        ensure_ours(self.pid)

    def press(self, key, **_):
        self._check()
        inputs.press(key)

    def type(self, text, delay=45):
        self._check()
        inputs.type_text(text, delay)

    def insert_text(self, text):
        self._check()
        inputs.type_text(text, 0)


class DesktopPage:
    """The few parts of a Playwright page the runner uses, for the take's own app window."""
    main_frame = "main"
    frames = ("main",)

    def __init__(self, pid, hwnd, guard=None, sheet=""):
        self.pid, self.hwnd, self.guard, self.sheet = pid, hwnd, guard, sheet
        self.mouse, self.keyboard = Mouse(guard, pid), Keyboard(guard, pid)

    @property
    def url(self):
        return "tableau://desktop/" + self.sheet.replace(" ", "_")

    def evaluate(self, js, *args):
        if js.strip() == "[innerWidth, innerHeight]":     # the runner's viewport size: the capture monitor (only
            return [FRAME[0], FRAME[1]]                     # this exact call; Fable r1, finding 8)
        raise NotImplementedError(f"a desktop page runs no JavaScript: {js[:60]}")

    def wait_for_timeout(self, ms):
        time.sleep(max(0.0, ms) / 1000)

    def screenshot(self, path, **_):
        grab().save(path)

    def bring_to_front(self):
        tableau.front(self.hwnd, self.pid)

    def is_closed(self):
        import win32gui
        return not win32gui.IsWindow(self.hwnd)

    def reload(self, **_):
        raise NotImplementedError("a desktop take can't reload its app")


class DesktopContext:
    def __init__(self, page):
        self.page = page

    @property
    def pages(self):
        return [self.page]


def grab():
    return ImageGrab.grab(bbox=(CAPTURE_MONITOR_X, 0, CAPTURE_MONITOR_X + FRAME[0], FRAME[1]), all_screens=True)


def pill_px(box):
    """Saturated pixels inside a screen box (x0, y0, x1, y1)."""
    a = np.asarray(ImageGrab.grab(bbox=box, all_screens=True).convert("HSV"), dtype=np.float32) / 255.0
    return int(((a[..., 1] > PILL_SAT) & (a[..., 2] > 0.35)).sum())


class Locator:
    """A control found by UI Automation (or a shelf holding a pill), with the bits of Playwright's locator the runner
    calls. Boxes are capture-monitor px."""

    def __init__(self, page, spec):
        self.page, self.spec = page, spec
        self.pill = spec.startswith("pill=")
        self.uspec = spec[len("pill="):] if self.pill else spec

    def _found(self):
        f = uia.find(self.page.pid, self.uspec)
        if f is None or not self.pill:
            return f
        b = f.box
        return f if pill_px((b[0] + 4, b[1] + 4, b[2] - 4, b[3] - 4)) >= PILL_MIN_PX else None

    def bounding_box(self):
        f = uia.find(self.page.pid, self.uspec)
        if f is None:
            raise RuntimeError(f"not found: {self.spec}")
        x0, y0, x1, y1 = f.box
        return {"x": float(x0 - CAPTURE_MONITOR_X), "y": float(y0), "width": float(x1 - x0), "height": float(y1 - y0)}

    def is_visible(self):
        return self._found() is not None

    def count(self):
        return 1 if self.is_visible() else 0

    def nth(self, i):
        return self

    @property
    def first(self):
        return self

    def wait_for(self, state="visible", timeout=15000):
        end = time.time() + timeout / 1000
        while True:
            seen = self.is_visible()
            if (state == "visible") == seen:
                return
            if time.time() >= end:
                raise TimeoutError(f"{self.spec} not {state} in {timeout / 1000:.0f} s")
            time.sleep(0.1)

    def press(self, key):
        self.page.keyboard.press(key)


def _at(box, target):
    """A target's point in its box (the target's point fractions, the centre by default)."""
    p = target.get("point") or {}
    return box["x"] + box["width"] * p.get("x", 0.5), box["y"] + box["height"] * p.get("y", 0.5)


def _r(p):
    return {"x": round(p[0], 1), "y": round(p[1], 1)}


SUPPORTED = {"click", "drag", "hover", "type", "key", "none"}


def unsupported(step):
    """Why a step can't run in a desktop take, or None. Checked before anything opens (Fable r1, findings 8 to 10):
    a parent-class path that needs a browser would otherwise fail mid-take, or be skipped silently."""
    a, e = step["action"], step["expect"]
    if a["type"] not in SUPPORTED:
        return f"action {a['type']} has no desktop form"
    if a.get("os"):
        return "a Windows dialog click (action.os) isn't built for a desktop take"
    if "wheel_x" in a:                                     # job D1: the browser runner's sideways wheel
        return "action.wheel_x (a browser grid's sideways wheel) has no desktop form: action.wheel scrolls a list"
    if a["type"] == "type" and a.get("html"):
        return "a formatted paste needs a browser"
    if e["kind"] not in ("visible", "hidden", "none"):
        return f"expect {e['kind']} has no desktop form"
    if step.get("only_if"):
        return "only_if isn't built for a desktop take"
    if a.get("button", "left") != "left" and a["type"] not in ("click", "drag"):
        return f"action.button is for a click or a drag, not a {a['type']} (Fable r2, 7)"
    if a.get("modifiers") and a["type"] not in ("drag", "click"):
        return f"action.modifiers is for a drag or a click, not a {a['type']}"
    if a.get("modifiers") and a["type"] == "click":   # 06-E: Ctrl+click (inputs.CLICK_KEYS), one press
        if [k for k in a["modifiers"] if k not in inputs.CLICK_KEYS]:
            return f"a click's modifiers {a['modifiers']} aren't among {list(inputs.CLICK_KEYS)}"
        if a.get("clicks", 1) != 1:
            return "a click with modifiers is a single click (clicks: 1)"
        if a.get("select_all"):
            return "a click with modifiers and select_all would hold the key through Control+A"
    if "wheel" in a:                                       # S-5 (Journey 2, 04-C): a hover that scrolls a list
        if a["type"] != "hover":
            return f"action.wheel is for a hover, not a {a['type']}"
        w = a["wheel"]
        if isinstance(w, bool) or not isinstance(w, int) or w == 0 or abs(w) > inputs.WHEEL_MAX:
            return f"action.wheel {w!r} isn't a whole number from -{inputs.WHEEL_MAX} to {inputs.WHEEL_MAX} (not 0)"
    if a.get("drop_wiggle_s") and a["type"] != "drag":
        return f"action.drop_wiggle_s is for a drag, not a {a['type']}"
    if a.get("drop_dwell_s") and a["type"] != "drag":      # D4 (07-A)
        return f"action.drop_dwell_s is for a drag, not a {a['type']}"
    if a.get("via") and a["type"] != "drag":               # G4 (02-C)
        return f"action.via is for a drag, not a {a['type']}"
    if a.get("via") and not a.get("to"):
        return "a drag with via needs `to` (the drop target found after the pause), not `by`"
    for k in ("drop_find_after_s", "drop_find_timeout_s"):
        if k in a and not a.get("via"):
            return f"action.{k} is for a drag with via"
    if "clicks" in a:
        if a["type"] != "click":
            return f"action.clicks is for a click, not a {a['type']}"
        if a["clicks"] not in (1, 2) or isinstance(a["clicks"], bool):
            return f"action.clicks {a['clicks']!r} isn't 1 or 2"
        if a["clicks"] == 2 and a.get("select_all"):
            return "a double-click with select_all would press Control+A after it"
    bad = [k for k in a.get("modifiers", ()) if k not in ("Control", "Shift", "Alt")]
    if bad:
        return f"action.modifiers {bad} aren't Control, Shift or Alt"
    for t in [a.get("target") or {}, a.get("to") or {}, a.get("via") or {}, e,
              *(m["target"] for m in step.get("marks", []))]:
        loc = t.get("locator")
        if loc and not (loc.startswith("uia=") or loc.startswith("pill=uia=")):
            return f"locator {loc[:40]!r} isn't a uia= or pill= locator"
    return None


class DesktopRunner(Runner):
    """Runner with the app in place of the browser page (see the module's docstring)."""

    def __init__(self, context, page, log, variables, narration_len=None, mark_style=None, take_pages=None, allow=()):
        super().__init__(context, page, log, variables, narration_len, mark_style, take_pages, allow)

    def host(self):
        return "tableau"

    def run_step(self, step):
        """The parent's step, with a right-button click when the action says so (a title's menu, 01-D)."""
        a = step["action"]
        if a["type"] == "drag":                        # 02-C: a right-button drag, a Control drag (copy)
            self.page.mouse.drag_button = a.get("button", "left")
            self.page.mouse.drag_keys = tuple(a.get("modifiers", ()))
            self.page.mouse.drop_wiggle_s = float(a.get("drop_wiggle_s", 0.0))
            self.page.mouse.drop_dwell_s = float(a.get("drop_dwell_s", 0.0))
        elif a.get("button") == "right":
            self.page.mouse.next_button = "right"
        if a["type"] == "click":                       # 05-A: a double-click (the step's one click, two presses)
            self.page.mouse.next_clicks = int(a.get("clicks", 1))
            self.page.mouse.next_keys = tuple(a.get("modifiers", ()))   # 06-E: Ctrl+click
        try:
            return super().run_step(step)
        finally:
            self.page.mouse.next_button = "left"
            self.page.mouse.next_clicks = 1
            self.page.mouse.next_keys = ()
            self.page.mouse.release(quiet=True)        # a drag that raised mid-carry (Fable r2, 1)
            self.page.mouse.drag_button, self.page.mouse.drag_keys = "left", ()
            self.page.mouse.drop_wiggle_s = 0.0
            self.page.mouse.drop_dwell_s = 0.0

    def drag(self, step, ev, t0, cue, click_at):
        """The parent's drag; with action.via, G4's (Journey 2, 02-C): a drag onto a drop target that exists only once
        a drag is under way (Tableau's Analytics pane: Reference Line dragged into the view opens a pop-up of drop
        targets, Table, Pane, Cell, beside the view's corner). The press as the parent's; the carry goes first to
        `via` (found before the press); there the pointer rests drop_find_after_s (0.6 s; the button held, the guard
        checked, so the pop-up draws), then `to` is looked for for up to drop_find_timeout_s (3 s) and the carry goes
        on to it, and drops (dwell and wiggle as any drag). `to` not found: Escape (Tableau cancels the drag, nothing
        dropped), the button let go, TimeoutError (the step fails as a missed expect would).

        The log: the action at the press (in time order) with drag_to_css the via point (the drop isn't known yet),
        via_css and drop_after: true; its box the press and the via point, so the camera frames that strip: put via
        beside where the pop-up opens. Two carries follow, each a cursor_move_start (drag: true) and cursor_arrive;
        the second's arrive (detail drop_css) is the drop the edit reads (plan.beats: the last arrive while
        dragging)."""
        a = step["action"]
        if not a.get("via"):
            return super().drag(step, ev, t0, cue, click_at)
        sid, mouse = step["id"], self.page.mouse
        loc = self.locate(a["target"])
        self.reveal(loc, a["target"])
        box = loc.bounding_box()
        px, py = _at(box, a["target"])
        vx, vy = _at(self.locate(a["via"]).bounding_box(), a["via"])
        cbox = {k: round(v, 1) for k, v in box.items()}
        x0, y0 = min(box["x"], vx - 20), min(box["y"], vy - 20)
        both = {"x": round(x0, 1), "y": round(y0, 1), "width": round(max(box["x"] + box["width"], vx + 20) - x0, 1),
                "height": round(max(box["y"] + box["height"], vy + 20) - y0, 1)}
        wait = cue - (self.log.now() - t0)
        if wait > 0:
            time.sleep(wait)
        kw = {"tab": self.tab(step), "url_host": self.host(), "frame_chain": ["main"], **ev}
        m = min(1.0, max(0.4, 0.35 + math.dist(self.mouse, (px, py)) / 1800))
        self.log.event("cursor_move_start", sid, box=cbox, detail={"from_css": _r(self.mouse), "to_css": _r((px, py))},
                       **kw)
        self.move_mouse(px, py, m)
        self.log.event("cursor_arrive", sid, box=cbox, **kw)
        hold = PAUSE_BEFORE_CLICK
        if click_at is not None:
            hold = max(hold, t0 + click_at + CLICK_AFTER_NAME - self.log.now())
        time.sleep(max(0.0, hold))
        mouse.down()
        t_act = self.log.event("action", sid, box=both, result="ok",
                               detail={"point_css": _r((px, py)), "drag_to_css": _r((vx, vy)), "via_css": _r((vx, vy)),
                                       "drop_after": True}, **kw)
        self.log.event("cursor_move_start", sid, box=both,
                       detail={"from_css": _r((px, py)), "to_css": _r((vx, vy)), "drag": True, "via": True}, **kw)
        self.move_mouse(vx, vy, min(1.6, max(0.8, 0.5 + math.dist((px, py), (vx, vy)) / 900)))
        self.log.event("cursor_arrive", sid, detail={"via": True}, **kw)
        mouse.dwell(float(a.get("drop_find_after_s", DROP_FIND_AFTER_S)))
        dloc = self.find_after(a["to"], float(a.get("drop_find_timeout_s", DROP_FIND_TIMEOUT_S)))
        if dloc is None:
            try:
                mouse.release_keys()                   # Control or Alt up first: Escape alone (Fable g12, S1)
                self.page.keyboard.press("Escape")     # Tableau drops nothing on Escape with the button held
            finally:
                mouse.release()                        # the button never left down (and the drag's modifiers)
            dlg = open_dialogs(self.page.pid, getattr(self.page, "hwnd", None))
            raise TimeoutError(f"drop target {a['to']['locator']} didn't show in "
                               f"{float(a.get('drop_find_timeout_s', DROP_FIND_TIMEOUT_S)):g} s after the pause at via "
                               f"(the drag cancelled with Escape, nothing dropped)"
                               + (f"; Tableau also has {', '.join(map(repr, dlg))} open (a dialog left open is "
                                  "modal and the drag does nothing: close it in a step before)" if dlg else ""))
        tx, ty = _at(dloc.bounding_box(), a["to"])
        self.log.event("cursor_move_start", sid, box=both,
                       detail={"from_css": _r((vx, vy)), "to_css": _r((tx, ty)), "drag": True}, **kw)
        self.move_mouse(tx, ty, min(1.0, max(0.4, 0.35 + math.dist((vx, vy), (tx, ty)) / 900)))
        self.log.event("cursor_arrive", sid, detail={"drop_css": _r((tx, ty))}, **kw)
        time.sleep(0.15)                               # as the parent's: the target settles before the release
        mouse.up()
        return t_act

    def find_after(self, target, timeout_s):
        """`target` (its locator, then its fallbacks) polled until found or timeout_s pass; the guard checked each
        poll (R467: the button is held). None if never found."""
        end = time.perf_counter() + timeout_s
        while True:
            self.page.mouse._check()
            for sel in [target["locator"], *target.get("fallback", [])]:
                loc = self.find(target.get("frame", "main"), sel)
                if loc is not None:
                    return loc
            if time.perf_counter() >= end:
                return None
            time.sleep(0.1)

    def tab_name(self, page):
        return "tableau"

    def frames(self, frame):
        return ["main"]

    def find(self, frame, sel):
        loc = Locator(self.page, self.sub(sel))
        return loc if loc.is_visible() else None

    def reveal(self, loc, target):
        """A control off screen (a Data pane field below the fold) would need a scroll: none in 01-B, so it stops."""
        f = uia.find(self.page.pid, loc.uspec)
        if f is None or not f.visible():
            raise RuntimeError(f"{loc.spec} is not on screen (scrolling to it isn't built)")

    def expect(self, step):
        """The parent's; before it, a hover step's wheel (S-5, Journey 2 04-C): the hover has put the pointer on the
        target (a Data pane field, a list), the wheel turns action.wheel notches there (negative: down the list), and
        the step's expect, a control further along the list, is waited for as for any step. Logged as scroll_start
        and scroll_end (the wheel's point and notches), which the edit doesn't read for a desktop take: the pointer
        rests and the list moves under it."""
        a = step["action"]
        if a["type"] == "hover" and a.get("wheel"):
            kw = {"tab": self.tab(step), "url_host": self.host(), "action": "hover",
                  "line_id": step["narration"]["line_id"]}
            self.log.event("scroll_start", step["id"], detail={"wheel": a["wheel"], "at_css": _r(self.mouse)}, **kw)
            self.page.mouse.wheel(int(a["wheel"]))
            time.sleep(WHEEL_SETTLE_S)
            self.log.event("scroll_end", step["id"], detail={"wheel": a["wheel"]}, **kw)
        return super().expect(step)

    def front(self):
        if not tableau.front(self.page.hwnd, self.page.pid):     # the parent swallows this; here it stops the take
            raise NotOurs("the take's Tableau couldn't be brought to the front")

    def frame_text(self, frame):
        raise NotImplementedError("text_in_frame has no desktop form yet")

    def _expect(self, step):
        e = step["expect"]
        timeout = e.get("timeout_s", 15)
        if e["kind"] in ("visible", "hidden"):
            if self.wait_state("main", e["locator"], e["kind"], timeout) is None:
                raise TimeoutError(f"{e['locator']} not {e['kind']} in {timeout} s")
        elif e["kind"] != "none":
            raise NotImplementedError(f"expect {e['kind']} has no desktop form yet")
        return self.log.event("expect_met", step["id"], url_host=self.host(), result="ok",
                              detail={"kind": e["kind"], "path": "/" + self.page.sheet})

    def measure_marks(self, step):
        """Each mark on a control (a uia locator) logged with its box, as the browser runner logs a page mark's."""
        for i, mk in enumerate(step.get("marks", [])):
            t = mk["target"]
            if "locator" not in t:
                continue
            f = uia.find(self.page.pid, self.sub(t["locator"]).removeprefix("pill="))
            box = None
            if f is not None and f.visible():
                x0, y0, x1, y1 = f.box
                box = {"x": float(x0 - CAPTURE_MONITOR_X), "y": float(y0), "width": float(x1 - x0),
                       "height": float(y1 - y0)}
            self.log.event("text_box", step["id"], tab="tableau", url_host=self.host(), box=box,
                           frame_chain=["main"], result="ok" if box else "fail",
                           detail={"mark": i, "kind": mk["kind"], "locator": t["locator"]})
