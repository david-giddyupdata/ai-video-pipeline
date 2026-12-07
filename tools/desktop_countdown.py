"""R485: the countdown on the main monitor before and during hands-off desktop work.

    python tools/desktop_countdown.py [--dir=<status folder>]   # what desktop_status.py warn and busy start (detached)
    python tools/desktop_countdown.py --dry [--dir=...]         # print the labels over a sample stretch and the window's
                                                                # place; creates no window
    python tools/desktop_countdown.py --snapshot=<out.png>      # draw one frame off screen into a PNG; no window
    python tools/desktop_countdown.py --hidden-check=SECONDS    # run the window's loop that long, never shown
    python tools/desktop_countdown.py --demo=SECONDS            # SHOWS the countdown (SECONDS of "Counting down",
                                                                # then SECONDS of "Working"): for David's look only

A borderless window on the main (primary) monitor, always on top, click-through and never focused (WS_EX_LAYERED,
WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE; HTTRANSPARENT; MA_NOACTIVATE), its background a colour key so
only the plate shows: the house panel's brown with a gold rule, the big line in cream, a smaller line in gold. It
pulses gently (opacity 0.80 to 0.96 over 2.4 s). "Counting down to work: 0:59" ticks to the stretch's start, then
"Working: 1:59" counts down to its estimated end; past the end, while still busy, "Still working". It reads
desktop_status.py's files four times a second and closes when the desktop is free, held by David, or the record goes
stale. It never draws outside the primary monitor and refuses to open if its place would touch another monitor (the
capture monitor at x 1920 and up is recorded). One copy at a time (a named mutex).
"""
import ctypes
import json
import math
import sys
import time
from ctypes import wintypes as W
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desktop_status as ds  # noqa: E402

try:
    sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
    from pipeline.config import CAPTURE_MONITOR_X  # noqa: E402  (the recorded right-hand monitor)
except Exception:                                 # pipeline/config.py's value, if it can't be imported
    CAPTURE_MONITOR_X = 1920

# ---- the look (the house panel: giddyup.tokens.json, variant dark) ----
BROWN, GOLD, CREAM = (0x43, 0x26, 0x13), (0xE4, 0xC4, 0x93), (0xF8, 0xF6, 0xF3)
KEY = (0x01, 0x02, 0x01)            # the transparent colour key: never drawn on the plate
BIG_PX, SMALL_PX = 88, 40
FONT_BIG, FONT_SMALL = "Segoe UI Semibold", "Segoe UI"
PAD_X, PAD_Y, GAP = 56, 26, 6
RADIUS, RULE_PX = 40, 3
TOP_FRAC = 0.10                     # the plate's top at this fraction of the monitor's height
ALPHA_LO, ALPHA_HI, PULSE_S = 0.80, 0.96, 2.4
POLL_S, TICK_MS = 0.25, 50
ERR_GRACE_S = 2.0                   # read errors or a bad record this long in a row close the plate
MAX_LIFE_S = 8 * 3600               # never longer than this, whatever the files say
SAMPLES = ["Counting down to work: 0:59", "Working: 59:59", "Working: 1:59:59", "Still working"]
SMALL_SAMPLE = "Recording 02-B's take: hands off the mouse and keyboard from 10:45"   # longer ones end in "..."


@dataclass
class Frame:
    phase: str          # countdown, working, over
    big: str
    small: str


def fmt(secs):
    secs = max(0, int(secs))
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def frame(rec, held, now):
    """What the window shows at `now` for status record `rec` (desktop_status.py's), or None: gone. A record
    missing its times raises (KeyError, ValueError); Tracker counts that as a read error."""
    if held or not rec or rec.get("state") not in ("warning", "busy"):
        return None
    what = rec.get("what") or "hands-off work"
    until = ds._ts(rec["until"])
    if rec["state"] == "warning":
        start = ds._ts(rec["start_at"])
        left = math.ceil((start - now).total_seconds())
        if left > 0:
            return Frame("countdown", f"Counting down to work: {fmt(left)}",
                         f"{what}: hands off the mouse and keyboard from {start:%H:%M}")
        if now >= until or now > start + timedelta(minutes=ds.WARN_STALE_MIN):
            return None
        return Frame("working", f"Working: {fmt(math.ceil((until - now).total_seconds()))}",
                     f"{what}: hands off until about {until:%H:%M}")
    left = math.ceil((until - now).total_seconds())
    if left > 0:
        return Frame("working", f"Working: {fmt(left)}", f"{what}: hands off until about {until:%H:%M}")
    if now > until + timedelta(minutes=ds.STALE_MIN):
        return None
    return Frame("over", "Still working", f"{what}: past its estimate, nearly done")


