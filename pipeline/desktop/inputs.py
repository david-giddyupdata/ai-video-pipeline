"""Real mouse and keyboard for a desktop app's take (R467), and a guard that notices input the take didn't send.

Every move, press and key goes through SendInput, so the app sees what a person's hand would do (a drag to a Tableau
shelf needs it: nothing short of real input starts one). Coordinates are screen px; every monitor is at 100% (SPEC
§9), and the process is per-monitor DPI aware so nothing is rescaled.

Guard: low-level mouse and keyboard hooks on their own thread count every event that Windows doesn't flag as
injected, i.e. a person's hand. The take checks `tripped` as it moves and stops when it is set (R467: nobody touches
the machine during a desktop take).
"""
import ctypes
import threading
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)       # per-monitor aware: screen px everywhere
except OSError:
    pass

INPUT_MOUSE, INPUT_KEYBOARD = 0, 1
MOVE, LEFTDOWN, LEFTUP, ABSOLUTE, VIRTUALDESK = 0x0001, 0x0002, 0x0004, 0x8000, 0x4000
KEYUP, UNICODE, EXTENDED = 0x0002, 0x0004, 0x0001
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN, SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 76, 77, 78, 79
PRESS_SETTLE_S = 0.06          # a press or release settles before the next move (Qt's drag starts on the moves after)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT


def _send(*inputs):
    arr = (INPUT * len(inputs))(*inputs)
    if user32.SendInput(len(inputs), arr, ctypes.sizeof(INPUT)) != len(inputs):
        raise OSError(f"SendInput refused ({ctypes.get_last_error()}): a window of higher integrity in front?")


def _mouse(flags, dx=0, dy=0):
    return INPUT(type=INPUT_MOUSE, u=_INPUTUNION(mi=MOUSEINPUT(dx=dx, dy=dy, mouseData=0, dwFlags=flags, time=0,
                                                              dwExtraInfo=0)))


def pos():
    p = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def move(x, y):
    """The pointer to screen px (x, y), as a real move (WM_MOUSEMOVE, drag tracking)."""
    vx, vy = user32.GetSystemMetrics(SM_XVIRTUALSCREEN), user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    vw, vh = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN), user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    x, y = int(round(x)), int(round(y))
    nx = int(round((x - vx) * 65535 / (vw - 1)))
    ny = int(round((y - vy) * 65535 / (vh - 1)))
    _send(_mouse(MOVE | ABSOLUTE | VIRTUALDESK, nx, ny))
    if pos() != (x, y):                         # the 0..65535 grid can land a pixel off: put it exactly there
        user32.SetCursorPos(x, y)


RIGHTDOWN, RIGHTUP = 0x0008, 0x0010


def down(button="left"):
    """A button pressed and held (a drag's start). button "right": Tableau's right-button drag, which asks how to drop
    a measure (the Drop Field dialog, 02-C)."""
    _send(_mouse(RIGHTDOWN if button == "right" else LEFTDOWN))
    time.sleep(PRESS_SETTLE_S)


def up(button="left"):
    _send(_mouse(RIGHTUP if button == "right" else LEFTUP))
    time.sleep(PRESS_SETTLE_S)


WHEEL = 0x0800                 # MOUSEEVENTF_WHEEL
WHEEL_DELTA = 120              # one notch
WHEEL_MAX = 30                 # notches in one call (a Data pane of 40 fields is 5 or 6)


def wheel(notches):
    """The mouse wheel turned `notches` where the pointer is (S-5, Journey 2 04-C: a data source with two tables lists
    more fields than the Data pane shows). Positive turns it away from the hand (the list moves down: up the list),
    negative towards it (down the list), as Windows counts it. One notch is one event, so the caller can check the
    guard and pause between notches."""
    if isinstance(notches, bool) or not isinstance(notches, int) or notches == 0 or abs(notches) > WHEEL_MAX:
        raise ValueError(f"wheel notches {notches!r}: a whole number from -{WHEEL_MAX} to {WHEEL_MAX}, not 0")
    data = (WHEEL_DELTA if notches > 0 else -WHEEL_DELTA) & 0xFFFFFFFF      # mouseData is a DWORD holding a signed delta
    for _ in range(abs(notches)):
        _send(INPUT(type=INPUT_MOUSE, u=_INPUTUNION(mi=MOUSEINPUT(dx=0, dy=0, mouseData=data, dwFlags=WHEEL, time=0,
                                                                  dwExtraInfo=0))))
    time.sleep(PRESS_SETTLE_S)


def key_down(name):
    """A modifier held through a drag (Control: Tableau copies the pill instead of moving it, 02-C). VK's names."""
    _send(_key(VK[name]))
    time.sleep(0.05)


def key_up(name):
    _send(_key(VK[name], True))
    time.sleep(0.05)


DOUBLE_GAP_S = 0.08           # between a double-click's two presses: well inside Windows' double-click time (500 ms)


