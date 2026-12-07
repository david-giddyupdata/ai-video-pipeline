import React from 'react';
import {Img, OffthreadVideo, Sequence, staticFile, useVideoConfig} from 'remotion';
import {FONT, lh, look, MOTION, Panel, prog, rgba, SIZE, TOKENS} from './kit';
import {QuillScroll} from './QuillScroll';
import {TiltChart} from './TiltChart';
import {FieldChips} from './FieldChips';
import {BlenderCharts, PivotLock} from './PivotCharts';
import {TermCard} from './TermCard';
import {GlanceTable} from './GlanceTable';
import {BarsTable} from './BarsTable';
import {TjBarPills, TjConnectSources, TjDashSnap, TjMapChip} from './TjIntros';
import {TjDrillE1} from './TjIntroE1';
import {TjRegionsG1} from './TjIntroG1';
import {TjBoxD1, TjLayersD1, TjTaxiI1} from './TjIntrosR2B';
import {TjBarInBarBB, TjBulletsK1, TjGridH1} from './TjIntrosR2A';
import {TjAreaA1, TjFlightA1, TjFlightB1, TjFlightC1, TjFlightD1, TjLineL1, TjSeasonS1, TjThreeFrames, TjTreemapF1} from './TjIntrosR4';
import {PivotSplit} from './PivotSplit';

// R318, R332: the intro's richer pieces, drawn by the stage in place of an icon's pop-up (AvatarStage's asides), as David
// picked them from the PostgreSQL reels (research/overlay_build/qs1bpostgres/brainstorm_r1/reels_r1, R331). Each is a
// function of the seconds since its word; the stage's list gives its place and its files.
//   db_glossy     the Abacus database rolls in on its rim from the frame's left edge and rights itself; the bands glow
//                 up and a glint crosses it. (a.size: its height)
//   cloud_storm   the Abacus cloud drifts in and darkens to a storm; rain falls, a bolt strikes with a flicker, and it
//                 clears to white. (a.size: its width) tools/overlay_sounds.py's storm keeps these moments.
//   cloud_snow    R394 (Redshift's weather, "the cold"): the same cloud greys part way to the storm, snow falls from it,
//                 and it clears to white; no rain, no bolt. (a.size: its width)
//   plane_fly     R394 (Redshift's flights): a keyed clip of a plane (OpenRouter's Veo 3.1 Fast, research/overlay_build/
//                 qs1bredshift/plane_r1) flies in from beyond the frame's left edge, climbing as the clip begins nose-up,
//                 and cruises at its place. (a.size: its width; a.files.clip: the WebM with alpha)
//   folder_files  R395 (Athena's "files", David's pick: idea B of research/overlay_build/qs1bathena/intro_ideas_r1): a
//                 flat folder in the house colours pops in, its front flap opens, three documents arc in from above the
//                 frame and drop into it, and the flap shuts on them; the drops at FOLDER_LANDS_S from its word, the
//                 last on "files". (a.size: its width) R396 (S3's four sheets on "one per day or one per site"): a.lands
//                 gives each sheet's landing (1 to 4 sheets), a.openS and a.closeS the flap's, all from its word; absent,
//                 Athena's three, as before.
//   tilt_chart    R397 (Section A's "A chart is only as good as the data under it", David's pick: chart 2 of
//                 research/overlay_build/qs1a_open/intro_ideas_r1): a line chart tilted flat in its own plane fades
//                 in, its gold line drawing with a green arrow at its front (TiltChart.tsx). (a.size: its width;
//                 a.drawS: the line's drawing [from, to] in seconds from its word)
//   field_chips   R397 (Section A's "Dates stored as text can't show a trend ...", right side 2 of the same
//                 file): Quick Sight's Abc field chips, each ≠ a trend line or a map pin, struck through
//                 (FieldChips.tsx). (a.cx, a.cy: its place; a.chips: its six moments in seconds from its word)
//   pivot_lock    R403, R405 (Level-Aware's "which only work in pivot tables, they work in any visual"): idea 1's pivot
//                 table in the house panel, a padlock at its corner; cut, not faded, on "any" (PivotCharts.tsx).
//   blender_charts  the same pop-up's second part, in the same place: idea 3's four 3D charts rising (a transparent
//                 WebM whose last frame holds; PivotCharts.tsx). (a.size: its width; a.files.clip)
//   quill_scroll  R396 (S3's "A manifest"): a flat parchment scroll pops in and a quill with no hand writes lines of
//                 scribble on it (QuillScroll.tsx). (a.size: the scroll's width; a.lines: each line's writing span)
//   logo_card     R395 (Athena's logo, on its white card from the same file's idea A; David takes the trademark risk):
//                 a vendor's logo whole and unaltered on a white rounded card, rising and fading up. (a.w, a.h: the
//                 logo's size on screen; a.files.logo: the picture, in the motion library)
//   avatar_label  David's "Avatar David" art on the shirt, pulsing as his Descript video does: rising to its brightest
//                 0.3 s in, a 0.8 s period, down to a quarter, then a short fade off (R332). (a.w, a.h: its size)

