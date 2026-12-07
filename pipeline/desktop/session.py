"""One Tableau for every desktop take (R624): the take's own Tableau stays open between takes, and the next take or
rehearsal opens its start workbook in it instead of launching Tableau again, to get round the "License Has Changed"
dialog that some launches meet (5 of about 33 launches on 2026-11-17).

    python -m pipeline.desktop.session show     # the session file, and whether its Tableau still runs and is ours
    python -m pipeline.desktop.session list     # every tableau.exe: pid, start time, ours or not (nothing is touched)
    python -m pipeline.desktop.session close [--anyway]   # end our Tableau, and only ours, and forget the session
                                                # (not while a take uses it, nor one someone may have used)

Which Tableau is ours: the one whose pid, exe and creation time are in the session file
(runs/_desktop/tableau_session.json), which only a launch of the pipeline's writes. Any other Tableau (David's
standing one above all) is never attached to, focused, clicked, sent keys or closed: it can't match the file, and
every key and click here goes through ensure_ours(pid), which refuses a window of another process.

How a take opens its start workbook (pipeline.desktop.take.open_one calls these; decide() is the order):
  1. no session file, or its process gone or no longer the one recorded: launch (a stale file is dropped);
  2. the take asks for a fresh launch (desktop.fresh, --fresh), or ours was launched at another scale or by another
     Tableau version, or no fresh launch's first frame of this start workbook is on file: ours is closed, then launch;
  3. otherwise reuse(): the old workbook closed (File > Close; a save prompt answered No), the start workbook opened
     (Ctrl+O, the path typed and read back), each step checked; anything that can't be verified raises Distrust, and
     the caller closes ours and launches fresh;
  4. a launch that meets the licence dialog is never clicked or typed at (R4): our Tableau is closed, LICENCE_WAIT_S
     pass, and it is launched again, LICENCE_TRIES launches in all (take.launch_app).
A take leaves ours hidden (no window on screen and no taskbar button: nobody can open it by mistake between takes;
R108 review B2a, M1: minimized on the taskbar, it could be opened, used and minimized again with nothing to show it).
Before 2 or 3 closes or reuses ours, untouched() proves it is as the last take left it: the windows that take hid
still its own and still hidden, none other showing, the main one on the workbook that take left (or the blank start
page), no Tableau it started since. Anything else means someone or something may have used it: hand_over() shows it
again (minimized, on the taskbar), forgets the session, so it is never reused, closed or clicked again, and the take
launches its own (R108 reviews, 2026-11-18). A take run with
--keep-open hands its Tableau over at its end the same way: it stays on screen for the editor, no longer the pipeline's.

On: AIDV_ONE_TABLEAU=1 or the take's --one-tableau (off: AIDV_ONE_TABLEAU=0 or --no-one-tableau). Without either,
DEFAULT_ON decides.
"""
import ctypes
import hashlib
import json
import os
import re
import sys
import time
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

from pipeline.config import FRAME, RUNS

ENV = "AIDV_ONE_TABLEAU"
DEFAULT_ON = True              # R624: on since 2026-11-18 16:48, when three rehearsals in a row (04-A, the 4th to 6th of
                               # six) reused one Tableau on the real desktop with no new launch
                               # (research/tj2_04_fix/X05/R624.md); AIDV_ONE_TABLEAU=0 or --no-one-tableau turns it off

LICENCE_TITLES = ("license has changed", "licence has changed", "activate tableau")   # the dialog's window title
                               # (the still runs/_rehearse/tj205b_20261117_01/stills/p1.02.png; GOTCHAS 2026-11-06:
                               # "Activate Tableau" on every launch while the licence was gone)
LICENCE_TEXTS = ("license on your system has changed", "restart tableau for the license")   # and its text, same still
LICENCE_WAIT_S = 150           # G05, 2026-11-17: launching again after 150 s got past the dialog, twice in a row
LICENCE_TRIES = 3              # launches in all before the take stops (two waits: five minutes)
HANDED_OVER_MAX = 2            # a take stops before launching while this many handed-over Tableaus still run (R108
                               # review B2a, S4: each holds 1 to 2 GB, and takes run in batches nobody watches)

MENU_FILE = "uia=type:MenuItem;name:File"          # the menu bar's File (the step lists click name:Analysis the same way)
MENU_CLOSE = "uia=type:MenuItem;name:Close"        # File > Close: the workbook goes, Tableau stays on its start page
MENU_OPEN = "uia=type:MenuItem;name:Open..."       # File > Open..., when Ctrl+O brought no dialog
FILE_NAME = "uia=type:Edit;name:File name:;aid:1148"   # the Windows Open dialog's File name box (05-A's and 05-B's
                                                   # steps type into it with this locator)
SAVE_NO = ("no", "don't save", "don’t save", "dont save")   # the save prompt's button that keeps nothing
BLANK_TITLE = re.compile(r"Tableau( - Book\d+)?")  # Tableau with no workbook open: its start page ("Tableau - Book1")
MAIN_TITLE = "Tableau"                             # a main window's title starts with this ("Tableau - <workbook>")

MENU_S = 3.0                   # a menu's items show within this of the click on its name
CLOSE_S = 20.0                 # File > Close, the save prompt answered, the start page up
DIALOG_S = 8.0                 # the Open dialog after Ctrl+O
OPEN_S = 90.0                  # the workbook open and its ready control showing (tableau.LAUNCH_S is 120 for a launch)
QUIET_S = 5.0                  # after the open: the Open dialog gone and nothing else up
TYPE_DELAY_MS = 5              # between the path's characters (the box drops none at this pace; read back anyway)
TYPE_CHUNK = 8                 # characters typed between two checks that our window is still in front (R108 review
                               # A: a path is 80 to 120 characters, and focus can move while it is typed)

