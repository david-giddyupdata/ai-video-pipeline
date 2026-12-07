"""Record (or rehearse) a desktop app's take: Tableau Desktop (R466 to R468).

    python -m pipeline.desktop.take <ex>/steps_full.json --rehearse [--to=<step id>] [--keep-open]
    python -m pipeline.desktop.take <ex>/steps_full.json [--keep-open]       # a take: OBS, flashes, the report
          [--one-tableau | --no-one-tableau] [--fresh] [--close]             # R624, below

Both: the capture monitor cleared of other windows (R89; David's own Tableau windows move off it and come back), the
step list's start workbook built fresh into the run folder from the Solution (pipeline.desktop.tableau.build), a
Tableau process of the take's own opened on it at 125% (R468) and maximized on the capture monitor, pre-flight, then
the steps through DesktopRunner with the real mouse and keyboard (R467) and the input guard on. Afterwards the
workbook is saved (Ctrl+S, off camera) and its sheet compared with the Solution's (end_check.json), the take's Tableau
closed and the windows put back.

A launch that meets Tableau's "License Has Changed" dialog is never clicked or typed at (R4): that Tableau is closed,
150 s pass and it is launched again, three launches in all, then the take stops (launch_app; before 2026-11-18 the
take went on and failed at its first click).

R624, one Tableau for every take (pipeline.desktop.session; on with AIDV_ONE_TABLEAU=1 or --one-tableau, off with
AIDV_ONE_TABLEAU=0 or --no-one-tableau, session.DEFAULT_ON otherwise): the take's Tableau stays open, hidden (no window,
no taskbar button; R108 review B2a), when the take ends, and the next take or rehearsal opens its start workbook in it (File > Close, then Ctrl+O with the path
typed) instead of launching Tableau again. Only a Tableau the pipeline launched is ever reused or closed (its pid,
exe and creation time in runs/_desktop/tableau_session.json); the reuse is checked step by step and against a fresh
launch's first frame of the same start workbook, and whatever can't be verified closes ours and launches fresh.
Before any of that, ours must be as the last take left it (session.untouched: still hidden, that take's workbook,
nothing else open); if not, someone may have used it, and it is handed over (shown again minimized, the session
forgotten) and this take launches; with session.HANDED_OVER_MAX handed-over Tableaus still running, the take stops
before launching another (session.PileUp, naming them). --fresh (or the step list's desktop.fresh): this take launches fresh (ours closed first). --close: ours is
closed at the take's end. --keep-open: it stays where it is, on screen, handed over (no later take reuses or closes
it). open.json in the run folder says how it was opened.

A take also: OBS through the AIDV profile (cursor capture off), the take lock while it records (final_remotion waits),
the orange flash over the whole monitor at the start and end, then pipeline.post.s1_report (calibration, raw.mp4,
debug_boxes.mp4, stills). A rehearsal records nothing: runs/_rehearse/<prefix>_<date>_NN with runlog.jsonl,
stills/<step>.png and rehearse.json.
"""
import hashlib
import json
import platform
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

from pipeline.capture import screen
from pipeline.config import CAPTURE_MONITOR_X, EXERCISES, FRAME
from pipeline.desktop import inputs, session, tableau, uia
from pipeline.desktop.runner import DesktopContext, DesktopPage, DesktopRunner, grab, unsupported
from pipeline.driver.runlog import RunLog
from pipeline.driver.runner import load_steps
from pipeline.s1 import TakeLock, narration_lengths, new_rehearse_dir, new_run_dir, not_built, run_steps

PLACE_SETTLE_S = 3.0           # the maximized window redraws its view before pre-flight reads it


def workbook_for(doc, run_dir):
    """The take's start workbook, built fresh into run_dir/workbook/. With start_from (G1, Journey 2's chained
    exercises), resolve_start picks its base and what it carries, and start_from.json beside it says which (the line
    says the piece was made in the earlier video, W34)."""
    wb = doc["desktop"]["workbook"]
    out = run_dir / "workbook" / (wb.get("name") or Path(wb["solution"]).name)
    start = resolve_start(wb)
    if wb.get("start_from"):
        out.parent.mkdir(parents=True, exist_ok=True)
        (out.parent / "start_from.json").write_text(json.dumps(start, indent=2, default=str), encoding="utf-8")
        print("start:", start["why"])
    return tableau.build(start["base"], wb["sheet"], out, wb.get("empty_like"), wb.get("drop", []),
                         wb.get("worksheet_font"), wb.get("hide_cards", []), wb.get("style_sheets"),
                         wb.get("empty_dashboard", False), wb.get("plain_fields", []),
                         wb.get("plain_titles", False), wb.get("keep_fit", False), carry=start["carry"],
                         from_take=start["route"] == "take")


def _refused(p, refuse):
    """`p` is one of `refuse`'s workbooks or under one of its folders (the course's, the check copies')."""
    rp = Path(p).resolve()
    for r in refuse:
        r = Path(r).resolve()
        if rp == r or r in rp.parents:
            return True
    return False