//   paper_right   R335 (Row vs Aggregate, route B): the Abacus sheet flies in turning and lands; a green tick is written
//   paper_wrong   on it (right), or a red X slams onto it and knocks it back (wrong). (a.size: the picture's side, 1024 art)
//   rows_panel    the house panel of real rows, each divided as it lights: 1 ÷ 4 = 0.25 and on. (a.w, a.h: the panel)
//                 R362: a later video reuses it with its own rows (a.rows: [left, right] each, a.op between them, a.split
//                 the left column's share, a.fontPx), as Row Level's dates each giving their month.
//   groups_panel  mixed rows sort by colour into the four regions, each pressed into its line from the table.
//   screen_clip   David's Table Calculations round 2 note (00:19): a few seconds of the video's own screen (the body's
//                 drill-down, cut and cropped beforehand from a caption-free render) in the house panel, muted, playing
//                 from its word. (a.w, a.h: the panel; a.files.clip: the .mp4, cut to the panel's inner aspect)
//   tj_connect_sources, tj_bar_pills, tj_map_chip, tj_dash_snap
//                 R490: Tableau Journey 1's four intros (TjIntros.tsx), each timed by a.beats (its moments in seconds
//                 from its start, each on its own word: stage.BEAT_PIECES); a.files its folders of Blender frames.
//   tj_drill_e1   R496: 02-B's intro, a map that drills down (TjIntroE1.tsx), timed the same way.
//   tj_regions_g1 R498: 02-A's intro, the map splits into regions (TjIntroG1.tsx), timed the same way.
//   tj_layers_d1  02-D's intro D1 (the 2026-11-07 batch), the airport layer stacked on the regions (TjIntrosR2B.tsx).
//   tj_box_d1     03-D's intro D1 (the same batch), one average breaking into its cities and their box plot.
//   tj_taxi_i1    03-A's intro I1 (the same batch), a plane's two taxis, then Taxi In and Taxi Out side by side.
//   tj_grid_h1    02-C's intro H1 (the same batch, blender-A), a grid of glossy tiles that floods with colour (TjIntrosR2A.tsx).
//   tj_barinbar_bb 03-B's intro H1 (blender-A), one bar sliding inside the other, the panel halving (TjIntrosR2A.tsx).
//   tj_bullets_k1 03-C's intro K1 (blender-A), bars that become bullets, a side-by-side ghost dissolving (TjIntrosR2A.tsx).
//   tj_line_l1    04-A's intro L1 (the build of the 14:08 review), a line drawn over a floor of months that becomes one
//                 green line over five blue year blocks (TjIntrosR4.tsx); since the review of 2026-11-10 its frames
//                 are L1b's: straight on, thin, point to point, for the dark panel or (variant "light") the light one.
//   tj_area_a1    04-B's intro A1, a tangle of 53 state lines that settles into stacked layers, sorted with the
//                 busiest at the bottom (TjIntrosR4.tsx).
//   tj_flight_a1  05-A's intro A1, twelve boarding-pass cards that split into two lanes: row-level cards divided by
//                 their own 1 and stacked into one tall total, an aggregate lane poured into two trays that merge into
//                 one "866 mi per flight" token, a check on it (TjIntrosR4.tsx, R6/).
//   tj_flight_b1  05-B's intro B1, A1's cards as its pair: a deck over a three-way switch, each card dropped into the
//                 Long, Medium or Short lane by its distance, lit one at a time, then three bars of January 1's
//                 counts (TjIntrosR4.tsx, R6/blender/b1_flight.py).
//   tj_flight_c1  05-C's intro C1, the module's cards again: a CANCELLED and a DELAYED card deal one pile a day
//                 (January 13 to 17), the January 15 piles hop and glow, the two sets merge onto one timeline
//                 with a ruler each side and a solid and a dotted line over the tops (TjIntrosR4.tsx,
//                 R6/blender/c1_stacks.py).
//   tj_flight_d1  05-D's intro D1, the module's cards once more: six airports' stacks gather on a floor rule, slide
//                 across by their delayed flights, rise by their cancelled ones, fold into glowing rings, and the
//                 least-squares line draws through them (TjIntrosR4.tsx, R6/blender/d1_scatter.py).
//   tj_three_bk1  07-B's intro B-K1 in three.js (R576): three card screens; a tap on East lights copper wires that
//                 filter the other two; one tile flips to a link card; its words in its frames (TjThreeFrames).
//   tj_three_ak1  07-A's intro A-K1 in three.js (R576): three chart cards settle into a dashboard, borders and a top
//                 bar, a copper container outline round the row, the bar, then the column; the "Container" pill drawn
//                 here (TjThreeFrames' data pill; job A of research/tj1_r14).
//   tj_three_e1   06-A's intro E1 in three.js (R575, R576): cards stack into one column, fan into four region piles,
//                 curl into a pie, each slice's share; its words in its frames (TjThreeFrames; job W of research/tj1_r14).
//   tj_treemap_f1 06-B's intro F1 in Blender EEVEE tuned (R575): cards settle into a slab that cracks into four regions,
//                 then state tiles, Texas, California and Florida lift; the region tags, the three flights tags and
//                 the "Treemap" pill drawn here (TjIntrosR4.tsx's TjTreemapF1; job W of research/tj1_r14).
//   tj_three_g1   06-C's intro G1 in three.js (R575, R576): cards gather into a disc that breaks into airport tokens,
//                 which pack like Tableau's bubbles; ATL lifts with "5.04%" (TjThreeFrames; job W).
//   tj_three_h1   06-D's intro H1 in three.js (R576): airport codes peel off the cards, grow to their share and
//                 settle into the cloud (TjThreeFrames; job W).
//   tj_three_j1   06-E's intro J1 in three.js (R576): cards stamped with delays fall into 15-minute slots and pile
//                 into bars at their real shares (TjThreeFrames; job W).
//   tj_three_ck1  07-C's intro C-K1 in three.js (R576): a fanned deck of four chart cards steps through like slides;
//                 one lifts with a "COVID Dip" caption and the "Story point" pill (TjThreeFrames; job W).
//   tj_three_tn1  Journey 2 01-A's intro TN1 in three.js (R576): boarding-pass cards rank into the top ten, a
//                 "Select Top N" slider, Central's two, then the "Context filter" ring (TjThreeFrames; tj2 V01A).
//   tj_three_rk1  Journey 2 01-B's intro RK1 in three.js (R576): flight cards sort into four region lanes, rank
//                 numbers stamp each lane, bars to scale, the Top N cut line (TjThreeFrames; tj2 V01B).
//   tj_three_cf1  Journey 2 01-C's intro CF1 in three.js (R576): five delay cards with their minutes to scale,
//                 copper numbers 1 to 5, a CASE track to a table card, the switch (TjThreeFrames; tj2 V01C).
//   tj_three_cu1  Journey 2 02-A's intro CU1 in three.js (R576): one grid of sales tiles, a row, a column, then a
//                 category's pane lit to 100%, the Compute Using pill (TjThreeFrames; tj2 V02A).
//   tj_three_cu3  Journey 2 02-A's intro CU3 in three.js (David's pick, 2026-11-16, in CU1's place; job FB): a small
//                 table of Furniture's sales, its cells turned to Table (across), Table (down) and Pane (down) shares
//   tj_three_cf3  Journey 2 01-C's intro CF3 in three.js (David's pick, 2026-11-16, in CF1's place; job FB): five
//                 rails, one per delay field, into the Selected Delay junction
//   tj_three_gr1  Journey 2 02-B's intro GR1 in three.js (R576; since job FE, 2026-11-16, GR1b's frames: 12 bars,
//                 2020 to 2022): quarter bars to scale, a year-over-year arc,
//                 a quarter-before arc, the Quick table calculation pill (TjThreeFrames; tj2 V02B).
//   tj_three_cx1  Journey 2 02-C's intro CX1 in three.js (R576): 91 day bars to scale, a copper reference line, a
//                 slider chip, the line riding the handle to 29 January (TjThreeFrames; tj2 V02C).
//   tj_three_cx4  Journey 2 02-C's intro CX4 in three.js (R576, R579): the finished chart, a line through 91 days
//                 to scale, one copper reference line, a slider chip, the line riding the handle to 29 January
//                 (TjThreeFrames; tj2 F2, in CX1's place).
//   tj_three_ma1  Journey 2 02-D's intro MA1 in three.js (R576): the 91 day bars, a copper moving-average line, a
//                 seven-day bracket, the line smoothing, a slider chip at 3 (TjThreeFrames; tj2 V02D).
//   tj_three_rp1  Journey 2 02-E's intro RP1 in three.js (R576): day slabs stacking as a staircase, two chips for
//                 the two table calculations, an axis to 100% with 29 January's 71.08% (TjThreeFrames; tj2 V02E).
//   tj_three_lx1  Journey 2 03-A's intro LX1 in three.js (R576): four terraces for the table's levels, a blue bar
//                 at the view's level, a copper bar FIXED lifts and EXCLUDE lowers (TjThreeFrames; tj2 V03A).
//   tj_three_fm1  Journey 2 03-B's intro FM1 in three.js (R576): five states' Flights beside their Flights Per
//                 Airport; a year filter shrinks one column only, until context (TjThreeFrames; tj2 V03B).
//   tj_three_fd1  Journey 2 03-C's intro FD1 in three.js (R576): five planes' flights as columns, then the chart of
//                 planes by flights made, its counts becoming the headers (TjThreeFrames; tj2 V03C).
//   tj_three_xt1  Journey 2 04-A's intro XT1 in three.js (R576): a card for the text file, a grid of 28 days by
//                 DFW and IAH rising to each day's cancelled flights, 14 to 18 February copper (TjThreeFrames; tj2 V04A).
//   tj_three_un1  Journey 2 04-B's intro UN1 in three.js (R576): two piles of 28 row slabs, one a sheet (DFW, IAH),
//                 stacked into one pile of 56, then dealt out as the table of each day's low (TjThreeFrames; tj2_04 V04B).
//   tj_three_rl1  Journey 2 04-C's intro RL1 in three.js (R576): two tables, one noodle: the flights and weather cards,
//                 the relationship's line and field pairs, one day's two values side by side (TjThreeFrames; tj2_04 V04C).
//   tj_three_jn1  Journey 2 04-D's intro JN1 in three.js (R576): one weather row, counted twelve times: a copy on each
//                 of 15 February's 12 flights rows at DFW, SUM(TMIN) 48 against TMIN 4 (TjThreeFrames; tj2_04 V04D).
//   tj_three_bl1  Journey 2 04-E's intro BL1 in three.js (R576): two data sources apart, each with its own result
//                 (Cancelled 452, TMIN 4), linked on the sheet by two chain links (TjThreeFrames; tj2_04 V04E).
//   tj_three_hx1  Journey 2 05-A's intro HX1 in three.js (R576): the states in their real outlines become the same
//                 hexagon each, coloured by SUM(Flights); Rhode Island and Alaska named (TjThreeFrames; tj2_04 V05A).
//   tj_three_bg1  Journey 2 05-B's intro BG1 in three.js (R576): circles on the class's plane, sized and coloured by
//                 Issue Count, the picture washed out under them (TjThreeFrames; tj2_04 V05B).
//   tj_three_pa1  Journey 2 06-A's intro PA1 in three.js (R576): a bar chart that opens on a click (the
//                 five years' bars, 2023 split into its quarters, the parameter pill turning over to 2020)
//   tj_three_sa1  Journey 2 06-B Set Actions's intro SA1 in three.js (R576): a map that colours a bar chart (the
//                 set splits each year's bar In and Out; a hover on East changes which region is In)
//   tj_three_nv1  Journey 2 06-C Navigating Between Dashboards's intro NV1 in three.js (R576): a tooltip's link
//                 to a second dashboard, and a button back
//   qs_three_sm1  Quick Sight 2027 Journey 1 N01 Chart Spotlight: Small Multiples's intro SM1 in three.js (R576):
//                 one line becomes four small charts, then each gets its own axis (TjThreeFrames; qs2027 N01).
//   qs_three_fc1  Quick Sight 2027 Journey 1 N02 Filters and Controls's intro FC1 in three.js (R576): one sheet,
//                 three answers: a control turns the same two charts from All to Texas to Houston (TjThreeFrames;
//                 qs2027 N02).
//   qs_three_sk1  Quick Sight 2027 Journey 1 N03 Sankey Diagram's intro SK1 in three.js (R576): the diagram itself,
//                 built in the order of the sentence, airlines to Texas airports (TjThreeFrames; qs2027 N03).
//   qs_three_cb1  Quick Sight 2027 Journey 1 N04 Combo Chart's intro CB1 in three.js (R576): bars on a millions axis,
//                 the rate flat on that axis, then as a line with its own axis (TjThreeFrames; qs2027 N04).
//   qs_three_br1  Quick Sight 2027 Journey 1 N05 Clustered, Stacked and 100% Stacked Bars's intro BR1 in three.js
//                 (R576): the same bars, three ways (TjThreeFrames; qs2027 N05).
//   qs_three_hm1  Quick Sight 2027 Journey 1 N06 Heat Map's intro HM1 in three.js (R576): numbers turn into
//                 shades, light for low, dark for high (TjThreeFrames; qs2027 N06).
//   qs_three_pb1  Quick Sight 2027 Journey 1 N07 Publish and Share a Dashboard's intro PB1 in three.js
//                 (R576): the copy that readers hold, and Publish (TjThreeFrames; qs2027 N07).
//   qs_three_cd1  Quick Sight 2027 Journey 2 N08 Connect the Flights Dataset's intro CD1 in three.js
//                 (R576): a workbook, a dataset and an empty chart (TjThreeFrames; qs2027 N08).
//   qs_three_sp1  Quick Sight 2027 Journey 2 N09 Chart Spotlight: Sparklines's intro SP1 in three.js
//                 (R576): the table, then a line in every row (TjThreeFrames; qs2027 N09).
//   qs_three_pf1  Quick Sight 2027 Journey 2 N10 Parameters: Conditional Formatting's intro PF1 in three.js
//                 (R576): the slider over the Profit column (TjThreeFrames; qs2027 N10).
//   qs_three_wf1  Quick Sight 2027 Journey 2 N11 Chart Spotlight: Waterfall Chart's intro WF1 in three.js
//                 (R576): the total, then the stairs that reach it (TjThreeFrames; qs2027 N11).
//   qs_three_dt1  Quick Sight 2027 Journey 2 N14 Parameters: Navigation and Drill-Through's intro DT1 in
//                 three.js (R576): the click travels in a parameter (TjThreeFrames; qs2027 N14).
//   qs_three_ms1  Quick Sight 2027 Journey 2 N12 Parameters: Measure Switching's intro MS1 in three.js (R576):
//                 three charts slide into one, and a switch drives it (TjThreeFrames; qs2027 N12).
//   qs_three_nd1  Quick Sight 2027 Journey 2 N16 Parameters: Navigating Between Dashboards's intro ND1 in
//                 three.js (R576): the click that travels from one dashboard to another (TjThreeFrames; qs2027 N16).
//   qs_three_tm1  Quick Sight 2027 Journey 2 N13 Chart Spotlight: Tree Map's intro TM1 in three.js (R576): one
//                 whole, split, then coloured (TjThreeFrames; qs2027 N13).
//   qs_three_pi1  Quick Sight 2027 Journey 2 N15 Chart Spotlight: Pie Chart's intro PI1 in three.js (R576): the
//                 hole fills, and two slices become two bars (TjThreeFrames; qs2027 N15).
//   qs_three_mp1  Quick Sight 2027 Journey 2 N17 Chart Spotlight: Filled Map's intro MP1 in three.js (R576): the
//                 table says how much, the map shows where, and both follow the category (TjThreeFrames; qs2027 N17).
//   qs_blender_mp1b  Quick Sight 2027 Journey 2 N17 Chart Spotlight: Filled Map's intro MP1b in Blender (R659): MP1
//                 with the countries' real outlines (TjThreeFrames; qs2027 L3, wired by L1).
//   qs_blender_mp1c  Quick Sight 2027 Journey 2 N17's intro MP1c: MP1b with the contiguous United States
//                 only, no Alaska or Hawaii (David's note 49; TjThreeFrames; qs2027 U3).
//   qs_three_ul1  Quick Sight 2027 Journey 2 N18 URL Navigation Actions' intro UL1 in three.js (R576): a link on
//                 the bar, a name in the menu, and a page that shows everything (TjThreeFrames; qs2027 N18).
//   qs_three_bu1  Quick Sight 2027 Journey 2 N19 Highcharts: Bullet Chart's intro BU1 in three.js (R576): the
//                 chart builds in the sentence's order: frame, bars, markers, color (TjThreeFrames; qs2027 N19).
//   qs_three_bb1  Quick Sight 2027 Journey 2 N20 Highcharts: Bar-in-Bar Chart's intro BB1 in three.js (R576): the
//                 chart builds in the sentence's order: two measures, the wide bars, the narrow bars, the gaps
//                 (TjThreeFrames; qs2027 N20).
//   qs_three_la1  Quick Sight 2027 Journey 2 N21 LAC-A: Aggregate at the Customer Level's intro LA1 in three.js
//                 (R576): the table grows the column that answers the question (TjThreeFrames; qs2027 N21).
//   qs_three_lw1  Quick Sight 2027 Journey 2 N22 LAC-W: Dynamic Percent of Population's intro LW1 in three.js
//                 (R576): the whole that shrinks under the part (TjThreeFrames; qs2027 N22).
//   qs_three_jo1  Quick Sight 2027 Journey 3 N23 Joins in Depth's intro JO1 in three.js (R576): two tables, one
//                 key, and the count (TjThreeFrames; qs2027 N23).
//   qs_three_pv1  Quick Sight 2027 Journey 3 N24 Pivot and Unpivot's intro PV1 in three.js (R576): the wide grid
//                 folds into two columns, and the chart draws (TjThreeFrames; qs2027 N24).
//   qs_three_ag1  Quick Sight 2027 Journey 3 N25 Aggregate in Data Preparation's intro AG1 in three.js (R576):
//                 half a million dots become 434 tiles (TjThreeFrames; qs2027 N25).
//   qs_three_sq1  Quick Sight 2027 Journey 3 N26 Custom SQL vs. Visual Data Preparation's intro SQ1 in three.js
//                 (R576): the steps fold into one SQL box (TjThreeFrames; qs2027 N26).
//   qs_three_en1  Quick Sight 2027 Journey 3 N27 Enrich a Dataset's intro EN1 in three.js (R576): one column
//                 gains its context (TjThreeFrames; qs2027 N27).
//   qs_three_sc1  Quick Sight 2027 Journey 3 N28 Row-level and Column-level Security's intro SC1 in three.js
//                 (R576): one table, a rule, a locked column (TjThreeFrames; qs2027 N28).
//   qs_three_rr1  Quick Sight 2027 Journey 3 N29 Ranking and Running Totals' intro RR1 in three.js (R576): the
//                 pivot table fills its rank and running total (TjThreeFrames; qs2027 N29).
//   qs_three_pg1  Quick Sight 2027 Journey 3 N30 PRE_FILTER and PRE_AGG's intro PG1 in three.js (R576): the
//                 order above the Product Table, and a West filter that moves only the PRE_AGG column (qs2027 N30).
//   qs_three_cp1  Quick Sight 2027 Journey 3 N31 Capstone's intro CP1 in three.js (R576): the West's dashboard
//                 fills in (KPI, trend, profit bars, customers by orders), other regions' pages behind (qs2027 N31).
//   qs_three_th1  Quick Sight 2027 Journey 1 06a Themes' intro TH1 in three.js (R576, R642): a theme card's colours
//                 and fonts, whose colours East's six bars take on (qs2027 E3; the quick layout's left panel).
//   tj_season_s1  04-C's intro S1, a ribbon of 36 months that breaks into twelve month columns, grows into stacked
//                 bars, a storm over July, sorted tallest first (TjIntrosR4.tsx); since the review of 2026-11-10 its
//                 frames are S2's: straight on, four season pictures in place of the storm, riding the sort.
//   pivot_split   P1, Pivot Table's intro (PivotSplit.tsx): Texas's row cracks into six and rises into bars by year,
//                 a gold trend line with the green arrowhead over them; a.beats [split, rise, trend]; a.files its
//                 Blender frames' folders (row, split, rise).
// The four were ported from research/overlay_build/qs1crowagg/brainstorm_r1/remotion/ArtReel.tsx (PaperB, RowsC, GroupsC),
// whose timings were frames at 30 fps; here they are seconds.

