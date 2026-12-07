# Video rules: one rulebook for every video

The standing rules for GiddyUp Data's narrated screen-recording tutorials, in two layers (R201):

- **Part 1, the rules:** what the viewer must get. They hold for any course and any software, recorded so that the
  pointer, zoom, marks and captions are added in the edit (X5), and name no tool, app or person. Their numbers are
  the viewer's (7:1 contrast, 56 px overlay text, 2 s of silence).
- **Part 2, the house defaults:** how this house meets each rule today: the style numbers, colours, fonts and
  effects, the tools, the setting that holds each value, who reviews, and the checks. A course made with other tools
  keeps Part 1 and replaces Part 2.

Every builder brief, every visual review and every check before an export reads this file (R188). Each rule gives
the decisions behind it (R numbers in AIDrivenVideo's `RULES.md`, where the editor's words and the moment that
prompted each one are recorded) and how it is checked:

- **auto**: a program measures it (the checks are listed in Part 2);
- **review**: the independent reviewer's look at the round's stills before the editor sees it (V2);
- **editor**: the reviewing editor's own review.

A new preference from the reviewing editor becomes an R number in `RULES.md` and a line here: the rule in Part 1, its
number or tool in Part 2. "The house default" in a rule means Part 2's row with the same id. Pixel sizes are for a
1920x1080 frame; scale them for other output sizes.

## Start here (an agent starting a task)

