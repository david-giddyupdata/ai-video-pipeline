"""Write steps_full.json for Tableau Journey 1, 01-First Build, B. Bar Chart (the first Tableau video, R466).

    python exercises/tj1_01b_bar_chart/make_steps.py

Fix the steps here, never in steps_full.json (this regenerates it). Boxes are recording px (the capture monitor,
Tableau at 125%, R468), measured on take03's frames (runs/tj1b_20261105_full_take03/frames/boxes.json). Drags follow
R372: the field on the move isn't marked as it's named; its drop target and result are marked by the line after the
drop. Clicks get a live mark on the target ({"of": "action"}), drawn by the take's pointer as it approaches.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOL = "<WORKBOOKS_DIR>/Solutions/01-Solution-FirstBuild.twbx"
PFX = "tj1b"

# boxes on the recording (take03's frames, 2026-11-05)
TITLE = [592, 203, 742, 237]            # "B. Bar Chart", the sheet's title
COLS_PILL = [740, 104, 930, 132]        # SUM(Flights) on Columns
ROWS_PILL = [742, 146, 930, 174]        # Reporting Airline on Rows
ONE_BAR = [595, 248, 1839, 270]         # the one bar after Flights lands
BARS_STD = [650, 273, 1845, 720]        # the 18 bars at Standard fit, labels included
BARS_FIT = [650, 273, 1845, 913]        # the 18 bars at Entire View
TOP_BAR = [650, 273, 1845, 305]         # WN, top after the sort
VIEW = [585, 100, 1915, 1010]           # the shelves and the whole view (the closing line)
FIT_BOX = [880, 60, 1010, 88]           # the Fit box ("Standard"), take04's logged click box (p2.01)
AIRLINES = [644, 270, 696, 722]         # R504: the airline names down the view (9E to YX), take04's frame at src 30.96 s
FIELD_FLIGHTS = [18, 591, 260, 617]     # R511: Flights in the Data pane (take04's logged drag start)
FIELD_AIRLINE = [18, 378, 260, 404]     # R511: Reporting Airline in the Data pane


def T(loc, **kw):
    return {"tab": "tableau", "frame": "main", "locator": loc, **kw}


def visible(loc, s=10):
    return {"kind": "visible", "tab": "tableau", "frame": "main", "locator": loc, "timeout_s": s}


def added(word, box, note, release_next=False):
    m = {"added": True, "kind": "rect", "at_word": word, "target": {"box": box}, "note": note}
    if release_next:
        m["release_at_next"] = True
    return m


def step(sid, part, action, expect, text, cue=None, click=None, labels=None, manual=None, **kw):
    nar = {"line_id": f"{PFX}.{sid}", "text": text, "cue_word": cue, "click_word": click, "status": "draft",
           "source": "clone"}
    if labels:
        nar["labels"] = labels
    return {"id": sid, "manual_step": manual, "part": part, "segment": "scripted", "action": action,
            "expect": expect, "narration": nar, **kw}


NONE = {"type": "none"}
NOEXP = {"kind": "none"}
R372_FIELD = "the drag picks it up as it's named (R372: no mark over a field on the move)"

steps = [
    # Part 1: the two fields
    step("p1.01", 1, NONE, NOEXP,
         "Bars are the quickest way to compare a measure across many members of a dimension. "   # R486, R488 (round 3)
         "Here's the Bar Chart sheet, with the flight data already connected.",
         card_until="Here's", card_s=3.0,
         caption_spot="bottom-left",   # round 3: R486's longer first sentence wraps 43 characters wide at bottom
         # centre and reached both bottom corners, where the intro's oval goes on as the box (the placement stopped:
         # no corner clear for its first stay); bottom left, 30 a line, leaves bottom right to the oval
         marks=[added("Bar Chart", TITLE, "R186: the sheet named is its title on screen")],
         not_pointed={"Bars": "the idea, said under the Part 1 chapter card (R272)"},
         notes="The start point: the Solution with this sheet emptied (pipeline.desktop.tableau.build), the state after "
               "the connect exercise. R443: it doesn't name that video."),
    step("p1.02", 1, {"type": "drag", "target": T("uia=type:TreeItem;name:Flights", point={"x": 0.25, "y": 0.5}),
                      "to": T("uia=aid:m_xAxisShelf", point={"x": 0.08, "y": 0.5})},
         visible("pill=uia=aid:m_xAxisShelf"),
         "From the Data pane, I'll drag Flights up to the Columns shelf.", cue="drag", click="up",   # R511: the drag
         labels=["Data", "Flights", "Columns"], manual=1,   # starts a word later, the field marked first
         marks=[dict(added("Flights", FIELD_FLIGHTS, "R511: a standalone drag's field, marked as it's named, gone as the pointer picks it up"), until_word="up")],
         not_pointed={"Columns": "the drop target, marked once the drop has landed (p1.03, R372)"}),
    step("p1.03", 1, NONE, NOEXP,
         "On Columns, Tableau adds up all the flights, and draws the total as one long bar. "
         "A number like Flights is called a measure. A measure is a number that Tableau can add up.",   # R504
         after="p1.02", labels=["Columns"],
         marks=[added("Columns", COLS_PILL, "R282: where the drop landed, the pill SUM(Flights)", release_next=True),
                added("one long bar", ONE_BAR, "R186: the result the line names")]),
    step("p1.04", 1, {"type": "drag",
                      "target": T("uia=type:TreeItem;name:Reporting Airline", point={"x": 0.3, "y": 0.5}),
                      "to": T("uia=aid:m_yAxisShelf", point={"x": 0.08, "y": 0.5})},
         visible("pill=uia=aid:m_yAxisShelf"),
         "Now I'll drag Reporting Airline up to the Rows shelf.", cue="drag", click="up",   # R511
         labels=["Reporting Airline", "Rows"], manual=2,
         marks=[dict(added("Reporting Airline", FIELD_AIRLINE, "R511: a standalone drag's field, marked as it's named"), until_word="up")],
         caption_spot="top-right",   # round 2: bottom-centre covered the airline labels the drop makes
         not_pointed={"Rows": "the drop target, marked once the drop has landed (p1.05, R372)"}),
    step("p1.05", 1, NONE, NOEXP,
         "On Rows, it splits the one bar into a bar for each airline. "
         "A field like Reporting Airline is called a dimension. A dimension is a field that describes the data. "
         "Each airline listed here is a member of the dimension.",   # R504 (was R488's one sentence)
         # (round 3): "Groups" is a Tableau feature; the line defines the two terms p1.01 now uses (W13)
         after="p1.04", labels=["Rows"],
         marks=[added("Rows", ROWS_PILL, "R282: where the drop landed, the pill Reporting Airline", release_next=True),
                added("a bar for each airline", BARS_STD, "R186: the result the line names"),
                added("Reporting Airline", ROWS_PILL, "R186 (round 3's line check): the field the new sentence "
                      "names, its pill on Rows"),
                added("Each airline listed", AIRLINES, "R504: the members, the airline names down the view")]),
    # Part 2: fit and sort
    step("p2.01", 2, {"type": "click", "target": T("uia=cls:ToolbarZoomComboBox")},
         visible("uia=type:ListItem;name:Entire View", 5),
         "Next, let's make the chart easier to read. To stretch it to fill the view, "   # R514 item 14 (W1)
         "I'll open the Fit box in the toolbar, the one that reads Standard.", cue="I'll", click="Fit", manual=3,
         labels=["Standard"],
         card_until="To", card_s=2.6,
         marks=[{"kind": "rect", "at_word": "Fit", "target": {"of": "action"}},
                added("Standard", FIT_BOX, "R186 (round 3's line check, R489's points_at): the live mark on the Fit "
                      "box goes at the click, before \"Standard\" is said; the box still reads it while the list is open")],
         not_pointed={"the chart": "the idea, said under the Part 2 chapter card (R272)"}),
    step("p2.02", 2, {"type": "click", "target": T("uia=type:ListItem;name:Entire View")},
         {"kind": "hidden", "tab": "tableau", "frame": "main", "locator": "uia=type:ListItem;name:Entire View",
          "timeout_s": 5},
         "From its four choices, I'll pick Entire View.", cue="I'll", click="Entire", labels=["Entire View"],
         manual=3, caption_spot="top-right",   # round 2: top-left covered the open list (the blind review's stop); the bars fill the bottom
         marks=[{"kind": "rect", "at_word": "Entire View", "target": {"of": "action"}}]),
    step("p2.03", 2, NONE, NOEXP,
         "Now the eighteen bars fill the whole view.", after="p2.02",
         marks=[added("eighteen bars", BARS_FIT, "R186: the result the line names")]),
    step("p2.04", 2, {"type": "click", "target": T("uia=aid:AffordanceId_Quicksort_Descending")}, NOEXP,
         "Last, to put the longest bar on top, I'll click Sort Descending in the toolbar.", cue="I'll",
         click="Sort", labels=["Sort Descending"],
         manual=4, marks=[{"kind": "rect", "at_word": "Sort Descending", "target": {"of": "action"}}]),
    step("p2.05", 2, NONE, NOEXP,
         "Now the airline with the most flights comes first, and the rest follow in order.", after="p2.04",
         marks=[added("the most flights", TOP_BAR, "R186: the result the line names (WN, top after the sort)")],
         caption_spot="middle-right"),   # round 2: bottom-centre covered the lower bars the line points to
    step("p2.06", 2, NONE, NOEXP,
         "That's a horizontal bar chart, with a measure on Columns and a dimension on Rows.",   # R508 (proposed)
         labels=["Columns", "Rows"],
         whole={"what": "the finished chart with its Columns and Rows shelves", "target": {"box": VIEW},
                "fit": "zoom"},
         caption_spot="middle-right",
         marks=[added("measure on Columns", COLS_PILL, "R186: the shelf named, the measure on it", release_next=True),
                added("dimension on Rows", ROWS_PILL, "R186: the shelf named, the dimension on it")],
         notes="The closing line frames the whole chart (whole, fit zoom). Caption middle-right: bottom-centre covered "
               "the last three bars in take03's full-frame closing shot; the lower bars are short."),
]

doc = {
    "exercise": "tj1_01b_bar_chart", "version": 1,
    "source_doc": "Tableau Journey 1.docx > 01-First Build > B. Bar Chart",
    "audience": "public", "run_prefix": PFX, "voice_file": "voice.json",
    "about": "Tableau Journey 1, 01-First Build, B. Bar Chart: the first Tableau video (R466). Starts with "
             "MonthlySummary connected and the sheet empty (the Solution with the sheet emptied, built fresh by "
             "pipeline.desktop.tableau.build, dressed by R469 and R470); ends as the Solution's sheet (end_check.json). "
             "Recorded by pipeline.desktop.take. Generated by make_steps.py.",
    "variables": {},
    "parts": {"1": "Put the fields on the shelves", "2": "Fit and sort the chart"},
    "desktop": {"app": "tableau", "scale": 1.25,
                "workbook": {"solution": SOL, "sheet": "B. Bar Chart", "empty_like": "A. Connect to Data",
                             "drop": ["Extra Credit Flights Dashboard", "01Bar ExtraCredit", "01Map ExtraCredit"],
                             "name": "01-Starter-FirstBuild.twbx",
                             "worksheet_font": {"size": 12, "bold": True}, "hide_cards": ["caption"]},
                "ready": "uia=type:TreeItem;name:Flights"},
    "steps": steps,
}

if __name__ == "__main__":
    out = HERE / "steps_full.json"
    out.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    import sys
    sys.path.insert(0, str(HERE.parent.parent))
    from pipeline.driver.runner import load_steps
    from pipeline.desktop.runner import unsupported
    d = load_steps(out)
    bad = [(s["id"], unsupported(s)) for s in d["steps"] if unsupported(s)]
    print(f"{out}: {len(d['steps'])} steps, valid" + (f"; NOT SUPPORTED {bad}" if bad else ""))