export type OpeningArtName = 'db_glossy' | 'cloud_storm' | 'avatar_label' | 'paper_right' | 'paper_wrong' | 'rows_panel'
  | 'groups_panel' | 'screen_clip' | 'cloud_snow' | 'plane_fly' | 'folder_files' | 'logo_card' | 'quill_scroll'
  | 'tilt_chart' | 'field_chips' | 'pivot_lock' | 'blender_charts' | 'term_card' | 'glance_table' | 'bars_table'
  | 'tj_connect_sources' | 'tj_bar_pills' | 'tj_map_chip' | 'tj_dash_snap' | 'pivot_split' | 'tj_drill_e1' | 'tj_regions_g1'
  | 'tj_layers_d1' | 'tj_box_d1' | 'tj_taxi_i1'
  | 'tj_grid_h1'
  | 'tj_barinbar_bb'
  | 'tj_bullets_k1'
  | 'tj_line_l1'
  | 'tj_area_a1'
  | 'tj_season_s1'
  | 'tj_flight_a1'
  | 'tj_flight_b1'
  | 'tj_flight_c1'
  | 'tj_flight_d1'
  | 'tj_three_bk1'
  | 'tj_three_ak1'
  | 'tj_three_e1'
  | 'tj_treemap_f1'
  | 'tj_three_g1'
  | 'tj_three_h1'
  | 'tj_three_j1'
  | 'tj_three_ck1'
  | 'tj_three_tn1'
  | 'tj_three_rk1'
  | 'tj_three_cf1'
  | 'tj_three_cu1'
  | 'tj_three_cu3'
  | 'tj_three_cf3'
  | 'tj_three_gr1'
  | 'tj_three_cx1'
  | 'tj_three_cx4'
  | 'tj_three_ma1'
  | 'tj_three_rp1'
  | 'tj_three_lx1'
  | 'tj_three_fm1'
  | 'tj_three_fd1'
  | 'tj_three_xt1'
  | 'tj_three_un1'
  | 'tj_three_rl1'
  | 'tj_three_jn1'
  | 'tj_three_bl1'
  | 'tj_three_hx1'
  | 'tj_three_bg1'
  | 'tj_three_pa1'
  | 'tj_three_sa1'
  | 'qs_three_sm1'
  | 'qs_three_fc1'
  | 'qs_three_sk1'
  | 'qs_three_cb1'
  | 'qs_three_br1'
  | 'qs_three_hm1'
  | 'qs_three_pb1'
  | 'qs_three_cd1'
  | 'qs_three_sp1'
  | 'qs_three_pf1'
  | 'qs_three_wf1'
  | 'qs_three_dt1'
  | 'qs_three_ms1'
  | 'qs_three_nd1'
  | 'qs_three_tm1'
  | 'qs_three_pi1'
  | 'qs_three_mp1'
  | 'qs_blender_mp1b'
  | 'qs_blender_mp1c'
  | 'qs_three_ul1'
  | 'qs_three_bu1'
  | 'qs_three_bb1'
  | 'qs_three_la1'
  | 'qs_three_lw1'
  | 'qs_three_jo1'
  | 'qs_three_pv1'
  | 'qs_three_ag1'
  | 'qs_three_sq1'
  | 'qs_three_en1'
  | 'qs_three_sc1'
  | 'qs_three_rr1'
  | 'qs_three_pg1'
  | 'qs_three_cp1'
  | 'qs_three_th1'
  | 'tj_three_nv1';
