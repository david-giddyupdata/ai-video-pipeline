"""Pre-flight checks for a take (SPEC §9), the subset slice S1 needs. Any failure blocks the run.

    python -m pipeline.preflight
"""
import ctypes
import json
import sys
from pathlib import Path

import win32api
import win32con
import win32gui
import win32process

from pipeline.config import BROWSERS, CAPTURE_MONITOR_X, FRAME

SYNC_FLAG = "--disable-sync"       # R330; pipeline.capture.browser's LAUNCH_FLAGS passes it

# Toolbar buttons hidden in the recording profiles (R16; David, 2026-10-06). Edge stores them in the profile's
# Preferences; pipeline.capture.browser's SEED writes each into the Quick Sight profile. R312 item 10 (X4: round 2
# showed Edge's profile button with its red dot and a link-preview bubble) widened the check: split screen's key is the
# one David's own Edge profile holds since he hid the button there (the only profile on this machine that has it,
# 2026-10-29), the sidebar's the one SEED already wrote.
HIDDEN_TOOLBAR = {"browser.show_discover_toolbar_button": "Copilot", "browser.show_toolbar_bookmarks_button": "Favorites",
                  "browser.show_edge_split_window_toolbar_button": "Split screen",
                  "browser.show_toolbar_edge_generic_sidebar_button": "Sidebar"}
# Unset is hidden for these: Edge 156 drew no split screen button on the Quick Sight profile with its key unset
# (Redshift's take, p1.01's still, 2026-10-28), so only true fails; SEED writes false anyway. Others' unset is shown.
HIDDEN_BY_DEFAULT = {"browser.show_edge_split_window_toolbar_button"}
# R312 item 10's others: no Edge profile on this machine (the Quick Sight, workshop and Abacus ones and David's own,
# 2026-10-29) has a key for them in its Preferences or Local State, so nothing reads or writes a guessed one. Each is
# printed as not checked until its key is confirmed: switch it off by hand in a profile's edge://settings/appearance
# and see which key appears in that profile's Preferences.
UNCONFIRMED = {
    "Extensions button": "msedge.dll 156.0.4314.50 names browser.show_toolbar_extensions_hub_button; no profile has it",
    "Profile button": "no switch found (msedge.dll's browser.show_profile_icon_in_title_bar is the title bar's icon)",
    "the profile button's dot": "no switch found (signin.avatar_button_promo_dict only counts the sign-in promo shown)",
    "Link preview": "no switch found (browser.show_tab_preview and browser.hovercard.* are a tab's hover card, not a "
                    "link's)",
}


def capture_monitor():
    for hmon, _, _ in win32api.EnumDisplayMonitors():
        info = win32api.GetMonitorInfo(hmon)
        if info["Monitor"][0] == CAPTURE_MONITOR_X and info["Monitor"][1] == 0:
            return info
    raise RuntimeError(f"no monitor at x={CAPTURE_MONITOR_X}")


def _cloaked(hwnd):
    val = ctypes.c_int(0)
    ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(val), ctypes.sizeof(val))   # DWMWA_CLOAKED
    return val.value != 0


def _exe(hwnd):
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        h = win32api.OpenProcess(0x1000, False, pid)                  # PROCESS_QUERY_LIMITED_INFORMATION
        return win32process.GetModuleFileNameEx(h, 0).rsplit("\\", 1)[-1].lower()
    except Exception:
        return "?"


WDA_EXCLUDEFROMCAPTURE = 0x11  # SetWindowDisplayAffinity: the window isn't in any screen capture (the pill since 14:07)
SHELL_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd"}   # the desktop; the taskbar's own check
OWN_TITLES = ("AIDV desktop countdown",)   # the pipeline's own windows (tools/desktop_countdown.py; flash.py and the
                                           # input guard run in the take's own process, so own_pids covers them)
MIN_EDGE_PX = 2                # visible bounds (DWM's), so a maximized window next door doesn't touch the capture monitor


def _frame(hwnd):
    """The window's visible bounds (DWMWA_EXTENDED_FRAME_BOUNDS: no invisible resize border), else its window rect."""
    r = (ctypes.c_long * 4)()
    if ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) == 0:
        return tuple(r)
    return win32gui.GetWindowRect(hwnd)