FRAME_TOL = 24                 # a pixel differs when a channel is this far off (of 255): text antialiasing isn't
FRAME_SHARE_MAX = 0.02         # the share of differing pixels a reuse may show against a fresh launch's first frame,
FRAME_BOX_MAX = 0.10           # and the share of the frame their bounding box may cover. Starting values (2026-11-18):
                               # the empty view's drag hint in 04-B's start still (365 x 190 px, 3.3% of the frame) may
                               # be drawn in another phase; a pane's other width or another sheet changes far more


class Distrust(RuntimeError):
    """The Tableau the session names can't be verified for this take: the caller closes ours and launches fresh."""


class PileUp(RuntimeError):
    """Too many handed-over Tableaus still run (HANDED_OVER_MAX): the take stops before launching one more."""


class LicenceDialog(RuntimeError):
    """Tableau shows "License Has Changed" (or "Activate Tableau"). Nothing is clicked or typed (R4)."""


# -- the session file --------------------------------------------------------------------------------------------
def folder():
    """runs/_desktop, beside the desktop's status files (AIDV_DESKTOP_DIR moves it, for the tests)."""
    return Path(os.environ.get("AIDV_DESKTOP_DIR") or RUNS / "_desktop")


def path():
    return folder() / "tableau_session.json"


def read():
    """The session file's record, or None (no file, or not JSON: then no Tableau is ours)."""
    try:
        rec = json.loads(path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return rec if isinstance(rec, dict) else None


def write(rec):
    folder().mkdir(parents=True, exist_ok=True)
    tmp = path().with_suffix(f".{os.getpid()}.tmp")
    tmp.write_text(json.dumps(rec, indent=1, default=str), encoding="utf-8")
    tmp.replace(path())


def forget():
    path().unlink(missing_ok=True)


def enabled(flag=None):
    """One-Tableau on or off: the command line's flag if given, else AIDV_ONE_TABLEAU (1 on, 0 off), else DEFAULT_ON."""
    if flag is not None:
        return bool(flag)
    v = os.environ.get(ENV)
    if v is not None and v.strip() != "":
        return v.strip().lower() not in ("0", "off", "no", "false")
    return DEFAULT_ON


def _now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _ident(pid):
    from pipeline.desktop import tableau
    return tableau._ident(pid)


def ours(rec, ident=None):
    """(True, "") when the session file's process still runs and is the very one the launch recorded: the same pid, the
    same exe and the same creation time (a pid alone proves nothing: Windows hands them out again). (False, why)
    otherwise. `ident` reads a pid's (exe, creation time), tableau._ident; the tests pass a fake process list."""
    if not rec:
        return False, "no session file: no Tableau is the pipeline's"
    pid, want = rec.get("pid"), rec.get("ident")
    if isinstance(pid, bool) or not isinstance(pid, int) or not isinstance(want, (list, tuple)) or len(want) != 2:
        return False, "the session file names no process (pid, exe and creation time)"
    want = (str(want[0]).lower(), want[1])
    if not want[0].endswith("tableau.exe"):
        return False, f"the session file's exe isn't Tableau ({want[0]})"
    now = (ident or _ident)(pid)
    if now is None:
        return False, f"pid {pid} is gone"
    now = (str(now[0]).lower(), now[1])
    if now[0] != want[0]:
        return False, f"pid {pid} is now {now[0]}, not the Tableau the session launched"
    if now[1] != want[1]:
        return False, f"pid {pid} is another process now (started {now[1]}, the session's started {want[1]})"
    return True, ""


def _alive(in_use, ident=None):
    """The Python process a session says is using it still runs (its pid and creation time, as for Tableau)."""
    if not in_use or not isinstance(in_use.get("python_pid"), int):
        return False
    now = (ident or _ident)(in_use["python_pid"])
    return now is not None and now[1] == in_use.get("python_created")


def in_use_by_another(rec, ident=None):
    """The session says a take is using its Tableau, that take isn't this process, and it still runs. A take that
    died leaves its mark behind: its Python process is gone, so the mark counts for nothing."""
    use = (rec or {}).get("in_use")
    return bool(use) and use.get("python_pid") != os.getpid() and _alive(use, ident)


REUSE, LAUNCH, CLOSE_LAUNCH, OWN = "reuse", "launch", "close ours, then launch", "launch its own"


def decide(rec, running, scale, exe, fresh=False, has_frame=True, in_use_alive=False, why_not=""):
    """What this open does and why, in the fallback order (no side effects; the tests walk it):
      LAUNCH        nothing of ours is open (no session file, or its process is gone or isn't the recorded one);
      OWN           ours is in use by another take that still runs: this take launches and closes its own, as before
                    R624, and leaves the session alone;
      CLOSE_LAUNCH  ours is open but not right for this take: a fresh launch was asked for, another scale, another
                    Tableau version, or no fresh launch's first frame of this start workbook to compare with;
      REUSE         ours is open and right.
    `running` is ours(rec)[0] and `why_not` its reason; `exe` the Tableau a launch would start (tableau.EXE)."""
    if not rec:
        return LAUNCH, "no Tableau of the pipeline's is open"
    if not running:
        return LAUNCH, f"the session's Tableau can't be used ({why_not or 'not running'})"
    if in_use_alive:
        return OWN, (f"the pipeline's Tableau (pid {rec.get('pid')}) is in use by another take "
                     f"({(rec.get('in_use') or {}).get('run', '?')})")
    if fresh:
        return CLOSE_LAUNCH, "this take asks for a fresh launch (desktop.fresh or --fresh)"
    have = rec.get("scale")
    if not isinstance(have, (int, float)) or isinstance(have, bool) or abs(float(have) - float(scale)) > 1e-6:
        return CLOSE_LAUNCH, (f"ours was launched at scale {have}, and this take needs {scale} (the scale is set when "
                              "Tableau starts)")
    if str(rec.get("exe", "")).lower() != str(exe).lower():
        return CLOSE_LAUNCH, f"ours is {rec.get('exe')}, and a launch would now start {exe}"
    if not has_frame:
        return CLOSE_LAUNCH, ("no fresh launch's first frame of this start workbook is on file to compare a reuse "
                              "with: this open is the fresh launch, and files it")
    return REUSE, f"the pipeline's Tableau is open (pid {rec['pid']}, launched {rec.get('created', '?')})"


def adopt(rec):
    """Let tableau.close end the session's Tableau from this Python process too: it closes only a pid whose exe and
    creation time it was told (tableau._OWN). Call only after ours(rec) passed."""
    from pipeline.desktop import tableau
    tableau._OWN[rec["pid"]] = (str(rec["ident"][0]).lower(), rec["ident"][1])


def started(pid, hwnd, scale, wb_path, run_dir, steps="", launches=1, licence_dialogs=0):
    """The session file for a Tableau just launched (take.launch_app): written by a launch and by nothing else."""
    from pipeline.desktop import tableau
    ident = tableau._OWN.get(pid) or tableau._ident(pid)
    if ident is None:
        raise RuntimeError(f"the launched Tableau (pid {pid}) is gone: no session written")
    me = _ident(os.getpid())
    rec = {"about": "R624: the pipeline's one Tableau (pipeline.desktop.session). Written by a launch only; a process "
                    "is ours when its pid, exe and creation time equal pid and ident here.",
           "pid": pid, "ident": [ident[0], ident[1]],
           "created": datetime.fromtimestamp(ident[1]).astimezone().isoformat(timespec="seconds"),
           "exe": str(tableau.EXE), "version": tableau.VERSION, "scale": scale, "hwnd": hwnd,
           "launched_by": {"steps": steps, "run": str(run_dir), "python_pid": os.getpid(), "at": _now(),
                           "launches": launches, "licence_dialogs": licence_dialogs},
           "workbook": str(wb_path),
           "in_use": {"python_pid": os.getpid(), "python_created": me[1] if me else None, "run": str(run_dir),
                      "since": _now()},
           "opens": [{"at": _now(), "how": "launch", "run": str(run_dir), "workbook": str(wb_path)}],
           "left": None}
    write(rec)
    return rec


def opened(rec, hwnd, wb_path, run_dir, seconds):
    """A reuse that passed its checks: the session file says what is open in it now and who uses it."""
    me = _ident(os.getpid())
    rec = {**rec, "hwnd": hwnd, "workbook": str(wb_path), "left": None,
           "in_use": {"python_pid": os.getpid(), "python_created": me[1] if me else None, "run": str(run_dir),
                      "since": _now()},
           "opens": [*(rec.get("opens") or [])[-19:],
                     {"at": _now(), "how": "reuse", "run": str(run_dir), "workbook": str(wb_path),
                      "seconds": round(seconds, 1)}]}
    write(rec)
    return rec


def leave(pid, hwnd, state="", close=False, keep_open=False, minimize=None):
    """A take's end with one-Tableau on. Ours stays open for the next take, hidden (_hide: nothing of the pipeline's
    stays on the capture monitor, David's review monitor, and no taskbar button to open it by); `close` ends it and
    forgets the session; `keep_open` leaves it on screen for the editor and hands it over (hand_over: never reused,
    closed or clicked again). The next take trusts nothing left here: untouched() first, then it proves the instance
    again (reuse) or closes it. `minimize`: the tests' stand-in for _hide (it returns the handles hidden)."""
    from pipeline.desktop import tableau
    rec = read()
    mine = bool(rec) and rec.get("pid") == pid and ours(rec)[0]
    if close or not mine:                       # not the session's (an OWN launch): closed as before R624
        done = tableau.close(pid)
        if mine:
            forget()
        print(f"one Tableau (R624): closed the pipeline's Tableau (pid {pid})" if done else
              f"one Tableau (R624): pid {pid} wasn't closed (not the take's own)")
        return "closed"
    if keep_open:
        hand_over(rec, "the take was run with --keep-open: it stays on screen for the editor")
        return "handed over"
    hidden = []
    try:
        got = (minimize or (lambda h: _hide(h, pid)))(hwnd)
        hidden = [int(h) for h in got] if isinstance(got, (list, tuple)) else [hwnd]
    except Exception as err:                     # noqa: BLE001 (the window may be gone: the next take finds out)
        print(f"one Tableau (R624): couldn't hide ours ({err}); the next take will hand it over and launch its own")
    write({**rec, "in_use": None, "left": {"at": _now(), "epoch": time.time(), "state": state, "hidden": hidden}})
    print(f"one Tableau (R624): the pipeline's Tableau stays open for the next take (pid {pid}"
          + (", hidden: no window, no taskbar button; `python -m pipeline.desktop.session list` shows it)" if hidden
             else ", left on screen)"))
    return "left open"


def hand_over(rec, why, say=print, ui=None):
    """Ours is no longer the pipeline's: the session is forgotten, so no take reuses, closes or clicks it again, and
    tableau.close won't end it from this process either. It stays open; windows a take hid are shown again,
    minimized, so the editor finds it on the taskbar and closes it. Logged in tableau_handed_over.log beside the
    session file."""
    from pipeline.desktop import tableau
    pid = (rec or {}).get("pid")
    shown = show_left(rec, ui)
    tableau._OWN.pop(pid, None)
    forget()
    folder().mkdir(parents=True, exist_ok=True)
    with open(folder() / "tableau_handed_over.log", "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": _now(), "pid": pid, "ident": (rec or {}).get("ident"),
                            "workbook": (rec or {}).get("workbook"), "why": why}) + "\n")
    say(f"one Tableau (R624): the pipeline's Tableau (pid {pid}) is handed over and left open, never touched again "
        f"({why}){'; shown again, minimized, on the taskbar' if shown else ''}; close it yourself when done "
        "(`python -m pipeline.desktop.session list` shows it)")