export type OpeningArtAside = {art: OpeningArtName; files: Record<string, string>; t0: number; t1: number; outS: number;
  cx: number; cy: number; size: number; w?: number; h?: number; rows?: string[][]; op?: string; split?: number;
  fontPx?: number; lands?: number[]; openS?: number; closeS?: number; lines?: [number, number][]; term?: string; meaning?: string;
  years?: string[]; table?: [string, string[]][]; fillS?: number; mark?: 'fill' | 'check'; tableS?: number;
  variant?: 'dark' | 'light'; data?: boolean; beats?: number[]; name?: string; tag?: string;
  k?: number};                                     // R612's side layout: a frames piece's scale about its place (TjIntrosR4's PanelRender)

const lerp = (a: number, b: number, p: number) => a + (b - a) * p;

const DbGlossy: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const S = (a.size * 1024) / 809;                 // the picture's can is 809 px tall in its 1024
  const p = prog(t, 0, 0.8);
  const glow = prog(t, 0.55, 0.45);
  const sw = prog(t, 0.8, 0.5);
  const pos = lerp(-30, 115, sw);
  const mask = {WebkitMaskImage: `url(${staticFile(a.files.db)})`, WebkitMaskSize: '100% 100%'} as React.CSSProperties;
  return (
    <div style={{position: 'absolute', left: a.cx - (512.5 * S) / 1024 + lerp(-380, 0, p), top: a.cy - (531.5 * S) / 1024,
      width: S, height: S, transform: `rotate(${lerp(-42, 0, p)}deg)`, transformOrigin: '50% 91%', opacity: prog(t, 0, 0.15)}}>
      <Img src={staticFile(a.files.db)} style={{width: S, height: S, filter: 'drop-shadow(0 12px 16px rgba(0,0,0,0.35))'}} />
      <Img src={staticFile(a.files.bands)} style={{position: 'absolute', left: 0, top: 0, width: S, height: S,
        filter: 'blur(7px)', opacity: 0.25 + 0.75 * glow, mixBlendMode: 'screen'}} />
      <div style={{position: 'absolute', left: 0, top: 0, width: S, height: S, ...mask, mixBlendMode: 'screen',
        opacity: sw > 0 && sw < 1 ? 0.9 : 0,
        background: `linear-gradient(110deg, transparent ${pos - 10}%, rgba(255,255,255,0.85) ${pos}%, transparent ${pos + 10}%)`}} />
    </div>
  );
};