def pulse(t):
    """The window's opacity at t seconds: a slow, gentle breath."""
    return ALPHA_LO + (ALPHA_HI - ALPHA_LO) * (0.5 + 0.5 * math.cos(2 * math.pi * t / PULSE_S))


@dataclass
class Mon:
    left: int
    top: int
    right: int
    bottom: int
    primary: bool


def is_capture(m):
    return m.left == CAPTURE_MONITOR_X and m.top == 0


def place(mons, w, h, top_frac=TOP_FRAC):
    """The window's (x, y, w, h): centred on the primary monitor near its top. Raises ValueError if the primary is
    the capture monitor (pipeline.config.CAPTURE_MONITOR_X, recorded), or if the window would leave the primary
    monitor or touch any other."""
    prim = next((m for m in mons if m.primary), None) or Mon(0, 0, 1920, 1080, True)
    if is_capture(prim):
        raise ValueError(f"the primary monitor {prim} is the capture monitor (x {CAPTURE_MONITOR_X}): never draw there")
    mw, mh = prim.right - prim.left, prim.bottom - prim.top
    w, h = min(w, mw - 40), min(h, mh - 40)
    x, y = prim.left + (mw - w) // 2, prim.top + int(mh * top_frac)
    if not (prim.left <= x and x + w <= prim.right and prim.top <= y and y + h <= prim.bottom):
        raise ValueError(f"the window ({x}, {y}, {w}, {h}) leaves the primary monitor {prim}")
    for m in mons:
        if m is not prim and x < m.right and m.left < x + w and y < m.bottom and m.top < y + h:
            raise ValueError(f"the window ({x}, {y}, {w}, {h}) touches another monitor {m}")
    return x, y, w, h


# ---- Win32 through ctypes ----
user32, gdi32, kernel32 = (ctypes.WinDLL(n, use_last_error=True) for n in ("user32", "gdi32", "kernel32"))
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
MONITORENUMPROC = ctypes.WINFUNCTYPE(W.BOOL, W.HMONITOR, W.HDC, ctypes.POINTER(W.RECT), W.LPARAM)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [("cbSize", W.UINT), ("style", W.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", W.HINSTANCE), ("hIcon", W.HICON), ("hCursor", W.HANDLE),
                ("hbrBackground", W.HBRUSH), ("lpszMenuName", W.LPCWSTR), ("lpszClassName", W.LPCWSTR),
                ("hIconSm", W.HICON)]


class PAINTSTRUCT(ctypes.Structure):
    _fields_ = [("hdc", W.HDC), ("fErase", W.BOOL), ("rcPaint", W.RECT), ("fRestore", W.BOOL),
                ("fIncUpdate", W.BOOL), ("rgbReserved", ctypes.c_byte * 32)]


class MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", W.DWORD), ("rcMonitor", W.RECT), ("rcWork", W.RECT), ("dwFlags", W.DWORD)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG), ("biPlanes", W.WORD),
                ("biBitCount", W.WORD), ("biCompression", W.DWORD), ("biSizeImage", W.DWORD),
                ("biXPelsPerMeter", W.LONG), ("biYPelsPerMeter", W.LONG), ("biClrUsed", W.DWORD),
                ("biClrImportant", W.DWORD)]


def _sig(dll, name, res, *args):
    f = getattr(dll, name)
    f.restype, f.argtypes = res, list(args)
    return f


_sig(user32, "DefWindowProcW", LRESULT, W.HWND, W.UINT, W.WPARAM, W.LPARAM)
_sig(user32, "RegisterClassExW", W.ATOM, ctypes.POINTER(WNDCLASSEXW))
_sig(user32, "CreateWindowExW", W.HWND, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, ctypes.c_int, ctypes.c_int,
     ctypes.c_int, ctypes.c_int, W.HWND, W.HMENU, W.HINSTANCE, W.LPVOID)