def handed_over_open(ident=None):
    """The Tableaus handed over that still run (the same pid, exe and creation time): [(pid, at, why)]. Each holds
    1 to 2 GB; if untouched() misjudged a Tableau left as it was, they pile up, one a take, and this list says so."""
    out = []
    try:
        lines = (folder() / "tableau_handed_over.log").read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines[-50:]:
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if isinstance(e, dict) and isinstance(e.get("ident"), list) and ours(e, ident)[0]:
            out.append((e["pid"], e.get("at"), e.get("why")))
    return out


def untouched(rec, ui=None):
    """(True, "") when the session's Tableau is as the last take left it, so a reuse may close its workbook (a save
    prompt answered No) or a close may end its process; (False, why) when anyone may have used it since. As left: a
    take left it (a take that died left no `left`), hidden (leave; a session left minimized, before R108 review B2a's
    fix, could have been opened from the taskbar and minimized again unseen, so it counts as touched); each window
    that take hid still its own and still hidden; no window of its own showing (the licence dialog aside: closing ours
    over it is R624's own path); the hidden main window on that take's workbook or the blank start page; no Tableau
    started by it since. Read only: window owners, visibility and titles, and the process list. Anything that can't
    be read counts as touched."""
    left = (rec or {}).get("left")
    if not left:
        return False, "no take left it at its end (the last one stopped before it, or is still running)"
    hidden = left.get("hidden") or []
    if not hidden:
        return False, ("the last take left it minimized on the taskbar (before it was hidden), where anyone could "
                       "open it" if left.get("minimized") else "the last take left it on screen, where anyone could "
                       "use it")
    ui = ui or Ui()
    pid = rec.get("pid")
    try:
        for h in hidden:
            if ui.owner(h) != pid:
                return False, f"its window {h} that the last take hid is gone or another program's now"
            if ui.shown(h):
                return False, f"its window {h} that the last take hid shows again"
        showing = [t for _, t in ui.titles(pid) if t.strip() and not any(w in t.lower() for w in LICENCE_TITLES)]
        if showing:
            return False, f"it shows {showing}, opened since the last take hid it"
        main = next(((h, t) for h, t in ((h, ui.text(h)) for h in hidden) if t.startswith(MAIN_TITLE)), None)
        if main is None:
            return False, "no main window among those the last take hid"
        stem = Path(str(rec.get("workbook") or "")).stem
        if not (BLANK_TITLE.fullmatch(main[1]) or (stem and stem in main[1])):
            return False, f"it shows {main[1]!r}, not the workbook the last take left ({stem or 'none recorded'})"
        since = left.get("epoch")
        kids = ui.spawned(pid, since) if isinstance(since, (int, float)) else []
        if kids:
            return False, f"it has started another Tableau since the last take left it (pid {kids})"
    except Exception as err:                    # noqa: BLE001 (unreadable is not proof of untouched)
        return False, f"it couldn't be read ({type(err).__name__}: {err})"
    return True, ""