const CloudStorm: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const S = (a.size * 1024) / 741;                 // the picture's cloud is 741 px wide in its 1024
  const p = prog(t, 0, 0.5);
  const storm = prog(t, 0.9, 0.4) * (1 - prog(t, 3.0, 0.5));
  const bolt = t >= 1.48 && t < 1.62 ? 1 : t >= 1.74 && t < 1.82 ? 0.8 : 0;
  const rain = prog(t, 1.0, 0.3) * (1 - prog(t, 2.9, 0.4));
  const flash = Math.max(0, 1 - Math.abs(t - 1.52) / 0.08) + 0.6 * Math.max(0, 1 - Math.abs(t - 1.77) / 0.05);
  const box: React.CSSProperties = {position: 'absolute', left: 0, top: 0, width: S, height: S};
  return (
    <>
      <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
        {[...Array(20)].map((_, i) => {
          const x = a.cx - 135 + ((i * 53) % 270);
          const y = a.cy + 104 + (((i * 37) % 150) + t * 520) % 150;
          return <line key={i} x1={x} y1={y} x2={x - 7} y2={y + 26} stroke="#cfe2f8" strokeWidth={3.5} strokeLinecap="round" opacity={rain * 0.9} />;
        })}
      </svg>
      <div style={{position: 'absolute', left: a.cx - (515 * S) / 1024 + lerp(90, 0, p), top: a.cy - (328 * S) / 1024,
        width: S, height: S, transform: `scale(${lerp(0.55, 1, p)})`, transformOrigin: '50% 32%', opacity: p,
        filter: `drop-shadow(0 10px 14px rgba(0,0,0,0.25)) brightness(${1 + 0.9 * flash})`}}>
        <Img src={staticFile(a.files.cloud)} style={{...box, opacity: 1 - storm}} />
        <Img src={staticFile(a.files.storm)} style={{...box, opacity: storm}} />
        <Img src={staticFile(a.files.bolt)} style={{...box, opacity: bolt * storm, filter: 'drop-shadow(0 0 12px rgba(255,236,150,0.9))'}} />
      </div>
    </>
  );
};

const CloudSnow: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const S = (a.size * 1024) / 741;                 // as CloudStorm: the picture's cloud is 741 px wide in its 1024
  const p = prog(t, 0, 0.5);
  const grey = 0.6 * prog(t, 0.9, 0.4) * (1 - prog(t, 3.0, 0.5));
  const snow = prog(t, 1.0, 0.4) * (1 - prog(t, 2.9, 0.5));
  const box: React.CSSProperties = {position: 'absolute', left: 0, top: 0, width: S, height: S};
  return (
    <>
      <svg width={1920} height={1080} style={{position: 'absolute', left: 0, top: 0}}>
        {[...Array(26)].map((_, i) => {
          const x = a.cx - 140 + ((i * 53) % 280) + 10 * Math.sin(t * 1.6 + i);
          const y = a.cy + 92 + (((i * 37) % 180) + t * 95) % 180;
          return <circle key={i} cx={x} cy={y} r={3 + (i % 3) * 1.5} fill="#ffffff" stroke="rgba(110,130,160,0.45)"
            strokeWidth={1} opacity={snow * 0.95} />;
        })}
      </svg>
      <div style={{position: 'absolute', left: a.cx - (515 * S) / 1024 + lerp(90, 0, p), top: a.cy - (328 * S) / 1024,
        width: S, height: S, transform: `scale(${lerp(0.55, 1, p)})`, transformOrigin: '50% 32%', opacity: p,
        filter: 'drop-shadow(0 10px 14px rgba(0,0,0,0.25))'}}>
        <Img src={staticFile(a.files.cloud)} style={{...box, opacity: 1 - grey}} />
        <Img src={staticFile(a.files.storm)} style={{...box, opacity: grey}} />
      </div>
    </>
  );
};

const PLANE_ASPECT = 268 / 880;                    // the clip's frame
const PLANE_IN_S = 1.1;                            // its way in
const PlaneFly: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const {fps} = useVideoConfig();
  const w = a.size, h = a.size * PLANE_ASPECT;
  const k = prog(t, 0, PLANE_IN_S);
  return (
    <div style={{position: 'absolute', left: a.cx - w / 2 + lerp(-(a.cx + w / 2 + 40), 0, k), top: a.cy - h / 2 + lerp(70, 0, k),
      width: w, height: h, transform: `scale(${lerp(0.82, 1, k)})`, filter: 'drop-shadow(0 10px 14px rgba(0,0,0,0.30))'}}>
      <Sequence from={Math.round(a.t0 * fps)} layout="none">
        <OffthreadVideo src={staticFile(a.files.clip)} transparent muted style={{width: w, height: h, display: 'block'}} />
      </Sequence>
    </div>
  );
};

