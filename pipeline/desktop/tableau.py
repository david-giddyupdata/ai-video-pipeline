"""Tableau Desktop for a take (R466): the start workbook, its own Tableau process at 125% (R468), placed on the capture
monitor, closed afterwards. David's own Tableau windows are never touched: every take opens a process of its own and
closes only that one.

    python -m pipeline.desktop.tableau build <solution.twbx> "<sheet>" <out.twbx> [--empty-like="<sheet>"] [--drop=a,b]
    python -m pipeline.desktop.tableau sheet <workbook.twbx|.twb> "<sheet>"   # a sheet's rows, cols, sort and fit

The start workbook is the exercise's Solution with the exercise's sheet emptied (its <table> replaced by an empty
sheet's, its fit back to Standard), the sheets the student hasn't made yet dropped, and the sheet in front: the state
the student is in when the exercise starts. The Solution's sheet is also what the take's end check compares with.
"""
import os
import json
import re
import shutil
import subprocess
import sys
import time
import zipfile
from pathlib import Path

import win32api
import win32con
import win32gui
import win32process

from pipeline.config import CAPTURE_MONITOR_X, FRAME
from pipeline.desktop import uia

TABLEAU_ROOT = Path(r"C:\Program Files\Tableau")


def _installed():
    """(exe, version) of the newest Tableau Desktop installed ("Tableau 2026.3"), so an upgrade doesn't break the take:
    2026.1 went and 2026.3 came on 2026-11-06 (a fixed path broke). (None, None) when there is none: launch() says so."""
    found = []
    for d in TABLEAU_ROOT.glob("Tableau 20*"):
        m = re.fullmatch(r"Tableau (\d{4})\.(\d+)", d.name)
        if m and (d / "bin" / "tableau.exe").exists():
            found.append(((int(m.group(1)), int(m.group(2))), d / "bin" / "tableau.exe", f"{m.group(1)}.{m.group(2)}"))
    if not found:
        return None, None
    _, exe, version = max(found)
    return exe, version


EXE, VERSION = _installed()
SCALE = 1.25                     # R468, through Qt's own scale factor: Windows' scaling (and SPEC §9) stays at 100%
LAUNCH_S = 120


# -- the workbook ------------------------------------------------------------------------------------------------
def _x(name):
    """A sheet name as the .twb writes it in an attribute (Fable r1, finding 5: an apostrophe or & in a name)."""
    return re.escape(name.replace("&", "&amp;").replace("'", "&apos;").replace('"', "&quot;")
                     .replace("<", "&lt;").replace(">", "&gt;"))


def _block(xml, tag, name, cls=None):
    """The whole <tag name='name'>...</tag> element (tags of one kind don't nest in a .twb)."""
    attrs = (rf"class='{cls}'[^>]*?" if cls else r"[^>]*?") + rf"name='{_x(name)}'"
    m = re.search(rf"[ \t]*<{tag} {attrs}[^>]*?(?:/>|>.*?</{tag}>)\n?", xml, re.S)
    return m


def _style_sheet(ws_xml, font):
    """The sheet's text (axis labels, headers, field labels) at font["size"] pt, bold if font["bold"]: the sheet-level
    worksheet rule Format > Font > Worksheet writes (R469), in the table's own <style> after its <view>."""
    fmt = f"<format attr='font-size' value='{int(font['size'])}' />"
    if font.get("bold"):
        fmt += "<format attr='font-weight' value='bold' />"
    rule = f"<style-rule element='worksheet'>{fmt}</style-rule>"
    m = re.search(r"(</view>\s*)(<style />|<style>(.*?)</style>)", ws_xml, re.S)
    if not m:
        raise ValueError("the sheet's table has no <style> after its <view>")
    inner = re.sub(r"<style-rule element='worksheet'>.*?</style-rule>", "", m.group(3) or "", flags=re.S)
    return ws_xml[:m.start(2)] + f"<style>{rule}{inner}</style>" + ws_xml[m.end(2):]


def _hide_cards(win_xml, cards, missing_ok=False):
    """Take cards out of the sheet's window (R470: the caption): each card's strip, then any edge left empty.
    missing_ok: a card already gone passes (G1: a start built from an earlier take, whose own start hid it)."""
    for c in cards:
        win_xml, n = re.subn(rf"\s*<strip [^>]*>\s*<card type='{re.escape(c)}' />\s*</strip>", "", win_xml)
        if not n:
            win_xml, n = re.subn(rf"\s*<card type='{re.escape(c)}' />", "", win_xml)
        if not n and not missing_ok:
            raise ValueError(f"the sheet's window has no {c!r} card to hide")
    return re.sub(r"\s*<edge name='[^']*'>\s*</edge>", "", win_xml)


SHEET_NAME = "<Sheet Name>"                     # Tableau's placeholder for the sheet's name, as the run's text
SHEET_NAME_RUN = "&lt;Sheet Name&gt;"            # ... as an escaped .twb writes it


def _run_text(raw):
    """A <run>'s text: a CDATA run's as written (Tableau writes both forms, Fable r4 finding 1), else unescaped."""
    import html
    m = re.fullmatch(r"\s*<!\[CDATA\[(.*?)\]\]>\s*", raw, re.S)
    return m.group(1) if m else html.unescape(raw)


def _plain_titles(xml):
    """R472: every worksheet's title cut to its <Sheet Name> run, the course's instructions after it gone ("B. Bar Chart
    - Create a horizontal bar chart ..."): any sheet may come on camera (a tab, a dashboard's zone). The placeholder's
    run keeps its attributes (font, size, alignment); a title already plain, or without a <Sheet Name> run (a custom
    title), is left byte for byte. Returns (xml, the sheets changed)."""
    changed = []

    def one(ws):
        name = ws.group(1)

        def title(t):
            runs = re.findall(r"<run\b([^>]*)>(.*?)</run>", t.group(1), re.S)
            texts = [_run_text(r) for _, r in runs]
            at = next((i for i, x in enumerate(texts) if SHEET_NAME in x), None)
            if at is None or "".join(texts).strip() == SHEET_NAME:
                return t.group(0)
            changed.append(name)
            return (f"<title>\n<formatted-text>\n<run{runs[at][0]}>{SHEET_NAME_RUN}</run>\n</formatted-text>\n"
                    "</title>")
        return re.sub(r"<title>\s*<formatted-text>(.*?)</formatted-text>\s*</title>", title, ws.group(0), count=1,
                      flags=re.S)
    # name needn't be the first attribute (Tableau sorts them: lock-quick-filters comes before it; r4 finding 4)
    xml = re.sub(r"<worksheet\b[^>]*?\bname='([^']*)'[^>]*>.*?</worksheet>", one, xml, flags=re.S)
    return xml, changed


def build(solution, sheet, out, empty_like=None, drop=(), worksheet_font=None, hide_cards=(), style_sheets=None,
          empty_dashboard=False, plain_fields=(), plain_titles=False, keep_fit=False, carry=None, from_take=False):
    """Write the start workbook (a .twbx, or a .twb from a .twb) for the exercise on `sheet`. Returns its path.
    worksheet_font ({"size": 12, "bold": true}, R469) and hide_cards (["caption"], R470) dress the sheet for the
    camera; style_sheets names the worksheets the font goes on when it isn't the sheet itself (a dashboard's sheets).
    A dashboard exercise (01-D) names its dashboard as `sheet` with empty_dashboard: its zones and viewpoints go, as a
    new dashboard's (the Starter's holds a note to delete before beginning). plain_titles (R472) cuts every worksheet's
    title to the sheet's name. keep_fit keeps the sheet's saved Fit (05-B: a start that is exercise A's fitted end).
    carry (G1, Journey 2: {"from": <workbook>, "parameters": [captions], "datasources": [captions], "sheets": [names]},
    or a list of them) copies named pieces of another workbook into this one first (see carry_pieces): 01-B's
    parameter, 02-D's and 02-E's data source, parameter and finished sheet C. from_take: `solution` is an earlier
    video's saved take (already dressed by its own start), so a card it already hid isn't an error."""
    solution, out = Path(solution), Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if solution.suffix == ".twb":                       # a plain workbook (a Starter: no data packaged, 01-A)
        twb_name, xml, others = None, solution.read_text(encoding="utf-8"), []
    else:
        with zipfile.ZipFile(solution) as z:
            twb_name = next(n for n in z.namelist() if n.endswith(".twb") and "/" not in n)
            xml = z.read(twb_name).decode("utf-8")
            others = [(n, z.read(n)) for n in z.namelist() if n != twb_name]
    for c in ([carry] if isinstance(carry, dict) else (carry or [])):
        xml, others = carry_pieces(xml, others, c)
        if others and twb_name is None:
            raise ValueError(f"carried data needs a packaged base: {solution.name} is a .twb")
    for name in plain_fields:          # a field the exercise gives a geographic role to starts without one (01-C)
        xml, n = re.subn(rf"(<column caption='{_x(name)}'[^>]*?) semantic-role='[^']*'", r"\1", xml)
        if not n:
            raise ValueError(f"no field {name!r} with a geographic role to clear")
    if plain_titles:                   # a workbook with nothing to cut passes with a note (r4 finding 2: Journey 2's 01
        xml, changed = _plain_titles(xml)          # to 04 have no titles at all), so the house value can stay true
        print(f"  plain_titles: {', '.join(changed)} cut to the sheet name" if changed else
              f"  plain_titles: no title in {solution.name} had text after its sheet name; nothing cut")
    ws = _block(xml, "worksheet", sheet)
    dash = None if ws else _block(xml, "dashboard", sheet)
    if not ws and not dash:
        raise ValueError(f"{solution.name} has no worksheet or dashboard {sheet!r}")
    if empty_dashboard:
        if not dash:
            raise ValueError(f"{sheet!r} isn't a dashboard")
        root = "<zones><zone h='100000' id='1' type-v2='layout-basic' w='100000' x='0' y='0' /></zones>"
        new_dash = re.sub(r"\s*<devicelayouts>.*?</devicelayouts>", "", dash.group(0), flags=re.S)  # the Phone
        new_dash = re.sub(r"<zones>.*?</zones>|<zones />", root, new_dash, count=1, flags=re.S)   # layout's zones
        xml = xml.replace(dash.group(0), new_dash)     # held the sheets too (Tableau then refused them as already in)
        if re.search(r"<zone [^>]*(?<![\w-])name='", new_dash):   # a zone naming a sheet; not fontname= or a
            raise ValueError(f"the emptied dashboard {sheet!r} still names a sheet")   # datasource's (Fable r2, 2)
        dwin = _block(xml, "window", sheet)
        if not dwin:
            raise ValueError(f"{solution.name}: the dashboard {sheet!r} has no <window> to empty (Fable r2, 7)")
        xml = xml.replace(dwin.group(0), re.sub(r"<viewpoints>.*?</viewpoints>", "<viewpoints />", dwin.group(0),
                                                    count=1, flags=re.S))
        # its actions too (the Solution's generated filters): kept, its sheets started with Use as Filter on, and the
        # exercise's clicks turned it off (01-D rehearsal 02)
        xml = re.sub(rf"\s*<action [^>]*>(?:(?!</action>).)*?<source dashboard='{_x(sheet)}'.*?</action>", "", xml,
                     flags=re.S)
        xml = re.sub(r"\s*<actions>\s*</actions>", "", xml)
    if empty_like and ws:
        src = _block(xml, "worksheet", empty_like)
        if not src:
            raise ValueError(f"{solution.name} has no worksheet {empty_like!r} to copy an empty table from")
        empty_table = re.search(r"<table>.*?</table>", src.group(0), re.S).group(0)
        new_ws = re.sub(r"<table>.*?</table>", lambda _: empty_table, ws.group(0), count=1, flags=re.S)
        xml = xml.replace(ws.group(0), new_ws)
    if worksheet_font:
        for name in (style_sheets or ([sheet] if ws else [])):
            w = _block(xml, "worksheet", name)
            if not w:
                raise ValueError(f"no worksheet {name!r} to style")
            xml = xml.replace(w.group(0), _style_sheet(w.group(0), worksheet_font))
    if ws:
        win = _block(xml, "window", sheet)
        new_win = win.group(0) if keep_fit else re.sub(r"\s*<zoom type='[^']*' />", "", win.group(0))   # Standard
        new_win = re.sub(r"\s*<highlight>.*?</highlight>", "", new_win, flags=re.S)
        if hide_cards:
            new_win = _hide_cards(new_win, hide_cards, missing_ok=from_take)
        xml = xml.replace(win.group(0), new_win)
    for name in drop:
        found = False
        for tag in ("worksheet", "dashboard", "window"):
            m = _block(xml, tag, name)
            if m:
                xml = xml.replace(m.group(0), "")
                found = True
        if not found:                                   # a typo would leave the sheet on camera (Fable r1, finding 5)
            raise ValueError(f"{solution.name} has no sheet or dashboard {name!r} to drop")
    for name in [*drop, sheet]:                        # the emptied sheet's thumbnail showed its finished chart (r1, 6)
        xml = re.sub(rf"\s*<thumbnail [^>]*name='{_x(name)}'[^>]*>.*?</thumbnail>", "", xml, flags=re.S)
    xml = xml.replace(" maximized='true'", "")                                            # the sheet in front
    xml, n = re.subn(rf"(<window class='(?:worksheet|dashboard)') (name='{_x(sheet)}')", r"\1 maximized='true' \2",
                     xml, count=1)
    if not n:
        raise ValueError("could not put the sheet in front")
    import xml.etree.ElementTree as ET
    ET.fromstring(xml.encode("utf-8"))                                                     # still well formed
    if twb_name is None or out.suffix == ".twb":
        if others:
            raise ValueError("a packaged workbook's data needs a .twbx out")
        out.write_text(xml, encoding="utf-8")
        return out
    tmp = out.with_suffix(".tmp")          # inner names kept (the XML points into "Data/<twb> Files/"); Tableau opens
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:      # the package's one root .twb whatever its name,
        z.writestr(twb_name, xml.encode("utf-8"))                  # and the title bar shows the .twbx's name
        for n, data in others:
            z.writestr(n, data)
    tmp.replace(out)
    return out


# -- G1 (Journey 2): a start that chains from an earlier exercise ---------------------------------------------------
CARRY_KEYS = ("from", "parameters", "datasources", "sheets", "keep_calcs")


def workbook_parts(path):
    """(xml, {member: bytes}) of a .twbx (its root .twb, and the rest of the package), or of a .twb (no members)."""
    path = Path(path)
    if path.suffix == ".twbx":
        with zipfile.ZipFile(path) as z:
            twb = next(n for n in z.namelist() if n.endswith(".twb") and "/" not in n)
            return z.read(twb).decode("utf-8"), {n: z.read(n) for n in z.namelist() if n != twb}
    return path.read_text(encoding="utf-8"), {}


def _top_datasources(xml, need=True):
    """The workbook's own <datasources> block: the first in the file (each sheet's view has its own, later)."""
    m = re.search(r"<datasources>.*?</datasources>", xml, re.S)
    if not m and need:
        raise ValueError("the workbook has no <datasources>")
    return m


def ds_blocks(xml):
    """{name: (caption or None, the whole <datasource> element)} of the workbook's own data sources (Parameters too)."""
    out = {}
    top = _top_datasources(xml, need=False)
    for m in re.finditer(r"[ \t]*<datasource ([^>]*?)(?:/>|>.*?</datasource>)\n?", top.group(0) if top else "",
                         re.S):
        a = _attrs(m.group(1))
        out[a.get("name")] = (a.get("caption"), m.group(0))
    return out


def param_columns(xml):
    """{name: (caption, the <column> element)} of the workbook's parameters ({} when it has none)."""
    ds = ds_blocks(xml).get("Parameters")
    out = {}
    for m in re.finditer(r"[ \t]*<column ([^>]*?)(?:/>|>.*?</column>)\n?", ds[1] if ds else "", re.S):
        a = _attrs(m.group(1))
        out[a.get("name")] = (a.get("caption", (a.get("name") or "").strip("[]")), m.group(0))
    return out