1. **Read Part 1 whole, every task, before you plan, write or check anything.** Every rule holds for every video unless it says otherwise, and a rule outside your stage's section can still bind your work: a camera rule limits where a mark goes, a caption rule limits where an overlay goes, a words rule decides what a card says. The letters only say where a rule was first filed. Section 2 is grouped by subject; sections 4 to 8 by what is on screen.
2. **Then read Part 2:** "Who and what" whole (who builds, reviews and voices, and with what, and what each may not do), then the rows of every rule your work applies, whatever its stage (a rule's "house default" is the row with its id): "Defaults by rule" gives the value a rule's "house default" means and the setting that holds it; "The checks" says what a program measures, where it runs, and what is still "to build".
3. **Find your stage's rules:** from `D:/Videos/AIDrivenVideo`, `python tools/rules_index.py` regenerates `VIDEO_RULES.index.yaml` from this file: each rule's stage (script, take, edit, captions, overlays, stage, sound, review), the other stages that need it, and how it is checked. `python tools/rules_checklist.py <stage> exercises/<ex>/steps_full.json` writes that stage's checklist: the rules no program measures, each in full, with every spoken line, for a fresh reviewer to answer rule by rule (V2). Both are aids to Part 1, never a substitute for reading it.
4. **Reading a rule:** the bold sentence names the rule; every sentence after it binds as fully, with its own conditions, exceptions and further requirements (a later decision added to a rule is not a detail of its bold). The italic tail gives its R numbers and how it is checked: *auto* (a program; "to build" or "not built" means no program checks it yet, so you check it yourself), *review* (the independent reviewer, V2; "the second reader" is W11's), *editor* (the reviewing editor), *David* (by ear, or his pick where the rule says so). An R number points to the reviewing editor's own words (David's, in this house: Part 2's "Who and what"), and the moment that prompted them, in `D:/Videos/AIDrivenVideo/RULES.md`. There, look up the R numbers your task touches, any a rule leaves you unsure of, and every entry for the video at hand (tagged `[video: <exercise>]` or `[approval]`, or naming it): a video's own calls override the general rule for that video (R424, R476); an `[approval]` holds only until it is done or a later entry lifts it (R273). In this house an agent also reads `D:/Videos/AIDrivenVideo/CREATE_A_VIDEO.md` and its thread's handoff (R424).
5. **When rules pull different ways,** the orders in F1 (screen space), K1 (the camera's shot), C2 and C3 (where a caption goes) decide. Where two rules conflict and no order decides, the decision that names the other and says which stands on the point settles it (R665 for R510's minute: "Amends X6 and R510 ("about once a minute")", "even if that leaves the presenter away more than a minute"); naming a rule settles only what the decision says of it; where neither decision names the other and says which stands on the point, a later decision doesn't override an earlier one on its own: ask the editor, and say in the review file which you followed (V6, R476). A call the editor makes about one video is generalised first (V6; R273, R476): the general rule it is an instance of goes here, with its check, and only the value, or the video's own override, lives in that video's data (its steps, settings and calls file; `[video: ...]` in `RULES.md`), never as a rule here; the few older per-video values still in this book stay as they are; a call of pure taste has no general rule and stays in the video's data only (R273). A check is waived only where this book names the waiver, with the reason (most often the step's `lint`, `marks_ok` or another `*_ok`).
6. **Old ids:** a rule merged into another keeps its id as a pointer under "Merged ids" at the end of Part 1, so an old citation lands. An id is never reused.
7. **Say what you read:** a job's first status line names what it read, for example "read VIDEO_RULES Start here and Part 1 whole; Part 2 rows and checks for edit and captions; checklist: script".

# Part 1: the rules

## 1. Sound

- **S1 Loudness.** The finished mix sits near -14 LUFS integrated, true peak at most -1 dBTP. One shared gain raises
  the voice and every sound effect together, so their approved balance holds, and loudness is set once, never again
  at export. *R177. auto.*
- **S2 Clicks and pops are removed from every narration clip before the edit,** without damaging the speech. *R103.
  auto.*
- **S3 No double breaths.** Two inhales within about 1.5 s with no speech between lose the earlier one (muted, the
  words untouched). Single breaths stay. *R181. auto.*
- **S4 No dead air.** Lines follow each other with a short gap (house default); a gap runs longer, up to 2 s,
  only while something worth watching happens on screen; heard silence passes up to 2.15 s, the ceiling (R623): over sped-up typing too, and over a card
  or a time-lapse (T2), which carries narration or the sound of the work. A part boundary pauses a little longer
  (house default). The hand-over from the main body into the outro ("Let's recap.") is a part boundary too, under
  the same ceiling. Close a gap with a clause in the narration, not silence. An unvoiced action past the ceiling plays
  faster, up to about 2x with no speed label, and past that gets a few words over it. *R25, R82, R350, R473. auto.*
- **S5 A beat where the narration changes mode.** Where a line switches between explaining and instructing, the voice
  pauses a little longer than its own sentence pause (house default) and the picture holds; the beat falls in the
  silence after a word, never inside a breath. *R62, R181. auto.*
- **S6 A spoken pause before an on-screen label,** so the viewer hears that it names one; the caption keeps the
  normal text. *R26. auto.*
- **S7 No sentence runs on into the next.** Every sentence end gets the narrator's natural pause; a short final word
  or an unusual name never makes two sentences run together. *R31. auto.*
- **S8 A quiet click sound on each demonstrated mouse click** (house level), none on drawing a mark or releasing it.
  *R137, R168. auto.*
- **S9 Every overlay has its sound cue,** matched to what happens (a pop, a flip, a whoosh under a chapter card); a
  list ticks once per item as it appears. *R158. auto (by construction: the overlay round's sound pass and the
  stage's sound cues); review (that the sound fits).*
- **S10 Music under the logo outro plays at about the voice before it, in stereo,** true peak at most -1 dBTP, measured
  in the mix the editing program itself plays, not on the files. *R204. auto.*
- **S11 The video ends in silence:** the closing music fades out completely before the last frame. *R321. auto.*
- **S12 A voice line plays whole and clean: never cut short,** and never with a click or glitch before its first word,
  a drop-out inside it or a line said twice; it says its own line's words, no other (R312: "and type dev." voiced as
  "Under username"). Every recorded clip plays to its end; where its time is too short, the footage holds or the next
  line waits. The voice is measured on the final's own audio, and a click, glitch, drop-out or repeat found there
  stops the round; videos already passed aren't re-rendered for it (R572). *R312, R415, R572. auto (the clip's own
  words: `pipeline.narration.clipwords`, run by the narration build, R312; the plan's played part against the clip's
  length, unless the dropped tail is silence; the clip's own end, for a file the voice engine returned already cut
  off: `voice_tail`; R572's click, drop-out and repeat: `pipeline.edit.r572` in the round's precheck and on the
  final's sound, and the final's audio gate before its picture).*
- **S13 A voice edit point never sits at a word's end:** a trim, a beat's split or two butted lines land in the
  silence after the last word, clear of its decay, with a short fade; an edit on a word's tail pops and can eat the
  word. *R418 (with R103, R181). auto (S12's check: the edit against the last word's aligned end and the level there).*
- **S14 A sentence split across two lines keeps a sentence's pace:** where one line ends mid-sentence (on a comma, a
  colon, a semicolon, a dash or no stop at all) and the next finishes it, the silence between them is about a comma's
  pause (house default), not S4's ceiling. Close a longer wait by shortening the screen's wait in the footage, by
  starting the next line's first words during it (what the line names still said after its mark), or by ending the
  sentence at the step. A line that continues the previous line's sentence is voiced as a sentence of its own: what
  the voice is given ends the first on a full stop, so the engine never says the earlier line's words again at the
  next one's head (the doubled "I'll open Border"; R585). *R502, R585. auto (`checks.check_mid_sentence`: the line
  check and the overlay precheck; R585's full stop for a line that continues the last one's sentence: built
  (`pipeline.narration.build.as_previous`, the neighbouring line sent ending on a full stop, job V2); a repeated head, caught after voicing: the
  clip-words check and R572's, S12); review (R585: each line that continues a sentence, heard at its head and its
  neighbour's end).*
- **S15 A change of subject gets a beat:** where the next line turns to a new subject, a pause of a beat (house
  default) up to S4's ceiling falls before it, the last mark still up, so the viewer hears that something different
  starts and has time to take in what was just marked. *R540. auto (`subject_beat`, on the lines the script marks as a
  new subject); the script checklist (where does the subject change?).*

## 2. Words (the narration)

### How a line is spoken

- **W1 The demonstrator's voice.** First person for what the narrator does ("I'll click"), "we" and "let's" for the
  plan, "you" for what the viewer sees or does on their own; complete plain sentences, short (house default), written
  for the ear. *R29, R66. review; editor.*
- **W27 A line says what it's doing in a full sentence, and a few examples say they aren't the whole list:** "Let's make
  one more point before closing this video.", not "One more."; "April, August, December, etc." (spoken "et cetera").
  Every spoken line is a complete sentence: no bare phrase ("Back to the regions."), no list after a colon standing in
  for the steps ("Connect to Data, Microsoft Excel, and then MonthlySummary"), no place words tacked onto a sentence's
  end. *R370, R508. review (the script stage's checklist, R512: `tools/rules_checklist.py`); auto (the script lint's
  fragment check, W27, a warning before voicing).*
- **W32 A spoken line has no commas where the speech runs on:** a short alternative or aside inside a sentence ("on
  time or early") isn't set off by commas, because the voice pauses at every comma. Keep a comma where a speaker would
  breathe ("On average,"). *R410. review (the script lint's ", or <one to three words>," flag: built, `pipeline.narration.comma_lint`, listed, job Q1); David (by ear).*
- **W30 A question the narration asks itself is voiced as a question,** stressed, with a longer beat before its answer.
  *R382. review; David (by ear).*
- **W12 A definition gets its own sentence,** never tucked mid-sentence ("I'll select Amazon S3. S3 is Amazon's cloud
  storage for files."). *R256. review.*
- **W31 A function or field name gets a short spoken pause in two places:** after one that starts a sentence ("sumOver
  - adds"), and before the verb after one that ends a sentence's subject ("Numbers like Flights - are measures"); the
  caption keeps normal punctuation (W9). *R383, R487. review (the second reader); David (by ear).*
- **W8 No em dashes** (nor a spaced en dash or double hyphen standing in for one) in anything the viewer reads or
  hears. Interface text quoted exactly as the screen shows it is the one exception (W2). *R93. auto.*
- **W9 What the viewer reads and what the voice is given are kept apart:** captions and scripts use normal spelling;
  respellings and pause marks given to the voice never reach the captions. A full stop inside a respelled name ("B.
  Dashboard Actions") isn't a sentence's end anywhere a rule counts sentences (the captions, the beats and pauses, a
  mark's hold, the voice's own sentences), and a respelled term never spans a real sentence's end (R587). *R31, R587.
  auto.*

### Saying names aloud

- **W25 The pronunciation file.** A word the voice could say two ways gets a spoken spelling (read: "reed"; also lead,
  live, close, record, present), for every voice, and the place goes to David to check by ear; every present-tense
  "read" gets "reed" before it's voiced, not only after a voice misreads it, and the captions keep "read". A hyphen in
  a name we type is spoken "dash" ("C dash Calcs"); a name the product makes by joining words with a hyphen is said as
  the words ("Uploaded-MonthlySummary": "Uploaded Monthly Summary"); a case where "hyphen" reads better is decided
  when it comes up. A name is read as a viewer would say it (R573): any other symbol in it is read as words, never as
  the symbol's name ("Tree 2 / from Area" is said "Tree 2 from Area", not "slash"); an abbreviation's dash is said ("L
  A C dash A", W41, W68). A term the series' own file sets (`pronunciation_common.json`: IATA's IPA) is said that one
  way in every video of the series: an exercise's own file never respells it, since a respelling read as plain text
  comes out differently line to line (R616). A title with a colon that a line says is voiced straight through, as one
  name, while a colon after a lead-in ("Here's a hint:") stays a pause. *R338, R359, R389, R436, R438, R573, R616.
  auto (the narration build stops on a two-way word that no entry spells, pipeline.narration.respell.TWO_WAY, and on
  an exercise entry that respells a series term, `respell.series_conflicts`); review (the pronunciation file); David
  (by ear).*
- **W41 A name on screen is voiced as one name, and an abbreviation on screen letter by letter unless the editor gives
  it a spoken word:** no pause inside a name ("Group by well", "Values well", "Color well", "sumOver": each one name;
  any name of several words), so nothing sounds strange to a native speaker: a hyphenated spelling for the voice, a
  re-voice, or a cut of the gap, measured on the voice file (W53, R653). An abbreviation the product shows on screen
  is said letter by letter ("AGG" is "A, G, G", never "ag"; "LAC-A" and "LAC-W" are "L A C dash A" and "L A C dash W",
  the dash said, and LAC alone "L A C", never "lack", R666; first expanded, W68), at a normal spelling pace with no
  long silence between the letters: the pronunciation file spells it for the voice (W25), and the gaps are measured on
  the voiced line. An abbreviation the reviewing editor gives a spoken word is said as that word, one word, its
  caption keeping the letters (TMIN as "tee-min" in Tableau Journey 2's module 04, R617). *R551, R617, R653, R666.
  auto (a gap between a name's words, over the house value, is listed: `checks_r643` name_gap), built for a
  one-word name voiced as two ("sumOver" said "sum over"): `pipeline.narration.name_split`, listed, job Q1; review (the pronunciation file; the line's gaps, measured);
  David (by ear).*
- **W68 An abbreviation is expanded the first time a video says it,** in the product's own words ("level-aware
  calculation, aggregate"), then said as W41 says: letters with any dash ("L A C dash A"), or the word the editor gave
  it (TMIN). With W41. *R674, R666. review (the script checklist, the fact check).*
- **W17 A product with a common short name is said in full once, at its first mention, then by its short name**
  ("PostgreSQL" once, then "Postgres"). The screen and the graphics keep what they show; the captions follow the
  voice. *R316. review (the second reader).*

### What a line says about the screen

- **W2 Announce, act, confirm.** A click line says where (relative to something already seen), what (the exact
  on-screen label) and, the first time, why. The order: any words the click depends on are heard and any text it
  depends on is read; then the label's name; then the click, a short beat after the name starts (house default); then
  a short clause confirms the result as it appears, never before the click that causes it: a sentence that announces a
  result ("... opens", "... appears") starts after its click (R625, B7). It applies to a line that names a click
  target: a line said briefly because the step was taught before (W13) is marked so in the steps file and skips this
  check. A row in a list (a saved analysis in the list of analyses) is clicked as a list option is (P6): the line says
  its whole name, a short beat, then the click, then the words that confirm the result; W2's click a short beat after
  the name starts stays for other targets (R640). A small change, such as a menu opening or a toggle, counts as a
  click's result in every take (R583, R675). A click's result is never placed before the click's logged action, and
  where the take's log can be late (the takes Part 2's W2 row names), and only there, it is looked for from a frame or
  two before that action (R582, R675; its slack in Part 2's W2 row). *R23, R24, R28, R128, R172, R341, R582, R583,
  R625, R640, R675. auto (`result_lead`; a click on a saved item's row before its whole name and the beat:
  `round_lints.r639_r640`, a precheck stop, listed on a passed video, waived by the step's `lint`; R583's small change
  on by default for every take, and R582's slack only in the takes whose log can be late: by construction,
  `plan.result_pacing`, R675); review (R583: a click whose result is a menu opening or a toggle, its confirming words
  against the stills where the result shows).*
- **W3 Only what the viewer can see, and readable at that moment.** Nothing narrated from a log alone; nothing already
  gone ("I could answer each question" after the form closed); text behind a cut-off tab or scrolled out of a box
  isn't on screen. A desktop take's line about what the screen will show ("until each number fits") is checked on the rehearsal's stills before the take (R625, D20). *R75, R78, R81, R625. auto; review.*
- **W16 A true sentence can still mislead.** Say what is so on the screen at that moment, not a cause the video
  doesn't teach: "the Value field starts blank", not "the Value field is flights" when it opens reading "Select
  field". Where a line does name a setting or a default (W35 says when), say what it is, not why: "Connection type
  stays at Public network, the default.", not "Our database accepts connections from the internet". A line about the
  screen is checked against the screen: a state "not selected" when it is selected and only its label hidden is wrong
  (R573). *R307, R308, R573. review (the second reader).*
- **W36 Something new on screen is named by its on-screen name,** not "one", "it" or "this" ("Note that the Flights
  Dashboard is currently empty.", not "Here's an empty one."); later mentions may be brief (W13). So is something
  saved earlier that a line opens: "In the list that appears, I'll click C dash Calcs", not "our analysis" or "the
  analysis from earlier": the name the viewer sees in the list, spoken as the series speaks it (W25), with the mark on
  its row, in every video made after the decision and each one still before the editor's review; an item's own name on
  screen isn't a video's name (W34) (R639). *R480, R639. the second reader; for a saved item's row, a measured check
  too (`pipeline/narration/saved_names.py` before voicing, the script lint, and `round_lints.r639_r640` in the
  precheck, listed on a passed video, waived by the step's `lint`).*
- **W14 A result is named in words a learner without data training can't mistake:** right after a join, "there's our
  visualization", not "our pivot table"; its type can come after. *R293. review.*
- **W28 Copies of one field on screen are "the first (second ...) instance of <field>",** never "the second flights".
  *R373. review.*
- **W47 An analysis with one sheet "opens on its single existing sheet"**, never "on its one sheet" (the clone voices it confusingly). *R646. review; H4's grep (2026-12-03).*
- **W35 A dialog kept at its defaults is passed in a few words** ("We'll accept the defaults here and click Create."):
  the defaults aren't named or marked, even where the manual says to leave one selected. W16 holds where a line does
  name a default. *R444. review.*
- **W22 A line that fills in a field says plainly what is typed,** not the field in other words. A value that isn't secret may be said
  where its spelling or case matters; a password or a server address never is. *R344. review.*
- **W40 A step done only for the video is said with how it's done,** or left silent and played fast: never "I'll zoom
  in" without the how ("I'll hold Control and press plus three times"). Where the step changes what the viewer sees,
  it is done where its effect shows (the text zoom after the formula is typed, so the text visibly grows). A key that
  a step with no line of its own presses, where a line names that key, is said within a second of the press, in the
  line playing then or the one next to it ("End" was said 4 s early; R588, R675); a step done only for the video may
  still be left silent and played fast (above, R550), and G40's later zoom presses stay card and sound only (R555). A
  step only an author takes (as against a viewer of the finished work) is said to be the author's: on a dashboard, an
  author's Alt+click (Option+click on a Mac) on a Show/Hide button is for the author, and a viewer just clicks (R574).
  *R550, R574, R588, R675. review (the script checklist; the edit's stills for R588's timing); auto: a silent step's
  key that a line names, said within a second of its press: `pipeline.edit.checks_r675` key_said, listed (it needs the
  run's log and the lines' word timing; it reads the key's name, in the forms `key_pattern` knows, in the line playing
  at the press and the line either side, so a key named only further off isn't measured; R588, R675).*
- **W60 A line that refers back to something shown earlier brings it back on screen** (the setting, or the part of the JSON with it). *R662. review (the script checklist).*
- **W15 A spoken word never sounds like something else in the item the line is about** (too beside "(2)", for beside
  "4", some beside "Sum"); elsewhere on screen doesn't count. *R303. auto; review.*
- **W54 A visual whose measure a parameter switches shows the choice in its title** (the parameter in the title), in the exercise and the manual. *R654. review (the manual and script).*

### Words and their meanings

- **W38 One word, one meaning: the product's own terms, never a word the product uses for something else.** In
  Tableau, measure, dimension and member, not "number" and "groups" (a group is a Tableau feature); a term a beginner
  may not know is defined once (W12, W13). A word that names a feature of the product (join, filter, group, parameter,
  action) is used only for that feature: a field added to a visual "is added to" it, never "joins" it ("join" is two
  datasets joined): say "is added to the pivot table", or name the well it lands in and show it (W62, R664). A word
  keeps one meaning in a video: where a word names one thing ("table" for the data's tables), the narration never uses
  it for another, and the view built from the tables is "the visual". A word an earlier video of the course used for
  something else ("relationship") is told apart in a few words where it comes back, and a warning the software raises
  is read as the screen shows it (W43; R618, R625, D16). *R488, R618, R625, R664. the second reader; the docs checker;
  review (the script checklist); a listing of every line with "join", "joins" or "joined" outside a step about joining
  datasets, in the script lint (`pipeline/narration/join_lint.py`).*
- **W46 A file is named by its type, and a setting by where it's made:** in Quick Sight the uploaded file is an "Excel workbook" (a "CSV file"), never a bare "workbook" (Tableau's word), the thing made from it a "dataset", and a field's type is "set as a date in SPICE", not in the file. Lines, cards, captions and intro art alike. *R647. review (the script checklist, W3); H4's grep (2026-12-03).*
- **W61 What the viewer pastes is named for what it is** (JSON, not "code", except the screen's own word); JSON voiced as clip 4 of the audition ("jay-SAWN" in the voice text; David confirmed it by ear on 2026-12-04). *R663. review (the script checklist).*

### Facts

- **W10 Every fact is checked against the product's documentation before it is voiced:** each claim in the script
  and in every overlay (how the software behaves, its limits, the names of its parts, definitions, what the data
  means) has a verdict and a source. On behaviour the documentation wins; on what the interface looks like the screen
  wins; a claim neither covers is reworded to what the screen shows. The product as it is now wins over the user
  guide's legacy pages and earlier recordings, which can describe an old screen (Quick Sight's data preparation once
  took aggregate fields; now it takes only row-level ones). Code is explained as it works: each function named as a
  function and each field as a field, each argument's job as the product's reference defines it, the reference cited;
  where a reviewer's reading differs, the reference wins and goes back to him with its line. *R253, R348, R358. review
  (before voicing: the fact check).*
- **W11 A second reader who didn't write the script** checks every line against the data and the screen before it is
  voiced: data read wrong (highs vs lows, days vs nights), counts the viewer needs ("only one table"), anything named
  before it is on screen, sentences hard to follow by ear, and W13 to W16, W34 and W35. *R254. review (before
  voicing).*
- **W67 What a video says about the product is true even at a high level;** a behaviour with exceptions says so in a
  phrase; "the user guide" is never bare (the course manual, and for anyone without it, AWS's Quick Sight user guide).
  *R671. review (the fact check, the script checklist).*
- **W4 A result that can differ from run to run is one possibility.** When the video shows software whose output
  isn't fixed (an AI assistant, a live data feed, a sampled query), its output is framed as this run's ("In this
  case, ..."). *R76. review.*
- **W18 When the data shows something viewers will recognise, the narration names it** (a chart's spring 2020 low is
  the COVID drop), with its source checked like any fact (W10). Common knowledge like this is named even though the
  video doesn't teach it: W16's "not a cause the video doesn't teach" doesn't apply (R455: "the pandemic year"). Such an event is named once, with its source, and never as a cause the source doesn't give (R625, D14).
  *R319, R455, R625. review (the second reader).*
- **W42 A concept the video touches but doesn't teach gets one line saying so, and where to learn more** ("To know
  more about data densification, ask your favourite chatbot or search engine; it's beyond the scope of this
  course"). *R611. review.*
- **W45 Prepared data whose making the viewer can't see gets a line on where it came from, and is shown:** the tool that made it, what it holds and the column a later step matches on, with a picture of it in that tool, so the later step is a match-up the viewer has seen. Goes past W42's line and pointer (a hexagon map's shapefile, shown in QGIS with its State Abbr column). *R622. review (the script checklist).*
- **W29 Another way to a result already taught says what it can do that the earlier way can't,** briefly in the intro and
  where the result shows, checked against the product's reference. *R381. review.*

### Cards and pictures a line needs

- **W44 What a line names or explains gets a card or a picture in these four cases (other rules add more: W60, G33,
  G41),** each on its own terms:
  - files a line names that the screen doesn't show get a card listing them: which one the screen shows, and that the
    others are there and needed (a shapefile's .shp listed in the dialog; its .dbf, .shx and .prj not listed, still
    needed) (R621);
  - steps the voice counts off ("First ... Then ... And ...") get a card listing them, or a fade to a graphic of them
    where that reads better (W49, R652);
  - an explanation over several sentences gets a card that follows the words (a function's syntax, a formula keyword,
    two ideas side by side): each part shown as it is said, the card fading when the explanation ends (W65, R670);
  - a kind or state the line names that the take doesn't show gets a picture on screen; two kinds named together each
    get one, with a line from each name on the card to its picture; a state the take never shows gets a picture made
    for it, by a short retake or a temporary change to a dataset if need be, and the script is reworked round it (W56,
    R658).
  *R621, R652, R658, R670. review (the script checklist, W3).*
- **W57 Map art uses real outlines** from boundary data (Census, Natural Earth), never hand-simplified shapes. *R659. review (the art review).*

### The episode

- **W6 The episode frame:** promise, why it matters, roadmap, the switch from talk to doing ("So, let's get
  started."), the walk-through, "Let's recap." mirroring the roadmap, then the call to action (house wording and
  footage, X7), left out of a video the reviewing editor doesn't want it in. It opens at the promise ("In this video,
  ..."), with no greeting, and the intro's last line is the main body's first sentence (X7). The talk before the
  roadmap sentence runs at least the house length, so the series card, the avatar label and the opening pop-ups each
  get their time (X7, G23, G29). An intro with opening art pauses before its roadmap sentence (house length), so the
  finished art holds while nothing is said; where the art's last beat lands on the sentence before, one short added
  sentence comes first (R497). One recap. *R30, R68, R203, R205, R234, R257, R270, R448, R497. editor; the script lint
  for the frame's words and the intro's length, from the voiced words (warns).*
- **W7 Attention grabbers at a steady rate** (house default: a guide for the overlay plan, not a count to meet; each
  piece must earn its place, G1), each tied to what is being said, none leaning on a
  cultural reference; humour is one kind, carried by an overlay or a short motion graphic. A stretch of about 10 s
  with nothing new on screen, the opening included, gets small pop-ups on what the line names. *R129, R138, R294.
  review; editor.*
- **W13 Said in full once, then briefly.** Within a course, in the manual's order, a step or idea gets the full walk
  the first time, in that video or an earlier one; every time after, the line says what we're doing or just the goal
  ("Let's name the analysis C-Calcs."), and the camera closes in where it happens instead of a mark on each control
  (P1's exemption). The same within a video: "I'll click in the box" for the first field, then "I'll enter ..." or
  just the value. Past a course's first level, a routine step is named with its result, not how it's done, and the demo
  uses the quickest way ("I'll add a sheet and rename it Postgres", with a double-click on the tab). Videos before Row
  vs Aggregate keep their full walks and aren't reworked. *R292, R323, R341. review (the second reader).*
- **W34 A video stands alone:** as far as it can, it names no earlier or later video, says nothing of what a later one
  covers ("we'll cover it later") unless that video is already made, and then only as "a later video in this playlist"
  (R673), names not its place in the course ("The Addendum's first chart"), and has no talk tied to a live class
  ("your instructor", "class key"). What it starts from that was made before (a dataset, an analysis) is called
  something made earlier, not named by the video that made it ("That leaves one dataset, which was uploaded earlier
  from the monthly summary file."). Standing alone is about what a video names: a step taught in an earlier video is
  still said briefly (W13). Finished videos aren't reworked for what this paragraph asks (R443). Two more parts of it:
  - every line is one a viewer of this video alone can follow: plain words, the thing named rather than "it", no
    closing line leaning on ideas the video didn't teach (W58, R660);
  - its other exception, the series playlist: what a video builds on from earlier videos is said near its start, at a
    high level, pointing to the series playlist, never a video's name (W55, R657); and a step that needs a setup from
    an earlier video says so and points to the playlist, never the video's name ("We set up Navigate to Details in an
    earlier video. Check out the Quick Sight Journey 2 playlist to review it.") (W48, R649). Each such line gets a
    YouTube card (W66).
  *R12, R30, R257, R443, R649, R657, R660, R673. review (the script checklist).*
- **W39 The first mouse button or modifier key a course needs names its Mac equivalent once** ("holding the Ctrl
  key, or Command on a Mac"), in the course's first video that needs it; later videos don't say it ("I'll right-click
  the YEAR pill."), and the card (G33) shows both as the reminder. *R525, R538. review (the script checklist).*
- **W26 An exercise's extra credit is a short last part that shows the goal, not the steps.** It follows its own
  "Extra credit" card. Its first line is the goal, in the manual's terms ("Your goal is to find ..."), with no "Here's
  the goal" before it. A picture of the finished result goes with it where the manual has one, or where one can be made
  off camera without giving the answer away, or the screen itself, with what gives the answer away kept out; what the
  manual's task asks the viewer to notice is pointed out on it. Then at most one hint, which points to one place, where to explore, boxed
  on the card's picture as it's named (the section's header, not a setting in it), and leaves the rest to the viewer:
  not what to change there, not the clicks that open it. Never a step-by-step walk. Then the outro. *R361, R411, R437.
  review.*
- **W50 The recap claims only what the video did:** "we discussed" what was only talked about, "we saw" what was shown. *R655. review (the script checklist).*
- **W66 Each line that points to the playlist or an earlier video gets a YouTube card** (up to 5 a video), timed when the top right corner is clear; listed in `youtube_cards.json`, added in Studio after the private upload. *R669. review (the upload checklist).*

## 3. Captions

- **C1 Burned in and high visibility:** plain text on an opaque box, at least 7:1 (G6), at the house size, and
  kept as text in the edit until the final renders (and as titles in a Premiere project, when one is asked for). The look (font, size, colours, padding, corners) is the house
  default. Captions follow this rule alone, not the graphics' type rules (G3, G11). *R52, R102,
  R126, R192. auto.*
- **C2 A caption never covers what its line is about,** for the whole line: what it names, marks, is about to click,
  or what changes on screen, read ahead: a menu, submenu, dialog or tooltip that opens while the caption is up counts
  from the caption's first frame, so the caption starts where it won't be in the way. This holds for what is pointed
  at or drawn, and for the dialog being talked about, even when the part under discussion is itself clear: keeping the
  caption close to it comes second, and a caption may run three or four lines to fit a free corner; where no spot is
  free, partly covering a dialog is accepted. A click target's mark outranks the dialog it sits in: a caption never
  covers the mark or the target, and where no spot is wholly free the caption takes the spot that clears every mark
  and target and covers least of the dialog (narrower wraps and a split tried first), never one over the mark (R629).
  A caption never covers text of the shot's subject (what the line is about), measured on the caption's own box
  against the words under it, and is placed again when a dialog opens under it (or, where the house turns it on, one
  that opened in the pause before it and is still up as it starts); it may cover text the line isn't about (R625,
  C11). Nor does a caption cover a panel the step works in while there is room elsewhere: it moves (bottom centre, the
  screen's centre) or wraps taller and narrower first (W51, R650). A caption that can't fit between two things it must
  not cover (a chart's two axes) is split into two shorter cues at a natural break, each on two lines, narrow enough
  to sit between them. *R53, R157, R182, R477, R521, R557, R625, R629, R650. auto (the read-ahead over the caption's
  whole span: built, `checks.check_caption_read_ahead`, R477 (2026-11-06); the caption-over check, built, R521; every click target against every caption up in the second
  before its click, silent steps' clicks too: `round_lints.r629_targets`, a stop, listed on a passed video; a panel
  the step works in: `checks_r643` panel_caption, R650); review (the read-ahead: a menu, dialog or tooltip that opens
  while a caption is up, on the round's stills).*
- **C3 Bottom centre unless something that stays there is in the way;** the pointer passing through for a moment
  (house default) doesn't move it, unless that passage is the action the line is about. Off centre a caption moves to
  another of the house's fixed spots and wraps narrower (house default). Where the caption rules pull different ways,
  a cue's spot is chosen in this order: never over what its line is about, the avatar, its oval or card, or an
  overlay (C2, C7, G15); the stage's own spots (C7); away from the pointer's work when it works near the bottom-centre
  spot (C8); the last cue's spot (C4); bottom centre. A pin the planner refuses (the editor's corner for a line, or a step's preferred spot) is reported with what it would have covered (R625, C12). Under F1. *R53, R59, R133, R174, R413, R521, R532, R625. auto.*
- **C4 A caption keeps the side of the one before it** unless its place there would cover what matters. *R174.
  auto; review.*
- **C5 A caption appears as its first word is spoken;** cues never overlap. A cue runs to at most two lines unless the
  width of its spot forces more (a side spot's narrower wrap, C2, C3; R593). Its line length is a guideline, not a
  limit (house default), except in a spot whose width an edge fixes, where a cue is split until it wraps inside. No
  line but a cue's last ends on "a", "an" or "the" (02-C's "region and airline. A", 2026-11-07). *R54, R59, R85, R535,
  R593. auto (the article: on the stage's captions; the main body's not checked yet; the two lines: the caption
  planner).*
- **C6 Captions sit above every overlay.** *R155. auto (by construction: the timeline puts the caption tracks above the
  overlay tracks, and the edit draws captions after overlays).*
- **C7 A caption never covers the avatar** (the presenter on screen) **or its box:** it keeps clear of the
  picture-in-picture oval (X6) and of the avatar beside a card (X7); while the avatar is full frame, in the intro too,
  captions sit on the clear side, off the avatar (a short tail joins the cue before it); only where no other spot
  works may a caption sit over the shirt, logo included, never the face; for the sentence the avatar label (G23)
  starts on they sit middle left; while it is beside a card, they sit on the card's side. Through the
  call to action they sit middle left (R235). *R213, R231, R232, R235, R332, R554. auto (the stage's
  and the box placement's checks); review.*
- **C8 A caption sits away from the pointer's work:** while the pointer works near where the caption would sit (a menu,
  a well, a header row; house distance), the caption goes to the bottom corner farthest from it (bottom right when the
  work is on the left or in the middle), not beside or over the action, even where that spot would be workable.
  *R413. review (the planner's choice, to build); auto (the check against the pointer's track: built,
  `pipeline.edit.checks_designed` pointer_caption, listed, job Q1).*

## 4. Pointing things out

- **P1 What a line tells the viewer to find, look at or click is pointed out** within that sentence: a mark or a
  highlight, even while an overlay is up (an overlay explains, a mark points; the overlay keeps clear of the marked
  area, R255). Panes and options count. These need no mark of their own: a landmark that only helps find something
  else ("next to monthlysummary, I'll click the pencil icon"), a well's or pane's label included when it's named only
  as where something lands ("it lands in Group by": the chip that landed gets the mark); text while it is being typed;
  a value read out where the viewer is already looking ("East is the busiest"); words spoken over a full-screen card
  or picture (the picture gets its own marks, P17); a repeat's choices (T10); a step said briefly because it was
  taught before, where the camera's close-in stands for the mark (W13); a product, service or idea named in an
  explanation, not as a place on screen ("Amazon S3 is ..."). Any other name left unmarked needs a stated reason. A
  result that lands or appears in another place ("It goes in Columns", a new step on the canvas, a note that opens) is
  pointed out as it is named. What a line names on a new page or in a new dialog is pointed out too: the page's
  heading ("the My stuff page opens"), the dialog's question ("a box asks for a data source"); framing a dialog whole
  doesn't point out what is named inside it. Nothing is marked a second time. A mark still about the thing the next
  line clicks stays up through the camera's moves until that click, as its mark, fading as the pointer heads off to
  click; the clicking step draws none of its own (R499). Things named together share one mark when they sit together
  and the mark frames little else; when one mark would frame mostly something else (the resize handles at a box's
  corners), each gets a small mark of its own at the same moment (P13); otherwise each gets its mark in turn (P5). A
  field a line drags is marked as its name is said, the mark gone as the pointer picks it up, when the drag stands
  alone; a run (the same action on two or more items back to back, such as fields added to a hierarchy one after
  another) gets no mark per item. A line that reads part of a formula marks that part as it is read (the line or lines
  it names), and nothing the line doesn't name is marked (a keyword such as END, a link beside the editor) (R608). A
  selection whose only sign is subtle (a container's blue outline) is said in a line and made to stand out (a pulse,
  arrows round it, or the highlighter), so the viewer ties the sign to its meaning (R606). *R75, R124, R171, R186,
  R199, R255, R282, R306, R341, R342, R361, R374, R499, R511, R606, R608, R625, R643. auto (every "click X" line has a
  mark on X or a recorded reason, R625's B5, `click_mark`; the named check; of the kinds above beyond the first three, a
  repeat's choices, a step said briefly while the camera is closed in and words over a full-screen card or picture:
  built from the steps file and the overlay round (`checks_r643.exempt`, waived with the reason, job Q1); a value read
  where the viewer already looks and a product named in an explanation: waived per step today, to build; a box drawn twice at once or in one step: `mark_dup`; the same
  box marked again in the next line, for its click: `pipeline.edit.checks_r675` mark_again, listed (R499); a thing on
  screen the line names with no mark on it while it is said stops the round, R643: `checks_r643` named_mark, waived by
  the step's `lint` or a `not_pointed` phrase); review.*
- **P2 A region gets the highlighter, a control a rectangle or an arrow.** The highlighter dims everything but a large
  region (a pane, a list, both sides of a dialog); next to an overlay graphic use a rectangle instead, since the dim
  would darken the graphic, unless the overlay sits above the dim (P12). A spotlight never marks a dark area, or a number on one: the dim barely changes a dark fill, so the lit area doesn't stand out; an arrow marks it (R619). *R142, R159, R184, R309, R339, R619. review; auto (`spot_contrast`, R619).*
- **P3 Rectangle or arrow, by what reads best:** an arrow for a small target (an icon, a radio button, a caret, or a
  card with its own outline), a rectangle for a labelled control, a row or a card (a pane gets P2's highlighter).
  A box
  whose stroke would run through text moves a little to clear it where a small move can (a stroke through a neighbouring row or label of the same kind, an MDY box through MY, stops before the round, R625's A2); a box that would cover the
  mark it is about becomes an arrow whose tip touches the mark (R522). *R121, R309, R522. auto; review.*
- **P4 A mark frames the whole thing it names** (the whole tab, button or row, with a small margin), never just the
  words inside it, nor part of its label ("Prov" of State/Province) or part of a chart the view cuts off. A box on a
  list, rows or bars covers all of them that the line names (not the axis), unless something that must stay clear
  would be covered (R520). It goes round what the viewer's eye goes to, the visible part of the thing: the whole text
  of a title or tab, a chart's visible area, a filter's visible words, never a fragment of it and never its empty
  space (R567; for a tab, R84's whole tab, icon to close button, still holds, as above: a box round it encloses the
  tab's whole text, and its icon and close button aren't empty space), its line never crossing that text (R522); where
  a handle or small click target gets a box (P3 gives most small targets an arrow, P13 a handle its small square), it
  is boxed where the click lands (R567). And it shows whole on screen: its whole outline inside the frame with a
  margin while it shows; where the camera is too close for that, the camera eases out, and the box hugs the thing
  (W59, R661). *R84, R478, R479, R520, R522, R567, R661. auto (the whole label and the whole object inside the box and
  the view: tightened, built, `checks.check_mark_frames` and `check_mark_objects`, R478, R479 (2026-11-06); the box-cover check, built, R520; R567's box: `pipeline.edit.r567` box_cover, and a
  box on empty space beside its target, the only empty space it catches; a mark the camera shows less than whole
  stops, one within about 12 px of the frame's edge is listed: `checks_r643` mark_edge, R661); review (R567: the box
  round what the eye goes to).*
- **P5 The look:** one accent colour, no fill, and one name at a time: when a sentence names things that can't share
  one mark, the earlier mark releases at the next name (small things named together are one name, P13). Two kinds. Drawn marks look drawn by hand with a pen as they
  appear: slightly rounded corners, an open chevron arrowhead. Overview marks are square-cornered rectangles and a
  solid arrow that fade in and out. The pointer, click ring and drawn marks grow with the zoom. Colours, strokes and
  sizes are house defaults; the wide stroke goes only on a magnified inset, never on the screen or a picture of it
  (R522). *R46, R48, R51, R171, R522. auto.*
- **P6 A click target's mark** is drawn during the lead-in and finished at the target's name; the click follows in
  W2's order; the mark holds long enough to be seen (house minimum). It comes before the pointer reaches its target, a
  hover that opens a submenu included, and before a drag's press as before a click: draw, then click or drag (R567,
  R592). Where the lead-in is shorter than the drawing, the mark starts with its own line and is released just after
  the name. A mark on an option in a list or menu is whole before its click, since the click closes the list (R625,
  B6), and whole long enough to be seen there: at least 1.1 s before the click (house value), the footage held on the
  frame before the click where the line is too short, and the voice given the same pause after the option's name
  (R630). A click's ring and its target's mark end when the window, list or menu the click closed goes: never over the
  next page (R625, B4). *R49, R128, R172, R287, R567, R592, R625, R630. auto (`ring_close`, `list_mark`,
  `mark_timing`; the box whole before the click or press: `pipeline.edit.r567` box_order; before the pointer arrives,
  and before a hover that opens a submenu: `pipeline.edit.checks_r675` box_early, listed, R592); review (R567, R592:
  the round's stills at the pointer's arrival).*
- **P7 Any other mark holds until its area has been discussed:** by default the end of the sentence that names it,
  never shorter than the house minimum, unless P5 releases it for the next name. A highlight, which means any mark, is
  gone, its fade ended, by the first word of the next line that names something else (R594, R675). Where a mark can't
  both stay up its floor (the house minimum, T7's hold) and be gone by then, the floor wins and the mark stays a
  moment into the next line (R675); S14's pace and P1's and P12's timing to the word still hold. *R50, R594, R675.
  auto (the house minimum: `pipeline.edit.checks` mark_timing; R594's fade ended by the first word of the next line
  whose step marks or clicks something outside the mark's box, an overrun the floor forces being no fault:
  `pipeline.edit.checks_r675` mark_gone, listed, with the marks checks; a line that names something else in words only
  isn't measured); review (R594: the round's stills at each line's first word).*
- **P8 An overview arrow comes to rest only on what the narration names;** travelling on, it keeps moving until it
  has faded. *R63. auto.*
- **P9 Text the viewer must read is shown whole:** where the screen cuts it off (a long entry in a scrolling box, a
  reply in a narrow panel), an overlay shows it and the highlights go on the overlay. *R77. review.*
- **P10 The pointer is hidden while nobody drives the screen** (software working on its own: an AI's live work, a
  build, a long query), except for approvals, which show as normal clicks. *R47. auto.*
- **P11 On a held frame the pointer holds still,** except to draw a mark there (its approach, drawing and retreat);
  its move to the next target starts once the live picture resumes. *R322. auto.*
- **P12 Inside a marked region, what the line names next is lit with the spotlight dim, one at a time,** as each word is
  said (the field wells, then Group by, then Value). An overlay on screen stays above the dim; if it can't, the parts
  get rectangles (P2). Only for parts named in the region's line or the next. *R339. review.*
- **P13 Small things named together each get a small mark of their own** (each resize handle a small square), at the
  same moment, not one mark around what holds them. *R342. auto (by construction: the marks' `together` groups);
  review.*
- **P14 The drawn pointer never jumps and never hurries.** A cut or a speed-up of the footage doesn't carry over to it; a mark
  that isn't drawn leaves no path behind; a move too fast for its distance sets off earlier and still lands on its click.
  A repeat's sped-up rest (T9) is exempt. *R352. auto (`pointer_pace`; `pointer_jump`: moves that overlap in time).*
- **P15 A mark that ties two parts of a formula together grows from the first to the second:** a small mark on the first
  (a delimiter), then one drawn from its corner across both as the second (the position) is named. *R360. review.*
- **P16 A mark on what an action just put on screen waits until it has landed and held about a second;** its approach
  starts after the action's move ends, and when the line is too short the action starts earlier, not the mark dropped.
  *R372. review; auto (a mark too close after a drop: built, `pipeline.edit.checks_designed` drop_mark, listed, job
  Q1).*
- **P17 A picture of a screen gets the marks the screen would:** an arrow to what the line tells the viewer to open, a box
  round what it names, drawn on the picture in the edit's mark look on their words, one at a time. *R376. review.*
- **P18 The pointer draws every box it marks:** at the box's starting corner as the draw begins, moving with the drawing edge to the far corner, then leaving; one pointer only, never a box drawing itself while the pointer is elsewhere. *R547. auto (by construction: the marks' draw path; the measured check: built, `pipeline.edit.checks_designed` draw_path, listed, job Q1); review.*
- **P19 A double-click is drawn as a double-click:** two quick rings at the click point (the second about 0.22 s
  after the first), not one, for a step whose action has `clicks: 2`; the line may also say "double-click", but the
  picture alone must read as one. *R548. auto (by construction: the plan tags the click with its count and the
  cursor layer draws a ring for each); review (a still on each ring, in the round's own frames).*
- **P20 The drawn pointer parks beside, never on, a label the line names,** after every drop and click, so the name stays readable; through lines that only read the screen it parks off what they read, or is hidden (a step says which). *R625 (B8). auto (`pointer_rest`; a step's `pointer_park` parks or hides the pointer); review.*

## 5. Timing and cuts

- **T1 Short waits are cut or sped up, never shown.** A wait under the long-wait threshold (house default) that would
  leave more than S4's ceiling before the next line is cut (the default) or sped up. Playback is otherwise 1.0x, and
  sped-up footage carries no speed label. Longer waits follow T2. *R35, R37. auto.*
- **T2 Long waits** (at or over the long-wait threshold) are time-lapsed to a few seconds; very long ones get a short card
  saying what is happening and about how long, then a time-lapse (lengths: house defaults); S4 still holds over them.
  Kept at 1x even inside a wait: a prompt that asks for a decision (a permission prompt) and chosen error-then-fix
  moments. *R39. auto.*
- **T3 Hard cuts inside a section;** a dissolve only at a section boundary (house length). The one exception inside a
  section: a cut that skips software's working time (house threshold) gets the house time-skip transition, so the
  viewer knows time has passed; and a repeat group's dissolve to its finished state (T9). *R34, R83, R90, R105, R304. auto.*
- **T4 A cut never interrupts the narration's audio;** picture cuts may fall under a line that keeps playing. *R38.
  auto.*
- **T5 Freeze-holds are normal;** only a long one is flagged. Where a step needs more screen time than the take
  gives (a setup that must stay up through its line), the edit holds a frame and moves every later cut out; no
  re-take for it (R605). *R36, R605. auto.*
- **T6 An overlay item lands on its word, never before,** and says what its sentence says, at that sentence's level;
  it appears on the first word of what it sums up. T7's wait is the one exception. *R80. auto; review.*
- **T7 An overlay's last part stays up long enough to read:** at least 2 s, plus about 0.3 s a word past five words,
  before its exit. If that runs into the next overlay, the next waits up to 1 s past its word; anything longer flags
  both. Any animation, overlay or mark, holds its finished state 1 to 2 s before it leaves (house value from the
  current animations' median); its exit may overlap the next move (R603). *R185, R603. auto (the hold: built,
  `pipeline.edit.checks_designed_overlays` finished_hold, listed, job Q1);
  review (R603: the finished state's hold before an exit, on the round's stills).*
- **T8 Nothing arrives while a click ring or a mark is being drawn,** and no mark is drawn while a click's ring shows:
  a click target's mark is whole before its click, and any other waits until the ring has gone. *R51, R166, R291.
  auto.*
- **T9 Repeated steps are shown once, then summarised.** Three or more items that get the same steps: the first is
  shown and said in full; a line says what's left and what each gets; the rest plays sped up (short, with no speed
  label, T1) or dissolves to the finished state (long), ending on that state. Two items: "... and similarly, X
  again." Items that each get a different value aren't repeats. Its choices play at 1x (T10). *R304, R374. auto.*
- **T10 In a repeat, each choice (a click, a menu pick, a setting) plays at real speed and is said briefly,** without
  marks; only the pointer's travel between choices plays faster. Brief lines are still whole sentences ("I'll click the
  three dots.", "Under Show as, I'll choose Percent."), never fragments. A repeated routine of several clicks (select,
  Rename, type, Enter) is said as a whole in one or two short sentences, not a line a click, and the shot that framed
  it the first time holds through it (no zoom in for each click). *R374, R387, R517. review (not built in the plan's
  speed-up); the plan's S4 warning keeps its silent clicks under 2 s; auto (a choice played faster than real speed:
  built, `pipeline.edit.checks_designed` repeat_speed, listed, job Q1).*

## Screen space: the principle over sections 6 to 8

- **F1 The frame's space goes to what the viewer must read now.** Everything is as large as its room allows; no card
  or frame keeps an empty band that something on screen could use. Where the picture, camera and graphics rules pull
  different ways, this order holds: (1) never cover what the line is about (G13); (2) readable on a phone (K7, K11);
  (3) use the space (this rule); (4) close to what is being discussed (G14); (5) a calm camera (K6). The rules about
  size sit under it, each keeping its own floor, each with a space measure beside it (Part 2, F1):
  - a card's picture, the opening art and the outro's finished product: G36 (the card's largest empty band);
  - overlay pictures and panels: G3 (bigger reads better, within the room), G28 (a panel fits its text), G34 (an aside
    big enough to read): the picture's scale against the largest that fits its free area;
  - the presenter's stage: X7, with the opening art on the larger right side where it needs the room (R528): the
    roadmap and recap cards' fill;
  - the camera: K7 and K11 (the phone floor; the app's own bigger text first, R469): the subject's share of the frame
    at rest against what the floor needs;
  - captions: C3 (three or four lines into a free corner rather than over what matters, R521).
  *R532. auto (`pipeline.edit.space`: the card's band and the picture's scale; the stage cards' fill and the camera's
  share listed, worst first, in the line check and each review file); review (the checklist asks "where is space
  wasted?").*

## 6. Picture

- **X1 A recording flaw that gets in the viewer's way is corrected in the edit,** not retaken: a correction layer
  shows the same place from a clean frame. A flaw in nobody's way stays. Retakes are a last resort, only when the
  recorded action itself is wrong or missing. A re-take of older steps leaves the old take's gestures out: each line
  anchors on its click in the new take, never on a gesture kept from the old one (R581). *R20, R173, R581. review;
  editor.*
- **X13 Colours picked on screen follow the manual's pictures, and never put red with green on one view**
  (colour-blind viewers); a chart may stay in its default colour. *R609. review.*
- **X2 Typed text that flickers is shown whole:** where an autofill preview or anything else makes it blink, the
  typing is dropped and the text appears complete. Typing stays the default where it shows clean. *R173, R183.
  auto.*
- **X3 Private details are blurred:** account names for the whole video, other findings as the reviewing editor
  decides. A password box that shows only the browser's dots isn't blurred. Each blur is its own entry in the edit
  (and its own layer in a Premiere project), never baked into the recording. *R56, R116, R127, R290. auto; editor.*
- **X4 A clean screen.** Only the take's own windows and tabs show, with toolbar extras, sidebars, notifications and
  prompts hidden; no personal account's name, picture or saved details on screen; one pointer, never a stray second
  one: on a desktop app's take, wherever the app shows the hidden real mouse (a lit menu item, a hover), the drawn
  pointer is on it. An Open or Browse dialog in a take opens on the course's own folder, its path typed, never on a folder of the producer's (R625, D18). *R7, R14, R15, R16, R113, R330, R625. auto (`pointer_real` on a desktop take); editor.*
- **X5 Pointer, zoom, marks and captions are added in the edit,** never baked into the recording. *R17. auto.*
- **X6 The presenter's box never covers what matters and never slides.** In picture-in-picture the avatar sits in a
  soft oval in a clear corner, kept a little in from the frame's edges so none of it is cut off (size and inset: house
  default); it moves only by fading out and fading in at another spot, and fades out to voice only while no spot is
  clear. It fades out just after a stay's last word, before the avatar's idle mouth moves in the silence, and the face
  never shifts in the box where one render hands over to another. Each stay shows at least 5 s (counted as the editor
  counts it: Part 2's X6 row), or the oval isn't shown, except the presenter's two carried stays, on from the
  full-screen intro and into the outro, which keep about 4 s (R493's cap; R675). A shorter stay is lengthened where
  its corner stays clear: at its start first, and at its end (past its last word, against the fade just after the last
  word above, R299) only where starting earlier can't reach 5 s; else it is dropped (no corner clear that long), even
  if that leaves the presenter away more than a minute, since a short stay is worse than a late one (W63, R665, R675).
  On a rebuild of a video the editor passed, the presenter-placement stops (R665's on a short stay, and A3's two,
  R625: a main body with no stay, below, and a stay over a camera move with the page's accent under the oval's ring,
  Part 2's placement row) are listed, not stops: a passed video isn't re-opened for what the editor accepted, as
  R643's stops are listed there (R675; other decisions state their own passed-video exceptions: R520, R572, R630).
  Within that, the presenter comes back at least about once a minute: a voice-only stretch in the main body has a
  house ceiling. Where no corner stays clear for at least the house's shortest stay, no oval is placed there, and the
  video's tracker row says so: the oval never moves onto content to meet the ceiling. Before any render, each stay is
  tested against the camera's moves under it, and a main body with no stay at all stops then, not in the final's mix
  check (R625, A3). *R220, R222, R224, R231, R299, R493, R510, R565, R625, R665, R675. auto (the placement's own
  check; the oval scan's hand-overs; the ceiling: `pip.fill_gaps`; before any render, the precheck's corner check; the
  5 s stay: `pipeline.edit.pip` lengthens or drops a shorter one, and the pip step's check, the stage precheck and the
  final's placement check stop on one, R665; the two carried stays' 4 s: `pip.stay_floor_f`, R675; on a passed video
  `pip.run_passed` lists it, and A3's two stops, instead, R675; the tracker line for a stretch whose corner is clear 4
  s but not a whole stay: built, `pip.precheck_corners` after `r665_fix`, job V2; a short stay grown at its start
  first, its end only where that can't reach 5 s (R675): where R299's fade is what leaves it short, the case R675
  names, by `pip.quiet_tails` (R299's end kept, the start earlier, and the end later only by what the earlier start
  can't reach, always before the stay's old end, through `pip.r665_grow`; where it can't start earlier at all, or the
  stay across the voice only before it (not the intro's carried one) is itself under its floor, whether or not
  `pip.r665_fix` then lengthens that one into the stretch (R675 (2)'s start-first order gives way there; keeping the
  stretch only where `r665_fix` uses it: to build; Part 2's X6 row says when), and for the intro's carried stay, it
  keeps its start and ends at its floor, past the fade), and for a stay something else left short by `pip.r665_fix`,
  the guard; tests `tests/test_pip_r675.py`); review.*
- **X7 The presenter's stage at the start and the end.** Where the left third is too cramped for the opening art,
  the avatar may shrink to the lower left and the art take the larger right side (R528). Full frame over a still background; while a card is up (the
  roadmap, the recap) the avatar moves aside and scales down beside the card (house layout), and the card stays as it
  is and is never covered. The avatar's last line at the start is the main body's first sentence. Where the avatar goes on
  through the main body, it gets there by one zoom down from the stage into the box (X6), with no dissolve and no gap,
  and the end mirrors it: the box grows back into the stage. The call to action shows the house's own subscribe
  animation and web address, placed as the house places them (house default). Under F1: the roadmap and recap cards
  fill their room, and the outro's finished-product picture fills the recap card's (G36), showing the main exercise's
  result, not the extra credit's. *R205, R208, R220, R231, R232, R528, R532, R539. auto (C7's check; the cards' fill, `pipeline.edit.space`); review.*
- **X8 Typed text never jumps from part of a word to the whole of it:** where a box scrolls as it fills, as where it
  flickers (X2), the typing is dropped and the text appears whole; the line over it frames what comes next too, so the
  camera's next move is a short one. *R407. review; auto (built: `pipeline.edit.checks_designed` type_scroll, listed,
  job Q1).*
- **X9 What the lines point at is on screen, even if the take has to change the screen for it:** a visual too narrow
  for what its lines name (a pivot's later columns behind its own scroll bar) is widened in the take by dragging its
  edge, with a line saying why. The video may show a step the manual doesn't have when the screen needs it, and says
  why; the manual stays as it is. A click that opens a page (a link or URL action) is followed by the page it opens:
  the real browser in the take where the software allows it, otherwise a picture of that page shown over the screen
  (R574); a take never opens a page in a personal browser on camera (the machine's default browser, with its owner's
  profile and tabs, which a URL action may open): that page is a picture card (R591; the house's case: Part 2's X9
  row). Any picture card standing in for a window the take didn't record (a page, a native dialog, another app's
  window) comes up as the click's ring goes (T8's ring and K10's hold, R651; the house's time in Part 2's X9 row),
  neither over the ring nor later, measured on its first visible frame: R574's "as the click lands" and R589's 0.5 s
  give way to the ring, and R589's case, a card 2 s late, is still a fault (R589, R675). *R118, R463, R574, R589,
  R591, R675. review (the mapping; a stand-in card's first visible frame, on the final's own frames); auto (R591: the
  take's preflight, `pipeline.preflight.foreign_check`, no other window over the capture monitor before the take; a
  page a click opens during the take: to build; a stand-in card's first visible frame as the click's ring goes: timed
  by `plan.stand_in_cards`, listed by `pipeline.edit.checks_r675` card_ring (on the plan's times, with the overlay
  round's layers), for a card whose overlay entry names its click's step in `stands_in` (none yet: a card without it
  stays on its word, unchecked; a stand-in card's overlay entry given `stands_in`: to build; one left without it found:
  built, `pipeline.edit.checks_designed` stands_in, listed, job Q1)).*
- **X10 The avatar's face never jumps while it is held still on screen:** a one-frame jump in a render (its own snap
  in a silence) or a change of render or engine falls inside a move (the zoom into the oval, the grow back, a fade),
  where the motion hides it. *R501 (with X6's hand-overs, R299). auto (`pipeline.edit.face_jumps` in the stage and the
  final: the zoom moved to cover a jump, any other on a held shot a stop); review.*
- **X11 The picture never goes black inside the video** (a dropped stretch of frames, 05-A's 3 s). *R558. auto
  (`pipeline.edit.r558`: the round's MP4 outside the first frames and the logo outro; the recording's black
  that the plan shows, in the precheck).*
- **X12 What a scroll brings into view comes with its scroll:** the scroll is a step of its own with a line, never a hidden jump between two pictures. *R625 (D15). review (the mapping).*

## 7. Camera

- **K1 One resting zoom, chosen so the interface text is comfortable to read** (house default, per app); zoom changes
  are rare and have a reason the learner can see; pan rather than zoom. Zoom in further for a tight spot, or for small
  text the viewer must read or watch being typed (house maximum). A close zoom holds while the line is still about
  what it frames, rather than zooming out and back. A box wider than the zoomed view keeps the zoom and is panned to
  the part being named; zoom further out, to full frame if needed, only for something that reads whole there and that
  the line talks about as a whole. A move too far to pan goes out to the rest zoom, holds and goes back in: R345
  stands beside K6's one move (R675). Where the camera rules pull different ways, the shot is chosen in this order:
  (1) what the line is about is in frame, inside title-safe (K3, K5, K12, K13); (2) text the line names, clicks or
  asks the viewer to read reaches the phone floor (K7, K11); (3) a dialog or page the line is about is a new shot,
  whole if (2) still holds, else its top and the part being worked in (K14); (4) otherwise the rest zoom, panning from
  one thing to the next; (5) a closed-in shot holds while the line stays on what it frames (K11). No whiplash: a quick
  zoom out and back in near the same spot, or a zoom in that goes straight back out, becomes one shot or a pan; (2)
  still wins, and within it the camera takes the gentlest path (out only as far as a result needs, a pan and a zoom as
  one move, an icon with no text zoomed only enough to be seen); nor a run of zooms that keeps changing direction
  (house limit). A pan too far to slide (R345) and a zoom out and straight back in (R509) stop before the round
  renders, not only listed (R625, A2). *R42, R125, R156, R197, R281, R295, R310, R345, R357, R450, R509, R625, R675.
  auto (`camera_churn` for the run of zooms; the precheck); review.*
- **K2 Full frame while a navigation's address or new page matters,** then zoom in at once on the coming work; zoom
  out on the cut at a click that opens a new tab or window. A page that loads inside the same tab keeps the zoom,
  unless the line is about the new page or its address: a page load alone is no reason to zoom out and back. Zoomed
  in, the frame starts below the browser's own bars (its tabs and address) unless a line is about them.
  *R40, R41, R44, R269, R281. auto.*
- **K3 What the narration refers to sits inside title-safe, whole:** 5% of the frame in from the sides and the top,
  and clear of the caption band at the bottom (house default). A dialog the lines treat as a whole is framed as K14
  says. A target at the recording's own edge is exempt from the margin: the camera can't go past the recording.
  *R123, R125, R450. auto.*
- **K4 Text being read is lifted clear of the frame's edge** (zoom in and pan up). *R172. auto; review.*
- **K5 When an action changes something, the viewer sees everything it changes** (a guideline: a minor change in a
  corner may stay off screen). While settings change an object, the settings and the object (or its values) stay in
  one held framing for the whole section where both stay readable, the take placing the object so that one framing
  holds both (a floating container dragged only just onto the dashboard, beside its pane; R569); where they can't, the
  camera stays in on the settings and, once they're done, zooms out and points out what changed (a judgment call,
  R602). *R157, R569, R602. review.*
- **K6 Few camera moves, each decisive and linear:** clearly a pan or a zoom, or holding still; no small floating move
  on its own (house threshold); a moment of easing into and out of a real move is fine. A drawn pointer keeps its
  eased motion. Two zooms the same way with under a second's rest between them are one zoom (house threshold). The
  camera goes from one framing to the next in one move at one speed: no pan then a zoom, no zoom out and back in, no
  slow start then a fast finish, no detour out and back (R569, which amends K6 and R524); a move too far to pan still
  goes out to the rest zoom, holds and goes back in (K1, R345), and every other change of view is one move (R675).
  Less movement is better: mark and click before the camera moves, and don't move when both fit (W64, R667):
  - a click's target stays in view until the viewer has seen it chosen (K10);
  - a click target's mark (a box on it, R667's case) is drawn and the click made before any camera move away from it,
    a pan or a zoom (K16);
  - a title and the thing under it (a panel's title and its formula) stay in one view when both fit at a readable
    size, with no pan between them (K12);
  - the camera zooms out before an arrow or box is drawn, never while (K16);
  - showing where a field landed (a well and the visual) is one gentle move, not a bounce (K15).
  *R45, R302, R345, R537, R569, R667, R675. auto (`zoom_stutter`; R569's one move: `pipeline.edit.r569` in the
  precheck, which doesn't count R345's out, hold and back in (`camera.too_far`, R675), the planner's
  `camera.one_move`; R667's listings with the marks checks, a mark drawn while the camera moves, a camera move before
  a click's mark and ring are whole, a pan between a title and what is under it when both fit:
  `pipeline.edit.checks_r667`, listed; the planner's own part in `camera.py`: built for a mark's drawing and a click's
  ring, `camera.draws_kept`, `rings_from_box` and `rings_kept`, each wait kept only where it adds no precheck stop, job
  Q1; a title and what is under it, the title pan: to build); review (R667: on the round's
  stills, each click target's mark drawn and its click made before the camera moves away, and no move where both
  fit).*
- **K7 What a line names, clicks or reads reaches the phone floor** in the frame (OCR's text box), on every video
  and at the camera's rest too: a name the line says, a control it clicks, a value it reads out, typed text, a setting
  to copy, code or a formula it asks the viewer to look at (one number, Part 2). K1's rest zoom is chosen for it, and the
  camera pans, going wider only where the line is about the whole (a whole dialog or page, a chart read as a whole);
  under the house's on-screen minimum it isn't on screen at all (W3). A landmark named only to say where something
  lands (P1) is exempt. An icon or symbol a line names or marks reaches the floor too: it has no OCR box, so its size is measured from what is drawn inside its mark's box (R620). A mark around small text, one added in the edit included, comes with the zoom that makes the
  text readable on a phone (S3's "34" on the legend: 2.33x), and the captions move off what the zoom shows. A bigger
  page while recording or a closer camera gets it there, the app's own bigger text first where it has a setting for
  it, since the camera's zoom softens what it enlarges (R469); a take already recorded isn't reshot for it. A shot closed in for this holds its zoom: it
  pans, and doesn't ease out to hold more (a dialog that opens is a new shot, K14, not an ease-out). Where the camera
  can't get there because something else must stay in frame, an overlay repeats the text at that size. Under F1.
  *R81, R198, R202, R283, R336, R340, R357, R469, R532, R565, R620. auto; review.*
- **K8 An action whose end no zoom can keep inside title-safe plays at full frame,** rather than being retaken (X1):
  a drag that ends at the recording's edge, or a visual too big to be both readable (K7) and inside title-safe (K3)
  where the line names no part of it too small to read at full frame. Captions still keep off what the line is about
  (C2). *R173, R274. auto.*
- **K9 A value named while zoomed keeps its row and column labels in frame;** where the zoom that makes the value
  readable cuts a label off, a small tag beside the value names it, and the zoom stays where the value reads best.
  *R275, R643. auto (`checks.check_values_listed`, listed; R643's round precheck stop on a value missing from the
  step's `values`: built, `pipeline.edit.checks_designed` k9_precheck, listed on a passed video, waived by the step's
  `lint` ("K9"), job Q1); review (R643: each value a
  line reads while zoomed, against the step's `values`, until the stop is built).*
- **K10 The camera, the pointer and the picture hold while a click's ring shows:** the camera never moves then: a move
  that follows what a click opened waits for the ring to go, and a move that brings the click into view ends before
  the click; the camera holds from the click target's mark's draw until the ring's full time after the click has
  passed (house value), even where the drawn ring ends early with what the click closed (P6), a zoom out after an OK
  included (R586). Where a mark an earlier line drew is held for this click (P1, R499), it stays up while the camera
  zooms in to its target, and the camera holds still from when it arrives there through the click and the ring's full
  time after (R675). The pointer, too, holds on the click until its ring has gone, so the viewer sees the click; on a
  finished take, the picture holds after the click (a held frame, no reshoot) (W52, R651). *R301, R499, R586, R651,
  R675. auto (by construction: `camera.wait_for_rings`, R651's wait on by default, which keeps moves out of a click's
  ring; R586's hold from the mark's draw to the click: listed by `checks_r667` click_move, from a drawn box's draw (an
  arrow or a highlight on the target counted from the click only); where R499's zoom in runs, the hold counted from
  the camera's arrival, by the same check (R675); the planner's own part, K6: built, `camera.rings_from_box` and `rings_kept`, job Q1; the camera's wait keeps the
  ring's full time where B4 ends the drawn ring early; the camera check; a click whose picture moves on before its
  ring has gone is listed: `checks_r643` click_hold); review (R586: the round's stills from a click's mark's draw, or
  the camera's arrival where R499's zoom runs, to its click, until the planner holds it).*
- **K12 A name and what it names stay in frame together** while they are being filled in: a calculated field's name and its
  formula share one shot, so the viewer doesn't forget which field the code belongs to. *R353. auto.*
- **K13 What's clicked is framed with its name:** a field's three dots, a well's chip, a menu's button: the shot shows
  the name of what's acted on beside the control, even when the same name is on screen elsewhere. *R408. auto (the named
  check, looking inside the clicked control's own box: built, `pipeline.edit.checks_designed` name_beside, listed, job
  Q1); review.*
- **K14 A dialog's top matters more than its bottom.** A dialog a line is about is shown whole when it stays readable on
  a phone (K11); when it can't be, the shot keeps the dialog's top (its title) and the part being worked in, and lets the
  bottom go. *R450. auto (the camera's planner, `pipeline.edit.dialogs`, where an exercise sets `zoom.dialogs:
  "auto"`: a dialog found from the take's shade; whole when its text, framed whole, is at least the house dialog
  floor, else its title and the part worked in; review.*
- **K15 A drop lands before the camera moves, the camera pauses after it, and a zoom goes once:** the viewer sees a
  dragged item land on its shelf before any pan or zoom; after a drop the camera holds a moment (house default) before
  it zooms in, even if that adds a little space between words; one zoom goes straight to its target, never in and then
  a little back out. A drag whose drop shows nothing where it lands (it opens a dialog) gets an arrow that tracks with
  the pointer to the drop; an arrow at a drop target is drawn as the pointer reaches it (R568, R607). A drag's arrow is up at least its own minimum time (house default), and a drag whose drop opens a dialog always has its drop arrow (R625, B9). The body's last
  camera move is one zoom out to the whole finished view, and nothing moves after it (R610). *R509, R524, R568, R607,
  R610, R625. auto (`zoom_back`, `drop_hold`, `drag_arrow`); review.*
- **K16 A drawn mark is seen at rest before the camera moves on:** the camera holds still while a mark is drawn and
  for a moment after its draw ends (house default) before it zooms or pans away; where that would cut the mark short,
  the mark is drawn earlier in its line, or the next line waits. A mark is in view from its first stroke to its
  release: never drawn while the camera is still bringing it into view, never panned off before its hold ends (R604).
  *R540, R604. auto (`mark_then_move`); review.*
- **K17 A camera move runs smooth from start to end:** no skip of a few frames inside a zoom or pan (a jump is a
  defect, not a style). *R558. auto (`pipeline.edit.r558`: the MP4 inside each camera
  move; the plan's snaps off a cut, in the precheck; the planner turns a snap into one move, `camera.no_snaps`);
  review.*
- **K18 A held shot's edges carry no cut text or stray border:** where the camera holds still, no word is cut by the frame's edge and no strip of a neighbouring pane's border runs along it; the shot pans or widens a little to clear it. A held shot is the camera's still framing, not every frame (R625, C10). *R625. auto (`edge_cut`: listed; whether it stops is the reviewing editor's call); review.*

## 8. Graphics (overlays)

### Does it earn its place?

- **G1 It says something the screen doesn't already say clearly;** no overlay over a highlight of the interface's
  own labels. *R165. review.*
- **G2 A picture before words.** If a graphic can say it without text, it does; a text chip is fine where no picture
  can. *R165, R168. review.*

### Size (a phone held sideways)

- **G3 Body and label text at least 56 px, headings 60, data (monospace) text at least 52, nothing under 48 px;**
  icons at least 64 px; a labelled diagram or chart at least 480 px wide or 360 px tall; strokes at least 4 px.
  Bigger reads better, within the frame's room. Where the room can't hold these floors (an opening picture beside
  the full-frame avatar), a lower house floor applies and the picture says less rather than shrinking further.
  Captions are C1's, not this rule's. These are font sizes at
  1920x1080; K7 and K11 measure OCR's box round a word on screen, a different scale (a 48 px letter has capitals about
  34 px tall). Under F1. *R161, R166, R458, R532. auto.*
- **G4 Keep proportions;** a chart or picture squeezed to fit looks stretched. *R166. review.*
- **G5 Text stays inside its panel;** no letter hangs off the background. *R166. review.*
- **G36 A card's picture uses the card's space** (F1's card case: the opening art, the outro's finished product): the
  subject as large as the card allows, with no empty band across the card wider than the house limit; a piece may run
  partly off the card's edge as it moves in; where two layouts are possible, the one that fills the card wins. The
  recap card's finished product is the main exercise's result, never the extra credit's. *R532, R539. auto
  (`pipeline.edit.space card` on the piece's held frame); review.*

### Contrast and background

- **G6 All text at least 7:1 against what is right behind it** (WCAG's enhanced level), measured. *R79, R179.
  auto.*
  Exempt: the house's own logo, its web-address write-on and the subscribe animation's "Thanks for Watching!", which
  keep their own colours (house default; R232, R235).
- **G7 An overlay that informs sits on an opaque panel.** Nothing see-through behind text, numbers, a diagram or any
  element inside it (at 96% the screen showed through and muted text fell under 7:1); see-through is for cut-out
  props and drop-ins only. *R164, R179, R194. auto; review.*
- **G8 A panel contrasts with what it sits on:** dark on a light screen, light on a dark one. *R140. auto.*
- **G37 The marks a picture is about stand out from what is right behind them, by at least 3:1** (WCAG 1.4.11; text
  keeps G6's 7:1): on a dark card or on gray bars, mid and dark grays fail; the accent colour (P5's) or a light tone
  instead, even where the software's own chart uses other colours. *R533. auto (`pipeline.edit.space marks`: the key
  marks, on the piece's held frame); review.*
- **G39 A colour that carries meaning means what the viewer expects:** a fall or a loss in red or orange, a rise or a
  gain in green, never a colour that says nothing there (a fall shown in yellow). It still stands out from what is
  behind it (G37); where a card's colour can't carry the expected colour, the card's colour is looked at too
  (variations for the reviewing editor to pick from). *R543. review.*

### Colour and type

- **G9 The palette passes 7:1;** the accent colour (P5's) is for shapes only (marks, ticks, pins,
  outlines, the chosen option's rectangle), never text. *R51, R180. auto.*
- **G10 Different kinds of text get different colours,** such as a setting's name against its value. *R166. review.*
- **G11 Fonts by role:** one sans-serif for headings and body, a handwritten face for a word list, a monospace for
  data; a stand-in of the same role where one is missing. Exception: the series card keeps its series face (house
  default; R264), as the original card does (R243). *R143, R148, R243, R264. auto.*
- **G12 Mixed fonts on one line share their capital height and one baseline,** each sized to match, not by point
  size; in a two-column overlay each label sits on its value's line; rows' capital tops and baselines, and columns'
  left edges, within 2 px. Labels placed on a map or picture aren't a row. *R176, R187, R195. auto.*

### Placement

- **G13 Never cover what the line is about** (the chart being described, the field being set), the click targets,
  the marks or the captions, nor a chart while it is being built. *R152, R155, R166, R300. auto; review.*
- **G14 Close to what the viewer looks at;** a graphic in or beside the dialog keeps attention on the dialog; one
  that mirrors the screen's own layout reads at once. *R166, R169. review.*
- **G15 Inside title-safe and clear of every caption's own box,** wherever the caption sits (C3); an aside card also
  sits above the caption band and clear of the pointer (R590). *R123, R155, R590. auto (title-safe and the caption
  boxes; above the caption band: by construction for the stage's asides (`stage.ASIDE_PLACES`); for an aside card in
  the body, listed by `pipeline.edit.checks_r675` aside_clear (the caption-box check tests each cue's own box, not the
  band, R590); clear of the pointer: the same check (the pointer's tip, sampled every 0.1 s), listed, R590); review.*
- **G21 An overlay that shows what the screen shows keeps the screen's order and layout:** options in the order the
  screen lists them, a value where the screen puts it (beside or under its setting). Two terms taught as a pair get a
  card each, each coming in with the mark on what shows it, both up together to the line's end, in the screen's order.
  *R166, R196, R503. review.*

### Motion

- **G16 Motion carries meaning:** in a group every item moves or none. *R166. review.*
- **G17 A panel that will grow opens at its full size at once;** the empty space tells the viewer more is coming.
  *R169. review.*
- **G18 A drawn arrow helps the eye track** to the point that matters. *R166. review.*
- **G19 One calm curve, no overshoot or bounce,** except the asides' pop. *R131. review.*
- **G20 Full-screen chapter markers at a video's section transitions,** each over a short line of its own that
  names nothing on screen: while a card is up no other line plays, and no mark or click shows. The first part's card
  plays over the main body's first sentence instead (the avatar's hand-over line, X7), which names nothing on screen
  either (house default). *R141, R272. auto; review.*

### The opening, pictures, cards and spotlights

- **G22 The opening's graphics catch the eye:** richer art than the body's icons (3D, gradients), a motion that brings
  each in (spinning, rolling in) and a light sound matched to it, never the same sound for two. An earlier video's
  piece is reused where its idea fits, showing this video's own values, before anything new is made. New art starts
  from a list, after the first draft, of two or three ideas a video, each with its cost and the producer's pick,
  leaning to the higher-quality routes (R474); the producer builds its best idea into the video's intro itself, with
  no wait for a pick, and renders each other idea into a folder for the reviewing editor, who can swap one in (R576;
  the tool, and the idea videos this replaced: Part 2). Map art uses real outlines (W57). Its pictures are simple
  enough to recognise at a glance at the size they are shown (G3's floors), each shows the idea its word names (the
  four seasons for seasonality, not one storm cloud; T6), and each is made for the piece, never copied from a found
  image. Art that draws a chart draws the kind the video builds (a line chart's line, not bars; R579). Art with small
  text first loses what its idea doesn't need, so what's left is larger; art still heavy with text gets the side
  layout: the presenter starts in the lower left, in the stage's left-third pose (X7's 75%, against the frame's bottom
  edge; not full frame, and not the small oval, which comes only at the hand-over), the captions upper left, the art
  across the right (R612, R636). Which series use the side layout for every intro is a house default (R635). *R318,
  R362, R385, R474, R544, R576, R579, R612, R635, R636. editor; David.*
- **G23 The avatar label (the house's art) flashes on the centre of the shirt** in the intro's first seconds, after
  the series card and before the first pop-ups (an opening piece the editor passed may come in earlier, while the card
  is up and clear of it by the house gap, and the label may then follow or overlap it: R500): for the house's length
  and pulses. The sentence's captions sit to the side while it's up (C7); it may cover the shirt's logo. It flashes
  again in the outro, in the same place, on the line that names the presenter, after the subscribe animation has left
  the shirt and gone before the web address writes on. *R324, R332, R363, R500. auto (no caption on it); editor.*
- **G24 A picture of a screen shown in the screen's place dims the screen behind it,** as the highlighter dims (house
  default), fading with the picture; a small picture inside the house's dark bordered panel leaves the screen as it
  is. *R368. auto (the overlay manifest's `dim`, which the harness stops on when misplaced); review.*
- **G25 A picture stays up while the narration is about it,** hints included, and the picture that answers it (the
  fix) replaces it directly, with no stretch of the stale screen between. When one picture hands over to the next, the
  next comes in on its word (T6) and the earlier stays until then; G26's extra second or two applies only when no
  picture follows, and T7's wait only when the earlier one hasn't had its reading time. *R185, R369, R377. review (a
  check from the overlay round's timings: built, `pipeline.edit.checks_designed_overlays` handover_gap, listed, job
  Q1).*
- **G26 A picture stays a second or two past its line,** into the next line's first words, long enough to take in;
  it never starts to leave mid-sentence. A card that needs longer than its line leaves isn't cut short by the next
  line: the next line waits in a pause and the card fades in it. *R377, R492, R505. auto (the overlay precheck,
  `checks.past_sentence`: leaving
  inside its own line's sentence stops, under 1 s past its line's words is listed; a piece meant to leave early
  carries a waiver); review.*
- **G27 An intro that names a term the body defines on a card shows that card there too,** on the term's word,
  beside the avatar on the side the opening's picture doesn't use; the captions move off that side while it's up. With
  the picture's pop-up it makes the opening's two pop-ups. *R406. review.*
- **G28 A card's panel fits its text:** as wide as its longest line plus its padding, never the width of the box it was
  placed in; no third or half of a panel left empty. Under F1. *R409, R532. auto for the stage's term cards (by construction:
  `pipeline.edit.textfit` refuses a panel left emptier than its limit); review for the body's overlays (a check of a
  panel's unused width on the overlay round's stills: built, `pipeline.edit.checks_designed_overlays` panel_fit,
  listed, job Q1).*
- **G29 Every opening pop-up stays up at least 3 s** before it starts to leave; if its words come too late, the move
  after it waits (W6's intro length gives the words their time). A picture that changes in place (bars turning into
  a table) is one pop-up: its 3 s run from its first state to its exit, and its first state holds at least the house
  minimum. Opening art also stays up at least 0.5 s after the last word of the sentence it shows: its exit starts no sooner (R615; it amends T7's hold, R603, which timed the art's own motion, not the words over it). *R406, R412, R448, R615. auto (the stage's precheck and build: `stage.art_exits`, R615; the 3 s spans: built, `stage.popup_spans`, listed, job Q1); review.*
- **G30 A two-part opening pop-up goes on both sides of the avatar,** so its parts can overlap and neither is squeezed
  for time. This is for two separate pieces, not a picture that changes in place (G29). A third piece (a two-part
  picture and a term card) needs its own 3 s (G29) and an intro long enough for it (W6); none has been tried. *R406,
  R419. review.*
- **G31 An overlay's text wraps in balanced lines:** no last line of one or two words under a full one (as C5 asks of
  captions). A panel sized to its text gets balanced lines from `textfit.wrap`; a title on a full-screen card spreads
  the kit's `WRAP` (CSS balance narrows lines, not their box). *R451. auto (`overlay_review.py check`: a block's last
  line of two words or fewer under one of four or more, under 45% as wide, fails G31); review.*
- **G32 A term card stays up long enough to read:** it comes in a beat before its word and holds to the end of the
  sentence that names it; cards shown together leave together. *R503, R523. review.*
- **G33 The first mouse button or modifier key a video needs gets a gentle card:** the mouse with that button lit, or
  the key beside its Mac equivalent ("Ctrl/Command"), two or three soft pulses, never harsh, on the step's line; the
  on-screen text says "Ctrl/Command + drag". Later videos in the course show it again, once a video, at the first step that needs it, as
  the reminder (R623), while the line no longer names the Mac key (W39). *R525, R538, R623. review.*
- **G34 A picture shown as an aside is big enough to read:** the camera zooms out less far and the oval steps aside
  where it would be in the way (G3's floors hold). Under F1. *R526, R532. review.*
- **G35 A magnified inset appears only when its line talks about it,** fading in; its box and a box on the same spot
  of the screenshot are drawn at the same moment, the screenshot's with the normal (thinner) stroke. *R522, R527.
  review.*
- **G40 Text that grows is seen and heard growing:** each time the editor's text is enlarged, the keys card (G33) is
  up and a short power-up sound plays on that growth (house sound); the line says how the first time in a video
  (W40), later times are card and sound only, the presses in quick succession. *R555. review.*
- **G41 A number read aloud is spotlit:** while a line reads values off a table or chart, the rest of the screen dims
  and the value being read is lit, the lit area moving or growing to each next value; the box around what's
  discussed is drawn tight around just those values, so the camera can zoom further in. *R556. review.*

## 9. Before the reviewing editor sees a round

- **V1 The producer runs every automatic check in Part 2 and fixes what it finds** before export. A stop that can be
  found before a render is found before it: a try of the plan runs every check the round's precheck stops on, so no
  round is lost to a stop a try had passed (R584; R625, A1 to A3). A check that raises reports "<rule> not run", a
  stop wherever the check itself could stop, listed with why where it only lists (R625, R108 review A). A check covers
  its whole rule: one narrower than the rule it serves is widened, with a test and an independent review of the change
  (R312, R108); every check's measuring box is on what it measures, whatever gives it the box (OCR, the interface's
  own element, the plan, the camera's transform), and a check that reads OCR boxes verifies one known word's box each
  run (R597; the case that prompted it: Part 2's checks). When a check fails a render and the failure is the check's
  own, the check is fixed first, before anything is re-rendered or waved through, and what it leaves unmeasured is
  reported, not hidden (R441, decided for the render's sound check and held here for every check). *R85, R108, R200,
  R312, R441, R584, R597, R625. R597's known-word verification for a check that reads OCR boxes: to build (no code
  found; Part 2's contrast row); a check's measuring box against what it measures, for the other checks: review, when
  a check is built or widened (R312, R108).*
- **V2 An independent reviewer** (not the one who made the round) **reviews stills at every line, mark, caption and
  overlay against this file,** with the edit written out as text beside them; each finding is checked in the round's
  own frames (its MP4) before it is acted on, and where the screen and the plan disagree, a measured check is built
  for that kind. The rules a check can't measure are put to a fresh reviewer as each stage's checklist (the script's
  before anything is voiced, the overlays', the edit's), answered rule by rule for every line in a file the editor can
  skim; a rule that can be measured gets a check instead. From round 2 on, the reviewer checks the last round's
  findings first; a new stop names the rule it breaks; a stop on a point a passing measured check covers is a "should"
  unless the reviewer says what the check misses (that gap becomes a check to build). Every stop is fixed in the
  round, and so is any "should" that is a defect with a mechanical fix (a one-word caption); only taste, or a choice
  between two good options, goes to the editor (R570). The round is ready for the editor when no rule-backed stop is
  left. *R190, R200, R296, R512, R553, R570.*
- **V7 The presenter's voice is passed before the presenter is rendered:** a video whose words or timing still change
  gets a round in the final voice, watched by the editor, and the paid avatar renders only audio the editor has
  passed. *R507.*
- **V3 Anything for the reviewing editor is a timecode on the video they watch** (with a marker there in a Premiere
  project), never an internal id. A review file lists the editor's notes, the decisions and the known items in the
  video's time order, never in the order they were said in the editor's review recording (R386); an avatar video's
  review file carries V10's disclosure line, ready to paste (R334). *R106, R327, R334, R386.*
- **V4 Every part of the edit is data the producer changes in one place:** a line, a caption, a mark, an overlay or a
  blur is its own entry (in the steps, the manifest or the settings), so a note changes that one entry and the round
  re-renders only the stretch it touches; taking an overlay out removes that overlay and nothing else. A Premiere
  project, built when the reviewing editor asks, carries each as its own clip. *R61, R102, R263, R327, R366, R434.*
- **V5 An outside reviewer reads the frames blind only when the reviewing editor asks;** it costs money. Each finding
  is checked against the frames. *R191, R193, R200, R311.*
- **V6 Each of the editor's notes becomes a numbered decision before any work on it,** and a new check must first find
  the note it was built from. The loop: a rough first pass, the editor's spoken review (read with its frames, not only
  its words), a second pass, then the presenter's renders. Each review lists what changed beyond the editor's notes,
  and asks nothing a rule already answers. Each note is checked for a rule beyond its video, without contradicting the
  rulebook: the review file says, with the rule's number and a one-line synopsis, whether it is an instance of an
  existing rule (the rule stands, and its check is tightened where it missed the note), a new general rule (here in
  Part 1, with its check, written only after this file is searched for one it would contradict), or this video only; a
  video's override stays that video's, and a note that would contradict a standing rule for every video goes to the
  editor as a question before anything is written (R476). *R170, R200, R297, R313, R476.*
- **V8 What the editor is shown to choose or check is a short video, not stills:** snippets of a few seconds
  (low-quality renders are fine; side by side when comparing), labelled with the video and its timecode (V3), ready to
  play; an animated GIF where it saves work or must sit inline in a review file. After a video's first review, the
  editor's re-check of the changed parts comes as one review reel a sitting: each changed range from the review
  sheet's time table with a little either side (house default), a banner naming the video, its time on the review file
  and what to check, and a chapter a range; the full review files stay beside it (R668). *R249, R534, R668.*
- **V9 When the manual and the product's solution file disagree on how a field is saved, the video follows the
  manual:** the take's end check compares against a copy of the solution with that one field swapped to the manual's
  form, and the video's calls file (ONE_SHOT.md) says so. Whether or not the two files disagree, a take starts from
  the exercise's Starter as it is, with no start state invented, and ends on the Solution (R561); where the manual and
  the Solution disagreed, the Solution file itself is then corrected to match the manual (R561, 05-C's Day). A video
  that builds a data source has its data model (the relationships, joins or blend) in the take's end check too (R625,
  D17). *R549, R561, R625. auto (the take's end check, against the swapped copy); review (the calls file).*
- **V10 A video with an avatar in it declares it when published:** the platform's altered-or-synthetic-content flag is
  on, and the description opens with the house's disclosure line, ready to paste in each round's review file; an
  avatar video already published without the flag gets it too. A video whose only synthetic element is a clone of the
  presenter's own voice, with no avatar, needs no flag, as the platform exempts cloning one's own voice. *R334. auto
  (the uploader sets the flag by default); editor (the description, at publishing).*

## Merged ids (kept so old citations land; never reused)

- **W5** (the public, standalone viewer): now part of W34.
- **W19** (past a course's first level, a routine step named with its result): now part of W13.
- **W20** (a hyphen in a name is spoken "dash"): now part of W25.
- **W21** (taught in detail once, shortened after, within a course): now part of W13.
- **W23** (the product as it is now wins in a fact check): now part of W10.
- **W24** (code explained as the product's reference defines it): now part of W10.
- **W33** (an extra credit says its goal first; one hint, one place): now part of W26.
- **W37** (a field name that ends a sentence's subject gets a spoken pause before the verb): now part of W31.
- **W43** (a word keeps one meaning in a video): now part of W38.
- **W48** (a step that needs a setup from an earlier video points to the series playlist): now part of W34.
- **W49** (steps the voice counts off get a card listing them): now part of W44.
- **W51** (a caption never covers a panel the step works in): now part of C2.
- **W52** (a click holds until its ring has gone before the pointer moves on): now part of K10.
- **W53** (a name on screen is voiced with no pause inside it): now part of W41.
- **W55** (what a video builds on is said near its start, pointing to the playlist): now part of W34.
- **W56** (a kind or state the take doesn't show gets a picture): now part of W44.
- **W58** (every line is one a viewer of this video alone can follow): now part of W34.
- **W59** (a mark shows whole on screen): now part of P4.
- **W62** (a field "is added to" a visual, never "joins" it): now part of W38.
- **W63** (the presenter oval stays at least 5 s, or isn't shown): now part of X6.
- **W64** (less camera movement): now part of K6.
- **W65** (an explanation over several sentences gets a card that follows the words): now part of W44.
- **K11** (what the viewer must read meets K7's one floor): now part of K7.

X1b (colours picked on screen follow the manual's pictures, never red with green) is X13, unchanged: the index can't
read an id with a letter after its number.

# Part 2: the house defaults (GiddyUp Data, 2026)

The values below are this house's way of meeting Part 1. Section A of Quick Sight Journey 1 is the reference
exercise: its settings are `AIDrivenVideo/exercises/qs1_section_a/edit_settings.json` and `voice.json` (another
exercise's files may differ, and say so). The look's values are in `motion-styles/giddyup.tokens.json`, described in
`motion-styles/STYLE.md`.

## Who and what

| Role | This house | R |
|---|---|---|
| The reviewing editor | David, watching the Remotion MP4 (R327); in Premiere Pro 26.3 (release build, never beta) only when he asks for a project | R61, R73, R107, R327 |
| The producer (runs the takes, plan, checks and builds) | Claude Code: the final in Remotion and ffmpeg (R327); when David asks for a project, driving Premiere through the AIDV panel's bridge; it never closes a project it didn't open | R60, R104 |
| The independent reviewer (V2) | a fresh Claude subagent, no outside call | R190 |
| The outside frame review (V5) | Gemini 4 Argon on Google's own API (prepaid), 2.5 frames a second at 768 px, blind; about $5 for a 16-minute video; only when David asks, and Claude asks him first when it thinks an outside look would help (R445). (Gemini 3.1 Pro on the video at its default sampling found none of David's notes: not used.) | R191, R193, R262, R311, R445 |
| Code review | a Fable subagent reviews every code change before the work is called done | R108 |
| Overlays | built and checked by Claude itself, in Remotion: no other models, swarm or judge; new opening art in three.js: Claude builds its best idea into the intro itself, with no wait for a pick, and renders each other idea in three.js into a folder for David, who can swap one in (G22, R576; until R576, small idea videos of what he picked, R474); image models (Abacus first, `tools/gen_image.py`) make art only for an idea David picked (the idea Claude builds in without a pick is made in three.js, R576), each run's cost asked first; no outside model judges or picks; every asset and paid run in `motion-library/CATALOG.md` (Section A's were ideas from several models and a swarm, R139, R149) | R153, R154, R318, R385, R445, R474, R576 |
| Rulebook review | GPT-6 Astra and Gemini 4 Argon, blind, once (round 8, `research/rules_review/round8/`); not repeated: no rulebook goes to other models (R449). Since R453 Claude firms the rules itself, with Fable's review, and fixes what David's decisions already settle (R456) | R189, R449, R453, R456 |
| Narration | David's ElevenLabs clone (`voice.json`); Microsoft's Andrew through edge-tts for Phase 0 work | R22, R94 |
| The presenter (avatar) | David's HeyGen look "David Baldwin" (`<HEYGEN_LOOK_ID>`); Avatar 6 Turbo with calm motion for the intro and the outro, Avatar III for the ovals (R347, R637), through the HeyGen web app on the Pro plan (S3's intro stays Avatar V); the intro's render carries the oval's first stay and the outro's its last, each stay so carried at most about 4 s (the oval then leaves, and comes back on a later stay in Avatar III: the Turbo seconds cost about five times III's); a still in every place until the video is locked; the outro's closing call to action ("If you enjoyed this video ...") rendered once per look and engine and spliced onto each video's outro render, so each outro render is only its recap (R641, from the Quick Sight 2027 HeyGen batch on; `pipeline.edit.graft_outro`) | R219, R229, R252, R298, R493, R637, R641 |
| The recorder | Playwright over CDP driving a dedicated Edge window on a monitor with no taskbar, OBS Display Capture, silent, everything drawn in the edit (Remotion `EditPass`; the timeline is Premiere-format XML, which the Remotion final reads, R327). Tableau Desktop takes (R466) work inside one Tableau the pipeline launched: the next take or rehearsal closes the last workbook and opens its start workbook in it (File > Close, the save prompt's No, Ctrl+O, the path typed), and launches only when none of the pipeline's is open, at another scale, or can't be verified (R624, on by default since 2026-11-18; `AIDV_ONE_TABLEAU=0` turns it off); a Tableau of the pipeline's is reused or closed only as the last take left it (minimized, on that take's workbook or the blank start page, nothing else open, no Tableau started from it since): anything else means someone may have used it, and it is handed over (left open, never reused, closed or clicked again; the take launches its own), as is a take's Tableau left on screen with `--keep-open` (R108 reviews, 2026-11-18); the editor's own Tableau is never used or touched; a launch that meets the licence dialog is never clicked or typed at: closed, launched again after 150 s, three launches at most (R625, D19). A desktop video's order of work is its lines, their voice, then the take, which paces each step to its voiced line (R625, D13) | R13, R14, R17, R18, R113, R466, R624, R625 |

## Defaults by rule

| Rule | Default | Where it is set | R |
|---|---|---|---|
| S1 | the gain applied in the pipeline's audio (a light compressor, then a limiter); no loudness normalization at export. The setting is -17 (Section B): the final's mix plays the mono narration about 3 dB louder than the files measure, and the finals measure -14 LUFS (Remotion's: -14.0 to -14.1) | `loudness.target_lufs` (-17; Section A's -14 played at about -11.3), `loudness.limit_dbfs`; `pipeline.edit.loudness` | R177 |
| S2 | a click is a spike above 4 kHz, 31 dB over its neighbourhood; repaired by ffmpeg `adeclick` within 2 ms of it; a click left after the pass is a warning | `pipeline.narration.clean` (`CLICK_DB`) | R103 |
| S3 | an inhale: between words, out of near-silence, 17 to 42 dB under the clip's speech, centred near 2 kHz | `pipeline/narration/breaths.py` | R181 |
| S4 | 0.4 s between lines; 0.8 s more at a part boundary (about 1.2 s). The recordings are silent, so a card or time-lapse is filled with narration: a line written to play during it (a line-only step with `during`). A chapter card's own line (`card_line`, `card_s`) holds the next line until the card is gone; the first part's card plays over the first sentence, and the words from `card_until` wait for it. The ceiling is 2.15 s of heard silence (R623, as the final's check stops), from one line's last word to the next line's first, a part boundary included, and the checks fail over it; the planner still aims 0.05 s under 2.0 s. The hand-over into the outro aims at about 1.7 s from the main body's last word to "Let's recap.": `end_pad` 1.0 s, raised in a video only as far as the stage's stops need (R473) and counts only picture changes the edit shows (round 2); it cuts a still tail before the next line wherever the next footage allows (R287). The gap's target stays 0.4 s; a gap up to 0.3 s over it is the planner's rounding, not a finding (the line check's report threshold: to build; until then such gaps are listed as known) | `pacing.gap_between_lines`, `pause_at_part_boundary`, `max_silence_s`, `end_pad`; a step's `card_s`, `card_until`; `plan.heard_silences`, `SILENCE_MARGIN_S` | R25, R82, R272, R473, R623 |
| S5 | 0.5 s longer than the sentence pause | `pacing.mode_switch_beat_s` | R62 |
| S6 | the voice's own pause mark: `label_pause` " - " in Section A's `voice.json` (0.43 s measured on Andrew); the labels listed per line | `voice.json` `label_pause`; a step's `narration.labels` | R26 |
| S7 | an ellipsis in the spoken text before a full stop that follows a short word or a respelled name | `pronunciation.json`; `pipeline.narration.build` | R31 |
| S8 | about -24 dBFS peak before S1's gain; one short click made in code, on each click the edit draws a ring for | `click_sound.peak_dbfs`; `pipeline.edit.click_sound` | R137, R168 |
| S10 | within 1 dB of the outro voice's LUFS in the final's mix; the music raised through the voice's limiter; in stereo (the final's mix keeps the hard-panned channels at their own level); in a Premiere project, its two channels on two tracks panned to their sides, the channel difference within 1 dB of the file's | `pipeline.edit.final_remotion` (`mix_check`); in a Premiere project `pipeline.edit.ppro.final` (`logo_at`, `mix_check`), `pipeline.edit.premiere.audio_pan` | R204 |
| S11 | the logo outro's music fades from where David's Outro sequence starts it (4.83 s) in a curve matched to Premiere's (the gain the remaining fraction to the power 2.23, measured on the published Quick Series ep04 to 0.08 dB), ending by 0.2 s before the clip's last frame (one set to end later is ended there, and kept at least 1.0 s long); the last 100 ms of the final under -50 dBFS RMS (ep04 measures -74.5) | `pipeline.edit.premiere` (`logo_fade`, `LOGO_FADE_POWER`, `LOGO_TAIL_S`, `LOGO_MIN_FADE_S`; the render's key `LOGO_OUTRO_VERSION`); `pipeline.edit.tail` (`TAIL_MS`, `LIMIT_DBFS`) | R321 |
| S12 | a clip's own last 300 ms, in 5 ms windows against its speech level (the 90th percentile of its 20 ms windows): a cut word is a last gap (15 ms or more, 38 dB under speech) of 100 ms or less, the sound back within the file's last 100 ms, peaking within 30 dB of speech, and the file's last 15 ms within 10 dB of that peak; running on is no gap and an end within 15 dB of speech. Calibrated on Bullet's "taxi out" (2026-11-07): its "t" closes 50 ms, and the file stops 40 ms into the release. Measured 2026-11-09 across the cache: 43 cut words and 13 run-ons in 1,509 ElevenLabs clips, none in edge-tts. In the narration build, report only for now (`REPORT_ONLY`); with that off, a cut clip is voiced again with up to two other seeds (credits). Prevention (R536): new ElevenLabs lines end with a `[short pause]` tag, and the build caps its pause at 0.30 s after the last word (found on the audio: the first 0.15 s under speech less 38 dB), cutting what follows by stream copy; lines voiced before the tag keep their clips | `pipeline/narration/tailcut.py` (`GAP_BELOW_DB`, `CLOSURE_MAX_S`, `RETURN_WITHIN_S`, `STILL_DB`, `RUN_ON_DB`, `REPORT_ONLY`, `RETRIES`); `voice.json` `tail_tag`; `pipeline/narration/tailtrim.py` (`KEEP_S`, `SILENCE_MIN_S`) | R415, R536 |
| S14 | 0.8 s at most from a line's last word to the next line's first where the line ends mid-sentence (a comma, or no stop); measured 2026-11-06 on the 20 latest rounds: median 0.28 s, 33 of 135 over 0.8 s, Pivot Table's 1.46 s the one David heard (David: "Yes") | the pacing's `mid_sentence_max_s` (default `plan.MID_SENTENCE_MAX_S`) | R502 |
| S15 | a beat of at least 1.0 s of heard silence before a line the script marks as a new subject (`"beat": "subject"`), up to S4's 2 s ceiling | a step's `beat`, `pause_before_s` (plan.py, R505's field); `checks_r52x.SUBJECT_BEAT_S` (1.0) | R540 |
| W1 | about 12 words a sentence, none over about 25 | `research/style_study/NARRATION.md` §7 to §9 (no program setting) | R29 |
| W2 | the click 0.35 s after the label's name starts; a row in a list (a saved analysis in the Analyses list) is planned as a list option, the click a beat of 0.3 s after the name's last word (`plan.R640_BEAT_S`; the precheck allows two frames less) (P6, K15's row; R640); a click's result is looked for from a frame or two before its logged action and never placed before it (R582), and a small change (a menu opening, a toggle) still counts as a result (R583); R675 (9): R583's floor on by default for every take, and R582's slack only in a take whose log can be late, the Tableau Desktop takes (`pipeline.desktop`, a step list with a `desktop` block), off in browser takes, whose log isn't late: `plan.result_pacing` takes the slack (`pacing.result_slack_frames`: 2, unless the exercise sets another) only in a Tableau Desktop take, a browser take's setting not used (a note says so), and the floor (`pacing.result_min_pct`: 0.05%, unless the exercise sets another) in every take, so a menu opening or a toggle counts as a result even under `activity_min_pct` (0.5%) | `pacing.click_after_name_s`; a step's `option_mark` (R640); the result finder in `plan.py` (`plan.result_pacing`; the defaults `RESULT_SLACK_FRAMES`, 2, and `RESULT_MIN_PCT`, 0.05; pacing's `result_slack_frames`, 0 to opt a desktop take out, and `result_min_pct` override them) | R23, R128, R582, R583, R640, R675 |
| W6 | "If you enjoyed this video, please subscribe and give it a thumbs up. And if your team could use training like this, consider bringing David in, in person or virtually. Visit GiddyUpData.com to see David's courses and services." (the presenter's avatar speaks of him by name) | `research/style_study/NARRATION.md` §1; both current videos' outro. The intro's talk before the roadmap sentence: at least about 12.5 s with one opening pop-up, 13.5 s with two (the series card to 6.28 s, the avatar label about 3 s, 3 s a pop-up, G29). With opening art, the pause before the roadmap sentence's first word is 1.7 s in all, under S4's 2 s ceiling (R497): the intro's `pauses` entry on the left move's word (`narration.pauses`, `pipeline.narration.pauses`) | R30, R324, R448, R497 |
| W7 | two or three a minute, a guide for the overlay plan, not a count to meet | the overlay plan | R138 |
| W9 | display text and spoken text per line; respellings | the step lists; `pronunciation.json` | R31 |
| W10 | Amazon's Quick Sight user guide, downloaded 2026-09-15 (`Learning-David-Pc\Quick Suite\docs\Amazon Quick Documentation\2026-09-15\`, the `.txt` searchable), and the course manual | `exercises/<ex>/FACT_CHECK.md` | R253 |
| W11 | Fable (on the Claude plan), reading with each step's still and the data | `exercises/<ex>/FACT_CHECK.md` | R254 |
| W25 | the series' file `exercises/pronunciation_common.json` (R616); "Tableau" said as written by David's clone (no respelling for ElevenLabs, its `by_engine`; Andrew keeps "Tab Low", R481) | `pronunciation_common.json`; `pipeline.narration.respell` | R481, R616 |
| W41 | a gap over 0.15 s between two words of a name, as heard, is listed (R653); LAC-A and LAC-W are spelled for the voice letter by letter with the dash said, "L A C dash A", "L A C dash W", LAC alone "L A C" (R666, amended 2026-12-04 afternoon), each expanded the first time a video says it, in the user guide's words ("level-aware calculation - aggregate", "level-aware calculation - window", W68, R674); TMIN is "tee-min" in Tableau Journey 2's module 04 (R617) | `checks_r643.NAME_GAP_S` (name_gap); the pronunciation files | R617, R653, R666, R674 |
| C1 | Lucida Console 48 px, plain white, on #575757 (7.23:1), 15 px padding, 10 px corners; drawn by the edit from the plan's cues; one editable title per cue in a Premiere project | `captions.titles`, `captions.stills`; `plan.captions()`, `EditPass.tsx`; `pipeline.edit.ppro.titles` (Premiere) | R52, R102, R126, R192 |
| C3 | a 3x3 grid of positions; off centre about 30 characters a line, up to three lines; the pointer must stay 0.6 s to move a caption. Before a caption covers anything, the side spots try narrower wraps (24, 20, 16 characters, up to five lines), into the room beside a wide visual; with no spot clear of a dialog, the spot clear of the hard keep-outs that covers least of it (round 2); with the exercise's `captions.mark_outranks_dialog` (each new exercise's, from 06-A's fix round on; off by default, so no passed video's cues move) a dialog (what opens under the cue, the line's subject) is a soft keep-out and only click targets, marks, rings and cards are hard: the chooser takes the spot, or a side spot's narrower wrap, that clears every hard one and covers least of the dialog (the nine spots, the side spots' three- and four-line and narrower wraps, as the check offers them; a keep-out over half the frame, a click target logged as its whole window, rules out no spot but weighs each spot by the share of it covered), and refuses an R557 split whose half would cover a mark (R629); the side spots inset to title-safe's 96 px, so side captions run a little narrower (R287); with the exercise's `captions.gap_read_ahead` (each new exercise's, from Journey 2's module 06 on; off by default, so no passed video's cues move) the chooser keeps clear of a window that opened in the gap before a cue (back to the cue before, at most 10 s) and is still up at its first frame, as of one that opens under it (C11; `AIDV_C11_GAP=0` turns it off everywhere) | `captions.off_centre_max_chars`, `off_centre_max_lines`, `cursor_stay_s`, `gap_read_ahead`, `mark_outranks_dialog`; `plan.NARROWER`, `NARROWER_LINES`, `mark_first`; `checks_r52x.gap_on` | R53, R59, R133, R287, R625, R629 |
| C4 | a cue that starts within 1.5 s of the last one's end is the same stretch of talk: it keeps that cue's spot while the spot stays clear, across sentences too, at the narrower width that cue took; on a dialog that leaves no spot clear, it keeps the spot if that is clear of the hard keep-outs; when it can't, the far side comes last (round 2b) | `captions.keep_side_s` (default `plan.KEEP_SIDE_S`) | R174 |
| C5 | about two lines of 42 characters; a sentence longer than a cue is split into the fewest cues, as even as can be, at a comma where one is near (no one- or two-word tail alone on screen; round 2b). The stage's captions: the balanced wrap moves an article at a line's end to the next line; in a "hard" spot (layout B's upper left, below) a cue is split until it wraps inside its width and lines | `captions.max_lines`, `max_chars`; `plan.CUE_BREAK_COST`; `pipeline.edit.stage` (`ARTICLES`, `wrap_c5`, `wrap_fits`, `phrase_cues`' hard spot) | R59, R535 |
| C7 | 12 px kept between a caption and the avatar's reach, the oval and the card; none up while the avatar moves (the stage's build). Through the call to action the captions sit middle left (left edge at x 88, at most 22 characters a line; R235). While full frame, the clear side: middle left at x 88 (mirrored right when a piece takes the left), hard-wrapped at 18 characters by 4 lines; over the shirt only when both sides are taken; never the face (the top two fifths of the person; R554) | `pipeline.edit.stage` (`CLEAR_PX`, `check_c7_quick`); the steps file's stage `quick` (`cta_caption_x`, `cta_caption_chars`); `pipeline.edit.pip` `CLEAR_PX`; `stage.full_clear_side`, `MID_BAND` | R213, R554 |
| C8 | "near": the pointer's work within about 300 px of the bottom-centre cue's box (a starting value); until the planner chooses it, a step's `caption_spot` sets it by hand | a step's `caption_spot` (`plan.py`, "R413 (C8)"); the planner's choice: to build; its check: built, `pipeline.edit.checks_designed` pointer_caption, listed, job Q1 | R413 |
| P2 | the highlighter is a spotlight dim (everything else to about 0.58 brightness); a spotlight's lit area at least 1.15 times as bright as its dimmed surround (24 px outside its pad, on the recording at the middle of its hold; the greater of the means' and the medians' ratio), under 1.30 listed (05-A's Texas measured 1.01, Florida 1.05, California 1.08; the weakest passed spotlight 1.22; R619), a step's `spot_ok` giving the editor's reason waives it; names in one step that come faster than a mark's minimum (draw plus hold, 1.8 s) share one highlight with a lit region each, and a highlight's own `and_boxes` light more regions (round 2) | `marks.highlight`; a step's highlights; `checks_r625` (`SPOT_FLOOR`, `SPOT_NEAR`, `SPOT_RING_PX`), a step's `spot_ok` | R122, R142, R619 |
| P3 | an arrow for a target whose longer side is at most 32 px; an arrow comes from the side whose head and shaft cross the least on screen, its head clear of neighbouring controls (light fills count), the frame centre's side on near-ties; on a target under 40 px, square to it, so the head meets an edge's middle, not a corner the neighbours share (round 2b) | `marks.kind_auto.arrow_max_px`; `plan.arrow_side`, `ARROW_CLEAR_GAIN`, `HEAD_NEAR_LEVELS`, `SMALL_TARGET_PX` | R121 |
| P5 | orange #F16F05. Drawn marks in Epic Pen's look: about 5 px stroke, slightly rounded corners, an open chevron arrowhead. Overview marks in David's Premiere roadmap look: 8 px square-cornered rectangles and his `Arrow01` (filled head, #E86F3B). Cursor 36 px, click ring 65 px in the recording's space, so they grow with the zoom: at the 2.2x rest about 79 px and 143 px on screen, which stands (R457). | `marks.*`, `cursor.*`; `remotion/src/constants.ts` | R46, R48, R51, R457 |
| P6, P7 | a click target's mark at least 0.6 s; any other at least 1.8 s on screen (the 0.8 s draw plus a 1.0 s hold). A live click mark's still recording (the wait on the target, a slow move's middle, the hold after the shape) is cut so the mark holds as the line asks; where the lead-in is still shorter than the drawing, the approach is shortened, and then the mark starts with its own line and is released just after the name (R287). A highlight, any mark, is gone, its fade ended, by the first word of the next line that names something else (R594); where it can't also stay up its floor above, the floor wins and the mark stays a moment into the next line (R675 (6)); R594's check (from the first word of the next line whose step marks or clicks something outside the mark's box; a line that names something else in words only isn't measured), an overrun the floor forces being no fault: `pipeline.edit.checks_r675` mark_gone, listed, with the marks checks | `marks.click_hold_min_s`; `marks.draw_s` + `marks.hold_s`; `plan.r128_cuts`; `checks_r675.SAME_SHARE` (0.5: a box sharing half the smaller one's area with the mark is the same thing) | R50, R128, R594, R675 |
| P6, K15 | a drag's arrow whole (drawn to its fade) at least 0.6 s, as a click target's mark; a click's ring shows at most 0.3 s past the moment what it closed has gone (its fade), a box on the target is faded 0.25 s past it; a mark on a list option is whole before the click, at the latest 0.1 s after the list closed; with the exercise's `marks.option_hold_min_s` (1.1, each new exercise's, from 06-A's fix round on; absent, an option's mark keeps `click_hold_min_s`) an option's mark is whole at least 1.1 s before its click: the planner holds the frame 0.07 s before the click for what the line lacks (an R62 beat inside that hold, or in the pause right after the option's name, is taken into it), gives the voice the same pause after the whole of the option's name (one pause: an R62 beat already there is lengthened; capped inside a sentence by S14's 0.8 s; a menu item's ellipsis is not a sentence end), plans a second time where a mark was still drawn late (the mark before it still up, R51), never keeps the mark past its click, and `mark_timing` checks the 1.1 s up to the click (R630) | `marks.drag_arrow_hold_s` (0.6, each new exercise's, from Journey 2's module 06 on; the code's default stays 0.2, so the videos David passed, 04-A to 05-A among them (R626), keep their plans); `checks_b625.DRAG_ARROW_WHOLE_S`, `RING_LATE_S`, `BOX_LATE_S`, `LIST_LATE_S`; `plan.RING_CLOSE_S` (0.1 s, `ring_until: "shows"`); `marks.option_hold_min_s`, `plan.option_mark`, `option_hold`, `option_voice_beat` (a step's `option_mark` overrides the locator's guess) | R625, R630 |
| P20 | a rest of 2 s or more while a line plays is checked; the pointer is on a word when its outline covers a quarter of one of its letters; the text within 40 px of the box it has just drawn counts; a park waits 1.6 s (past the ring), then moves over 0.4 s; a hidden park ends 0.25 s before the next move | `checks_b625.REST_MIN_S`, `GLYPH_COVER`, `NEAR_MARK_PX`; `pointer_real.PARK_AFTER_S`, `PARK_MOVE_S`, `PARK_LEAD_S` | R625 |
| T1 | cut by default, above 3 s; the long-wait threshold 20 s | `cuts.gap_treatment`, `cuts.cut_above_s`; `timelapse.realtime_max_s` | R35, R37, R39 |
| T2 | 20 s to 3 min: time-lapsed to 6 to 8 s; over 3 min: a 3 s card saying what the software is doing and for about how long (the setting reads "Claude is working: about {minutes} minutes") then 6 to 10 s of time-lapse | `timelapse` (`card_text`) | R39 |
| T3 | the Remotion final draws no separate section dissolve: the full-screen chapter card (G20) carries the section change, and a dissolve under it wouldn't show; into the avatar's outro, the oval grows into the stage (R235). In a Premiere project: the section dissolve 1.0 s (0.8 s into the recap), and the time-skip transition is Premiere 26's Page Peel, 1.0 s, for cuts that skip 1 s or more of an AI's working time (only the Claude Code exercise has had one); in Remotion it is to build if a video needs it | `cuts.section_transition`, `cuts.work_cut_transition` (read by `pipeline.edit.premiere`) | R34, R83, R90, R105, R272, R327 |
| T9 | 4x when the rest's kept recording is 20 s or less, faster up to 6x where the summarising line is shorter; a 1.0 s Cross Dissolve to the finished state when longer; the finished state held 1.5 s or to the line's last word; no speed label (T1) | `repeats` in `edit_settings.json` (default `plan.REPEATS`); a step's `repeat` and `repeat_of` (`pipeline.repeats.repeat_group`) | R304 |
| X3 | the account name blurred for the whole video, by pattern; other findings decided by David | `privacy.patterns`; `privacy_decisions.json` | R56, R116, R127 |
| X4 | Edge with Copilot, Favorites, split screen, extensions, the profile dot, the favourites bar, sidebar, translation offers and password prompts hidden; autofill off; Edge's sync off (the Quick Sight profile may be signed in to Microsoft, R330; the workshop's never is), with nothing personal on camera; the real pointer parked off the capture monitor, except in a desktop app's take (Tableau Desktop), where it works on it and stays out of the recording, and nobody touches the mouse or keyboard (R467), and the workbook's caption (its written instructions) hidden (R470) while its sheet titles stay as the course wrote them (R475, which withdrew R472); other windows moved off it during a take. On a desktop take the drawn pointer is never 40 recording px or more from the logged real mouse for 0.5 s or longer where Tableau shows it: inside an open menu (from the right-click or menu click to the next item click; the item's box widened 12 px either side and 450 px up and down, a guess) or where the real mouse stopped within the last 1.5 s, away from the drawn pointer's heading and outside a mark being drawn (tuned on Box Plot's two, 2026-11-09) | `pipeline.preflight`, `pipeline.capture.browser`, `pipeline.capture.screen`; stills and the fresh review for what's on camera; the Tableau driver (to build); `pipeline/edit/pointer_real.py` (`TOL_PX`, `MIN_S`) | R7, R15, R16, R89, R113, R330, R467, R470, R475 |
| X6 | David's Quick Series ep04 oval: the whole frame at 35% through a 288 x 375 px ellipse, 3.5 px feather, no ring, the cityscape inside; its edge 54 px in from the frame's edges at every corner (R235); 0.3 s fades; a stay at least 5 s from mid-fade to mid-fade, as David timed one (19's stay, 3:17.3 to 3:21.7, 4.4 s on a 4.7 s span: half of each fade counts), so a span of at least 5.3 s (`R665_SHOWN_S` + `FADE_S`, `stay_floor_f`; R665, amending X6's 4 s stay (held in `MIN_STAY_S`, a code value marked proposed, which the code still uses as below) and R510's minute), lengthened where its corner stays clear, else dropped, even past the minute; the intro's carried stay and the stay into the outro, which continue the stage's presenter and which R493 caps at about 4 s, keep 4 s (`MIN_STAY_S` in `stay_floor_f`; R675 (1), amending R665), and a voice-only stretch at least 2 s, and in the main body at most about 60 s (R510; the oval back in Avatar III), and no oval where no corner stays clear for a whole stay (5 s since R665: `r665_fix` lengthens or drops such a stay; R565's listing below still counts 4 s, `MIN_STAY_S`, so a voice-only stretch with a corner clear 4 s but under a whole stay (5.3 s) loses its stay; its tracker line: built, `pip.precheck_corners` after `r665_fix`, job V2; R565: the precheck lists each such voice-only stretch over the ceiling, and the body's first frame or its last 0.8 s with no corner clear, and gives the tracker its line; with module 07 on, the stage hands over without an oval there: the intro's avatar fades out over 0.3 s where it would zoom down, the main body starts voice only and its first stay fades in where a corner is clear; the outro's stage fades in over 0.3 s, ending on the body's last frame, with the box gone before it; with it off the placement still stops on those two); 12 px kept from what matters; what a line is about that no measure sees comes from a list made by hand from the review (R235) | `pipeline.edit.pip` (`SCALE`, `OVAL_W`, `OVAL_H`, `FEATHER_PX`, `EDGE_PX`, `FADE_S`, `MIN_STAY_S`, `MIN_HIDDEN_S`, `CLEAR_PX`; R665: `stay_floor_f`, `r665_fix`, `r665_short`, stopped on by `check_spans`, `precheck_corners` and `final_quick`'s placement check, listed instead on every rebuild of a video David passed, `pip.run_passed`, which lists A3's two stops there too (R675 (8): a passed video isn't re-opened for what David accepted, as R643's stops are listed there; X6)); `exercises/<ex>/pip_keep_clear.json`; `pip_spans.json`; R510's ceiling: `pip.fill_gaps`, `VOICE_ONLY_MAX_S`, `FILL_STAY_S`, `--max-voice-only` (off by default for a run whose intro or outro is already rendered); R565's corner check before any render: `pip.precheck_corners` (`plan_blocked`), in `tools/overlay_review.py precheck` and `stage.precheck_quick` (module 07 on: `AIDV_M07_CHECKS=1`); the hand-over without an oval: a null `intro_spot` or `outro_spot` in `pip_spans.json`, read by `stage.plan_quick` (`no_oval`) and `final_quick`. A stay fades out 0.1 s after its last word (`pip.quiet_tails`, `QUIET_HOLD_S`), unless that leaves it under its R665 floor: then the stay grows at its start first, and ends later only where that can't reach the floor (R675 (2)): `quiet_tails`, given the corners, keeps R299's end and starts the stay earlier (`r665_grow`, the search `r665_fix` uses), ending later only by what starting earlier can't reach, and always before the stay's old end; where it can't start earlier at all (its corner not clear just before it, a stay just before it (a move), the voice only before it already at `MIN_HIDDEN_S`, the first stay's wait `first_wait_f`, or a drawing under every earlier fade in, T8), where the stay across the voice only before it (not the intro's carried one) is itself under its floor (left to `r665_fix`, which starts that one earlier first, lengthens it into the same stretch only by what that can't reach, or drops it; the stretch is kept for it either way, so R675 (2)'s start-first order gives way here even where `r665_fix` doesn't use the stretch: keeping it only where it does, to build), and for the intro's carried stay (it starts at frame 0), the stay keeps its start and ends at its floor (or the first frame after it with no drawing under the fade), past R299's fade (R299 gives way), or keeps its old end where that comes first; without the corners `quiet_tails` ends every such stay so, as before R675, and the placement always gives them (`pip.main`, pinned by `test_the_placement_gives_quiet_tails_the_corners_and_says_the_spans_as_they_end`); this runs in the pip step, not in the stage's precheck (`precheck_corners` runs no `quiet_tails`); `r665_fix`, with the same order, is the guard for a stay something else left short (built, 2026-12-04, `tests/test_pip_r675.py`); a hand-over shifts the face at most 1 px (`final_quick.handovers`) | R222, R224, R231, R232, R299, R493, R510, R565, R665, R675 |
| X7 | the Quick Series cityscape (`Global Assets/OfficeZoom_0002.jpg`, the picture the HeyGen looks were recorded on), held still; beside a card the avatar takes about the left third and the card the right two thirds ("something like 1/3 avatar 2/3 overlay"), with captions under the card; the avatar at 75% of full size in the left third (David's pick from R235's stills), its reach 48 px short of the card; the zoom-down into the oval 0.6 s, linear. The series card "Amazon Quick Series" / "QS Journey 1: First dashboard" in QuickArch03's look, rebuilt in Remotion (`SeriesCard.tsx`, 821 x 230 at (1004, 640), in at 0.50 s for 5.78 s, a whoosh). The call to action: the brand-colour Remotion subscribe animation (`SubscribeCta.tsx`, variant "brand", timed by "subscribe" and "thumbs"; whoosh, bell, click) and `Global Assets/url.mov` (copper, no panel), placed as at 00:07:25:22 and 00:07:34:03 of 03-QuickArch03; shared timing in `remotion/src/overlays/data/cta.json` | the steps file's stage (`design` "quick", `quick.left_scale`, `card_gap_px`, `left_move`); `pipeline.edit.stage`; `AvatarStage.tsx`; `research/backgrounds/refs_ep03/ep03_cta.json` | R205, R208, R231, R232, R235, R242, R243 |
| X9 | the personal browser is David's own Chrome with his profile and tabs, the machine's default, which Tableau's URL action opens: never recorded; the page is a still of the same address shot in a clean headless Edge (R591; `research/tj1_r14/DONE_B.md`); a picture card standing in for a window the take didn't record comes up as the click's ring goes, its first visible frame about 0.9 s after the click (the ring's 0.65 s and R651's 0.25 s hold), not R589's 0.5 s (R675 (7)): timed by `plan.stand_in_cards` (`STAND_IN_AFTER_S`, 0.9 s; a double click's second ring `STAND_IN_DOUBLE_S`, 0.22 s, later) and listed by `pipeline.edit.checks_r675` card_ring (more than `CARD_LATE_S`, 0.25 s, past its time, or while the ring plays; it needs the overlay round's layers), both only for a card whose overlay entry names the click's step in `stands_in`; a card without it stays on its word, unchecked, and no exercise sets it yet; the overlay author sets `stands_in` on each such card (no brief or lint asks for it; a card left without it found: built, `pipeline.edit.checks_designed` stands_in, listed, job Q1) | the take's preflight (`pipeline.preflight.foreign_check`); `plan.STAND_IN_AFTER_S`, `STAND_IN_DOUBLE_S`; `checks_r675.CARD_LATE_S`; an overlay's `stands_in` | R574, R589, R591, R675 |
| X10 | a jump: one frame over 8 grey levels (mean over the face: the top two fifths of the person, padded), three times the median of the silent frames among the 6 before it, the next frame under 60% of it, the render's sound under 5% of its loud level from 3 frames before to 0.3 s after; one up to 0.5 s before the zoom into the oval starts the zoom 0.1 s before it, its end kept (longer than X7's 0.6 s by as much); one within 0.1 s before any move goes with it; in the oval, listed; any other on a held shot stops unless the steps file's `stage.face_jumps_ok` gives David's reason | `pipeline.edit.face_jumps` (`JUMP_MIN`, `JUMP_RATIO`, `SETTLE`, `QUIET_FRAC`, `QUIET_AFTER_S`, `COVER_REACH_S`, `COVER_LEAD_S`); `stage.plan_quick` | R501 |
| X11 | black: mean grey under 20 for 2 frames or more, or under 8 for one (1/6 size), outside the first 3 frames and the logo outro | `pipeline.edit.r558` (`BLACK_MEAN`, `BLACK_HARD`, `BLACK_MIN_RUN`, `FADE_IN_FRAMES`) | R558 |
| K1 | rest 2.2x at browser zoom 100%, panning from one thing to the next (Quick Sight from Row Level on, R357; earlier videos and the workshop's web apps rest at 1.35x); up to 3x (`zoom.max`) for tight spots, small typed text and what the viewer must read (K7); the Claude Code panel at 2x; Tableau Desktop records at its take's Qt scale (the step list's `desktop.scale`: 125% for modules 01 to 06, R468; 100% for module 07) and rests at the zoom that puts its 12 pt bold sheet text at 21 px, a margin over K7's floor (R565): 1.40x at 125% (an OCR box of 15 to 16 px at 1.00x on every module 05 and 06 take), 1.75x at 100% (12 to 12.5 px, measured on module 07's mapping stills; 15 x scale / 1.25 in general); its own controls (about 12 px at 125%, 10 px at 100%) get a closer shot where a line names, clicks or reads them; wider only for a whole, a zoom none overview, K8's drags, what a line is about and a mark round something bigger; a shot too big for the rest frames its part round its step's click at the rest where the step clicks inside it, else its nearest part; a whole too big for the rest is shown whole first where it lasts long enough (at least 1.5 s before the camera starts for the part) and gives way in time to the part clicked or read; it narrows to that part (holding the marks and names up in it then) for its whole span only where there's no time (a move clear of a mark's draw and rest and of a drag's drop hold included), where the same whole was just shown, or within R509's 10 s of another whole shown first (a dialog keeps its top, K14), and the precheck lists each narrowed whole with the share of its box kept; the rest is never under 1.00x; three or more changes of zoom direction among zooms starting within 10 s fail (R509: Dashboard's seven zooms in 15.7 s at 01:49; the passed videos have at most two) | `zoom.level` (2.2), `zoom.max` (3.0); a step's `zoom.max`; `pipeline/edit/camera_churn.py` (`CHURN_REVERSALS`, `CHURN_WINDOW_S`); Tableau's rest: `pipeline.edit.zoom` (`rest_zoom`, `SHEET_TEXT_PX`, `for_camera`, `yield_wholes`; module 07 on: `AIDV_M07_CHECKS=1`) | R42, R72, R125, R156, R357, R468, R509, R565 |
| K3 | 96 px at the sides, 54 px at the top; at the bottom the caption band, a two-line bottom-centre cue's top (192 px, from y 888), which the planner raises the setting to; zoomed shots start below the browser's bar (R269; a mark's pad up to 12 px over the page's top line still counts as the page, round 2b), so a box at the page's top meets the view's top there, as at the recording's edge, which the line check reports as known; a step's `zoom.on` box is framed in title-safe: at the level it asks for (`zoom.on.level`, or its `zoom.max`) it must fit the safe area divided by that level (at 2.0x, 864 by 417), or the shot is wider than asked and the planner warns (R625, V05B) | `zoom.safe_px`; `plan.caption_band`; `zoom.crop_chrome`; `plan.zoom_on_reach` | R123, R269, R625 |
| K6 | camera keyframes linear (zooms over 0.6 s, pans over 0.5 s); the drawn cursor keeps its eased path; a wider view held under 4 s (R509; was 1 s) between two closer shots that share part of their view becomes one shot or a pan between them (K1: no zoom out and straight back in), and a zoom in held under 1.5 s before going straight back out is dropped, the phone floor (K7, K11) still met, unless a full frame is needed then (a page load whose line is about the new page, R281; a drag; round 2b); a nudge (every view edge shifting under 40 px on screen, the zoom changing under 3%) is folded into the move before it, or dropped | `remotion/src/camera.ts`, `zoom.ramp_s`, `zoom.pan_s`; `camera.no_bounce`, `BOUNCE_HOLD_S`, `WHIPLASH_HOLD_S`; `camera.no_blip`, `BLIP_HOLD_S`, `HANDOVER_GRACE_S`; `camera.fold_dur` (the folded move at K6's speed); `camera.whiplash` (what the passes kept, in the plan's notes); `camera.is_nudge`, `no_nudges` (`NUDGE_MAX_PX`); two zooms the same way with under 1.0 s of rest are a stutter (`camera_churn.STUTTER_REST_S`) | R45, R302, R509, R537 |
| K7 | floor 20 px, aim 26 px (OCR box; 12 and 16 arcminutes on a 6.3-inch phone held sideways at 35 cm), on every video and at the rest too, for a name a line says, a control it clicks, a value it reads, typed text, a setting to copy, code (R565: one floor, no earlier exception); on screen at all (W3) from 12 px; how the check reports it: a stop, but listed in a video David passed, for a term only said while its line is about the whole, and for one the planner couldn't bring to the floor (its reason given: past the camera's cap, or a full frame then); a term the camera left under the floor because another beat's shot held, and a clicked or read term the planner's OCR found no box for, stop; the planner and the checks round to whole px (19.96 px is 20); at browser zoom 100% that's camera 2.0 to 2.2x and 2.6 to 2.9x, so such a step asks for 2.9x, or as much as fits; a pan between two such close shots slows to K6's fastest slide, up to 2 s (a slide too long for a second goes by rest, R345); Tableau Desktop: the sheet's text 12 pt bold in the start workbook, before any zoom (R469), and K1's rest (1.40x at 125%, 1.75x at 100%); the planner zooms for each term under the floor that a line clicks or reads (`zoom.named_beats`, the plan's `named_zoom`); an icon or symbol a rectangle or spotlight frames with no text OCR reads is sized from the largest shape drawn wholly inside the mark's box (24 grey levels off the box's background, at least 12 px, parts within 3 px joined, one the box's edge cuts or thinner than 3 px not counted; when nothing in the box can be sized, the box itself bounds it), its longer side through the camera, in whole px, against the same floor (04-E's link icons, 16 px at 1.00x; R620); a step's `icon_ok` waives it | `checks.READ_FLOOR_PX`, `READ_AIM_PX`, `checks.phone_floor` (module 07 on: `AIDV_M07_CHECKS=1`; before it, `zoom.named_floor_px` from Row Level on and `checks.MIN_READ_PX`, `SMALL_READ_PX` earlier); a step's `zoom.read`, `zoom.max`, `reads`; `camera.PAN_MAX_PX_S`, `PAN_SLOW_MAX_S`; `checks_r625` (`ICON_DIFF`, `ICON_MIN_PX`, `ICON_JOIN_PX`, `ICON_MIN_THICK_PX`), a step's `icon_ok` | R198, R202, R336, R345, R357, R469, R565, R620 |
| K8 | a drag whose drop lies nearer the recording's edge than title-safe's margin at the camera's cap plays at full frame through its line | `plan` (the camera's needs) | R274 |
| K9 | a label the zoom cuts off is the kit's term chip with the label alone, Courier New bold 56 px, within 200 px of the value, its own clip | a step's `values`; the exercise's `make_overlays.py` | R275 |
| K10 | a move waits until the ring has gone, 0.65 s after the click; one that brings the click into view ends before it; the camera holds from the click target's mark's draw to 0.65 s after the click (`marks.CLICK_RING_S`, the ring's full time, even where B4's `ring_until` ends the drawn ring sooner; R586: listed by `checks_r667` click_move, from the draw of the click's own box (an arrow or a highlight on the target: from the click only), or, where the click has none, of a box an earlier line holds for it (R499: that mark's `until_click` names the click's step); the planner's part: built, `camera.rings_from_box` and `rings_kept`, job Q1; where such a mark stays up through a zoom in on its target, R499 standing, the hold runs from the camera's arrival there to 0.65 s after the click, R675 (3): click_move counts from the arrival (the end of the last zoom in between the box's draw and the click), the zoom itself no move); since R651 nothing moves off a click until its ring's end plus 0.25 s and one frame (on by default; `AIDV_R651_CAMERA=0` gives the camera as before), a click whose picture moves on before then is listed, and a finished take's picture holds after the click (a step's `click_hold_s`) | `camera.wait_for_rings` (the last steps of `plan_shots`); `camera.RING_HOLD_AFTER_S`, `ring_hold_s`; `checks_r643.HOLD_AFTER_RING_S` (click_hold) | R301, R499, R586, R651, R675 |
| K1, K6 | a pan between two close shots sliding the picture more than 1,450 px goes out to rest and back in; a move that starts or ends at rest takes its normal length; the rest view is the rest shot of where the camera is going, held 1 s, each leg 0.5 s; R345's move stands beside K6's one move, and `pipeline.edit.r569` doesn't count it (R675 (5)) | `camera.too_far`, `FAR_HOLD_S`; `checks.check_camera` | R345, R675 |
| P14 | at most 2,500 px a second on screen, on average over the move's in-frame path, and the check lists one over 3,500 (the passed videos top out about 3,400; 04:28's 8,600 and 01:24's 27,000 drew the note); a move takes at least 0.3 s, a retreat 0.15 s; in-frame path from 40 recording px outside the frame; a jump of 12 px or more on screen in one frame where moves overlap fails | `plan.POINTER_MAX_PX_S`, `POINTER_MIN_S`, `POINTER_RETREAT_MIN_S`, `POINTER_ENTRY_PX`; `pipeline/edit/pointer_real.py` (the jump) | R352 |
| K11 | see K7 (R565: one floor) | see K7 | R336, R565 |
| K14 | a dialog framed whole when its words' median OCR height, at the zoom that frames it whole, is at least 16.8 px (Table round 3's New sheet and Edit title boxes, passed at 1.72x and 1.70x, measure 17.2 and 16.95 px); else its title strip and the part worked in at the rest zoom. A modal is a click that shades the page under 0.95 of its brightness | `pipeline.edit.dialogs` (`zoom.dialogs: "auto"`; `zoom.dialog_floor_px`) | R450 |
| K16 | the camera at rest from a drawn mark's draw start to 1.0 s after its draw ends (P7's hold minimum) | the mark's timing in the steps (its word); `checks_r52x.MARK_REST_S` (1.0), `MARK_REST_SLACK_S` (0.1) | R540 |
| K17 | inside a camera move (holds of up to 3 frames inside it): a frame under 5% of the move's median difference followed by one at 40% or more, both sides moving the same way; or a planned one-frame step of 30 px or more off a picture cut (the body's start counts as one) that turns back, or goes the same way at 4x a neighbouring move's speed. The planner: no such snap and no one-frame hold between two moves; a snap becomes one move of at least 0.5 s, walked back until no faster than K6's pan speed (1,450 px a second) or the move before | `pipeline.edit.r558` (`STALL_DIFF`, `RESUME_SHARE`, `JUMP_RATIO`, `JUMP_MIN_PX`, `MOVE_MIN_MEDIAN`), `camera.no_snaps` (`SNAP_MIN_PX`, `SNAP_RATIO`, `SNAP_MIN_MOVE_S`, `snap_speed_cap`) | R558 |
| G3 | Courier New for data at least 52 px. Beside the full-frame avatar in the opening (about 500 px of room): nothing under 40 px (about 28 px capitals); the picture uses fewer words or rounder figures rather than shrinking further | the tokens' `type`; the stage's pop-ups | R161, R458 |
| F1, G36 | a card's largest empty band, on the piece's held frame: rows or columns inside the card less 3% of its shorter side that hold no edge (a step over 18 levels between neighbours) and sit within 40 levels of the card's colour; over 0.25 of the inner height or width fails (starting values: 02-D D1's empty top measured 0.37 and 03-D D1's middle 0.34, failing; 03-C K1 0.08, passing; to tune on the six round 2s and module 04). A picture's scale against the largest that fits its free area: under 0.8 listed. The stage's roadmap and recap cards: their fill (the content's box over the inner box), listed worst first. The camera: the subject's share of the frame at rest against the phone floor, listed. The stage's cards (the batch of 2026-11-09; the six round 2s' cards went from 0.38 to 0.53 failing to 0.03 to 0.15): the rows' text scaled up to 1.25x to fill the card's width and the panel fitted to them (no fixed 750 px card); the outro's finished product cropped from the take's last frame (`stage.quick.outro_picture`'s box) and fitted under the recap rows, 24 px above it and 30 below, at least 150 px tall, in one of two layouts: B, the recap card from (720, 60) to (1824, 1020) with the captions upper left (x 96, 20 characters, 4 lines, a hard spot: C5), or C, the picture under the rows with the captions where they were; the layout that fills the card wins (the measure), David's pick wins over it | `pipeline.edit.space` (`BAND_MAX`, `EDGE_TOL`, `BG_TOL`, `INSET_FRAC`, `FIT_LIST`); `pipeline.edit.stage` (`ROAD_K_MAX`, `road_box`, `outro_picture`); the steps file's `stage.quick.outro_picture` (`box`, `layout`) | R532, R535 |
| G37 | 3:1 (WCAG 1.4.11) between the key marks' median colour and the colour in a 3 px ring right around them; under 3:1 against the ring's closest tenth in luminance is listed. On the house's dark brown card (#442511 as rendered) the accent orange #F16F05 measures 4.6:1; a mid gray #737074 2.8:1 and #5A5A5A 2.0:1 fail | `pipeline.edit.space` (`MARK_MIN`, `RING`); the piece's key colours in its data | R533 |
| G6 | exempt from 7:1: the GiddyUp logo, the giddyupdata.com write-on (`url.mov`) and the subscribe animation's "Thanks for Watching!", in their own colours; the take's own picture in the recap card (R539: Tableau's text, as in the body; `stage.in_outro_picture`, 2026-11-09) | X7's placement | R232, R235 |
| K3, S9 | exempt: `url.mov` as QuickArch03 places it (the tail of its "g" below title-safe, no sound cue, its last 4 frames fading into the hard cut to the logo) | X7's placement | R244 |
| G7 | panels, wells and chapter cards opaque | tokens 1.2.0 | R179, R194 |
| G9 | muted gold #d0b68b on the dark variant, copper headings #7b4622 on the light variant, teal #335964; the accent orange #F16F05 | `giddyup.tokens.json`; STYLE.md's colour table | R51, R180 |
| G11 | Segoe UI for headings and body, Segoe Print for word lists, Courier New for data; Inter, Caveat and JetBrains Mono stand in where those are missing (bundled with their OFL licences); the series card keeps its Quick Series face, Berlin Sans FB (Bold on the Copper Tide card, R264), as the original card does (R243) | `remotion/src/overlays/kit.tsx` font stacks; `remotion/src/overlays/fonts/` | R143, R148, R243, R264 |
| G12 | Courier New at about 64 to 66 px beside 56 px Segoe UI | the tokens | R187 |
| G15 | clear of each caption cue's own box as the plan placed it, until the overlay's exit starts; the planner keeps captions off the overlay round's pieces (`overlays_review.json`, placed as the newest round's cards) | `checks.overlay_captions`; `plan.review_keep_out` | R123, R155 |
| T6 | a choice panel's outline goes on the next option's word unless the manifest sets `chosen_until_word` | `checks.release_outlines` | R80 |
| T7 | an overlay's finished state holds at least 1.6 s before its exit (R603's house value: the median of the delivered rounds' holds, 2026-12-05); a mark keeps P6/P7's 1.0 s hold; a chapter card runs 3.2 s (its title in by 1.0 s, held 1.6 s, 0.6 s to leave: `hold_s` 2.4 plus the 0.2 s overlay tail and the 0.6 s exit), set once in code so every new round gets it; a video passed with a 3.0 s card keeps it, listed, never re-rendered (R680) | `checks_designed_overlays.HOLD_S`, `MARK_HOLD_S`, `CHAPTER_CARD_S`, `CHAPTER_HOLD_S` (each exercise's make_steps.py `CARD_S` and make_overlays.py `chapter()` read them); `finished_hold` | R603, R680 |
| G19 | the motion curve | STYLE.md | R131 |
| G22 | intro art made in three.js (R576; the four-way comparison of R575 done); Claude's best idea built into the intro, each other idea rendered to a folder for David; until R576 (2026-11-14) the ideas list was followed by small separate idea videos (Blender, Abacus, Remotion) of what David picked, one per idea, for him to pick or direct (R474). The side layout's presenter is the stage's left-third pose (David chose it over the small oval on 2026-11-17, passing Tableau J2 03-B and 03-C and asking for 03-A "like 03-B and 03-C"; R612, R636); the Quick Sight 2027 videos use the side layout for every intro (R635), the same pose as the Tableau J2 intros | the avatar steps file's `stage.quick.intro_layout` ("side"); `stage.py` | R474, R576, R612, R635, R636 |
| G23 | David's "Avatar David" art; about 3 s, four soft pulses; an opening piece that comes in earlier stays 48 px clear of the series card (R500) | the stage (`AvatarStage.tsx`); R500's clearance: `pipeline.edit.stage` `clear_of_series` | R324, R332, R363, R500 |
| G24 | the dim: black at 0.42, as the highlighter's; the panel that leaves the screen as it is: a dark panel with the gold border | the overlay manifest's `dim` | R368 |
| G29 | a picture that changes in place holds its first state at least 1.5 s (Claude's starting value; Table's bars at 00:07 are the first case); each opening piece starts to leave at least 0.5 s after the last word of the sentence it shows (the last word before its `until` word, or before the word the move lands on), the next piece taking its place within 0.5 s counting as a hand-over; the stop names the pause that passes with 0.3 s to spare (R615: 04-D's JN1 the model, 04-C's RL1 the case) | the avatar steps file's `stage.quick.asides` (an aside's `exit_early_why` waives R615 with the editor's reason); `stage` (`ART_AFTER_S`, `ART_HANDOVER_S`, `ART_PAUSE_SPARE_S`, `art_exits`) | R412, R615 |
| G40, S9 | the power-up: one short, soft, rising tone made in code (a sine with a little 2nd and 3rd harmonic, gliding C5 to C6 in 0.2 s, then a quick decay; 0.3 s; -30 dBFS peak before S1's gain, 6 dB under the click's peak, since a tone carries far more energy than a click: about 11 dB under the voice), on the edit frame of each zoom-keys press (Ctrl or Command with plus, =, or NumpadAdd; a step's `grows` overrides), on the camera's Clicks track; a press that follows within 0.3 s cuts the one before at its own start | `pipeline.edit.powerup_sound` (`DEFAULTS`, `ZOOM_KEYS`); the settings' `powerup_sound` (on by default); `plan.py`, `premiere.py` | R555 |
| V8 | David reviews in mpv with the house config (opens paused, holds the last frame, the time and frame number top left), one maximized window titled "<n> - <video>" (R564, replacing VLC); the review reel: one MP4 a sitting, each changed range from the review sheet's time table with 1.5 s either side, a banner naming the video, its time on the review file and what to check, an mpv chapter a range (R668) | `~\AppData\Local\Programs\mpv\portable_config\mpv.conf`; `research/reviews/LAPTOP_REVIEW_20261112.md`; the reel: `tools/review_reel.py <sheet.md> <videos folder> <out.mp4>` (built by job U4, R668) | R564, R668 |
| V10 | YouTube's altered-or-synthetic-content flag; the description opens: "The presenter is an AI avatar of David Baldwin, voiced by an AI clone of his voice. David designed this exercise and approved the script." David publishes (the pipeline's uploads stay private, R5), so the line goes in each round's review file. The avatar videos already published got the flag too, set on 17 through the API on 2026-10-31 (`research/avatar_options/FLAG_AUDIT_20261031.md`); a video with David's own voice clone and no avatar needs none | `pipeline.publish.youtube` (`synthetic`, on by default; `--real-footage` turns it off) | R334 |

## The checks

| Check | Measures | Rules | Where | State |
|---|---|---|---|---|
| line check | per line: OCR at each named word, full-resolution mark crops, item vs sentence, sentence-end pauses, silences, caption overlaps, framing; silences heard word to word (failed at 2 s); a box cut off at the recording's edge fails and one inside the frame there is reported as known; the overlay round's `cards.json` read for what is on screen (`--overlays=`) | S4, S7, W2, W3, C5, P4, T6, K3, K4 | `pipeline.edit.linecheck` | built |
| narration build | em dashes (no exception yet for quoted interface text: such a line is waived by hand), label pauses, sentence-end pauses; an exercise's own pronunciation entry that respells a term the series file sets (the same term any case, unless a plain copy; or a longer entry holding the term without the series' stand-in) stops the build before anything is voiced | S6, S7, W8, W9, W25 | `pipeline.narration.build`; `pipeline.narration.respell.series_conflicts` (R616, `tests/test_narration_series_r616.py`) | built |
| the clip's words | each voiced clip heard offline (faster-whisper) against its line's words, numbers and respellings allowed for; a clip that doesn't say its line stops `lines.json`; a false alarm, listened to, is kept with its reason (`clipwords accept <key> --why=`, R312) | S12, W9 | `pipeline.narration.clipwords`, run by `pipeline.narration.build` | built |
| script lint | the intro, body and outro as one script; sentence length; cue and click words; a click line with nothing after its click word, or only a control's noun ("the Properties icon"), and no line confirming the result, unless the step is marked `brief` (warns); a click target's label with too few words before it for its mark (about 2 s, from the newest voiced rehearsal; warns); no BRIEF.md, no script; three or more items given the same steps and the same value, only the item differing, not marked as a repeat (warns); a summarising line that doesn't name what's left or what each gets (warns); another video or the course named, or class talk (warns); a kept default named before a dialog's commit click (warns); a hyphenated name's spoken form against whether a video of the series types it (warns); a code name starting a sentence with no spoken pause (warns); the episode frame's words and the talk before the roadmap (warns); "join", "joins" or "joined" outside a step about joining datasets (R664, listed: `pipeline/narration/join_lint.py`). A step's `lint` keeps a finding seen, with its reason, listed apart | W1, W2, W6, W25, W31, W34, W35, W38, P6, T9 | `pipeline.narration.script` | built |
| click and pop pass | clicks above 4 kHz | S2 | `pipeline.narration.clean` | built |
| loudness | integrated LUFS, true peak | S1 | `pipeline.edit.loudness` | built |
| mix check | the final's mix measured: its joins and the logo outro's LUFS, true peak, the limiter's verdict, the silent ending (a Premiere project's export: also the logo's stereo) | S1, S10, S11 | `pipeline.edit.final_remotion` `mix_check`; `pipeline.edit.ppro.final` `mix_check` (Premiere) | built |
| ends in silence | the final's last 100 ms of sound up to its last frame (sound missing from it counts as silence): RMS of the louder channel under -50 dBFS, with the last second's decay reported | S11 | `pipeline.edit.tail` `ends_in_silence` (the Remotion final's mix check) | built |
| privacy report | OCR'd private text | X3 | `pipeline.privacy.report` | built |
| pre-flight | the capture screen, pointer, browser; Edge's Copilot, Favorites, split screen and sidebar buttons hidden (the profile button, its dot, extensions and the link preview have no setting found: printed NOT CHECKED) | X4 | `pipeline.preflight` | built |
| overlay lint and collisions | sizes, title-safe, arrivals during marks; G13 against click targets (from the click's sentence to its ring), marks and highlights, named terms and `about` boxes, a chapter card counting as the whole frame; G15 against the cues' own boxes; T6's outline; K9's labels. `cards` stops on them before any card is written (a manifest entry's `review.waive` names a reason); `check` tests what a version draws | G3, G13, G15, T6, T8, K9 | `tools/overlay_review.py check`, `cards` (`overlay_gate`); `pipeline.edit.checks` check_overlay_cover, overlay_captions, check_outlines, check_value_labels | built |
| an overlay over a changing chart | the recording under each overlay's screen box, four frames a second while it is up: 20% of the box changing (a chart drawing) fails | G13 | `pipeline.edit.checks` check_overlay_building | built |
| contrast | ink against surround on rendered stills (OCR text boxes), WCAG ratio; token pairs; R597: Windows OCR's word boxes turned back by its own text angle (it had turned them 12.8 degrees and failed six good labels) | C1, G6, G7, G9, V1 | `pipeline.edit.checks` tokens, text_contrast, see_through (in `overlay_review.py check`); `pipeline/privacy/winocr.ps1` (TextAngle) | built; a known word's box verified each run (R597): no code found, to build |
| alignment | per row capital tops and baselines, columns' left edges | G12 | `pipeline.edit.checks` alignment (in `overlay_review.py check`) | built |
| display time | each overlay's last part up long enough; collisions; an emphasis that shows no new text (`chosen_at`) is no last part; a hold stops at the next camera move only where its tail would cover something, and never runs into a chapter card | T7 | `pipeline.edit.checks` display_time, hold_for_reading (`overlay_review.py cards`, `check`) | built |
| captions over targets | every cue's box against every target, mark, highlight and named thing of an overlapping line, the line's `about` boxes (what it is about: a row, a list, the chart) while they count, and what its action brought up, from the result to the line's end (round 2b), through the camera | C2 | `pipeline.edit.checks` captions (in the line check) | built |
| caption moves | a cue in the same stretch of talk that leaves a spot which stayed clear, by the planner's own keep-outs | C4 | `pipeline.edit.checks` caption_moves (in the line check) | built |
| cue text | a line's text doesn't stand whole in the captions over it | W9 | `pipeline.edit.checks` cue_text (in the line check) | built |
| mark timing | each mark drawn after its own line starts; up at least the house minimum; names released for the next that come faster than that; none drawn under a click's ring, or finished under 0.25 s before one | P2, P6, P7, T8 | `pipeline.edit.checks` mark_timing (in the line check) | built |
| recording flaws | each typing step's field read at the end of typing against the text typed; error words after each action, on the frames the edit shows with its corrections in | X1, P9 | `pipeline.edit.flaws` (in the line check) | built |
| pointing | a sentence that points at something on screen ("that row", "the list", "the Data pane") has a mark, an `about` box or a framed dialog during it, or a stated reason; a mark covers a phrase only if it is up at it or comes later in its sentence | W3, K3, C2 | `pipeline.edit.checks` pointing (in the line check) | built |
| chapter cards | while a card is up only its own line plays and it names nothing; no mark or click under it; its length matches the `card_s` its line was planned for | G13, G20, S4 | `pipeline.edit.checks` cards (`overlay_review.py cards` stops on it) | built |
| privacy on the final | every blur's span and 2 s either side, on the final's own export, read by OCR against the words the recording shows under that blur (never written out) | X3 | `pipeline.privacy.final_check` (the chain runs it after the export) | built |
| named but not pointed out | the screen's OCR against each line's labels, quoted words and interface terms; R199's four kinds and repeats listed apart; an arrow points with its head; named text under 14 px listed; a step's own label read under 12 px is a K7 finding, and a `zoom: none` click step whose label measures under 14 px fails; from module 07 (R565, `AIDV_M07_CHECKS=1`) a name under 20 px fails as K7 on every video, at the rest too, under 26 px is listed, a landmark where a result lands is exempt, a video David passed lists it, and the precheck stops on it; a term only said while its line is about the whole, and one the planner records it couldn't reach, are listed with the reason (loop build 5c); names that start a sentence ("TMIN", "Dallas Fort Worth") count; a one-word term's prefix match only before punctuation | P1, K7, W15 | `pipeline.edit.checks` named (in the line check) | built |
| mark frames | each mark's box read on the frame where it is drawn: the label it names inside it, and for a result-place mark the field that landed (P4); the text it frames at least 14 px away from the rest zoom, 12 at it or in a view widened to fit (K7); from module 07, 20 px everywhere (R565); a label in the exercise's `checks.named_ignore` is listed ("K7 ignored listed", with its note), as the named check skips it: by its name, through the whole exercise (R625, V05B) | P4, K7 | `pipeline.edit.checks` check_mark_frames (in the line check) | built (named_ignore: R625, 2026-11-18; `tests/test_mark_ignore_r625.py`) |
| must read | each word in a step's `reads` measured on its line's frames: under 20 px fails, under 26 px is listed, one OCR can't read is listed for a look | K7 (K11) | `pipeline.edit.checks` must_read (in the line check) | built |
| values named while zoomed | a number the line names, found on screen while the camera is past its rest zoom, is in the step's `values`, so K9's labels can be checked | K9 | `pipeline.edit.checks` check_values_listed (in the line check; R643, 2026-12-02: to become a round precheck stop, listed on a passed video, waived in the step's `lint`) | built (lists); the stop: built, `pipeline.edit.checks_designed` k9_precheck, listed on a passed video, job Q1 |
| typed-field flicker | each typing step's field crop, frame by frame (A-B-A-B fails) | X2 | `pipeline.edit.checks` flicker (in the line check) | built |
| double breaths | inhales in the placed narration, a beat splitting one, pairs within 1.5 s | S3, S5 | `pipeline.edit.checks` breaths, `pipeline.narration.breaths` (in the line check) | built |
| frame sheets | stills from the round's MP4 every 2 s for the fresh review (R296), and what changed since the last round by kind (R313); in a Premiere project, Premiere's own frames | everything visible | `research/reviews/redshift_four_arm_20261028/sheets.py`, `tools/compare_rounds.py`; `pipeline.edit.ppro.framecheck` (Premiere) | built |
| the box's placement | every frame of each stay and fade against the captions, cards, marks, click targets, named things, the resting pointer and the keep-clear list; stays and hides long enough; the inset; before any render (R565), the same measure from the plan alone, the overlay round's picked cards and the whole of a whole R565 cut short or narrowed counted: a voice-only stretch over the ceiling with no corner clear for 4 s, and the body's first frame or the outro's last 0.8 s with no corner clear, are listed with the tracker's line (with module 07 on, the stage hands over there without an oval: the intro's avatar and the outro's stage fade, 0.3 s; off, the placement still stops on the last two); the placement's stays against the camera's moves: a stay over a move with the page's accent orange under the oval's ring (the final's own ring test, on the recording at the editor's keys) over 100 px a frame stops the placement before the final, caption grey there is listed (the final's scan clears it); a main body with no stay stops the placement and the precheck (R625, A3); on every rebuild of a video David passed `pip.run_passed` lists both A3 stops instead, as it does R665's (R675 (8), X6) | X6, C7 | `pipeline.edit.pip` (`pip_spans.json`, `move_ring_problems`, `no_body_stay`); `pip.precheck_corners` in `tools/overlay_review.py precheck` and `stage.precheck_quick` (module 07 on) | built (A3: R625, 2026-11-18, `tests/test_pip_stays_r625.py`); listed on a passed video: `pip.run_passed`, R675 |
| the oval scan | every oval frame its planned render's (or still's); nothing of a caption or mark within 12 px of the oval (grey or orange there fails unless the recording shows it at that place; on the intro's and outro's stage, only inside planned boxes); each hand-over between renders shifts the face at most 1 px; each stay's end against its last word (stills) | X6, C7 | `pipeline.edit.ppro.final_quick` `--scan`, `handovers`; `pipeline.edit.final_remotion`; `tools/stay_ends.py` | built |
| the avatar's stage | every third frame of each cue against the avatar's reach, the oval and the card; captions off the call to action's footage; the avatar's reach clear of the card; nothing drawn outside the oval while it is alone | C7, X7 | `pipeline.edit.stage` (`check_c7_quick`, `oval_alone`) | built |
| the intro's still stretches | a stretch of the intro over 10 s with nothing arriving (a pop-up, a card or its rows, a move, the series card) stops the stage before it renders; on a video already approved, a rebuild may pass on David's call, its reason kept (`--allow-still="<why>"`, in `check_still.json`, R294) | W7 | `pipeline.edit.stage` check_intro_still | built |
| by construction: the planner | beats, click sounds, click timing, caption placement, mark kinds and holds, the hidden pointer, the pointer still on held frames, cuts, time-lapses, transitions, holds, the panel variant | S5, S8, W2, C3, C4, P3, P6, P7, P8, P10, P11, T1 to T5, G8 | `pipeline/edit/plan.py` | built |
| by construction: the camera | resting zoom, full frame at navigation, linear moves, waits for a click's ring, no nudges | K1, K2, K6, K10 | `pipeline/edit/camera.py`, `remotion/src/camera.ts` | built |
| camera | a move under a click's ring; a mark drawn while the camera moves; a nudge | K6, K10 | `pipeline.edit.checks` check_camera (in the line check) | built |
| the pointer on held frames | frame by frame over each freeze and each correction whose box the pointer is in or crosses: the drawn pointer within 2 px of where it was on the span's first frame, except while it draws a mark there (its approach, drawing and retreat); the planner sets such a move off as the live picture resumes (`plan.hold_still`) | P11 | `pipeline.edit.checks` check_held_pointer (in the line check) | built |
| the pointer's pace | every pointer move's in-frame path over 3,500 px a second on screen, a drawn shape under 0.2 s, and a jump between two moves that shows at either end; a repeat's rest is exempt; the planner closes the gaps and sets a too-fast move off earlier (`plan.pace_moves`) | P14 | `pipeline.edit.checks` check_pointer_pace (in the line check) | built |
| name and code together | each step's `keep_in_frame` boxes inside the camera's frame through its line | K12 | `pipeline.edit.checks` check_keep_in_frame (in the line check) | built |
| by construction: the settings and tokens | the captions' look, the marks' look, the fonts | C1, P5, G11 | `edit_settings.json`, `giddyup.tokens.json`, `kit.tsx` font stacks | built |
| by construction: the edit layers | pointer, zoom, marks, captions and blurs drawn in the edit, never baked into the recording; each its own layer in a Premiere project | X3, X5 | `remotion/src/EditPass.tsx`, `pipeline.edit.premiere`, `pipeline.edit.ppro.project` | built |
| mid-sentence silence | from a line's last word to the next line's first where the first line ends mid-sentence (a comma, or no stop), failed over the house value | S14 | `checks.check_mid_sentence` (`plan.mid_sentence_silences`), in the measured checks' voice group, the line check, the overlay precheck and the planner's warnings | built |
| avatar face jump | each avatar render's face frame to frame: a one-frame jump in a silence on a held shot; the zoom into the oval moved to cover one just before it, any other at full frame or in the left third a stop | X10 | `pipeline.edit.face_jumps`, run by `stage.plan_quick` (the stage review and the final); cached in `runs/<id>/avatar/face_jumps/` | built |
| box cover | a rect mark, read on the frame it is drawn on (OCR lines), against the lists it frames: rows inside it, or the labels of the bars running into it. A row the line names outside the box fails. A line naming none (it is about the list) fails when 2 or more rows run on past one edge. A header doesn't count, and a step's `cover_ok` waives it | P4 | `pipeline.edit.checks_r52x` box_cover (in the line check) | built (R520) |
| caption over a box or dialog | every cue's box against each mark from its draw to its fade, and each dialog while it is up, every 0.2 s. A dialog's box is widened to the whole dialog the take shows, and ends when its title strip changes. Over a mark fails; partly over a dialog fails where a spot (the planner's nine, and three- and four-line wraps at the sides) stays clear, and is listed where none does; with the exercise's `captions.gap_read_ahead`, a dialog that opened in the gap before the cue and is still up at its first frame counts too, its finding saying so, and on a video the editor passed it is listed (C11, R108 review B3). With the exercise's `captions.mark_outranks_dialog` (R629), a cue over a mark where no spot is wholly clear stops when some spot clears every mark and click target (the dialog not counted), naming it; on a video the editor passed it is listed | C2 | `pipeline.edit.checks_r52x` caption_over (in the line check) | built (R521; the gap: R625 C11, 2026-11-18, `tests/test_caption_gap_r625.py`; the mark first: R629, 2026-11-19, `tests/test_mark_first_r629.py`) |
| zoom in and back | a zoom IN followed within 4 s (a zoom out: 1.5 s) by a move the other way that undoes under 90% of it, toward the same view (the two views share half). Past 1.5 s, when a new line starts its own target, listed, not failed. A fuller reversal is R509's blip: listed | K15 | `pipeline.edit.checks_r52x` zoom_back (in the line check) | built (R524; widened R537, 2026-11-09: 04-B's in, 1.6 s held, then 62% back out) |
| zoom stutter | two zooms the same way with under 1.0 s of rest between them | K6 | `pipeline.edit.checks_r52x` zoom_stutter (`camera_churn.stutters`, in the line check) | built (R537, 2026-11-09) |
| mark then move | a pan or zoom starting between a drawn mark's draw start and 1.0 s after its draw ends (0.1 s slack); marks on the step's click target (P6's) and highlights are skipped | K16 | `pipeline.edit.checks_r52x` mark_then_move (in the line check) | built (R540, 2026-11-09) |
| subject beat | the silence heard, last word to first word, before a line whose step has `"beat": "subject"`: under 1.0 s fails (S4's 2 s ceiling still holds) | S15 | `pipeline.edit.checks_r52x` subject_beat (in the line check) | built (R540, 2026-11-09) |
| a box drawn twice | two box marks on one box (overlap over 0.7 of their union) up at once or in the same step | P1 | `pipeline.edit.checks_r52x` mark_dup (in the line check); the planner drops such a copy (`plan.drop_duplicate_marks`) | built (R537, 2026-11-09) |
| drop then move | a pan or zoom starting after a drag's press and still under way at the drop, or losing the drop point, fails. One starting within the house hold (0.8 s, `zoom.drop_hold_s`) after the drop is listed | K15, P16 | `pipeline.edit.checks_r52x` drop_hold (in the line check) | built (R524); the hold after the drop listed until the planner holds |
| space | a card's largest empty band and its fill on a held frame; a picture's scale against the largest that fits its free area | F1, G36, X7 | `pipeline.edit.space` (`card`, `fit`) | built (R532): the tool; in the line check and the stage's checks: the batch of 2026-11-09 |
| marks' contrast | the key marks' colour against a 3 px ring around them, WCAG ratio | G37 | `pipeline.edit.space` (`marks`) | built (R533) |
| the camera's space | at each rest of 0.5 s or more, the subject (a result whole, else its marks, clicks and zoom boxes, from the plan) against the largest that fits title-safe, and the zoom against the phone floor's (a desktop app's rest zoom where the plan records one, R565); listed worst first under 0.8 | F1, K7, K11 | `pipeline.edit.space_camera` (`camera_space`, in the line check's marks group) | built (the batch of 2026-11-09): listing only |
| a voice clip cut by the engine | each clip's last 300 ms: a word cut off or still running at the file's end fails; a breath cut in the trailing silence is listed (in the narration build too, report only) | S12 | `pipeline.narration.tailcut` (`voice_tail`, in the line check's voice group; `build.tail_cut`) | built (the batch of 2026-11-09) |
| the real mouse | on a desktop take, the drawn pointer against the logged real mouse where Tableau shows it; and on every take a one-frame jump where moves overlap | X4, P14 | `pipeline.edit.pointer_real` (`pointer_real`, `pointer_jump`, in the line check's marks group) | built (the batch of 2026-11-09); the planner's overlapping moves (`pipeline/edit/marks.py`) not fixed yet |
| a run of zooms | three or more changes of zoom direction within 10 s; the whiplashes the planner kept, listed | K1 | `pipeline.edit.camera_churn` (`camera_churn`, in the line check's marks group) | built (the batch of 2026-11-09) |
| listed items that stop before a round | a pan too far to slide (check_camera's R345), a zoom out and straight back in that the planner kept (camera_churn.kept, a dip under 5% left out) or a run of zooms changing direction three times in 10 s (camera_churn.churn), a click 1.0 s or more before its name starts (a drag left out), and a box line through a neighbouring row of the same kind (an MDY box through MY: the crossed word reads alike, 2 px or more into its letters); each a stop in the precheck with module 07's switch on; listed without it, on a video the editor passed, or where the step's `lint` names it with the editor's reason ("R345", "R509", "W2 early", "P3") | K1, W2, P3 | `pipeline.edit.round_lints` a2_stops (the precheck and the plan-try); `pipeline.edit.checks_r52x` check_stroke_text's like rows (m07_lints) | built (R625 A2, 2026-11-18; `tests/test_precheck_stops_r625.py`) |
| the opening art's exit | each opening piece's exit against the aligned end of the last word it shows: under 0.5 s after it stops (a note without module 07's switch, for the paid Quick Sight intros; listed, "R615 approved listed", on a video the editor passed, R108 review B2a), with the pause that would pass | G29 | `pipeline.edit.stage` (`art_exits`, `art_exit_stop`, in `plan_quick`: the stage precheck's dry plan and the build) | built (R615, 2026-11-18; `tests/test_stage_art_exit_r615.py`) |
| a spotlight's contrast | each spotlight's lit regions against their dimmed surround on the recording, at the middle of the hold: under the floor stops (an arrow marks it; listed on a video the editor passed, R108 review B2a), near it is listed | P2 | `pipeline.edit.checks_r625` spot_contrast (in the line check, the R625 group) | built (R619, 2026-11-18; `tests/test_checks_r625.py`) |
| an icon's size | a rectangle or spotlight that frames no OCR text: the largest shape drawn wholly inside it (or, nothing sizable, the box itself), through the camera in whole px, against the phone floor; a video the editor passed lists it, one past the camera's cap is listed | K7 | `pipeline.edit.checks_r625` icon_floor (in the line check, the R625 group) | built (R620, 2026-11-18; `tests/test_checks_r625.py`) |
| a click's ring against what it closed | each left click's target on the recording (its logged box cut to the ring's 88 px, and the whole box) against every frame the viewer sees after the click: under 45% of its text and lines in place in both for 2 frames, it has gone; the ring showing over 0.3 s past that, or a box on the target fully faded over 0.25 s past it, stops (`ring_until: "shows"` ends the ring; a box released at the click); the target as it was is read two frames before the click in the recording's time, so a cut just before the click can't give it another screen; closing clicks with no recording to read are "P6 not run" (listed on a passed video), never a silent pass (R108 review B2b) | P6 | `pipeline.edit.checks_b625` ring_close (in the line check, the B625 group) | built (R625 B4, 2026-11-18; `tests/test_checks_b625.py`); the planner's default for every closing click is designed, not built (X05's DONE_X05.md) |
| a mark on every click target | every clicking step whose line names its click word has a rectangle, spotlight or arrow on the click's target while its line plays or its ring shows; else its `not_pointed` entry for the word, `brief`, or a `marks_ok` reason, or it stops | P1 | `pipeline.edit.checks_b625` click_mark (the B625 group) | built (R625 B5, 2026-11-18) |
| a list option's mark before the click | a mark on a click's target drawn at or after the click and whole 0.1 s or more after the click closed it (ring_close's measure) stops (the mark's `before_click: true`) | P6 | `pipeline.edit.checks_b625` list_mark (the B625 group) | built (R625 B6, 2026-11-18) |
| a result announced before its click | a sentence that says a result ("opens", "appears", "pops up", "is added", "closes", and the like; not "the list that opens"), its clause starting 0.3 s or more before one of the step's own clicks, stops (the fix is in the script: the click's cue word earlier, or the clause after the click) | W2 | `pipeline.edit.checks_b625` result_lead (the B625 group) | built (R625 B7, 2026-11-18) |
| the drawn pointer's rest | each rest of 2 s or more while a line plays, inside the camera's frame: the pointer's outline (36 px tall in recording px, drawn in source space) over a quarter of a letter of a word the line says (OCR) or of text within 40 px of the box it has just drawn stops (`pointer_park`: a point beside it, or "hide"); the finding names the step whose `pointer_park` reaches the rest (the rest's own step when the line's step moves later); the park waits for a click inside the rest and leaves alone a rest that ends on a click or press (R108 review B2b) | P20 | `pipeline.edit.checks_b625` pointer_rest (the B625 group); the fix `pipeline.edit.pointer_real.park_moves`, called by the planner before `pace_moves` | built (R625 B8, 2026-11-18; `tests/test_pointer_park_b625.py`; a plan-try on 04-D moved only the two parked steps' pointer) |
| a drag's arrow | each drag arrow whole (drawn to its fade) 0.6 s at least (the exercise's `marks.drag_arrow_hold_s`), and a right-drag or a drag that waits for a window has its drop arrow (`at_drop`), or it stops; the planner ends a drag's arrow at a cut as it ends a ring (`plan.cut_drag_arrows`; on plan-tries of 04-A to 05-A with 0.6, the one cut inside a fade, 04-E p1.03's, is an R128 still cut, identical frames, and stays) | K15 | `pipeline.edit.checks_b625` drag_arrow (the B625 group) | built (R625 B9, 2026-11-18; with the setting at 0.6, plan-tries on 04-B and 05-A: only the drag arrows changed, every finding cleared; the setting came back out of 04-A to 05-A when David passed them as they were, R626) |
| the B625 group as a whole | the six checks above run in every line check (`--only=` names them); on a video the editor passed they list; a step's `marks_ok: {"<check>": "<reason>"}` waives one with its reason; a check that raises reports "<rule> not run", a stop, and the other five still run | P1, P6, P20, W2, K15 | `pipeline.edit.checks.run_edit` (group B625) | built (R625, 2026-11-18) |
| R675's checks | a mark still up at the first word of the next line whose step marks or clicks something outside its box, an overrun the floor forces no fault (mark_gone); a stand-in card against its click's ring, only for a card tagged `stands_in` (card_ring); a click's box marked again in the next line (mark_again); a box whole only after the pointer reaches its target, a hover's included (not a box the pointer draws itself) (box_early); a silent step's key named in the line playing at its press or the line either side, said more than 1 s (`KEY_SAID_S`) from its press (key_said, from the run's log); an aside card in the caption band, outside title-safe (where the exercise sets `zoom.safe_px`) or under the pointer's tip (aside_clear): each listed, never a stop; waived by a step's `lint` under the rule's key: `R594` (the mark's step), `R589` (the clicking step), `R499` (either step), `R592` (the box's step), `R588` (the silent step), `R590` (the card's step); a check that can't measure (no overlay round, no run log, untimed words, a card with no box) is listed as not run | P1, P6, P7, W40, G15, X9 | `pipeline.edit.checks_r675` (mark_gone, card_ring, mark_again, box_early, key_said, aside_clear; with the marks checks, so in the line check; card_ring and aside_clear need the overlay round's layers) | built (R675, job V2, 2026-12-04; `tests/test_checks_r675.py`, `tests/test_result_pacing_r675.py`) |
| a try of the plan | the planner on a variant of the steps, then the round's whole precheck on that plan in memory (the same function the round's precheck runs, `overlay_review.precheck_findings`), every stop printed wherever it falls; nothing written under the run or the exercise; about a minute on a 9-minute video; it exits 1 on a stop, 2 when a run file changed, 3 when its last line is UNCHECKED (a check that didn't run, every finding that says "not run" counted, or `--no-precheck`), 0 only with every check run and no stop, the UNCHECKED line naming what didn't run (R108 review B2a), and what the precheck printed is kept in `<out>/checks/precheck_try.log` (review A) | V1 and every rule the precheck stops on | `tools/video_round.py plan-try` | built (R625 A1, 2026-11-18; `tests/test_plan_try_r625.py`) |
| a refused caption pin | a pin the planner refused (a line's `caption` override or a step's `caption_spot`) with what it would have covered: the thing, its box on the frame and when; the plan's warning and the cue's `pin_refused` say the same; listed, never a stop | C2, C3 | the planner (`plan._place_one`, `covers_what`); `pipeline.edit.checks_r52x` check_caption_reason (the line check and the precheck) | built (R625 C12, 2026-11-18; `tests/test_caption_pin_reason_r625.py`) |
| a caption over its line's text | each cue's box against the recording's words (OCR) inside the line's subject while it plays, read every 0.5 s through the camera: an `about` box (every word) or a dialog the shot frames or that opened in it (only words that share one of the line's own words); a word is covered when the box reaches 10 px across and past its middle, two reads in a row. A cover with a caption spot clear of that text, of the planner's keep-outs and of what opens under the cue stops, naming the spot; listed where no spot is clear, on the editor's own corner (R521), on a passed video, where a step under the cue has `"lint": {"C11": "<why>"}`, or without module 07's switch | C2 | `pipeline.edit.checks_r52x` check_caption_text (under caption_over, in the line check) | built (R625 C11, 2026-11-18; `tests/test_caption_text_r625.py`; 04-D r3's Drop Field caption found; none on the seven current plans) |
| a held shot's edges | each held shot (the camera still 1 s or more), at its middle (and its quarters over 6 s), the view's inner edges on the recording: a word the edge leaves 1.5 letters or less of (OCR), ink with no word cut by the edge (no deeper than 24 px, 4 to 48 px along it), or ink between a window's side and the edge (within 30 px); cut words with more on screen, rows cut at the top or bottom and lines along an edge are listed. Listed by default; with `AIDV_C10_STOP=1` (and module 07's switch) a side edge in a shot held 2 s or more stops, not on a passed video, unless a step playing has `"lint": {"C10": "<why>"}`. Review B3 read the 55 such on 04-A to 05-A (passed since, R626, so there they list): 2 OCR noise, about 8 a hex map's own cell borders, about 10 a pill shelf running on, and a narrower box moves nothing on a view pinned to the screen's edge (its fix text says so) | K18 | `pipeline.edit.checks_c625` check_edge_cut (in the line check, the C625 group; `--only=edge_cut`) | built (R625 C10, 2026-11-18; `tests/test_edge_cut_r625.py`; 04-B r3's "n", r4's "e" and r5's tick found, the tick still on r7); whether it stops is the editor's call |
| the span preview | its exit code is the verdict's, a fault after the verdict a warning; a camera move the frame map would break (a span's edge inside it, a frame repeated or skipped) rendered whole with 2 s either side; a scan flag on a frame copied from the last final compared with that final's scan there: passed there, listed; no record or flagged there too, a stop (the oval scan's ring and worst_match flags only: its sync and hand-over flags, which the copy's own frame map can cause, R558, privacy and sound are never excused); `video_round` takes a written verdict's code when the span render crashes after writing it | V4, X6, K17 | `pipeline.edit.span_render` (`conclude`, `leave`, `keep_moves_whole`, `copied_scan_flags`, `COPY_EXCUSABLE`); `tools/video_round.py` (`span_exit_rc`) | built (R625 F, 2026-11-18; `tests/test_span_exit_r625.py`, `test_span_moves_r625.py`, `test_span_copied_r625.py`) |
| one Tableau | which Tableau is the pipeline's (pid, exe and start time against the session file); left hidden between takes (no window, no taskbar button: nobody can open, use and close it unseen, R108 review B2a); whether it is as the last take left it (`session.untouched`: its windows still hidden and its own, the workbook the take left, nothing else shown), else shown on the taskbar, handed over and a launch (`tableau_handed_over.log`; one handed-over still running warns, two stop the take before it launches); the reuse verified step by step (the workbook closed, the start workbook's path read back, its first picture against a fresh launch's), the licence dialog by title and text; anything unverified closes the pipeline's own Tableau and launches | X4 (R624) | `pipeline.desktop.session`, `pipeline.desktop.take` (`open.json` in the run folder) | built (R624, 2026-11-18; `tests/test_desktop_one_tableau_r624.py`; three rehearsals in a row reused one Tableau, and again hidden, r12 to r16: a launch, three reuses, a hand-over once its window was shown) |
| the disk and the temp folders | a round, final or span render doesn't start with under 5 GB free on C: (TEMP's drive) and says to run `research/tj2_04/sweep_temp.py`; every line check, overlay round and `video_round` step removes its own `aidv-render-*` folders, pass or fail (the renderer's Chrome still holds its profile when a Remotion script exits, so the script's own removal failed: 1,297 folders and 259 MB free on 2026-11-17); `round --from=chain` moves a failed chain's `overlays_review_rN` and `pip_review_rN` aside itself | V1 | `tools/video_round.py` (`disk_floor`, `run_step`'s scope, `chain_leftovers`); `pipeline/edit/render_tmp.py` | built (R625 F, 2026-11-18; `tests/test_render_tmp_r625.py`, `test_round_disk_chain_r625.py`) |
| the plan's stills | a plan (a round's or a plan-try's) as stills before any render: each line's start, every mark once drawn, its middle and end, on the render's own frames, with the marks, the caption's box and the exercise's own cards (never another video's); `check` compares the picture with the line check's rendered stills (a median over 0.2 s off fails) | V2 | `tools/plan_stills.py` | built (R625 F, 2026-11-18; `tests/test_plan_stills_r625.py`; on 04-D's render the median offset was 0.0 s) |
| named but not marked | a thing on screen the line names (its labels, a quoted term, a capitalised name the screen shows, a set noun; or a window, visual or new thing the clause describes) with no mark on it while its sentence plays stops the round; waived by the step's `lint` (`R643`) or a `not_pointed` phrase; listed on a passed video | P1 | `pipeline.edit.checks_r643` named_mark | built (R643, job K4; job L5's matching) |
| a caption over the panel worked in | a cue over a side panel (or a list the line names as where it clicks) while a step working in it plays, 24 px wide or more, when a caption spot stays clear: stops; listed on a passed video; waived by the step's `lint` (`R650`) | C2 | `pipeline.edit.checks_r643` panel_caption | built (R650, jobs K4, L5) |
| a click held until its ring has gone | a click whose picture (the pointer's move off it, a camera move carrying it, a cut) moves on before its ring has gone and 0.25 s more: listed; fixed by the step's `click_hold_s` | K10 | `pipeline.edit.checks_r643` click_hold | built (R651, job K4) |
| a gap inside a name | a gap over 0.15 s between two words of a name in a line's voice, as played: listed | W41 | `pipeline.edit.checks_r643` name_gap | built (R653, job K4) |
| a mark shown whole | a box's outline within 12 px of the frame's edge or off it: listed; a box or lit region the camera shows less than whole for 0.2 s or more: stops (waived by the step's `lint`, `R661`; listed on a passed video) | P4 | `pipeline.edit.checks_r643` mark_edge | built (R661, jobs L2, L5) |
| a cue moved with its step unchanged | a cue whose corner, lines or cut differs from the last round's when its step didn't change: listed | C4 | `pipeline.edit.checks_r643` cue_moved | built (job L5) |
| a box's order and cover | a box on its step's click target whole before the click or the drag's press (box_order); a box round the visible part of what the line names (box_cover) | P4, P6 | `pipeline.edit.r567` | built (R567) |
| one camera move | a pan then a zoom (or a zoom then a pan) within a second, a zoom out and back in, a speed that changes 2x or more partway, a detour: stops in the precheck (a detour whose far view holds 1.5 s while a new line names the next target, and a pan the frame's edge eases: listed; R345's out to rest and back in, `camera.too_far`, which stands (R675 (5)), and two zooms the same way, K6's `zoom_stutter`, aren't counted); the planner merges them (`camera.one_move`) | K6, K5 | `pipeline.edit.r569` | built (R569) |
| a clean voice | a click or glitch before a line's first word, a drop-out inside a line, a line said twice: stops the round, in the precheck and on the final's sound; the final's audio gate runs it (without the hearing) with S4 on the mix before the picture is drawn (`AIDV_AUDIO_GATE=0` turns it off) | S12, S14 | `pipeline.edit.r572`; `pipeline.edit.audio_gate` | built (R572) |
| a saved item's name | a line that clicks a saved item's row without its on-screen name, or with a hyphen in it not spoken "dash", stops the narration build before voicing, is listed by the script lint and stops the precheck; a click on the row before its whole name and the beat stops the precheck; both listed on a passed video; waived by the step's `lint` ("R639" or "R640") | W36, W2 | `pipeline/narration/saved_names.py`; `pipeline.edit.round_lints` r639_r640 | built (R639, R640) |
| click targets under captions | every click target, silent steps' too, against every caption up in the second before its click: stops (a small target on any overlap, a region when the caption covers 30% of it); listed on a passed video; waived by the step's `lint` ("R629") | C2 | `pipeline.edit.round_lints` r629_targets | built (R629) |
| less camera movement | a mark drawn while the camera moves it on screen; a camera move carrying a click's point before the click's mark and ring are whole; for a box an earlier line holds for the click (R499), from its draw, or from the camera's arrival where it zooms in to it (R675); a pan between a panel's title mark and the next line's target when both fit at the phone floor: listed, never a stop; waived by the step's `lint` (`R667`). A click made off the screen (the camera has left it) stops the round before render; a step waives it only with its `lint` `R667` and a written reason; on a video already passed it is listed (R680) | K6 (K10, K12, K16) | `pipeline.edit.checks_r667` (draw_moving, click_move, title_pan; with the marks checks); the off-screen click's stop: `pipeline.edit.checks_designed` click_off_screen, in the round's precheck | built (R667, job U4); the planner's own part (`camera.py`): built for a mark's drawing and a click's ring (`draws_kept`, `rings_from_box`, `rings_kept`, job Q1); the title pan to build |
| independent visual review | stills at every line, mark, caption and overlay against Part 1, with the edit as text (`tools/plan_timeline.py`) | V2 | a fresh Claude subagent | each round |
| outside frame review | blind findings by timecode | V5 | `tools/video_review.py frames`, `argon` | only when David asks |