// The folder's moments from its word (Athena's intro: "A lot of company data sits in S3 as files", the idea preview's)
const FOLDER_OPEN_S = 0.57, FOLDER_CLOSE_S = 2.72, FOLDER_LANDS_S = [1.55, 1.99, 2.47], FOLDER_FLIGHT_S = 0.62;
const FOLDER_FLAP_S = 0.45;                        // the flap's opening (stage.FOLDER_FLAP_S)
// Each sheet's resting place across the pocket (a share of the folder's width), by how many there are (three: Athena's;
// four: S3's preview), and its flight: from where above, the arc's bend, its turn in the air and at rest
const FOLDER_SLOTS: Record<number, number[]> = {1: [0], 2: [-0.04, 0.04], 3: [-0.07, 0, 0.07], 4: [-0.09, -0.03, 0.03, 0.09]};
const SHEET_FROM_X = [-170, 130, -60, 160], SHEET_BEND_X = [90, -90, 60, -70];
const SHEET_ROT0 = [-38, 32, -24, 28], SHEET_ROT1 = [-2, 1.5, -1, 2];
const FolderDoc: React.FC<{w: number; h: number; band: string}> = ({w, h, band}) => {
  const B = TOKENS.color.brand, ear = w * 0.2;
  return (
    <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} style={{overflow: 'visible'}}>
      <path d={`M4 4 H${w - ear} L${w - 4} ${ear} V${h - 4} H4 Z`} fill={B.cream} stroke={B.brown} strokeWidth={4}
        strokeLinejoin="round" />
      <path d={`M${w - ear} 4 V${ear} H${w - 4}`} fill="#e6dfd3" stroke={B.brown} strokeWidth={4} strokeLinejoin="round" />
      <rect x={18} y={ear + 8} width={w - 36} height={16} rx={4} fill={band} />
      {[0, 1, 2, 3, 4, 5].map((r) => (
        <g key={r}>
          <rect x={18} y={ear + 40 + r * 22} width={(w - 36) * 0.38} height={9} rx={4} fill="#bfb6a8" />
          <rect x={18 + (w - 36) * 0.45} y={ear + 40 + r * 22} width={(w - 36) * (0.3 + ((r * 3) % 4) * 0.06)} height={9}
            rx={4} fill="#d9d2c6" />
        </g>
      ))}
    </svg>
  );
};
const FolderFiles: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const B = TOKENS.color.brand;
  const W = a.size, H = W * 0.76;
  const d = MOTION.pop.durationS, peak = MOTION.pop.peakScale;       // David's pop (AvatarStage's AsidePop)
  const up = prog(t, 0, d * 0.57), settle = prog(t, d * 0.57, d * 0.43);
  // at most four sheets (FOLDER_SLOTS, stage.FOLDER_SHEETS_MAX): a hand-written plan's fifth isn't drawn at NaN (Fable's L5)
  const lands = (a.lands ?? FOLDER_LANDS_S).slice(0, 4), openS = a.openS ?? FOLDER_OPEN_S, closeS = a.closeS ?? FOLDER_CLOSE_S;
  const slots = FOLDER_SLOTS[lands.length] ?? FOLDER_SLOTS[4];
  const open = prog(t, openS, FOLDER_FLAP_S) * (1 - prog(t, closeS, 0.4));
  const bump = Math.sin(Math.PI * Math.min(1, Math.max(0, (t - closeS - 0.32) / 0.22))) * 0.025;
  const backTop = H * 0.12, flapTop = H * 0.34, docW = W * 0.5, docH = docW * 1.25;
  return (
    <div style={{position: 'absolute', left: a.cx - W / 2, top: a.cy - H / 2, width: W, height: H, opacity: Math.min(1, up * 2.5),
      transform: `scale(${(0.3 + (peak - 0.3) * up - (peak - 1) * settle) * (1 + bump)})`, transformOrigin: '50% 100%',
      filter: 'drop-shadow(0 12px 16px rgba(0,0,0,0.35))'}}>
      <svg width={W} height={H} style={{position: 'absolute', left: 0, top: 0, overflow: 'visible'}}>
        <path d={`M4 ${H - 4} V${backTop - 12} Q4 ${backTop - 28} 20 ${backTop - 28} H${W * 0.3} L${W * 0.36} ${backTop}
          H${W - 20} Q${W - 4} ${backTop} ${W - 4} ${backTop + 16} V${H - 4} Z`}
          fill={B.mutedGold} stroke={B.brown} strokeWidth={4} strokeLinejoin="round" />
      </svg>
      {lands.map((land, i) => {
        const t0 = land - FOLDER_FLIGHT_S;
        if (t < t0) {
          return null;
        }
        const restX = W / 2 - docW / 2 + slots[i] * W, restY = H - docH - 10;
        const overY = backTop - docH - 30;                 // over the pocket, clear of the tab
        const startX = restX + SHEET_FROM_X[i], startY = -(a.cy - H / 2) - docH - 80;   // above the frame's top
        const dropS = 0.2;                                  // the last stretch: straight down into the pocket
        const k = prog(t, t0, FOLDER_FLIGHT_S - dropS);
        const ctrlX = (startX + restX) / 2 + SHEET_BEND_X[i], ctrlY = Math.min(startY, overY) - 40;
        const x = (1 - k) * (1 - k) * startX + 2 * (1 - k) * k * ctrlX + k * k * restX;
        const yArc = (1 - k) * (1 - k) * startY + 2 * (1 - k) * k * ctrlY + k * k * overY;
        return (
          <div key={i} style={{position: 'absolute', left: x, top: lerp(yArc, restY, prog(t, land - dropS, dropS)),
            width: docW, height: docH, transform: `rotate(${lerp(SHEET_ROT0[i], SHEET_ROT1[i], k)}deg)`,
            transformOrigin: '50% 60%'}}>
            <FolderDoc w={docW} h={docH} band={[B.teal, B.copper, B.teal, B.copper][i]} />
          </div>
        );
      })}
      <div style={{position: 'absolute', left: 0, top: flapTop, width: W, height: H - flapTop,
        transform: `perspective(${W * 2.2}px) rotateX(${-58 * open}deg)`, transformOrigin: '50% 100%'}}>
        <svg width={W} height={H - flapTop} style={{overflow: 'visible'}}>
          <path d={`M4 22 Q4 4 22 4 H${W - 22} Q${W - 4} 4 ${W - 4} 22 V${H - flapTop - 4} H4 Z`}
            fill={B.gold} stroke={B.brown} strokeWidth={4} strokeLinejoin="round" />
          <line x1={W * 0.08} y1={30} x2={W * 0.92} y2={30} stroke={B.mutedGold} strokeWidth={4} strokeLinecap="round" />
        </svg>
      </div>
    </div>
  );
};

const LOGO_PAD = 14;                                // the white card round the logo
const LogoCard: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const w = a.w as number, h = a.h as number;
  const p = prog(t, 0, 0.5);
  return (
    <div style={{position: 'absolute', left: a.cx - w / 2 - LOGO_PAD, top: a.cy - h / 2 - LOGO_PAD + lerp(20, 0, p),
      width: w + 2 * LOGO_PAD, height: h + 2 * LOGO_PAD, opacity: p, background: '#ffffff', borderRadius: 14,
      boxShadow: '0 10px 30px rgba(0, 0, 0, 0.35)'}}>
      <Img src={staticFile(a.files.logo)} style={{position: 'absolute', left: LOGO_PAD, top: LOGO_PAD, width: w, height: h}} />
    </div>
  );
};

const LABEL_PEAK_S = 0.3;
const LABEL_PERIOD_S = 0.8;
const AvatarLabel: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const w = a.w as number, h = a.h as number;
  const b = prog(t, 0, LABEL_PEAK_S) * (0.25 + 0.75 * (0.5 + 0.5 * Math.cos((2 * Math.PI * (t - LABEL_PEAK_S)) / LABEL_PERIOD_S)));
  return <Img src={staticFile(a.files.label)} style={{position: 'absolute', left: a.cx - w / 2, top: a.cy - h / 2, width: w, height: h, opacity: b}} />;
};