_sig(user32, "DestroyWindow", W.BOOL, W.HWND)
_sig(user32, "SetWindowPos", W.BOOL, W.HWND, W.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.UINT)
_sig(user32, "SetLayeredWindowAttributes", W.BOOL, W.HWND, W.COLORREF, W.BYTE, W.DWORD)
_sig(user32, "SetTimer", ctypes.c_size_t, W.HWND, ctypes.c_size_t, W.UINT, ctypes.c_void_p)
_sig(user32, "KillTimer", W.BOOL, W.HWND, ctypes.c_size_t)
_sig(user32, "GetMessageW", W.BOOL, ctypes.POINTER(W.MSG), W.HWND, W.UINT, W.UINT)
_sig(user32, "TranslateMessage", W.BOOL, ctypes.POINTER(W.MSG))
_sig(user32, "DispatchMessageW", LRESULT, ctypes.POINTER(W.MSG))
_sig(user32, "PostQuitMessage", None, ctypes.c_int)
_sig(user32, "BeginPaint", W.HDC, W.HWND, ctypes.POINTER(PAINTSTRUCT))
_sig(user32, "EndPaint", W.BOOL, W.HWND, ctypes.POINTER(PAINTSTRUCT))
_sig(user32, "InvalidateRect", W.BOOL, W.HWND, ctypes.c_void_p, W.BOOL)
_sig(user32, "FillRect", ctypes.c_int, W.HDC, ctypes.POINTER(W.RECT), W.HBRUSH)
_sig(user32, "DrawTextW", ctypes.c_int, W.HDC, W.LPCWSTR, ctypes.c_int, ctypes.POINTER(W.RECT), W.UINT)
_sig(user32, "EnumDisplayMonitors", W.BOOL, W.HDC, ctypes.c_void_p, MONITORENUMPROC, W.LPARAM)
_sig(user32, "GetMonitorInfoW", W.BOOL, W.HMONITOR, ctypes.POINTER(MONITORINFO))
_sig(gdi32, "CreateCompatibleDC", W.HDC, W.HDC)
_sig(gdi32, "CreateCompatibleBitmap", W.HBITMAP, W.HDC, ctypes.c_int, ctypes.c_int)
_sig(gdi32, "CreateDIBSection", W.HBITMAP, W.HDC, ctypes.c_void_p, W.UINT, ctypes.POINTER(ctypes.c_void_p),
     W.HANDLE, W.DWORD)
_sig(gdi32, "SelectObject", W.HGDIOBJ, W.HDC, W.HGDIOBJ)
_sig(gdi32, "DeleteObject", W.BOOL, W.HGDIOBJ)
_sig(gdi32, "DeleteDC", W.BOOL, W.HDC)
_sig(gdi32, "CreateSolidBrush", W.HBRUSH, W.COLORREF)
_sig(gdi32, "CreatePen", W.HPEN, ctypes.c_int, ctypes.c_int, W.COLORREF)
_sig(gdi32, "RoundRect", W.BOOL, W.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
     ctypes.c_int)
_sig(gdi32, "SetBkMode", ctypes.c_int, W.HDC, ctypes.c_int)
_sig(gdi32, "SetTextColor", W.COLORREF, W.HDC, W.COLORREF)
_sig(gdi32, "CreateFontW", W.HFONT, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.DWORD,
     W.DWORD, W.DWORD, W.DWORD, W.DWORD, W.DWORD, W.DWORD, W.DWORD, W.LPCWSTR)
_sig(gdi32, "GetTextExtentPoint32W", W.BOOL, W.HDC, W.LPCWSTR, ctypes.c_int, ctypes.POINTER(W.SIZE))
_sig(gdi32, "BitBlt", W.BOOL, W.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, W.HDC, ctypes.c_int,
     ctypes.c_int, W.DWORD)
_sig(gdi32, "GdiFlush", W.BOOL)
_sig(user32, "GetWindowLongPtrW", ctypes.c_ssize_t, W.HWND, ctypes.c_int)
_sig(user32, "IsWindowVisible", W.BOOL, W.HWND)
_sig(kernel32, "GetModuleHandleW", W.HMODULE, W.LPCWSTR)
_sig(kernel32, "CreateMutexW", W.HANDLE, ctypes.c_void_p, W.BOOL, W.LPCWSTR)
_sig(kernel32, "WaitForSingleObject", W.DWORD, W.HANDLE, W.DWORD)
_sig(kernel32, "ReleaseMutex", W.BOOL, W.HANDLE)

