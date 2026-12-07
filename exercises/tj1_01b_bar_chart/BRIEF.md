# Brief: Tableau Desktop Example (Bar Chart)

Example exercise for native Windows desktop capture (Tableau Desktop 2026.1 driven by `pipeline.desktop.take`, R466 to R468).
Starting point: a sample flight-summary workbook (`<WORKBOOKS_DIR>/01-Starter-FirstBuild.twb` built fresh from
`<WORKBOOKS_DIR>/01-Solution-FirstBuild.twbx`, connected to a sample flight-counts dataset).

## The start point

The workbook opens with the sample flight dataset already connected and the target worksheet ("B. Bar Chart") empty and
active. Each take builds a fresh starter copy from the solution workbook with the sheet cleared
(`pipeline.desktop.tableau.build`), worksheet text set to 12 pt bold (R469), and the caption card hidden (R470). The
narration assumes the data is already connected and does not reference an earlier lesson (R443).

## Goal and paraphrased steps (Tableau example)

Goal: build a sorted horizontal bar chart comparing flight counts across reporting airlines in Tableau Desktop.

1. Drag the numeric flight-count measure (`Flights`) from the Data Pane onto the Columns shelf.
2. Drag the airline dimension (`Reporting Airline`) onto the Rows shelf to break the total into one bar per airline.
3. Change the view fit from Standard to Entire View using the toolbar dropdown so every airline fits without scrolling.
4. Sort the bars in descending order from the toolbar so the busiest airlines appear at the top.

Completed result (verified against the solution sheet by `end_check.json`): Columns `SUM(Flights)`, Rows
`Reporting Airline`, sorted descending by `SUM(Flights)`, Fit set to Entire View, automatic bar marks.

## Parts

1. Put the fields on the shelves (steps 1 and 2).
2. Fit and sort the chart (steps 3 and 4).

## Commentary worth a line or a graphic

- Placing [Flights] on Columns, Tableau aggregates it automatically: SUM is a measure's default aggregation. A line
  ("Tableau adds up all the flights") and a term chip (a measure: a number Tableau adds up).
- [Reporting Airline] on Rows is a dimension: it splits the measure into one bar per airline. A line and a term chip.
- Tableau chose the bar chart on its own from what is on the shelves (the manual's "most notable behavior"). The
  closing line says what made it a bar chart: a measure on one shelf, a dimension on the other.
- Not used: changing the default aggregation (Default Properties) and the Data Guide pane (the manual's commentary);
  neither is a step, and the video stays on the four steps.

## Traps

- Pills on a shelf aren't visible to UI Automation; a drag's result is checked by the pill's colour (GOTCHAS, Tableau).
- At Standard fit (Tableau at 125%) the 18 bars fit with room below and no scroll bar; Entire View stretches them to fill the view (the second reader, 2026-11-06). The line says stretch, not fit.
- The status bar shows the signed-in name at the bottom right: a standing blur (X4; `edit_settings.json`).
- 18 airlines in MonthlySummary (the end check's 18 marks).

## Terms to pronounce

Tableau (the series' spelling, `exercises/pronunciation_common.json`). Airline codes aren't read aloud.

## What the manual gets wrong

Nothing for this exercise. Its caption repeats the steps on the sheet; R470 hides it on camera.