const F = (f: number) => f / 30;                   // the reel's frames, in seconds
const LAND = F(22), TICK0 = F(26), TICK1 = F(40), IMPACT = F(34);
const Paper: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const wrong = a.art === 'paper_wrong';
  const dir = wrong ? -1 : 1;
  const S = a.size;
  const p = prog(t, 0, LAND);
  let kickX = 0, kickZ = 0, back = 1;
  if (wrong) {                                       // the X's blow: the sheet is knocked back and settles
    const k = t - IMPACT;
    const hit = k < 0 ? 0 : k < 0.1 ? k / 0.1 : k < 0.27 ? lerp(1, -0.4, (k - 0.1) / 0.17) : k < 0.5 ? lerp(-0.4, 0, (k - 0.27) / 0.23) : 0;
    kickX = -9 * hit;
    kickZ = 1.5 * hit;
    back = 1 - 0.09 * Math.max(0, hit);
  }
  const m = wrong ? 0 : prog(t, TICK0, TICK1 - TICK0);   // the tick written left to right
  const lift = wrong ? 1 : 1 + 0.035 * prog(t, LAND + F(19), 0.25);
  const xs = wrong ? lerp(3.2, 1, Math.min(1, Math.max(0, (t - (IMPACT - F(5))) / F(5)))) : 1;
  const xOn = wrong && t >= IMPACT - F(5);
  const k = S / 512;                                 // the reel's sizes were at a 512 px sheet
  const mk = 300 * k;
  return (
    <div style={{position: 'absolute', left: a.cx, top: a.cy, width: 0, height: 0, perspective: 1300, opacity: prog(t, 0, 0.1)}}>
      <div style={{position: 'absolute', transformStyle: 'preserve-3d',
        transform: `translate(${lerp(dir * 240, 0, p)}px, ${lerp(-380, 0, p)}px) scale(${lerp(0.16, 1, p) * back * lift}) rotateX(${lerp(40, -3, p) + kickX}deg) rotateY(${lerp(540 * dir, dir * 4, p)}deg) rotateZ(${lerp(dir * 40, dir * 5, p) + kickZ}deg)`}}>
        <Img src={staticFile(a.files.paper)} style={{position: 'absolute', left: -S / 2, top: -S / 2, width: S, height: S,
          backfaceVisibility: 'hidden', filter: 'drop-shadow(0 14px 18px rgba(0,0,0,0.35))'}} />
        <div style={{position: 'absolute', left: -162 * k, top: -214 * k, width: 324 * k, height: 428 * k, background: '#f1eee6',
          transform: 'rotateY(180deg)', backfaceVisibility: 'hidden'}} />
      </div>
      {!wrong && m > 0 && (
        <div style={{position: 'absolute', left: 68 * k - mk / 2, top: 130 * k - mk / 2, width: mk, height: mk,
          clipPath: `inset(0 ${100 - m * 100}% 0 0)`, transform: `scale(${lift})`}}>
          <Img src={staticFile(a.files.mark)} style={{width: mk, height: mk, filter: 'drop-shadow(0 8px 10px rgba(0,0,0,0.35))'}} />
        </div>
      )}
      {xOn && (
        <div style={{position: 'absolute', left: 66 * k - mk / 2, top: 148 * k - mk / 2, width: mk, height: mk,
          transform: `scale(${xs * back}) rotate(${(xs - 1) * 8}deg)`}}>
          <Img src={staticFile(a.files.mark)} style={{width: mk, height: mk, filter: 'drop-shadow(0 8px 10px rgba(0,0,0,0.4))'}} />
        </div>
      )}
    </div>
  );
};

const L = look('dark');
const SmallPanel: React.FC<{a: OpeningArtAside; t: number; children: React.ReactNode}> = ({a, t, children}) => {
  const w = a.w as number, h = a.h as number;
  const p = prog(t, 0, 0.3);
  return (
    <div style={{position: 'absolute', left: a.cx - w / 2, top: a.cy - h / 2, width: w, height: h, opacity: p,
      transform: `translateY(${(1 - p) * 16}px)`}}>
      <Panel variant="dark" style={{width: w, height: h, padding: '20px 30px', position: 'relative', overflow: 'hidden'}}>{children}</Panel>
    </div>
  );
};
// Real rows of monthlysummary.xlsx (ITH, ADK, ADK, SCE, OWB): cancelled, flights, cancelled / flights
const ROWS = [['1', '4', '0.25'], ['1', '7', '0.14'], ['2', '9', '0.22'], ['3', '10', '0.30'], ['1', '9', '0.11']]
  .map(([c, f, r]) => [`${c} ÷ ${f}`, r]);
const ROW0 = F(26), ROW_STEP = F(15);
const RowsPanel: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const w = (a.w as number) - 64;
  const size = a.fontPx ?? SIZE.dataSmall;           // the small panel beside the presenter: the house's smaller data size
  const rows = a.rows ?? ROWS, op = a.op ?? '=', split = a.split ?? 0.48;
  return (
    <SmallPanel a={a} t={t}>
      <div style={{width: w, position: 'relative'}}>
        {rows.map(([c, r], i) => {
          const at = ROW0 + i * ROW_STEP;
          const on = prog(t, at, 0.15);
          const active = on * (1 - prog(t, at + ROW_STEP, 0.2));
          const inP = prog(t, F(2 + i * 2), F(12));
          return (
            <div key={i} style={{position: 'relative', height: 70, display: 'flex', alignItems: 'center', opacity: inP,
              transform: `translateX(${lerp(-40, 0, inP)}px)`, background: rgba(L.chip, 0.28 * active), borderRadius: 10,
              boxShadow: active > 0.01 ? `inset 0 0 0 3px ${rgba(L.chip, active)}` : 'none'}}>
              <div style={{...FONT.data, fontSize: size, lineHeight: lh(size), color: L.heading, width: `${split * 100}%`,
                textAlign: 'right', whiteSpace: 'nowrap', opacity: 0.55 + 0.45 * on}}>{c}</div>
              <div style={{...FONT.data, fontSize: size, lineHeight: lh(size), color: L.body, width: `${(1 - split) * 100}%`,
                paddingLeft: 16, boxSizing: 'border-box', whiteSpace: 'nowrap', opacity: on}}>{op} {r}</div>
            </div>
          );
        })}
      </div>
    </SmallPanel>
  );
};
// The table's own values, and twelve rows mixed as a dataset is (which region each belongs to)
const REGIONS = [{name: 'Central', v: '0.4%', c: '#2FA8B8'}, {name: 'East', v: '0.43%', c: '#E4B45F'},
  {name: 'Other', v: '0.25%', c: '#C96A2B'}, {name: 'West', v: '0.22%', c: '#B4413C'}];
const MIXED = [0, 1, 2, 3, 1, 0, 3, 2, 2, 3, 0, 1];
// The last region reads about 2.9 s in: stage.OPENING_ART's min_s (5.34) is that, T7's 2 s to read it and the 0.4 s exit.
// Row vs Aggregate's first timing landed it at 5.2 s, with the exit already under way, so West never read (round 2's frames)
const SORT0 = F(20), SORT1 = F(36), GROUP0 = F(40), GROUP_STEP = F(10);
const GroupsPanel: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const w = (a.w as number) - 64;
  const RH = 78, barH = 18, gap = 4;
  const seen = [0, 0, 0, 0];
  return (
    <SmallPanel a={a} t={t}>
      <div style={{width: w, height: RH * 4, position: 'relative'}}>
        {MIXED.map((g, i) => {
          const j = seen[g]++;
          const inP = prog(t, F(2 + i), F(12));
          const sort = prog(t, SORT0 + F(j * 2), SORT1 - SORT0);
          const at = GROUP0 + g * GROUP_STEP;
          const press = prog(t, at + F(8), F(8));
          const lit = prog(t, at, F(4)) * (1 - press);
          const y0 = i * (RH * 4 - barH) / 11;
          const y1 = g * RH + (RH - (3 * barH + 2 * gap)) / 2 + j * (barH + gap);
          const y = lerp(lerp(y0, y1, sort), g * RH + 4, press);
          return (
            <div key={i} style={{position: 'absolute', left: 0, top: y, width: w, height: lerp(barH, RH - 8, press),
              borderRadius: lerp(5, 10, press), opacity: inP * (j && press >= 1 ? 0 : 1), transform: `translateX(${lerp(40, 0, inP)}px)`,
              background: REGIONS[g].c, boxShadow: lit > 0.01 ? `0 0 ${18 * lit}px ${6 * lit}px ${rgba(REGIONS[g].c, 0.7 * lit)}` : 'none'}} />
          );
        })}
        {REGIONS.map((r, g) => {
          const on = prog(t, GROUP0 + g * GROUP_STEP + F(12), F(6));
          return (
            <div key={r.name} style={{position: 'absolute', left: 4, top: g * RH + 8, width: w - 8, height: RH - 16,
              background: rgba(L.panel, 0.92 * on), borderRadius: 8, opacity: on, display: 'flex', alignItems: 'center',
              justifyContent: 'space-between', padding: '0 22px 0 18px', boxSizing: 'border-box'}}>
              <div style={{...FONT.body, fontSize: SIZE.body, lineHeight: lh(SIZE.body), color: L.body}}>{r.name}</div>
              <div style={{...FONT.data, fontSize: SIZE.data, lineHeight: lh(SIZE.data), color: L.heading}}>{r.v}</div>
            </div>
          );
        })}
      </div>
    </SmallPanel>
  );
};