def close_ours(rec=None):
    """End the session's Tableau if it is still ours (taskkill of its tree, so a second window it opened goes too),
    and forget the session. Never anything else. True if a process was ended."""
    from pipeline.desktop import tableau
    rec = rec or read()
    ok, why = ours(rec)
    done = False
    if ok:
        adopt(rec)
        done = tableau.close(rec["pid"])
    forget()
    return done


def show_left(rec, ui=None):
    """Show again, minimized and not activated, the windows the last take hid (leave), if the process is still ours
    and each window still its own: before a reuse (main_of and front read visible windows) and at a hand-over (the
    editor finds it on the taskbar). Returns the handles shown; nothing else's window is touched."""
    hidden = ((rec or {}).get("left") or {}).get("hidden") or []
    if not hidden:
        return []
    ui = ui or Ui()
    pid, shown = rec.get("pid"), []
    try:
        if not ours(rec, ui.ident)[0]:
            return []
        for h in hidden:                        # titled too: a handle Tableau reused for a hidden Qt helper
            if ui.owner(h) == pid and not ui.shown(h) and (ui.text(h) or "").strip():   # stays hidden (review B4)
                ui.show_min(h)
                shown.append(h)
    except Exception as err:                    # noqa: BLE001 (a window gone since: nothing to show)
        print(f"one Tableau (R624): couldn't show pid {pid}'s hidden windows again ({type(err).__name__}: {err})")
    return shown


def _hide(hwnd, pid):
    """Hide ours (SW_HIDE: no window, no taskbar button) and return the handles hidden: every titled window the
    process shows (its main window, and anything else up), only ever windows `pid` owns. Raises when it shows no main
    window (the next take then hands it over)."""
    import win32con
    import win32gui
    from pipeline.desktop import uia
    wins = [h for h in uia.windows(pid) if win32gui.GetWindowText(h).strip()]
    if not any(win32gui.GetWindowText(h).startswith(MAIN_TITLE) for h in wins):
        raise RuntimeError(f"pid {pid} shows no main window (handle {hwnd} kept since the open)")
    for h in wins:
        win32gui.ShowWindow(h, win32con.SW_HIDE)
    return wins


def _minimize(hwnd, pid=None):
    """Minimize ours without activating it. With `pid`, only a window that process still owns: Tableau replaces its
    windows, and a handle kept since the open may now be another program's (R108 review A); then the process's own
    main windows are minimized instead, and none found raises."""
    import win32con
    import win32gui
    import win32process
    if pid is not None and win32process.GetWindowThreadProcessId(hwnd)[1] != pid:
        from pipeline.desktop import uia
        mains = [h for h in uia.windows(pid) if win32gui.GetWindowText(h).startswith(MAIN_TITLE)]
        if not mains:
            raise RuntimeError(f"window {hwnd} is no longer pid {pid}'s, and pid {pid} shows no main window")
        for h in mains:
            win32gui.ShowWindow(h, win32con.SW_SHOWMINNOACTIVE)
        return
    win32gui.ShowWindow(hwnd, win32con.SW_SHOWMINNOACTIVE)