def take_workbook(spec, root=None, refuse=()):
    """(path or None, why) of the earlier video's saved take that `spec` names: a .twb/.twbx; a file (TAKE_PASSED) or
    folder holding one whose text names it; or an exercise, whose video.json's `work` folder holds TAKE_PASSED (BRIEF:
    each video job writes it when its take's end check passes). In a TAKE_PASSED, the last workbook path that exists
    and isn't refused (`refuse`: the course folder, the exercises' check copies, the else workbook): a line naming the
    Solution or the check copy beside the take's own path never makes the Solution the start, and a retake's appended
    line wins (Fable g12, S2)."""
    root = Path(root) if root else EXERCISES.parent
    if not spec:
        return None, "no take named"
    p = Path(spec)
    p = p if p.is_absolute() else root / p
    if p.suffix in (".twb", ".twbx"):
        return (p, f"the take workbook {p}") if p.exists() else (None, f"{p} isn't there")
    if not p.exists():
        vj = EXERCISES / str(spec) / "video.json"
        if not vj.exists():
            return None, f"{spec!r} is no workbook, file, folder or exercise here"
        work = json.loads(vj.read_text(encoding="utf-8")).get("work")
        if not work:
            return None, f"{vj} names no work folder"
        p = root / work
    if p.is_dir():
        p = p / "TAKE_PASSED"
    if not p.exists():
        return None, f"no {p.name} at {p.parent} (the earlier take hasn't passed its end check)"
    import re
    found, refused = None, []
    for m in re.finditer(r"([A-Za-z]:[\\/][^\r\n\"'<>|?*]*?\.twbx?)\b", p.read_text(encoding="utf-8")):
        wbp = Path(m.group(1).strip())
        if not wbp.exists():
            continue
        if _refused(wbp, refuse):
            refused.append(f"{wbp.name} (a course or check workbook)")
        elif wbp.parent.name == "workbook" and not _end_check_passed(wbp.parent.parent):
            refused.append(f"{wbp.name} (its run's end check didn't pass: a start, not a saved take)")
        else:
            found = wbp
    if found:
        return found, f"the earlier take's workbook {found} (from {p})"
    if refused:
        return None, f"{p} names only {', '.join(refused)}, not a take's"
    return None, f"{p} names no workbook that is still there (moved to G:? use its Solution)"


def _has_table_calc(workbook, sheet):
    """The check workbook's worksheet `sheet` uses a table calculation (a <table-calc> in its own XML)."""
    try:
        xml, _ = tableau.workbook_parts(workbook)
    except (OSError, KeyError, StopIteration):
        return False
    ws = tableau._block(xml, "worksheet", sheet)
    return bool(ws) and "<table-calc " in ws.group(0)


def _end_check_passed(run_dir):
    """A take's run folder whose end_check.json says the workbook was saved and passed: its workbook/ file is then the
    take's end (the end check saves over the start it opened). A run that never got there holds only its start
    (Fable g2fix, S1)."""
    f = Path(run_dir) / "end_check.json"
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool(d.get("ok")) and d.get("saved", True) is not False


def resolve_start(wb, root=None):
    """G1: where the start comes from. {"route", "base", "carry", "why"}:
      route "plain": no start_from, the base is `solution` (a Starter or a Solution) as before.
      route "take": start_from.take found (take_workbook) and holding every piece start_from.carry names: the base is the
        earlier take's own saved workbook (the viewer's workbook as the last video left it), nothing grafted.
      route "carry": otherwise the base is `solution` (the Starter) with start_from.carry's pieces copied from
        start_from.else: a workbook path, or "solution" (the course Solution beside the Starter, the default)."""
    sf = wb.get("start_from")
    if sf is None:
        return {"route": "plain", "base": wb["solution"], "carry": None, "why": "the base as it is"}
    bad = [k for k in sf if k not in ("take", "else", "carry")]
    if bad:
        raise ValueError(f"start_from {bad}: only take, else, carry")
    pieces = {k: list(v) for k, v in (sf.get("carry") or {}).items()}
    bad = [k for k in pieces if k not in tableau.CARRY_KEYS[1:]]
    if bad:
        raise ValueError(f"start_from.carry {bad}: only {tableau.CARRY_KEYS[1:]}")
    if not sum((v for k, v in pieces.items() if k != "keep_calcs"), []):   # {} or a take with no pieces would start
                                                                           # on the bare Starter
        raise ValueError("start_from names no pieces to carry (carry: parameters, datasources or sheets); without "
                         "them it isn't a chained start: drop start_from (Fable g12, N5)")
    root_ = Path(root) if root else EXERCISES.parent
    other = sf.get("else", "solution")
    src = tableau.course_solution(wb["solution"]) if other == "solution" else Path(other)
    if src is not None and not Path(src).is_absolute():
        src = root_ / src                              # as `take` is (Fable g12, N6)
    base = Path(wb["solution"]).resolve()
    course = [base.parent.parent] if base.parent.name == "Starters" else [base]   # Starters/, Solutions/ (g2fix N3)
    refuse = [*course, EXERCISES, *([src] if src else []), *(Path(wb[k]) for k in ("check_against",) if wb.get(k))]
    take, why = take_workbook(sf.get("take"), root, refuse) if sf.get("take") else (None, "no take named")
    if take:
        lacks = _lacks(take, pieces)
        if not lacks:
            return {"route": "take", "base": str(take), "carry": None, "pieces": pieces, "why": why,
                    "parameter_values": _param_values(take, pieces)}
        why = f"{take} lacks {', '.join(lacks)}"
    if src is None or not Path(src).exists():
        raise ValueError(f"start_from: {why}, and its else ({other!r}) is no workbook here")
    carry = {"from": str(src), **pieces}
    return {"route": "carry", "base": wb["solution"], "carry": carry, "pieces": pieces,
            "why": f"{why}: the Starter with {', '.join(sum((v for k, v in pieces.items() if k != 'keep_calcs'), []))}"
                   f" from {src}",
            "parameter_values": _param_values(src, pieces), "calcs_left_behind": tableau.calcs_left_behind(carry)}