const CLIP_PAD = 10;                                // the panel's rim round the clip
const ScreenClip: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  const {fps} = useVideoConfig();
  const w = a.w as number, h = a.h as number;
  const p = prog(t, 0, 0.3);                         // SmallPanel's way in
  return (
    <div style={{position: 'absolute', left: a.cx - w / 2, top: a.cy - h / 2, width: w, height: h, opacity: p,
      transform: `translateY(${(1 - p) * 16}px)`}}>
      <Panel variant="dark" style={{width: w, height: h, padding: CLIP_PAD, boxSizing: 'border-box', overflow: 'hidden'}}>
        <Sequence from={Math.round(a.t0 * fps)} layout="none">
          <OffthreadVideo src={staticFile(a.files.clip)} muted
            style={{width: '100%', height: '100%', objectFit: 'cover', display: 'block', borderRadius: 8}} />
        </Sequence>
      </Panel>
    </div>
  );
};

const PIECES: Record<OpeningArtName, React.FC<{a: OpeningArtAside; t: number}>> = {
  db_glossy: DbGlossy, cloud_storm: CloudStorm, avatar_label: AvatarLabel, paper_right: Paper, paper_wrong: Paper,
  rows_panel: RowsPanel, groups_panel: GroupsPanel, screen_clip: ScreenClip, cloud_snow: CloudSnow, plane_fly: PlaneFly,
  folder_files: FolderFiles, logo_card: LogoCard, quill_scroll: QuillScroll, tilt_chart: TiltChart,
  field_chips: FieldChips, pivot_lock: PivotLock, blender_charts: BlenderCharts, term_card: TermCard, glance_table: GlanceTable,
  bars_table: BarsTable, tj_connect_sources: TjConnectSources, tj_bar_pills: TjBarPills, tj_map_chip: TjMapChip,
  tj_dash_snap: TjDashSnap, pivot_split: PivotSplit, tj_drill_e1: TjDrillE1, tj_regions_g1: TjRegionsG1,
  tj_layers_d1: TjLayersD1, tj_box_d1: TjBoxD1, tj_taxi_i1: TjTaxiI1,
  tj_grid_h1: TjGridH1,
  tj_barinbar_bb: TjBarInBarBB,
  tj_bullets_k1: TjBulletsK1,
  tj_line_l1: TjLineL1,
  tj_area_a1: TjAreaA1,
  tj_flight_a1: TjFlightA1,
  tj_flight_b1: TjFlightB1,
  tj_flight_c1: TjFlightC1,
  tj_flight_d1: TjFlightD1,
  tj_three_bk1: TjThreeFrames,
  tj_three_ak1: TjThreeFrames,
  tj_three_e1: TjThreeFrames,
  tj_treemap_f1: TjTreemapF1,
  tj_three_g1: TjThreeFrames,
  tj_three_h1: TjThreeFrames,
  tj_three_j1: TjThreeFrames,
  tj_three_ck1: TjThreeFrames,
  tj_three_tn1: TjThreeFrames,
  tj_three_rk1: TjThreeFrames,
  tj_three_cf1: TjThreeFrames,
  tj_three_cu1: TjThreeFrames,
  tj_three_cu3: TjThreeFrames,
  tj_three_cf3: TjThreeFrames,
  tj_three_gr1: TjThreeFrames,
  tj_three_cx1: TjThreeFrames,
  tj_three_cx4: TjThreeFrames,
  tj_three_ma1: TjThreeFrames,
  tj_three_rp1: TjThreeFrames,
  tj_three_lx1: TjThreeFrames,
  tj_three_fm1: TjThreeFrames,
  tj_three_fd1: TjThreeFrames,
  tj_three_xt1: TjThreeFrames,
  tj_three_un1: TjThreeFrames,
  tj_three_rl1: TjThreeFrames,
  tj_three_jn1: TjThreeFrames,
  tj_three_bl1: TjThreeFrames,
  tj_three_hx1: TjThreeFrames,
  tj_three_bg1: TjThreeFrames,
  tj_three_pa1: TjThreeFrames,
  tj_three_sa1: TjThreeFrames,
  tj_three_nv1: TjThreeFrames,
  qs_three_sm1: TjThreeFrames,
  qs_three_fc1: TjThreeFrames,
  qs_three_sk1: TjThreeFrames,
  qs_three_cb1: TjThreeFrames,
  qs_three_br1: TjThreeFrames,
  qs_three_hm1: TjThreeFrames,
  qs_three_pb1: TjThreeFrames,
  qs_three_cd1: TjThreeFrames,
  qs_three_sp1: TjThreeFrames,
  qs_three_pf1: TjThreeFrames,
  qs_three_wf1: TjThreeFrames,
  qs_three_dt1: TjThreeFrames,
  qs_three_ms1: TjThreeFrames,
  qs_three_nd1: TjThreeFrames,
  qs_three_tm1: TjThreeFrames,
  qs_three_pi1: TjThreeFrames,
  qs_three_mp1: TjThreeFrames,
  qs_blender_mp1b: TjThreeFrames,
  qs_blender_mp1c: TjThreeFrames,
  qs_three_ul1: TjThreeFrames,
  qs_three_bu1: TjThreeFrames,
  qs_three_bb1: TjThreeFrames,
  qs_three_la1: TjThreeFrames,
  qs_three_lw1: TjThreeFrames,
  qs_three_jo1: TjThreeFrames,
  qs_three_pv1: TjThreeFrames,
  qs_three_ag1: TjThreeFrames,
  qs_three_sq1: TjThreeFrames,
  qs_three_en1: TjThreeFrames,
  qs_three_sc1: TjThreeFrames,
  qs_three_rr1: TjThreeFrames,
  qs_three_pg1: TjThreeFrames,
  qs_three_cp1: TjThreeFrames,
  qs_three_th1: TjThreeFrames,
  tj_season_s1: TjSeasonS1};

// t: seconds on the stage. The way out is the pop-ups' (AvatarStage's AsidePop): a fade and a small shrink over outS.
export const OpeningArt: React.FC<{a: OpeningArtAside; t: number}> = ({a, t}) => {
  if (t < a.t0 || t >= a.t1) {
    return null;
  }
  const o = a.outS > 0 ? prog(t, a.t1 - a.outS, a.outS) : 0;
  const u = t - a.t0;
  return (
    <div style={{position: 'absolute', left: 0, top: 0, width: 1920, height: 1080, opacity: 1 - o,
      transform: `scale(${1 - 0.08 * o})`, transformOrigin: `${a.cx}px ${a.cy}px`}}>
      {React.createElement(PIECES[a.art] ?? AvatarLabel, {a, t: u})}
    </div>
  );
};