WS_POPUP = 0x80000000
WS_EX_TOPMOST, WS_EX_TRANSPARENT, WS_EX_TOOLWINDOW = 0x8, 0x20, 0x80
WS_EX_LAYERED, WS_EX_NOACTIVATE = 0x80000, 0x08000000
EX_STYLE = WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST
HWND_TOPMOST = W.HWND(-1)
SWP_NOSIZE, SWP_NOMOVE, SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x1, 0x2, 0x10, 0x40
LWA_COLORKEY, LWA_ALPHA = 0x1, 0x2
WM_DESTROY, WM_PAINT, WM_ERASEBKGND, WM_NCHITTEST, WM_MOUSEACTIVATE, WM_TIMER = 0x2, 0xF, 0x14, 0x84, 0x21, 0x113
HTTRANSPARENT, MA_NOACTIVATE = -1, 3
DT_CENTER, DT_VCENTER, DT_SINGLELINE, DT_NOPREFIX, DT_END_ELLIPSIS = 0x1, 0x4, 0x20, 0x800, 0x8000
ANTIALIASED_QUALITY, FW_NORMAL, FW_SEMIBOLD = 4, 400, 600
SRCCOPY, TRANSPARENT_BK, PS_SOLID = 0x00CC0020, 1, 0
WAIT_OBJECT_0, WAIT_ABANDONED, MUTEX_WAIT_MS = 0x0, 0x80, 1500
CLASS_NAME, MUTEX_NAME = "AIDV_DesktopCountdown", "Local\\AIDV_desktop_countdown_R485"


def _rgb(c):
    return c[0] | (c[1] << 8) | (c[2] << 16)


def dpi_aware():
    """Physical pixels on every monitor, so the rectangle checks mean what they say."""
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))     # per monitor v2
    except (AttributeError, OSError):
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError, OSError):
            pass


def monitors():
    out = []

    def cb(hmon, _hdc, _rect, _lp):
        mi = MONITORINFO()
        mi.cbSize = ctypes.sizeof(MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            r = mi.rcMonitor
            out.append(Mon(r.left, r.top, r.right, r.bottom, bool(mi.dwFlags & 1)))
        return True

    user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(cb), 0)
    return out