def _affinity(hwnd):
    val = ctypes.c_uint(0)
    return val.value if ctypes.windll.user32.GetWindowDisplayAffinity(hwnd, ctypes.byref(val)) else 0


def _alpha(hwnd, ex):
    """A layered window's constant alpha (0-255), or None when it has none (per-pixel alpha, or not layered)."""
    if not ex & win32con.WS_EX_LAYERED:
        return None
    key, alpha, flags = ctypes.c_uint(0), ctypes.c_ubyte(0), ctypes.c_uint(0)
    if not ctypes.windll.user32.GetLayeredWindowAttributes(hwnd, ctypes.byref(key), ctypes.byref(alpha),
                                                           ctypes.byref(flags)):
        return None
    return alpha.value if flags.value & 0x2 else None                 # LWA_ALPHA


def window_list():
    """Every visible, not minimized top-level window, front first (z-order), as the dicts foreign_windows reads. Reads
    only: nothing is opened, moved or shown."""
    found = []

    def cb(hwnd, _):
        if not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd):
            return True
        ex = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        found.append({"hwnd": hwnd, "title": win32gui.GetWindowText(hwnd), "cls": win32gui.GetClassName(hwnd),
                      "exe": _exe(hwnd), "pid": win32process.GetWindowThreadProcessId(hwnd)[1], "rect": _frame(hwnd),
                      "ex": ex, "cloaked": _cloaked(hwnd), "affinity": _affinity(hwnd), "alpha": _alpha(hwnd, ex)})
        return True

    win32gui.EnumWindows(cb, None)
    return found


def foreign_windows(windows, rect, own_pids=(), own_hwnds=(), app_exes=()):
    """Build 4a: the windows over any part of the capture monitor that a recording would show and that aren't the
    app's or the pipeline's own. Layered, tool and always-on-top windows count, whatever their size (05-A take01: a
    200x100 pill passed the old 200 px test for 168 s). Left out: cloaked, kept out of capture (display affinity),
    fully transparent (constant alpha 0), the desktop and the taskbar, zero-size, and windows of own_pids, own_hwnds,
    app_exes or the pipeline's own titles. `windows` is window_list()'s shape (a fake list in the tests)."""
    out = []
    for w in windows:
        if w.get("cloaked") or w.get("affinity") == WDA_EXCLUDEFROMCAPTURE or w.get("alpha") == 0:
            continue
        if w.get("cls") in SHELL_CLASSES or w.get("title") in OWN_TITLES:
            continue
        if w.get("pid") in own_pids or w.get("hwnd") in own_hwnds or (w.get("exe") or "").lower() in app_exes:
            continue
        l, t, r, b = w["rect"]
        if min(r, rect[2]) - max(l, rect[0]) >= MIN_EDGE_PX and min(b, rect[3]) - max(t, rect[1]) >= MIN_EDGE_PX:
            out.append(w)
    return out


def describe(w):
    """One window for a stop: its title and its process."""
    l, t, r, b = w["rect"]
    return f"'{(w.get('title') or '')[:60]}' ({w.get('exe') or '?'}, pid {w.get('pid')}, {r - l}x{b - t} at {l},{t})"


def foreign_check(rect, own_pids=(), own_hwnds=(), app_exes=(), windows=None):
    """(ok, message) for the preflights: no foreign window over the capture monitor, each one named if any."""
    import os
    found = foreign_windows(window_list() if windows is None else windows, rect, {os.getpid(), *own_pids}, own_hwnds,
                            {e.lower() for e in app_exes})
    return (not found, "no other window over the capture monitor" +
            (": " + "; ".join(describe(w) for w in found) if found else ""))


def top_window_on(rect):
    """First visible top-level window, in z-order, that covers a real part of the capture monitor."""
    found = []

    def cb(hwnd, _):
        if found or not win32gui.IsWindowVisible(hwnd) or win32gui.IsIconic(hwnd) or _cloaked(hwnd):
            return True
        ex = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
        if ex & win32con.WS_EX_TRANSPARENT and ex & win32con.WS_EX_LAYERED:
            return True                                                # click-through overlays draw nothing
        l, t, r, b = win32gui.GetWindowRect(hwnd)
        w, h = min(r, rect[2]) - max(l, rect[0]), min(b, rect[3]) - max(t, rect[1])
        if w > 200 and h > 200:
            found.append((hwnd, win32gui.GetWindowText(hwnd), win32gui.GetClassName(hwnd), _exe(hwnd), (l, t, r, b)))
        return True

    win32gui.EnumWindows(cb, None)
    return found[0] if found else None