def _param_values(workbook, pieces):
    """The carried parameters' current values in `workbook`, for start_from.json: the two routes can start a parameter
    at different values (the take's, the Solution's), and the end check compares it (Fable g12, S3)."""
    if not pieces.get("parameters"):
        return {}
    import html
    xml, _ = tableau.workbook_parts(workbook)
    cols = {html.unescape(c): el for c, el in tableau.param_columns(xml).values()}
    out = {}
    for p in pieces["parameters"]:
        el = cols.get(p)
        v = tableau._attrs(el[len("<column "):].split(">")[0].rstrip("/ ")).get("value") if el else None
        out[p] = html.unescape(v) if v is not None else None
    return out


def _lacks(workbook, pieces):
    """The pieces (start_from.carry's names) `workbook` hasn't."""
    xml, _ = tableau.workbook_parts(workbook)
    caps = {c for c, _ in tableau.param_columns(xml).values()}
    dss = {(c or n) for n, (c, _) in tableau.ds_blocks(xml).items()}
    out = [f"parameter {p}" for p in pieces.get("parameters", []) if p not in caps]
    out += [f"data source {d}" for d in pieces.get("datasources", []) if d not in dss]
    out += [f"sheet {s}" for s in pieces.get("sheets", []) if not tableau._block(xml, "worksheet", s)]
    return out


def preflight(pid, hwnd, doc):
    """[(ok, message)] for the take's window: maximized on the capture monitor, nothing over it, in front, ready."""
    out = []
    import win32gui
    l, t, r, b = win32gui.GetWindowRect(hwnd)
    out.append((l <= CAPTURE_MONITOR_X + 8 and r >= CAPTURE_MONITOR_X + FRAME[0] - 8 and t <= 8 and b >= FRAME[1] - 8,
                f"Tableau maximized on the capture monitor {(l, t, r, b)}"))
    others = [w for w in screen.covering(keep={hwnd}) if w["hwnd"] not in uia.windows(pid)]
    out.append((not others, "nothing else on the capture monitor" + (f": {others}" if others else "")))
    from pipeline import preflight as pf                 # build 4a: any size, layered and tool windows too (05-A take01)
    out.append(pf.foreign_check(pf.capture_monitor()["Monitor"], own_pids={pid}, own_hwnds={hwnd}))
    out.append((tableau.front(hwnd, pid), "Tableau in front"))
    lic = session.licence_dialog(pid)       # R624: it can come up in a Tableau that has stood open (2026-11-06, mid-drag)
    out.append((lic is None, "no licence dialog" + (f": Tableau shows {lic!r} (never clicked, R4)" if lic else "")))
    ready = doc["desktop"].get("ready")
    if ready:                 # the exercise's own sign that its start state is up (01-A: no fields, a link)
        out.append((uia.find(pid, ready) is not None, f"ready: {ready}"))
    else:
        pane = uia.find(pid, "uia=aid:m_commonTree")
        out.append((pane is not None, "the Data pane shows its fields"))
    return out


def log_header(log, run_dir, doc, steps_path, captures, tool_versions):
    log.header(
        run_id=run_dir.name, exercise=doc["exercise"], steps_version=doc["version"],
        steps_sha256=hashlib.sha256(steps_path.read_bytes()).hexdigest(),
        started_wall=datetime.now(timezone.utc).astimezone().isoformat(timespec="milliseconds"),
        variables=doc["variables"],
        machine={"windows_scaling_pct": 100, "capture_monitor": "DISPLAY1", "monitor_px": {"w": FRAME[0], "h": FRAME[1]}},
        browser={"channel": "tableau-desktop", "version": tableau.VERSION,
                 "viewport_css": {"w": FRAME[0], "h": FRAME[1]}, "device_scale_factor": 1.0,
                 "browser_zoom_pct": 100, "tab_layout": "none"},
        captures=captures,
        tools={"python": platform.python_version(), "tableau": tableau.VERSION,
               "qt_scale_factor": str(doc["desktop"].get("scale", tableau.SCALE)), "opencv": version("opencv-python"),
               **tool_versions})