CLICK_KEYS = ("Control", "Shift", "Alt")   # 06-E: a click with a key held (Ctrl+click adds a mark to the selection);
                                         # D3 (07-A): Alt+click shows or hides a Show/Hide button's objects in
                                         # authoring mode. Alt goes down before the press and up after the release,
                                         # so Windows never sees a lone Alt tap (which would focus the menu bar)


def click(x=None, y=None, button="left", count=1, keys=()):
    """A click where the pointer is (or at x, y). count 2: a double-click (05-A: Tableau's Data pane field double-
    clicked into the view). The pointer doesn't move between the presses, and the gap is far inside the system's
    double-click time (GetDoubleClickTime), so Windows pairs them. keys: modifiers held through a single click (06-E:
    Control adds each bin to the selection), pressed before the button and let go after it, also when the press
    raises, in reverse order (never left down for David's next key)."""
    if count not in (1, 2):                    # checked before the pointer moves (Fable's review, 1)
        raise ValueError(f"click count {count!r}: 1 or 2")
    keys = tuple(keys)
    bad = [k for k in keys if k not in CLICK_KEYS]
    if bad or len(set(keys)) != len(keys):
        raise ValueError(f"click keys {keys!r}: each of {CLICK_KEYS} at most once")
    if keys and count != 1:
        raise ValueError("a click with keys held is a single click (a Ctrl+double-click isn't built)")
    if count == 2 and DOUBLE_GAP_S * 1000 >= user32.GetDoubleClickTime():
        raise OSError(f"the double-click time ({user32.GetDoubleClickTime()} ms) is shorter than the gap")
    if x is not None:
        move(x, y)
    down_, up_ = (RIGHTDOWN, RIGHTUP) if button == "right" else (LEFTDOWN, LEFTUP)
    held = []
    try:
        for k in keys:
            held.append(k)                     # before the press (Fable S4): an interrupt inside key_down still lets
            key_down(k)                        # it go; a key-up for a key that never went down is harmless
        for i in range(count):
            if i:
                time.sleep(DOUBLE_GAP_S)
            _send(_mouse(down_), _mouse(up_))
        time.sleep(PRESS_SETTLE_S)
    finally:
        errors, stop = [], None
        for k in reversed(held):               # each key tried even if one release is refused or interrupted
            try:
                key_up(k)
            except OSError as e:
                errors.append(f"{k}: {e}")
            except BaseException as e:         # noqa: BLE001 (Ctrl+C mid-release: the next key still goes up)
                stop = stop or e
                errors.append(f"{k}: interrupted")
        if stop:
            raise stop
        if errors:
            err = OSError(f"modifier may still be down: {'; '.join(errors)}")
            err.keys = [e.split(":")[0] for e in errors]
            raise err


VK = {"Control": 0x11, "Shift": 0x10, "Alt": 0x12, "Enter": 0x0D, "Escape": 0x1B, "Tab": 0x09, "Backspace": 0x08,
      "Delete": 0x2E, "Home": 0x24, "End": 0x23, "ArrowLeft": 0x25, "ArrowUp": 0x26, "ArrowRight": 0x27,
      "ArrowDown": 0x28, "Space": 0x20, "F5": 0x74,
      "NumpadAdd": 0x6B, "NumpadSubtract": 0x6D}   # 05-A: Ctrl+NumpadAdd zooms the calc editor's formula text
EXTENDED_KEYS = {0x2E, 0x24, 0x23, 0x25, 0x26, 0x27, 0x28}


def _key(vk, up_=False):
    flags = (KEYUP if up_ else 0) | (EXTENDED if vk in EXTENDED_KEYS else 0)
    return INPUT(type=INPUT_KEYBOARD, u=_INPUTUNION(ki=KEYBDINPUT(wVk=vk, wScan=0, dwFlags=flags, time=0,
                                                                  dwExtraInfo=0)))


user32.VkKeyScanW.argtypes = (wintypes.WCHAR,)
user32.VkKeyScanW.restype = ctypes.c_short


def press(combo):
    """'Control+S', 'Enter', 'Escape', 'a': Playwright's names. A lone character is typed as itself (Unicode); a
    character with modifiers uses the layout's own key for it (VkKeyScanW), never its code point as a key code, which
    maps '[' to the Windows key and '.' to Delete (Fable r1, finding 3)."""
    parts = combo.split("+") if combo != "+" else ["+"]
    if len(parts) == 1 and len(parts[0]) == 1:
        type_text(parts[0], 0)
        return
    keys = []
    for k in parts:
        if k in VK:
            keys.append(VK[k])
        elif len(k) == 1 and k.isalnum() and k.isascii():
            keys.append(ord(k.upper()))
        elif len(k) == 1:
            vk = user32.VkKeyScanW(k)
            if vk == -1 or (vk >> 8) & 0xFF:          # no key, or one that needs Shift/Ctrl/Alt of its own
                raise ValueError(f"key {k!r} has no plain key on this layout")
            keys.append(vk & 0xFF)
        else:
            raise ValueError(f"key {k!r} is not mapped")
    _send(*[_key(v) for v in keys], *[_key(v, True) for v in reversed(keys)])
    time.sleep(0.05)