def hidden(prefs):
    """Each HIDDEN_TOOLBAR button is off in a profile's Preferences (a parsed dict); unset is Edge's default, shown
    unless HIDDEN_BY_DEFAULT."""
    out = []
    for key, name in HIDDEN_TOOLBAR.items():
        node = prefs
        for part in key.split("."):
            node = node.get(part, {}) if isinstance(node, dict) else {}
        ok = node is False or (node == {} and key in HIDDEN_BY_DEFAULT)
        out.append((ok, f"{name} toolbar button hidden ({key} = {node if node != {} else 'unset'})"))
    return out


def version_rows(page):
    """edge://version's rows, as the page reads them."""
    tmp = page.context.new_page()
    try:
        tmp.goto("edge://version", wait_until="domcontentloaded")
        return tmp.inner_text("body").splitlines()
    finally:
        tmp.close()


def profile_path(rows):
    return Path(next(l for l in rows if l.startswith("Profile path")).split("	", 1)[1].strip())


def toolbar_hidden(rows):
    """The HIDDEN_TOOLBAR buttons are off in the recording profile (read from its Preferences file)."""
    return hidden(json.loads((profile_path(rows) / "Preferences").read_text(encoding="utf-8")))


def sync_off(rows):
    """R330: the Quick Sight profile may be signed in to Microsoft, so its Edge must run with its launcher's sync flag; one
    started by hand can sync David's data in, and a browser left running never meets the launcher. Other profiles: []."""
    if profile_path(rows).parent != BROWSERS["quicksight"]["dir"]:
        return []
    command = next((l for l in rows if l.startswith("Command-line	")), "")     # not "Command-line Variations"
    return [(SYNC_FLAG in command, f"Edge's sync off (Edge started with {SYNC_FLAG}: python -m pipeline.capture.browser "
                                   "start quicksight)")]


def check(page=None):
    """Returns a list of (ok, message). Pass the recording page to also check the Edge window bounds."""
    out = []
    mon = capture_monitor()
    m, w = mon["Monitor"], mon["Work"]
    size = (m[2] - m[0], m[3] - m[1])
    out.append((size == FRAME, f"capture monitor {size[0]}x{size[1]} (need {FRAME[0]}x{FRAME[1]})"))
    out.append((w == m, f"no taskbar on the capture monitor (work area {w} vs bounds {m})"))
    x, y = win32api.GetCursorPos()                     # R15: OBS's capture_cursor off doesn't keep it out (a hand at
    out.append((not (m[0] <= x < m[2] and m[1] <= y < m[3]),   # the right edge in p5_take01/02, 2026-10-07)
                f"real pointer off the capture monitor (at {x}, {y})"))
    top = top_window_on(m)
    ok = bool(top) and top[3] == "msedge.exe"
    out.append((ok, f"topmost window on the capture monitor: {top[3] if top else None} '{(top[1] if top else '')[:60]}'"))
    out.append(foreign_check(m, app_exes={"msedge.exe"}))   # build 4a: any size, layered and tool windows too
    if page is not None:
        cdp = page.context.new_cdp_session(page)
        b = cdp.send("Browser.getWindowForTarget")["bounds"]
        out.append((b.get("windowState") == "maximized" and b["left"] - m[0] == -8 and b["width"] == FRAME[0] + 16,
                    f"Edge maximized on the capture monitor ({b})"))
        z = page.evaluate("[devicePixelRatio, Math.round(outerWidth / innerWidth * 100)]")
        out.append((z[0] == 1, f"browser zoom 100% for S1 (devicePixelRatio {z[0]})"))
        rows = version_rows(page)
        out += toolbar_hidden(rows) + sync_off(rows)
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")   # page titles can hold characters the console code page lacks
    from pipeline.vendor import cs
    results = check(cs.page("github.com"))
    for ok, msg in results:
        print("PASS" if ok else "FAIL", msg)
    for name, why in UNCONFIRMED.items():           # R312 item 10: said, not passed
        print("NOT CHECKED", f"{name}: {why}")
    sys.exit(0 if all(ok for ok, _ in results) else 1)