def end_check(pid, hwnd, doc, wb_path, run_dir):
    """Save the take's workbook (off camera) and compare its sheet with the Solution's: end_check.json. Ctrl+S goes
    only to the take's own Tableau (Fable r1, finding 1: never into David's)."""
    from pipeline.desktop.runner import NotOurs, ensure_ours
    before = wb_path.stat().st_mtime
    try:
        if not tableau.front(hwnd, pid):
            raise NotOurs("the take's Tableau isn't in front")
        ensure_ours(pid)
    except NotOurs as err:
        out = {"saved": False, "ok": False, "why": f"not saved: {err}"}
        (run_dir / "end_check.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
        print("end check: SKIPPED,", err)
        return out
    inputs.press("Control+S")
    answered = wait_saved(pid, wb_path, before)
    if answered:
        print("end check: answered", ", ".join(answered))
    sheet = doc["desktop"]["workbook"]["sheet"]
    wb = doc["desktop"]["workbook"]
    against = wb.get("check_against", wb["solution"])
    out = compare_sheets(wb_path, against, wb)
    out["saved"] = wb_path.stat().st_mtime != before
    out["save_dialogs"] = answered
    (run_dir / "end_check.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("end check:", "PASS" if out["ok"] else "FAIL", {k: v for k, v in out["same"].items() if not v} or "")
    return out


SAVE_WAIT_S = 20
SAVE_ANSWERS = [   # (what, the button that answers it): a modal dialog a save may raise, answered off camera (D2)
    ("the workbook upgrade", "uia=type:Button;name:Upgrade"),
    ("the workbook upgrade", "uia=type:Button;name:Upgrade Workbook"),
]


def wait_saved(pid, wb_path, before, answers=None, timeout_s=SAVE_WAIT_S, find=None, click=None):
    """Wait for Ctrl+S to write the workbook (its modified time moves), answering any dialog in `answers` that comes
    up meanwhile (D2, module 07: the Starter was saved by Tableau 2024.3, and 2026.3 may ask before it upgrades a
    workbook on save; unanswered, the save would hang and the end check compare the unsaved file). Each dialog is
    answered once, with a real click into the take's own Tableau (ensure_ours). Returns what it answered; a click
    refused as not the take's own (NotOurs) is listed as "not answered: ..." and the wait runs out, so the end check
    still writes its report (Fable S, 7). `find` and `click` are uia.find and a real click, replaced by the tests."""
    from pipeline.desktop.runner import NotOurs, ensure_ours
    answers = SAVE_ANSWERS if answers is None else answers
    find = find or uia.find

    def real_click(x, y):
        inputs.move(x, y)
        time.sleep(0.2)
        ensure_ours(pid, (x, y))
        inputs.click()
    click = click or real_click
    done, end = [], time.time() + timeout_s
    while wb_path.stat().st_mtime == before and time.time() < end:
        for what, spec in answers:
            if spec in done:
                continue
            f = find(pid, spec)
            if f is not None:
                try:
                    click((f.box[0] + f.box[2]) / 2, (f.box[1] + f.box[3]) / 2)
                    done.append(spec)
                    print(f"end check: {what} dialog answered ({spec})")
                except NotOurs as err:
                    done.append(f"not answered: {spec}: {err}")
                    print(f"end check: {what} dialog NOT answered ({err})")
                    return done
        time.sleep(0.5)
    return done


def compare_sheets(got_path, against, wb):
    """The end check's comparison of `got_path` with `against` (no app needed: the tests call it). One sheet, the
    step list's `sheet` with its `compare` keys; or, with `checks` (D1, module 07: a take that ends on a dashboard and a
    worksheet, or on a dashboard that isn't the one in front at the start), each listed sheet with its own keys, all
    passing. A worksheet's compare names module 06's extra keys (tableau.EXTRA, G1); filter_domains turns each filter
    into the members it keeps (tableau.kept_filters); a dashboard's names tableau.DASH_EXTRA; a story compares its
    points, navigator, annotations and selections (tableau.STORY_KEYS, or the ones its compare names), its selections
    by one field when selection_by says so ({"field": ..., "slack": marks short or over that still pass}), and its
    annotations' marks by the fields annotation_by lists (07-C: the month the note marks, not the state's band)."""
    checks = wb.get("checks")
    if not checks:
        return _compare_one(got_path, against, wb)
    results = [_compare_one(got_path, against, c) for c in checks]
    return {"sheet": [r["sheet"] for r in results], "checks": results,
            "same": {f"{r['sheet']}: {k}": v for r in results for k, v in r["same"].items()},
            "ok": all(r["ok"] for r in results)}


def _compare_one(got_path, against, wb):
    sheet, keys = wb["sheet"], tuple(wb.get("compare", ()))
    if wb.get("filter_domains") and "filters" not in keys:     # Fable C1: never ignored without a word
        raise ValueError("desktop.workbook.filter_domains needs \"filters\" in compare")
    if "measure_values" in keys and any(k.endswith("[:Measure Names]") for k in wb.get("filter_domains") or {}):
        raise ValueError("filter_domains for [:Measure Names] does nothing with \"measure_values\" in compare (the "
                         "card's measures are compared there): take it out")     # S3 (Fable N3): never ignored silently
    kind = tableau.sheet_kind(against, sheet)
    for opt, key in (("selection_by", "selections"), ("annotation_by", "annotations")):
        if wb.get(opt) and kind != "story":
            raise ValueError(f"{opt} is for a story, and {sheet!r} is a {kind}")
        if wb.get(opt) and keys and key not in keys:          # Fable S, COULD 11: never ignored without a word
            raise ValueError(f"{opt} needs \"{key}\" in compare (or no compare: all four)")
    if kind == "story":
        bad = [k for k in keys if k not in tableau.STORY_KEYS]
        if bad:
            raise ValueError(f"compare {bad}: not among a story's {tableau.STORY_KEYS}")
        got, want = tableau.story_state(got_path, sheet), tableau.story_state(against, sheet)
        want = {k: want[k] for k in (keys or tableau.STORY_KEYS)} if want else want   # "pending" never compared,
        if got and keys:                                                             # only reported (07-C mapping)
            got = {**{k: got[k] for k in keys}, "pending": got["pending"]}
    elif kind == "dashboard":
        got, want = tableau.dashboard_state(got_path, sheet, keys), tableau.dashboard_state(against, sheet, keys)
    else:
        if "table_calcs" not in keys and _has_table_calc(against, sheet):   # Fable g2fix S2: two pills of one field
            keys = (*keys, "table_calcs")                   # differ only in their settings once renumbered, so the
            print(f"end check: {sheet!r} holds table calcs: table_calcs compared too")   # settings are always read
        got, want = tableau.sheet_state(got_path, sheet, keys), tableau.sheet_state(against, sheet, keys)
        if got is None and want is None:                    # neither has it: a dashboard named wrong (01-D's way)
            got, want = tableau.dashboard_state(got_path, sheet), tableau.dashboard_state(against, sheet)
        elif got and want and "filters" in keys and wb.get("filter_domains"):
            for s in (got, want):
                s["filters"] = tableau.kept_filters(s["filters"], wb["filter_domains"])
    sheet_ds = kind == "worksheet" and "datasources" in keys     # G2: the sheet's own, by connection
    same = ({k: got.get(k) == want.get(k) for k in want if k != "datasources" or sheet_ds} if got and want else {})
    if sheet_ds and got and want:
        same["datasources"] = _same_own_ds(got["datasources"], want["datasources"])
    if got and want and "datasources" in want and not sheet_ds:   # a student's connection is "MonthlyFlights (MonthlySummary)", the Solution's
        same["datasources"] = bool(want["datasources"]) and all(   # renamed; exact, not a substring (Fable r2, 7)
            any(g == w or g.endswith(f"({w})") for g in got["datasources"]) for w in want["datasources"])
    sb = wb.get("selection_by")
    if sb and got and want and "selections" in want:
        g, w = (tableau.selections_by(x["selections"], sb["field"]) for x in (got, want))
        got["selections"], want["selections"] = g, w
        slack = int(sb.get("slack", 0))
        same["selections"] = set(g) == set(w) and all(
            g[p]["values"] == w[p]["values"] and abs(g[p]["n"] - w[p]["n"]) <= slack for p in w)
    ab = wb.get("annotation_by")
    if ab and got and want and "annotations" in want:      # Fable S, 5: the note on the right month, any state's band
        g, w = (tableau.annotations_by(x["annotations"], ab) for x in (got, want))
        got["annotations"], want["annotations"] = g, w
        same["annotations"] = g == w
    return {"sheet": sheet, "got": got, "want": want, "same": same, "ok": bool(same) and all(same.values())}


def _same_own_ds(got, want):
    """G2 (BRIEF 20:00): a sheet's own data sources ("<caption> [<class>: <file>]", tableau._j2_state) against the
    Solution's, one for one: the same connection, the caption the Solution's or a take's new connection's
    "<table> (<caption>)" (Tableau names a new Excel connection after its sheet, "Orders (Sample - Superstore)": the
    rule the workbook-wide check has had since Journey 1)."""
    import re

    def split(s):
        m = re.fullmatch(r"(.*) \[(.*)\]", s)
        return (m.group(1), m.group(2)) if m else (s, None)
    left, w = [split(x) for x in got or []], [split(x) for x in want or []]
    if len(left) != len(w):
        return False
    for cap, conn in w:
        hit = next((x for x in left if x[1] == conn and (x[0] == cap or x[0].endswith(f"({cap})"))), None)
        if hit is None:
            return False
        left.remove(hit)
    return True


def _settle(pid, hwnd, wb_path):
    """The opened Tableau made ready for pre-flight, launched or reused alike: maximized on the capture monitor, its
    main window read again, a moment for the redraw, then tidy. The licence dialog is looked for before tidy's clicks
    and after them (it is up within seconds of a launch, GOTCHAS 2026-11-17 V04C): found, nothing is clicked (R4) and
    session.LicenceDialog says so. Returns the main window's handle."""
    tableau.place(hwnd)
    hwnd = tableau.main_window(pid, wb_path.stem)
    time.sleep(PLACE_SETTLE_S)
    lic = session.licence_dialog(pid, deep=True)
    if lic:
        raise session.LicenceDialog(lic)
    tidy(pid)
    lic = session.licence_dialog(pid)
    if lic:
        raise session.LicenceDialog(lic)
    return hwnd


def launch_app(doc, wb_path, tries=None, wait_s=None, sleep=time.sleep):
    """A Tableau of the take's own launched on the start workbook and settled. A launch that meets the licence dialog
    is never clicked or typed at (R4): that Tableau is closed, session.LICENCE_WAIT_S pass (G05, 2026-11-17: launching
    again after 150 s got past it twice in a row) and it is launched again, session.LICENCE_TRIES launches in all;
    then the take stops with session.LicenceDialog. Returns (pid, hwnd, {"launches", "licence_dialogs"})."""
    tries = session.LICENCE_TRIES if tries is None else tries
    wait_s = session.LICENCE_WAIT_S if wait_s is None else wait_s
    d, met = doc["desktop"], []
    for n in range(1, tries + 1):
        pid, hwnd = tableau.launch(wb_path, d.get("scale", tableau.SCALE), ready=d.get("ready", "uia=aid:m_commonTree"))
        print(f"Tableau (the take's own) pid {pid}")
        try:
            hwnd = _settle(pid, hwnd, wb_path)
            return pid, hwnd, {"launches": n, "licence_dialogs": met}
        except session.LicenceDialog as lic:
            tableau.close(pid)
            met.append({"at": datetime.now().astimezone().isoformat(timespec="seconds"), "launch": n,
                        "saw": str(lic)})
            if n == tries:
                raise session.LicenceDialog(f"Tableau's licence dialog met {tries} launches in a row ({lic}); "
                                            "nothing was clicked (R4). Try again in a few minutes") from None
            print(f"licence dialog at launch {n} ({lic}): nothing clicked (R4), that Tableau closed; waiting "
                  f"{wait_s:g} s, then launching again", flush=True)
            sleep(wait_s)
        except BaseException:                  # the caller never gets this pid to close (S2 2026-11-15 01:17)
            tableau.close(pid)
            raise


def open_app(doc, run_dir):
    """A Tableau of the take's own on the start workbook, launched, as before R624 (one-Tableau off). Returns
    (workbook, pid, main window handle)."""
    wb_path = workbook_for(doc, run_dir)
    print("start workbook:", wb_path)
    pid, hwnd, _ = launch_app(doc, wb_path)
    return wb_path, pid, hwnd


def open_one(doc, run_dir, steps_name="", fresh=False):
    """R624: the start workbook opened in the pipeline's one Tableau where that can be verified, launched otherwise.
    session.decide gives the order; a reuse that fails any check (session.Distrust, the licence dialog, another
    window in front, a first picture that isn't a fresh launch's) closes ours and launches fresh, so the worst case
    is the launch a take made before R624. Returns (workbook, pid, main window handle, info); info goes to the run
    folder's open.json, and info["_frame"] is a fresh launch's first picture for main to file once pre-flight passes."""
    wb_path = workbook_for(doc, run_dir)
    print("start workbook:", wb_path)
    d = doc["desktop"]
    scale, ready = d.get("scale", tableau.SCALE), d.get("ready", "uia=aid:m_commonTree")
    key = session.start_key(wb_path, scale)
    rec = session.read()
    is_ours, why_not = session.ours(rec)
    verb, why = session.decide(rec, is_ours, scale, tableau.EXE, fresh or bool(d.get("fresh")),
                               session.frame_on_file(key),
                               in_use_alive=is_ours and session.in_use_by_another(rec), why_not=why_not)
    info = {"one_tableau": True, "decided": verb, "why": why, "start_key": key, "how": None, "session": True,
            "licence_dialogs": [], "reuse_dropped": None, "tableaus_before": session.tableaus()}
    if verb in (session.REUSE, session.CLOSE_LAUNCH):    # before any key, click or close: as the last take left it?
        fine, touched = session.untouched(rec)
        if not fine:                                     # someone may have used it: it is theirs now, left open
            session.hand_over(rec, touched)
            verb, why = session.LAUNCH, f"the pipeline's Tableau was handed over ({touched})"
            info.update(decided=verb, why=why, handed_over=touched)
    info["handed_over_open"] = session.handed_over_open()
    if info["handed_over_open"]:
        print(f"one Tableau (R624): WARNING {len(info['handed_over_open'])} Tableau(s) handed over still run "
              f"(pids {[h[0] for h in info['handed_over_open']]}, 1 to 2 GB each): close them when nobody needs them",
              flush=True)
    print(f"one Tableau (R624): {verb}: {why}")
    t0 = time.time()
    if verb == session.REUSE:
        try:
            session.adopt(rec)
            pid, hwnd, notes = session.reuse(rec, wb_path, ready)
            hwnd = _settle(pid, hwnd, wb_path)
            diff, same = session.compare_start(key, session.grab_start(pid, hwnd))
            info["frame"] = diff
            if not same:
                raise session.Distrust(f"its first picture isn't a fresh launch's of this start workbook ({diff})")
            session.opened(rec, hwnd, wb_path, run_dir, time.time() - t0)
            info.update(how="reuse", pid=pid, seconds=round(time.time() - t0, 1), reuse=notes)
            print(f"one Tableau (R624): reused pid {pid} in {info['seconds']} s (no launch); its first picture "
                  f"against the fresh launch's: {diff}")
            return wb_path, pid, hwnd, info
        except Exception as err:               # noqa: BLE001 (whatever went wrong, the answer is the same: fresh)
            info["reuse_dropped"] = f"{type(err).__name__}: {err}"
            if isinstance(err, session.LicenceDialog):
                info["licence_dialogs"].append({"at": datetime.now().astimezone().isoformat(timespec="seconds"),
                                                "launch": 0, "saw": f"in the open Tableau: {err}"})
            print(f"one Tableau (R624): the reuse is dropped ({type(err).__name__}: {err}); closing ours and "
                  "launching fresh", flush=True)
            session.close_ours(rec)
    elif verb == session.CLOSE_LAUNCH:
        session.close_ours(rec)
    elif verb == session.LAUNCH and rec and not info.get("handed_over"):
        session.forget()                       # a stale file: its process is gone or is another one now
    piled = info["handed_over_open"]
    if len(piled) >= session.HANDED_OVER_MAX:  # R108 review B2a, S4: a batch nobody watches would leave one a take
        raise session.PileUp(f"one Tableau (R624): {len(piled)} Tableaus handed over still run (pids "
                             f"{[h[0] for h in piled]}, 1 to 2 GB each; why: {[h[2] for h in piled]}): this take "
                             "won't launch another. Close them (`python -m pipeline.desktop.session list` names "
                             "them), then run the take again")
    pid, hwnd, notes = launch_app(doc, wb_path)
    info["licence_dialogs"] += notes["licence_dialogs"]
    info.update(how="launch", pid=pid, launches=notes["launches"])
    if verb == session.OWN:                    # ours is busy with another take: this one's own, closed at its end
        info.update(session=False, seconds=round(time.time() - t0, 1))
        return wb_path, pid, hwnd, info
    try:
        session.started(pid, hwnd, scale, wb_path, run_dir, steps_name, notes["launches"],
                        len(notes["licence_dialogs"]))
        frame = session.grab_start(pid, hwnd)
    except BaseException:
        tableau.close(pid)
        session.forget()
        raise
    try:                                       # against the last fresh launch's: reported only, never a stop
        info["frame"], _ = session.compare_start(key, frame)
    except Exception as err:                   # noqa: BLE001
        info["frame"] = f"not compared ({type(err).__name__}: {err})"
    info.update(seconds=round(time.time() - t0, 1), _frame=frame)
    print(f"one Tableau (R624): launched pid {pid} in {info['seconds']} s"
          + (f" ({len(notes['licence_dialogs'])} licence dialog(s) waited out)" if notes["licence_dialogs"] else "")
          + (f"; its first picture against the last fresh launch's: {info['frame']}" if info["frame"] else ""))
    return wb_path, pid, hwnd, info


TIDY = [   # (what, shown when this is visible, the control that closes it): Tableau 2026.3, 2026-11-06
    ("the map error", "uia=aid:UnifiedDetailedErrorDialog.mainFrame.titleBar.closeButton",
     "uia=aid:UnifiedDetailedErrorDialog.mainFrame.titleBar.closeButton"),
    ("Show Me", "uia=aid:dropdown-pane-border.m_titleFrame.dropdown-pane-title",
     "uia=aid:ToolbarWidget.ShowMeControlButton"),
    ("the Data Guide", "uia=type:Text;name:Data Guide", "uia=aid:ToolbarWidget.AffordanceId_DataOrientationSidePane"),
]
TIDY_WAIT_S = 3.0           # the map error comes once the map's style fetch fails, a second or two after the view


def tidy(pid):
    """Close what Tableau 2026.3 put over a fresh workbook, before pre-flight and off camera (2026-11-06, 02-A's
    mapping): its first launch opened Show Me and the Data Guide (2026.1's takes had neither; closed once, they stay
    closed in later launches), and once "The online map could not be loaded." (a transient Mapbox style error) sat over
    the map. Each is closed only when it shows, with the take's own real clicks into the take's own Tableau."""
    from pipeline.desktop.runner import ensure_ours
    end, done = time.time() + TIDY_WAIT_S, set()
    while True:
        for what, shown, closer in TIDY:
            if what in done or uia.find(pid, shown) is None:
                continue
            f = uia.find(pid, closer)
            if f is None:
                print(f"tidy: {what} is open, and its close control wasn't found")
                done.add(what)
                continue
            x, y = (f.box[0] + f.box[2]) / 2, (f.box[1] + f.box[3]) / 2
            inputs.move(x, y)
            time.sleep(0.2)
            ensure_ours(pid, (x, y))
            inputs.click()
            done.add(what)
            print(f"tidy: closed {what}")
            time.sleep(1.0)
        if time.time() >= end:
            return sorted(done)
        time.sleep(0.3)


def rehearsal_report(steps, log_path, failed):
    evs = [json.loads(l) for l in log_path.read_text(encoding="utf-8").splitlines()[1:]]
    out = []
    for s in steps:
        mine = [e for e in evs if e["step_id"] == s["id"]]
        t = {e["phase"]: e["t_mono"] for e in mine}
        res = "fail" if any(e["result"] == "fail" for e in mine) else ("ok" if "step_end" in t else "not run")
        out.append({"id": s["id"], "result": res,
                    "expect_wait_s": round(t["expect_met"] - t.get("action", t["expect_met"]), 2)
                    if "expect_met" in t else None,
                    "errors": [e["detail"] for e in mine if e["phase"] == "error"]})
    return {"ok": failed is None, "failed": failed, "steps": out}


def main(steps_name, rehearse=False, to=None, keep_open=False, one=None, fresh=False, close=False):
    """`one`: R624's one Tableau on (True), off (False) or as session.enabled decides (None: AIDV_ONE_TABLEAU, then
    session.DEFAULT_ON). `fresh`: this take launches fresh. `close`: ours is closed at the take's end."""
    steps_path = EXERCISES / steps_name
    doc = load_steps(steps_path)
    if not doc.get("desktop"):
        print(f"{steps_path.name} has no desktop block: a browser take is pipeline.s1")
        return 1
    steps = doc["steps"]
    if to:
        steps = steps[:[s["id"] for s in steps].index(to) + 1]
    if not_built(steps):
        return 1
    refused = [(s["id"], why) for s in steps if (why := unsupported(s))]
    for sid, why in refused:
        print(f"NOT BUILT {sid}: {why}")
    if refused:
        print("nothing opened")
        return 1
    settings = json.loads((EXERCISES / doc["exercise"] / "edit_settings.json").read_text(encoding="utf-8"))
    prefix = doc.get("run_prefix", doc["exercise"])
    run_dir = new_rehearse_dir(prefix) if rehearse else new_run_dir(steps_path.stem.removeprefix("steps_"), prefix)
    print("run folder:", run_dir)
    guard, pid, obs, moved, page = None, None, None, [], None
    one = session.enabled(one)
    info, outcome = {"session": False}, "stopped before its steps"
    try:
        # R624: ours isn't moved off the capture monitor as another program's window is (the restore at the end would
        # put it back there, over David's windows); it is placed by the open and hidden at the end
        moved = screen.clear(keep=session.our_windows()) if one else screen.clear()
        for w in moved:
            print(f"moved off the capture monitor: {w['exe']} '{w['title'][:50]}'")
        if one:
            wb_path, pid, hwnd, info = open_one(doc, run_dir, steps_name, fresh)
            frame = info.pop("_frame", None)
            (run_dir / "open.json").write_text(json.dumps(info, indent=1, default=str), encoding="utf-8")
        else:
            wb_path, pid, hwnd = open_app(doc, run_dir)
        results = preflight(pid, hwnd, doc)
        for ok, msg in results:
            print("PASS" if ok else "FAIL", msg)
        if not all(ok for ok, _ in results):
            print("pre-flight failed; nothing recorded")
            outcome = "pre-flight failed"
            return 1
        if one and frame is not None:          # a fresh launch that passed pre-flight: its first picture is what
            session.file_frame(info["start_key"], frame, {"run": str(run_dir), "workbook": str(wb_path),   # a later
                                                          "steps": steps_name, "pid": pid})   # reuse is held to
        guard = inputs.Guard().start()
        page = DesktopPage(pid, hwnd, guard, doc["desktop"]["workbook"]["sheet"])
        log = RunLog(run_dir / "runlog.jsonl")
        if rehearse:
            log_header(log, run_dir, doc, steps_path, [], {})
            runner = DesktopRunner(DesktopContext(page), page, log, doc["variables"], narration_lengths(doc),
                                   settings.get("marks", {}), [page], doc.get("allow", []))
            (run_dir / "stills").mkdir(exist_ok=True)
            with TakeLock():
                failed = run_steps(runner, log, steps,
                                   after_step=lambda s: grab().save(run_dir / "stills" / f"{s['id']}.png"))
            log.close()
            out = rehearsal_report(steps, run_dir / "runlog.jsonl", failed)
            out["guard"] = [list(e) for e in guard.events[:5]]
            if not failed:
                out["end_check"] = end_check(pid, hwnd, doc, wb_path, run_dir) if not to else None
            (run_dir / "rehearse.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
            for s in out["steps"]:
                print(f"  {s['id']:<8} {s['result']:<8} expect {s['expect_wait_s']}s {'; '.join(s['errors'])}")
            print("rehearsal", "OK" if out["ok"] else f"FAILED: {failed}", "->", run_dir)
            outcome = "rehearsal ok" if out["ok"] else f"rehearsal failed: {failed}"
            return 0 if out["ok"] else 1

        from pipeline.capture.obs import FPS, OBSCapture
        from pipeline.desktop.flash import flash
        from pipeline.post.s1_report import report
        obs = OBSCapture()
        obs.setup(run_dir / "raw")
        geometry = {"calibration": "computed", "viewport_origin_px": {"x": 0, "y": 0}, "px_per_css": 1.0,
                    "video_px": {"w": FRAME[0], "h": FRAME[1]}, "fps": FPS}
        log_header(log, run_dir, doc, steps_path, [{"id": "obs", "method": "obs", "file": "raw/obs.mkv",
                                                    "source": "screen:DISPLAY1", "geometry": geometry}], obs.versions())
        runner = DesktopRunner(DesktopContext(page), page, log, doc["variables"], narration_lengths(doc),
                               settings["marks"], [page], doc.get("allow", []))
        def skipped():                         # OBS's own counts, since it started: the take's share is the change
            s = obs.call("get_stats")
            return {"render": s.render_skipped_frames, "output": s.output_skipped_frames,
                    "render_total": s.render_total_frames, "output_total": s.output_total_frames}
        with TakeLock(), inputs.HiddenCursor():
            before = skipped()
            obs.start()
            time.sleep(1.0)
            flash(log, "start")
            tableau.front(hwnd, pid)
            time.sleep(1.0)
            failed = run_steps(runner, log, steps)
            time.sleep(0.5)
            flash(log, "end")
            time.sleep(1.0)
            recorded = obs.stop()
            after = skipped()
        recorded.replace(run_dir / "raw" / "obs.mkv")
        lost = {k: after[k] - before[k] for k in before}
        (run_dir / "obs_stats.json").write_text(json.dumps({"before": before, "after": after, "take": lost}, indent=1),
                                                encoding="utf-8")
        print(f"OBS skipped frames during the take: render {lost['render']} of {lost['render_total']}, "
              f"output {lost['output']} of {lost['output_total']}")
        log.close()
        obs.restore()
        obs = None
        if guard.events:
            print("input the take didn't send:", guard.events[:3])
        if not failed:
            end_check(pid, hwnd, doc, wb_path, run_dir)
        print("recorded:", run_dir)
        outcome = f"take stopped early: {failed}" if failed else "take recorded"
        report(run_dir)
        if failed:
            print("take stopped early:", failed)
            return 1
        return 0
    except session.LicenceDialog as lic:         # every launch met it (launch_app): said plainly, no traceback
        print(f"STOPPED on Tableau's licence dialog: {lic}")
        outcome = "stopped on the licence dialog"
        return 1
    finally:
        # each clean-up step on its own (2026-11-07, 03-B: OBS's restore() raised after a hung OBS, and the take's own
        # Tableau stayed open with six windows left off the capture monitor): a failed step is said, the rest still run
        def _step(what, fn):
            try:
                fn()
            except Exception as err:             # noqa: BLE001 (any failure here must not skip the next step)
                print(f"clean-up: {what} failed ({type(err).__name__}: {err}); going on", file=sys.stderr)
        if page is not None:                     # a button or modifier a refused release left down (Fable R108,
            _step("releasing the mouse", lambda: page.mouse.release(quiet=True))   # a held Control outlasts the take)
        if obs is not None:
            _step("OBS's restore", obs.restore)
        if guard:
            _step("the input guard's stop", guard.stop)
        if pid and info.get("session"):          # R624: ours stays open for the next take (hidden), or --close
            _step("leaving the pipeline's Tableau",
                  lambda: session.leave(pid, hwnd, outcome, close=close, keep_open=keep_open))
        elif pid and not keep_open:
            _step("closing the take's Tableau", lambda: tableau.close(pid))
        _step("putting the moved windows back", lambda: screen.restore(moved))


def one_flag(opts):
    """R624's switch from the command line: --one-tableau (or =1, =on) on, --one-tableau=0 (=off, =no, =false) and
    --no-one-tableau off, neither None (session.enabled decides)."""
    if "--one-tableau" in opts:
        v = opts["--one-tableau"]
        return v is True or str(v).strip().lower() not in ("0", "off", "no", "false", "")
    return False if opts.get("--no-one-tableau") else None


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    args = sys.argv[1:]
    opts = {a.split("=", 1)[0]: (a.split("=", 1)[1] if "=" in a else True) for a in args if a.startswith("--")}
    names = [a for a in args if not a.startswith("--")]
    one = one_flag(opts)
    sys.exit(main(names[0], rehearse=bool(opts.get("--rehearse")), to=opts.get("--to"),
                  keep_open=bool(opts.get("--keep-open")), one=one, fresh=bool(opts.get("--fresh")),
                  close=bool(opts.get("--close"))))
