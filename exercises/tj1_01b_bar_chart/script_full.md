# Narration script: tj1 01b bar chart

Rendered from `steps_full.json` (version 1) by `python -m pipeline.narration.script`. Don't edit this file: notes go to Claude, who changes the steps file and renders it again.

- **Lines:** 0 approved, 11 draft, 0 written after the run or the exploration (their points are below).
- **Voiced so far:** about 1:38 at Andrew's pace, before the live footage (time-lapses, title card, 1x permission prompts).

## Not built yet

| Builds it | Capability | Steps |
|---|---|---|

## Intro

*From `avatar_tj1b.json`.*

> In this video, we'll use Tableau to build a horizontal bar chart of flights for each airline. Tableau draws a bar chart from just two fields: a measure, and a dimension to split it by. Tableau does the rest. We'll work in two parts. First, we'll put the two fields on the shelves. Then we'll fit the chart to the view and sort it. So, let's get started.

<sub>Spoken: In this video, we'll use Tab Low to build a horizontal bar chart of flights for each airline. Tab Low draws a bar chart from just two fields: a measure, and a dimension to split it by. Tab Low does the rest. We'll work in two parts. First, we'll put the two fields on the shelves. Then we'll fit the chart to the view and sort it. So, let's get started.</sub>

## Part 1: Put the fields on the shelves (doc steps 1 to 2)

Voiced about 0:57.

**p1.01** · no action (the line plays over the picture)

> Bars are the quickest way to compare a measure across many members of a dimension. Here's the Bar Chart sheet, with the flight data already connected.

- draw rect on *Bar Chart*, box [592, 203, 742, 237] · **added in the edit (R258)**

<sub>The start point: the Solution with this sheet emptied (pipeline.desktop.tableau.build), the state after the connect exercise. R443: it doesn't name that video.</sub>

**p1.02** · drag `uia=type:TreeItem;name:Flights`

> From the Data pane, I'll drag Flights up to the Columns shelf.

- labels: *Data*, *Flights*, *Columns*
- draw rect on *Flights* until *up*, box [18, 591, 260, 617] · **added in the edit (R258)**

**p1.03** · no action (the line plays over the picture)

> On Columns, Tableau adds up all the flights, and draws the total as one long bar. A number like Flights is called a measure. A measure is a number that Tableau can add up.

<sub>Spoken: On Columns, Tab Low adds up all the flights, and draws the total as one long bar. A number like Flights, is called a measure. A measure is a number that Tab Low can add up.</sub>

- labels: *Columns*
- draw rect on *Columns*, box [740, 104, 930, 132], released at the next name · **added in the edit (R258)**
- draw rect on *one long bar*, box [595, 248, 1839, 270] · **added in the edit (R258)**

**p1.04** · drag `uia=type:TreeItem;name:Reporting Airline`

> Now I'll drag Reporting Airline up to the Rows shelf.

- labels: *Reporting Airline*, *Rows*
- draw rect on *Reporting Airline* until *up*, box [18, 378, 260, 404] · **added in the edit (R258)**

**p1.05** · no action (the line plays over the picture)

> On Rows, it splits the one bar into a bar for each airline. A field like Reporting Airline is called a dimension. A dimension is a field that describes the data. Each airline listed here is a member of the dimension.

<sub>Spoken: On Rows, it splits the one bar into a bar for each airline. A field like Reporting Airline, is called a dimension. A dimension is a field that describes the data. Each airline listed here is a member of the dimension.</sub>

- labels: *Rows*
- draw rect on *Rows*, box [742, 146, 930, 174], released at the next name · **added in the edit (R258)**
- draw rect on *a bar for each airline*, box [650, 273, 1845, 720] · **added in the edit (R258)**
- draw rect on *Reporting Airline*, box [742, 146, 930, 174] · **added in the edit (R258)**
- draw rect on *Each airline listed*, box [644, 270, 696, 722] · **added in the edit (R258)**

## Part 2: Fit and sort the chart (doc steps 3 to 4)

Voiced about 0:41.

**p2.01** · click `uia=cls:ToolbarZoomComboBox`

> Next, let's make the chart easier to read. To stretch it to fill the view, I'll open the Fit box in the toolbar, the one that reads Standard.

<sub>Spoken: Next, let's make the chart easier to reed. To stretch it to fill the view, I'll open the Fit box in the toolbar, the one that reads Standard.</sub>

- labels: *Standard*
- draw rect on *Fit*
- draw rect on *Standard*, box [880, 60, 1010, 88] · **added in the edit (R258)**

**p2.02** · click `uia=type:ListItem;name:Entire View`

> From its four choices, I'll pick Entire View.

- labels: *Entire View*
- draw rect on *Entire View*

**p2.03** · no action (the line plays over the picture)

> Now the eighteen bars fill the whole view.

- draw rect on *eighteen bars*, box [650, 273, 1845, 913] · **added in the edit (R258)**

**p2.04** · click `uia=aid:AffordanceId_Quicksort_Descending`

> Last, to put the longest bar on top, I'll click Sort Descending in the toolbar.

- labels: *Sort Descending*
- draw rect on *Sort Descending*

**p2.05** · no action (the line plays over the picture)

> Now the airline with the most flights comes first, and the rest follow in order.

- draw rect on *the most flights*, box [650, 273, 1845, 305] · **added in the edit (R258)**

**p2.06** · no action (the line plays over the picture)

> That's a horizontal bar chart, with a measure on Columns and a dimension on Rows.

- labels: *Columns*, *Rows*
- draw rect on *measure on Columns*, box [740, 104, 930, 132], released at the next name · **added in the edit (R258)**
- draw rect on *dimension on Rows*, box [742, 146, 930, 174] · **added in the edit (R258)**

<sub>The closing line frames the whole chart (whole, fit zoom). Caption middle-right: bottom-centre covered the last three bars in take03's full-frame closing shot; the lower bars are short.</sub>

## Outro

*From `avatar_tj1b.json`.*

> Let's recap. First, we put Flights on Columns and Reporting Airline on Rows, and Tableau drew a bar for each airline. Then we fit the chart to the view and sorted it so the longest bar comes first. A measure on one shelf and a dimension on the other is all a bar chart needs. If you enjoyed this video, please subscribe and give it a thumbs up. And if your team could use training like this, consider bringing David in, in person or virtually. Visit GiddyUpData.com to see David's courses and services.

<sub>Spoken: Let's recap. First, we put Flights on Columns and Reporting Airline on Rows, and Tab Low drew a bar for each airline. Then we fit the chart to the view and sorted it so the longest bar comes first. A measure on one shelf and a dimension on the other is all a bar chart needs. If you enjoyed this video, please subscribe and give it a thumbs up. And if your team could use training like this, consider bringing David in, in person or virtually. Visit GiddyUpData.com to see David's courses and services.</sub>