def _rename_params(text, renames):
    """Every reference to a carried parameter whose name the base already used, to its new name: [Parameters].[old] in
    formulas, filters and cards, and name='[old]' in a sheet's Parameters dependencies (one pass, so no chain)."""
    if not renames:
        return text
    alt = "|".join(re.escape(o) for o in renames)
    text = re.sub(rf"\[Parameters\]\.({alt})", lambda m: f"[Parameters].{renames[m.group(1)]}", text)

    def deps(m):
        return re.sub(rf"name='({alt})'", lambda n: f"name='{renames[n.group(1)]}'", m.group(0))
    return re.sub(r"<datasource-dependencies datasource='Parameters'>.*?</datasource-dependencies>", deps, text,
                  flags=re.S)


def _carry_files(el, smembers, others, src, cap):
    """A carried data source's packaged files (each relative dbname or filename: the extract inside the .twbx) copied
    with it: the same path in the start's package, or a free one (and the XML with it) when the start holds a
    different file there. An absolute path is the file on disk, left as it is (said when it isn't there)."""
    import html
    have = dict(others)
    for attr, raw in sorted(set(re.findall(r"\b(dbname|filename)='([^']*)'", el))):
        path = html.unescape(raw)
        if not path:
            continue
        if re.match(r"^(?:[A-Za-z]:)?[\\/]", path):
            if not Path(path).exists():
                print(f"  carry: {cap!r} names {path}, which isn't on this machine (its packaged extract is used)")
            continue
        if path not in smembers:
            raise ValueError(f"{src.name}'s data source {cap!r} points at {path}, which isn't in its package")
        data, target = smembers[path], path
        stem, dot, ext = path.rpartition(".")
        k = 1
        while target in have and have[target] != data:
            target = f"{stem} ({k}).{ext}" if dot else f"{path} ({k})"
            k += 1
        if target not in have:
            others.append((target, data))
            have[target] = data
        if target != path:
            el = el.replace(f"{attr}='{raw}'", f"{attr}='{html.escape(target, quote=False)}'")
            print(f"  carry: {path} is another file in the start's package; carried as {target}")
    return el, others


_CALC_COL = re.compile(r"[ \t]*<column ([^>]*[^/])>\s*<calculation .*?</column>[ \t]*(?:\r?\n)?", re.S)


def _named(name, text):
    """Is the field `name` ([Calculation_1], brackets and all) referenced in `text`: as itself, or inside a column
    instance ([usr:Calculation_1:qk])."""
    return re.search(rf"(?<=[\[:]){re.escape(name[1:-1])}(?=[\]:])", text) is not None


def _drop_unused_calcs(el, used_by, keep, cap):
    """A carried data source without the calculated fields (calcs, groups, bins) that `used_by` (the carried sheets'
    XML) doesn't use, directly or through a kept calc's formula, nor `keep` names (captions). R561: the start is the
    previous video's end, and a course Solution's data source holds every video's calcs: 02-D's carried
    Q1_2024_CancelledFlights brought Moving Avg, which 02-D makes on camera, broken by a parameter not carried (S2,
    2026-11-15 00:31). A set or combined field a used piece names counts as used, and what it reads too. Each dropped
    calc's column instances, colour encodings and map entries, data-pane folder entries and the Parameters
    dependencies only it needed go with it; anything else still naming it stops the build (the element said).
    Returns (el, dropped captions, kept captions of `keep`)."""
    import html
    cols = {}
    skip = [m.span() for m in re.finditer(r"<datasource-dependencies .*?</datasource-dependencies>", el, re.S)]
    for m in _CALC_COL.finditer(el):
        if any(s <= m.start() < e for s, e in skip):              # a parameter it reads, not a calc of its own
            continue
        a = _attrs(m.group(1))
        cols[a.get("name")] = (html.unescape(a.get("caption") or a.get("name", "").strip("[]")), m.group(0))
    sets = {_attrs(m.group(1)).get("name"): m.group(0)              # sets and combined fields: what a used one reads
            for m in re.finditer(r"<group ([^>]*?)(?:/>|>.*?</group>)", el, re.S)
            if not any(s <= m.start() < e for s, e in skip)}
    kept = {n for n, (c, _) in cols.items() if c in keep}
    while True:
        text = used_by + "".join(cols[n][1] for n in kept)       # g2 drop S1: a kept calc's formula read at once
        while True:
            add = "".join(g for k, g in sets.items() if k and g not in text and _named(k, text))
            if not add:
                break
            text += add
        more = {n for n in cols if n not in kept and _named(n, text)}
        if not more:
            break
        kept |= more
    gone = [n for n in cols if n not in kept]
    for n in gone:
        el = el.replace(cols[n][1], "", 1)
        el = re.sub(rf"[ \t]*<column-instance column='{re.escape(n)}'[^>]*?(?:/>|>.*?</column-instance>)[ \t]*\r?\n?",
                    "", el, flags=re.S)
        el = re.sub(rf"[ \t]*<map [^>]*>\s*<bucket>[^<]*?(?<=[\[:]){re.escape(n[1:-1])}(?=[\]:])[^<]*</bucket>\s*"
                    rf"</map>[ \t]*\r?\n?", "", el)
        el = re.sub(rf"[ \t]*<encoding [^>]*?field='[^']*?(?<=[\[:]){re.escape(n[1:-1])}(?=[\]:])[^']*'[^>]*?"
                    rf"(?:/>|>.*?</encoding>)[ \t]*\r?\n?", "", el, flags=re.S)   # g2 drop S2: its own colours
        el = re.sub(rf"[ \t]*<folder-item name='{re.escape(n)}'[^>]*/>[ \t]*\r?\n?", "", el)     # its data-pane
        el = re.sub(rf"[ \t]*<field>{re.escape(n)}</field>[ \t]*\r?\n?", "", el)                # folder, hierarchy
    for tag in ("encoding", "style-rule", "style", "folder", "folders-common", "drill-path", "drill-paths") * bool(gone):
        #                                                 left empty by the drop: a colour map, a folder, a hierarchy
        el = re.sub(rf"[ \t]*<{tag}(?: [^>]*)?>\s*</{tag}>[ \t]*\r?\n?", "", el)
    deps = re.search(r"[ \t]*<datasource-dependencies datasource='Parameters'>(.*?)</datasource-dependencies>[ \t]*"
                     r"\r?\n?", el, re.S)
    if deps and gone:
        rest = el.replace(deps.group(0), "")
        keep_cols = [m.group(0) for m in re.finditer(r"[ \t]*<column ([^>]*?)(?:/>|>.*?</column>)[ \t]*\r?\n?",
                                                     deps.group(1), re.S)
                     if f"[Parameters].{_attrs(m.group(1)).get('name')}" in rest]
        if not keep_cols:
            el = el.replace(deps.group(0), "", 1)
        else:
            inner = deps.group(1)
            for m in re.finditer(r"[ \t]*<column ([^>]*?)(?:/>|>.*?</column>)[ \t]*\r?\n?", deps.group(1), re.S):
                if m.group(0) not in keep_cols:
                    inner = inner.replace(m.group(0), "", 1)
            el = el.replace(deps.group(0), deps.group(0).replace(deps.group(1), inner, 1), 1)
    left = []
    for n in gone:
        m = re.search(rf"(?<=[\[:]){re.escape(n[1:-1])}(?=[\]:])", el)
        if m:
            tag = re.findall(r"<([\w.:-]+)", el[:m.start()])
            left.append(f"{cols[n][0]} (still named in its <{tag[-1] if tag else '?'}>)")
    if left:                                                        # g2 drop S2: say what names it
        raise ValueError(f"carry: {cap!r}: {', '.join(left)}: used by no carried sheet, but not left behind safely. "
                         "An earlier video's calc: keep it with carry's keep_calcs; a later one's: the drop "
                         "(tableau._drop_unused_calcs) must remove that element too")
    return el, [cols[n][0] for n in gone], [cols[n][0] for n in kept if cols[n][0] in keep]


def calcs_left_behind(spec):
    """{carried data source: [calc captions]} that carry_pieces leaves behind for the carry `spec`: for
    start_from.json, so a calc dropped that an earlier video made shows outside stdout (g2 drop N2)."""
    if not spec or not spec.get("datasources"):
        return {}
    sxml = _xml_of(spec["from"])
    used_by = "".join(m.group(0) for m in (_block(sxml, "worksheet", n) for n in spec.get("sheets", [])) if m)
    out = {}
    for cap in spec["datasources"]:
        hit = [el for n, (c, el) in ds_blocks(sxml).items() if (c or n) == cap and n != "Parameters"]
        gone = _drop_unused_calcs(hit[0], used_by, set(spec.get("keep_calcs", [])), cap)[1] if hit else []
        if gone:
            out[cap] = gone
    return out


def _params_missing(el, xml, cap):
    """Each parameter a carried data source's calcs read ([Parameters].[X]) that the start hasn't: a calc that would
    open broken (a red !)."""
    deps = re.search(r"<datasource-dependencies datasource='Parameters'>.*?</datasource-dependencies>", el, re.S)
    rest = el.replace(deps.group(0), "") if deps else el
    have = param_columns(xml)
    return [f"data source {cap}: parameter {n}" for n in sorted(set(re.findall(r"\[Parameters\]\.(\[[^\]]+\])", rest)))
            if n not in have]


def _insert_before_close(xml, tag, text):
    """`text` (whole lines) just before the first </tag>, at its indentation."""
    m = re.search(rf"\n([ \t]*)</{tag}>", xml)
    if not m:
        raise ValueError(f"the start has no </{tag}> to carry into")
    text = text if text.endswith("\n") else text + "\n"
    return xml[:m.start() + 1] + text + xml[m.start() + 1:]


def _build_no(xml):
    m = re.search(r"source-build='[^']*?\((\d+)\.", xml)
    return int(m.group(1)) if m else 0


def carry_pieces(xml, others, spec):
    """G1: `xml` (and its package's other members, [(name, bytes)]) with the pieces `spec` names copied from
    spec["from"] (a .twb or .twbx). Returns (xml, others).
      parameters: by caption, into the Parameters data source (made, first in <datasources>, when the base has none). A
        name the base already uses ([Parameter 1]) becomes the next free [Parameter N], and every carried piece's
        references follow it.
      datasources: by caption (or name, when it has no caption), the whole <datasource>, its packaged files with it
        (_carry_files). One the base already has (the same name or caption) is an error: the start would hold two.
        Its calculated fields that no carried sheet uses are left behind (_drop_unused_calcs, R561: a Solution's data
        source holds the later videos' calcs too); keep_calcs: the captions of any to carry anyway. A carried data
        source's calc that reads a parameter the start hasn't stops the build (it would open broken).
      sheets: by name, the <worksheet> and its <window> (in place of the base's sheet of that name, else after the
        last), its thumbnail dropped. Every data source, calculated field, group, bin and parameter a carried sheet
        depends on must be in the start (carried too, or the base's own), else the build stops and names what's missing.
    The base's document-format manifest gets each _.fcp feature the carried XML uses (Tableau reads an undeclared
    feature's elements as off: the 02 Solution's dotted Moving Avg line). A piece from a newer Tableau build than the
    base is said: open the start in a rehearsal before any take."""
    bad = [k for k in spec if k not in CARRY_KEYS]
    if bad or "from" not in spec:
        raise ValueError(f"carry {spec!r}: needs `from`, and only {CARRY_KEYS}")
    src = Path(spec["from"])
    sxml, smembers = workbook_parts(src)
    others = list(others)
    renames, pieces = {}, []
    want = list(spec.get("parameters", []))
    if want:
        scols = param_columns(sxml)
        bcols = param_columns(xml)
        used, caps = set(bcols), {c for c, _ in bcols.values()}
        new_cols = []
        for cap in want:
            hit = [(n, el) for n, (c, el) in scols.items() if c == cap]
            if not hit:
                raise ValueError(f"{src.name} has no parameter {cap!r} to carry")
            if cap in caps:
                raise ValueError(f"the start already has a parameter {cap!r}")
            name, el = hit[0]
            if name in used:
                k = 1
                while f"[Parameter {k}]" in used or f"[Parameter {k}]" in scols:
                    k += 1
                renames[name] = f"[Parameter {k}]"
                el = el.replace(f"name='{name}'", f"name='{renames[name]}'", 1)
                print(f"  carry: parameter {cap!r} is {name} in {src.name}, which the start uses: now {renames[name]}")
                name = renames[name]
            used.add(name)
            caps.add(cap)
            new_cols.append(el if el.endswith("\n") else el + "\n")
        pieces += new_cols
        bds = ds_blocks(xml).get("Parameters")
        if bds:
            head, sep, tail = bds[1].rpartition("</datasource>")
            close = re.search(r"([ \t]*)$", head).group(1)
            xml = xml.replace(bds[1], head[:len(head) - len(close)] + "".join(new_cols) + close + sep + tail, 1)
        else:
            top = _top_datasources(xml)
            at = top.start() + len("<datasources>")
            xml = (xml[:at] + "\n    <datasource hasconnection='false' inline='true' name='Parameters' version='18.1'>"
                   "\n      <aliases enabled='yes' />\n" + "".join(new_cols).rstrip("\n") + "\n    </datasource>"
                   + xml[at:])
    used_by = "".join(m.group(0) for m in (_block(sxml, "worksheet", n) for n in spec.get("sheets", [])) if m)
    keep, kept, ds_els = set(spec.get("keep_calcs", [])), set(), []
    for cap in spec.get("datasources", []):
        hit = [(n, el) for n, (c, el) in ds_blocks(sxml).items() if (c or n) == cap and n != "Parameters"]
        if not hit:
            raise ValueError(f"{src.name} has no data source {cap!r} to carry")
        name, el = hit[0]
        base = ds_blocks(xml)
        if name in base or any((c or n) == cap for n, (c, _) in base.items()):
            raise ValueError(f"the start already has a data source {cap!r} ({name})")
        el, others = _carry_files(_rename_params(el, renames), smembers, others, src, cap)
        el, gone, hit_keep = _drop_unused_calcs(el, used_by, keep, cap)
        kept |= set(hit_keep)
        if gone:
            print(f"  carry: {cap!r} without the calcs no carried sheet uses: {', '.join(gone)} (keep_calcs keeps one)")
        ds_els.append((cap, el))
        pieces.append(el)
        top = _top_datasources(xml)
        block = top.group(0)
        xml = xml[:top.start()] + _insert_before_close(block, "datasources", el) + xml[top.end():]
    for name in spec.get("sheets", []):
        ws, win = _block(sxml, "worksheet", name), _block(sxml, "window", name)
        if not ws or not win:
            raise ValueError(f"{src.name} has no worksheet {name!r} (with its window) to carry")
        ws_x = _rename_params(ws.group(0), renames)
        win_x = _rename_params(win.group(0), renames).replace(" maximized='true'", "")
        pieces += [ws_x, win_x]
        bws = _block(xml, "worksheet", name)
        if bws:
            xml = xml.replace(bws.group(0), ws_x if ws_x.endswith("\n") else ws_x + "\n", 1)
            bwin = _block(xml, "window", name)
            xml = (xml.replace(bwin.group(0), win_x if win_x.endswith("\n") else win_x + "\n", 1) if bwin
                   else _insert_before_close(xml, "windows", win_x))
        else:
            if _block(xml, "dashboard", name):
                raise ValueError(f"the start has a dashboard named {name!r}: a carried worksheet can't take its name")
            xml = _insert_before_close(_insert_before_close(xml, "worksheets", ws_x), "windows", win_x)
        xml = re.sub(rf"\s*<thumbnail [^>]*name='{_x(name)}'[^>]*>.*?</thumbnail>", "", xml, flags=re.S)
    if keep - kept:
        raise ValueError(f"carry: keep_calcs {', '.join(sorted(keep - kept))}: no such calc in a carried data source")
    missing = _missing_for(xml, spec.get("sheets", [])) + [p for c, el in ds_els for p in _params_missing(el, xml, c)]
    if missing:
        raise ValueError(f"carried from {src.name}, but the start hasn't what they depend on: {'; '.join(missing)}")
    xml = _merge_manifest(xml, sxml, "".join(pieces))
    if _build_no(sxml) > _build_no(xml):
        print(f"  carry: {src.name} was saved by a newer Tableau (build {_build_no(sxml)}) than the start "
              f"({_build_no(xml)}): rehearse the start before a take")
    print(f"  carry from {src.name}: " + "; ".join(f"{k} {', '.join(spec[k])}" for k in CARRY_KEYS[1:] if spec.get(k)))
    return xml, others