def our_windows():
    """The window handles of the session's Tableau, for screen.clear(keep=...): it isn't moved off the capture monitor
    as another program's window is. Empty when nothing is ours."""
    rec = read()
    if not ours(rec)[0] or not untouched(rec)[0]:     # one someone may have used is moved off like any other window
        return set()
    from pipeline.desktop import uia
    return set(uia.windows(rec["pid"]))


# -- the processes (read only) -----------------------------------------------------------------------------------
def snapshot():
    """Every running process as (pid, parent pid, exe name), from one Toolhelp snapshot (as tableau._parent reads)."""
    class PE(ctypes.Structure):
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_char * 260)]
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = (wintypes.DWORD, wintypes.DWORD)
    k32.Process32First.argtypes = k32.Process32Next.argtypes = (wintypes.HANDLE, ctypes.POINTER(PE))
    k32.CloseHandle.argtypes = (wintypes.HANDLE,)
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)        # TH32CS_SNAPPROCESS
    if snap in (None, 0, ctypes.c_void_p(-1).value):
        return []
    out = []
    try:
        e = PE()
        e.dwSize = ctypes.sizeof(PE)
        ok = k32.Process32First(snap, ctypes.byref(e))
        while ok:
            out.append((e.th32ProcessID, e.th32ParentProcessID, e.szExeFile.decode("mbcs", "replace")))
            ok = k32.Process32Next(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


def tableaus(procs=None, ident=None):
    """Every tableau.exe now: [{"pid", "parent", "created" (epoch s), "ours"}], oldest first. Read only: the list for
    the log and for `list`; a process that isn't ours is never used for anything else."""
    rec = read()
    mine = rec["pid"] if ours(rec, ident)[0] else None
    out = []
    for pid, parent, name in (snapshot() if procs is None else procs):
        if name.lower() != "tableau.exe":
            continue
        i = (ident or _ident)(pid)
        out.append({"pid": pid, "parent": parent, "created": i[1] if i else None, "ours": pid == mine})
    return sorted(out, key=lambda p: (p["created"] or 0, p["pid"]))


def spawned(pid, since, procs=None, ident=None):
    """The tableau.exe processes that `pid` itself started at or after `since` (epoch s): Tableau opens a workbook in a
    new window of a new process when the one in front isn't blank, which is a launch again."""
    out = []
    for p, parent, name in (snapshot() if procs is None else procs):
        if name.lower() == "tableau.exe" and parent == pid and p != pid:
            i = (ident or _ident)(p)
            if i and i[1] >= int(since) - 1:
                out.append(p)
    return out


def dialog_folders(version=None):
    """Tableau's remembered Open dialog folders, one per kind (HKCU\\Software\\Tableau\\Tableau <version>\\FileDialog:
    Workbook, Database, Image). Read only. {} when the key isn't there."""
    import winreg
    from pipeline.desktop import tableau
    key = rf"Software\Tableau\Tableau {version or tableau.VERSION}\FileDialog"
    out = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0, winreg.KEY_READ) as k:
            i = 0
            while True:
                try:
                    name, value, _ = winreg.EnumValue(k, i)
                except OSError:
                    break
                out[name] = value
                i += 1
    except OSError:
        return {}
    return out


# -- what Tableau shows ------------------------------------------------------------------------------------------
class Ui:
    """The few things reuse() reads and sends, on the real desktop: UI Automation to find, real input to act, every
    key and click only into the process `pid` (ensure_ours). The tests pass a stand-in that plays Tableau."""

    def titles(self, pid):
        """(window handle, title) of the process's visible top-level windows, front first; untitled ones too."""
        import win32gui
        from pipeline.desktop import uia
        return [(h, win32gui.GetWindowText(h)) for h in uia.windows(pid)]

    def names(self, pid):
        """The name of every element the process shows (for the licence dialog's text)."""
        from pipeline.desktop import uia
        return [f.name for f in uia.everything(pid) if f.name]

    def find(self, pid, spec):
        from pipeline.desktop import uia
        return uia.find(pid, spec)

    def buttons(self, pid):
        from pipeline.desktop import uia
        return [f for f in uia.everything(pid) if f.type == "Button" and f.visible()]

    def click(self, pid, f):
        from pipeline.desktop import inputs
        from pipeline.desktop.runner import ensure_ours
        x, y = (f.box[0] + f.box[2]) / 2, (f.box[1] + f.box[3]) / 2
        inputs.move(x, y)
        time.sleep(0.2)
        ensure_ours(pid, (x, y))
        inputs.click()

    def press(self, pid, combo):
        from pipeline.desktop import inputs
        from pipeline.desktop.runner import ensure_ours
        ensure_ours(pid)
        inputs.press(combo)

    def type(self, pid, text):
        """Typed TYPE_CHUNK characters at a time, our window checked in front before each (at most one chunk can
        go astray if focus moves, and the read-back then fails)."""
        from pipeline.desktop import inputs
        from pipeline.desktop.runner import ensure_ours
        for i in range(0, len(text), TYPE_CHUNK):
            ensure_ours(pid)
            inputs.type_text(text[i:i + TYPE_CHUNK], TYPE_DELAY_MS)

    def minimized(self, hwnd):
        import win32gui
        return bool(win32gui.IsIconic(hwnd))

    def owner(self, hwnd):
        """The pid that owns the window, None when it is gone."""
        import win32gui
        import win32process
        return win32process.GetWindowThreadProcessId(hwnd)[1] if win32gui.IsWindow(hwnd) else None

    def shown(self, hwnd):
        import win32gui
        return bool(win32gui.IsWindowVisible(hwnd))

    def text(self, hwnd):
        import win32gui
        return win32gui.GetWindowText(hwnd)

    def show_min(self, hwnd):
        """Shown again minimized, not activated: on the taskbar, never in front of anyone's window."""
        import win32con
        import win32gui
        win32gui.ShowWindow(hwnd, win32con.SW_SHOWMINNOACTIVE)

    def value(self, f):
        """An edit box's text (UI Automation's Value), or None when it can't be read."""
        from pipeline.desktop.uia import U
        try:
            v = f.el.GetCurrentPropertyValue(U.UIA_ValueValuePropertyId)
        except Exception:                               # noqa: BLE001 (a box that closed while it was read)
            return None
        return v if isinstance(v, str) else None

    def place(self, hwnd):
        from pipeline.desktop import tableau
        tableau.place(hwnd)

    def front(self, pid, hwnd):
        from pipeline.desktop import tableau
        return tableau.front(hwnd, pid)

    def ident(self, pid):
        return _ident(pid)

    def spawned(self, pid, since):
        return spawned(pid, since)

    def dialog_folders(self):
        return dialog_folders()

    def sleep(self, s):
        time.sleep(s)

    def now(self):
        return time.time()