def type_text(text, delay_ms=45):
    """Each character as a Unicode key press (layout-independent)."""
    for ch in text:
        if ch == "\n":
            press("Enter")
        else:
            code = ord(ch)
            _send(INPUT(type=INPUT_KEYBOARD, u=_INPUTUNION(ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=UNICODE,
                                                                         time=0, dwExtraInfo=0))),
                  INPUT(type=INPUT_KEYBOARD, u=_INPUTUNION(ki=KEYBDINPUT(wVk=0, wScan=code, dwFlags=UNICODE | KEYUP,
                                                                         time=0, dwExtraInfo=0))))
        time.sleep(delay_ms / 1000)


# -- the hidden pointer ------------------------------------------------------------------------------------------
class HiddenCursor:
    """R467: the real pointer works on the capture monitor but never shows in the recording. OBS's cursor capture off
    doesn't keep it out (tj1b take01 recorded the arrow and Tableau's drag cursor; GOTCHAS, p5_take01/02), so the
    system cursor is hidden for the recording through the Magnification API, which hides every cursor (Tableau's own
    drag cursors too) for as long as this process holds it; it shows again on exit, or if the process dies."""

    def __enter__(self):
        self.mag = ctypes.WinDLL("Magnification.dll")
        self.mag.MagInitialize.restype = wintypes.BOOL
        self.mag.MagShowSystemCursor.argtypes = (wintypes.BOOL,)
        if not self.mag.MagInitialize():
            raise OSError("MagInitialize failed: the pointer can't be hidden")
        self.mag.MagShowSystemCursor(False)
        return self

    def __exit__(self, *exc):
        self.mag.MagShowSystemCursor(True)
        self.mag.MagUninitialize()


# -- the guard ---------------------------------------------------------------------------------------------------
WH_KEYBOARD_LL, WH_MOUSE_LL, WM_QUIT = 13, 14, 0x0012
LLKHF_INJECTED, LLMHF_INJECTED = 0x10, 0x01
LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
user32.SetWindowsHookExW.argtypes = (ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD)
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.CallNextHookEx.argtypes = (ctypes.c_void_p, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
user32.CallNextHookEx.restype = LRESULT
user32.UnhookWindowsHookEx.argtypes = (ctypes.c_void_p,)
user32.PostThreadMessageW.argtypes = (wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
kernel32.GetModuleHandleW.restype = wintypes.HMODULE


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class ForeignInput(RuntimeError):
    """Someone touched the mouse or keyboard during a desktop take (R467)."""


class Guard:
    def __init__(self):
        self.events = []                  # (time, "mouse"|"key", detail) of input not flagged as injected
        self._thread = None
        self._tid = None
        self._ready = threading.Event()

    @property
    def tripped(self):
        return bool(self.events)

    def check(self):
        if self.events:
            t, kind, what = self.events[0]
            raise ForeignInput(f"{kind} input the take didn't send ({what}); R467: nobody touches the machine")

    def _run(self):
        self._tid = kernel32.GetCurrentThreadId()

        def on_mouse(n, wp, lp):
            if n == 0:
                info = ctypes.cast(lp, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                if not info.flags & LLMHF_INJECTED:
                    self.events.append((time.time(), "mouse", f"message {wp:#x} at ({info.pt.x}, {info.pt.y})"))
            return user32.CallNextHookEx(None, n, wp, lp)

        def on_key(n, wp, lp):
            if n == 0:
                info = ctypes.cast(lp, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                if not info.flags & LLKHF_INJECTED:
                    self.events.append((time.time(), "key", f"vk {info.vkCode:#x}"))
            return user32.CallNextHookEx(None, n, wp, lp)

        self._procs = (HOOKPROC(on_mouse), HOOKPROC(on_key))   # kept alive while hooked
        mod = kernel32.GetModuleHandleW(None)
        hooks = [user32.SetWindowsHookExW(WH_MOUSE_LL, self._procs[0], mod, 0),
                 user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._procs[1], mod, 0)]
        self.hooked = all(hooks)                       # a refused hook would read as "nobody touched it" (r1, 7)
        self._ready.set()
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            pass
        for h in hooks:
            if h:
                user32.UnhookWindowsHookEx(h)

    def start(self):
        self.hooked = False
        self._thread = threading.Thread(target=self._run, daemon=True, name="input-guard")
        self._thread.start()
        self._ready.wait(5)
        if not self.hooked:
            self.stop()
            raise OSError("the input guard's hooks were refused: a take can't tell a hand from its own input (R467)")
        return self

    def stop(self):
        if self._tid:
            user32.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
            self._thread.join(2)