_MANIFEST = re.compile(r"<document-format-change-manifest>(.*?)</document-format-change-manifest>", re.S)


def _bare(entry):
    """A manifest entry's feature name: `_.fcp.X.true...X` and `X` are both X."""
    return entry.split("...")[-1]


def _merge_manifest(xml, sxml, carried):
    """The start's document-format manifest with every entry of the source's it lacks, and each _.fcp feature the
    carried XML uses, in Tableau's order (by feature name). Tableau validates a workbook against the features its
    manifest declares: a carried sheet with shelf-sorts or a context filter in a Starter whose manifest lacks
    IntuitiveSorting, IntuitiveSorting_SP2 and CascadingFilters doesn't open ("no declaration found for element
    shelf-sorts", S2 on 2026.3, 2026-11-14 23:42; Fable g12 N7); an undeclared _.fcp feature's elements read as off
    (the 02 Solution's dotted Moving Avg line). The source's whole manifest, not only what the pieces use: the
    gated elements have no marker in the XML to find them by, and the source was saved with them."""
    man = _MANIFEST.search(xml)
    if not man:                                        # g2fix S4: a self-closing manifest opened, none at all said
        empty = re.search(r"<document-format-change-manifest\s*/>", xml)
        smat = _MANIFEST.search(sxml)
        if not (smat and re.search(r"<[\w.]+\s*/>", smat.group(1))) and not re.search(r"_\.fcp\.", carried):
            return xml
        if not empty:
            raise ValueError("the start has no document-format manifest to declare the carried pieces' features in")
        nl = "\r\n" if "\r\n" in xml[:2000] else "\n"
        xml = xml[:empty.start()] + f"<document-format-change-manifest>{nl}  </document-format-change-manifest>" + \
            xml[empty.end():]
        man = _MANIFEST.search(xml)
    nl = "\r\n" if "\r\n" in man.group(1) else "\n"
    have = re.findall(r"<([\w.]+)\s*/>", man.group(1))
    if re.sub(r"<[\w.]+\s*/>", "", man.group(1)).strip():   # g2fix N1: rebuilt from bare entries only
        raise ValueError("the start's document-format manifest holds more than bare entries: not rebuilt")
    names = {_bare(e) for e in have}
    smat = _MANIFEST.search(sxml)
    add = [e for e in (re.findall(r"<([\w.]+)\s*/>", smat.group(1)) if smat else []) if _bare(e) not in names]
    names |= {_bare(e) for e in add}
    add += [f"_.fcp.{f}.true...{f}" for f in sorted(set(re.findall(r"_\.fcp\.([A-Za-z0-9]+)\.true\.\.\.", carried)))
            if f not in names]
    if not add:
        return xml
    entries = sorted(have + add, key=_bare)
    pad = re.search(r"\n([ \t]*)<", man.group(1))
    pad = pad.group(1) if pad else "    "
    close = re.search(r"\n([ \t]*)$", man.group(1))
    body = "".join(f"{nl}{pad}<{e} />" for e in entries) + nl + (close.group(1) if close else "")
    print(f"  carry: the start's manifest now declares {', '.join(_bare(e) for e in add)} (the source's, or a "
          "feature a carried piece uses)")
    return xml[:man.start(1)] + body + xml[man.end(1):]


def _missing_for(xml, sheets):
    """What each of `sheets` depends on that the workbook hasn't: a data source, a field defined by a calculation
    (a calc, group or bin) in a data source, or a parameter."""
    import html
    blocks = ds_blocks(xml)
    params = param_columns(xml)
    out = []
    for name in sheets:
        ws = _block(xml, "worksheet", name).group(0)
        for m in re.finditer(r"<datasource-dependencies datasource='([^']*)'>(.*?)</datasource-dependencies>", ws,
                             re.S):
            dsn, inner = html.unescape(m.group(1)), m.group(2)
            if dsn == "Parameters":
                out += [f"{name}: parameter {n}" for n in re.findall(r"<column [^>]*?name='([^']*)'", inner)
                        if n not in params]
                continue
            if dsn not in blocks:
                out.append(f"{name}: data source {dsn}")
                continue
            for cm in re.finditer(r"<column ([^>]*?)>\s*<calculation ", inner):
                a = _attrs(cm.group(1))
                if f"name='{a.get('name')}'" not in blocks[dsn][1]:
                    out.append(f"{name}: field {a.get('caption') or a.get('name')} in {blocks[dsn][0] or dsn}")
    return out


def course_solution(starter):
    """The course's Solution beside a Starter: <course>/Starters/NN-Starter-X.twbx -> <course>/Solutions/NN-Solution-X.twbx
    (Journey 1's and 2's folders), or None when there is none."""
    p = Path(starter)
    m = re.fullmatch(r"(\d+)-Starter-(.+)", p.stem)
    if not m or p.parent.name != "Starters":
        return None
    sol = p.parent.parent / "Solutions" / f"{m.group(1)}-Solution-{m.group(2)}{p.suffix}"
    return sol if sol.exists() else None


def _xml_of(workbook):
    workbook = Path(workbook)
    if workbook.suffix == ".twbx":
        with zipfile.ZipFile(workbook) as z:
            return z.read(next(n for n in z.namelist() if n.endswith(".twb") and "/" not in n)).decode("utf-8")
    return workbook.read_text(encoding="utf-8")


DASH_EXTRA = ("zones", "zone_format", "title", "actions", "global_filters")   # D1 (module 07), each only when named
STORY_KEYS = ("points", "navigator", "annotations", "selections")             # story_state's keys (always all)


def dashboard_state(workbook, name, extra=()):
    """What the end check compares on a dashboard (01-D): the sheets in it and whether each shows its title, and the
    sheets used as filters (the generated filter actions sourced on it). None when it isn't a dashboard here (a story
    is story_state's). Module 07's keys (D1), each only when `extra` (the step list's compare) names it, so 01-D's
    check stays as it was: zones, zone_format, title, actions, global_filters (see _dash_extra)."""
    bad = [k for k in extra if k not in DASH_EXTRA + DASH_EXTRA_06]
    if bad:
        raise ValueError(f"compare {bad}: not among a dashboard's {DASH_EXTRA + DASH_EXTRA_06}")
    xml = _xml_of(workbook)
    d = _block(xml, "dashboard", name)
    if not d or _is_story(d):
        return None
    body = re.sub(r"<devicelayouts>.*?</devicelayouts>", "", d.group(0), flags=re.S)
    sheets = {}
    for m in re.finditer(r"<zone ([^>]*?)/?>", body):
        attrs = dict(re.findall(r"([a-z0-9-]+)='([^']*)'", m.group(1)))
        if "name" in attrs and "type-v2" not in attrs:          # a sheet's own zone (a legend has a type-v2)
            hidden = attrs.get("show-title") == "false" or sheets.get(attrs["name"]) == "false"
            sheets[attrs["name"]] = "false" if hidden else "true"
    filters = sorted(set(re.findall(rf"<source dashboard='{_x(name)}' type='sheet' worksheet='([^']*)' />", xml)))
    out = {"sheets": dict(sorted(sheets.items())), "filters": filters}
    if extra:
        out.update(_dash_extra(xml, name, body, sorted(sheets), extra))
    return out


# -- module 07's dashboards and stories (D1) -----------------------------------------------------------------------
_FED = re.compile(r"\[federated\.[a-z0-9]+(?: \(copy(?: \d+)?\))?\]\.")   # G04 (M-3): a duplicated data source's
#   too: Tableau names a Duplicate "federated.<id> (copy)", the next "(copy 2)" (Journey 2, 04-C and 04-D)
FMT_KEEP = ("border-style", "border-color", "border-width", "background-color", "corner-radius")
SIDES = ("top", "right", "bottom", "left")
WIDEST_MARGIN = 1.2      # a horizontal container's widest child is named only when 20% wider than the next (07-A:
                         # "the title short, the filter as long as possible"; Map and Tree at half each name none)


def _zone_format(zone_el, default_pad):
    """A zone's own zone-style, normalised: Tableau's feature-flagged form (<_.fcp.DashboardRoundedCorners.true...format
    attr='corner-radius'>, the Solution's) read as a plain format; margin (all sides) split into its four sides, a
    margin-<side> overriding it; a border of style none dropped with its colour and width (Tableau writes none, 0 and
    #000000 on every sheet's zone); a side not saved is the zone's default (`default_pad`: 0 for a container, which
    Tableau leaves unsaved; a sheet's, title's or text's 4, which it saves or not). A padding that is the default on
    every side is no padding key, as no margin at all (Fable S, 2: a saved default changes nothing a viewer sees)."""
    import xml.etree.ElementTree as ET
    st = next((c for c in zone_el if c.tag == "zone-style"), None)
    fmt = {}
    for f in (st if st is not None else []):
        attr, val = f.get("attr"), f.get("value")
        if attr:
            fmt[attr] = val
    out = {k: fmt[k] for k in FMT_KEEP if k in fmt}
    if out.get("border-style", "none") == "none":
        for k in ("border-style", "border-color", "border-width"):
            out.pop(k, None)
    if "margin" in fmt or any(f"margin-{s}" in fmt for s in SIDES):
        base = fmt.get("margin")
        pad = {s: fmt.get(f"margin-{s}", base) for s in SIDES}
        padding = ",".join(p if p is not None else default_pad for p in (pad[s] for s in SIDES))
        if padding != ",".join([default_pad] * 4):
            out["padding"] = padding
    return out


def _zone_kind(a, field_caption):
    t = a.get("type-v2")
    if t is None and "name" in a:
        return f"sheet:{a['name']}"
    if t == "layout-flow":
        return a.get("param", "flow")
    if t == "layout-basic":
        return "basic"
    if t == "filter":
        return f"filter:{a.get('name', '')}:{field_caption(a.get('param', ''))}"
    if t in ("color", "size", "shape", "map"):         # a legend (Tableau's own type for each kind of legend)
        return f"legend-{t}:{a.get('name', '')}"
    if t == "dashboard-object":
        return "button"
    return t or "zone"


def _text_runs(el):
    """A text zone's words as runs of (text, bold, underline), whitespace normalised and neighbours with the same
    style joined: the font, size and colour aren't compared (07-A: the manual names none)."""
    runs, gap = [], False
    for r in el.iter("run"):
        txt = re.sub(r"\s+", " ", r.text or "")
        if not txt.strip():                  # a space of another style: no style a viewer sees (Fable S, 4)
            gap = gap or bool(txt)
            continue
        style = (r.get("bold") == "true", r.get("underline") == "true")
        if runs and runs[-1][1:] == style:
            runs[-1] = (runs[-1][0] + (" " if gap else "") + txt, *style)
        else:
            runs.append((txt, *style))
        gap = False
    return [[re.sub(r"\s+", " ", t).strip(), b, u] for t, b, u in runs]   # where a space falls at a style's edge


def _window_names(xml):
    """{window uuid: the sheet's name} (each <window>'s <simple-id>): a navigation button names its target by it."""
    out = {}
    for m in re.finditer(r"<window ([^>]*?)(?:/>|>(.*?)</window>)", xml, re.S):   # R108 N2: a self-closing one
        a, sid = _attrs(m.group(1)), re.search(r"<simple-id uuid='([^']*)'", m.group(2) or "")
        if sid and a.get("name"):
            out[sid.group(1).strip("{}").upper()] = a["name"]
    return out


def _nav_button(z, windows):
    """G06 (G-NAV): a zone's navigation button (<button action='tabdoc:goto-sheet window-id="{...}"'>) as {target: the
    sheet it goes to, by name; style: image or text; image: the picture's file name (packaged or not); text: a text
    button's caption; tooltip}, or None when the zone holds no such button."""
    import html
    b = z.find(".//button")
    act = html.unescape(b.get("action", "")) if b is not None else ""
    if not act.startswith("tabdoc:goto-sheet"):
        return None
    wid = re.search(r"window-id=\"?\{?([0-9A-Fa-f-]+)\}?", act)
    vs = b.find("button-visual-state")
    img = vs.findtext("image-path") if vs is not None else None
    tip = vs.findtext("tooltip-text") if vs is not None else None
    cap = vs.findtext("caption") if vs is not None else None
    bt = b.get("button-type")          # R108 N3: Tableau writes button-type='text' on a text button; else by its image
    out = {"target": (windows or {}).get(wid.group(1).upper(), wid.group(1)) if wid else None,
           "style": bt if bt in ("text", "image") else "image" if img else "text",
           "tooltip": (tip or "").strip() or None}
    if img and out["style"] == "image":
        out["image"] = re.split(r"[\\/]", img.strip())[-1]
    elif cap:
        out["text"] = re.sub(r"\s+", " ", cap).strip()
    return out


def _zone_tree(zones_el, field_caption, with_format, windows=None):
    """The dashboard's zones as a tree compared by structure, not sizes (07-A's loose layout): each container's kind
    (horz, vert, basic) and its children in screen order; a container holding one container merged with it (Tableau
    wraps a flow in a layout-basic or not, and the formatting may sit on either: the two formats merged); a container
    whose children stand in one row or column read as horz or vert; a flow of the same orientation as its parent,
    unformatted, spliced into it (one column of zones however Tableau nested it). Leaves: sheet:<name>, title,
    filter:<sheet>:<field>, legend-<kind>:<sheet>, text (its runs), button (the kind of zone it toggles). Floating
    zones (the top level after the first, tiled root) by kind and quadrant of the dashboard."""
    by_id = {z.get("id"): z for z in zones_el.iter("zone")}
    tops = [c for c in zones_el if c.tag == "zone"]
    floating_ids = {c.get("id") for c in tops[1:]}

    def toggled(i):
        """A zone a Show/Hide button toggles, by what it is (Fable S, MUST 1: by kind alone the note's container and
        the charts' column were both "vert"): floating or not, and the zone itself (its own toggles not followed)."""
        return {"floating": i in floating_ids, "zone": build(by_id[i], follow=False)}

    def leaf_extra(z, a, node, follow=True):
        if a.get("show-title") == "false":
            node["title"] = False
        if a.get("type-v2") == "text":
            node["text"] = _text_runs(z)
        nav = _nav_button(z, windows) if a.get("type-v2") == "dashboard-object" else None
        if nav:                          # G06 (G-NAV): a Navigation object, by where it goes, not a Show/Hide toggle
            node["kind"] = "nav"
            node.update(nav)
        elif a.get("type-v2") == "dashboard-object":
            ta = z.find(".//toggle-action")
            ids = re.findall(r"zone-ids=\[([0-9,\s]+)\]", ta.text or "") if ta is not None else []
            want = [i.strip() for g in ids for i in g.split(",") if i.strip() in by_id]
            node["toggles"] = (sorted((toggled(i) for i in want), key=lambda t: json.dumps(t, sort_keys=True))
                               if follow else sorted(_zone_kind(by_id[i].attrib, field_caption) for i in want))

    def build(z, follow=True, root=False):
        a = z.attrib
        node = {"kind": _zone_kind(a, field_caption)}
        if with_format and not root:     # the dashboard's own root (its 8 px outer padding): the student never sets it,
            node["format"] = _zone_format(z, "0" if a.get("type-v2") in ("layout-flow", "layout-basic") else "4")
        kids = [c for c in z if c.tag == "zone"]
        if node["kind"] in ("horz", "vert", "basic", "flow"):
            built = [(c, build(c, follow)) for c in kids]
            node["kind"] = _orient(node["kind"], [c.attrib for c, _ in built])
            key = (lambda p: int(p[0].get("x", 0))) if node["kind"] == "horz" else \
                (lambda p: (int(p[0].get("y", 0)), int(p[0].get("x", 0))))
            built.sort(key=key)
            if node["kind"] == "horz" and len(built) > 1:
                ws = sorted(((int(c.get("w", 0)), n["kind"]) for c, n in built), reverse=True)
                if ws[0][0] >= WIDEST_MARGIN * ws[1][0]:
                    node["widest"] = ws[0][1]
            node["children"] = [n for _, n in built]
            node = _merge_single(node)
            node = _splice(node)
        else:
            leaf_extra(z, a, node, follow)
        return node

    if not tops:
        return {"tiled": None, "floating": []}
    floating = []
    for z in tops[1:]:
        n = build(z)
        x, y, w, h = (int(z.get(k, 0)) for k in ("x", "y", "w", "h"))
        n["quadrant"] = ("top" if y + h / 2 < 50000 else "bottom") + "-" + ("left" if x + w / 2 < 50000 else "right")
        if z.get("hidden-by-user") == "true":
            n["hidden"] = True
        floating.append(n)
    floating.sort(key=lambda n: (n["kind"], n["quadrant"]))
    tiled = build(tops[0], root=True)   # and a root Tableau makes may save it differently from the Solution's (its
    if not tiled.get("format"):        # a single container merged into it brings its own, empty, format key
        tiled.pop("format", None)
    return {"tiled": tiled, "floating": floating}    # format left out before a single child merges into it, COULD 12)