def licence_dialog(pid, ui=None, deep=False):
    """The licence dialog's title (or, with deep, its text) when this Tableau shows it, else None. Read only: window
    titles, and with deep the names of what the windows hold (one pass of UI Automation). A window that can't be read
    reads as none: the take's first click then stops on it, as before."""
    ui = ui or Ui()
    try:
        for _, t in ui.titles(pid):
            if any(w in t.lower() for w in LICENCE_TITLES):
                return t
        if deep:
            for n in ui.names(pid):
                if any(w in n.lower() for w in LICENCE_TEXTS):
                    return n
    except Exception as err:                            # noqa: BLE001 (a window closing while it is read)
        print(f"one Tableau (R624): the licence check couldn't read pid {pid} ({type(err).__name__}: {err})")
    return None


def main_of(pid, ui):
    """(handle, title) of the process's main window: the first, front to back, whose title starts with "Tableau"
    (a dialog's doesn't: "Open", "License Has Changed"). None when it shows none."""
    return next(((h, t) for h, t in ui.titles(pid) if t.startswith(MAIN_TITLE)), None)


def extras(pid, main, ui):
    """The titles of the process's other titled windows: a dialog (modal: nothing else answers until it is closed)."""
    return [t for h, t in ui.titles(pid) if h != main and t.strip()]


def describe(pid, ui):
    """What the process shows, for a Distrust's message: its window titles and its buttons' names."""
    try:
        titles = [t for _, t in ui.titles(pid) if t.strip()]
        buttons = sorted({f.name for f in ui.buttons(pid) if f.name})[:30]
        return f"windows {titles}; buttons {buttons}"
    except Exception as err:                            # noqa: BLE001
        return f"(couldn't be read: {err})"


def _clean(name):
    return name.replace("&", "").strip().lower()


def save_prompt_no(buttons, main):
    """The save prompt's button that keeps nothing (SAVE_NO), or None when no save prompt is up. A prompt is known by
    its buttons, never by one name alone: a No (or Don't Save) beside a Yes (or Save) and a Cancel; or, in a window of
    its own (not the main window), a No beside a Yes, a Save or a Cancel in that same window (R108 review A: a lone No
    in some other dialog of ours is never clicked)."""
    names = {_clean(b.name) for b in buttons}
    no = [b for b in buttons if _clean(b.name) in SAVE_NO]
    if not no:
        return None
    for b in no:
        h = getattr(b, "hwnd", None)
        if h in (None, main):
            continue
        beside = {_clean(o.name) for o in buttons if getattr(o, "hwnd", None) == h}
        if beside & {"yes", "save", "cancel"}:
            return b
    if "cancel" in names and ({"yes", "save"} & names):
        return no[0]
    return None


def _wait(ui, timeout_s, fn, step=0.25):
    """fn()'s first truthy result within timeout_s, else None."""
    end = ui.now() + timeout_s
    while True:
        got = fn()
        if got:
            return got
        if ui.now() >= end:
            return None
        ui.sleep(step)


def _guard_licence(pid, ui):
    lic = licence_dialog(pid, ui)
    if lic:
        raise LicenceDialog(f"the pipeline's Tableau shows {lic!r}; nothing clicked or typed (R4)")


def close_workbook(pid, main, title, ui, say=print):
    """File > Close in our Tableau: the workbook goes and the blank start page stays, in the same process. A save
    prompt is answered with its No (or Don't Save) button, never Save: the run folder's workbook is the take's own
    record, and whatever is unsaved belongs to a take that is over. Returns what it answered."""
    f = ui.find(pid, MENU_FILE)
    if f is None:
        raise Distrust(f"the File menu wasn't found ({describe(pid, ui)})")
    ui.click(pid, f)
    c = _wait(ui, MENU_S, lambda: ui.find(pid, MENU_CLOSE))
    if c is None:
        ui.press(pid, "Escape")
        raise Distrust("File > Close wasn't in the File menu")
    ui.click(pid, c)
    answered = []

    def closed():
        _guard_licence(pid, ui)
        now = [t for _, t in ui.titles(pid) if t.strip()]
        if title not in now and any(BLANK_TITLE.fullmatch(t) for t in now):
            return True
        if not answered:
            no = save_prompt_no(ui.buttons(pid), main)
            if no is not None:
                lic = licence_dialog(pid, ui, deep=True)    # its text too, once, before the only click on a dialog
                if lic:
                    raise LicenceDialog(f"the pipeline's Tableau shows {lic!r}; nothing clicked or typed (R4)")
                ui.click(pid, no)
                answered.append(no.name)
                say(f"one Tableau (R624): the save prompt answered {no.name!r} (nothing saved)")
        return False
    if not _wait(ui, CLOSE_S, closed):
        raise Distrust(f"the old workbook ({title!r}) didn't close in {CLOSE_S:g} s ({describe(pid, ui)})")
    return answered


