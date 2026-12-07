# Create a video: the order of work

From one exercise in a course manual to a finished, checked Remotion MP4 ([R327](RULES.md#L1992), R446: Remotion
makes the final; a Premiere project only when David asks). Claude follows this file, mostly unattended.
David does two things: he signs in to Quick Sight by hand, off camera ([R110](RULES.md#L1912): login left out, the
video starts signed in), and he reviews the result: since [R277](RULES.md#L1452) and [R288](RULES.md#L1591) a
Remotion-only MP4 he watches and talks through ([R297](RULES.md#L1647): a rough pass, his spoken review, a second
pass, then the avatar), with a Premiere project only when he asks ([R73](RULES.md#L725)). A first draft is built in
one shot, as Athena's was ([R245](RULES.md#L1106): no checkpoints, Claude decides everything, the avatar a still
picture for the whole video, Claude picks the overlays, R445: with no other models). Each stage also says what changes
when the avatar is rendered.

**The goal ([R261](RULES.md#L1318)): no human intervention, end to end.** Every point in a build where David was
needed, or where Claude made a call no script makes, goes into [`docs/INTERVENTIONS.md`](docs/INTERVENTIONS.md) (one
section a build: the stage, the kind, what happened, what automating it would take). Write the row when it happens,
not at the end.

[`VIDEO_RULES.md`](../Global%20Assets/VIDEO_RULES.md) says what a video must look like, and every check and review
reads it ([R188](RULES.md#L1851): one rulebook for every video). `RULES.md` holds David's decisions (only his become R
numbers). `GOTCHAS.md` says how the tools misbehave; `CLAUDE.md` has the hard limits and every command. This file is
the order of work. Paths are from `D:\Videos\AIDrivenVideo`: `<ex>` is the exercise's folder, `<prefix>` its
`run_prefix`, `<run_id>` the take's run folder, `<approved>` the review folder that holds the cut.

## The one-shot defaults

Where a stage below normally waits for David (its **Gate**), Claude decides. Every call goes into
`exercises/<ex>/ONE_SHOT.md` (the stage, what was decided, why, the rule or gate it stands in for, and its timecode on
the MP4 once there is one; [R106](RULES.md#L634): a time for David is a timecode on the video he watches, and a marker
there only in a Premiere project). `ONE_SHOT.md` also holds the measures: hours by stage (start and end, as
`docs/TIMING.md` logged the CSC13 test), money by stage, the first-pass overlay keep rate (pieces David keeps
unchanged, of those Claude built), his notes per minute of the finished video, and the retakes.

## Naming, and the files a new exercise needs

The exercise folder is `exercises/<ex>/`, named exactly as the steps file's `exercise`. For Athena:
`exercises/qs1_section_b_athena/`, `run_prefix` `qs1bathena` (letters and digits only: the schema refuses `_`), line ids `qs1bathena.p1.01`. `pipeline.s1` names a
take `runs/<prefix>_<yyyymmdd>_<tag>_takeNN` from the steps file (`steps_full.json` gives the tag `full`). A take's
account snapshot is `runs/_<prefix>_before_takeNN.json`. Everything under `runs/` is git-ignored; the exercise folder
is tracked text.

| File | What it holds | How Section A's was made |
|---|---|---|
| `BRIEF.md` | the exercise read: steps, commentary, traps, the walk's findings | new (Section A worked from the docx directly) |
| `steps_full.json` | one action and one line per step (SPEC §4); marks, `whole`, `zoom` (`zoom.read` and the step's `reads` for what the viewer must read, K11), `after`, `during` | Claude, from the manual, after mapping every screen live at 1912x996; `drop`, `not_pointed` and corrections added after the take |
| `voice.json` | the ElevenLabs clone (engine, voice, model, `label_pause`, `sentence_pause_min_s`) | copied from the CSC13 test's `voice_clone.json`; its `word_timing` "engine" is for Section A only |
| `pronunciation.json` | display text to spoken text, per term | by hand, beside the shared `exercises/pronunciation_common.json` |
| `edit_settings.json` | pacing, cuts, zoom, captions, marks, privacy patterns, click sound, loudness | the dashboard exercise's, tuned (its `qs1_note`), with 48 px captions and the account-name pattern |
| `lines.json` | every voiced line: key, text, length, word times | written by `pipeline.narration.build`, never by hand |
| `avatar_<prefix>.json` | the intro and outro lines, the `heygen` block, the `stage` block (roadmap rows, series card, subscribe) | Claude's draft from the episode frame ([R30](RULES.md#L160)), approved by David ([R203](RULES.md#L2007): the intro and outro as drafted, with the call to action); `stage` grown over stage rounds 3 to 7 |
| `overlays_review.json` | the overlay manifest: each piece's line, words, props, route | from the overlay plan and the shortlist (`docs/OVERLAY_BUILD_PLAN_qs1a.md`) |
| `pip_presence.json` | the moments the box shows around (line id, first words, kind, tier) | drafted by Claude from the narration: 34 moments, 16 in tier 1 |
| `pip_keep_clear.json` | what a sentence is about that no measure sees: times on `<approved>`, recording-px boxes | by hand, from round 6's visual reviews (six items) |
| `ONE_SHOT.md` | Claude's calls and the measures (above) | new |

## Before you start

- [ ] **No paid call without David's yes:** the HeyGen coins-badge total ([R242](RULES.md#L1074)), an ElevenLabs
  re-voice past its plan (`--max-units`), any image model, any outside review ([R311](RULES.md#L1799): only when he
  asks; [R445](RULES.md#L2924): Claude asks first when it thinks one would help). The overlays use no paid model since
  R445 (Section A's swarm build cost about $8.20, R149; the frame review about $5.40, R193: history).
- [ ] **Money left** (2026-10-27): ElevenLabs Creator, 125,835 characters a month to 2026-11-27 (the Athena and S3
  re-voice used 10,609); Google's Gemini API prepaid, for the frame review ([R262](RULES.md#L1329)), no balance API;
  OpenRouter about $3.65; Abacus credits ([R217](RULES.md#L847): images on Abacus first); HeyGen Pro plan credits
  (unused until a video is locked, [R252](RULES.md#L1307)).
- [ ] **The account:** the data there, the orphans gone (stage 1), a `qs_cleanup.py` snapshot before every take (stage
  6); Quick Sight signed in; its AWS access working (the manual walk of 2026-10-13 made every Section B data source).
- [ ] **The browsers and OBS:** Quick Sight's Edge on CDP 9335 ([R113](RULES.md#L1924): its own profile and port;
  R330: it may be signed in to Microsoft, with sync off); the workshop's 9333 left alone; Abacus 9337 only for images; HeyGen 9338 only for a
  rendered avatar ([R226](RULES.md#L927)). Never touch a sign-in ([R4](RULES.md#L30)). OBS on 4455 with its own `AIDV`
  profile (`python -m pipeline.capture.obs` switches, reports and switches back).
- [ ] **Premiere, only when David asks for a project** (R327): `python -m pipeline.edit.ppro.bridge ping` shows no
  project open. Claude builds only into new folders and never closes a project it didn't open
  ([R104](RULES.md#L625)); it may restart a stuck Premiere with none of David's open ([R230](RULES.md#L954)).
- [ ] **Disk:** check D: first (`df -h /d`): a Remotion-only run took 45 GB (Redshift), a Premiere one 70 to 80 (S3,
  Athena), and D: was down to 40 GB free on 2026-10-29, when Section A's finished run (141 GB) was archived to
  `G:\aidv_archive\runs\` (slow: archive only) and the R119 cleanup list deleted. Earlier figures: Section A's run
  folder reached 92 GB at its review (99 GB later); on 2026-10-27 C: had about 352 GB free, D: 323,
  G: 945. Exports go to `G:\aidv_scratch\exports`. Keep `TEMP` and `TMP` on C: for anything that renders through
  Remotion (G: is exFAT, and Chrome's blob store under TEMP fails there: GOTCHAS, "Don't point TEMP at G:"); the
  render scripts remove their own temp folders. Clean as you go (stages 8 and 12).
- [ ] **The code** ([R246](RULES.md#L1121): the gaps were fixed before the one-shot, `docs/GAPS_PLAN_one_shot.md`;
  any further change gets Fable's review, [R108](RULES.md#L731), and the CSC13 gate:
  `python tools/regress_csc13.py --tag=<tag> --known=runs/_scratch_csc13_base/known_r477.json`; `--tag` is required).
  What a new exercise passes instead of Section A's defaults: the overlay harness's `--review=<review folder>` (stage
  9), `pipeline.edit.pip_render plan --steps=` (required), and for a rendered avatar the HeyGen scripts' flags
  (`heygen_body.py` titles its drafts "<run_prefix> body <id>" from the plan, `--title-prefix=` to override;
  `heygen_stage.py --upload=<folder> --drafts=<drafts.json>`; `stage_check.py --room=<cityscape png>`).
  `tools/remotion_ctas.py` finds the outro's line by its id in any `exercises/*/lines.json`.

## 0. Read the exercise

- **In:** the manual (`...\QuickSight1\Course Design\QuickSight Journey 1 - draft.docx`, read-only like the workshop
  folder, [R1](RULES.md#L14)); `Course Design\automation\WALKTHROUGH_FINDINGS.md` (Athena: rows 27 to 42); David's own
  video of it (Athena: `D:\Videos\QuickSight\Connect To Athena.mp4`, 6:10, though the manual has changed since some of
  them: the manual rules); the walk's scripts (`Course Design\automation\_work\`, `ex_*.py`), which name locators;
  `docs/ONE_SHOT_athena_review.md` 4 to 7.
- **Do:** `mkdir -p runs/_<prefix>_manual && pandoc "<manual>.docx" -t gfm --extract-media=runs/_<prefix>_manual -o
  runs/_<prefix>_manual/manual.md`, then write `exercises/<ex>/BRIEF.md` from the exercise's section only: its steps
  by the manual's numbers, the parts (two or three), the commentary worth a line or a graphic, Troubleshooting's traps,
  the walk's findings, what the manual gets wrong and how the video covers it ([R118](RULES.md#L1949): the video may
  show steps the manual doesn't have; the manual stays as it is), the exercise's own terms to pronounce (the series'
  spellings, such as Quick Sight, IATA and JSON, are in `exercises/pronunciation_common.json`). A teaching point says
  what the screen shows, not a cause the video won't explain ([R307](RULES.md#L1773): Redshift's "the class workgroup
  is publicly accessible" seeded a line that implied the wrong cause).
- **Out:** `BRIEF.md` (tracked); the raw extract in `runs/` (ignored).
- **Check:** every manual step of the exercise is in the brief, and every commentary point worth a line or a graphic
  (S3 had no brief, so the manual's manifest commentary never reached its script); it holds no password, account
  number or email. No exercise is scripted without a BRIEF.md ([R313](RULES.md#L1826)). **Gate:** none.
- **Traps:** the manual's Login page prints the class password: never copy it anywhere. The course material never goes
  public ([R109](RULES.md#L1906)); `tools/blueprint.py`'s `NEVER` list keeps every `exercises/qs1_*` folder out of
  the blueprint (it had named only Section A's until the notes pass, 2026-10-29).
- **Time / cost:** not logged for Section A; free.

## 1. Clean the account

- **In:** the manual walk's orphaned "Athena-Feb2021Flights" copies (two data sources, two datasets), which R245
  deletes before the take.
- **Do** (the account id is never printed: `qs_cleanup.py` masks it):
  ```
  aws glue get-table --region us-east-1 --database-name quicksight_class --name feb_2021_flights --query "Table.StorageDescriptor.Columns[].Name"
  python tools/qs_cleanup.py orphans --name=Athena-Feb2021Flights --before=2026-10-14          # lists, deletes nothing
  python tools/qs_cleanup.py orphans --name=Athena-Feb2021Flights --before=2026-10-14 --yes    # datasets, then sources
  ```
- **Out / Check:** the dry run lists the walk's two datasets and two data sources (2026-10-13, 11:49 to 11:53 and
  22:54 to 22:58 CDT) and nothing else; the `--yes` run deletes them, each logged in `runs/qs_cleanup_log.jsonl`; run
  the dry form again: nothing listed. The table has the ten columns the manual uses; a line in `ONE_SHOT.md`.
- **Gate:** David's, given: R245 extends [R119](RULES.md#L1956) (Claude deletes only what its runs create) to these, once.
- **Traps:** run `orphans` once, now, before any rehearsal or take: its date keeps the one-shot's own objects out, and
  a later `--before` would take them. A dataset a live analysis, dashboard or other dataset uses is kept, and so is a
  data source a remaining dataset uses. Since [R280](RULES.md#L1496) the account holds only what a student would have
  at that point in the course; anything a later exercise makes goes too (the Redshift fixes below).
- **Time / cost:** minutes; free.

## 2. Map the screens and write the steps

- **In:** `BRIEF.md`; Section A's `steps_full.json` as the model; `schemas/steps.schema.json`.
- **Do:** `python -m pipeline.capture.browser start quicksight` (with that Edge closed: each start writes the recording
  settings, autofill off among them), then `python -m pipeline.capture.browser status`; David signs in if the session
  lapsed. Map every screen in an off-camera window of the same profile at the take's viewport (1912x996), with scratch
  Playwright scripts over CDP 9335 (no pipeline command does this; write them with the Write tool). Write
  `steps_full.json` (`browser` "quicksight", `run_prefix`, `parts`), then
  `python -m pipeline.narration.script exercises/<ex>/steps_full.json`: it validates the file against the schema,
  lists what isn't built (`runner.missing`) and lints the lines.
- **Out:** `steps_full.json`; `script_full.md` beside it.
- **Check:** the script command validates and reports no gaps; every mark locator is plain CSS; every expect on a
  dialog ends `>> visible=true`; every typed name has an expect that matches only the finished text; a step's
  `whole` names each dialog or panel a line treats as a whole ([R123](RULES.md#L418): what the narration refers to sits
  inside title-safe, whole). **Gate:** none.
- **Traps:**
  - The schema takes every field Section A's file uses (`whole.fit` "zoom", mark kind "highlight", `whole.align` and
    `from`, `zoom.on`, a mark's `note`, `drop`, `not_pointed`) and refuses any other (`additionalProperties: false`):
    a new field goes into `schemas/steps.schema.json` first, shaped as `plan.py` reads it (`tests/test_steps_schema.py`).
  - [GOTCHAS 395](GOTCHAS.md#L395) hidden copies of closed dialogs; [397](GOTCHAS.md#L397) mark locators must be plain
    CSS (11 of Section A's marks went unmeasured); [400](GOTCHAS.md#L400) `:text-is()` misses; [402](GOTCHAS.md#L402)
    scroll into view jumps, use `scroll: smooth`; [404](GOTCHAS.md#L404) the data type list opens upward;
    [410](GOTCHAS.md#L410) the 1600 px sheet and Fit to width; [427](GOTCHAS.md#L427) a row at the recording's bottom
    edge; [230](GOTCHAS.md#L230) marks are addressed by their place in the list.
  - Athena: Direct query redraws (expect the loaded state); the small "+" buttons; six data types and the date popup;
    the click order that decides the line chart's wells (read all three back); the filter control.
- **Time / cost:** Section A mapped all 86 steps and rehearsed in one session (2026-10-14), not timed; free.

## 3. Write the narration and the exercise's files

- **In:** the steps; `research/style_study/NARRATION.md` (how David's episodes sound; where the house has since
  ruled, it says so); every W rule in VIDEO_RULES (section 2, all of it; [R307](RULES.md#L1773)); Section A's files.
- **Do:**
  - Each step's line (`text`, `cue_word`, `click_word`, `labels`, `spoken` where needed), and line-only steps
    (`after`, `during`) for the teaching points. Write each line to its step's length: a click line needs about 2 s
    of words before the target's label, for the pointer's approach from the cue word, the 0.8 s draw and at least
    0.6 s of hold ([R128](RULES.md#L539): the mark drawn while the line is spoken; Redshift's short field lines left
    up to 2.4 s of silence), and a clause confirming the result (W2).
  - `pronunciation.json` (the exercise's own terms; the series' are in `exercises/pronunciation_common.json`);
    `voice.json` (a Section B exercise's: ElevenLabs v4 as [R260](RULES.md#L331) sets it; no `word_timing`,
    [R227](RULES.md#L931): word times from the Qwen3 aligner); `edit_settings.json` (Section A's, with `loudness.target_lufs` -17, 3 dB under
    Section A's as [R177](RULES.md#L2270) asks, and in `privacy.patterns` the account name, [R127](RULES.md#L1967):
    blurred for the whole video, plus `{"name": "12-digit number (an AWS account ID?)", "decision": "blur"}`: an
    exercise pattern named like a built-in one replaces it, keeping the built-in's regex when it gives none, so the
    account number gets a standing decision without a second pattern doubling every finding).
  - `avatar_<prefix>.json`: the intro from "In this video" ([R234](RULES.md#L1009)) through the episode frame's promise,
    why, roadmap and "So, let's get started.", carried into the main body's first sentence ([R205](RULES.md#L767): the
    avatar speaks it); the outro's recap, then the house call to action word for word (VIDEO_RULES Part 2, W6);
    `stage` from Section A's (`design` "quick", card rows from the parts, `quick.series`, `quick.subscribe` "brand";
    [R239](RULES.md#L1055): the picture-in-picture and the Quick Series stage hold for every video). Rendered: the
    `heygen` block names the look and the engine (Avatar IV on the intro and outro, Avatar III in the ovals, R347).
  - `pip_presence.json` from the lines: each part's start, each new idea, direct address, each recap, by tier.
  - **Out:** those files, and `script_full.md` rendered again.
- **Check:** the script lint is clean; sentences about 12 words, none over 25 ([R29](RULES.md#L157)); no em dash
  ([R93](RULES.md#L291)); every term the voice needs respelled is in `pronunciation.json`, never in a caption
  ([R31](RULES.md#L162)); `python -m pipeline.edit.cta fit exercises/<ex>/avatar_<prefix>.json` exits 0 (the series
  card's title and lines measured in its font against its 725 px of text room and its height; the stage stops on a
  line more than 2% over and warns from 0 to 2%: "QS Journey 1: First dashboard" is 722 px, "QS Journey 1: Connect
  to Athena" 797 px and refused, "QS Journey 1: Athena" 517 px).
- **Fact check and story check, before any line is voiced** ([R253](RULES.md#L307): every claim against the docs and
  the manual; [R254](RULES.md#L319): a second reader against the data and the screen; [R256](RULES.md#L327):
  definitions in their own sentence). Every narration line, every overlay's text, the intro and outro lines, and any
  replacement lines from David's notes. The second reader also reads for every W rule its check names "the second
  reader" or "review" (a routine said once, a result named plainly, no sound-alikes in the item talked about, a true
  sentence that misleads, kept defaults left unsaid, a video that stands alone, and the rest). Three readers: a docs checker (Grep the user guide's `.txt` in
  `<DOCUMENTS_DIR>\Learning-David-Pc\Quick Suite\docs\Amazon Quick Documentation\2026-09-15\`;
  a Tableau video greps `tableau-desktop-webauthoring-help.txt` in
  `<DOCUMENTS_DIR>\Learning-David-Pc\Tableau\docs\Tableau Documentation\2026-11-06\`
  (all 608 topics, each headed by its title and URL; its README gives the grep that prints the citation; R483);
  the manual as text, from its `.docx` in the Stage 0 folder, cited by heading), Fable as the second reader (each
  step's rehearsal still and the data's CSVs beside the script), and a skeptic who re-checks every flag and writes
  `exercises/<ex>/FACT_CHECK.md` (times on the final sequence when there is one). Fix every "changes needed" row in
  the steps, render `script_full.md` again, and check the changed lines again. The 2026-10-27 run on Athena and S3
  is the model: `tools/workflows/fact_story_check_qs1b.js` (a Claude Code workflow script; change its `VIDEOS` list
  and paths for a new exercise). It reads two inputs prepared by hand into its `SCR` folder: the manual as text with
  each heading's path, and each line's start on the final sequence (the final's `approved_starts` plus the edit
  plan's narration `start`). A tool that makes both is not built.
- **Gate:** normally David approves the script and the avatar lines, and settles pronunciations. **One-shot:** Claude
  approves both, picks each pronunciation (Athena: "iata", DFW and IAH, `feb_2021_flights`, MM/dd/yyyy) and the series
  card's second line (one the fit check passes, such as "QS Journey 1: Athena"; [R243](RULES.md#L1085): the
  card's wording and size), and lists each in `ONE_SHOT.md`.
- **Traps:** [GOTCHAS 203](GOTCHAS.md#L203) a short word before a full stop runs on; [209](GOTCHAS.md#L209)
  ElevenLabs' pause timing; no teasing of the next videos, though the S3 and Redshift exercises build on this one.
- **Time / cost:** free. Section A reworded or lengthened 21 lines after its first plan to close dead air.

## 4. Voice the lines

- **In / Do:** the steps and avatar files with `voice.json` and `pronunciation.json`:
  `python -m pipeline.narration.build exercises/<ex>/steps_full.json`, then the same for `avatar_<prefix>.json`.
- **Out:** `audio_cache/<key>.mp3`, `.json` and `.aligned.json`; `exercises/<ex>/lines.json`.
- **Check:** the build stops on an em dash; a sentence end that runs on (under the aligner's 0.24 s) is voiced again
  with an ellipsis, and what's left, or a cue or click word missing from the word times, prints a WARNING: none may
  remain. Every line says `"words_from": "aligner"`.
- **Gate:** normally David spot-listens. **One-shot:** none; any term heard wrong later is re-voiced alone
  ([R99](RULES.md#L114): only what changed is voiced, and paid for).
- **Traps:** [GOTCHAS 151](GOTCHAS.md#L151) dropped connections: build again (cached); [217](GOTCHAS.md#L217) stitching
  bursts ([R103](RULES.md#L121): the plan's click and pop pass); [457](GOTCHAS.md#L457) never place by a logged word end.
- **Time / cost:** on the Creator plan (from 2026-10-27), v4 costs about 0.44 credits a character, the R260 tag
  included; the Athena and S3 re-voice took 10,609 credits of 125,835 a month. Run `--estimate` first and pass an
  explicit `--max-units` (default 8,000). Before the upgrade, pay-as-you-go on v2 was about 0.22 units a character
  ([GOTCHAS 213](GOTCHAS.md#L213)); Section A took about 3,400 units.

## 5. Rehearse

- **In / Do:** the steps, off camera; each rehearsal on a fresh account snapshot, cleaned after:
  ```
  python tools/qs_cleanup.py snapshot runs/_<prefix>_before_rehearseNN.json
  python -m pipeline.s1 --rehearse --steps=<ex>/steps_full.json --fast            # before voicing: runner defaults
  python -m pipeline.s1 --rehearse --steps=<ex>/steps_full.json [--to=<step id>]  # voiced: each step to its line
  python tools/qs_cleanup.py delete runs/_<prefix>_before_rehearseNN.json --names=<every name typed> --data-sources --yes
  ```
  A rehearsal clears the capture monitor, opens the take's own window and runs pre-flight and the prepare as a take
  does, then walks every step through the take's Runner (to `--to`, never past a `pause`): no OBS, no flashes, no
  report. Fix the step that failed and rehearse again until every step passes. `python -m pipeline.s1 --dry
  --steps=<ex>/steps_full.json` checks pre-flight and OBS alone.
- **Out:** `runs/_rehearse/<prefix>_<yyyymmdd>_NN/`: `runlog.jsonl`, `stills/<step id>.png` (the capture monitor after
  each step), `rehearse.json` (each step's result and expect wait, each mark measured or not, unmeasured ones first,
  each typed field read back); fixed steps.
- **Check:** `rehearse.json` shows no failed step, no unmeasured mark (or each known), every typed box holding what
  was typed (the run exits 1 otherwise); "dry run OK: OBS ready, pre-flight passed"; the stills show each step's screen.
- **Gate:** none.
- **Traps:** a voiced rehearsal needs `edit_settings.json` (stage 3) or it stops; `--fast` doesn't. A rehearsal's
  objects stay in the account until the `delete` above (R245 keeps only the final take's objects; a rehearsal's go as
  a retake's do; `--data-sources` takes the Athena data source it made too, by its typed name, only when no other
  dataset uses it). A typed name can come back
  as Edge's "Saved info" over the next take's typing ([GOTCHAS 381](GOTCHAS.md#L381)): autofill is off since the
  browser's last start, not proven live. [GOTCHAS 117](GOTCHAS.md#L117) other windows on the capture monitor
  ([R89](RULES.md#L73): s1 moves them).
- **Time / cost:** Section A rehearsed twice off camera before its take; not timed; free.

## 6. Record the take

- **Do:** right before each take, `python tools/qs_cleanup.py snapshot runs/_<prefix>_before_takeNN.json`; then
  `python -m pipeline.s1 --steps=<ex>/steps_full.json` (it clears the capture monitor, runs pre-flight, records and
  writes the report); then `python tools/qs_cleanup.py diff runs/_<prefix>_before_takeNN.json`.
- **The machine first (2026-11-07):** free RAM over 4 GB (Tableau's "low on memory" dialog breaks a drop); `python -m
  pipeline.ml.gpu hold`, the GPU under 25% for 30 s (nvidia-smi), the take, then `python -m pipeline.ml.gpu release`
  (in the exit trap too: ML work beside OBS hung the GPU once and cost a take 86% of its frames). After the take, OBS's
  render-frame loss (`obs_stats.json`) over 3% means a retake. Script: `research/reviews/tj104a_round1/_work/take_gpu.sh`.
- **Out:** `runs/<run_id>/`: `raw/`, `runlog.jsonl`, `calibration.json`, `raw.mp4`, `debug_boxes.mp4`, `stills/`.
- **Check:** every step ran; two flashes found; computed against measured geometry 0 px; the boxes in
  `debug_boxes.mp4` on their targets; the diff lists only the take's own objects.
- **Gate:** none. A retake only when the recorded action itself is wrong or missing ([R20](RULES.md#L95): retakes are
  a last resort; say why the edit can't fix it), on a fresh snapshot ([R19](RULES.md#L89): parts never spliced from
  two takes). The final take's objects stay (R245: the S3 and Redshift exercises reopen "B-Data Sources"); a retake's
  go: `python tools/qs_cleanup.py delete runs/_<prefix>_before_takeNN.json --names=<every name typed> --data-sources
  --yes`, on the snapshot taken before it.
- **Traps:** [GOTCHAS 414](GOTCHAS.md#L414) "No data to display" on a new dataset; [418](GOTCHAS.md#L418) Publish
  flashes dark, light, dark (a `drop` cuts it); [228](GOTCHAS.md#L228) results logged late.
- **Time / cost:** Section A: 85 steps, 17:48 raw, no failed step, calibration 0 px (2026-10-14); free.

## 7. Plan the edit and check it

- **Do:**
  ```
  python -m pipeline.edit.plan runs/<run_id> exercises/<ex>/steps_full.json
  python -m pipeline.privacy.report runs/<run_id>
  python -m pipeline.edit.plan runs/<run_id> exercises/<ex>/steps_full.json     # again: the blur findings become masks
  python tools/overlay_review.py precheck runs/<run_id> exercises/<ex>/overlays_review.json --avatar exercises/<ex>/avatar_<prefix>.json   # R366: no render
  python -m pipeline.edit.linecheck runs/<run_id>                               # the line check, with the measured checks
  python -m pipeline.edit.checks runs/<run_id> --only=captions,named,flicker,breaths,tokens   # one check alone
  ```
  Then fix and plan again (in the exercise's `make_steps.py`, never in `steps_full.json`, which it regenerates; then
  run it): reword a line and voice it alone (stage 4); a step's `drop` for a flash or a flickering
  typed field ([R183](RULES.md#L2301): shown pasted); `runs/<run_id>/corrections.json` for a flaw in the viewer's way
  ([R173](RULES.md#L2249): corrected in the edit, not retaken); a mark, or a `not_pointed` waiver with its reason
  ([R199](RULES.md#L574): mark what the line tells the viewer to find, look at or click).
  **The overlay precheck** ([R366](RULES.md#L2328): checks that need no render run before anything renders), once
  the exercise has its `overlays_review.json` and before the line check and the layers: it times the manifest on this
  plan as `cards` will, then reports, under the step that would stop, everything `cards` stops on (all of it, not the
  first), what `check` fails on from a card alone (R185's display time, T6, the lint), and stage 8's overlay checks
  with the named boxes (G13 against the terms a line names, G15, T6, K9, R300, read off the recording). A piece's
  `review.waive` lists a finding instead. About a minute (the named boxes' OCR; `--no-named` takes seconds); exit 1
  on any stop; the report is the plan's `checks/overlay_precheck.md`. Fix and plan again until it passes: Row Level's
  round 2 lost five of its six stopped rounds to findings this reports (`research/pipeline_r366/PROGRESS.md`). What
  needs the overlay drawn (R140's variant, R179's contrast, R187's alignment, the drawn extent) stays with stage 9's
  `check`. With `--avatar` it also runs the avatar stage's checks that need no placement or render
  (stage.precheck_quick, plan_quick in its dry mode): the left move's floor, every word hook, the intro's and outro's
  timing, the series card, the pop-ups and their clashes, the outro label, the call to action. These used to stop the
  final only after the layers, the overlay round and the placement (INTERVENTIONS B4, D8, D9). It lists R294's still
  stretches, and any hook whose word as the steps file spells it first appears later in the line than the word it
  takes (D9); what needs the placement or the renders (the first and last stays, the outro's oval against what the
  placement keeps clear, the left third's reach) is named under "Listed". A re-voiced intro or outro line is checked
  on the still's timing, worked out in memory (avatar.json is left alone).
- **Out:** `edit_plan.json`, `captions.srt`, `audio/`, `privacy_report.json`, `privacy_decisions.json`, `linecheck/`,
  `checks/`.
- **Check** ([R85](RULES.md#L736): the line check before every export): no silence of 2 s or more, heard from word to
  word ([R25](RULES.md#L137); round 2's line check and the plan's warnings measure it so). A shortened step that leaves
  its action over the ceiling plays faster with a step's `speed_up`, up to about 2x, and past that gets a few words, a
  line-only step with `after` and `during` (R350);
  the line check's findings fixed or known (Section A's one false positive: ".csv" read as a sentence end); the
  measured checks clean or each waived with a reason; read the sheets, not just the report.
- **Gate:** normally David decides each privacy finding ([R56](RULES.md#L748): checks advise, David decides).
  **One-shot:** Claude blurs whatever could be private and records each in `privacy_decisions.json` and `ONE_SHOT.md`.
- **Traps:** [GOTCHAS 189](GOTCHAS.md#L189) OCR passes a word anywhere on screen; [235](GOTCHAS.md#L235) it misses
  the account name under a modal; [240](GOTCHAS.md#L240) the hover lights before the click; [179](GOTCHAS.md#L179) a
  mark measured before a cut; [386](GOTCHAS.md#L386), [424](GOTCHAS.md#L424) flaws only a correction fixes;
  [465](GOTCHAS.md#L465) the autofill flicker's A A B B; [461](GOTCHAS.md#L461) breaths move with the loudness pass.
- **Time / cost:** Section A's first plan ran 15:44 with 15 silences of 2.4 to 3.7 s and 20 line-check findings; the
  main body ended 15:47 (946.7 s) after eight rounds. A line check: about a minute of stills, 20 s more for RapidOCR.

## 8. The layers and the Remotion round (after every change to the plan)

- **Do** (the Remotion route, the default since R277, R288 and [R327](RULES.md#L1992)):
  ```
  python -m pipeline.edit.premiere runs/<run_id> --out="$PWD/runs/<run_id>/layers_rN"   # the timeline XML; seconds
  OR=overlays_review_rN PIP=pip_review_rN tools/rebuild/chain_remotion.sh <run dir> <exercise dir> <avatar json> \
     <layers_rN> <old approved plan.json or -> final_remotion_rN                         # stages 9 to 11, no Premiere
  ```
  Despite its name, `pipeline.edit.premiere` opens no Premiere: it writes the round's timeline (Premiere-format XML),
  which the Remotion final reads and the backup needs. Give `--out` as an absolute path (a bare name lands in the
  working folder). Since R422 the renders only Premiere uses (the transparent cursor, marks, cards and overlays, the
  privacy blur clips) are listed in `deferred_media.json` instead of made, so the step takes seconds, not 11 to 17
  minutes and 2.5 GB. `chain_remotion.sh` then runs stages 9 to 11 without a Premiere project, and
  `pipeline.edit.final_remotion`'s own checks run on its MP4. The round's folder is `layers_rN`; a run from before
  R327 keeps its `premiere_rN` folders, every tool takes both names, and the numbers carry on across them (`layers_r5`
  after `premiere_r4`). A fix round after David's notes renders only what changed (stage 12, the span render).

  Then a fresh Claude subagent reviews the stills at every line, mark, caption and overlay against VIDEO_RULES, each
  finding checked in the round's own frames ([R190](RULES.md#L1863)); fixes go back to stage 7; Fable reviews code
  changes. Since [R296](RULES.md#L1640) it reads stills (`python research/reviews/redshift_four_arm_20261028/sheets.py
  <final.mp4> <out_dir> --every=2`) plus the edit as text (`python tools/plan_timeline.py <approved plan.json>
  <out.md> --cards=<overlay round>/cards.json --pip=<pip round>/pip_spans.json --final=<final folder>`), blind to
  the planner's reasons; where the screen and the plan disagree, the kind becomes a measured check.
- **A Premiere project, only when David asks** ([R73](RULES.md#L725), R327; R102's editable layers):
  ```
  python -m pipeline.edit.ppro.project runs/<run_id>/layers_rN             # makes the deferred renders, then <run>_full.prproj
  python -m pipeline.edit.ppro.markers <built.prproj> <markers.json>       # "Round N check" at each change
  python -m pipeline.edit.ppro.framecheck <built.prproj> <out_dir> <tc>,<tc>... --exports=h264
  python -m pipeline.edit.ppro.framecheck <built.prproj> <out_dir> <tc>,<tc>...   # exact frames for small text
  python -m pipeline.edit.ppro.exports clean <built.prproj>               # when the round's checks are done
  ```
  `--make-media` makes the deferred renders at the export instead, `python -m pipeline.edit.premiere
  --render-deferred <layers folder>` later. Its checks: every caption title placed (Section A's builds: 210, a few
  retried, none missing); each Page Peel placed and read back ([R105](RULES.md#L385)); the frames match the plan at
  every change; no "Media pending" frame. Its traps: [GOTCHAS 303](GOTCHAS.md#L303) an open project locks its media;
  [306](GOTCHAS.md#L306) never reuse a round's folder; [338](GOTCHAS.md#L338), [341](GOTCHAS.md#L341) `importMGT`;
  [348](GOTCHAS.md#L348) forward slashes in a project path; [582](GOTCHAS.md#L582) to [605](GOTCHAS.md#L605) the
  exports ([R240](RULES.md#L1061): one H.264, single frames where text is small; `exports export` makes the H.264
  only, `--only=png` the PNG sequence). Section A's 15:47 H.264 took 12.8 min (0.35 GB), 103 single frames 43 s.
- **Out:** `layers_rN/` (the XML and `deferred_media.json`); the round's `final_remotion_rN/` MP4 and its checks; the
  frame sheets; the review's notes.
- **Check:** the final's own checks pass (the mix, the oval scan, the call to action, privacy, the silent ending);
  every stop from the fresh review fixed (back to stage 7) or listed as known.
- **Gate:** normally David reviews each round, and his notes become R numbers before any work
  ([R200](RULES.md#L1879): every round works the way round 8 did). **One-shot:** none until stage 12; the measured
  checks and the fresh review stand in.
- **Traps:** [478](GOTCHAS.md#L478) Remotion's copies in `%TEMP%`; two sessions share one render lock
  (`runs/_remotion_render.lock`, the Themes fixes below).
- **Time / cost:** free. Section A took eight rounds in Premiere, 2026-10-14 to 2026-10-16.

## 9. Overlays

**Since [R445](RULES.md#L2924) and R449 (2026-11-05): no other models.** Claude builds and checks each piece itself
(library layouts with its props, checked as `<id>.lib`, or its own Remotion); no ideas from several models, no builder
swarm, no judge. Where an outside look would help, ask David first. (Section A's multi-model route, `ideas_run.py`
and `overlay_build.py --builders`, is history: `docs/OVERLAY_BUILD_PLAN_qs1a.md`.)

- **In:** the round's layers (`layers_rN/` with its plan snapshot), every G rule in VIDEO_RULES (section 8), the
  library and `D:\Videos\Global Assets\motion-library\CATALOG.md` ([R153](RULES.md#L2125) and
  [R154](RULES.md#L2133): reuse what exists; list every asset and paid run).
- **Do:** shortlist ([R138](RULES.md#L2031): two or three attention grabbers a minute, each tied to the content and
  each saying something the screen doesn't, G1; [R141](RULES.md#L2046): full-screen chapter cards at section changes,
  one at the main body's first line). Write `overlays_review.json` (piece ids no other exercise's manifest uses) and run
  stage 7's precheck on it. Then the harness, on the exercise's own review round (`V=runs/<run_id>/overlays_review_r1`;
  every command after `init` takes `--review=$V`; `chain_remotion.sh` runs these for you):
  ```
  python tools/overlay_review.py init runs/<run_id>/layers_rN exercises/<ex>/overlays_review.json --out=overlays_review_r1 --work=research/overlay_build/<prefix>
  python tools/overlay_review.py cards --review=$V
  python tools/overlay_review.py check <key> --review=$V          # each piece Claude builds (<id>.lib for a library layout)
  python tools/overlay_review.py render --review=$V
  python tools/overlay_review.py xml --require-picks --review=$V  # stops only on a piece with several versions and no pick
  ```
  New opening art goes to David first as small idea videos (G22). New art on Abacus first, else `python
  tools/gen_image.py <out.png> --model=<id> --prompt="..." --cutout`. `python tools/overlay_review.py build --review=$V`
  builds a Premiere review project only when David asks for one (R327).
- **Out:** `runs/<run_id>/overlays_review_rN/` (the cut the later stages use as `<approved>`): its `cards.json`,
  `caption_titles.json`, clips, sounds and markers; CATALOG rows.
- **Check:** `cards` stops when a piece covers a click target, mark, named term or `about` box (G13), sits under a
  caption cue (G15), keeps an outline past its option (T6) or leaves a cut-off label untagged (K9) (round 2; a
  manifest entry's `review.waive` gives a reason); `stage8_one.sh` then runs the same checks with the named boxes.
  All of these, and `check`'s R185 and T6, already ran in stage 7's `precheck` (R366): a stop here means the plan or
  the manifest changed after it, or the precheck was skipped.
  Every piece passes `check` (sizes, [R161](RULES.md#L2174): sized for a phone held sideways; 7:1 measured,
  [R179](RULES.md#L2286); alignment; display time); no arrival while a mark is drawn; captions above every overlay;
  each overlay's sound cue ([R158](RULES.md#L2159)); every overlay its own entry in `cards.json` (and its own clip in a
  Premiere project, [R263](RULES.md#L1336)), so taking one out removes that overlay and nothing else.
- **Gate:** Claude picks (R445), each pick and its reason in `ONE_SHOT.md`; David sees them in the round's MP4 and his
  notes change them. Any unpicked version stays in the library. New opening art: David picks from the idea videos
  first (G22).
- **Traps:** without `--review` the harness runs Section A's round 4; with it, a write outside the review and work
  folders is refused, and `init` refuses Section A's work folder (`qs1a`) for another manifest. The planner's own route
  (`exercises/<ex>/overlays.json`, library compositions only) places no overlay sounds and writes no `cards.json`,
  which the stage needs. [GOTCHAS 442](GOTCHAS.md#L442) font loads hang long renders; [519](GOTCHAS.md#L519) the
  contrast check reads only what OCR reads; [567](GOTCHAS.md#L567) Abacus image mode.
- **Time / cost:** free since R445, apart from any paid image (Table round 2: $0). History: Section A's multi-model
  route cost $8.22 (ideas $2.78 from seven models, judges $0.46, images $0.24, the build $4.65, $0.09 for the plan's
  review); 41 pieces in the cut, four review rounds.

## 10. The avatar: the box's place, and a still or the renders

- **In:** `<approved>`; `pip_presence.json`; `pip_keep_clear.json`, written now from `<approved>`'s times (set its
  `approved` to that folder's name). Athena's: the Configure panel at the bottom through the data prep, the Direct
  query switch top right, the Filters pane, the new control at the top of the sheet. Fill `items` from the steps before any review: `planned` items alone keep the oval clear of nothing (`tools/rederive_keep_clear.py` warns; the chain doesn't stop).
- **Do:** `python -m pipeline.edit.pip runs/<run_id> runs/<run_id>/<approved> --out=pip_review_r1
  --keep-clear=exercises/<ex>/pip_keep_clear.json --presence=exercises/<ex>/pip_presence.json --tiers=1,2 --linger=12`
  (the presence budget P55, [R237](RULES.md#L1039): the box at the moments that matter, about 55% of the main body).
  - **After any re-voice of the intro or outro, register again** (below) before the placement: the stage and the
    placement read the registered lengths, not `lines.json` (the rebuild, 2026-10-27: the url footage "ran out" and
    the placement used the old intro). `tools/rebuild/chain_final.sh` does it every run.
  - **Still (the one-shot's single picture):** first, before `pipeline.edit.pip`, register the still as the run's
    intro and outro: `python -m pipeline.edit.still_avatar register exercises/<ex>/avatar_<prefix>.json
    runs/<run_id>`. It builds each upload as a paid render's would be (the line with 1.5 s of silence each side, the
    intro carrying the main body's first sentence after [R82](RULES.md#L369)'s gap) and holds the still for its length
    as a transparent WebM in `graphics/`, recorded in `avatar/avatar.json` as `"source": "still"`; nothing is sent or
    paid, and `pip.py`, the stage and the final read it as a render. The still is `D:\Videos\Global
    Assets\avatar\david_baldwin_still_1080p.png` (R219's look, frame 16 of Section A's Avatar V intro, inside its
    leading silence; made once by `still_avatar sheet <render> --out=<sheet.jpg>` and `still_avatar make <render>
    --at=0.64`; its JSON and CATALOG row beside it). `pipeline.edit.avatar --no-render` leaves a registered still as
    it is; a paid render over it stops at "rendered from other inputs" until `--rerender`.
  - **Rendered:** `python -m pipeline.edit.pip_render plan runs/<run_id>/pip_review_rN runs/<run_id>/<approved>
    --steps=exercises/<ex>/avatar_<prefix>.json`, then `pip_render audio <plan.json> <upload dir>` and `pip_render
    verify <upload dir> <file>@<s>`; each segment through the web app (`research/heygen_plan/photo_look/heygen_body.py
    submit <plan.json> <upload dir> <IV-NN>`, then `download`), then `body_check.py <plan.json> <upload dir> <renders
    dir>`; the intro and outro as transparent WebM (`heygen_stage.py submit intro|outro --upload=<upload dir>
    --drafts=<drafts.json>`, `stage_check.py <render.webm> <upload.wav> --room=<the run's stage_city png>`), each
    registered: `python -m pipeline.edit.avatar webapp exercises/<ex>/avatar_<prefix>.json runs/<run_id>
    opening|recap <render.webm> <upload.wav> --engine=avatar_v|avatar_iv`. The whole run, as scripts to copy with the run's
    paths: `research/reviews/lac_round4/_work/` (`submit_all.sh`, `heygen_wait.py`, `post_renders.sh`, `run_final_r12.sh`,
    2026-11-04, with Fable's fixes: `FABLE_R108_r4.md`; the older copies keep a wait that can call renders done early and a
    cleanup that can kill the wrong process); the ovals alone on a run HeyGen rendered before (the intro and outro kept):
    `research/reviews/cfbg_round4/_work/`, with a new title prefix and renders folder ([GOTCHAS](GOTCHAS.md), "A second
    HeyGen round on the same run"); build the round with `NO_FINAL=1 tools/rebuild/chain_remotion.sh ...`, which stops after the oval's placement,
    so no final is made on the still. **A re-plan after the intro and outro are registered** (an end pause, a check's fix):
    `KEEP_AVATAR=1 NO_FINAL=1 ... chain_remotion.sh` (without it the still is registered over HeyGen's), then
    `pipeline.edit.pip_render plan <new pip dir> <new overlays dir> --steps=... --rendered=<the plan they were rendered on>`
    and compare its segments with the old plan's (a moved stay needs a new paid render: David first), then
    `final_remotion --renders` (`research/reviews/rowlevel_round4/_work/run_r20.sh`, `run_final_r21.sh`). The final's stage
    plan stops on its first failed check: after a fix, run it again straight away (B29 to B34 in `docs/INTERVENTIONS.md`).
- **Out:** `pip_review_rN/pip_spans.json` and its placement report (a review project on a still only when David asks
  for one, R327); rendered: `avatar_iv_plan.json`,
  `upload/`, the renders and `check.json`.
- **Check:** the placement reports no problems; stays of 4 s or more, hides of 2 s or more, fades only, 54 px in from
  the edges ([R231](RULES.md#L960): the box through the main body, a little in from the edges); captions 12 px clear.
  Rendered: every render 1920x1080 at 25 fps, within a frame of its upload, its sound at 0 ms lag.
- **Gate:** normally David reviews the placement and both lists on a still. **One-shot:** Claude writes both lists and
  keeps P55, so a later render needs no new placement (calls in `ONE_SHOT.md`). Rendered: the look agreed on a still
  first ([R229](RULES.md#L945)); segments and total sent to David before spending ([R242](RULES.md#L1074)), the total
  as the coins badges' sum, the intro's and outro's included, never the by-the-second figure (R313: HeyGen charges
  each badge exactly); `pip_render plan --fit-whole` trims a render's silent handles where its badge then reads a
  credit less, and `heygen_body.py --strict-badge` stops before Submit when a badge is over the plan; Avatar IV on the
  intro and outro, Avatar III in the ovals (R347, which replaced [R298](RULES.md#L1659)'s "IV throughout" and R237's
  "never III"); silent handles ([R236](RULES.md#L1032)).
- **Traps:** [GOTCHAS 548](GOTCHAS.md#L548) the web app defaults to Avatar V and returns 25 fps; [554](GOTCHAS.md#L554)
  its WebM is premultiplied twice; [221](GOTCHAS.md#L221) HeyGen idles through silence. A saved render plan goes stale
  when the intro changes: regenerate it before any paid render.
- **Time / cost:** free on a still. Section A rendered: 16 main-body renders for 282 plan credits (about an hour), the
  intro and outro 76 (about 16 minutes); Athena's estimate about 320.

## 11. The final

- **Do** (`--still` for the still avatar; `--renders=avatar/body_iv` (or `body_iii` for III ovals, R347) with HeyGen's
  renders, after a `NO_FINAL=1` chain run placed the oval, stage 10):
  ```
  python -m pipeline.edit.final_remotion runs/<run_id> exercises/<ex>/avatar_<prefix>.json runs/<run_id>/<approved> \
         --pip=pip_review_rN (--still | --renders=avatar/body_iv) --out=final_remotion_rN [--clips=<folder>]
  ```
  `chain_remotion.sh` (stage 8) runs it with `--still`. It renders the final in Remotion and mixes it with ffmpeg on
  `final_quick.plan_final`'s plan ([R277](RULES.md#L1452)), then runs its own checks on the MP4. The full final
  renders for a video's first round and once before publishing; a fix round after David's notes renders only its
  changed spans (stage 12, R366, [R434](RULES.md#L2835)). `--clips=<folder>` reuses stage clips already rendered (a
  span render's `spans_rN/clips` when it made new ones). The final is layered (one track each for the cityscape,
  cards, avatar, series card and subscribe). The outside frame review runs only when David asks
  ([R311](RULES.md#L1799)); Claude asks first when it thinks one would help (R445): `python tools/video_review.py
  frames <final.mp4> <out_dir> --fps=2.5`, then `argon`, each finding checked in the frames.
  - **A Premiere final, only when David asks** (R327): `python -m pipeline.edit.ppro.final_quick ... --still
    --out=final_rN` with `--mix-check`, `--scan`, `--frames`, `--cta-check`; then, with Premiere free (`bridge ping`
    shows no project), `final_quick ... --build-only`, `python -m pipeline.edit.ppro.exports export
    <final_rN/<run>_final.prproj> --sequence="<run> final"` (about 14 minutes) and the checks; `exports clean <that
    prproj>` when they are done. Its `--clips=` must be a layered build's (`--flat` builds the old single-clip stage).
  - **Still:** the stage's avatar is the registered still (stage 10), so the intro's clip ends after the carried
    sentence and the box's first stay goes on as the still, from the stage's own last frame of the oval
    (`intro_oval_still.png`, rendered with the stage clips, so the hand-over doesn't snap: GOTCHAS); with `--still`
    every later stay is the placement's still at its corner (`pip_job.json`'s pictures, faded as the pip review
    places them) through to the outro, with no render plan or renders; `--scan` compares each still frame with its
    own picture. Proven on Section A's data (2c, 2026-10-17): the scan, the mix, the card's checks and a fresh visual
    review passed; the logo made fresh for a run with no earlier final.
  - **The logo outro** (`pipeline.edit.ppro.logo`, for either route): the newest `final_r*`'s, else made as
    `pipeline.edit.ppro.final` makes it ([R96](RULES.md#L1715): the dashboard exercise's `logo_outro` settings, the
    "Outro" sequence's `LogoAnimation.mp4` over the Rossini; [R204](RULES.md#L2015): its music raised to the voice's
    loudness, under -1 dBTP) into the run's `graphics/`; `python -m pipeline.edit.ppro.logo runs/<run_id> --dry` says
    which. Its level is the final's mix check's. The stage also needs `<approved>/cards.json` (stage 9).
- **Out:** `final_remotion_rN/` (the MP4, its plan and its checks); with a Premiere final, `final_rN/<run>_final.prproj`
  (sequence "<run> final").
- **Check** (`final_remotion`'s own, on the MP4): the stage's caption check (C7: no caption on the avatar, the oval or
  the card); the mix: joins within 0.5 LU, the logo music within 1 dB of the outro's voice ([R204](RULES.md#L2015)),
  true peaks -1 dBTP or lower, the main body near -14 LUFS, the limiter's verdict, the silent ending; the oval scan:
  nothing of a caption or a mark within 12 px of the oval; the call to action; privacy on the final; the series card's
  fit and face clearance ([R243](RULES.md#L1085)).
- **Gate:** the paid frame review runs only when David asks ([R311](RULES.md#L1799)); the fresh review (stage 8)
  and the measured checks are the standard.
- **Traps:** [GOTCHAS 491](GOTCHAS.md#L491) the final's mix plays mono narration about 3 dB louder than the files
  measure (why the setting is -17); [498](GOTCHAS.md#L498) stereo needs two panned clips (Premiere);
  [522](GOTCHAS.md#L522) long stage renders stop on a font load;
  [531](GOTCHAS.md#L531) Remotion merges `defaultProps`; [534](GOTCHAS.md#L534) `plan.captions()` wraps to two lines;
  [529](GOTCHAS.md#L529) ProRes of the cityscape is about 2.2 MB a frame.
- **Time / cost:** free. Row vs Aggregate's full Remotion final (9 min) took about 25 minutes. History: Section A's
  `final_r4` sequence runs 17:29:26; Argon on its round 7 cost $5.37 plus a $0.14 pilot and found 6 of David's 8
  notes and 31 more.

## 12. David's review, the upload, the cleanup

- **With the first draft, the intro's ideas list ([R474](RULES.md#L3120)):** when the first draft goes to David, give
  him a list of two or three ideas a video for the intro's overlay art (G22), each tied to the intro's words, with its
  method (Blender, Abacus, Remotion, a generated clip), cost and your pick, leaning to the higher-quality routes. Look
  through the earlier openings first (R362, CATALOG.md). Nothing is made until he picks; then the idea videos. Example:
  `research/overlay_build/tj1_intros/IDEAS_r1.md`.
- **The hand-over into the outro ([R473](RULES.md#L3110)):** about 1.7 s, at most 2.0 s, from the main body's last word to
  "Let's recap." Start from `end_pad` 1.0 in `edit_settings.json` and raise it only as far as the stage's stops need.
- **Every note of his, checked for a rule ([R476](RULES.md#L3130)):** the round's review file says, for each note, one
  of three: an instance of an existing rule (name it, with a synopsis; tighten the check that missed it), a new general
  rule (written only after searching the rulebook for one it would contradict), or this video only. A video's override
  of a general rule stays that video's; a note that would contradict a rule for every video goes to David first.
- **Rounds after his notes (R366):** run every check that needs no render straight after the plan: the overlays' placement and
  timing with `python tools/overlay_review.py precheck runs/<run_id> exercises/<ex>/overlays_review.json` (built 2026-11-02;
  stage 7, with `--avatar` for the stage's checks), beside the line check's measured checks on the plan. Fix until both pass,
  and only then render, and render only what changed (built 2026-11-04):
  ```
  python -m pipeline.edit.span_render runs/<run_id> exercises/<ex>/avatar_<prefix>.json runs/<run_id>/overlays_review_rN \
      --pip=pip_review_rN (--still | --renders=avatar/body_iii) --against=final_remotion_rM --out=spans_rN
  ```
  It finds what the round changed against the last final (pipeline.edit.spans: each change widened to whole events and
  padded 2 s), renders only those spans, and puts them together with the last final's own frames into a full-length preview
  (`<run>_span_preview.mp4`, with the round's mix) that goes through the final's own checks. Each span's 2 s lead and lag are
  compared with the last final's same picture (its seams): a span that moved more than it should fails there. `review.mp4` is
  the spans one after another, with their sound, for the fresh review; sheets are in `sheets/`. The stage clips are the last
  final's when the stage plan is unchanged; otherwise they render and the intro or outro becomes a span. `--spans=<from>-<to>,...`
  gives the spans by hand and `--also=` adds one (each padded like a found one); `--out` is a folder in the run. When it says
  "SPANS PASS", the preview is the round's MP4 for David's review ([R434](RULES.md#L2835)): no full final after it. The next
  round's span render compares against the last full final again, never a preview. The full final renders once, when the
  video is about to be published (`pipeline.edit.final_remotion ... --clips=runs/<run_id>/spans_rN/clips` when the last span
  render made new stage clips): between spans the preview is the last final's frames encoded again (one generation, about
  56 dB), and where the round moved the timing by part of a frame a reused stretch can sit up to a frame off. On Row vs Aggregate (9 min, one 14 s span) it took 11 minutes, most of it
  the final's checks over the whole preview; its full final takes about 25.
- **The tracker:** update the video's row in `docs/VIDEO_STATUS.md` (a Tableau video's in `docs/VIDEO_STATUS_TABLEAU.md`, R471) when its round, status or next step changes.

- **Do:** send David the review file (in the round's `research/reviews/<video>_roundN/`) with the MP4's full path (a
  Premiere project's full path and sequence name when there is one), timecodes on the video as he reads them off the
  player. Within each part, rows run in the video's time order, never in the order he said them
  ([R386](RULES.md#L2481)); the notes file (`DAVID_NOTES_rN.md`) too. The file has, in this order ([R313](RULES.md#L1826)):
  - his notes and where each landed, with stills;
  - "Changed beyond your notes": `python tools/compare_rounds.py <last round's final> <this round's final>
    --out=research/reviews/<video>_roundN/CHANGED_rN.md`, compared by kind (captions' spots, the oval's stays and
    corners, camera moves, marks), with its stills sheets in `CHANGED_rN_stills/` linked from each row (`--no-stills`
    only for a quick text check; Remotion finals only). Round 3c of Redshift moved 28 things he hadn't asked for,
    unsaid;
  - "Your decisions": only what no rule answers (a question a rule answers is done and listed "done by rule"), and any
    call of Claude's that changes how a rule behaves across the whole video, with stills;
  - "Known": what the checks found and Claude couldn't fix, so it doesn't cost him a note
    ([R85](RULES.md#L736): Claude fixes what the line check finds before he sees it).

  **His review** ([R297](RULES.md#L1647)): he records himself watching the MP4 in VLC, maximized (in Zoom since 2026-10-31: `Documents\Zoom\<date> ...\video*.mp4`, which his message may not name), and talks it
  through, drawing with Epic Pen. Transcribe it (faster-whisper, offline), then `python tools/review_frames.py
  <review.mp4> <final.mp4> <out dir>` finds the final's span at each stop with his screen and drawings
  (`REVIEW_FRAMES.md`). Then, for every note the words leave in doubt (which second, what "this" is, what he drew,
  the web pages or icons he shows away from the player), take screenshots of the recording there, a few a second
  around it where needed, and check the final itself frame by frame when he names a glitch ([R317](RULES.md#L1907));
  keep the deciding ones in `<out dir>/screens/` and link them beside each note. Write `research/reviews/<video>_roundN/DAVID_NOTES_rN.md`: each note with its time on the
  final, checked against its frames, and its R number, or "data only" and why, before the round is built
  ([R273](RULES.md#L1404): a call on one video becomes a general rule first). Then the second pass through stages 7
  to 11, and the HeyGen avatar (stage 10, rendered) only once he passes a round. The passed Remotion MP4 is what's published ([R327](RULES.md#L1992));
  then a private upload, `python -m pipeline.publish.youtube <video.mp4> --title="..." --description="..."`
  ([R5](RULES.md#L34): private uploads only; public release is his). Clean up: `python -m pipeline.edit.ppro.exports
  clean --all`, `%TEMP%\remotion-*`, `G:\aidv_scratch\remotion_tmp`, any retake's objects. Keep the run folder.
- **Out / Check:** the video; the measures in `ONE_SHOT.md` beside Section A's; every paid run in CATALOG.md; this file
  corrected. **Gate:** David's.

## Lessons applied from Section A

- **Loudness about 3 dB lower** (R177's one shared gain; Section A plays at about -11.3 LUFS in Premiere's mix, not
  -14): `loudness.target_lufs` -17, checked in the final's mix check (Remotion finals at -17 measure -14.0 to -14.1).
- **Word times from the Qwen3 aligner** (R227): leave `word_timing` out of `voice.json`.
- **Plain-CSS mark locators** and **`>> visible=true` on every expect** that finds a dialog
  ([GOTCHAS 395](GOTCHAS.md#L395) to [397](GOTCHAS.md#L397)); **smooth scroll** on targets below the fold
  ([402](GOTCHAS.md#L402)); **Edge's autofill off** before the take ([381](GOTCHAS.md#L381)); typed names read back.
- **Lines written to the step lengths** from the start: Section A's first plan left 15 silences of 2.4 to 3.7 s and
  needed 21 lines reworded.
- **The presence list as a field in the steps file:** not built; `pipeline.edit.pip` reads
  `exercises/<ex>/pip_presence.json`, so write that file from the steps until it does. The keep-clear list, too, is
  written from the steps before any review (stage 10), not found by four review passes.
- **Measure the one-shot:** the first-pass overlay keep rate, David's notes per minute, hours by stage
  (`ONE_SHOT.md`). The bar is PLAN.md's "a second exercise with no new driver code"; the gaps this file found were
  fixed before it (R246, `docs/GAPS_PLAN_one_shot.md`), so any code change the one-shot still needs is its finding.

## Fixes from the overnight one-shots (Athena and S3, 2026-10-26 to 27)

Each was learned the hard way; the details are in the exercises' `ONE_SHOT.md` files and GOTCHAS.

- **Stage 0:** the manual lives at `<DOCUMENTS_DIR>\Learning-David-Pc\QuickSight\
  QuickSightCourse2027\QuickSight1\Course Design\`. `pipeline.s1 --steps=` is relative to `exercises/`.
- **Stage 2, marks:** for anything a step clicks, use `{"of": "action"}`. A mark with `locator` and `match` is measured
  on the locator's first element (the runner ignores `match`), the pointer draws it there live, and only a retake fixes
  it (Athena take01: 19 wrong marks, retaken). Check every mark's measured box in `rehearse.json` before the take.
- **Stage 2, menus:** a pointer-drawn mark can close a submenu (its approach crosses the parent menu): leave the take's
  live gesture out, and add the item's mark in the edit ([R258](RULES.md#L597)), not `not_pointed`.
- **Stage 5:** a fast rehearsal can outrun Quick Sight (a SPICE import, a page still drawing): wait on a DOM signal
  (an import toast, a row), never on chart text (canvas). A new window sometimes opens with the left navigation
  collapsed and the first click fails: retry.
- **Stage 6:** a kept analysis that later exercises reopen can't be restored from a backup on Standard edition:
  rehearsals of those exercises need an undo script (`exercises/qs1_section_b_s3/undo_analysis.py`), and a retake of
  an earlier exercise means re-running the later ones' steps off camera to rebuild the end state.
- **Stage 7, after the take:** never move a mark (to a box from the line check's coordinates, which are after the
  camera's zoom, or to `of: action`): the planner pairs marks with the take's live measurements. A pointing finding
  (R186) gets a mark added in the edit ([R258](RULES.md#L597)); a waiver only where the line points at nothing on
  screen, with its reason. Fix R25 by adding words after a click word (never before it: words before it move the
  click, and two re-voices were reverted for that), framing with `zoom` (the edit's own).
- **Stage 7, privacy:** OCR never reads the Windows Open dialog. Check its folder pane by eye and blur personal or
  client folders with a manual finding in `privacy_report.json` (`src_t0`, `src_t1`, `box` in recording px).
  Found after the final is built or published: `tools/final_blur.py` puts the same blur into a copy of the final's
  project without rebuilding the cut, exports it and checks it against the published file (Section A's `final_r6`).
  David's YouTube exports use Premiere's Export mode, YouTube destination, preset "High Quality 1080p HD" (VBR 20/24
  Mbps); the system preset `High Quality 1080 HD.epr` reproduces it bit rate for bit rate.
- **Stage 8:** a just-built project's first H.264 can carry Premiere's Media pending card: export again. Run one
  Premiere job at a time (two at once crashed Premiere once).
- **Stage 9:** library layouts with Claude's props stand in for the builder swarm; check them as `<id>.lib`; piece ids
  are unique across exercises. Arrow labels in a `mini_diagram` and a `data` term chip's mixed fonts fail R187.
- **Stage 11:** only when David asks (R311, R445), the outside frame review: `video_review.py gemini <h264> <out> --model=gemini-4-argon` reviews the whole
  video with sound for about $0.10; the frame-by-frame `argon` route costs about $5.50 for 14 minutes. Since
  [R262](RULES.md#L1329) it calls Google's own API (prepaid), not OpenRouter, whose credits ran out mid-review.

## Fixes from the Redshift one-shot (2026-10-28)

- **Stage 1:** before a take, the account holds what a student would have at that point in the course and nothing a
  later exercise makes (R280); `qs_cleanup.py orphans` by name and date clears the rest. Check the analysis the video
  reopens has every earlier exercise's sheet: S3's S3Union had gone with a retake's undo, and
  `exercises/qs1_section_b_s3/rebuild_end_state.py` replayed it off camera.
- **Stage 2, typed secrets:** a value the manual prints that R251 lets a take type is a steps variable
  `"@manual:<exercise heading>/<field label>"`, read from the manual's .docx as the Runner types it
  (`pipeline/class_values.py`); no copy lands in the steps file, the run header or the rehearsal's read-back.
- **Stage 2, pointer paths:** with a menu open, a move across another menu-bar button opens that menu; a move from a
  submenu's parent down to an item crosses the parent menu's other items and swaps the submenu. Aim the click
  (`point`) or add a `hover` into the submenu at its parent's height (GOTCHAS, the Redshift exercise).
- **Stage 3, the fact check without a workflow:** the Athena and S3 run used a workflow script; without an opt-in,
  run three agents in turn: a docs checker (the user guide's `.txt` and the manual, with any R251 values removed from
  its copy), Fable as the second reader on a fast rehearsal's stills (never the stills that show a server address),
  then Claude as the skeptic, deciding each flag in `FACT_CHECK.md`. So rehearse `--fast` before the fact check.
- **Stage 3, pointing (R282):** a line that says where a result lands or what appears elsewhere ("It goes in Rows",
  "A Join 1 step appears") gets a mark on that place; use a `match` mark (OCR at plan time) where no plain-CSS locator
  exists, and a box from the take if OCR misses.

## Fixes from the Icon draft (2026-11-04, R427: 2 h 22 min from go to a checked MP4)

- **Stage 0:** an exercise that starts from an earlier exercise's result says it starts from something made earlier,
  without naming that video or the course's sections ([R443](RULES.md#L2910), W34, which replaced R428's naming by
  title); the brief says what the start point holds. A dialog kept at its defaults is "We'll accept the defaults here
  and click Create." ([R444](RULES.md#L2919), W35).
- **Stage 2, mapping:** open your own window and track it by its CDP target id, never "the last Quick Sight page"
  (`research/reviews/cficon_round1/map/qs.py new`); Recents is in list view, so a step opening a kept analysis adds
  `>> visible=true`. A rehearsal on a kept analysis needs its own undo script (`exercises/qs1_section_d_cficon/undo_analysis.py`).
- **Stage 2, marks:** added marks go after every live mark in a step's list from the first rehearsal; the planner pairs
  the take's marks by index, so after the take only an OCR `match` mark can stand before a live one (GOTCHAS, Icon).
- **Stage 3:** a `drop` never ends exactly on the result (end it at `to_s: -0.04`); the recap card's sub-row tick words sit
  about 1 s after their parents' (two ticks within 0.4 s fail the mix check); the last line's caption sits away from the
  outro's oval corner (bottom-right when the oval is bottom-left).
- **Stage 11, one pop-up's look without a final:** copy its job out of a final's `stage_jobs.json` with `"clip": null` and
  `stills` at the frames you need, then `node scripts/stage.mjs <job.json> <the final's public folder>` from `remotion/`
  (seconds, not 18 minutes). The stage runs at 30 fps.

## Fixes from the Themes draft (2026-11-04, R430: 2 h 36 min, built beside Icon's session)

- **Two sessions, one account:** an exercise that starts from another's result waits for that session's "take accepted"
  before touching Quick Sight, Edge or OBS; renders take `runs/_remotion_render.lock` (a folder with `owner.txt`) only
  when it's free. Ask peers by message (names can change: list them again before each message).
- **Stage 1:** custom themes count as account leftovers ([R432](RULES.md#L2823)); list Your themes in the Themes pane
  before the take (the theme APIs are Enterprise-only).
- **Stage 2:** a paste with formatting (colored text) is a paste step with `html`; the runner has no double-click, so look
  for another route to the same dialog (the title's brush in Properties > Display Settings). `make_steps.py`'s `step()`
  can sort the take's marks before added ones (Themes' does), and the plan stops on a `not_pointed` naming its own click
  target: give it an added mark instead.
- **Stage 3:** the last line's `caption_spot` goes opposite `pip_spans.json`'s `outro_spot`, which differs by video (read
  it from round 1's placement); `caption_side_until` runs past the avatar label's end (C7).
- **Stage 10:** keep a visual in `pip_keep_clear.json` for as long as it is on screen, not only while lines name it (the
  oval scan's ring test failed on a chart left beside a pane).

## Fixes from Themes round 2 (2026-11-04, R436 to R438: David's notes, the clone)

- **Stage 3, the script:** a title with a colon that a line does say gets a pronunciation entry spoken without it (R436;
  since R443 a video names no other video, so this is rare);
  every word of two sounds (read, lead, live, close, record, present) gets one too, started on the line's cue or click
  word when it holds one, so the word's time holds (`"close it"`, not `"so I'll close it"`). The narration build now
  stops on an unspelled one before voicing (W25). An extra credit's hint says where to explore, with the card's box
  on that section's header, and nothing about what to change or how to open it (R437); put the boxed word early in the
  line, or the card ends as its box is drawn.
- **Stage 2, added marks:** name an added mark on a word clear of the take's own move to a click. One timed into that
  move started the take's box from the added box's corner (04:37 of round 1); the plan now stops on it.
- **A re-voice in a new voice** moves every line: skip the span render and run the full chain (`run_cut.sh`).

## When this file is wrong

The one-shot follows this file and fixes it in the same session wherever it was wrong or silent: the command that
failed, the step it missed, the number that didn't hold. A fix is a plain edit here, not a new R number (those are
David's). By the end this file is the procedure the next video follows.

## Fixes from the Table restart (2026-11-05, R443 to R453)

- **Stage 2, added marks:** a box typed from the mapping can miss on the take (four of seven did on Table's take02). Check
  every added box on the take's own frames before the take is planned for review: the take's logged click box (the
  runlog's `target_css_box` plus the page's (4, 80)), a box measured on its frame, or a text read of something unique on
  screen. Text reads find the first match in reading order: "Custom color" matched "Recent custom colors", "Total"
  matched "Pin totals", and after a click the next dialog's own title can match.
- **Stage 3:** the intro's talk before the roadmap must leave room for the series card (to 6.28 s), the avatar label
  and the opening pop-ups: VIDEO_RULES W6's Part 2 value (about 12.5 s with one pop-up, 13.5 with two); a
  one-sentence promise leaves too little (R448). Table round 3's clone: 13.8 s to "We'll work".
- **Stage 3:** a `card_until` word is matched with its punctuation stripped on both sides (fixed 2026-11-05: "I'll"
  never matched before).
- **Stage 9:** the chain checks the manifest's `.lib` keys; when the picks are other builds, check them by hand after
  `cards`, then resume with `FROM=render`.
- **Stage 11, the fresh review (R190):** look hardest at what a line names as a result after an action (a new title, a
  Total row, the bars a step added): the camera follows click targets and marks, so a result with no mark can stay off
  screen for the whole line. Give it a mark or a zoom.

## Fixes from Table round 3 (2026-11-05, R451 to R455: David's notes, his clone)

- **Stage 2, a typed value the viewer must read** (a hex color, a name): give the typing step its own voiced line, with
  `zoom.read`, `zoom.on` on the box and a mark on it, as Table's p3.10 and p3.17. An unvoiced type step gets no camera
  beat, so its `zoom.on` is ignored, and a hold of its result is trimmed to keep the next line on time (FF8700 stayed off
  camera through two rounds). A `during` line over several clicks can be split at its comma to free the typing's part.
- **Stage 2, a dialog the lines treat as a whole** (K14): a `whole` with a box measured on the take's frame,
  `"from": "result"`, `until_step` the step that closes it and `"fit": "zoom"`; the camera now sets off only after the
  opening click has landed (plan.py, as `appears` does). A mapping box can be far off (Table's New sheet box was).
- **Stage 3, a term chip or card's size:** `textfit.fitted()` sizes it to balanced lines (R451, G31), so give the most it
  may take, never a hand-typed box; an astra build with its own padding gets its own constants (Table's
  `astra_chip_box`). A full-screen card's title spreads the kit's `WRAP` (CSS balance narrows the lines, not their box).
- **Stage 7:** a tight zoom on a line inside a wider held shot doesn't win (the planner's R295 hold, INTERVENTIONS T35):
  check the camera keyframes in `edit_plan.json` around the line, not only the step's zoom.
- **Stage 10:** `tools/rederive_keep_clear.py` keeps a backup named after the old round (`pip_keep_clear.<round>.json`)
  and refuses to overwrite one: on a new take, rename an older take's backups first.

## Fixes from Pivot Table's first draft (2026-11-05, R461 to R464)

- **Stage 2, a changed visual:** after a change of visual type, check the visual still shows what the lines name (a
  pivot's later years sat behind its own scroll bar at 790 px); if not, the take widens it on camera, a line saying why
  (R463, VIDEO_RULES X9).
- **Stage 3, the camera on a pane:** a line that names a change in the table after a click in the Properties pane gets
  a box on the table's result, on a word after the click, so the camera goes there; a fixed zoom on the pane kept the
  table off screen through three lines (the blind review's stops).
- **Stage 3, the Part 1 card:** its `hold_s` and the step's `card_s` change together (card_s = hold + 0.2 + exit 0.6);
  shorten both when the precheck finds the first line's take mark under the card.
- **Stage 12, a placement change:** a keep-clear or presence change moves the oval through the whole main body; the
  span render doesn't see it (PV6), so render the full final.

## Fixes from the overnight run (2026-11-06 night, R519: HeyGen for five, an extra credit, six first drafts side by side)

Six build agents (`research/reviews/tj1_overnight_20261107/AGENT_BRIEF.md`) and the HeyGen work shared one desktop and
one render lock; the details are in GOTCHAS ("The overnight run").

- **Several builds at once:** a build that needs the desktop for a short, fixed job ahead of the others reserves it
  (`python tools/desktop_status.py reserve "<what>" --minutes=N --owner=X`; X's own `busy` consumes it). The render lock
  has no queue: poll it every 2 s with a cap of hours, and expect each build to spend 45 to 110 minutes waiting with
  six running. Deadlines in shell timers are relative (`$(( $(date +%s) + N ))`), never a clock time past midnight.
- **Stage 2, Tableau drags:** a manual step that is a right-button or Control drag is a drag step with `action.button`
  "right" or `action.modifiers` ["Control"]; `drop_wiggle_s` (about 1 s) only where the Marks card refuses a plain drop
  (a layer's Size or Label), never on a shelf; drop on a shelf at x 0.15, not 0.08. A step lists its live marks before
  any added one. A sibling exercise's mapping dumps (same Starter, same steps) can stand in for a mapping stretch.
- **Stage 2, the driver has no double-click:** take the manual's double-click by Tableau's other route (an axis:
  right-click > Edit Axis; an Analytics item: drag it onto its target) and say so in `ONE_SHOT.md`.
- **Stage 3, an extra credit at the end:** the goal line, then the picture made off camera (the Solution's sheet in a
  Tableau of your own at 125%), the hint boxed on one place; the card dissolves into the picture on the card line's last
  word; the picture holds to the main body's end; a presence moment on the main body's last line keeps the outro's
  carried stay (R493).
- **Stage 7, round scripts:** run `chain_remotion.sh` with `env -u FROM` (it reads its own `FROM`); a STATUS file kept
  across restarts needs its waits to match from the restart's own start line.
- **Stage 10, rendered (HeyGen's web app as of 2026-11-06 night):** the engine menu has "Avatar 6 Beta" at its top and
  opens slowly (`heygen_body.menu_option` waits); an Avatar III scene shows "Free Preview" and no coins badge, so read
  the balance after each video; a Submit that leaves only a Draft charges nothing: `heygen_body.py submit ... --again`;
  the Projects folder is a virtualized list, so read it in steps
  (`research/reviews/tj1_overnight_20261107/heygen/scroll_all.py`). The intro's `--open-head`: the voice onset minus the
  last frame before the mouth parts (`heygen/open_head.py` on `mouth_strip.py`'s output; check each strip).
  `research/reviews/tj1_overnight_20261107/heygen/` (`heygen_all.sh`, `post_all.sh`, `final_all.sh`) is the run to
  copy for several videos at once. The series card's face check reads 0 px on HeyGen's moving head (Pivot, Table and
  tonight's five): known.
- **Disk:** six Tableau drafts and five finals took about 45 GB; a finished, uploaded run can move to
  `G:\aidv_archive\runs\` (robocopy /E /MOVE) with a pointer note left in `runs/`.