class Painter:
    """The fonts and the plate's size; draws a Frame into any device context."""

    def __init__(self):
        self.big = gdi32.CreateFontW(-BIG_PX, 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, 1, 0, 0, ANTIALIASED_QUALITY, 0, FONT_BIG)
        self.small = gdi32.CreateFontW(-SMALL_PX, 0, 0, 0, FW_NORMAL, 0, 0, 0, 1, 0, 0, ANTIALIASED_QUALITY, 0,
                                       FONT_SMALL)
        dc = gdi32.CreateCompatibleDC(None)
        try:
            self.big_w, self.big_h = self._measure(dc, self.big, SAMPLES)
            self.small_w, self.small_h = self._measure(dc, self.small, [SMALL_SAMPLE])
        finally:
            gdi32.DeleteDC(dc)
        self.w = max(self.big_w, self.small_w) + 2 * PAD_X
        self.h = PAD_Y + self.big_h + GAP + self.small_h + PAD_Y

    @staticmethod
    def _measure(dc, font, texts):
        old = gdi32.SelectObject(dc, font)
        w = h = 0
        for t in texts:
            sz = W.SIZE()
            gdi32.GetTextExtentPoint32W(dc, t, len(t), ctypes.byref(sz))
            w, h = max(w, sz.cx), max(h, sz.cy)
        gdi32.SelectObject(dc, old)
        return w, h

    def draw(self, dc, w, h, fr):
        br = gdi32.CreateSolidBrush(_rgb(KEY))
        user32.FillRect(dc, ctypes.byref(W.RECT(0, 0, w, h)), br)
        gdi32.DeleteObject(br)
        pen, brush = gdi32.CreatePen(PS_SOLID, RULE_PX, _rgb(GOLD)), gdi32.CreateSolidBrush(_rgb(BROWN))
        op, ob = gdi32.SelectObject(dc, pen), gdi32.SelectObject(dc, brush)
        gdi32.RoundRect(dc, RULE_PX // 2, RULE_PX // 2, w - RULE_PX // 2, h - RULE_PX // 2, RADIUS, RADIUS)
        gdi32.SelectObject(dc, op), gdi32.SelectObject(dc, ob)
        gdi32.DeleteObject(pen), gdi32.DeleteObject(brush)
        if fr:
            gdi32.SetBkMode(dc, TRANSPARENT_BK)
            of = gdi32.SelectObject(dc, self.big)
            gdi32.SetTextColor(dc, _rgb(CREAM))
            r = W.RECT(PAD_X // 2, PAD_Y, w - PAD_X // 2, PAD_Y + self.big_h)
            user32.DrawTextW(dc, fr.big, -1, ctypes.byref(r), DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX)
            gdi32.SelectObject(dc, self.small)
            gdi32.SetTextColor(dc, _rgb(GOLD))
            r = W.RECT(PAD_X // 2, PAD_Y + self.big_h + GAP, w - PAD_X // 2, h - PAD_Y)
            user32.DrawTextW(dc, fr.small, -1, ctypes.byref(r),
                             DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOPREFIX | DT_END_ELLIPSIS)
            gdi32.SelectObject(dc, of)


def snapshot(fr, out):
    """One frame drawn off screen into a PNG (the key colour shown as checkerboard-free black)."""
    from PIL import Image
    p = Painter()
    bi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), p.w, -p.h, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    dc = gdi32.CreateCompatibleDC(None)
    bmp = gdi32.CreateDIBSection(dc, ctypes.byref(bi), 0, ctypes.byref(bits), None, 0)
    old = gdi32.SelectObject(dc, bmp)
    p.draw(dc, p.w, p.h, fr)
    gdi32.GdiFlush()
    buf = ctypes.string_at(bits, p.w * p.h * 4)
    gdi32.SelectObject(dc, old), gdi32.DeleteObject(bmp), gdi32.DeleteDC(dc)
    img = Image.frombuffer("RGBA", (p.w, p.h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    img.save(out)
    return p.w, p.h


class Source:
    """The status record the window follows: desktop_status.py's files, or a demo's own clock."""

    def __init__(self, folder=None, demo_s=None):
        self.folder, self.demo = (Path(folder) if folder else ds.DIR), None
        if demo_s:
            now = ds._now()
            start = now + timedelta(seconds=demo_s)
            self.demo = {"state": "warning", "what": "Demo: the countdown before Claude takes the desktop",
                         "owner": "demo", "warn_at": ds._iso(now), "start_at": ds._iso(start),
                         "until": ds._iso(start + timedelta(seconds=demo_s))}

    def read(self):
        """(record, held, ok): ok is False when the status file exists but couldn't be read or parsed (a replace in
        progress, a damaged file); a missing file is a clean "no record". The hold is the hold file's existence."""
        if self.demo:
            return self.demo, False, True
        held = (self.folder / "hold.json").exists()
        try:
            return json.loads((self.folder / "status.json").read_text(encoding="utf-8")), held, True
        except FileNotFoundError:
            return None, held, True
        except (OSError, ValueError):
            return None, held, False


class Tracker:
    """Reads in, frames out. A held desktop or a clean free/missing/stale record ends the plate at once; read errors
    and malformed records keep the last frame for up to ERR_GRACE_S in a row, then end it (no orphan plate)."""

    def __init__(self):
        self.fr, self.err_since, self.errors = None, None, []

    def update(self, rec, held, ok, now, t):
        if held:
            self.fr, self.err_since = None, None
            return None
        err = None
        if ok:
            try:
                fr = frame(rec, held, now)
            except Exception as e:                      # a record missing its times, a bad timestamp
                err = f"bad record ({e!r}): {str(rec)[:200]}"
        else:
            err = "the status file could not be read"
        if err is None:
            self.fr, self.err_since = fr, None
            return fr
        if self.err_since is None:
            self.err_since = t
            self.errors.append(err)                     # one entry per streak, not one a tick
        if t - self.err_since >= ERR_GRACE_S:
            self.fr = None
        return self.fr

    @property
    def settled(self):
        return self.err_since is None


class Overlay:
    def __init__(self, source, show=True, max_s=None):
        self.source, self.show, self.max_s = source, show, max_s
        self.t0 = time.monotonic()
        self.last_poll, self.last_top = -1.0, 0.0
        self.fr = None
        self.tracker, self.logged = Tracker(), 0
        self.p = Painter()
        x, y, self.w, self.h = place(monitors(), self.p.w, self.p.h)
        self._proc = WNDPROC(self._wndproc)                   # kept: ctypes must not free the callback
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSEXW(ctypes.sizeof(WNDCLASSEXW), 0, self._proc, 0, 0, hinst, None, None, None, None, CLASS_NAME,
                         None)
        user32.RegisterClassExW(ctypes.byref(wc))
        self.hwnd = user32.CreateWindowExW(EX_STYLE, CLASS_NAME, "AIDV desktop countdown", WS_POPUP, x, y, self.w,
                                           self.h, None, None, hinst, None)
        if not self.hwnd:
            raise OSError(f"CreateWindowExW failed: {ctypes.get_last_error()}")
        self.rect = (x, y, self.w, self.h)
        self._alpha(pulse(0))
        self.poll()
        while self.fr is None and not self.tracker.settled and time.monotonic() - self.t0 < ERR_GRACE_S + POLL_S:
            time.sleep(POLL_S)                                # a read error at the start: give it the same grace
            self.poll()
        if self.fr is None:
            user32.DestroyWindow(self.hwnd)
            self.hwnd = None
            return
        if self.show:
            user32.SetWindowPos(self.hwnd, HWND_TOPMOST, x, y, self.w, self.h, SWP_NOACTIVATE | SWP_SHOWWINDOW)
        user32.SetTimer(self.hwnd, 1, TICK_MS, None)

    def _alpha(self, a):
        user32.SetLayeredWindowAttributes(self.hwnd, _rgb(KEY), max(0, min(255, round(a * 255))),
                                          LWA_COLORKEY | LWA_ALPHA)

    def _log(self, text):
        print(f"{datetime.now():%Y-%m-%d %H:%M:%S} {text}", file=sys.stderr, flush=True)

    def poll(self):
        try:
            rec, held, ok = self.source.read()
        except Exception as e:                                # never let a read end in an orphan plate
            rec, held, ok = None, False, False
            self._log(f"read failed: {e!r}")
        fr = self.tracker.update(rec, held, ok, ds._now(), time.monotonic() - self.t0)
        while self.logged < len(self.tracker.errors):
            self._log(self.tracker.errors[self.logged] + f" (closing if it lasts {ERR_GRACE_S:g} s)")
            self.logged += 1
        changed = fr is not None and (self.fr is None or (fr.big, fr.small) != (self.fr.big, self.fr.small))
        self.fr = fr
        if changed and fr and self.hwnd:
            user32.InvalidateRect(self.hwnd, None, False)

    def _close(self, hwnd):
        try:
            user32.KillTimer(hwnd, 1)
        finally:
            user32.DestroyWindow(hwnd)

    def _wndproc(self, hwnd, msg, wp, lp):
        try:
            return self._handle(hwnd, msg, wp, lp)
        except Exception as e:                                # any surprise closes the plate: never an orphan
            self._log(f"closing after an error in the window ({msg:#x}): {e!r}")
            try:
                if msg == WM_DESTROY:
                    user32.PostQuitMessage(0)
                else:
                    self._close(hwnd)
            except Exception:
                user32.PostQuitMessage(0)
            return 0

    def _handle(self, hwnd, msg, wp, lp):
        if msg == WM_NCHITTEST:
            return HTTRANSPARENT
        if msg == WM_MOUSEACTIVATE:
            return MA_NOACTIVATE
        if msg == WM_ERASEBKGND:
            return 1
        if msg == WM_PAINT:
            ps = PAINTSTRUCT()
            hdc = user32.BeginPaint(hwnd, ctypes.byref(ps))
            try:
                mem = gdi32.CreateCompatibleDC(hdc)
                bmp = gdi32.CreateCompatibleBitmap(hdc, self.w, self.h)
                old = gdi32.SelectObject(mem, bmp)
                try:
                    self.p.draw(mem, self.w, self.h, self.fr)
                    gdi32.BitBlt(hdc, 0, 0, self.w, self.h, mem, 0, 0, SRCCOPY)
                finally:
                    gdi32.SelectObject(mem, old), gdi32.DeleteObject(bmp), gdi32.DeleteDC(mem)
            finally:
                user32.EndPaint(hwnd, ctypes.byref(ps))
            return 0
        if msg == WM_TIMER:
            t = time.monotonic() - self.t0
            if t - self.last_poll >= POLL_S:
                self.last_poll = t
                self.poll()
                if self.fr is None or (self.max_s and t > self.max_s) or t > MAX_LIFE_S:
                    self._close(hwnd)
                    return 0
            self._alpha(pulse(t))
            if self.show and t - self.last_top >= 2.0:             # stay above windows raised since
                self.last_top = t
                user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
            return 0
        if msg == WM_DESTROY:
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wp, lp)

    def run(self):
        if not self.hwnd:
            return
        msg = W.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))


def dry(folder=None):
    """The labels over a sample stretch (a 60 s warning, then 3 minutes), and where the window would go."""
    now = datetime(2026, 11, 6, 10, 44, 0).astimezone()
    rec = {"state": "warning", "what": "02-B take04", "warn_at": ds._iso(now),
           "start_at": ds._iso(now + timedelta(seconds=60)), "until": ds._iso(now + timedelta(seconds=240))}
    for s in (0, 0.5, 1, 30, 59, 59.5, 60, 61, 120, 239, 240):
        fr = frame(rec, False, now + timedelta(seconds=s))
        print(f"warning +{s:>5}s  {fr.big + '  |  ' + fr.small if fr else '(gone)'}")
    busy = dict(rec, state="busy", since=ds._iso(now + timedelta(seconds=61)))
    for s in (61, 239.2, 240, 241, 600, 240 + 60 * ds.STALE_MIN + 1):
        fr = frame(busy, False, now + timedelta(seconds=s))
        print(f"busy    +{s:>5}s  {fr.big + '  |  ' + fr.small if fr else '(gone)'}")
    print(f"held: {frame(busy, True, now)}; free: {frame({'state': 'free'}, False, now)}")
    print("opacity over one breath:", " ".join(f"{pulse(t):.2f}" for t in (0, 0.6, 1.2, 1.8, 2.4)))
    p = Painter()
    mons = monitors()
    for m in mons:
        print(f"monitor {m}" + ("  <- the capture monitor (recorded): never drawn on" if is_capture(m) else "")
              + ("  <- primary: the plate goes here" if m.primary else ""))
    print(f"plate {p.w} x {p.h} px; window at (x, y, w, h) = {place(mons, p.w, p.h)}; no window was created")
    rec_now, held, ok = Source(folder).read()
    print(f"the status file now: {rec_now} held={held} read_ok={ok} -> "
          f"{Tracker().update(rec_now, held, ok, ds._now(), 0.0)}")


def main(argv):
    opts = dict(a[2:].split("=", 1) for a in argv if a.startswith("--") and "=" in a)
    flags = {a[2:] for a in argv if a.startswith("--") and "=" not in a}
    if "help" in flags or "h" in flags:
        raise SystemExit(__doc__)
    dpi_aware()
    if "dry" in flags or "selftest" in flags:
        return dry(opts.get("dir"))
    if "snapshot" in opts:
        now = ds._now()
        rec = {"state": "warning", "what": "02-B take04", "start_at": ds._iso(now + timedelta(seconds=58.5)),
               "until": ds._iso(now + timedelta(minutes=5))}
        print("plate", snapshot(frame(rec, False, now), opts["snapshot"]), "->", opts["snapshot"])
        return
    if "hidden-check" in opts:                                  # the loop, the timer and the exit; never shown
        secs = float(opts["hidden-check"])
        o = Overlay(Source(demo_s=max(1.0, secs)), show=False, max_s=secs)
        print("window rect (never shown):", o.rect, "first frame:", o.fr)
        ex = user32.GetWindowLongPtrW(o.hwnd, -20)                # GWL_EXSTYLE
        want = {"LAYERED": WS_EX_LAYERED, "TRANSPARENT (click-through)": WS_EX_TRANSPARENT,
                "TOOLWINDOW": WS_EX_TOOLWINDOW, "NOACTIVATE": WS_EX_NOACTIVATE, "TOPMOST": WS_EX_TOPMOST}
        print("ex style:", ", ".join(f"{k} {'yes' if ex & v else 'NO'}" for k, v in want.items()),
              "| visible:", bool(user32.IsWindowVisible(o.hwnd)))
        t = time.monotonic()
        o.run()
        print(f"loop ran {time.monotonic() - t:.1f} s and exited")
        return
    mutex = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if kernel32.WaitForSingleObject(mutex, MUTEX_WAIT_MS) not in (WAIT_OBJECT_0, WAIT_ABANDONED):
        return                                                  # another copy is showing it (and stays)
    src = Source(demo_s=float(opts["demo"])) if "demo" in opts else Source(opts.get("dir"))
    try:
        Overlay(src).run()
    except ValueError as e:                                     # the place check: never on the capture monitor
        print(f"{datetime.now():%H:%M:%S} not shown: {e}", file=sys.stderr)
    finally:
        kernel32.ReleaseMutex(mutex)


if __name__ == "__main__":
    main(sys.argv[1:])