def open_workbook(pid, wb_path, ready, ui, since, say=print):
    """Ctrl+O in our Tableau (its start page up), the workbook's full path typed into the Open dialog's File name box
    (R18: typed, never browsed), read back, Enter; then the window titled with the workbook and its ready control.
    Returns the main window's handle."""
    path_ = str(Path(wb_path).resolve())
    ui.press(pid, "Control+O")
    box = _wait(ui, DIALOG_S, lambda: ui.find(pid, FILE_NAME))
    if box is None:                                     # the key brought no dialog: the menu
        f = ui.find(pid, MENU_FILE)
        if f is not None:
            ui.click(pid, f)
            o = _wait(ui, MENU_S, lambda: ui.find(pid, MENU_OPEN))
            if o is not None:
                ui.click(pid, o)
                box = _wait(ui, DIALOG_S, lambda: ui.find(pid, FILE_NAME))
            else:
                ui.press(pid, "Escape")
    if box is None:
        raise Distrust(f"no Open dialog after Ctrl+O or File > Open... ({describe(pid, ui)})")
    ui.click(pid, box)
    ui.press(pid, "Control+A")
    ui.type(pid, path_)
    ui.sleep(0.3)
    got = ui.value(ui.find(pid, FILE_NAME) or box)
    if got is not None and got != path_ and got.lower().startswith(path_.lower()):
        ui.press(pid, "Delete")                         # the box completed the name with a longer one, selected
        ui.sleep(0.2)
        got = ui.value(ui.find(pid, FILE_NAME) or box)
    if got is None or got.lower() != path_.lower():
        ui.press(pid, "Escape")
        raise Distrust(f"the Open dialog's File name box reads {got!r}, not the path typed ({path_})")
    ui.press(pid, "Enter")
    stem = Path(wb_path).stem

    def up():
        _guard_licence(pid, ui)
        new = ui.spawned(pid, since)
        if new:
            raise Distrust(f"Tableau opened the workbook in a new process (pid {new}): that is a launch again")
        m = main_of(pid, ui)
        if m and stem in m[1] and (not ready or ui.find(pid, ready) is not None):
            return m
        return None
    m = _wait(ui, OPEN_S, up, step=0.5)
    if not m:
        raise Distrust(f"{Path(wb_path).name} wasn't open and ready in {OPEN_S:g} s ({describe(pid, ui)})")
    def others():
        now = main_of(pid, ui)
        return extras(pid, now[0], ui) if now else ["(no main window)"]
    if not _wait(ui, QUIET_S, lambda: not others(), step=0.5):
        raise Distrust(f"after the open Tableau still shows {others()}")
    return main_of(pid, ui)[0]


def reuse(rec, wb_path, ready, ui=None, say=print):
    """Open `wb_path` in the session's Tableau instead of launching one (R624). Every step is checked, in this order;
    what can't be verified raises Distrust (the caller closes ours and launches fresh), and the licence dialog raises
    LicenceDialog before any key or click is sent:
      the process is still the one the session launched; no licence dialog; its main window back on the capture
      monitor and in front; no dialog left by an earlier take; the old workbook closed (File > Close, a save prompt
      answered No); the start workbook opened (Ctrl+O, the path typed and read back); the window titled with it and
      the ready control showing; still the same process and no second one started; nothing else left open;
      Tableau's Open dialog folders for data and pictures as they were.
    Returns (pid, main window handle, notes)."""
    ui = ui or Ui()
    pid, t0 = rec["pid"], ui.now()
    ok, why = ours(rec, ui.ident)
    if not ok:
        raise Distrust(why)
    lic = licence_dialog(pid, ui, deep=True)
    if lic:
        raise LicenceDialog(f"the pipeline's Tableau shows {lic!r}; nothing clicked or typed (R4)")
    show_left(rec, ui)                          # the last take hid it (leave): minimized again, then placed in front
    m = main_of(pid, ui)
    if m is None:
        raise Distrust(f"the pipeline's Tableau shows no main window ({describe(pid, ui)})")
    main, title = m
    ui.place(main)
    if not ui.front(pid, main):
        raise Distrust("the pipeline's Tableau couldn't be brought to the front")
    left = extras(pid, main, ui)
    if left:
        raise Distrust(f"it still shows {left}, left open by an earlier take")
    folders = ui.dialog_folders()
    notes = {"was": title, "save_prompt": []}
    if not BLANK_TITLE.fullmatch(title):
        notes["save_prompt"] = close_workbook(pid, main, title, ui, say)
    m = main_of(pid, ui)
    if m is None or not BLANK_TITLE.fullmatch(m[1]):
        raise Distrust(f"Tableau isn't on its blank start page after File > Close ({describe(pid, ui)})")
    if not ui.front(pid, m[0]):
        raise Distrust("the pipeline's Tableau lost the front after File > Close")
    hwnd = open_workbook(pid, wb_path, ready, ui, t0, say)
    ok, why = ours(rec, ui.ident)
    if not ok:
        raise Distrust(f"after the open: {why}")
    new = ui.spawned(pid, t0)
    if new:
        raise Distrust(f"Tableau started another process during the open (pid {new})")
    if folders:
        after = ui.dialog_folders()
        moved = {k: (v, after.get(k)) for k, v in folders.items() if k != "Workbook" and after.get(k) != v}
        if moved:
            raise Distrust(f"the open changed Tableau's Open dialog folders {moved}: a take's own dialogs would open "
                           "elsewhere")
        if after.get("Workbook") != folders.get("Workbook"):
            notes["workbook_folder"] = [folders.get("Workbook"), after.get("Workbook")]
            say(f"one Tableau (R624): Tableau's Workbook dialog folder is now {after.get('Workbook')} (was "
                f"{folders.get('Workbook')}); an exercise that shows File > Open, Save As or Connect > More... on "
                "camera needs desktop.fresh")
    notes["seconds"] = round(ui.now() - t0, 1)
    return pid, hwnd, notes


