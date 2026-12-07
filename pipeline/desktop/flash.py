"""The sync flash for a desktop take (SPEC §5.3): a topmost orange window over the whole capture monitor for a moment,
logged as a sync_marker event as the browser's page flash is. It fills the monitor, so pipeline.post.s1_report
calibrates the log's coordinates (capture-monitor px) to origin 0, 0 at scale 1.
"""
import time
import tkinter as tk

from pipeline.config import CAPTURE_MONITOR_X, FRAME
from pipeline.desktop import inputs  # noqa: F401  (per-monitor DPI aware before Tk measures anything)

SETTLE_S = 0.05                # the window is composited by the next frame or two


def flash(log, label, hold=0.4):
    """Show the flash, log it, take it away. Returns the logged t_mono of its appearance."""
    w, h = FRAME
    root = tk.Tk()
    root.overrideredirect(True)
    root.configure(bg="#ED7D31")
    root.geometry(f"{w}x{h}+{CAPTURE_MONITOR_X}+0")
    root.attributes("-topmost", True)
    root.update()
    time.sleep(SETTLE_S)
    root.update()
    t_on = log.now()
    time.sleep(hold)
    root.destroy()
    time.sleep(SETTLE_S)
    t_off = log.now()
    log.event("sync_marker", None, t=t_on, detail={"label": label, "t_off": t_off, "client_w": w, "client_h": h,
                                                   "inner_w": w, "inner_h": h})
    return t_on