def _orient(kind, kids):
    """A layout-basic whose children stand in one column (the same x and width) is a vert, in one row a horz."""
    if kind != "basic" or len(kids) < 2:
        return kind
    xs = {(int(k.get("x", 0)) // 200, int(k.get("w", 0)) // 200) for k in kids}
    ys = {(int(k.get("y", 0)) // 200, int(k.get("h", 0)) // 200) for k in kids}
    return "vert" if len(xs) == 1 else "horz" if len(ys) == 1 else kind


def _merge_single(node):
    """A container holding exactly one container: one node, the flow's orientation, both formats (the outer's first,
    the inner's over it), the inner's children and widest."""
    kids = node.get("children", [])
    if len(kids) != 1 or kids[0]["kind"] not in ("horz", "vert", "basic", "flow"):
        return node
    inner = kids[0]
    out = dict(inner)
    out["kind"] = inner["kind"] if inner["kind"] != "basic" else node["kind"]
    if "format" in node:
        out["format"] = {**node["format"], **inner.get("format", {})}
    return out


def _splice(node):
    """A child flow of the same orientation and without a format of its own: its children in its place."""
    if node["kind"] not in ("horz", "vert"):
        return node
    kids = []
    for c in node["children"]:
        if c["kind"] == node["kind"] and not c.get("format") and "widest" not in c:
            kids.extend(c["children"])
        else:
            kids.append(c)
    node["children"] = kids
    return node


def _strip_formats(tree):
    if isinstance(tree, dict):
        return {k: _strip_formats(v) for k, v in tree.items() if k != "format"}
    if isinstance(tree, list):
        return [_strip_formats(v) for v in tree]
    return tree


def _field_captions(xml):
    """{column name without brackets: caption} for the workbook's own datasource columns (Dest State Name for
    DestStateName): action names and URLs written either way compare equal."""
    ds = re.search(r"<datasources>(.*?)</datasources>", xml, re.S)
    out = {}
    for m in re.finditer(r"<column ([^>]*?)/?>", ds.group(1) if ds else ""):
        a = _attrs(m.group(1))
        if a.get("caption") and a.get("name", "").startswith("["):
            out[a["name"][1:-1]] = a["caption"]
    return out


def _field_token(caps):
    """A function turning a field reference into a comparable name: the column instance's middle (tqr:FlightMonth:qk
    stays as written, the datasource prefix gone)."""
    def f(ref):
        return _FED.sub("", ref or "").strip("[]")
    return f


def _tokens(s, caps):
    """An action's name or URL with each field token as <Caption>: <[DestStateName]> (Insert's form, the Solution's)
    and <Dest State Name> compare equal."""
    import html
    s = html.unescape(s or "")
    return re.sub(r"<\[([^\]]+)\]>", lambda m: f"<{caps.get(m.group(1), m.group(1))}>", s)


def _sheet_set(source_el, dash_sheets_of, default_dash):
    """The sheets an action's source covers: a worksheet named, the dashboard's sheets but those excluded, or all."""
    if source_el is None:
        return None
    dash = source_el.get("dashboard") or default_dash
    if source_el.get("worksheet"):
        return sorted([source_el.get("worksheet")])
    excl = {e.get("name") for e in source_el.findall("exclude-sheet")}
    return sorted(set(dash_sheets_of(dash)) - excl)


def _actions(xml, name, caps, dash_sheets_of):
    """The actions sourced on dashboard `name`, sorted by name: kind (filter, highlight, url), the source sheets, the
    target dashboard and its sheets, how it runs (Select, Hover, Menu: no <activation> is Menu), how it clears, the
    fields it filters on, and a URL's link."""
    import html
    import xml.etree.ElementTree as ET
    m = re.search(r"<actions>.*?</actions>", xml, re.S)
    if not m:
        return []
    root = ET.fromstring(re.sub(r"\s[\w.]+:[\w.-]+='[^']*'", "", m.group(0)))
    out = []
    for act in root.findall("action"):
        src = act.find("source")
        if src is None or src.get("dashboard") != html.unescape(name):
            continue
        cmd, link, actv = act.find("command"), act.find("link"), act.find("activation")
        params = {p.get("name"): p.get("value") for p in (cmd.findall("param") if cmd is not None else [])}
        kind = "url" if link is not None else {"tsc:tsl-filter": "filter", "tsc:brush": "highlight"}.get(
            cmd.get("command") if cmd is not None else "", cmd.get("command") if cmd is not None else "?")
        a = {"name": _tokens(act.get("caption"), caps), "kind": kind,
             "source": _sheet_set(src, dash_sheets_of, name),
             "run_on": (actv.get("type") if actv is not None else "on-menu")}
        if kind != "url":
            target = params.pop("target", None)
            excl = {s for s in (params.pop("exclude", "") or "").split(",") if s}
            a["target"] = {"dashboard": target,
                           "sheets": sorted(set(dash_sheets_of(target)) - excl) if target else None}
            a["clearing"] = (actv.get("auto-clear", "false") if actv is not None else "false")
            a["params"] = dict(sorted(params.items()))
        else:
            a["url"] = _tokens(link.get("expression"), caps)
        out.append(a)
    out += _param_set_actions(xml, root, name, caps, dash_sheets_of)
    return sorted(out, key=lambda a: a["name"])


def _caption_field(ref, caps):
    """A source field's reference as derivation:caption:type ([federated.x].[none:Calculation_1606...:ok] reads
    none:Flight Year:ok): a calc's id is the take's own, its caption the Solution's."""
    tok = _FED.sub("", ref or "").strip("[]")
    parts = tok.split(":")
    if len(parts) >= 3:
        parts[1] = caps.get(parts[1], parts[1])
        return ":".join(parts)
    return caps.get(tok, tok)


def _param_set_actions(xml, root, name, caps, dash_sheets_of):
    """G06 (G-ACT, Journey 2 module 06): the parameter actions (<edit-parameter-action>) and set actions
    (<edit-group-action>) sourced on dashboard `name`, read beside _actions' filter, highlight and URL actions (which
    never saw them). parameter: the target parameter and the source field by caption, the aggregation (agg-type) and
    the clearing (clear-option's type and value: assign-fixed-value i:1 is "Set value to 1"); set: the target set by
    caption, what running it does (add-or-remove-marks: assign, add, remove) and the clearing (selection-clear-set-option:
    do-nothing is Keep set values, show-all is Add all values to set, remove-all Remove all values). Only a workbook
    holding these elements reads differently, so every earlier end check compares as it did."""
    import html
    kinds = {"edit-parameter-action": "parameter", "edit-group-action": "set"}
    if not any(c.tag in kinds for c in root):
        return []
    params = {n: cap for n, (cap, _) in param_columns(xml).items()}
    groups = {}
    for m in re.finditer(r"<group ([^>]*?)>", xml):
        g = _attrs(m.group(1))
        if g.get("name") and g.get("caption"):
            groups.setdefault(g["name"].strip("[]"), html.unescape(g["caption"]))
    out = []
    for act in root:
        kind = kinds.get(act.tag)
        src = act.find("source")
        if kind is None or src is None or src.get("dashboard") != html.unescape(name):
            continue
        actv = act.find("activation")
        p = {x.get("name"): x.get("value") for x in act.findall("params/param")}
        a = {"name": _tokens(act.get("caption"), caps), "kind": kind,
             "source": _sheet_set(src, dash_sheets_of, name),
             "run_on": (actv.get("type") if actv is not None else "on-menu")}
        if kind == "parameter":
            target = p.get("target-parameter") or ""
            pname = target.split("].", 1)[1] if "]." in target else target
            agg, clear = act.find("agg-type"), act.find("clear-option")
            a["target"] = params.get(pname, pname.strip("[]"))
            a["field"] = _caption_field(p.get("source-field"), caps)
            a["aggregation"] = agg.get("type") if agg is not None else None
            a["clearing"] = ({"type": clear.get("type"), "value": clear.get("value")} if clear is not None
                             else None)
        else:
            target = _FED.sub("", p.get("target-group") or "").strip("[]")
            marks = act.find("add-or-remove-marks")
            a["target"] = groups.get(target, target)
            a["assign"] = marks.get("value") if marks is not None else None
            a["clearing"] = p.get("selection-clear-set-option")
        out.append(a)
    return out


def _global_filters(xml, field):
    """The workbook's filters applied to every sheet on a data source (<shared-views>: "All Using This Data Source"):
    {field: kind and, for a list, the members it keeps or leaves out}. A range's bounds aren't compared: an untouched
    filter's are the data's own, and Tableau may save them or not."""
    sv = re.search(r"<shared-views>(.*?)</shared-views>", xml, re.S)
    out = {}
    for m in re.finditer(r"<filter ([^>]*?)(?:/>|>(.*?)</filter>)", sv.group(1) if sv else "", re.S):
        a, inner = _attrs(m.group(1)), m.group(2) or ""
        col = field(a.get("column", ""))
        if a.get("class") == "categorical":
            excl = "function='except'" in inner or "ui-enumeration='exclusive'" in inner
            members = sorted(re.findall(r"function='member' [^>]*?member='([^']*)'", inner))
            out[col] = {"kind": "exclude" if excl else "include", "members": members}
        else:
            out[col] = {"kind": a.get("class")}
    return dict(sorted(out.items()))


def _dash_extra(xml, name, body, sheets, keys):
    import xml.etree.ElementTree as ET
    caps = _field_captions(xml)
    field = _field_token(caps)
    out = {}
    clean = re.sub(r"<(/?)_\.fcp\.[A-Za-z0-9]+\.(?:true|false)\.\.\.", r"<\1", body)   # flagged elements read plainly
    clean = re.sub(r"\s[\w.]+:[\w.-]+='[^']*'", "", clean)        # and no undeclared prefixes
    d = ET.fromstring(clean)
    zones_el = d.find("zones")
    zl = zones_el if zones_el is not None else ET.Element("zones")
    if "zones" in keys:                  # its own tree: a format never changes what it nests (Fable S, 2)
        out["zones"] = _strip_formats(_zone_tree(zl, field, False, _window_names(xml)))
    if "zone_format" in keys:
        out["zone_format"] = _zone_tree(zl, field, True, _window_names(xml))
    if "title" in keys:
        t = d.find("layout-options/title")
        text = re.sub(r"\s+", " ", "".join(r.text or "" for r in t.iter("run"))).strip() if t is not None else None
        shown = zones_el is not None and any(z.get("type-v2") == "title" for z in zones_el.iter("zone"))
        out["title"] = {"text": text, "shown": shown}
    if "actions" in keys:
        def dash_sheets_of(dname):
            if dname == name:
                return sheets
            st = dashboard_state_sheets(xml, dname)
            return st
        out["actions"] = _actions(xml, name, caps, dash_sheets_of)
    if "global_filters" in keys:
        out["global_filters"] = _global_filters(xml, field)
    if "hidden_sheets" in keys:          # G06 (G-HIDE): workbook-wide, read on a dashboard too
        out["hidden_sheets"] = _hidden_sheets(xml)
    return out


def dashboard_state_sheets(xml, name):
    d = _block(xml, "dashboard", name)
    if not d:
        return []
    return sorted({a["name"] for a in (_attrs(m.group(1)) for m in re.finditer(r"<zone ([^>]*?)/?>", d.group(0)))
                   if "name" in a and "type-v2" not in a})


def story_state(workbook, name):
    """What the end check compares on a story (D1, 07-C): the points in order (caption, the sheet each captures), the
    navigator's height (Edit Height, a fixed-size on the flipboard-nav zone; None when never set), each point's
    annotations (words, and the mark: its dimension values, the measure left out) and selections (each selected
    mark's dimension values). The story's formats aren't compared (07-C: "format as desired"). Each point is read
    as committed (<capturedDeltas>): a change made on a point and never Updated (the caption balloon's Update) waits in
    <currentDeltas>, which the story doesn't show a viewer, and is listed under "pending" (07-C mapping, 2026-11-12).
    None when `name` isn't a story here."""
    import html
    import xml.etree.ElementTree as ET
    xml = _xml_of(workbook)
    d = _block(xml, "dashboard", name)
    if not d or not _is_story(d):
        return None
    clean = re.sub(r"\s[\w.]+:[\w.-]+='[^']*'", "", d.group(0))
    clean = re.sub(r"<(/?)_\.fcp\.[A-Za-z0-9]+\.(?:true|false)\.\.\.", r"<\1", clean)
    root = ET.fromstring(clean)
    nav = next((z for z in root.iter("zone") if z.get("type-v2") == "flipboard-nav"), None)
    field = _field_token(None)

    def dims(tref):
        cols = [field(f.text) for f in tref.findall("tuple-descriptor/columns/field")]
        vals = [html.unescape(v.text or "").strip('"') for v in tref.findall("tuple/value")]
        return {c: v for c, v in zip(cols, vals) if not re.match(r"(sum|avg|cnt|ctd|min|max|attr|usr):", c)}

    def committed(sp):
        """The parts of a point the story shows: its capturedDeltas, never the currentDeltas a change not Updated
        leaves (a point made by Blank and never changed has neither)."""
        return [c for c in sp if c.tag != "currentDeltas"]

    points, ann, sel, pending = [], {}, {}, []
    for sp in root.iter("story-point"):
        cap = sp.get("caption", "")
        points.append([cap, sp.get("captured-sheet", "")])
        if sp.find("currentDeltas") is not None:
            pending.append(cap)
        a = []
        for an in (an for part in committed(sp) for an in part.iter("annotation")):
            words = re.sub(r"\s+", " ", "".join(r.text or "" for r in an.iter("run"))).strip()
            tr = an.find(".//visual-coordinate/tuple-reference")
            a.append({"text": words, "mark": dims(tr) if tr is not None else None})   # Point or Mark: both pin a mark
        if a:
            ann[cap] = sorted(a, key=lambda x: x["text"])
        marks = [dims(tr) for part in committed(sp) for ts in part.iter("tuple-selection")
                 for tr in ts.findall("tuple-reference")]
        if marks:
            sel[cap] = sorted(marks, key=lambda m: sorted(m.items()))
    return {"points": points, "navigator": nav.get("fixed-size") if nav is not None else None,
            "annotations": ann, "selections": sel, "pending": pending}


def selections_by(sel, field):
    """A story's selections by one field's values (07-C's Largest Region: the region of every selected state):
    {point: {"values": [the field's values], "n": marks selected}}. take.compare_sheets compares these with the
    check's selection_by slack (the Solution selects 17 of East's 18 states)."""
    missing = sorted(p for p, marks in sel.items() if any(field not in m for m in marks))
    if missing:                           # Fable S, 6: a field no mark carries compared the counts alone
        raise ValueError(f"selection_by field {field!r} is not on every selected mark of {missing}")
    return {p: {"values": sorted({str(m[field]) for m in marks}), "n": len(marks)} for p, marks in sel.items()}


def annotations_by(ann, fields):
    """A story's annotations with each mark cut to `fields` (07-C's COVID Dip: the month, ["tqr:FlightMonth:qk"], so
    a note on any state's band of the area chart at that month passes; Fable S, 5). A field missing from a mark the
    Solution annotates is an error, not a pass (as selections_by)."""
    out = {}
    for p, notes in ann.items():
        cut = []
        for n in notes:
            m = n.get("mark") or {}
            missing = [f for f in fields if f not in m]
            if missing:
                raise ValueError(f"annotation_by fields {missing} are not on {p!r}'s note {n.get('text')!r}")
            cut.append({"text": n.get("text"), "mark": {f: m[f] for f in fields}})
        out[p] = sorted(cut, key=lambda x: (x["text"], sorted(x["mark"].items())))
    return out


def sheet_kind(workbook, name):
    """"worksheet", "dashboard", "story", or None: what `name` is in the workbook (the end check picks its state)."""
    xml = _xml_of(workbook)
    if _block(xml, "worksheet", name):
        return "worksheet"
    d = _block(xml, "dashboard", name)
    if not d:
        return None
    return "story" if _is_story(d) else "dashboard"


def _is_story(d):
    """A <dashboard> block is a story when its opening tag says type='storyboard' (Fable S, COULD 10)."""
    tag = re.match(r"\s*<dashboard [^>]*>", d.group(0))
    return bool(tag) and "type='storyboard'" in tag.group(0)


def _calc_names(xml):
    """{column name without brackets: caption} for every calculated field in the workbook."""
    out = {}
    for m in re.finditer(r"<column ([^>]*)>\s*<calculation class='tableau'", xml):
        a = dict(re.findall(r"([a-z0-9-]+)='([^']*)'", m.group(1)))
        if a.get("caption") and a.get("name", "").startswith("["):
            out[a["name"][1:-1]] = a["caption"]
    return out


def _calcs_by_caption(s, calcs):
    """A shelf's text with each calculated field's own name swapped for calc(<caption>)."""
    for name in sorted(calcs, key=len, reverse=True):
        s = re.sub(rf"(?<=[\[:]){re.escape(name)}(?=[\]:])", f"calc({calcs[name]})", s)
    return s


EXTRA = ("encodings", "color", "labels", "computed_sorts", "filters", "bins", "annotations", "axis_titles",
         # G2 (Journey 2, modules 01 and 02): _j2_state's keys
         "parameters", "cards", "calcs", "table_calcs", "reference_lines", "axes", "marks", "number_formats",
         "datasources",
         # S3 (Journey 2, module 03): the Measure Values card (_measure_values)
         "measure_values")
J2_EXTRA = EXTRA[8:17]
# G04 (Journey 2, module 04): the data model and the blend (_model_state). Kept out of EXTRA, so a step list or a
# script that asks for "every key" (tableau.EXTRA) reads exactly what it read before; named in a compare like any key
EXTRA_04 = ("datamodel", "blend")
# G05 (Journey 2, module 05: the hex map and the background image; _map_state). Kept out of EXTRA and EXTRA_04 as
# G04's were, so every earlier step list and script reads what it read before; named in a compare like any key
EXTRA_05 = ("connections", "background_images", "map", "formats", "sheet_title", "lines", "mark_format")
# G06 (Journey 2, module 06: parameter and set actions, viz in tooltip, navigation; _m06_state). Kept out of every
# earlier tuple as G04's and G05's were; named in a compare like any key. hidden_sheets also reads on a dashboard.
EXTRA_06 = ("sets", "aliases", "tooltip", "hidden_sheets")
DASH_EXTRA_06 = ("hidden_sheets",)


def _attrs(s):
    return dict(re.findall(r"([a-z0-9:-]+)='([^']*)'", s))


def _top_filter(inner, ref):
    """A Top filter's settings (G2, 01-A: By field > Top > a number or a parameter, by an aggregate), or None: its count
    (a number, or param(<caption>)), its end (top or bottom), the expression it ranks by, the direction."""
    end = re.search(r"<groupfilter ([^>]*?)function='end'([^>]*)>", inner)
    if not end:
        return None
    a = _attrs(end.group(1) + end.group(2))
    order = re.search(r"<groupfilter ([^>]*?)function='order'([^>]*)>", inner)
    o = _attrs(order.group(1) + order.group(2)) if order else {}
    import html
    return {"count": ref(a.get("count", "")), "end": a.get("end"), "by": ref(html.unescape(o.get("expression", ""))),
            "direction": o.get("direction")}


def _measure_values(body, ref):
    """S3 (Journey 2, 03-A and 03-B): the measures on the Measure Values card, in the card's order: the members of
    the sheet's Measure Names filter (Tableau writes one whenever Measure Values is in the view), ordered as its
    <manual-sort> lists them (the card's order, written when a measure is added or moved; without one, the filter's
    own order). Each measure is read through `ref`: no data source prefix, a calc by its caption (a take's own
    [Calculation_<id>] never matches the Solution's, 05-B), so [avg:calc(Flights Per Airport):qk] says both the field
    and its aggregation. [] when the sheet has no Measure Values.
    Fable's review (research/tj2/S/fable/REVIEW_s3.md): an Exclude on Measure Names (the card then shows every
    measure but the listed ones) reads with "(all except)" first, so it never equals the same list kept (M1); a filter
    in a form nobody has mapped (no member entry, or a function other than union, member, except, level-members: a
    range, say) reads as its own text, so two such cards are equal only when they are written alike, and never equal
    to an empty card (S1); a manual-sort saved DESC is read reversed (N1)."""
    import html
    f = re.search(r"<filter [^>]*?column='[^']*\[:Measure Names\]'[^>]*>(.*?)</filter>", body, re.S)
    if not f:
        return []
    inner = f.group(1)
    read = lambda v: ref(html.unescape(v).strip('"'))
    members = [read(v) for v in re.findall(r"function='member' [^>]*?member='([^']*)'", inner)]
    forms = set(re.findall(r"function='([^']*)'", inner))
    if not members or forms - {"union", "member", "except", "level-members"}:
        return ["unread: " + re.sub(r"\s+", " ", inner).strip()]
    order = re.search(r"<manual-sort column='[^']*\[:Measure Names\]'([^>]*)>(.*?)</manual-sort>", body, re.S)
    listed = [read(b) for b in re.findall(r"<bucket>(.*?)</bucket>", order.group(2))] if order else []
    if order and "direction='DESC'" in order.group(1):
        listed.reverse()
    excl = "function='except'" in inner or "ui-enumeration='exclusive'" in inner
    return (["(all except)"] if excl else []) + [m for m in listed if m in members] + [
        m for m in members if m not in listed]


def _extra_state(xml, body, strip, keys, win=None, pref=None):
    """Module 06's keys (gap G1), each only when asked for, so every end check passed before compares as it did:
    encodings: each pane's Marks-card fields, "<shelf>: <column instance>" sorted (pcto: is Percent of Total);
    color: the colour encoding's settings (palette, reverse, center, ...), its field left out; labels: the panes' mark
    labels shown ("true", "false", or None when never set); computed_sorts: (field, direction, by) of a sort made from
    the toolbar (<computed-sort>, which shelf_sort_v2 doesn't see); filters: {field: {kind, members}} (kind include or
    exclude; kept_filters() turns both into the members kept, so an Exclude and an inclusive list compare equal);
    bins: {caption: {formula, size, peg}} of the workbook's bin fields; annotations: the sheet's annotation texts;
    axis_titles (D1, 07-A): each axis title set on the sheet, {field: text} ("" for a deleted title)."""
    out = {}
    if "encodings" in keys:
        enc = [f"{attr}: {strip(col)}" for pane in re.findall(r"<encodings>(.*?)</encodings>", body, re.S)
               for attr, col in re.findall(r"<([a-z-]+) column='([^']*)'", pane)]
        out["encodings"] = sorted(enc)
    if "color" in keys:
        m = re.search(r"<encoding attr='color' ([^>]*?)\s*/?>", body)
        a = _attrs(m.group(1)) if m else {}
        a.pop("field", None)
        out["color"] = dict(sorted(a.items()))
    if "labels" in keys:
        panes = re.search(r"<panes>(.*?)</panes>", body, re.S)
        shown = re.findall(r"<format attr='mark-labels-show' value='([^']*)'", panes.group(1) if panes else "")
        out["labels"] = shown[-1] if shown else None
    if "computed_sorts" in keys:        # Tableau 2026.3 saves the toolbar's Sort Ascending on a view with no rows or
        out["computed_sorts"] = sorted(     # columns as a <manual-sort> list in the measure's order (06-C's mapping:
            [(strip(c), d, strip(u)) for c, d, u in re.findall(     # IFP first, ATL last); 2026.1 saved a computed
                r"<computed-sort column='([^']*)' direction='([^']*)' using='([^']*)'", body)] +   # sort: a check
            [(strip(c), d, _manual_order(inner)) for c, d, inner in re.findall(   # copy says which form it expects
                r"<manual-sort column='([^']*)' direction='([^']*)'\s*(?:/>|>(.*?)</manual-sort>)", body, re.S)
             # S3 (Fable S2): the Measure Values card's own order is measure_values', by caption, when that key is
             # named (its buckets hold the take's own Calculation_<id>, which never equals the Solution's)
             if not ("measure_values" in keys and strip(c) == "[:Measure Names]")])
    if "filters" in keys:
        filters = {}
        for m in re.finditer(r"<filter ([^>]*?)(?:/>|>(.*?)</filter>)", body, re.S):   # a self-closing filter (a
            a = _attrs(m.group(1))                     # relative date) doesn't run on into the next one (Fable S2)
            col, inner = strip(a.get("column", "")), m.group(2) or ""
            if col == "[:Measure Names]" and "measure_values" in keys:
                # S3 (03): its members are compared by caption and in the card's order (measure_values); the
                # filter's kind and its context stay here, so an Exclude or Add to Context still differs (Fable M1)
                filters[col] = {"kind": "exclude" if ("function='except'" in inner
                                                      or "ui-enumeration='exclusive'" in inner) else "include",
                                "members": [], **({"context": True} if a.get("context") == "true" else {})}
                continue
            if a.get("class") == "categorical":
                excl = "function='except'" in inner or "ui-enumeration='exclusive'" in inner
                members = sorted(re.findall(r"function='member' [^>]*?member='([^']*)'", inner))
                filters[col] = {"kind": "exclude" if excl else "include", "members": members}
                if a.get("context") == "true":           # G2 (01-A): Add to Context; only when set, so a filter
                    filters[col]["context"] = True        # of modules 05 to 07 reads as it did
                top = _top_filter(inner, pref or strip)
                if top:                                   # G2 (01-A): the Filter dialog's Top tab
                    filters[col]["top"] = top
            else:
                bounds = [f"{k}={v}" for k, v in re.findall(r"<(min|max)>(.*?)</\1>", inner, re.S)]   # Fable S1:
                filters[col] = {"kind": a.get("class"), "members": sorted(   # the bounds are child elements, and
                    bounds + [f"{k}={v}" for k, v in a.items()                 # included-values is on the filter
                              if k not in ("class", "column")])}
        out["filters"] = filters
    if "bins" in keys:
        ds = re.search(r"<datasources>(.*?)</datasources>", xml, re.S)
        bins = {}
        for m in re.finditer(r"<column ([^>]*)>\s*<calculation class='bin' ([^>]*?)/>", ds.group(1) if ds else ""):
            c, b = _attrs(m.group(1)), _attrs(m.group(2))
            bins[c.get("caption", c.get("name", ""))] = {k: b.get(k) for k in ("formula", "size", "peg")}
        out["bins"] = bins
    if "axis_titles" in keys:            # D1 (07-A): an axis title edited, {field: title}; a blank title is ""
        out["axis_titles"] = dict(sorted((strip(f), v) for f, v in re.findall(
            r"<format attr='title' [^>]*?field='([^']*)'[^>]*?value='([^']*)'", body)))
    if "annotations" in keys:
        out["annotations"] = sorted(strip("".join(_run_text(r) for r in re.findall(r"<run\b[^>]*>(.*?)</run>", a,
                                                                                   re.S)))
                                    for a in re.findall(r"<annotation .*?</annotation>", body, re.S))
    if any(k in keys for k in J2_EXTRA):
        out.update(_j2_state(xml, body, keys, win or "", pref or strip))
    if "measure_values" in keys:
        out["measure_values"] = _measure_values(body, pref or strip)
    if any(k in keys for k in EXTRA_04):
        out.update(_model_state(xml, body, keys, strip))
    if any(k in keys for k in EXTRA_05):
        out.update(_map_state(xml, body, keys, pref or strip))
    if any(k in keys for k in EXTRA_06):
        out.update(_m06_state(xml, body, keys))
    return out


def _hidden_sheets(xml):
    """G06 (G-HIDE): the sheets whose tabs are hidden (<window hidden='true'>, Hide Sheet or Hide All Sheets), sorted."""
    import html
    return sorted(html.unescape(a["name"]) for a in (_attrs(m.group(1)) for m in re.finditer(r"<window ([^>]*?)>", xml))
                  if a.get("hidden") == "true" and a.get("name"))


def _m06_state(xml, body, keys):
    """G06 (Journey 2, module 06), each key only when `keys` names it:
      sets: the workbook's sets (<group user:ui-builder='filter-group'>), {caption: {field: the set's field by caption,
        kind: members, condition or top}}; the members aren't compared (a set action changes them as the take hovers
        and clicks: the Solution's Dest Region Set holds every region, the manual's only Central);
      aliases: the aliases of the fields the sheet uses ({caption: {member key: alias}}, Null as %null%);
      tooltip: the sheet's own tooltip: {custom: False} for Tableau's default, else show_buttons (Include command
        buttons), its text (whitespace and Tableau's paragraph mark gone, a sheet tag left out) and the sheets inserted
        (viz in tooltip: sheet, maxwidth, maxheight, filter);
      hidden_sheets: the workbook's hidden sheets (_hidden_sheets)."""
    import html
    import xml.etree.ElementTree as ET
    out = {}
    caps = _field_captions(xml)
    if "sets" in keys:
        sets = {}
        for m in re.finditer(r"<group ([^>]*?)(?:/>|>(.*?)</group>)", xml, re.S):    # R108 N2: a self-closing one
            a = _attrs(m.group(1))
            if a.get("user:ui-builder") != "filter-group" or not a.get("caption"):
                continue
            fns = [_attrs(f) for f in re.findall(r"<groupfilter ([^>]*?)/?>", m.group(2) or "")]
            level = next((f["level"] for f in fns if f.get("level")), "")
            kind = ("top" if any(f.get("function") in ("end", "order") for f in fns) else    # R108 S1: Top first (its
                    "condition" if any(f.get("function") == "filter" or f.get("expression") for f in fns) else
                    "members")                                                          # order filter has an expression)
            sets.setdefault(html.unescape(a["caption"]), {"field": caps.get(level.strip("[]"), level.strip("[]")),
                                                          "kind": kind})
        out["sets"] = dict(sorted(sets.items()))
    if "aliases" in keys:
        al = {}
        for _, inner in _deps(body):
            for m in re.finditer(r"<column ([^>]*?)(?:/>|>(.*?)</column>)", inner, re.S):   # R108 M1: a self-closing
                pairs = re.findall(r"<alias key='([^']*)' value='([^']*)'", m.group(2) or "")  # column ends at its />
                if pairs:
                    a = _attrs(m.group(1))
                    al[html.unescape(a.get("caption", a.get("name", "").strip("[]")))] = {
                        html.unescape(k): html.unescape(v) for k, v in sorted(pairs)}
        out["aliases"] = dict(sorted(al.items()))
    if "tooltip" in keys:
        tips = []
        for m in re.finditer(r"<customized-tooltip ?([^>]*?)>(.*?)</customized-tooltip>", body, re.S):
            runs = [html.unescape(r) for r in re.findall(r"<run\b[^>]*>(.*?)</run>", m.group(2), re.S)]
            runs = [re.sub(r"^<!\[CDATA\[(.*)\]\]>$", r"\1", r, flags=re.S) for r in runs]
            text = "".join(runs)
            tag = re.compile(r'<Sheet ((?:"[^"]*"|[^>"])*?)/?>')        # filter="<All Fields>" holds a > of its own
            sheets = []
            for t in tag.findall(text):
                ta = dict(re.findall(r'([a-z]+)="([^"]*)"', t))
                sheets.append({k: ta.get(k) for k in ("name", "maxwidth", "maxheight", "filter")})
            plain = tag.sub("", text).replace("Æ", " ")
            plain = re.sub(r"<\[[^\]<>]*\]\.\[([^\]<>]*)\]>", lambda f: "<" + ":".join(   # a field as <sum:Flights:qk>,
                caps.get(x, x) for x in f.group(1).split(":")) + ">", plain)        # a calc by its caption
            tips.append({"custom": True, "show_buttons": _attrs(m.group(1)).get("show-buttons", "true"),
                         "text": re.sub(r"\s+", " ", plain).strip(), "sheets": sheets})
        # R108 S2: every pane's tooltip (a sheet with several Marks cards has one each); one reads as before
        out["tooltip"] = ({"custom": False} if not tips else tips[0] if len(tips) == 1 else
                          {"custom": True, "panes": tips})
    if "hidden_sheets" in keys:
        out["hidden_sheets"] = _hidden_sheets(xml)
    return out


def _deps(body):
    """[(data source name, its <datasource-dependencies> text)] of a sheet's view."""
    import html
    return [(html.unescape(d), inner) for d, inner in re.findall(
        r"<datasource-dependencies datasource='([^']*)'>(.*?)</datasource-dependencies>", body, re.S)]


_FORMULA_TOKEN = re.compile(r"(\[(?:[^\]]|\]\])*\])"                 # a field or parameter reference
                            r"|(\"(?:[^\"]|\"\")*\"|'(?:[^']|'')*')"     # a string literal (doubled quotes inside)
                            r"|(//[^\n]*|/\*.*?\*/)", re.S)                  # a comment


def _formula(raw, ref):
    """A calc's formula as compared: entities read, its fields and parameters by caption (ref), no whitespace, one
    case (a take types the manual's formula; the Solution's author may have spaced or cased it otherwise). String
    literals are kept as they are (`"Sales"` isn't `"sales"`) and comments dropped (Fable g12, S4)."""
    import html
    text, out, at = ref(html.unescape(raw)), [], 0
    for m in _FORMULA_TOKEN.finditer(text):
        out.append(re.sub(r"\s+", "", text[at:m.start()]).lower())
        if m.group(1):
            out.append(re.sub(r"\s+", "", m.group(1)).lower())
        elif m.group(2):
            out.append(m.group(2))
        at = m.end()
    out.append(re.sub(r"\s+", "", text[at:]).lower())
    return "".join(out)


def _connection(ds_xml):
    """A data source's live connection as "class: file" (the named connection's, else its own; the file's name only,
    so the course's path and the take's D: copy compare equal), or its class alone."""
    import html
    nc = re.search(r"<named-connection [^>]*>\s*<connection ([^>]*?)/?>", ds_xml)
    c = nc or re.search(r"<connection ([^>]*?)/?>", ds_xml)
    if not c:
        return None
    a = _attrs(c.group(1))
    f = a.get("filename") or a.get("dbname") or ""
    f = re.split(r"[\\/]", html.unescape(f))[-1]
    return f"{a.get('class')}: {f}" if f else a.get("class")


def _j2_state(xml, body, keys, win, ref):
    """G2 (Journey 2, modules 01 and 02), each key only when `keys` names it. `ref` turns a field reference into its
    compared form (no data source prefix; a calc as calc(<caption>), a parameter as param(<caption>)).
      parameters: the parameters the sheet uses (its view's Parameters dependencies) or shows as a card, by caption:
        datatype, domain (range, list, any), current value, range {min, max, step}, list [[value, alias], ...];
      cards: the window's shown filter and parameter cards, "<type>: <field> (<mode>)" (slider, radiolist, list, ...;
        legends left out: Tableau shows them by itself);
      calcs: each calculated field the sheet uses, by caption: formula (_formula), datatype, role, type (Convert to
        Dimension changes the role);
      table_calcs: each pill's table calculations in order (a nested Running Total then Percent of Total is two):
        type, ordering-type, ordering-field, level-address, diff-options, aggregation, address, and any other part;
      reference_lines: each line: axis, value (a parameter's, or a constant), aggregation (formula), label type,
        label, scope, and its alignment formats (vertical-align, horizontal-align);
      axes: {"dual": fields folded into a dual axis, "synchronized": those synchronized, "hidden": axes whose header
        is off};
      marks: each pane's mark type ("all" for the Marks card's All tab, else the pane's measure);
      number_formats: each field the sheet uses with a default number format, {caption: format};
      datasources: the sheet's own data sources, "<caption> [<class>: <file>]" (BRIEF 20:00: the whole workbook's
        captions fail 02-A and 02-B), in place of the workbook-wide list."""
    import html
    out = {}
    params = param_columns(xml)
    deps = _deps(body)
    if "parameters" in keys:
        used = {n for d, inner in deps if d == "Parameters" for n in re.findall(r"<column [^>]*?name='([^']*)'", inner)}
        used |= set(re.findall(r"<card [^>]*?param='\[Parameters\]\.([^']*)'[^>]*?type='parameter'", win))
        ps = {}
        for n in sorted(used):
            if n not in params:
                ps[n] = {"missing": True}
                continue
            cap, el = params[n]
            a = _attrs(re.match(r"\s*<column ([^>]*?)/?>", el).group(1))
            rng = re.search(r"<range ([^>]*?)/>", el)
            r = _attrs(rng.group(1)) if rng else None
            members = [[html.unescape(m.get("value", "")), html.unescape(m["alias"]) if "alias" in m else None]
                       for m in (_attrs(x) for x in re.findall(r"<member ([^>]*?)/>", el))]
            ps[cap] = {"datatype": a.get("datatype"), "domain": a.get("param-domain-type"),
                       "value": html.unescape(a.get("value", "")),
                       "range": {"min": r.get("min"), "max": r.get("max"), "step": r.get("granularity")} if r else None,
                       "list": members or None}
        out["parameters"] = dict(sorted(ps.items()))
    if "cards" in keys:
        cards = []
        for c in re.findall(r"<card ([^>]*?)/>", win):
            a = _attrs(c)
            if a.get("type") in ("filter", "parameter") and a.get("param"):
                cards.append(f"{a['type']}: {ref(a['param'])}" + (f" ({a['mode']})" if a.get("mode") else ""))
        out["cards"] = sorted(cards)
    if "calcs" in keys:
        calcs = {}
        for d, inner in deps:
            if d == "Parameters":
                continue
            for m in re.finditer(r"<column ([^>]*?)>\s*<calculation class='tableau' formula='([^']*)'", inner):
                a = _attrs(m.group(1))
                calcs[html.unescape(a.get("caption", a.get("name", "")))] = {
                    "formula": _formula(m.group(2), ref), "datatype": a.get("datatype"), "role": a.get("role"),
                    "type": a.get("type")}
        out["calcs"] = dict(sorted(calcs.items()))
    if "table_calcs" in keys:
        tcs = {}
        for d, inner in deps:
            for m in re.finditer(r"<column-instance ([^>]*?[^/])>(.*?)</column-instance>", inner, re.S):
                calcs_ = []
                for t in re.finditer(r"<table-calc ([^>]*?)(?:/>|>(.*?)</table-calc>)", m.group(2), re.S):
                    ta = _attrs(t.group(1).rstrip("/ "))
                    one = {k: (ref(html.unescape(v)) if k in ("ordering-field", "level-address") else v)
                           for k, v in sorted(ta.items())}
                    part = t.group(2) or ""
                    addr = [ref(html.unescape(v)) for v in re.findall(r"<value>(.*?)</value>", part)]   # g12 N1
                    if addr:
                        one["address"] = addr
                    rest = [f"{tag} " + " ".join(f"{k}={ref(html.unescape(v))}" for k, v in sorted(_attrs(at).items()))
                            for tag, at in re.findall(r"<([a-z-]+) ([^>]*?)/?>", part) if tag not in ("address",)]
                    if rest:
                        one["parts"] = sorted(rest)
                    calcs_.append(one)
                if calcs_:
                    tcs[ref(_attrs(m.group(1)).get("name", ""))] = calcs_
        out["table_calcs"] = dict(sorted(tcs.items()))
    if "reference_lines" in keys:
        fmts = {}
        for rule in re.findall(r"<style-rule element='refline'>(.*?)</style-rule>", body, re.S):
            for f in re.findall(r"<format ([^>]*?)/>", rule):
                a = _attrs(f)
                if a.get("attr") in ("vertical-align", "horizontal-align"):
                    fmts.setdefault(a.get("id"), {})[a["attr"]] = a.get("value")
        lines = []
        for m in re.finditer(r"<reference-line ([^>]*?)/?>", body):
            a = _attrs(m.group(1))
            one = {k: ref(html.unescape(a[k])) if k in ("axis-column", "value-column") else html.unescape(a[k])
                   for k in ("axis-column", "value-column", "value", "formula", "label-type", "label", "scope")
                   if k in a}
            one["align"] = dict(sorted(fmts.get(a.get("id"), {}).items()))
            lines.append(one)
        out["reference_lines"] = sorted(lines, key=lambda d: json.dumps(d, sort_keys=True))
    if "axes" in keys:
        dual, sync, hidden = set(), set(), set()
        for rule in re.findall(r"<style-rule element='axis'>(.*?)</style-rule>", body, re.S):
            for e in re.findall(r"<encoding ([^>]*?)/>", rule):
                a = _attrs(e)
                if a.get("attr") == "space" and a.get("fold") == "true":
                    dual.add(ref(a.get("field", "")))
                if a.get("attr") == "space" and a.get("synchronized") == "true":
                    sync.add(ref(a.get("field", "")))
            for f in re.findall(r"<format ([^>]*?)/>", rule):
                a = _attrs(f)
                if a.get("attr") == "display" and a.get("value") == "false":
                    hidden.add(ref(a.get("field", "")))
        out["axes"] = {"dual": sorted(dual), "synchronized": sorted(sync), "hidden": sorted(hidden)}
    if "marks" in keys:
        marks = {}
        for m in re.finditer(r"<pane\b([^>]*)>(.*?)</pane>", body, re.S):
            a = _attrs(m.group(1))
            mk = re.search(r"<mark class='([^']*)'", m.group(2))
            axis = a.get("y-axis-name") or a.get("x-axis-name")
            key = ref(axis) if axis else ("all" if "id" not in a else f"pane {a['id']}")
            marks[key] = mk.group(1) if mk else None
        out["marks"] = dict(sorted(marks.items()))
    if "number_formats" in keys:
        nf = {}
        for d, inner in deps:
            for m in re.finditer(r"<column ([^>]*?default-format='[^']*'[^>]*?)/?>", inner):
                a = _attrs(m.group(1))
                nf[html.unescape(a.get("caption", a.get("name", "")))] = html.unescape(a["default-format"])
        out["number_formats"] = dict(sorted(nf.items()))
    if "datasources" in keys:
        blocks = ds_blocks(xml)
        view = re.search(r"<view>\s*<datasources>(.*?)</datasources>", body, re.S)
        own = []
        for a in (_attrs(x) for x in re.findall(r"<datasource ([^>]*?)/>", view.group(1) if view else "")):
            n = a.get("name")
            if n == "Parameters":
                continue
            cap = html.unescape(a.get("caption") or (blocks.get(n) or (None,))[0] or n)
            conn = _connection(blocks[n][1]) if n in blocks else None
            own.append(f"{cap} [{conn}]" if conn else cap)
        out["datasources"] = sorted(own)
    return out


def _manual_order(inner):
    """A <manual-sort>'s order (Fable M1): "manual", the members' count and the last ten (the largest, where a sort by
    the measure has no ties; ties among the one-flight airports may order either way). A reversed list, a sort by
    another measure or by name differs."""
    members = [b.replace("&quot;", "") for b in re.findall(r"<bucket>(.*?)</bucket>", inner or "") if b != "%all%"]
    return f"manual {len(members)}: {', '.join(members[-10:])}" if members else "manual"


def kept_filters(filters, domains):
    """Each categorical filter as the members it keeps, out of the field's members in the data (`domains`: {field:
    [members]}, the step list's filter_domains): 06-E's Ctrl+click and Exclude saves an "except" list of four bins, the
    Solution an inclusive list of 63 (25 of them bins this extract hasn't); both keep the same bins. A field without a
    domain stays as saved."""
    out = {}
    for col, f in (filters or {}).items():
        dom = domains.get(col)
        if dom is None or f["kind"] not in ("include", "exclude"):
            out[col] = f
            continue
        dom = {str(d) for d in dom}
        if f["members"] and not dom & set(f["members"]) or f["kind"] == "exclude" and set(f["members"]) - dom:
            raise ValueError(f"filter_domains for {col} doesn't hold the saved members ({f['members'][0]!r}): write "
                             "them as Tableau saves them (a string in quotes, &quot;AA&quot;)")   # Fable S3
        kept = dom & set(f["members"]) if f["kind"] == "include" else dom - set(f["members"])
        out[col] = {"kind": "kept", "members": sorted(kept, key=lambda v: (len(v), v)),
                    **{k: f[k] for k in ("context", "top") if k in f}}       # G2's, only when the filter has them
    return out


def sheet_state(workbook, sheet, extra=()):
    """What the end check compares: the sheet's rows, cols, sorts, mark type and fit; and the keys of EXTRA that
    `extra` names (the step list's desktop.workbook.compare, module 06's Marks card, G1)."""
    bad = [k for k in extra if k not in EXTRA + EXTRA_04 + EXTRA_05 + EXTRA_06]
    if bad:
        raise ValueError(f"compare {bad}: not among {EXTRA + EXTRA_04 + EXTRA_05 + EXTRA_06}")
    workbook = Path(workbook)
    if workbook.suffix == ".twbx":
        with zipfile.ZipFile(workbook) as z:
            xml = z.read(next(n for n in z.namelist() if n.endswith(".twb") and "/" not in n)).decode("utf-8")
    else:
        xml = workbook.read_text(encoding="utf-8")
    ws, win = _block(xml, "worksheet", sheet), _block(xml, "window", sheet)
    if not ws:
        return None
    body = ws.group(0)
    plain = [n for n in ds_blocks(xml) if n and n != "Parameters" and not n.startswith("federated.")]
    plain = re.compile("|".join(r"\[" + re.escape(n) + r"\]\." for n in plain)) if plain else None   # G2 (02-A):
    strip = lambda s: _FED.sub("", (plain.sub("", s) if plain and s else s) or "").strip()   # _FED: "(copy)" too (M-3)
    rows = re.search(r"<rows>(.*?)</rows>", body, re.S)     # [Sample - Superstore]. goes as a federated prefix does
    cols = re.search(r"<cols>(.*?)</cols>", body, re.S)
    sorts = [(strip(a), d, strip(b)) for a, d, b in re.findall(
        r"<shelf-sort-v2 dimension-to-sort='([^']*)' direction='([^']*)'[^>]*?measure-to-sort-by='([^']*)'", body)]
    fit = re.search(r"<zoom type='([^']*)'", win.group(0)) if win else None
    mark = re.search(r"<mark class='([^']*)'", body)
    ds = re.search(r"<datasources>(.*?)</datasources>", xml, re.S)      # the workbook's own (the first block):
    captions = sorted(set(re.findall(r"<datasource caption='([^']*)'", ds.group(1)))) if ds else []   # 01-A's result
    calcs = _calc_names(xml)         # a calculated field by its caption: the take's new field gets its own
    strip = lambda s, _s=strip: _calcs_by_caption(_s(s), calcs)      # Calculation_<id>, never the Solution's (05-B)
    panes = re.search(r"<panes>.*?</panes>", body, re.S)
    defs = {}                                          # each instance's definition, its name left out (g2fix S3)
    for m in re.finditer(r"<column-instance ([^>]*?)(?:/>|>(.*?)</column-instance>)", body, re.S):
        nm = re.search(r"name='([^']*)'", m.group(1))
        if nm:
            defs.setdefault(strip(nm.group(1)), strip(re.sub(r"\s+", " ", m.group(0).replace(nm.group(0), ""))))
    canon = _instance_canon([strip(rows.group(1)) if rows else "", strip(cols.group(1)) if cols else "",
                             strip(panes.group(0)) if panes else "", strip(body)], defs)
    strip = lambda s, _s=strip: canon(_s(s))           # [..:nk:3] as the sheet's own order numbers it (G2, S2 01-B)
    sorts = [(strip(a), d, strip(b)) for a, d, b in sorts]
    pref = _j2_ref(xml, strip) if any(k in extra for k in J2_EXTRA + ("filters", "measure_values") + EXTRA_05) \
        else None
    return {"rows": strip(rows.group(1)) if rows else "", "cols": strip(cols.group(1)) if cols else "",
            "sorts": sorts, "fit": fit.group(1) if fit else "standard", "mark": mark.group(1) if mark else None,
            "datasources": [c for c in captions if c != "Parameters"],
            **_extra_state(xml, body, strip, extra, win.group(0) if win else "", pref)}


_INSTANCE = re.compile(r"\[((?:[A-Za-z0-9_]+:)+[^\[\]]*?:(?:nk|ok|qk))(?::(\d+))?\]")


def _instance_canon(texts, defs=None):
    """A function renumbering column instances' `:N` suffixes by where each first shows in `texts` (the sheet's rows,
    cols, Marks card, then the rest): Tableau numbers a pill's instance by how often that field was dropped, recomputed
    or moved (01-B's mapped take: the calc on Filters is [usr:calc(..):nk:3], the Solution's :nk:1, S2 2026-11-14
    23:45; Fable g12 S5: 02-B's two Percent Difference pills). The first instance of a field is [base], the next
    [base:1] and so on, so two pills of one field stay apart and keep their places on the shelf. With `defs` ({token:
    its <column-instance> without its name}), a field's instances are ordered by their definitions first and by place
    only between equal ones (Fable g2fix S3: two Percent of Total pills on Label and Color would otherwise swap numbers
    when a take drops them in the other order)."""
    seen, order = set(), {}
    for t in texts:
        for m in _INSTANCE.finditer(t or ""):
            if m.group(0) not in seen:
                seen.add(m.group(0))
                order.setdefault(m.group(1), []).append(m.group(0))
    defs = defs or {}
    out = {}
    for base, toks in order.items():
        for n, tok in enumerate(sorted(toks, key=lambda k: defs.get(k, ""))):   # stable: place among equals
            out[tok] = f"[{base}]" if n == 0 else f"[{base}:{n}]"
    return lambda s: _INSTANCE.sub(lambda m: out.get(m.group(0), m.group(0)), s) if s else s


def _j2_ref(xml, strip):
    """G2's field references: `strip` (no federated prefix, a calc by caption), and also no prefix of a data source
    named without "federated." (02-A's Sample - Superstore: a take's own connection is named otherwise), and a
    parameter as param(<caption>) (01-B's carried Select Top N may be another [Parameter N] in the take)."""
    import html
    names = [n for n in ds_blocks(xml) if n and n != "Parameters" and not n.startswith("federated.")]
    plain = re.compile("|".join(r"\[" + re.escape(n) + r"\]\." for n in names)) if names else None
    params = {n.strip("[]"): html.unescape(c) for n, (c, _) in param_columns(xml).items()}

    def ref(s):           # parameters first: _calc_names counts a parameter as a calc (its <calculation>)
        s = re.sub(r"\[Parameters\]\.\[([^\]]+)\]", lambda m: f"param({params.get(m.group(1), m.group(1))})", s or "")
        s = strip(s)
        return plain.sub("", s) if plain else s
    return ref


# -- G04 (Journey 2, module 04): the data model and the blend -------------------------------------------------------
def _ds_element(block):
    """A <datasource> element's text (ds_blocks) parsed alone: the workbook's user: prefix bound for it."""
    import xml.etree.ElementTree as ET
    return ET.fromstring(f"<r xmlns:user='http://www.tableausoftware.com/xml/user'>{block}</r>".encode("utf-8"))[0]


def _tag(el):
    """An element's tag without Tableau's format-change prefix (<_.fcp.<Change>.true...relation> is a relation)."""
    return el.tag.split("...")[-1]


def _kids(el, tag):
    """`el`'s children named `tag`; of a format-change pair (_.fcp.<Change>.true... and .false...) only the true one,
    the form the version that saved it reads."""
    return [k for k in el if _tag(k) == tag and ".false..." not in k.tag]


def _op_tree(e):
    """An <expression> as its op (a leaf: a field, a file name) or [op, child, ...]."""
    kids = _kids(e, "expression")
    return e.get("op") if not kids else [e.get("op"), *(_op_tree(k) for k in kids)]


def _clauses(e, name=lambda f: f):
    """A join clause's or a relationship's <expression> as its sorted comparisons, [op, field, field]: the ANDs
    flattened; an equality's two sides sorted (which table was picked first in the dialog doesn't matter); each field
    through `name`. An expression in another shape (a join calculation) stays as its own tree."""
    if e is None:
        return []
    if e.get("op") == "AND":
        return sorted((c for k in _kids(e, "expression") for c in _clauses(k, name)), key=json.dumps)
    t = _op_tree(e)
    if isinstance(t, list) and len(t) == 3 and all(isinstance(v, str) for v in t[1:]):
        sides = [name(v) for v in t[1:]]
        return [[t[0], *(sorted(sides) if t[0] == "=" else sides)]]
    return [t]


def _relation(r, conns):
    """A <relation> as compared (M-5): its type, and what makes it the table it is.
      table: its table ("[2021_Feb_Flights#csv]", "[DFW$]"), its connection as "class: file" (the file's name only: the
        course's folder, D: and Tableau's own temp copy all occur), its columns' names;
      batch-union (a wildcard union): all, include-siblings, is-recursive, the workbook and sheet patterns
        (database-filter, table-filter), its connection, its columns' names (Path and Sheet among them);
      union (the tables dragged in by hand): its tables, in order;
      join: its type (inner, left, right, full), its clauses (_clauses), its two sides (a left or right join's in
        order, an inner or full join's sorted);
      collection (the logical tables of a data source with more than one): its tables, sorted."""
    t = r.get("type")
    cols = sorted(c.get("name") for cs in _kids(r, "columns") for c in _kids(cs, "column") if c.get("name"))
    conn = conns.get(r.get("connection"), r.get("connection"))
    kids = [_relation(k, conns) for k in _kids(r, "relation")]
    if t == "table":
        return {"type": t, "table": r.get("table") or r.get("name"), "connection": conn, "columns": cols}
    if t == "batch-union":
        pat = lambda tag: [_op_tree(e) for f in _kids(r, tag) for e in _kids(f, "expression")]
        return {"type": t, "all": r.get("all"), "include-siblings": r.get("include-siblings"),
                "is-recursive": r.get("is-recursive"), "workbooks": pat("database-filter"),
                "sheets": pat("table-filter"), "connection": conn, "columns": cols}
    if t == "join":
        clause = next(iter(_kids(r, "clause")), None)
        if r.get("join") not in ("left", "right"):      # inner, full: which table was dragged in first isn't the model
            kids = sorted(kids, key=lambda k: json.dumps(k, sort_keys=True))
        return {"type": t, "join": r.get("join"),
                "on": _clauses(next(iter(_kids(clause, "expression")), None) if clause is not None else None),
                "tables": kids}
    if t == "collection":
        return {"type": t, "tables": sorted(kids, key=lambda k: json.dumps(k, sort_keys=True))}
    return {"type": t, **({"all": r.get("all")} if r.get("all") else {}), "tables": kids, "columns": cols}


def datamodel_state(block):
    """M-5 (04-B, C, D): a data source's model as the end check compares it, from its <datasource> element's text.
    {"tables": {logical table's caption: its relation (_relation)}, "relationships": [{"between": the two tables'
    captions sorted, "on": the related field pairs (_clauses), each field as "[<table>].[<column>]" (the data source's
    own <cols> map: the same field may be named "IATA (2021_Feb_Flights.csv)" or otherwise by the order the tables were
    added)}]}. The logical tables come from the object graph (Tableau 2020.2 and later); a data source saved without
    one has the single table "" holding its connection's relation. Extract copies (properties context='extract') are
    not read: a take is live, the Solution an extract of the same model. Connection ids, object ids, directories and
    the "(copy)" in a duplicated source's names are never compared."""
    import html
    ds = _ds_element(block)
    fed = next(iter(_kids(ds, "connection")), None)
    conns = {}
    for ncs in (_kids(fed, "named-connections") if fed is not None else []):
        for nc in _kids(ncs, "named-connection"):
            c = next(iter(_kids(nc, "connection")), None)
            if c is None:
                continue
            f = c.get("filename") or c.get("dbname") or ""
            f = re.split(r"[\\/]", html.unescape(f))[-1]
            conns[nc.get("name")] = f"{c.get('class')}: {f}" if f else c.get("class")
    colmap = {}
    for cs in (_kids(fed, "cols") if fed is not None else []):
        for m in _kids(cs, "map"):
            colmap.setdefault(m.get("key"), m.get("value"))
    og = next(iter(_kids(ds, "object-graph")), None)
    tables, ids, rels = {}, {}, []
    if og is not None:
        for objs in _kids(og, "objects"):
            for o in _kids(objs, "object"):
                ids[o.get("id")] = o.get("caption") or ""
                live = next((p for p in _kids(o, "properties") if not p.get("context")), None)
                r = next(iter(_kids(live, "relation")), None) if live is not None else None
                tables[o.get("caption") or ""] = _relation(r, conns) if r is not None else None
        for rs in _kids(og, "relationships"):
            for rel in _kids(rs, "relationship"):
                ends = [ids.get(e.get("object-id"), e.get("object-id")) or ""
                        for tag in ("first-end-point", "second-end-point") for e in _kids(rel, tag)]
                rels.append({"between": sorted(ends),
                             "on": _clauses(next(iter(_kids(rel, "expression")), None), lambda f: colmap.get(f, f))})
    else:
        r = next(iter(_kids(fed, "relation")), None) if fed is not None else None
        tables[""] = _relation(r, conns) if r is not None else None
    return {"tables": dict(sorted(tables.items())),
            "relationships": sorted(rels, key=lambda d: json.dumps(d, sort_keys=True))}


def _model_state(xml, body, keys, strip=None):
    """G04 (Journey 2, module 04), each key only when `keys` names it:
      datamodel (M-5): {caption: datamodel_state} of each data source the sheet uses (its view's <datasources>): a
        union made by hand, a relationship short of a field pair, a left join or a join short of a clause differs;
      blend (M-6, 04-E): how the sheet's data sources are blended. primary: the source that owns the sheet's Measure
        Names or Measure Values (Tableau's own fields belong to the primary), else the source most of the Rows and
        Columns shelves' fields belong to (the first the view lists, when the shelves name none); secondary: the
        others; fields: each source's field instances the view uses (so SUM(TMIN) from the secondary isn't SUM(TMIN)
        from the primary); links: the workbook's custom blend relationships (Data > Edit Blend Relationships >
        Custom) between the sheet's sources, {"<primary> -> <secondary>": [[primary field, secondary field], ...]};
        on / off: the links switched on or off by hand on this sheet (the Data pane's chain icons:
        join-lod-include-overrides and join-lod-exclude-overrides), "<source>: <field>". Every field name goes
        through `strip` (sheet_state's: an instance Tableau renumbered, [md:Flight Date:ok:1], reads as the
        Solution's; R108's review, F1)."""
    import html
    out = {}
    strip = strip or (lambda s: s)
    blocks = {html.unescape(k): v for k, v in ds_blocks(xml).items()}
    view = re.search(r"<view>\s*<datasources>(.*?)</datasources>", body, re.S)
    own = [html.unescape(a.get("name", "")) for a in (_attrs(x) for x in re.findall(
        r"<datasource ([^>]*?)/>", view.group(1) if view else "")) if a.get("name") != "Parameters"]

    def cap(n):
        return html.unescape((blocks.get(n) or (None,))[0] or n or "")
    if "datamodel" in keys:
        out["datamodel"] = {cap(n): (datamodel_state(blocks[n][1]) if n in blocks else None)
                            for n in sorted(own, key=cap)}
    if "blend" in keys:
        pre = re.compile(r"\[(" + "|".join(re.escape(n) for n in own) + r")\]\.") if own else None

        def split(s):                    # ("<source's caption>", the rest) of "[<source>].<rest>"
            m = pre.match(s) if pre else None
            return (cap(m.group(1)), s[m.end():]) if m else (None, s)
        shelves = html.unescape(" ".join(m.group(1) for m in re.finditer(r"<(?:rows|cols)>(.*?)</(?:rows|cols)>",
                                                                          body, re.S)))
        seen = pre.findall(shelves) if pre else []
        text = html.unescape(body)
        owners = [n for n in own if f"[{n}].[:Measure Names]" in text or f"[{n}].[Multiple Values]" in text]
        primary = owners[0] if len(owners) == 1 else (max(own, key=seen.count) if seen else (own[0] if own else None))
        fields = {cap(n): sorted({strip(html.unescape(i)) for i in
                                  re.findall(r"<column-instance [^>]*?name='([^']*)'", inner)})
                  for n, inner in _deps(body) if n in own}
        links = {}
        top = re.search(r"<datasource-relationships>(.*?)</datasource-relationships>", xml, re.S)
        for a, inner in re.findall(r"<datasource-relationship ([^>]*?)>(.*?)</datasource-relationship>",
                                   top.group(1) if top else "", re.S):
            a = _attrs(a)
            s_, t_ = html.unescape(a.get("source", "")), html.unescape(a.get("target", ""))
            if s_ in own and t_ in own:
                links[f"{cap(s_)} -> {cap(t_)}"] = sorted(
                    [strip(split(html.unescape(k))[1]), strip(split(html.unescape(v))[1])]
                    for k, v in re.findall(r"<map key='([^']*)' value='([^']*)'", inner))

        def overrides(tag):
            m = re.search(rf"<{tag}>(.*?)</{tag}>", body, re.S)
            parts = (split(html.unescape(c)) for c in re.findall(r"<column>(.*?)</column>", m.group(1) if m else ""))
            return sorted(f"{src}: {strip(rest)}" for src, rest in parts)
        out["blend"] = {"primary": cap(primary) if primary else None,
                        "secondary": sorted(cap(n) for n in own if n != primary),
                        "fields": dict(sorted(fields.items())), "links": dict(sorted(links.items())),
                        "on": overrides("join-lod-include-overrides"), "off": overrides("join-lod-exclude-overrides")}
    return out


# -- G05 (Journey 2, module 05): the hex map and the background image -----------------------------------------------
LINE_ATTRS = ("line-visibility", "stroke-size", "stroke-color", "line-pattern", "line-pattern-only")
LINE_ELEMENTS = ("zeroline", "gridline", "axis", "dropline", "refline")
_FCP = r"(?:_\.fcp\.\w+\.(?:true|false)\.\.\.)?"         # a format change's prefix (Fable R108 S5)
FORMAT_RE = re.compile(r"<" + _FCP + r"format ([^>]*?)/>")


def _rules(text, element=None):
    """(element, inner) of each <style-rule> in `text` (one element's when named), a format change's prefix read."""
    el = re.escape(element) if element else "[^']*"
    return re.findall(r"<" + _FCP + r"style-rule element='(" + el + r")'>(.*?)</" + _FCP + r"style-rule>", text or "",
                      re.S)


def _num(v):
    """A saved number as compared: '1', '1.0' and '1.00' read alike, as do '2048' and '2048.0' (Fable R108 S1); text
    that isn't a number is kept as it is."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return v
    if f != f or f in (float("inf"), float("-inf")):
        return v
    return str(int(f)) if f.is_integer() else repr(f)


def _washout(pct):
    """A background image's washout (desaturate-pct, 0 to 1) as compared: "40-60%" for any value from 40 to 60 per
    cent (05-B: the manual says "approx. 50%", the Solution saved 45%), else the whole per cent ("0%" when off)."""
    try:
        p = round(float(pct) * 100)
    except (TypeError, ValueError):
        return pct
    return "40-60%" if 40 <= p <= 60 else f"{p}%"


def _map_state(xml, body, keys, ref):
    """G05 (Journey 2, module 05), each key only when `keys` names it. `ref` reads a field reference as G2's keys do
    (no data source prefix, a calc by its caption).
      connections: {data source caption: ["<class>: <file>", with " (Data Interpreter)" when its cleaning is on]}
        of the sheet's own data sources' connections (05-B: Use Data Interpreter on the CSV saves cleaning='yes');
        the file's name only, never its folder; extract copies aren't connections.
      background_images (G-BG): {data source caption: [{file, x, y, left, right, bottom, top, washout}]} of each of
        the sheet's data sources' background images (Map > Background Images): the image file's name only (the
        Solution's packaged Image/Plane_Large.png and a take's D: path compare equal), the X and Y fields through
        `ref`, the bounds as saved, the washout as _washout reads it (on, 40 to 60 per cent, is one value).
      map (G-MAP): the sheet's <style-rule element='map'> formats, {attr: value} (05-A: Washout 100% saves '1').
      formats (G-FMT): each number format set on the sheet (Format > Pane > Default > Numbers, the sheet's or a
        pane's cell style), {field: format string as saved} (05-A: '*#,##0,.00;-#,##0,.00' on SUM(Flights)).
      sheet_title (G-TITLE): the worksheet's title text, its runs joined and whitespace normalised; None when the
        sheet keeps Tableau's default title (no <title>). Fonts and colours aren't compared.
      lines (G-AXIS): the sheet's line formats (Format > Lines: zero lines, grid lines, axis rulers and ticks),
        {element, or "element scope" when scoped: {attr: value}} for the attrs in LINE_ATTRS.
      mark_format: the panes' mark border and label alignment (05-B's steps 12 and 13), {"border": has-stroke
        ("true" or None), "text-align": ..., "vertical-align": ...}; the border's colour isn't compared (the manual's
        "a dark grey", the Solution's black)."""
    import html
    out = {}
    blocks = {html.unescape(k): v for k, v in ds_blocks(xml).items()}
    view = re.search(r"<view>\s*<datasources>(.*?)</datasources>", body, re.S)
    own = [html.unescape(a.get("name", "")) for a in (_attrs(x) for x in re.findall(
        r"<datasource ([^>]*?)/>", view.group(1) if view else "")) if a.get("name") != "Parameters"]

    def cap(n):
        return html.unescape((blocks.get(n) or (None,))[0] or n or "")

    def fname(f):
        return re.split(r"[\\/]", html.unescape(f or ""))[-1]
    if "connections" in keys:
        conns = {}
        for n in own:
            if n not in blocks:
                continue
            ds = _ds_element(blocks[n][1])
            top = next(iter(_kids(ds, "connection")), None)          # the live connection (an <extract>'s isn't)
            live = [c for ncs in (_kids(top, "named-connections") if top is not None else [])
                    for nc in _kids(ncs, "named-connection") for c in _kids(nc, "connection")]
            if top is not None and top.get("class") != "federated":
                live.append(top)                                     # a data source saved without federation
            found = []
            for c in live:
                f = fname(c.get("filename") or c.get("dbname"))
                base = f"{c.get('class')}: {f}" if f else c.get("class")
                found.append(base + (" (Data Interpreter)" if c.get("cleaning") == "yes" else ""))
            conns[cap(n)] = sorted(set(found))
        out["connections"] = dict(sorted(conns.items()))
    if "background_images" in keys:
        imgs = {}
        for n in own:
            if n not in blocks:
                continue
            one = []
            for mi in re.finditer(r"<mapped-image ([^>]*?)(?:/>|>(.*?)</mapped-image>)", blocks[n][1], re.S):
                a, inner = _attrs(mi.group(1)), mi.group(2) or ""
                mp = re.search(r"<mapping ([^>]*?)/?>", inner)
                mp = _attrs(mp.group(1)) if mp else {}
                op = re.search(r"<image-options ([^>]*?)/?>", inner)
                op = _attrs(op.group(1)) if op else {}
                expr = html.unescape(a.get("expression", ""))
                one.append({"file": fname(expr.split(":", 1)[-1] if expr.startswith("file:") else expr),
                            "x": ref(html.unescape(mp.get("x", ""))), "y": ref(html.unescape(mp.get("y", ""))),
                            **{k: _num(mp.get(k)) for k in ("left", "right", "bottom", "top")},
                            "washout": _washout(op.get("desaturate-pct", 0)) if op.get("desaturate-image") == "true"
                            else "0%"})
            imgs[cap(n)] = sorted(one, key=lambda d: json.dumps(d, sort_keys=True))
        out["background_images"] = dict(sorted(imgs.items()))
    if "map" in keys:
        mp = {}
        for _, rule in _rules(body, "map"):
            for f in FORMAT_RE.findall(rule):
                a = _attrs(f)
                k = f"{a.get('attr')} {a['id']}" if a.get("id") else a.get("attr")     # a layer's own (Fable S4)
                mp[k] = _num(html.unescape(a.get("value", "")))
        out["map"] = dict(sorted(mp.items()))
    if "formats" in keys:
        fm = {}
        for _, rule in _rules(body, "cell"):
            for f in FORMAT_RE.findall(rule):
                a = _attrs(f)
                if a.get("attr") == "text-format":
                    fm[ref(html.unescape(a.get("field", "")))] = html.unescape(a.get("value", ""))
        out["formats"] = dict(sorted(fm.items()))
    if "sheet_title" in keys:
        lo = re.search(r"<layout-options>\s*<title>(.*?)</title>", body, re.S)
        runs = re.findall(r"<run\b[^>]*>(.*?)</run>", lo.group(1), re.S) if lo else None
        # Tableau ends a title's paragraph with a run of its own, "Æ" and a line break (Fable R108 S2): a space here
        text = "".join(_run_text(r) for r in runs).replace("Æ\n", "\n") if lo else ""
        out["sheet_title"] = re.sub(r"\s+", " ", text).strip() if lo else None
    if "lines" in keys:
        ln = {}
        style = re.search(r"</view>\s*<style>(.*?)</style>\s*<panes>", body, re.S)
        for el, rule in _rules(style.group(1) if style else ""):
            if el not in LINE_ELEMENTS:
                continue
            for f in FORMAT_RE.findall(rule):
                a = _attrs(f)
                if a.get("attr") in LINE_ATTRS:
                    k = f"{el} {a['scope']}" if a.get("scope") else el
                    ln.setdefault(k, {})[a["attr"]] = _num(a.get("value"))
        # a line that isn't drawn: its size, colour and pattern don't matter (Fable R108 S3)
        out["lines"] = {k: ({"line-visibility": "off"} if v.get("line-visibility") == "off" else dict(sorted(v.items())))
                        for k, v in sorted(ln.items())}
    if "mark_format" in keys:
        panes = re.search(r"<panes>(.*?)</panes>", body, re.S)
        mf = {"border": None, "text-align": None, "vertical-align": None}
        for el, rule in _rules(panes.group(1) if panes else ""):
            for f in FORMAT_RE.findall(rule):
                a = _attrs(f)
                if el == "mark" and a.get("attr") == "has-stroke":
                    mf["border"] = a.get("value")
                if el == "cell" and a.get("attr") in ("text-align", "vertical-align"):
                    mf[a["attr"]] = a.get("value")
        out["mark_format"] = mf
    return out


# -- the app -----------------------------------------------------------------------------------------------------
def _tableau_windows():
    out = []

    def cb(h, _):
        if win32gui.IsWindowVisible(h) and win32gui.GetClassName(h).startswith("Qt") and win32gui.GetWindowText(h):
            pid = win32process.GetWindowThreadProcessId(h)[1]
            try:
                hp = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
                exe = win32process.GetModuleFileNameEx(hp, None)
                win32api.CloseHandle(hp)
            except Exception:
                return True
            if exe.lower().endswith("tableau.exe"):
                out.append((h, pid, win32gui.GetWindowText(h)))
        return True
    win32gui.EnumWindows(cb, None)
    return out


def launch(workbook, scale=SCALE, timeout_s=LAUNCH_S, ready=None):
    """A Tableau process of the take's own on `workbook`, at Qt scale `scale`. Returns (pid, hwnd) once its window
    shows the workbook (and `ready`, a uia locator, is visible)."""
    workbook = Path(workbook)
    if EXE is None:
        raise RuntimeError(f"no Tableau Desktop under {TABLEAU_ROOT} (a 'Tableau 20xx.y' folder with bin\\tableau.exe)")
    before = {pid for _, pid, _ in _tableau_windows()}
    env = {**os.environ, "QT_SCALE_FACTOR": str(scale)}
    proc = subprocess.Popen([str(EXE), str(workbook)], env=env, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    found = None
    try:
        end = time.time() + timeout_s
        while time.time() < end:                       # only the process it started, or one that process started:
            if proc.poll() is not None and not any(p == proc.pid or _parent(p) == proc.pid
                                                   for _, p, _ in _tableau_windows()):
                raise RuntimeError(f"Tableau exited at once (code {proc.returncode}) on {workbook.name}: a licence "
                                   "or update prompt, or a workbook it can't open (Fable r3, 3)")
            mine = [(h, pid) for h, pid, t in _tableau_windows()   # never David's own Tableau on the same workbook
                    if pid not in before and workbook.stem in t and (pid == proc.pid or _parent(pid) == proc.pid)]
            if mine:
                found = pid = mine[0][1]
                own(pid)
                if not ready or uia.wait(pid, ready, timeout_s=max(1.0, end - time.time())):
                    return pid, main_window(pid, workbook.stem)
            time.sleep(1.0)
        raise TimeoutError(f"Tableau didn't open {workbook.name} within {timeout_s} s"
                           + (f" (its ready control {ready} never showed)" if found and ready else ""))
    except BaseException:                              # S2 2026-11-15 01:17: a launch that fails (02-D's ready
        _close_started(proc, found)                    # locator never showed) closes what it started: the caller
        raise                                          # never got a pid to close


def _close_started(proc, found):
    """The Tableau a failed launch started, and only it: the window's process launch() registered (close checks it),
    and the process Popen started if it still runs (its tree)."""
    if found is not None and close(found):
        print(f"  launch failed: closed the Tableau it started (pid {found})")
    if proc.poll() is None:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
        print(f"  launch failed: ended the process it started (pid {proc.pid})")


def main_window(pid, stem=""):
    """The process's main window now: a loading window shows the workbook's name first and is then replaced (its
    handle goes invalid), so this is read again after the workbook is ready. The largest titled window."""
    wins = [h for h, p, t in _tableau_windows() if p == pid and stem in t]
    if not wins:
        raise RuntimeError(f"Tableau process {pid} shows no window titled with {stem!r}")
    area = lambda h: (lambda r: (r[2] - r[0]) * (r[3] - r[1]))(win32gui.GetWindowRect(h))
    return max(wins, key=area)


def place(hwnd):
    """Maximized on the capture monitor (normal rect there first, then maximize: setting a maximized window's
    placement only moves its restore rect)."""
    rect = (CAPTURE_MONITOR_X + 60, 60, CAPTURE_MONITOR_X + 60 + 1600, 60 + 900)
    pl = win32gui.GetWindowPlacement(hwnd)
    win32gui.SetWindowPlacement(hwnd, (pl[0], win32con.SW_SHOWNORMAL, pl[2], pl[3], rect))
    win32gui.ShowWindow(hwnd, win32con.SW_SHOWMAXIMIZED)
    time.sleep(1.0)
    l, t, r, b = win32gui.GetWindowRect(hwnd)
    if not (l <= CAPTURE_MONITOR_X + 8 and r >= CAPTURE_MONITOR_X + FRAME[0] - 8 and t <= 8 and b >= FRAME[1] - 8):
        raise RuntimeError(f"Tableau's window is at {(l, t, r, b)}, not maximized on the capture monitor")


def front(hwnd, pid):
    """Tableau in front, unless one of its own windows (a popup list, a menu, a dialog) already is."""
    fg = win32gui.GetForegroundWindow()
    if fg and win32process.GetWindowThreadProcessId(fg)[1] == pid:
        return True
    import ctypes
    u32 = ctypes.windll.user32
    me = ctypes.windll.kernel32.GetCurrentThreadId()
    fg_thread = win32process.GetWindowThreadProcessId(fg)[0] if fg else 0
    attached = bool(fg_thread) and u32.AttachThreadInput(me, fg_thread, True)
    try:
        u32.BringWindowToTop(hwnd)
        u32.SetForegroundWindow(hwnd)
    finally:
        if attached:
            u32.AttachThreadInput(me, fg_thread, False)
    time.sleep(0.2)
    fg = win32gui.GetForegroundWindow()
    return bool(fg) and win32process.GetWindowThreadProcessId(fg)[1] == pid


_OWN = {}                        # pid -> (exe, creation time) of each Tableau this process launched


def _parent(pid):
    """The pid that started `pid`, or None."""
    import ctypes
    from ctypes import wintypes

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
    if snap in (None, 0, ctypes.c_void_p(-1).value):  # failed: unknown this time; launch asks again (Fable r3, 1)
        return None
    try:
        e = PE()
        e.dwSize = ctypes.sizeof(PE)
        ok = k32.Process32First(snap, ctypes.byref(e))
        while ok:
            if e.th32ProcessID == pid:
                return e.th32ParentProcessID
            ok = k32.Process32Next(snap, ctypes.byref(e))
        return None
    finally:
        k32.CloseHandle(snap)


def _ident(pid):
    try:
        h = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        try:
            return (win32process.GetModuleFileNameEx(h, None).lower(),
                    int(win32process.GetProcessTimes(h)["CreationTime"].timestamp()))
        finally:
            win32api.CloseHandle(h)
    except Exception:
        return None


def own(pid):
    """Remember a process as the take's own (its exe and creation time), so close() can tell it from a reused pid."""
    _OWN[pid] = _ident(pid)


def close(pid):
    """End the take's own Tableau process, and only it: the pid must still be the process launch() found (same exe,
    same creation time), never David's or a reused pid (Fable r1, finding 2)."""
    want, now = _OWN.get(pid), _ident(pid)
    if want is None or now != want or not now[0].endswith("tableau.exe"):
        print(f"not closing pid {pid}: it isn't the Tableau this take opened ({now})")
        return False
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    _OWN.pop(pid, None)
    return True


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    cmd = sys.argv[1]
    if cmd == "build":
        opts = dict(a[2:].split("=", 1) for a in sys.argv[5:] if a.startswith("--"))
        print(build(sys.argv[2], sys.argv[3], sys.argv[4], opts.get("empty-like"),
                    [d for d in opts.get("drop", "").split(",") if d]))
    elif cmd == "sheet":
        print(sheet_state(sys.argv[2], sys.argv[3], EXTRA if "--all" in sys.argv[4:] else ()))