# -- the first picture -------------------------------------------------------------------------------------------
def start_key(wb_path, scale):
    """The name a start workbook's first frame is filed under: its content (the workbook's XML: a build is repeatable
    byte for byte), the scale, Tableau's version and the frame's size. Another start, scale or version: another key."""
    from pipeline.desktop import tableau
    xml, _ = tableau.workbook_parts(wb_path)
    h = hashlib.sha256()
    h.update(xml.encode("utf-8"))
    h.update(f"|{float(scale):g}|{tableau.VERSION}|{FRAME[0]}x{FRAME[1]}".encode())
    return h.hexdigest()[:24]


def frames_dir():
    return folder() / "tableau_starts"


def frame_file(key):
    return frames_dir() / f"{key}.png"


def frame_on_file(key):
    return frame_file(key).exists()


def file_frame(key, image, about):
    """A fresh launch's first frame, filed for later reuses to be compared with (take.main, once pre-flight passed)."""
    frames_dir().mkdir(parents=True, exist_ok=True)
    tmp = frames_dir() / f"{key}.{os.getpid()}.tmp.png"
    image.save(tmp)
    tmp.replace(frame_file(key))
    (frames_dir() / f"{key}.json").write_text(json.dumps({"filed": _now(), **about}, indent=1, default=str),
                                              encoding="utf-8")
    return frame_file(key)


def frame_diff(a, b):
    """Two grabs of the capture monitor compared: {"share": differing pixels over all, "box": their bounding box
    (l, t, r, b) or None, "box_share": the box's area over the frame's}. A pixel differs when any channel is more
    than FRAME_TOL apart. Another size: everything differs."""
    import numpy as np
    x, y = np.asarray(a.convert("RGB"), dtype=np.int16), np.asarray(b.convert("RGB"), dtype=np.int16)
    if x.shape != y.shape:
        return {"share": 1.0, "box": None, "box_share": 1.0, "why": f"sizes {a.size} and {b.size}"}
    d = (np.abs(x - y) > FRAME_TOL).any(axis=2)
    n = int(d.sum())
    if not n:
        return {"share": 0.0, "box": None, "box_share": 0.0}
    rows, cols = np.where(d.any(axis=1))[0], np.where(d.any(axis=0))[0]
    box = (int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1)
    return {"share": round(n / d.size, 5), "box": box,
            "box_share": round((box[2] - box[0]) * (box[3] - box[1]) / d.size, 5)}


def frame_same(diff):
    """A reuse's first picture is a fresh launch's: few pixels differ, and those in one small place."""
    return diff["share"] <= FRAME_SHARE_MAX and diff["box_share"] <= FRAME_BOX_MAX


def grab_start(pid, hwnd):
    """The capture monitor as the take will first record it: our Tableau in front, the real pointer parked off the
    monitor (a control under it would light up), a moment for the redraw."""
    from pipeline.capture import screen
    from pipeline.desktop import tableau
    from pipeline.desktop.runner import grab
    screen.park_pointer()
    tableau.front(hwnd, pid)
    time.sleep(0.5)
    return grab()


def compare_start(key, image):
    """(diff, same) of `image` against the fresh launch's frame filed under `key`; (None, None) when none is filed."""
    if not frame_on_file(key):
        return None, None
    from PIL import Image
    with Image.open(frame_file(key)) as ref:
        diff = frame_diff(ref, image)
    return diff, frame_same(diff)


# -- the command line --------------------------------------------------------------------------------------------
def _when(epoch):
    return datetime.fromtimestamp(epoch).strftime("%Y-%m-%d %H:%M:%S") if epoch else "?"


def main(argv):
    cmd = argv[0] if argv else "show"
    rec = read()
    ok, why = ours(rec)
    if cmd == "show":
        print(f"one Tableau (R624) is {'ON' if enabled() else 'OFF'} for a take without a flag "
              f"({ENV}={os.environ.get(ENV, '(unset)')}, default {'on' if DEFAULT_ON else 'off'})")
        if not rec:
            print(f"no session file ({path()}): no Tableau is the pipeline's")
        else:
            print(f"session file {path()}:")
            print(f"  pid {rec.get('pid')}, launched {rec.get('created')}, scale {rec.get('scale')}, "
                  f"Tableau {rec.get('version')}")
            print(f"  workbook {rec.get('workbook')}")
            print(f"  opens {[(o.get('how'), o.get('at', '')[11:19]) for o in rec.get('opens') or []]}")
            print(f"  in use by {rec.get('in_use')}; left {rec.get('left')}")
            print("  RUNNING and ours" if ok else f"  NOT usable: {why}")
    elif cmd == "list":
        rows = tableaus()
        for p in rows:
            print(f"pid {p['pid']:>6}  started {_when(p['created'])}  parent {p['parent']:>6}  "
                  f"{'OURS (the session file)' if p['ours'] else 'not ours: never touched'}")
        if not rows:
            print("no tableau.exe is running")
    elif cmd == "close":
        anyway = "--anyway" in argv
        if not rec:
            print("no session file: nothing to close")
        elif ok and in_use_by_another(rec) and not anyway:
            print(f"not closed: a take is using it now ({(rec.get('in_use') or {}).get('run')}); --anyway closes it")
            return 1
        elif ok and not anyway and not (u := untouched(rec))[0]:
            hand_over(rec, u[1])
            print("not closed: it may hold someone's work; the session is forgotten instead (--anyway closes it)")
        elif close_ours(rec):
            print(f"closed the pipeline's Tableau (pid {rec['pid']}); session file removed")
        else:
            print(f"nothing closed ({why}); stale session file removed")
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main(sys.argv[1:]))
