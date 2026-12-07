# Rules: David's decisions, one home each

Every rule the pipeline follows lives here once, numbered. Other files point to it ("see R23") and never restate it.
Numbers (sizes, times, colours) live in `exercises/<ex>/edit_settings.json` or `voice.json`; a rule names the setting
that enforces it. Where two sources disagreed, the newest dated decision won; the losers are listed at the end, with
the conflicts still open for David.

Numbers are never reused or renumbered; a new rule takes the next free number in whichever group fits.
Each entry: **rule**, then *who and when*, then *enforced by*. "Not built" means the rule stands but no code does it
yet.

## Hard limits

- **R1 The workshop folder is read-only.** `<DOCUMENTS_DIR>\Learning-David-Pc\Workshops\2026-10-08_UT-MSTC`.
  Code from it is copied into `pipeline/vendor/` with a provenance header (source path, copy date, changes), never
  imported or edited. *Brief constraint, 2026-10-05.* *Enforced by:* `pipeline/vendor/` headers.
- **R2 Test account <YOUR_GITHUB_ACCOUNT>.** The account the takes run in. Its date limit (S6 and later after
  2026-10-08; send nothing to Claude, change no repo) is lifted by R64. *David, 2026-10-06.*
- **R64 The whole exercise starts now, before the Oct 8 workshop.** Takes may create repos and codespaces, send
  prompts to Claude Code, and use or change the existing workshop repo and codespace. Their codespaces use the
  workshop's class key (the `ANTHROPIC_API_KEY` Codespace secret). The exercise doc and template are final. The first
  target is a rough cut of all six parts: Andrew's voice, no intro, outro or avatar. R3 (create, never delete) and R4
  (secrets) still hold. *David, 2026-10-06; he accepted the risk to the workshop setup and the class key's budget.*
  Claude still prefers fresh take repos (R19) and says so before a take touches the workshop codespace. David
  deletes the test account's repo and codespace before the class (2026-10-07).
- **R3 Create, never delete.** The automation may create repos (`<YOUR_REPO>-take<NN>`) and codespaces. It
  never deletes them; David deletes old takes in batches. *David, 2026-10-05.* The full take uses a fresh repo named
  exactly `<YOUR_REPO>`, so p1.02's line is true; test takes keep the `-take<NN>` names. David deleted the old
  test repo and codespace on 2026-10-07. *Claude's recommendation, accepted by David, 2026-10-07.*
- **R4 Secrets.** Read only through `pipeline.config.get_section()` (AWS Secrets Manager `<SECRET_STORE>`); never
  written to a file in this project or printed. Claude never touches secret forms, never types passwords or keys into
  a page, and never screenshots a form that holds a real key value. *David, 2026-10-05/06.* *Enforced by:*
  `pipeline/config.py`.
- **R5 YouTube: private uploads only.** The pipeline may upload, private only. The OAuth client is in `<SECRET_STORE>`
  → `youtube_oauth`, the token at `~\.giddyup\youtube_token.json`; both are shared with GiddyUpSocial
  and never go back under OneDrive. Public release is David's, by hand in YouTube Studio. *David, 2026-10-06.*
  *Enforced by:* `pipeline/publish/youtube.py` (`PRIVACY = "private"`, checked after upload).
  **Exception, at David's word:** Section A's tutorial (<UNLISTED_VIDEO_URL>, the link on the reel's card; corrected
  2026-10-27 from <UNLISTED_VIDEO_ID>, which David's note in `reel_r7/reel_plan.json` calls a duplicate) and its highlight reel go to
  **unlisted** once uploaded; Claude set it through the API. Uploads still go up private first. *David, 2026-10-19*
  ("Please change from private to unlisted.").
- **R6 Phase 0 uses no paid APIs.** Narration is Microsoft's Andrew through edge-tts; ElevenLabs arrives in Phase 1;
  no HeyGen avatar in Phase 0. *David, 2026-10-06.* *Enforced by:* `voice.json` `engine`.
- **R7 The workshop Edge profile is never signed in to Microsoft,** or personal data would appear on camera. It stays
  signed in to GitHub as <YOUR_GITHUB_ACCOUNT>. *David, 2026-10-06.* *Enforced by:* pre-flight profile check (SPEC §9).
- **R8 The workshop browser is shared.** Claude asks before taking over a window David may be rehearsing in and never
  closes his tabs. *David, 2026-10-06.*
- **R9 Skill installs come from official repositories only,** into `.claude/skills/`, with versions in
  `skills-lock.json`. *2026-10-05.*
- **R10 Machine-wide file searches use es.exe** (Everything), not recursive `Get-ChildItem`. *David.*
- **R11 The published Quick Series videos stay unchanged.** They are a style source only. *David, 2026-10-06.*
- **R60 The pipeline makes the editing judgement calls; David does the final review.** The goal is a video he can
  publish with minimal further editing. Where a rule leaves a choice (a tight spot, a cut or a speed-up, where a
  caption goes), the pipeline decides from what is on screen, not by waiting for a note. David's notes and edits are
  exceptions, and each one is a lesson: Claude proposes the setting or rule change it implies. *David, 2026-10-06.*
- **R12 The audience is the public, standalone viewer,** not the workshop cohort. No "class key" or "your
  instructor"; say "your Anthropic API key" and point to a separate Setup video. *David, 2026-10-05.*
- **R58 The test account's GitHub CLI sign-in is kept** after the workshop for video work
  (`%USERPROFILE%\.workshop\gh`), overriding the workshop's post-workshop cleanup. *David, 2026-10-05.*

## Capture and takes

- **R13 OBS records the right-hand monitor.** Display Capture of DISPLAY1 (x = 1920), which has no taskbar, in the
  pipeline's own `AIDV` profile and scene collection; David's `Untitled` ones are restored after every take, even a
  failed one. *David, 2026-10-06 (slice S1).* *Enforced by:* `pipeline/capture/obs.py`; pre-flight (work area equals
  bounds).
- **R14 Each take opens its own Edge window,** maximized on that monitor, so the recorded tab strip shows only the
  take's tabs. Nothing else may cover the monitor. *S1, 2026-10-06.* *Enforced by:* pre-flight (topmost window).
- **R15 The real pointer stays off the capture monitor** during a take, and OBS "Capture Cursor" is off. *David,
  2026-10-06.* *Enforced by:* pre-flight (the pointer's position, checked since 2026-10-07: OBS's setting did not keep
  it out of p5_take01/02, GOTCHAS); `obs.py` (`capture_cursor: False`). The sliver at the right edge of p5_take02's
  full-frame shots is accepted as it is, with no blur (*David, 2026-10-07: "It's fine"*).
- **R89 The pipeline clears the capture monitor itself.** Before each recording (the first and, after the Part 5
  pause, the second) every other window that covers the capture monitor moves to the left-hand monitor, keeping its
  state, and the real pointer moves to the primary monitor (R15); the windows come back after each recording.
  *David, 2026-10-07 (VS Code, Snagit and his Edge window were moved by hand for p5_take01/02).* *Enforced by:*
  `pipeline/capture/screen.py` (`clear`, `restore`, `park_pointer`; `runs/_moved_windows.json` lists what is moved
  until it is back), called by `pipeline.s1` and its `--resume`.
- **R16 Edge toolbar items are hidden in recordings:** Copilot, Favorites, split screen, extensions, the profile
  notification dot; also the favourites bar, sidebar, translation offers and password prompts. *David, 2026-10-06.*
  *Enforced by:* pre-flight checks Copilot and Favorites (`HIDDEN_TOOLBAR`); the Quick Sight profile turns off the sidebar button, the favourites bar, saved passwords and translation offers (`pipeline/capture/browser.py`); since R312 item 10, pre-flight's `hidden()` also checks split screen (`browser.show_edge_split_window_toolbar_button`, now in
  `browser.py`'s `SEED`) and the sidebar; the extensions button, the profile button, its dot and the link preview have
  no Edge setting found and are printed "NOT CHECKED" (`UNCONFIRMED`; `tests/test_preflight_r312.py`) (2026-10-29).
- **R17 Cursor, zoom, marks and captions are drawn in the edit,** never baked into the recording, so style and timing
  change without a retake. Tools that draw a cursor into the recording are ruled out. *Brief decision 10; David,
  2026-10-06.* *Enforced by:* Remotion `EditPass`.
- **R18 The recorder over-records; pacing is made in the edit.** Capture is silent; a step records until its line's
  length plus a pad, and after a wait longer than the cut threshold it records a full line's length after the result
  (the end-freeze fix). *Brief decision 9; fix 2026-10-06.* *Enforced by:* `runner.py` `NARRATION_PAD`,
  `LONG_WAIT_S`.
- **R19 One exercise, one take.** Parts are never spliced from different takes (the codespace name shows in the tab
  and URL). A failed take starts again on a fresh take repo. *Workshop rule, 2026-10-05.* For the full take, R92.
- **R92 A failed full take starts again on a new codespace in the same repo** when the take left the repo untouched
  (nothing committed or pushed): the repo must be named exactly `<YOUR_REPO>` (R3), its API key secret is
  already ticked, and a new codespace starts as clean as a fresh repo's. The stopped codespace stays until David
  deletes it (R3). *David, 2026-10-08 (full_take01 stopped at p4.12).*
- **R20 Retakes are a last resort.** Fix what you can in the edit by cutting, stretching or freezing: re-voiced lines,
  new sentences, pauses and pacing are edit changes (a re-voiced line slides onto the existing take). Retake only when
  the recorded action itself is wrong or missing, and before proposing one, say why the edit can't do it. *David,
  2026-10-06.* *Enforced by:* `plan.py` (live-step anchor).
- **R21 Tool versions are pinned and logged in every run header;** the edit warns on an unknown version. *Brief
  deviation 12, 2026-10-05.* *Enforced by:* run-log header (SPEC §5).

## Narration

- **R22 The Phase 0 voice is Andrew (`en-US-AndrewNeural`) at −15%.** *David approved, 2026-10-06.* *Enforced by:*
  `voice.json` `rate`.
- **R94 The Phase 1 voice is David's ElevenLabs clone "David Teacher"** (voice `<ELEVENLABS_VOICE_ID>`), called through
  ElevenLabs' own API (`/v1/text-to-speech/{voice}/with-timestamps`), not OpenRouter: OpenRouter's ElevenLabs route
  offers only preset voices and returns no timestamps. The model is `eleven_multilingual_v2` until a pronunciation
  test says otherwise. The account's pay-as-you-go plan voices the clone; its `can_use_professional_voice_cloning:
  False` only blocks training new clones. ElevenLabs and HeyGen calls are approved for Phase 1 work; report the
  credits used. *David, 2026-10-12 ("sounds fine," on `runs/_voice_test_20261012/`).* *Enforced by:*
  `engines.ElevenLabs`, chosen by a voice file: `voice_clone.json` for the CSC13 test (R98); `voice.json` is still
  Andrew's.
- **R99 Only what changed is voiced, and paid for.** A line is voiced again only when its own words or the voice
  change. Adding or editing a neighbouring line doesn't re-voice it: the neighbours go to ElevenLabs as context
  (`previous_text`, `next_text`), which isn't billed. This matches the ElevenLabs web app, where only the changed
  section is charged. *David, 2026-10-12.* Measured that day: adding p2.10a2 (88 characters, with about 200 characters
  of context) voiced that line alone and logged 19 units, the same 0.22 units per character as every earlier call.
  *Enforced by:* `build.cache_key()` (a line's own spoken text and the voice); the clone's earlier clips were re-keyed,
  not re-voiced.
- **R103 Narration gets a click and pop pass before the edit, every time,** as David's own recordings go through
  Audition's click removal before he ever hears a pop. Don't wait for him to find one. *David, 2026-10-13* (round 3's
  pops were gone; he wants the pass to be standing, not a fix after the fact). *Enforced by:*
  `pipeline.narration.clean` (built 2026-10-13): edge fades, ElevenLabs' stitching bursts silenced, and clicks inside
  the speech found by its own detector (a spike above 4 kHz, `CLICK_DB` 31 dB over its neighbourhood: the clone's
  sharpest consonant measures 29.2) and repaired by ffmpeg's `adeclick` within 2 ms of each click only (run on whole
  clips it rewrote the plosives). The plan's notes list each repair; a click left after it is a warning. The CSC13
  test had one (p2.10d at 7.43 s, 42 samples). Cleaned clips are named `<key>.c<VERSION>.wav`, so a new pass never
  changes audio under a saved project (R61). Audition can't run unattended; iZotope RX 12 (De-click) is installed but
  its licence is unchecked.
- **R23 Announce, then act.** The pointer starts moving on `cue_word` (the start of the phrase that says where), and
  the click lands 0.35 s after `click_word` (the target's name) starts. The edit warns when a click falls outside the
  window after its name. *David, 2026-10-06 (after S3).* *Enforced by:* `runner.py` `CLICK_AFTER_NAME`;
  `cuts.click_after_name_max_s`; `pacing.move_after_cue_s`.
- **R24 Confirm the result out loud.** After a click, a short clause says what changed, so the result is narrated
  while it appears (announce, act, confirm). *David's style, NARRATION §2; 2026-10-06.*
- **R25 No dead air.** Think of a radio talk show. The gap between lines is `pacing.gap_between_lines` (0.4 s). It
  runs longer, up to 2 s, only while something worth watching happens on screen, which the edit can measure as the
  picture changing during the gap. A line ending in a comma runs straight into the next ("Open the data folder, and
  select…"). Close gaps in the narration (a clause confirming the result), not with silence; the edit cuts silent
  footage to fit and warns about gaps it can't close. 2 s is a ceiling, not an allowance. *David, 2026-10-06 (his
  Premiere edits cut 1.5 s and 2.0 s gaps the planner had left).* *Enforced by:* `pacing.gap_between_lines`,
  `max_silence_s`, `activity_min_pct` (the picture-change test, `pipeline/edit/activity.py`), `comma_pause_s` (the
  silence between the words of a run-on); `plan.py` also takes a step's result from the picture (the runner logs it
  up to 1.1 s late) and cuts still footage off the end of the previous step when a line would start late. On take 05
  this reproduces both of his gap edits exactly. The ceiling holds over sped-up typing too: 3.3 s of silence while the
  dashboard prompt was typed was too long (David, 2026-10-12, CSC13 test). Such a gap is closed with a line that plays
  during the step's action (a line-only step with `during`), and the line check reports any gap over the ceiling,
  moving picture or not.
- **R26 On-screen labels get a spoken pause before them** ("under - By repository"). Every label named in a line is
  listed in `narration.labels`; the spoken text gets the voice's `label_pause` (Andrew " - ", 0.43 s; ElevenLabs a
  `<break>`). Captions are unchanged. *David, 2026-10-06.* *Enforced by:* `voice.json` `label_pause`;
  `pipeline/narration/build.py`.
- **R27 Humor: a little here and there.** Superseded by R65 (no humor).
- **R28 A click line says where, what, and (first time) why:** the place relative to something already seen, the
  exact on-screen label, and on first mention its purpose. *NARRATION §3, 2026-10-06.*
- **R29 Lines are written for the ear.** Sentences of about 12 words, none over about 25. Literal values get a spoken
  form with commas as pacing marks. Anything that varies per take (names, IDs) is explained, not just read.
  *NARRATION §7–§9, 2026-10-06.*
- **R30 Episode frame:** promise → why it matters → roadmap → "So, let's get started." → walk-through → "Let's
  recap." (mirroring the roadmap) → the standard call to action, word for word (NARRATION §1). *2026-10-06.*
- **R31 Display text and spoken text are separate.** Captions and the approved script use the display text; the voice
  gets the spoken text, respelled locally before sending. Do whatever helps the voice get it right (escalation in SPEC
  §5.5). *David, brief deviation 3, 2026-10-06.* *Enforced by:* `pronunciation.json`,
  `exercises/pronunciation_common.json`; a sentence that ends on a respelled term gets an ellipsis in the spoken text, because edge-tts
  reads "dev." or "lib." as an abbreviation and runs on (GOTCHAS); the build checks every sentence-end pause (R85).
- **R32 Neighbouring lines are sent with each line** on any engine that supports request stitching; editing one line
  regenerates it and its two neighbours. *David, 2026-10-06.* **Superseded by R99:** the neighbours go as context only and don't enter the cache key (`pipeline/narration/engines.py`, `build.py`) (the notes pass's audit, 2026-10-29).
  **Amended by R99 (2026-10-12):** the neighbours go to ElevenLabs as unbilled context only; editing a line re-voices
  that line alone, never its neighbours (built: `build.cache_key()`).
- **R62 A beat where the narration changes mode.** At a sentence break inside a line where the narration switches
  between explaining and instructing, the picture holds and the voice pauses about 0.5 s longer than its own sentence
  pause. *David, 2026-10-06, from his Premiere edits:* +0.6 s at "…lists the files in your repository. | Open the data
  folder," (explain → instruct) and +0.4 s at "…and select monthlysummary.csv. | The first line lists…" (instruct →
  explain). He called it a feel; refine the number as more of his edits come in. *Enforced by:*
  `pacing.mode_switch_beat_s` (0.5; 0 turns it off), `pipeline/edit/sentences.py` (instruct = a clause starting with
  an imperative verb), `plan.py` (splits the line, holds the picture when the beat falls after the cue word). See the
  *David confirmed, 2026-10-06:* a beat at every explain/instruct switch, as written. On take 05 that is six
  beats where his own edit had two (72.39 s against his 70.30 s); the rule wins over that edit.
- **R129 A little humor comes back, paired with overlays.** An occasional light aside, carried by an overlay or a
  short motion graphic, as in David's Quick Series (03-QuickArch03, 04-Knowledge_Bases04 in
  `D:\Videos\QuickSeries\AmazonQuick.prproj`); the narration may be rewritten to set them up. How often and where is
  settled in the overlay plan (R130). *David, 2026-10-14* ("several of those things are attached to a bit of humor,
  which is why I was thinking we might do a bit of rewriting of the text"; asked, he chose to revisit R65). Replaces
  R65.
- **R65 No humor. The script is straight.** Superseded by R129 (2026-10-14). No asides, jokes or wry lines, and no drop-in clips or gag sound effects.
  Explanation, contrast and warnings stay, in plain words. *David, 2026-10-07, on the whole-exercise draft.* Replaces
  R27.
- **R66 The narration matches the tone and voice of the Quick Series** (ep02 Interface, ep03 Architecture, ep04
  Knowledge Bases; scripts in `D:\Videos\QuickSeries`). How that voice works is in `research/style_study/NARRATION.md`:
  the demonstrator in the first person ("I'll click …"), "we" and "let's" for the plan, "you" for what the viewer sees
  or does on their own, complete plain sentences. *David, 2026-10-07.*
- **R67 Prompts may be typed instead of pasted.** A long prompt is typed at natural speed, and the edit speeds the
  typing up or cuts its middle, so the take doesn't depend on pasting into the Claude panel. The narration says "I'll
  enter this prompt"; the description carries every prompt for viewers to copy. *David, 2026-10-07.* *Enforced by:*
  `typing_mode: full` in steps; the speed-up is built (`plan.py`'s `bridge`, typing sped up; `pipeline.edit.premiere`) (the notes pass's audit, 2026-10-29).
- **R68 This exercise video is not published,** so its script has no call to action; R30's frame ends at the recap.
  *David, 2026-10-07.* The same holds for the remaining videos (Cleaning Data, Combining Weather and Flight Data,
  Document Your Project): no call to action. *David, 2026-10-07.* **Amended by R203 (2026-10-16):** what decides the
  call to action is whether David wants it in the video, not whether the video is published.
- **R69 The opening and the recap have motion graphics on screen,** never a bare browser: text slides in Remotion,
  timed to the narration, over a still of the finished dashboard taken from the take. *David, 2026-10-07 ("we need some
  motion graphics"; the dashboard still is the pipeline's job).* *Enforced by:* `exercises/<ex>/slides.json` (the on-screen text),
  `pipeline.edit.slides` and `remotion/src/Slides.tsx` (David's FullScreenTitle, BulletPanel, ComparisonTable and ep02
  roadmap looks, ported); the runner saves the still at the step marked `still`. The splice: `pipeline.edit.premiere`
  writes `<run>_full.xml` (opening + the camera sequence + recap, R34's dissolves) when `runs/<id>/graphics/` holds
  them.
- **R70 The pipeline picks Part 5 itself; David reviews it at the proxy.** No approval before recording. The take
  stops recording after Part 4 (the dashboard open) and resumes for Parts 5 and 6 in the same codespace: two recordings
  of one take (R19), joined at the Part 4/5 section boundary under R34's dissolve. In between, with capture off, Claude
  explores this take's dashboard and picks 3 to 4 interactions and one defect that is (1) visible on screen within
  seconds, (2) describable in one sentence (what I clicked, what I saw, what I expected: the doc's feedback pattern),
  (3) plausibly fixed in one round, and (4) shown fixed by repeating the same click. The doc's own example (the map
  zoomed in until it is almost blank) is preferred when it occurs. The dashboard is reloaded before recording resumes.
  If the reload still shows the defect, a second round of feedback follows on camera; after two rounds the take stops
  and asks David. *David, 2026-10-07.* *Enforced by:* the steps' `pause` (`pipeline.s1` stops recording and leaves the
  take's tabs open; `--resume` reloads the dashboard and records the rest); `pipeline.generated.explore` (the
  off-camera look: controls, tries, screenshots) and `generated.json`, which `pipeline.generated.merge` folds into
  `steps_<run tag>.json`; the second round as conditional steps (`only_if.eval`, `same_as`) and a stop at p5.16a
  (`otherwise: stop_take`); `pipeline.post.join` (one recording, one clock) and the plan's cut at the join.
- **R86 Finish the dashboard video first; then the next exercises, which chain.** The dashboard video is completed
  (Part 5, Part 6, the graphics splice, one full take) before any other exercise. The next exercises are Cleaning
  Data, Combining Weather and Flight Data, and Document Your Project, in that order, and they chain: each starts from
  the repo the previous exercise left, the dashboard exercise first. So their takes run in order on the same repo
  (R19 per exercise), and a script names the files the earlier exercises produced. *David, 2026-10-07.* The Setup
  video R12 points to is not on the list yet.
- **R71 With no visible defect, Part 5 asks for an improvement** in the doc's style ("Add a comparison of taxi-in and
  taxi-out times."), and the lines that promise a problem switch to their approved `improvement` variants (p5.15c,
  p5.15f, p7.02, and the roadmap's on-screen "Explore and request a change"). *David, 2026-10-07.* *Enforced by:*
  `narration.variants` in steps, `variants` in `slides.json`; `generated.json` `mode: improvement` switches the steps'
  lines (`pipeline.generated.merge`); the slides' variant is chosen at the graphics splice (partly built: `pipeline.edit.slides --variant=` takes it by hand; nothing picks it from `generated.json` (the notes pass's audit, 2026-10-29)).
- **R87 Every feedback prompt ends "Then restart the dashboard so I can check it."**, every round, every take, though
  the doc's pattern is only "what I clicked, what I saw, what I expected". Claude won't stop a server it didn't start
  (p5_take01), and the reload must show the new version. *David, 2026-10-07.* *Enforced by:*
  `pipeline.generated.merge` (`FEEDBACK_END`, added to any `feedback_prompt*` variable that lacks it).
- **R88 The opening and recap still is the dashboard after the fix,** not as it first opened. *David, 2026-10-07.*
  *Enforced by:* `still` on p5.15h (the repeat of the defect's click) in the steps; `pipeline.generated.merge` gives
  a second round's repeat of that click the same `still`, and the later one overwrites the first.
- **R74 The dashboard "may or may not" open on its own; the video shows where to click if it doesn't.** The template
  forwards port 8050 with `onAutoForward: openBrowser`, so Codespaces may open the dashboard by itself while Claude
  builds. p4.13 says so, then shows the Ports tab and the globe as the way to open it. *David, 2026-10-07 (replacing
  the doc's "it will likely not open").* *Enforced by:* p4.13a's text; the runner closes tabs that open by themselves
  during a live wait (`close_stray_tab`), so the take always shows the Ports route.
- **R75 Narrate only what the viewer can see, and point to it.** A line that names something on screen (a file, a
  reply, a form, CLAUDE.md) gets a mark or arrow on it. Nothing comes from the session log alone: if Claude did it
  but the screen doesn't show it (a skill loaded, a file written, "it tested the code"), show it, put it in an
  overlay, or speak in general terms ("Claude may install tools or write code to do its work"), or leave it out.
  *David, 2026-10-07, on s7_take06 (2:14 "Claude checks CLAUDE.md" with no mark; 4:28 dataviz and app.py not on
  screen; 4:47 "tests it" not shown).*
- **R76 Claude's choices are one possibility; say so.** LLMs are non-deterministic: live lines frame what Claude did
  as this run ("In this case, ...", "Claude may suggest ..."), and the reply walk-through mentions things Claude
  *likely* suggests, as examples. *David, 2026-10-07.*
- **R77 Text the viewer must read is shown whole.** When it is cut off on screen (a long prompt in the message box
  with a scrollbar, a reply in the narrow panel), an overlay shows the whole text and the highlights go on the
  overlay, not on half-hidden screen text. Widening the side panel is the other option (harder to automate).
  *David, 2026-10-07 (2:26: the rule marks drawn where the prompt had scrolled out of the box; 3:17: the reply
  scroll shows too little to follow).*
- **R124 Every on-screen thing a line names gets its mark, panes and options included.** R75 holds for overview lines
  too ("The Data pane on the left lists our fields"): Claude doesn't trim a draft's marks to save time. *David,
  2026-10-14, Section A round 1: 00:08:38:22 to 00:08:59:20 ("Interactive sheet" and "Pixel-Perfect report" named but
  not pointed out), 00:09:02:21 (the Data pane named but not shown: "point it out with a rectangle or an arrow").*
  *Enforced by:* the steps' marks; the camera keeps each one in title-safe (R123). *David approved round 3's marks,
  2026-10-14.*
- **R132 Section A's lines are fine for now, not final.** A draft line heard in a round and left alone isn't approved:
  the lines may change as overlays are layered on (R130). *David, 2026-10-14* ("They are ok for now but I really
  don't know how things will work as we begin to layer on overlays").
- **R78 Don't talk about something already gone.** A line refers to what is on screen now: say it before it is
  dismissed (the question form before Escape), or not at all. *David, 2026-10-07 (4:09: "I could answer each of
  Claude's questions" after the form was closed).*
- **R79 Every overlay is legible on any background,** light ones included (the title card at 4:28 was hard to read
  over the light IDE). *David, 2026-10-07.*
- **R80 An overlay item says what its sentence says.** Each item on a list overlay sums up the sentence spoken while
  it appears, at that sentence's level: a sentence about the shape of the reply gets "Shape of the reply: findings,
  options, and questions", not the questions themselves. The item appears on the first word of what it sums up
  ("findings", not "questions"). *David, 2026-10-07, round 2 (3:53; in Premiere he moved the last bullet 2 s earlier,
  onto "findings").* *Enforced by:* the item's `at_word`; the line check's item/sentence table (R85).
- **R81 On screen means readable at that moment.** A line names something as on screen only if the viewer can read
  it in the frame as it is named. A question behind a tab whose title is cut to "Aud…", text scrolled out of a box, or
  a row that appears later doesn't count: leave it out, or say where it is. Sharpens R75. *David, 2026-10-07, round 2
  (4:00: the form showed only the layout question; "how to handle 2020" and "who the audience is" sat behind its
  tabs).* *Enforced by:* the line check (R85), OCR of the frame at each named thing's word.
- **R91 Claude may install a headless browser's system libraries on camera.** When Claude asks to run
  `sudo ... playwright install-deps` (to screenshot its own dashboard and check the layout), the runner clicks Yes
  where the viewer sees it, the prompt plays at 1x (R39), and a live line says what it is, as this run's choice (R76).
  Any other sudo, or anything risky chained onto it, still stops the take. *David, 2026-10-08 (full_take01 stopped
  on it in p4.12).* *Enforced by:* `allow` in the step list (every live wait), `runner.py` (an allow removes only what
  it matches from the prompt, and whatever is still RISKY stops the take).
- **R33 Live-step narration is written after the run** from the Claude log and stills; David approves it. *Brief,
  2026-10-05.* *Enforced by:* `pipeline.post.live` (the harvest Claude drafts from); lines go in
  as `draft` until David approves (S7).
- **R93 No em dashes.** Nothing the pipeline writes for the viewer or for David's approval uses an em dash (—): narration
  (display and spoken text), captions, slides, overlays, title cards, scripts and video descriptions. A spaced en dash
  or a double hyphen standing in for one counts too. Use a comma, a colon, a period or parentheses instead. The em
  dash reads as machine-written. *David, 2026-10-12.* *Enforced by:* `pipeline.narration.build` `r93()` (stops the
  build before anything is voiced) and the line check (R85: any text in the plan). Slides and video descriptions
  aren't checked yet. The exercises' step lists have none as of 2026-10-12.
- **R181 No double breaths.** Two inhales within about 1.5 s with no speech between them (a beat splitting a line, two
  lines butted together, a cut) lose the earlier one: it is muted, the words untouched. Single breaths stay. A beat
  (R62) never splits a breath: it is placed at a word's end, from the word timings. *David, 2026-10-15, on round 7*
  (00:01:15:06 to 00:01:16:00: p1.03's beat split the audio at 6.6 s, inside an inhale, so half a breath, a 0.5 s
  pause and the rest were heard; "Those should be muted without cutting out the words. I'm not saying that every
  breath should be muted. But double breaths are a problem"). *Enforced by:* `pipeline/narration/breaths.py` (inhales
  between words: 17 to 42 dB under the clip's speech, out of near-silence, centred near 2 kHz; one with a catch under
  0.25 s is one breath), `plan.line_beats` (a beat in the first silence after the earlier word, `breaths.beat_point`),
  `plan.mute_double_breaths` (after the loudness pass), the check `pipeline.edit.checks` breaths. Built 2026-10-15
  (round 8): it found note 2 and three more split breaths on round 7; none on round 8.
- **R253 Every factual claim is checked against the Quick Sight docs and the manual before voicing.** Every claim in
  the script and in every overlay's text (how Quick Sight or AWS behaves, limits, the names of interface parts,
  definitions, facts about the data) is checked against the downloaded Quick Sight documentation
  (`<DOCUMENTS_DIR>\Learning-David-Pc\Quick Suite\docs\Amazon Quick Documentation\2026-09-15\`;
  the user guide's `.txt` is searchable) and the course manual. Each claim, its verdict and its source go in the
  exercise's `FACT_CHECK.md`. On how the product behaves (SPICE, limits) the docs win; on what the interface looks
  like the screen wins (the docs lag); a claim neither covers is reworded to what the screen shows. Nothing is voiced
  while a claim is open. Every video. *David, 2026-10-27, on the Athena one-shot* (00:03:29:13: "an uploaded file has
  to live there" is wrong, SPICE is required for uploaded files and optional for other sources; "Do these type of
  problems indicate that we need to fact check against documentation before finalizing a script?"; "Ok to each of
  these."). *Enforced by:* `CREATE_A_VIDEO.md` (the step before voicing), `exercises/<ex>/FACT_CHECK.md`. Not built as
  code: Claude runs a docs checker, the second reader (R254) and a skeptic who re-checks every flag.
- **R254 A second reader checks every line against the data and the screen before voicing.** A model other than the
  one that wrote the script (Fable by default, on the Claude plan) reads the narration and the overlay text in order,
  with each step's still and the data, and flags: data read wrong (highs vs lows, days vs nights), counts the viewer
  needs ("there's only one table"), anything named before it is on screen, a definition mid-sentence (R256) and
  sentences hard to follow by ear. Its findings and how each was settled go in the same `FACT_CHECK.md`. Every video.
  *David, 2026-10-27, on the S3 one-shot* ("warmest night" on a heat map of daily temperatures; asked whether that
  means bringing in Fable or another model; "Ok to each of these."). *Enforced by:* `CREATE_A_VIDEO.md`,
  `FACT_CHECK.md`.
- **R256 A definition gets its own sentence.** Never an appositive in the middle of a sentence: "I'll select Amazon
  S3. S3 is Amazon's cloud storage for files.", not "I'll select Amazon S3, Amazon's storage for files." Narration is
  heard, not read. Every video. *David, 2026-10-27, on the S3 one-shot* ("Amazon's storage for files" was hard to
  follow by ear; "Ok to each of these."). *Enforced by:* the second reader (R254).
- **R260 Section B's videos are voiced on ElevenLabs v4, warmer; "Quick Sight" is voiced "QuickSight".** From the
  Athena and S3 reworks on: model `eleven_v4`, David's clone through `use_pvc_as_ivc` (the instant version of his
  professional clone, which is trained only for v2), stability 0.4, similarity 0.75, a fixed seed, and the audio tag
  "[warm, upbeat teaching tone]" at the start of each request (not spoken, but billed). Amends R94 (the "David
  Teacher" clone on `eleven_multilingual_v2`) for these videos; Section A stays on v2. The voice gets "QuickSight",
  the captions keep "Quick Sight" (R31). IATA and JSON are voiced as words through inline IPA, which v4 honours
  (SSML phoneme tags it ignores): IATA /aɪˈɑːtə/ ("eye-AH-tuh"), JSON /dʒeɪˈsɑːn/ ("jay-SAHN"), in both videos
  (settling Athena's letters-or-word question: the word). The long tag stays: the shorter "[warm]" (cheaper) was
  rejected because it mispronounced S3, and the Creator plan (from 2026-10-27, 125,835 characters a month) makes the
  long tag affordable. *David, 2026-10-27*, from four blind clips of one S3
  paragraph and two pronunciation auditions (`research/voice_ab_20261027/` and its `audition_v4/`: "I like ...
  D.wav"; "Q2_QuickSight.wav is best."; "IATA_inline_ipa_r2.wav"; "JSON_dict_ipa_r2.wav and JSON_inline_ipa_r2.wav
  are both good"). *Enforced by:* `exercises/<ex>/voice.json`, `pronunciation.json` (an entry's `ipa` and a plain
  lower-case stand-in for the aligner); `pipeline/narration/engines.py` (v4's settings; the tag and the IPA reach
  ElevenLabs only, never the aligner or the captions), `pipeline/narration/phonemes.py`. Built 2026-10-27.

## Cuts and pacing

- **R34 Hard cuts between pieces of a recording;** no crossfade. A 1.0 s dissolve appears only at a section
  boundary. *David's style, adopted 2026-10-06.* *Enforced by:* `cuts.crossfade_frames: 0`. The section dissolve is
  built only at a paused take's join (R70, `cuts.section_transition`, listed for Premiere; EditPass shows a hard
  cut). R83 adds the one other place a transition goes: a cut of Claude's working time. The dissolve into the recap
  graphics is as long as the recap's still lead-in allows (0.8 s); *David, 2026-10-07: "0.8 s is fine"*, so the
  approved recap timing stays.
- **R35 Waits are cut, never shown.** A wait that would leave more than 2 s before the next line can start (R25) is
  cut or sped up; both are timing tools, chosen per case. The default gap treatment is `cut` (David's pick in S3).
  *David, 2026-10-06.* *Enforced by:* `cuts.gap_treatment`, `cuts.cut_above_s`.
- **R36 Freeze-holds are normal;** the edit warns only above a long hold. *David's style, adopted 2026-10-06.*
  *Enforced by:* `cuts.hold_warn_s`.
- **R37 Playback is 1.0x by default.** Speed-ups are for timing: typing, and waits that aren't cut (R35). Sped-up
  footage carries no on-screen speed label ("×4"), time-lapses included. *Brief; David, 2026-10-06.* *Enforced by:*
  `cuts.speed_min`, `cuts.speed_max_s`; `EditPass` draws no badge.
- **R38 A cut never splits a narration line;** the line keeps playing over the picture after the cut. *SPEC §6.4,
  2026-10-05.* *Enforced by:* `plan.py`.
- **R39 Live waits:** under 20 s real time with the cut rules; 20 s to 3 min time-lapsed to 6 to 8 s; over 3 min a
  3 s title card ("Claude is building: about N minutes") then a 6 to 10 s time-lapse. Permission prompts and
  David-approved error-then-fix moments stay at 1×. *Brief decision 3, deviation 10, 2026-10-06.* *Enforced by:* `timelapse` in `edit_settings.json`,
  `plan.py` `Timeline.timelapse` (prompts kept at 1x from the run log); error-then-fix moments are not picked yet.
- **R82 A part boundary pauses about 1.2 s between lines, not 1.9 s.** The extra pause at a part change is 0.8 s on
  top of the 0.4 s gap (it was an unreviewed 1.5 s SPEC default). *David, 2026-10-07, round 2: he cut two of the three
  part-boundary gaps, all over a still picture, 1.90 → 1.07 s (Part 2/3) and 1.90 → 1.30 s (Part 3/4); 1.2 s is
  their mean.* *Enforced by:* `pacing.pause_at_part_boundary`.
- **R83 A cut that skips Claude's working time gets a visible transition:** a 1.0 s Page Peel (David's ep04 look:
  send, page peel, the finished answer; another visible transition would do). It tells the viewer time has passed.
  Only cuts made while Claude is working (between a prompt's send and Claude going idle) get one; page-load and other
  cuts stay hard (R34), and a time-lapse needs none (its speed shows the time). *David, 2026-10-07, round 2 (4:39: he
  put a Page Peel where he had cut dead air mid-build; "a visible transition marks skipped time").* *Enforced by:*
  `cuts.work_cut_transition` (type and length), `plan.py` (`transitions` in the plan: one at each prompt, at the last cut
  of Claude's work before its result, preferring a cut clear of marks and cursor gestures, else flagged; *David,
  2026-10-07: a transition at each prompt, and he keeps the ones he wants*), `pipeline.edit.premiere`
  (transition items on the nest's Recording track at the cut, where the skipped footage is the outgoing piece's
  handle; Premiere imports them as a Cross Dissolve (Legacy), GOTCHAS, and David adds the Page Peel by hand for now).
  R90 drops the transition where the skipped time is too short to matter. **Amended by R105:** the pipeline places the
  Page Peel in Premiere; David no longer adds it by hand.
- **R105 The pipeline puts the work-cut transitions in place in Premiere; David never fixes them by hand.** R83's
  transition is Premiere 26's new Page Peel, or another still-supported transition as plain to the viewer ("a slap
  in the face that gets noticed"); never the Page Peel Premiere 26 retired, which the XML import maps ours to (it
  arrives as a dissolve). *David, 2026-10-13* ("I'd rather not have to manually fix transitions. I'm ok with using
  the new page peel"). *Enforced by:* `cuts.work_cut_transition.in_premiere`; `pipeline.edit.premiere` writes
  hard cuts and `transitions.json`, and `pipeline.edit.ppro.project` places each one with QE's `addTransition`
  and reads it back (`aidvTransitions`; tested 2026-10-13 on a scratch build: placed 25.0 to 26.0 s, rendered).
- **R90 No transition for a prompt whose cuts all skip under 1 s** of Claude's work: such a cut hides no real time.
  A prompt with any longer cut keeps its one transition (R83). *David, 2026-10-07 (four of p5_take02's five Page
  Peels skipped 0.24 to 0.60 s; s7_take06 had one at 0.31 s).* *Enforced by:* `cuts.work_cut_transition.min_skip_s`
  (1.0), `plan.py` (a note names each prompt left without one).

## Camera

- **R40 Full frame while a navigation's URL or new page matters,** so the URL and tabs are visible. *David,
  2026-10-06 (framing decision and S4 notes).* *Enforced by:* `camera.py` (navigate and new-tab steps),
  `zoom.min_full_s`.
- **R41 Then zoom in at once** on the coming work, as soon as the full-frame need ends, not waiting for the next line.
  *David's S4 notes, 2026-10-06.* *Enforced by:* `camera.py`, `zoom.max_early_s`.
- **R42 The camera rests at 1.35x and goes up to 2x only for tight spots;** a little softness is fine at 2x. A tight
  spot is chosen by the pipeline (R60: where the text in focus would be too small on a phone; partly built since R283: a mark round text under 12 px gets a closer shot) or by a
  note, which sets the step's `zoom.max` in steps.json. *David,
  2026-10-06 (replaces the 1.5x cap).* *Enforced by:* `zoom.level` (rest), `zoom.max` (cap), `zoom.soft_factor`;
  step `zoom.max`. **Amended by R283** (2026-10-28): past 2x where a mark around small text needs it to read on a
  phone (S3's "34" at 2.33x); noted in the notes pass (2026-10-29, decision 4). **Amended by R336** (2026-10-31): up to 2.9x
  for what the viewer must read.
- **R72 The Claude Code panel steps zoom to 2x** (`zoom.max: 2` on each step whose work is in the panel): its text is
  too small to read at the 1.35x rest. *David, 2026-10-07, after the S6 test take.* *Enforced by:* step `zoom.max`
  (R42); set in the steps next session.
- **R43 A beat outside the view: ease out slightly** if a wide mark still fits, otherwise **pan**. Nearby work is
  panned to, not zoomed out of and back in. *David's S4 notes, 2026-10-06.* *Enforced by:* `zoom.refit_min`,
  `zoom.pan_s`.
- **R44 Zoom out at a click that opens a new tab,** on the cut. *David's S4 notes, 2026-10-06.* *Enforced by:*
  `camera.py`, `cuts.ring_hold_s`.
- **R123 What the narration refers to sits inside title-safe, and whole.** The screen not fitting the frame at the
  1.35x rest is fine, but anything a line refers to (a mark, a click target, a dialog, a panel, a menu) sits inside
  the title-safe area of the zoomed view, never against its edge: 96 px from the left and right of the output frame,
  54 px from the top, and 100 px from the bottom, where captions and YouTube's progress bar sit. When a dialog, panel
  or menu is referred to, the whole of it fits inside those margins; if it can't at 1.35x, the camera zooms out, to
  full frame if needed, rather than crop it. The camera follows what a step opens (the Windows Open dialog, a page
  modal, a menu) until it closes. Where keeping the browser chrome out would crowd a box against the top, the chrome
  shows whole instead. The pipeline frames this itself: David doesn't fix camera keyframes. Things at the screen's own
  edge (the Data pane at x 8) can't get the margin; the camera goes as far as the frame allows. *David, 2026-10-14,
  Section A round 1* (00:00:43:06 the Open dialog crowded at the top; 00:01:10:21 part of a dialog; 00:06:39:07 the
  dataset name out of view; 00:09:02:21 the Data pane out of view; "Make the pipeline do that itself"; he accepted
  Claude's title-safe recommendation: "Do it"). *Enforced by:* `zoom.safe_px`, `zoom.whole_min_level`, a step's
  `whole` (its box measured from the take's frames, `appears`), `camera.py`; the line check's framing check (R85).
  *David approved round 3's framing, 2026-10-14* ("These look good": the eight round-3 checks). R125 replaces the
  "zoom out, to full frame if needed" part.
- **R125 1.35x is the norm; zoom changes are rare and have a reason.** "135% is great." Zoom out further only when
  the viewer really needs to see the whole screen, not one part of it; zoom in further now and then to bring focus to
  one place, especially for a longer stretch (R42's tight spots). Otherwise pan: lots of zooming in and out makes
  viewers ill. A dialog the lines treat as a whole is framed at its own size, not the screen's: the Windows Open
  dialog at about 1.15x ("whatever zoom level the dialog box is"), not full frame; a dialog a little too big for the
  1.35x view is panned to the part being talked about, not eased out to. Full frame for nothing is a bug: 00:11:56:29
  in round 3 (p2.19's mark, padded 1 px above the page, was read as a mark in the browser bar, R40). The Open
  dialog's empty file-list space is white space David would cut out by hand and zoom in further; noted, no reshoot.
  R40 and R44 (full frame while a navigation's URL or new page matters) stand: there the viewer needs the whole
  screen. *David, 2026-10-14, on round 3* ("If you zoom out to the whole screen like at 00:11:56:29, it's too small to
  see"; "it's good that you don't go beyond 135%"). Replaces R123's zoom-out. *Enforced by:* `camera.py` (a step's
  `whole` is framed whole at `zoom.level` when it fits there; when it doesn't, the step's `whole.fit` says what
  happens: "own" frames it at its own size, the box filling the frame with no title-safe margin (`own_shot`; the Open
  dialog comes out at 1.093x), "pan", the default, keeps the level and the planner leaves the dialog out of the
  camera's beats, so it pans to what the lines name inside it; an ease-out never goes below `zoom.refit_min`, the
  camera pans instead); `plan.py`'s chrome-mark test judges a rectangle by its centre and an arrow by its head, so a
  pad reaching above the page no longer reads as the browser bar. Built 2026-10-14 (round 4): Section A's camera has
  three levels, 1.0 at the start, 1.093 through the Open dialog, 1.35 everywhere else, and 22 moves, all pans.
  R197 lets the camera zoom further out while what the line is about stays clearly readable there.
- **R45 Camera moves are linear;** the cursor keeps its eased motion. *David, 2026-10-06.* *Enforced by:*
  `remotion/src/camera.ts`, `zoom.ramp_s`. **Amended by R302** (2026-10-29): moves are decisive, and a moment of
  easing into and out of a real move is fine (the notes pass, decision 4).
- **R197 Zoom out further when what the line is about stays clearly readable there.** Under R125's 1.35x norm, the
  camera may zoom out, to full frame if needed, when the thing the line talks about is big enough to read clearly at
  the lower zoom: at 00:10:56 on round 8's sequence the new visual's large "You need to add or remove ..." text would
  have read at 100%, where 1.35x cropped it. In every video. Amends R125. *David, 2026-10-16* ("If the text/object
  being discussed is large enough to be clearly seen when zoomed out further, zomming out further is ok"; not worth a
  re-render for Section A, R195). *Enforced by:* not built (`camera.py`: a step's `whole` checked at the lower zoom
  against R198's text floor). **Amended by R310** (2026-10-29): only for something read whole at full frame; a box
  wider than the zoomed view keeps the zoom and pans (R295).
- **R198 Text a line names is at least 14 px tall in the output frame; 12 px where fitting everything leaves no
  room.** Measured as OCR's text box on the 1920x1080 frame. 14 px is the aim; 12 px is acceptable where more zoom
  would push out something that must stay in view; under 12 px the text isn't on screen (R81). In every video.
  *David, 2026-10-16* (on Fable's suggestion to raise the named check's floor from 12 to 14 px: "14 is desirable but
  in cases where we cannot fit everythong on the screen, 12 is acceptable. That, or a variation of that, should be
  reported as a universal rule"). *Enforced by:* the named check's floor stays 12 px (`checks.MIN_READ_PX`); a first
  mention under 14 px (`SMALL_READ_PX`) is listed as "R198 small" in `checks/report.md`, not made a marker, because at
  R125's 1.35x rest Quick Sight's interface text measures 12 to 13 px (21 named labels on round 8): R202 settles it.
  The camera's zoom choice doesn't use it yet.
- **R202 12 px is fine at the 1.35x rest.** R198's 14 px aim doesn't move the camera off its rest: named text 12 to
  13 px tall at 1.35x reads well enough. The aim applies where the camera is elsewhere (a dialog at its own size, a
  zoom-in). Amends R198. *David, 2026-10-16* (asked whether 12 px is fine at the 1.35x rest or small-text apps should
  rest at about 1.5x: "12px is fine at 1.35x"). *Enforced by:* the named check lists "R198 small" only where the
  camera isn't at `zoom.level`; on round 8 that leaves three labels in the Windows Open dialog (00:01:26 to
  00:01:45, framed at its own 1.093x), R198's own exception.
- **R259 S3's heat map may zoom past the 2x cap, to read -2 and its neighbours.** A one-moment exception to R42 (the
  camera rests at 1.35x and goes up to 2x only for tight spots): at "Dallas Fort Worth dipped to two below zero" the
  camera frames the date labels and the DFW numbers from Feb 14 to 19 at about 3x, so the -2 is at least 14 px tall
  (VIDEO_RULES K7), with an arrow to it as it is named. The recording is 1080p, so 3x is soft: David sees 2.5x and
  3x stills first (R249). *David, 2026-10-27, on the S3 one-shot* ("font too small even zoomed": zoom in further
  than the rule's max for this one). *Enforced by:* `exercises/qs1_section_b_s3` (the step's `zoom` and the
  exercise's `zoom.max` and `soft_factor` in `edit_settings.json`, both 3.0 for S3); `pipeline/edit/plan.py` warns
  when a step's `zoom.max` is above the cap (`camera.cap_of`), instead of clipping it silently as before.

## Cursor and marks

- **R46 The cursor, click rings and Epic Pen marks grow with the zoom,** as David's real pointer and live marks do
  in his recordings. They are drawn in source space inside the camera, sized to look right at the 1.35x rest: the
  cursor 36 px (about 48 px on screen, David's S2 size), the ring 65 px (about 88 px). The cursor is visible from
  frame 0 at its parked point. *David, 2026-10-06 (S2 sizes; growth with zoom).* *Enforced by:*
  `cursor.height_px`, `cursor.ring_diameter_px`; `EditPass` draws them inside `Camera`.
- **R47 In live segments the cursor is hidden,** except for autopilot approvals, which show as normal clicks.
  *SPEC §7.1, 2026-10-05.* *Enforced by:* `plan.py` `cursor.hidden`, `remotion/src/Cursor.tsx`.
- **R48 Marks come in two kinds, and both are used.** In the flow: drawn-gesture arrows and rectangles that appear as
  drawn, with no fade-in (David draws them live with Epic Pen; ep02 1:14–1:25). Overview moments: edit-layer marks
  that fade in and out and are sometimes animated (ep02 0:23–0:30: rectangles on regions, an arrow that grows and then
  travels between them). *David, 2026-10-06.* *Enforced by:* `marks.fade_in_s` (overview), `plan.py`.
- **R49 A mark on a click target is drawn live, before the click:** draw, hold, release, then click. A fast cursor
  needs a drawn cue. *David, 2026-10-06.* *Enforced by:* `runner.py` `mark_gesture`, `marks.draw_s`,
  `marks.release_after_s`.
- **R50 A drawn mark holds until its area has been discussed:** by default the end of the sentence that names it,
  with no maximum; `until_word` overrides. The floor for a short sentence is 1.8 s on screen (the draw plus
  `marks.hold_s`). *David, 2026-10-06 (he holds the Epic Pen click until he is done
  talking about that area).* *Enforced by:* `marks.hold_s`, `marks.min_hold_s`, `marks.fade_s`. **Amended by R128:**
  for a click target the hold ends at the click, not at the end of the sentence.
- **R51 Marks look like David's own, by kind; one accent colour.** Orange #F16F05, no fill, one mark at a time; the
  click ring uses the same orange.
  - *Epic Pen marks* match his live look: about 5 px stroke (growing with the zoom, R46), slightly rounded corners,
    an open chevron arrowhead.
  - *Overview marks* match his Premiere roadmap: 8 px square-cornered rectangles, and his `Arrow01` (large filled
    head, #E86F3B), constant size in screen space.
  *David, 2026-10-06.* *Enforced by:* `marks.color`, `stroke_px`, `corner_px`, `head_px`, `overview_*`;
  `remotion/src/constants.ts` `RING_COLOR`.
- **R63 An overview arrow comes to rest only on what the narration names.** When it travels away with nothing to
  point at, it keeps moving until it has faded, so it never seems to point at something unimportant. *David,
  2026-10-06 (he slowed the test arrow's travel and turn to end with its fade).* *Enforced by:* `marks.py`
  `overview_path` (a step mark's `then` stops; it rests on each named stop, at least `marks.min_hold_s`; a stop named
  after its release becomes a move through the fade, `marks.overview_exit_s`), `marks.travel_s`; exported to Premiere
  as Arrow01 keyframes. No exercise uses overview marks yet; tested on take 05 with a scratch step.
- **R84 A mark frames the whole thing it names:** the whole tab (icon to close button), the whole button, the whole
  row, with a small margin, never just the words inside it. OCR finds the text; the box comes from the element (its
  page box, or for the browser's tabs, the tab shapes in the frame). *David, 2026-10-07, round 2 (5:29: the box ran
  from the first tab's title to the second's and clipped the second tab).* *Enforced by:* `marks.py` (chrome tab
  targets frame whole tabs); the line check's full-resolution mark crops (R85).

- **R121 Marks mix rectangles and arrows, each chosen by what reads best.** *David, 2026-10-14, on round 2's SPICE
  arrow* ("I like it. I like mixing rectangles and arrows. Use both across the video, chosen by what reads best").
  The pipeline chooses (R60): an arrow for a small target (an icon such as a pencil, a radio button or a caret), where
  a rectangle would be a tiny box, and for a card that already has its own outline; a rectangle for a labelled
  control, a row, a card or a pane (R84). A step's mark may name its kind, and `kind_locked` keeps it. *Enforced
  by:* `marks.kind_auto` (`arrow_max_px`), `plan.py` (a drawn rectangle on a small target is redrawn as an arrow in
  the same time, from the logged gesture). *David approved round 3's arrows, 2026-10-14* ("These look good").
  **Amended by R309** (2026-10-29): a pane a line names gets the highlighter (R184), not a rectangle.
- **R122 Spotlight dimming is one of David's styles:** in his own editing he sometimes dims every part of the screen
  except what is being discussed. It belongs to the motion-style project, not to the pipeline yet. *David,
  2026-10-14.* Built since: the `highlight` mark kind (`plan.py`), drawn by `remotion/src/overlays/Highlighter.tsx` (the notes pass's audit, 2026-10-29).
- **R128 A click target's mark is drawn while the line is spoken, and the click lands on the name.** The mark is
  drawn during the lead-in ("On the left, I'll click ..."), released at the target's name, and the click lands 0.35 s
  after the name (R23), so the confirming clause plays over the result (R24) and no silence opens around the click.
  For a click target, R50's hold ends at the click, not at the end of the sentence; R49's order (draw, hold, release,
  click) stands. The cursor and marks are drawn in the edit, so the planner re-times them and cuts the recorded hold
  (still footage) to fit; no retake. *David, 2026-10-14, on round 3's silences* (00:01:24:10 to 00:01:28:12,
  00:05:27:01 to 00:05:29:00, 00:05:55:16 to 00:05:57:22: "I don't see why the editing can't be such so that the
  drawing happens while the vocal is in play"). Claude's diagnosis: R49 plus R50's hold put each click 2 to 3.6 s
  after its name, after the line had ended (at 00:01:24 the line said "the buttons below become available" before
  the click). *Enforced by:* `plan.py` (`click_mark_timing` and the R128 schedule: the recorded approach and draw
  keep their pace; the hold is `marks.hold_s`, longer when the lead-in from the cue word allows so the pointer sets
  off on the cue word (R23), never under `marks.click_hold_min_s` (0.6 s) on a short line, where the gesture starts
  before the line instead, and never longer than the recording holds; the mark is released on the name and the click
  lands `pacing.click_after_name_s` (0.35 s) later; the recorded hold's still footage is cut right after the
  completed shape, or frozen longer when the recording is short; a hover lit by the pointer's move to the target is
  kept, so the cut stops before that move; after the release the pointer reaches the target in 0.3 s, at most
  2000 px/s, so a rectangle is drawn from the corner far from the click, ending near it). Built 2026-10-14 (round 4):
  all 64 live click marks of Section A, 74 s of still hold cut, every click 0.35 to 0.37 s after its name, the video
  15:07 instead of 15:44.
- **R184 A named region gets the highlighter; a named control gets a rectangle or an arrow.** A pane, list or other
  region a line names is shown with the highlighter (the spotlight dim: everything else dimmed); a button, field or
  other control with an R51 rectangle or an arrow (R121). R159 still holds beside an overlay (a rectangle, not the
  dim). Applies R142 and R171. *David, 2026-10-15, on round 7* (00:04:31:28, the Schema pane named with nothing on
  it: "should in someway highlight the Schema pane. I'd suggest dimming everything else"). *Enforced by:* the steps'
  highlights (R142); the named-but-not-pointed-out check (R186).
- **R186 Everything a line names that is on screen is pointed out, in every video, and it is checked.** R171 as a
  rule for all videos: each label, quoted word or interface term a line names that the viewer can see then gets a
  mark, a highlight or an overlay within that sentence. *David, 2026-10-15, on round 7* (00:14:27:08, "Action 1"
  named with no mark: "This implies a rule that could be followed for all videos"). *Enforced by:* the check
  `pipeline.edit.checks` named (each label, quoted word or capitalised term a line names that OCR reads on screen, at
  least 12 px tall, needs a mark that frames it during its sentence, read at the mark's own time; a dialog the camera
  frames whole counts; repeats and a step's `not_pointed` waivers are listed apart). Built 2026-10-15 (round 8): it
  found notes 5 and 7 on round 7; 20 first mentions remain on round 8, for David's scope decision. R199 narrows it.
  **Amended by R255** (2026-10-27): an overlay no longer counts as pointing a thing out; it needs a mark too.
  **Amended by R306** (2026-10-29): a dialog framed whole no longer counts as pointing out what is named inside it.
- **R199 R186 narrowed: mark what the line tells the viewer to find, look at or click.** Four kinds of on-screen
  names need no mark of their own: a landmark that only helps find something else ("next to monthlysummary, I'll
  click the pencil icon"), text while it is being typed, a result or value read out as it appears ("East is the
  busiest", "Activation is Select"), and the page or tab a click lands on ("It takes you back to the My stuff page").
  Nothing is marked a second time. Round 8's 20 unmarked names stay as they are (R195). Narrows R186, and R75, R124
  and R171 with it. *David, 2026-10-16* (Claude's recommendation: "let's go with your recommendation"). *Enforced
  by:* the check `pipeline.edit.checks` named: `not_needed()` reads each unmarked name's sentence for the four kinds
  (listed as waived, not markers); a term named before at the same place is a repeat; an arrow points at the text
  near its head, and the click target's own name is pointed out by its mark. Built 2026-10-16: on round 8 it leaves
  one of the 20 (the "Sheet 1" tab at 00:13:01, "The tab above the title still reads Sheet 1"); the arrow on SPICE
  at 00:07:18, missed before (its head stops at the word's corner), now counts. **Amended by R282** (2026-10-28): a
  result that lands or appears in another place is pointed out. **Amended by R306** (2026-10-29): the fourth kind
  goes; a page a line names gets its heading marked.
- **R255 An overlay explains; a mark points.** Amends R186: an overlay no longer counts as pointing a thing out. When
  a line tells the viewer to find or look at something on screen (R199's scope), it gets a drawn mark even while an
  overlay is up; beside an overlay the mark is a rectangle or an arrow, not the dim (R159). The overlay keeps clear
  of the marked area. Every video. *David, 2026-10-27, on the Athena one-shot* (00:04:24:06, "look under each column
  name": the overlay was up, no mark; 00:10:43:03 to 00:11:05:26, the fields moved to their wells: "we can have an
  overlay and also have the cursor drawing shapes on the screen at the same time. Perhaps there should be a rule about
  this."; "Ok to each of these."). *Enforced by:* the check `pipeline.edit.checks` named (an overlay no longer counts
  as cover) and `tools/overlay_review.py` collisions (an overlay over a mark's box, and a dim beside an overlay:
  reported, not enforced; R149 leaves overlays to David's judgement). Built 2026-10-27, reviewed by Fable
  (`research/reviews/fable_r108_20261027.md`).
- **R258 Marks the take never made are added in the edit, not by a retake.** A mark David asks for on something the
  take didn't click (a rectangle, an arrow, a highlight) is placed in the edit on its own layer, its box measured on
  the recording, so it can be added or moved after the take and David can move it in Premiere. Claude sizes the work
  in the code and tells David before building it. *David, 2026-10-27* (the Athena and S3 notes: the Configure tab, the
  column-type labels, the x-axis and colour, the fields' arrows to their wells, mid-February, the field wells, -2;
  "ok" to Claude's recommendation over a retake). *Enforced by:* a step mark with `"added": true` and a fixed `box` or
  `match` (never a locator), appended after the take's marks (they pair with the take's measurements by index);
  `pipeline/edit/plan.py` `added_marks_guard` stops the plan on a misplaced or unmeasured one; `from` gives an arrow
  its tail, `release_at_next` and `draw_s` time marks named in quick succession; `pipeline/edit/premiere.py` puts
  them on their own "Added marks N" tracks. Built 2026-10-27, reviewed by Fable
  (`research/reviews/fable_r108_20261027.md`); in use: Athena 17 marks, S3 10.

- **R61 Premiere is David's edit surface.** Every edit is also exported as a Premiere sequence
  (`pipeline.edit.premiere`) he can open, change and save:
  - Overview marks are native layers he can move, retime, fade and re-aim (his `Arrow01`, sized rectangle images).
  - Epic Pen marks and the cursor are transparent clips, one per mark and one per cursor move. He can move, trim,
    fade or delete them, but not reshape them.
  - The recording, cursor and Epic Pen marks sit in one nested sequence with the camera on the nest. **Zoom the
    nest, not the footage inside it**, or the cursor and marks drift off their targets.
  - Captions come in as `captions.xml` (TTML, each cue in its grid position, R53), which he imports and drags to
    0:00, then deletes the one-frame anchor cue (R54). `captions.srt` is a fallback without positions.
  - Each export goes to its own folder (`layers/`, then `layers_r2/`, ...; `premiere*` in older runs, R327) once the
    last one holds its XML, so a new export never changes media a saved project uses.
  - He saves the `.prproj` in the export folder. Claude reads it back, reports what changed, and proposes the
    setting or rule each change implies (R60).
  *David, 2026-10-06.* *Enforced by:* `pipeline.edit.premiere` (the export, with a snapshot of the plan it was made
  from) and `pipeline.edit.readback` (the read-back report and `--against` a re-plan; GOTCHAS for the format).

- **R104 Premiere builds the project; David opens it.** The pipeline drives Premiere itself (its scripting, through
  the AIDV panel's bridge): it imports the round's XML, adds the caption titles and saves `<run>_full.prproj` in the
  export folder, so the import and the caption placing are no longer David's grunt work. The project is organised
  in bins, not left flat as an XML import leaves it (his demo had "Audio" and "Sequences" bins; the structure
  is the pipeline's to choose). *David, 2026-10-13* ("that removes human grunt work. Thumbs up"; "the project is
  quite flat"). *Enforced by:* `pipeline.edit.ppro.project` (`BINS`), `pipeline/edit/ppro/panel/jsx/aidv.jsx`. Claude may run
  Premiere on David's machine while he works in other programs (David, 2026-10-13: "I can live with that"). It never
  closes or quits a project it didn't open: on 2026-10-13 it quit Premiere with David's review copy open (a scratch
  build; nothing of his was saved or lost on disk). `bridge quit` refuses while any project is open.
- **R106 A time David should check is a timecode on the sequence he opens, and a marker there.** Never a line id
  ("p2.10d") or a time inside a clip or a nested sequence: anything Claude asks him to look at or listen to (a
  repaired click, a flag, a question) is named by its timecode on the full sequence and carries a sequence marker
  in the project. *David, 2026-10-13* ("I do not know what p2.10d means"). *Enforced by:* `plan.py` (each line's
  repaired clicks), `pipeline.edit.premiere` (markers on the full sequence and the export summary's timecodes).
- **R107 Premiere stays on the release build; no beta.** A project saved in the beta can't be opened in the
  release, so beta-only features (UXP `MogrtText`, 27.0) wait for a release. *David, 2026-10-13.*

## Captions

- **R126 Captions are 48 px and plain: no word highlight.** David's TitleTest look (R102) at 48 px instead of 40.
  If a word highlight is ever used (short-form, say), it is a Remotion overlay on its own transparent layer, so the
  picture under it (screen or avatar) is unaltered. *David, 2026-10-14, after the A/B in
  `runs/qs1a_20261014_full_take01/caption_ab/`* ("60px is too large and the highlight is too distracting"; for
  karaoke: "Remotion burn in but ... with transparent background so that the main screen ... is unaltered").
  *Enforced by:* `captions.titles.size_px` and `captions.stills.size_px` (48 in Section A's `edit_settings.json`,
  and in every exercise since: Section B's are 48; "other exercises keep 40" was the note before); `pipeline.edit.ppro.titles` writes the size into each title's text value
  (`text_value`: the run's style table) and sizes its box from it (`line_step`, Premiere's auto leading of 1.2 x the
  size). Built 2026-10-14 (round 4); Premiere's own frames of the round 5 build show a 57 to 58 px line pitch, the
  48 px size.
- **R133 A caption leaves bottom centre only for something that stays there.** A mark, a click target or a dialog
  being talked about moves it; the cursor passing through for a moment doesn't. *David, 2026-10-14, round 3*
  ("No reason why caption at 00:01:20:03 should go to bottom left": the cursor crossed bottom centre on its way to
  the radio button). Sharpens R53. *Enforced by:* `captions.cursor_stay_s` (0.6 s in Section A's settings): `plan.py`
  `keep_clear` returns the cursor's box at each 0.1 s of the cue, and `place_captions` moves a caption for the cursor
  only when it sits on the spot for that long; without the setting any moment of it does (the dashboard exercise,
  unchanged). Built 2026-10-14 (round 4): the 00:01:20:03 caption stays at bottom centre.
- **R182 A caption never covers what its line is about, for the whole line.** What the line names, marks or is about
  to click stays clear of every caption cue of that line, not only from the mark's draw to the click. Sharpens R53
  and R133. *David, 2026-10-15, on round 7* (00:02:55:13: the line's first cue sat at bottom centre on the dropdown
  at 2x, because `keep_clear` protected the click target only from the draw to the click; "caption blocks important
  drop down. Should be a rule checking for this sort of thing"). *Enforced by:* `plan.keep_clear` (every line spoken
  during a cue: its click target and marks for the whole line, a big box or a highlight kept clear where possible),
  `plan.place_captions` (no clear spot: the one that covers least), the check `pipeline.edit.checks` captions. Built
  2026-10-15 (round 8): note 3 and the Apply button clear.
- **R192 The caption box is #575757, so captions pass R179's 7:1.** White text on David's #5E5E5E measured 6.48:1;
  #575757 measures 7.23:1, a change hard to see. *David, 2026-10-15* (offered #575757, exempting captions, or
  #595959 at exactly 7.0: "Let's go with A"). Replaces the box colour of R101 and R102 (and R52's #5F5F5F).
  *Enforced by:* `captions.stills.box_color`, `captions.box_color` and the titles' background in Section A's
  `edit_settings.json` and `pipeline.edit.ppro.titles`; the contrast check.

- **R52 Captions are burned in and high visibility,** never relying on platform CC, because the videos go to several
  platforms: Lucida Console 48 px, outlined and shadowed white text on a dark grey box (#5F5F5F) with **no
  transparency** (a see-through box changes with whatever is behind it) and corners rounded at 7 px. *David,
  2026-10-06 (in Premiere he chose a grey box with rounded corners; he asked for no transparency and a dark grey close
  to that pick; #5F5F5F is also the grey of his published captions).* *Enforced by:* `captions.font`, `size_px`,
  `box_color`, `box_opacity` (1.0), `corner_radius_px`, `text_stroke_px`. **Amended by R101, R102, R126 and R192:**
  editable titles with plain text (no outline), 48 px, on a #575757 box with 15 px padding and 10 px corners.
- **R53 Caption placement: two rules, and the first wins.** (1) A caption never covers the focus point at that
  moment, anything the viewer needs to see. (2) Otherwise it sits at bottom centre. When bottom centre is in the way,
  the caption moves to another point of a 3×3 grid (Premiere's nine positions), even if that means some jumping
  around. Each cue is placed clear of the cursor, click rings, marks and targets. *David, 2026-10-06.* *Enforced by:*
  `plan.py` `place_captions`, `captions.top_y_px`, `margin_bottom_px`; in Premiere, `pipeline.edit.premiere` writes
  `captions.xml` (TTML) with one full-screen region per grid point (untested in Premiere until David's next import;
  the read-back counts cues in place).
- **R59 Two lines and about 42 characters a line are guidelines, not limits.** A cue may run to more or fewer lines
  when the moment calls for it. When a caption moves off bottom-centre, wrap it narrower (three lines is fine) so it
  stays well clear of what it is avoiding. *David, 2026-10-06 (he re-wrapped the 1:02 caption into three lines at
  bottom-left).* *Enforced by:* `captions.max_lines`, `captions.max_chars` (wrap defaults);
  `captions.off_centre_max_chars` (30) and `off_centre_max_lines` (3) for every spot but bottom-centre (`plan.py`
  `place_captions`). On take 05 this gives his three-line wrap of the 1:02 caption word for word.
- **R54 Captions come from the display text and its timings,** with no speech recognition, and are also exported as
  `captions.srt`. A caption appears as its first word is spoken, wherever the edit is viewed, Premiere included.
  *Brief, 2026-10-05; David, 2026-10-06 (his take 05 captions ran 1.05 s early after the SRT import: "I would prefer
  if they line up more precisely with the voice").* *Enforced by:* `plan.py` (a cue starts on its first word's
  timing); the export's caption files open with a one-frame anchor cue at 0:00, so a drop at 0:00 lands every cue on
  its words; `pipeline.edit.readback` checks it (cues within a frame).
- **R101 Captions arrive in the editor as clips in David's look,** one transparent full-frame PNG per cue on the full
  sequence's Captions track, at the planner's spot (R53): nothing to import or restyle, and he can still move, retime
  or delete any caption by hand (the human stays in the loop). His look is his restyle of full_take02's captions
  (read back 2026-10-08): Lucida Console 40 px, white, on a #5E5E5E box with 15 px padding and 10 px corners; it
  replaces R52's numbers for these clips. The TTML and SRT are still written, for YouTube's captions. *David,
  2026-10-12.* *Enforced by:* `captions.stills` in `edit_settings.json`; `pipeline.edit.premiere` `caption_stills()`.
  To be replaced by editable titles (R102): a PNG's text can't be edited.
- **R102 The AI makes a first pass of quality; the human finishes in the editor.** Anything David may want to adjust
  arrives in the editor in a form he can change on the spot, so a small change never sends the work back through the
  pipeline. Captions in particular are editable text: adding a line break or fixing a word must take seconds in
  Premiere. This is the point of his CSC13 pitch: don't rely on AI for everything; put the human in the loop where
  it's cheap, and the video editor is that place. *David, 2026-10-13* (on R101's PNG captions; his model is the
  `TitleTest` sequence in `runs/csc13_test_20261012/premiere_r2/csc13_test_20261012_full.prproj`: captions rebuilt as
  titles, #5E5E5E background at 100%, 15 px around the text, roundness 10, placed by hand). *Enforced by:*
  `captions.titles` in `edit_settings.json`; `pipeline.edit.ppro.titles` (one `.mogrt` per cue in his TitleTest
  look at the planner's spot; `pipeline.edit.ppro.project` then has Premiere build `<run>_full.prproj` in the export folder with one native
  title per cue on the Caption titles track, through the AIDV panel's bridge, `pipeline/edit/ppro/`). The PNG
  Captions track (R101) is kept, switched off. *David, 2026-10-13, on the first build:* "They work fine. No problem
  using the normal video tracks and double clicking lets me change text wherever." The text is plain, as in his TitleTest:
  R52's outline is retired for these (David, 2026-10-13: "Caption outline settled").

## Review, privacy and release

- **R55 No final render without David's approval of a proxy.** Superseded by R73 (review in Premiere).
- **R73 Premiere is where David reviews and finishes; no proxy by default.** Each round Claude exports the Premiere
  sequence (R61), checks its own work with stills and contact sheets, and reads David's saved project back (R60). The
  540p proxy and `timeline.html` are made only on request (a phone check, a quick look away from Premiere). The final
  video is David's export from Premiere; `pipeline.edit.final` (the 1080p render and approval gate) stays for a later
  hands-off path. *David, 2026-10-07 ("my preference is Premiere"; renders for both were double work).* Replaces
  R55.
  **Replaced in part by R327** (2026-10-30): Remotion makes the final; Premiere only on request.
- **R108 Fable checks every code change independently.** Once code changes, calls and installs are made and
  tested, a Fable subagent reviews them before the work is called done; Claude verifies each finding against the
  code and fixes what holds up, and the review and its outcome go in `docs/SLICE_LOG.md`. *David, 2026-10-13*
  ("once any code changes and calls and installs and subsequent testing are done, a call needs to be made to Fable
  for independent checking"; Fable reviewed the Premiere export and `pipeline/` on 2026-10-07).
- **R85 Before every export, Claude runs the line check and fixes what it finds before David sees it.** For every
  narration line:
  1. a full-resolution still, OCR'd, at each word that names something: the thing is readable then (R75, R81);
  2. each mark cropped at full resolution: it frames the whole thing (R84);
  3. each overlay item beside the sentence it rides on (R80);
  4. the voiced pause at every sentence end: none runs on (R31);
  5. no silence over a still picture beyond the rules (R25, R82);
  6. no overlapping caption cues.

  The report goes in the export folder; anything it can't settle goes to David as a question with the round.
  *David, 2026-10-07, round 2 ("which check would have caught it before I saw it": each of his five notes maps to one
  of these).* *Enforced by:* `pipeline.edit.linecheck`.
- **R56 Privacy checks advise; David decides.** Scans never stop a take or block approval. They report findings by
  video time; David marks each blur, ignore or retake. Raw footage keeps whatever was on screen and stays local in the
  git-ignored `runs/`. *David, 2026-10-06 (brief decision 17).* *Enforced by:* `pipeline.privacy.report` (OCR of the
  kept footage; masked text only, R4), `privacy_decisions.json` (his choices), the plan's `privacy_masks` (blurred in
  the proxy and the final render); `pipeline.edit.final` lists open findings and never blocks.
- **R57 The avatar appears only in the intro and outro.** *Brief decision 15.* **Superseded by R231 and R239:** the avatar goes on through every video's main body (the notes pass's audit, 2026-10-29).
  **Superseded for Section A by R231 (2026-10-16):** the avatar goes on through the main body as picture-in-picture.
  Whether that holds for later videos is open (Open questions for David, at the end).
- **R100 The avatar never freezes, and it is gone before anyone else speaks.** The audio HeyGen lip-syncs to has
  1.5 s of silence on both sides, so the frames around the line are real (the avatar idles there with its mouth
  closed), never held frames. The camera's first line starts after the intro's dissolve has finished, plus the usual
  gap; the outro's voice starts 0.2 s after the dissolve into it. *David, 2026-10-12* (he proposed filler words such as
  "test, test" around the line; silence was tried first, since spoken filler would move the lips with no sound, and
  the avatar idled through it: no frozen frame, mouth closed). *Enforced by:* `pipeline.edit.avatar` (`PAD_S`,
  `OPEN_*`, `RECAP_*`); the step list's `opens_on_graphic` (the planner's first line); `premiere.camera_span`.
  **Amended by R205 (2026-10-16):** the intro no longer ends before the camera's first line; the avatar speaks it.
  **And by R231:** the avatar no longer leaves after the intro; it goes on through the main body as picture-in-picture.
  The 1.5 s pads stand (R205). The outro's 0.2 s counts from a dissolve that round 6 replaced with the oval's fade and
  growth (R232's mirror), counting it from the main body's end instead: open (Open questions for David).
- **R205 The avatar's intro runs into the main body: its last line is the main body's first sentence.** In Section
  A, "Every analysis begins with data, so that's where we'll start." HeyGen lip-syncs to the main body's own audio for
  that sentence, appended to the intro's audio after the usual gap, in the same render, so the avatar never jumps
  between renders and the main body's captions stay in time. The sentence is heard once, from the main body's audio.
  The avatar's picture carries across the join and leaves when the sentence ends; how it leaves (slides aside, shrinks
  to a corner, dissolves) is David's pick from variants. Kept from R100: 1.5 s of silence on each side of every avatar
  line, as spare footage; the outro's voice 0.2 s after the dissolve into it. *David, 2026-10-16* (on R100's first
  half: "I would still hold to this as it gives us extra tape to work with."; on the second: "I would say that this
  is false. The main body's first line should be the last part of the Avatar's speaking."). *Enforced by:*
  `pipeline.edit.avatar` (a step's `carry_into`, `carry_part`: cut at the silence the audio shows), `pipeline.edit.stage`
  (the intro clip trimmed so the nested approved sequence's first line lands where the avatar speaks it, its own
  Part 1 card handing over under the stage); built in `stage_review_r3` (2026-10-16); the final build is next.
  **Settled by R215 (the dissolve), then amended by R231:** the avatar doesn't leave when the sentence ends: at the
  hand-over it zooms down into the picture-in-picture oval (no dissolve, no gap; from the left third, R232) and goes
  on through the main body.
- **R206 The avatar is shown on a transparent background first.** Reviewed over a checkerboard or a solid colour; the
  background behind it is chosen later. *David, 2026-10-16* ("I'd like to see with transparent background to begin
  with. Therefore any solid color or even the photoshop checkered grid would suffice."). *Enforced by:*
  `remotion/src/overlays/AvatarStage.tsx` (`checkerUntil`). **Settled by R232** (after R225's B1, now set aside): the
  background is the Quick Series cityscape, held still behind the transparent avatar.
- **R207 Removing the avatar's background: HeyGen first, then local tools, then After Effects, then a cloud GPU.**
  (1) HeyGen's own: WebM with transparency from `POST /v3/videos` (`output_format` "webm", for looks trained with
  background separation), or HeyGen's background removal on an existing render; (2) an open-source tool on this
  PC's graphics card (Robust Video Matting first); (3) After Effects' Object Matte, by hand, for a single bad shot,
  since it can't be scripted; (4) an EC2 GPU machine, only if the first three can't do it. Hugging Face, blocked on
  this machine, may be opened if needed (David is admin). *David, 2026-10-16* ("If we need to fire up an EC2 machine
  with gpu ... that is possible and should be noted as such but I don't want to start there."; "This plan is good.";
  "Yes we can move AE from second to third."; "I'm admin on this machine so we can, if necessary, access Hugging
  Face."). The research: `docs/FINAL_R3_PLAN.md`. *Enforced by:* step 1 worked (2026-10-16): `pipeline.edit.avatar`
  (`output_format` "webm"), `pipeline.edit.alpha` (`fix_edges`: HeyGen's edges come premultiplied, plus a despill);
  `tools/avatar_alpha_test.py` for a look's 10 s test. **Still live under R232:** the intro and outro stay transparent
  renders, so the avatar can move and scale over the still cityscape. *Note (a fact, not a decision):* Hugging Face
  isn't blocked on this machine; its IPv6 route to CloudFront resets TLS and IPv4 works (`pipeline/hf_ipv4.py`), which
  is how R227's tools were installed.
- **R208 The avatar may slide while it speaks.** It may move across the frame to make room for graphics during a
  line, not only in a pause. *David, 2026-10-16* ("I guess by movement you mean the whole avatar slides? It can slide
  while speaking."). *Enforced by:* `AvatarStage.tsx` (the avatar's `moves`), `avatar_qs1a.json` "stage".
  **Limited by R224 and R232:** the slide is the stage's alone (in the intro, into the left third beside the roadmap
  card; in the outro, the mirror beside the recap card); the picture-in-picture box never slides, it moves by fades.
- **R209 The subscribe card is rebuilt in Remotion, in two looks for David to pick.** It replaces the Motion Array
  card (R131: away from Motion Array): a close copy of the old one (a YouTube-red bar, the bell, the thumbs-up,
  "Thanks for watching") and the same layout in David's brand colours. His `url.mov` write-on follows it, then the
  hard cut to the logo outro (R96). *David, 2026-10-16* ("Rebuild subscribe card in remotion."; "Yes" to "a close copy
  of the old one ... or your brand colours?", read by Claude as both, to compare; he didn't object). *Enforced by:*
  `AvatarStage.tsx` `SubscribeCard` (looks "red" and "brand"), `UrlWriteOn`. **Settled by R211:** the brand look.
  **Superseded by R232:** the original Quick Series subscribe animation, placed as in QuickArch03, replaces the
  Remotion card.
- **R211 The subscribe card is the brand-colour look.** Of R209's two, the brand look (Outro 2 in `stage_review_r4`)
  is the one; the YouTube-red copy is dropped. *David, 2026-10-16* ("I definitely prefer the more brand centric
  options in Outro 2."). *Enforced by:* the final's stage plan (`look` "brand"), from `final_r4`. **Superseded by
  R232:** the original Quick Series subscribe animation replaces the Remotion card, in either look.
- **R212 The giddyupdata.com write-on has no panel behind it.** `url.mov` is drawn straight over what's behind it, as
  David made it; the cream panel (and the darkening that kept its strokes 7:1 on that panel) goes. If its own colour
  falls under 7:1 on the chosen background, Claude proposes a soft shadow, never a panel. *David, 2026-10-16* ("Note
  that the giddyupdata.com cursive script in the outro has a background. It shouldn't."). *Enforced by:*
  `AvatarStage.tsx` `UrlWriteOn`, from `final_r4`; its contrast measured on the chosen background (G6). **Amended by
  R232:** the url footage exactly as at 00:07:34:03 of QuickArch03 (its own copper, its place and size there), still
  with no panel; as David's logo it is exempt from 7:1, so the shadow fallback doesn't arise. Built in round 6:
  `pipeline.edit.stage` places `url.mov` as a Premiere clip on the track "Call to action (QuickArch03)".
- **R213 Captions never cover the avatar.** Wherever the avatar is on screen, its captions and the approved
  sequence's copied caption sit clear of it; with the avatar in the left third, in the right two thirds. Where
  they go while it is full frame is David's pick (open). *David, 2026-10-16* ("Note that we have some issues with
  the CC overlapping the avatar."). *Enforced by:* `pipeline.edit.stage` (`stage_titles`), from `final_r4`; to be
  added to the measured checks (VIDEO_RULES C7). **Amended the same day:** while the avatar is full frame, captions
  stay bottom centre (over the shirt, as talking-head videos do); only the left third moves them. *David* ("where
  captions go while you're full frame. - bottom, center"). **Open (round 6, `stage_review_r6c` decision 4):**
  through the call to action round 6 puts the captions middle left, at QuickArch03's place, because the subscribe
  animation and the url hold the bottom of the frame; if David agrees, R213 gets that exception. **Measured since
  round 6:** `pipeline.edit.stage` `check_c7_quick` (every third frame of each cue against the avatar's reach, the
  oval and the card) and `pipeline.edit.pip` (the oval keeps `CLEAR_PX`, 12 px, from every caption).
- **R215 The intro's avatar leaves by dissolving (exit C).** Of R205's three exits, the dissolve with the Part 1
  card's fade; slide (A) and shrink-to-corner (B) are dropped. *David, 2026-10-16* (stage review: "C").
  *Enforced by:* the final's stage plan (`exit` "dissolve"), from `final_r4`. **Superseded by R231:** the avatar
  zooms down into the picture-in-picture oval, with no dissolve and no gap (from the left third, R232).
- **R216 The outro's gap between the subscribe card and the write-on stays empty for now.** About 5 s with nothing
  on the right (Section A: during "...consider bringing me in, in person or virtually."); no card added, the
  subscribe card not held. *David, 2026-10-16* ("just leave blank for now"). *Enforced by:* the stage plan as built.
  **Moot in round 6's layout** (`stage_review_r6c`; Claude's reading of R232's call to action placed as in
  QuickArch03): the avatar is full frame through the call to action, so the gap is the avatar talking, with nothing
  added. The rule stands if a later layout brings the empty side back.
- **R217 Image generation goes through Abacus.ai first while its credits last; OpenRouter only where Abacus can't.**
  David's Abacus credits lapse in about a week; R150's Studio session (Edge on CDP 9337, his signed-in profile)
  makes the images. OpenRouter (`tools/gen_image.py`) stays for what Abacus can't do. *David, 2026-10-16* ("Please
  use abacus.ai. I have many credits there that are going away in a week or so. DON'T use openrouter if you CAN use
  abacus.ai."). *Enforced by:* the session plan; Abacus's own cost shown before each Generate (GOTCHAS).
- **R218 The avatar's background: an openly artificial brand stage, chosen after the neon logo.** David leans to
  the Brand Stage look (`research/backgrounds/review_r1/s4_brand_stage_code_sign.png`): a background that is
  plainly graphic avoids a room that looks fake. First the GiddyUp logo as a real-looking neon sign (from
  `CircleOnly.svg`, the mark without lettering), made by image models from the logo, several to look at; then the
  background's colours, picked to contrast with that sign. *David, 2026-10-16* ("I like actually having a background
  but am concerned that it will look artificial and just having an obviously artificial background to start with
  kinda alleviates the problem."; "Let's get some instances of the 'neon giddyupdata logo' to look at before we
  decide on the exact background of the room."). *Enforced by:* `research/backgrounds/` (the neon round next).
  **Superseded by R232:** the background is the Quick Series cityscape; the brand stage is set aside.
- **R214 The avatar's transparency waits for the background.** No more work on removing the avatar's background
  (R207's local tools, the left edge's olive line) until David picks the background: the edge that shows depends on
  what's behind it, and an avatar in a masked box (a picture-in-picture circle or rectangle) over a chosen room needs
  no transparent render at all, which would free the engine choice (HeyGen's WebM is proven only on Avatar III,
  through the API). The research goes on. *David, 2026-10-16* ("That is very clever. Let's delay working on the
  transparency for a bit until we decide on those background images."). *Enforced by:* the session plan.
  **Settled by R220:** the box. **R232 then chose the background** (the cityscape, held still behind the transparent
  avatar), so the wait is over: the intro and outro stay transparent renders (R220, R207), and the main body's oval
  shows the cityscape the looks were recorded on.
- **R220 The avatar sits in a box, not floating free.** Full frame, the avatar and its background shrink together
  into a box (a circle or a rounded rectangle, David's pick from variants) and grow back; nothing of the avatar
  stands on its own over the screen or the cards. The edge HeyGen's matte leaves matters least at box size. The
  intro and outro are still rendered transparent on Avatar III (R219; the same price as MP4), and the pipeline puts
  them on the background and in the box, so the background (R218) can change without a paid re-render; HeyGen's
  own background replacement is the fallback for plan-credit renders that can't be transparent. Whether the box stays
  up through the main body (picture-in-picture throughout, Avatar IV) is still open (its cost: `research/
  heygen_plan/RESEARCH.md`). *David, 2026-10-16* ("Box", to "Box or free-floating?"; "Avatar III" for the intro and
  outro on the new look). *Enforced by:* `AvatarStage.tsx` (the box, to build), from `final_r4`. **Amended by R231
  and R232:** the box stays up through the main body as picture-in-picture (R231 settles the question above); its
  shape is R222 and R224's oval; in the intro and outro the avatar moves and scales over the still cityscape, into the
  left third beside the cards, and shrinks with its background into the oval only at the hand-over, growing back out
  of it in the outro (R231, R232).
  Built: `AvatarStage.tsx`, `pipeline/edit/stage.py` and `pipeline/edit/pip.py` (round 6). Open: David's remark on
  Avatar III for the intro and outro (Open questions for David).
- **R221 Avatar III through the API until a HeyGen plan is chosen; the picture-in-picture is agreed on stills
  first.** No HeyGen subscription yet. The main body's box (R220) is designed on stills (shape, size, place) and
  nothing is rendered for it until David agrees the look. *David, 2026-10-16* ("Before we commit on a subscription
  plan on Heygen, I want to stay with Avatar III via API. Also, I'd like to work on the PiP for the rest of the video.
  However, I DO NOT want to generate video yet. I only want an image of the avatar so that we can agree on the look
  and size and placement before we commit."). *Enforced by:* the session plan; `research/pip/pip_mock.py`
  (`research/pip/mock_r1/`). **Amended by R226 and R229:** David has a HeyGen Pro subscription; Avatar III through the
  API stays for test renders, and the web app makes the Avatar IV renders once the look is agreed.
- **R222 In picture-in-picture the avatar moves around, sized as in David's Quick Series.** No corner is reserved:
  the box goes to whichever corner is clear, as in Knowledge Bases 04 (`research/style_study/STYLE_PROFILE.md`
  section 6): the whole frame at 35% through a 288 x 375 px oval with a 3.5 px feather and no ring, bottom right at
  (0.9266, 0.8236) of the frame and the mirrored spots in the other corners; a move is a 0.3 s fade out, a jump and
  a 0.3 s fade in; hidden while an overlay needs the space. *David, 2026-10-16* ("we can move the avatar around when
  it is PiP mode. You can see how I'm sizing my avatar in 04-Knowledge_Bases04"). *Enforced by:* stills first
  (`research/pip/pip_ep04.py`, `research/pip/mock_r2/`, R221); the planner's corner choice from its own mark, card
  and caption boxes, to build after David agrees the stills. **Settled further by R224.** **Amended by R231:** the
  spots sit further in from the frame's edges than ep04's, which cut the oval off (round 6: 54 px from every edge,
  `pipeline.edit.pip` `EDGE_PX`; 54 or title-safe's 96 px at the sides is `pip_review_r2e` decision 1). Built:
  `pipeline/edit/pip.py` (`pip_spans.json`).
- **R223 The neon sign is GPT Image 2.5's white one.** `research/backgrounds/neon_r1/neon_white_gpt25.png` (the horse
  mark in white glass tubes on a clear acrylic disc); its brand-colour twin (`neon_brand_gpt25.png`) is the runner-up.
  The background (R218) is chosen next, to contrast with a white sign. *David, 2026-10-16* ("These are my two
  favorites: neon_brand_gpt25, neon_white_gpt25. I think I prefer the neon_white."). *Enforced by:*
  `research/backgrounds/` (the background round next). **Superseded by R232:** set aside with R225's wall (the
  background is the cityscape); the sign stays in the library and the catalogue (R154).
- **R224 The picture-in-picture box is the oval, teal inside; it never slides: it fades out and fades in elsewhere,
  or fades to voice only.** R222's ep04 oval, with the Brand Stage teal behind the avatar for now (the background
  inside may change once R218's is chosen). The box moves only by fading out and fading in at another spot, never by
  sliding; when no spot on the screen is clear, it fades out and the narration goes on as voice only until there is
  room again. R208's slide is the intro's stage only, never the box. *David, 2026-10-16* ("Oval and, for now, teal
  inside the box."; "PiP can move to different spots (rule, it never 'slides', it just fades and then reappears in
  another location.). PiP can fade so that there is only voice over if there's no place on the screen for it to
  display for a time."). *Enforced by:* the planner's box placement, to build; until then `research/pip/`.
  **Amended by R231 and R232:** the oval sits further in from the frame's edges (R231; 54 px in round 6) and shows the
  cityscape, not teal (R232). Built: `pipeline/edit/pip.py` (round 6, `pip_review_r2e`).
- **R225 The avatar's background is B1: GPT Image 2.5's teal wall with the white neon sign upper left.**
  `research/backgrounds/stage_r2/stage_gpt25_a.png` (a photographed-looking wall rebuilt by GPT Image 2.5 on Abacus
  from R223's sign, warm out-of-focus lights on the right, light pooling low); the sign stays upper left, beside the
  avatar at full frame. Behind the intro and outro's full frame; the picture-in-picture oval keeps its teal (R224).
  *David, 2026-10-16* ("B1: GPT Image 2.5", and "Yes" to keeping the sign upper left). *Enforced by:* the next stage
  build. **Superseded by R232:** the background is the Quick Series cityscape, held still behind the avatar, and the
  oval shows it too; the teal wall with the neon sign is set aside (built in round 5, `stage_review_r5b`).
- **R226 David has a HeyGen subscription; Claude may use its web app; the API work goes on as before.** Plan-credit
  renders (Avatar IV and V) are possible through the web app, which Claude may drive; R221's Avatar III through the API
  is unchanged. *David, 2026-10-16* ("I've subscribed to HeyGen. You can access via the UI. Doesn't impact our API
  work."). *Enforced by:* the session plan.
- **R227 Word timing comes from the Qwen3 forced aligner and art cutouts from BiRefNet; the new OCR reads beside
  Windows OCR.** The aligner replaces the TTS engines' logged word ends and Vosk (0.06 s off on average against
  ElevenLabs' 0.18 s), with `breaths.beat_point` still the last check before a cut or beat; rembg with BiRefNet
  (`-dc`) replaces white flood-fill keying for generated art, flood fill kept as the fallback; RapidOCR with PP-OCRv6
  is a second reader where Windows OCR fails, never instead of it. *David, 2026-10-16* ("I agree with your
  recommendations.", on `research/huggingface/INSTALL_r1.md`). *Enforced by:* `pipeline/ml/` (`align.py`,
  `cutout.py`, `ocr.py`); wiring them into `pipeline.narration`, `tools/gen_image.py` and the checks is next. **Wired
  in, 2026-10-16:** `pipeline/narration/timing.py` (the aligner's word times, on for new exercises, off for Section A
  and the CSC13 base), `tools/gen_image.py --cutout` (BiRefNet; `--key-white` the fallback) and RapidOCR as the
  line check's second reader.
- **R228 The giddyupdata.com write-on is cream.** With no panel behind it (R212), `url.mov`'s copper can't reach 7:1
  on the teal wall; recoloured cream it measures about 11:1. *David, 2026-10-16* ("Yes", to "OK to make it cream
  (11:1)?"). *Enforced by:* `AvatarStage.tsx` `UrlWriteOn`, at the next stage build. **Superseded by R232:** the url
  footage in its own copper colours, as in QuickArch03, exempt from 7:1 as David's logo.
- **R229 The avatar's look and feel is tested in Premiere on a still picture first; Avatar IV through the HeyGen web
  app only once David is satisfied; Avatar III on the API for any test render meanwhile.** David's HeyGen plan is Pro
  (1,000 credits a month). The first line of testing places a still of the avatar (in its oval, on its background) in
  a Premiere review; no video is rendered for the picture-in-picture until the look is agreed; then the web app makes
  the Avatar IV renders on plan credits. Any test render before that spends the API wallet on Avatar III. *David,
  2026-10-16* ("I got pro. For now use up the API credits using Avatar III if we need further testing. Remember, we're
  just using a pic for our first line of testing in Premiere. When we're satisfied with look and feel, we'll use the UI
  for Avatar IV."). *Enforced by:* the session plan; a HeyGen Edge window (its own profile, CDP) for the web app.
  Built for the box: `pipeline.edit.pip` (the review on a still, `pip_review_r2e`).
- **R230 Claude may restart a stuck Premiere.** When the bridge stops answering (a hang or a dialog nobody can see),
  Claude may quit and restart Premiere, or end its process if it is hung, as long as no project of David's is open
  (R104 still stands: check `app.projects` first whenever the bridge answers; never close his work). Claude may ask
  David to kill other processes. *David, 2026-10-16* ("I had to restart Premiere. You are welcome to restart Premiere
  in the future if you experience such trouble. Let me know if you need any processes killed."). *Enforced by:*
  `pipeline.edit.ppro.bridge` (`quit`, `start`), the session plan.
- **R231 The avatar goes on through the main body as picture-in-picture: from full frame it shrinks into the oval,
  kept a little in from the frame's edges.** Replaces R136 (and R57) for Section A: the avatar no longer appears in
  the intro and outro only. At the hand-over into the main body the avatar zooms down from full size straight into
  the picture-in-picture oval, layered over the main body's opening card; no dissolve and no gap (replaces R215's
  dissolve, which made the face leave and come back 2.6 s later). The oval's size and its teal inside are agreed; it
  sits further in from the frame's edges than ep04's spot, which cut it off. From `pip_review_r1b`: the box over a
  pane the narration is on (00:09:53:05, and 00:12:40:16 to 00:14:32:13) is fine, and so are the voice-only
  stretches (00:00:26 to 00:01:08, the last 41 s). *David, 2026-10-16* ("Can the face just zoom down from full size
  to PiP? I think it could be layered over the overlay at 00:00:01:23 and it would be fine."; "Note that the PiP is
  always a little too close to the edge. It is getting slightly cut off."; "Teal and size is fine."; "Yes, we are
  working on a rule change. The avatar will shrink from Full screen to PiP."; "Fine" twice). *Enforced by:*
  `pipeline/edit/pip.py` (the inset, the hand-over), at the next build. **Amended by R232:** the oval shows the
  cityscape, not teal, and the zoom-down starts from the left third, where the avatar sits beside the roadmap card,
  not from full size. Built in round 6 (`pip_review_r2e`, `stage_review_r6c`): the oval 54 px in from every edge
  (`pip_review_r2e` decision 1), up from the main body's first frame, the zoom-down 0.6 s and linear.
- **R232 The intro and outro go back to the Quick Series look: the cityscape, the avatar beside the cards, the
  original call to action and url footage.** The background is the cityscape David's Quick Series uses
  (`D:\Videos\Global Assets\OfficeZoom_0002.jpg`, the picture the HeyGen looks were recorded on), held still behind
  the transparent avatar so the avatar can move and scale; it is also what the picture-in-picture oval shows
  (replacing R224's teal) and R225's teal wall with the neon sign is set aside. When the roadmap card comes in, the
  card stays as it is, in the right two thirds, and the avatar slides left and scales down to fit the left third or so
  (not half and half); at the hand-over it zooms down from there into the oval (R231). The outro mirrors it: the
  oval grows back on the cityscape, the avatar beside the recap card. The call to action is the original subscribe
  animation from David's Quick Series, placed as at 00:07:25:22 of the 03-QuickArch03 sequence in
  `D:\Videos\QuickSeries\AmazonQuick.prproj` (supersedes R209 and R211's Remotion card); the url write-on is exactly
  the url footage used at 00:07:34:03 of the same sequence, in its own copper colours across the lower part of the
  frame with no panel (supersedes R212's and R228's colour and placement); as David's logo it is exempt from the 7:1
  rule. *David, 2026-10-16* ("I want to go back to the old way of the cityscape background"; "Yes but not 50-50.
  Something like 1/3 avatar 2/3 overlay or whatever fits."; "The card stays as is. The avatar moves over to
  accommodate."; "I'd just suggest taking exactly the website url footage that is in QuickArch03."; "Yes" to the card
  on the right with the avatar moving left; "The original placed in the same way."; "Yes" to the logo being exempt;
  "Everything else is as you say."). *Enforced by:* `AvatarStage.tsx`, `pipeline/edit/stage.py`, `pipeline/edit/pip.py`
  at round 6. Built in round 6 (`stage_review_r6c`, the steps file's stage `design` "quick"); its README's decisions
  are David's, and those that touch other rules are in Open questions for David. **Amended by R242 and R243**
  (2026-10-17): the subscribe animation is the brand-colour Remotion rebuild (`SubscribeCta.tsx`), not the original
  (noted in the notes pass, 2026-10-29).
- **R233 A round's frames come from two Premiere exports: an H.264 for speed and a PNG sequence for fidelity, both
  deleted when the work is done.** Premiere exports the whole review sequence once as H.264 (ffmpeg pulls any frame,
  and the checks can scan every frame) and once as a full-resolution PNG sequence (pulled whenever a check needs finer
  detail than the H.264 gives, such as small text); both go to a scratch folder and are deleted once the round's
  checks and reviews are finished. They replace most single-frame exports, which stay for an exact moment the PNG
  sequence lacks. *David, 2026-10-16* ("we should consider two exports. One ... to PNG and the other to H.264. That
  way you can have the speed and flexibility of H.264 and pull in a PNG whenever you want to check out smaller text at
  finer fidelity. Also, they can all be deleted once the work is done."). *Enforced by:*
  `pipeline/edit/ppro/exports.py` (both exports through the bridge, exact frames, a whole-sequence scan, `clean`),
  presets in `pipeline/edit/ppro/presets/`, `framecheck --exports`; built and tested on round 6 (2026-10-17: the
  PNG sequence at 10 fps; slower than single frames, 36.5 min against 89 s, but every frame scannable).
  **Amended 2026-10-17 (R240):** the H.264 of the whole sequence, plus full-resolution PNGs only of the frames that
  need fine detail (the single-frame export, seconds each), not a whole PNG sequence (19 min and 6 GB on round 6).
- **R234 The intro starts at "In this video".** The greeting ("Hi, I'm David Baldwin with GiddyUp Data.") is cut.
  The cut is made in the voice clip and the avatar render already made, at the pause before "In", so nothing is
  re-voiced or re-rendered; the next render (Avatar V) uses the shortened audio. Amends R203 (the intro approved as
  drafted). *David, 2026-10-17* ("Remove the opening that says, hi, I'm David Baldwin. With GiddyUp Data. Start with
  'In this video'."). *Enforced by:* `exercises/qs1_section_a/avatar_qs1a.json`, `pipeline.edit.stage`, at round 7.
- **R235 Round 6's answers: the avatar is on screen as the main body ends and grows into the outro; sounds on the
  subscribe animation; the picture-in-picture as built.** At the outro's start the avatar is already there: its
  oval (in this test phase the still picture, R229) is up as the screen recording finishes and grows from the oval to
  its outro size. The subscribe animation gets sound: a whoosh as it enters, a bell as the bell is clicked, the click
  sound (R137) on the thumb. "Thanks for Watching!" keeps its own colours, exempt from 7:1 like the logo and url
  (amends R232). Kept: the zoom-down's and the growth's shape; captions middle left through the call to action
  (R213's exception); the call to action's timing on "subscribe" and "thumbs"; the oval 54 px in from the edges
  (R231); 15 moves and 11 voice-only stretches; captions within about 20 px of the box; the small overlaps the
  reviewer listed; the hand-made keep-clear list. The left third's size is being chosen from stills at 70, 75 and 80%
  (part of the avatar's arm may be cut off by the frame's edge, as long as the card is clear). *David, 2026-10-17*
  ("we really should see a PNG ... Expanding from an oval to the size it needs to be at the beginning of the
  outro."; "I'd like sounds on the subscribe animation perhaps a swooshing sound as the whole animation enters.
  Perhaps ... a bell sound as the clicking is done. On the bell, and perhaps just our click sound when clicking on
  the thumb."; "It's fine" to the T's contrast, the moves and the caption clearance; ticks on the captions, the timing
  and the inset). *Enforced by:* `pipeline.edit.stage`, `AvatarStage.tsx`, `tools/overlay_sounds.py` (a bell), at
  round 7.
  **Confirmed 2026-10-17 on round 7:** the oval's 0.87 s lead before it grows (outro 00:00:08:22 to 00:00:09:18,
  over the line chart's left end while the last caption is up) is fine (David: "00:00:08:22 to 00:00:09:18 is fine.").
- **R236 A render's handles hold R100's silence, not the timeline's speech.** Each Avatar IV render keeps 1.5 s of
  silence at both ends (the avatar idles, mouth closed), so a stay lengthened into a handle can be faded out rather
  than show a closed mouth over speech. The cost is the same either way: HeyGen bills by the second of video, and the
  handles come to about 32 s a video (21 of them), about 16 credits on Avatar IV. *David, 2026-10-17* ("I think that
  the answer is R100's silence ... I could always fade out the video"; "I'm ok with 1.5 s at either end but I still
  want to know the cost", answered: the same for both). *Enforced by:* `pipeline/edit/pip_render.py`
  (`--handle-audio=silence` as the default).
- **R237 The avatar's engines and budget: Avatar V for the intro, Avatar IV for the outro and the main body, never
  Avatar III in what viewers see; the main body at the P55 presence budget.** Avatar III only for test renders. The
  picture-in-picture box shows at the moments that matter (part starts, new ideas, tips, recaps; about 55% of the
  main body) and goes voice only through the hands-on stretches (`research/pip/presence_budget/`, about 378 credits a
  video, two a month on the Pro plan). The intro's render carries the box's first stay (to its first move), so the
  pose never jumps. Renders about 5 minutes long. *David, 2026-10-17* ("yes" to V for the intro and IV for the outro;
  ticked "Avatar III never in anything viewers see"; "P55"; "ok" to the intro's render through the first stay; "I
  don't care" on render length). *Enforced by:* `pipeline/edit/pip.py` (`exercises/qs1_section_a/pip_presence.json`),
  `pipeline/edit/pip_render.py`. **Amended by R298** (2026-10-28): Avatar IV throughout, the intro included. **Amended by R347** (2026-10-31): Avatar III in the ovals.
- **R238 The first paid render is one sample of the main body, through the HeyGen web app, on an Avatar IV Photo
  Look.** The stretch from 00:08:10 to 00:08:35 of the main body, rendered through the web app on plan credits (not
  the API) to work out that process, on a Photo Look (16 credits a minute against 31) to judge whether it holds at
  oval size. Everything else in the main body stays the still picture until David approves the sample; the intro and
  outro are rendered whole (V and IV) only once everything else is as good as can be known. *David, 2026-10-17*
  ("start with just that one sample, work out the kinks before we do any of the intro outro recording"; "let's go
  ahead and test that on the photo look"). *Enforced by:* the session plan; the HeyGen Edge window (R226).
- **R239 The picture-in-picture and the Quick Series stage hold for every video; this video first, then the
  blueprint (its 2026-10-20 date stands).** R231's picture-in-picture through the main body and R232's stage
  (cityscape, left third, original call to action) apply to every video, not Section A alone. The blueprint stays on
  hold (R210) until this video is finished, and its date for the CSC13 talk still stands. *David, 2026-10-17* ("Every
  video"; "Yes. My goal is to finish this video and then work on the other things that need doing including the
  blueprint."). *Enforced by:* the session plan.
- **R240 Frames for checks: one H.264 of the whole sequence, and full-resolution PNGs only where needed.** Amends
  R233: the PNG sequence is dropped (on round 6 it took 19 minutes and 6 GB); any frame that needs fine detail (small
  text, alignment) comes from Premiere's single-frame export (seconds each); the H.264 serves the whole-sequence scans.
  *David, 2026-10-17* ("do you think it would make sense to output to the former and only to the later for those
  frames where it is needed?", answered yes). *Enforced by:* `pipeline/edit/ppro/exports.py`, `framecheck.py`.
- **R241 The main body's avatar is David's normal "David Baldwin" look on Avatar IV; the Photo Look is dropped.**
  Sample test A (00:08:10 to 00:08:35, 13 plan credits) moved his head about half as much as the Photo Look (39
  against 68 px a second over the oval's 22 s) and never brought a hand into the oval (the Photo Look: 28% of the
  time); the Photo Look's motion can only be calmed by HeyGen's "Custom motion", which doubles its price to about the
  normal look's. The main body renders on this look at R237's P55 budget (about 291 credits a video). *David,
  2026-10-17* ("Let's just run the normal avatar look. Do not rerun the photo look."; "Yes", to "is this look good
  enough to approve for the main body?"). *Enforced by:* `pipeline/edit/pip_render.py` (the look 79e700d1...),
  `research/heygen_plan/SAMPLE_PHOTOLOOK_r1.md` (both tests).
- **R242 Round 7 approved; the main body's renders go ahead; the series card and the subscribe animation rebuilt in
  Remotion.** The intro and outro design of `stage_review_r7` is approved. The main body's Avatar IV renders (R237,
  R241, P55) go ahead through the HeyGen web app once Claude has rebuilt the render plan (the shorter intro, P55) and
  sent David its segments and total (about 291 plan credits expected); then the intro (V) and outro (IV), whole, once
  everything else is settled. The "Amazon Quick Series" card (lower right, as at 2 s into QuickArch03) is rebuilt in
  Remotion in the same look, its second line "Quick Sight Journey 1: Build your first dashboard". The subscribe
  animation is rebuilt in Remotion in 3 or 4 variations for David to pick (replacing the Motion Array original of
  R232); the url write-on stays David's own `url.mov`. The outside frame review (Gemini 4 Argon, about $5.40) runs
  once on the finished video, after asking. *David, 2026-10-17* (ticks on each; "Your e.g. is fine."; "3 or 4
  Remotion variations please"). *Enforced by:* `pipeline/edit/pip_render.py`, the HeyGen web-app script
  (`research/heygen_plan/photo_look/heygen_ui.py`), Remotion compositions to build.
- **R243 The series card reads "Amazon Quick Series" / "QS Journey 1: First dashboard"; the subscribe animation is
  the brand-colour Remotion variation.** The shorter second line lets the card grow (labels at the rulebook's size)
  and move as the room allows. Of the four subscribe variations, the brand-colour one (`remotion_ctas_r1/
  preview_subscribe_brand.mp4`). *David, 2026-10-17* ("Let's go with QS Journey 1: First dashboard and then adjust the
  size and positioning based on the extra space that gives us."; "Of the 4 variations, I like
  preview_subscribe_brand.mp4"). *Enforced by:* the Remotion pieces (`runs/qs1a_20261014_full_take01/remotion_ctas_r1/`),
  wired into the stage at the final assembly.
  **Confirmed 2026-10-17:** the re-sized card (829 x 230 px, the title 64 px, the second line 56 px on one line, lower
  right under the beard) is fine (David: "it's fine"). Re-run its beard clearance on the Avatar V intro
  (`python tools/remotion_ctas.py check`, the "face" entry).
- **R244 final_r4's calls: all fine as built; the intro (Avatar V) and outro (Avatar IV) renders go ahead; the outside
  frame review runs without asking.** The oval 15 px from a caption (00:01:49:27 to 00:01:54:09; 16 px at
  00:10:19:22), over part of Quick Sight's blue notice (00:03:00:21) and about 3 px from the "+ Add" button
  (00:10:59:17 to 00:11:17:14, from 00:12:02:01): fine. `url.mov` stays exactly as QuickArch03 places it (00:17:17:10):
  the tail of its "g" below title-safe, no sound cue, its last 4 frames fading into the hard cut to the logo, so it
  is exempt from K3 and S9 there (VIDEO_RULES' exceptions table). The first stay's 10 s still (00:00:45:03 to
  00:00:54:29) closes with the Avatar V intro render. The intro on Avatar V and the outro on Avatar IV (about 47 and
  30 plan credits, R237) go ahead. Gemini 4 Argon's frame review of this video (about $5.40, R191, R193) runs on the
  finished video without asking first (amends R200's ask for this video). *David, 2026-10-17* ("Fine for each.";
  "This is fine as is."; "Ok"; "fine" to the renders; "Don't ask, just review."). *Enforced by:*
  `pipeline/edit/ppro/final_quick.py`; `tools/video_review.py`.
- **R245 The one-shot build of the next video (B-Data Sources > Connect to Athena): no checkpoints, no HeyGen.**
  Claude builds the whole video to a finished Premiere project without stopping for David, who reviews only the
  result (his one manual step: signing in to Quick Sight off camera, R110). No length target: "the length will be
  what the length will be". Claude picks the overlays (a judge model plus the rulebook), reviewed by David at the end
  (in place of R163's picks in a review project). The narration is voiced in ElevenLabs as usual; **no HeyGen renders**:
  the avatar is a still picture for the whole video (the intro's stage, the picture-in-picture oval, the outro), as
  R229's still-first tests were. Before the take Claude deletes the orphaned "Athena-Feb2021Flights" data sources and
  datasets left in the account by the manual walk (a one-off extension of R119, which otherwise never deletes data
  sources). The final take's objects stay, since the S3 and Redshift exercises reopen "B-Data Sources"; only retakes'
  objects are deleted. The procedure the one-shot follows, and fixes where it is wrong, is a new
  `CREATE_A_VIDEO.md` beside `CLAUDE.md`. *David, 2026-10-17* (on `docs/ONE_SHOT_athena_review.md`: "Correct"; "The
  length will be what the length will be."; "Yes"; "Delete them"; "Yes"; "That's fine."; "Do not generate the
  Heygen. DO generate the 11 labs. Just put in a screenshot of the avitar for all the video."). *Enforced by:*
  `CREATE_A_VIDEO.md` (to write); the one-shot session's plan. *Open:* the spending caps for the overlay build and the
  outside frame review (R200) on this video.
- **R246 Before the one-shot: the pipeline's gaps are fixed first, as their own step; its spending caps.** The gaps
  `CREATE_A_VIDEO.md` found (Section A hard-coded in the overlay tools, the call-to-action renderer, the render plan
  and the HeyGen scripts; no still-avatar path through the stage and the final; the logo outro taken from an earlier
  final; the steps schema rejecting fields Section A uses; no off-camera rehearsal) are fixed before the one-shot
  runs, with Fable reviewing the code (R108), so the one-shot tests the pipeline instead of mostly fixing it. The
  one-shot then runs once David has approved `final_r5`. Its caps: the overlay build up to $10 (Abacus first while its
  credits last, R217), and the outside frame review once, about $4.50, without asking (R200). Settles R245's open
  item. *David, 2026-10-17* ("Ok for all three", to: fix the gaps first with Fable reviewing; when to start; the caps
  of $10 and about $4.50). *Enforced by:* `CREATE_A_VIDEO.md`; the one-shot session's plan.
- **R247 final_r5 is approved: Section A is finished; a 90-second highlight reel of the process comes next.**
  `runs/qs1a_20261014_full_take01/final_r5` is the finished video, its README's calls taken as built: Avatar V's
  silent breath before "In" (00:00:00:05) and the beard at the series card's corner for two frames (00:00:02:27)
  stay; Argon's 15 rule-breaking items inside the approved main body stay (R195); OpenRouter is not topped up, so
  00:08:24 to 00:08:48 stays unreviewed by Argon and the one-shot's overlay ideas use Claude and Abacus only (R246's
  cap unchanged). Before the one-shot: a 90-second video from this one showing the highlights of how it was built,
  not Quick Sight ("whatever shows the most of our work"). *David, 2026-10-17* ("I've reviewed the video and am
  satisfied."; "Before we do the one-shot in QS, can you create a 90 second video from the video just completed? The
  goal is to show the highlights. The highlights are not about QS but about our video building process.").
  *Enforced by:* the session plan.
- **R248 The highlight reel: for the CSC13 talk; its story is that AI made the video, from capture to final edit;
  the video's own sound only; the real numbers at the end.** About 90 s, 16:9, played in David's talk on
  2026-10-20. It shows the chain of AI work, stage by stage (the capture, the narration, the edit, the graphics, the
  avatar, the checks, the assembly in Premiere), with behind-the-scenes material where it shows that work; the
  making of the video is the means, not the subject. Sound: the finished video's own audio, and no other music (the
  logo outro's Rossini only if the logo outro is one of the moments shown). The end card gives the real numbers from
  the logs, costs included. *David, 2026-10-17* ("Tuesday's CSC13 talk"; "The video's own audio but with no
  additional music. If the music at the end of the video is one of the things we showcase, that is fine. But no other
  music."; "the focus is not on the creation of the video itself, but AI created the video - all the way from
  capture to final edit."; "Yes, with the real numbers"). *Enforced by:* the reel's plan.
  **Amended 2026-10-17:** the process is detailed, and the rules most of all: each of David's decisions becomes a
  numbered rule (`RULES.md`), the rulebook every check and AI reviewer reads (`VIDEO_RULES.md`, each rule with how
  it's checked), and the procedure (`CREATE_A_VIDEO.md`), which is what makes further automation such as the
  one-shot possible. *David* ("detailing our process will be important. All the stuff about creating the rules is
  especially important because that is what will allow further automation - like our oneshots.").
  **Amended again 2026-10-17:** the reel names the technologies, above all the calls to other AIs and AI tools (the
  talk's focus), and the conventional tools too (OBS, Premiere, Remotion and the rest), each with what it did. *David*
  ("we'll need to mention the technologies used - especially calls to other AIs and AI tools since that is the focus
  of the talk. Yes, of course, we'll want to mention OBS, Premiere, Remotion, etc.").
  And the subagents: Fable's grading above all, and any smaller models given the routine work, each with what it
  did and how often, counted from the session logs. *David* ("also the subagents that were called - especially the
  grading work by Fable but also if you called other lesser models for grunt work.").
  **The sound, changed:** a new narration in David's ElevenLabs clone says how each thing was done, in place of the
  video's own audio carrying the reel (still no music beyond the logo outro's, if shown). No HeyGen render: a still
  picture of the avatar stands in for now (`Global Assets/avatar/david_baldwin_still_1080p.png`). *David* ("I think
  we actually may need another call to 11labs to narrate how things were done. Instead of a call to Heygen, let's
  just use a png as a place holder to begin with.").
  **Two uses:** played in the talk, where David may let the narration run or narrate it himself over the picture,
  and sent on its own to prospective clients about the workflow. So the picture carries the story without the
  narration (on-screen labels and numbers readable at a distance, beats long enough to talk over), the words suit a
  client (business terms first, the tools named but explained), and the reel ends with how to reach GiddyUp Data.
  David reads the script before it is voiced. *David* ("I will play this during the talk on Tuesday. I may or may
  not let the audio run the whole time. I might play the role of narrator. However, I also want the video to work
  as a standalone so that I can send to potential clients regarding our workflow."; "I'll read it.").
  **Before David reads the script,** Gemini 4 Argon reviews it through DeepThink against the rules and processes
  (`VIDEO_RULES.md`, R248 with its amendments, the narration style), each finding checked and what holds fixed.
  *David* ("Before I read it, make sure it is reviewed with our rules and processes. Let's use deepthink with
  Argon.").
  **The costs:** subscriptions shown as flat monthly amounts (Claude $200, HeyGen Pro $49, Abacus $20), with only
  the measurable shares allocated; ElevenLabs is paid per use; OpenRouter counts only this project's logged calls.
  The reel makes clear that later videos cost less: cost per finished minute for Section A against the reel's own,
  lower because the rules are written and far fewer calls go to other AIs. *David* ("We should make it clear that
  future videos cost less. For example, if we break down the cost per minute, the price of this 90s demo video
  should be less since all the rules are in place and thus there are fewer calls to various AIs.").
  **The reel's avatar is rendered in HeyGen, in three steps:** (1) David reads the script; (2) he approves the
  layout and plays the reel with its audio, the avatar still a picture; (3) then the HeyGen render replaces the
  picture, with nothing else changing. The reel's costs include that render. *David* ("I do plan on making a HeyGen
  render. I just want to do it in three parts: 1. Read the script 2. Approve the video layout and play including
  audio 3. Render Heygen").
  **David's notes on the script (draft 2):** the voice says no numbers (a total, such as the total cost, at most);
  numbers appear on screen only, and few of them: the reel walks through the whole process, and David gives the
  details in person. Its message: AI grades AI and shows David only the best, so no human time is wasted otherwise.
  *David* ("Voice should not say the numbers. Numbers can appear as on screen. It might be permissible for the voice
  to say some totals such as total cost."; "AI grades AI and only shows me the best. Human time not wasted
  otherwise."; "Lots of numbers make people sleep. Better to just go over the whole process. I can cover details in
  person.").
  **Draft 3 approved, with its five calls:** about 2:38 as it stands; the video's own voice comes up twice in the
  talk version too; the cost line says "about forty-six dollars, plus my Claude subscription"; "140 decisions in
  these four days"; ElevenLabs about $1.25 until David gives the billed figure. Next: voice it, cut the layout, and
  David plays it with its audio (step 2). Claude may restart Premiere. *David, 2026-10-18* ("The 5 items under Your
  calls are fine. You're welcome to restart Premiere. Please proceed.").
  **The reel's narrator is not David:** hearing his voice narrate the lesson and then narrate the reel confuses, so
  the reel's narration is another voice, in the third person, rewritten with care (more changes than the pronouns).
  A first test uses one of Microsoft's female neural voices, as the pipeline's Microsoft Andrew voice does. Claude
  writes the script itself, with no outside review: Fable reviews it internally, and David reads it before the reel
  is reworked. *David, 2026-10-18* ("It is confusing to hear my voice as the narrator in the original video, and then
  to hear my voice as the narrator in this explanatory reel. Therefore, I'd like to use another voice instead of
  mine"; "change the narration as well to third person"; "Let's run a test locally with ... one of the female
  Microsoft voices"; "do not send out for a review of the text. Instead, write that text yourself and then just send
  it for an internal review to Fable. Also, let me read the text. Before you rework the video.").
  **David's rewrite of draft 4:** "tutorial" for the lesson throughout; his own wording for the opening, the
  capture, the avatar, the checks (merged with the helper agents), the software, his final say over the edit, the
  one-shot ("even less human interaction") and the cost (predicted under $1 a produced minute, testing, voice and
  avatar included, Claude's $200 a month not), woven in by Claude and reviewed with Gemini 4 Argon through DeepThink;
  the final narrative goes to David before the video is reworked. In the video: David's avatar fades in for "A chart
  is only as good as the data under it.", and a placeholder marks where the narrator's own avatar (which David will
  supply) will show. *David, 2026-10-18.*
  **Draft 6 approved:** the cost line is wording B (about two dollars a finished minute, voice, avatar and the calls
  to other AIs included, the monthly Claude subscription not); "17 minutes" is spoken; Claude's wording changes stand
  ("Claude's code", "building and review", "a second Claude model"). Next: voice it in Microsoft's Emma and cut the
  next iteration for David to play, the narrator's avatar still a placeholder. *David, 2026-10-18* ("1. B 2. Just say
  17 minutes. 3. Your wording changes are fine.").
  **Round 2 notes (for this reel only, never for the tutorials):** the whole frame fades out and in at every beat
  change; the open-to-main and main-to-ending transitions take a second or two more, with a whoosh from
  `Global Assets/motion-library/sounds/` and the graphics flying in; every beat between them sits on
  `runs/qs1a_20261014_full_take01/stage_public/stage_teal_1920x1080.png`, not the cityscape; listed items (steps,
  tools, the checks header) appear as the narrator says them, with livelier entries for the tools; no captions
  inside the footage insets; the narrator (Emma now, a HeyGen stock avatar later) at her normal rate, never slowed;
  the presenter beat's corner change led by the tutorial's pointer arrow, flying and spinning to the new corner;
  the checks beat in the 1:58 layout (the narrator's placeholder large on the left, few words on the right): "87
  issues were flagged. Only 15 required David's help.", then the duties and their AIs; no model version numbers on
  screen (they age the video); the agents header matches the narration ("Claude and its helper agents");
  "no smaller models" goes; Graphics lists the image models whose graphics were kept, and the Hugging Face tools
  are named only where the logs show they ran on this tutorial. *David, 2026-10-18.*
  **Round 3 notes (this reel only):** a new first beat before the tutorial's open, the narrator's avatar (placeholder
  until the HeyGen narrator) saying the presentation reviews an end-to-end process for making videos with AI
  automation at every step and minimal human intervention until final approval, then a whoosh and the entry into the
  open; the beat after the open says "What you just saw was the beginning of a 17-minute tutorial. The work was
  directed by a human and resulted in a list of rules designed to further automate future tutorials. The workflow
  starts with the capture..."; the final-say line adds "For example," and its header becomes "Example Rule", with
  an underline drawn under Rule, Check and Fixed as each is spoken; the Claude subscription is no longer spoken, only
  shown, in parentheses; the presenter beat's arrow larger, reaching past the inset, tan like the frames' outline,
  with a dark grey border and a shadow; "its spice jars and padlocks, kept" goes; the slide-ins with their whoosh at
  the start and end stay. *David, 2026-10-18.*
  **Round 4 notes (this reel only):** a "process line" across the right two-thirds under the title bar, from the
  whoosh at about 0:21: nine numbered circles (Capture, Narration, Edit, Graphics, Presenter, Checks, The Agents, The
  Tools, Rules), each label hidden until its beat, lit during it, grey after; it fades out after Rules (One shot and
  the cost run off it); the headers' numbers match its circles; both versions show it. "The finished tutorial" on
  the open; the opening beat's placeholder stays left; "directed by a human" stays; the length is fine; the
  presenter loses "always by fading" and says "Never obscures what matters"; "**Markers** show David where to look";
  "This reel's narrator" shows once in the whole reel; dead space in the cards (as under "Recording: OBS") is
  tightened. Stills of each beat's layout with the process line go to David before the round 5 build.
  *David, 2026-10-18.*
  **Round 5 layout notes (this reel only):** the process line goes inside the title bar, which grows at its bottom to
  hold it, the line stretching the bar's full width; no separate box; it first shows at about 00:00:39:15 (Capture),
  not at 0:21; the beats that had no title bar (6 Checks, 7 The Agents, 9 Rules) get one, so the title shows whenever
  the line does; titles may differ slightly from the line's labels; the Presenter clip stays; the Tools card's drawn
  track panel becomes a real screenshot of the final tutorial's Premiere timeline with its markers (taken from a copy
  of its project). A few full-size stills for David this round. *David, 2026-10-18.*
  **Round 5 approved, and the narrator chosen:** the Presenter card reads "David's avatar / Position changes as
  needed"; the rest of round 5 stands (the dissolve into Capture included). The narrator's avatar is HeyGen's stock
  **Meilin** (avatar ID <HEYGEN_LOOK_ID>), lip-synced to Emma's audio, transparent, in the
  placeholder's slot; the render goes ahead. *David, 2026-10-18* ("It seems like we're close. Are we ready to call to
  HeyGen?"; "Meilin - <HEYGEN_LOOK_ID>").
  **The look:** that ID was Meilin's seated look 07, which floats once its chair and table are cut out; David chose her
  standing look **01** instead (rust blouse; look ID <HEYGEN_LOOK_ID>, avatar ID
  <HEYGEN_LOOK_ID>), on Avatar IV. *David, 2026-10-18* ("01").
  **Her voice, not Emma's:** Meilin speaks in the voice HeyGen gives her, from the script's text; the reel's whole
  narration moves to that voice so the narrator sounds the same on and off camera (off-camera lines from the same
  voice by the cheapest faithful route, priced for David first if it costs more than her four segments). *David,
  2026-10-18* ("Not emma's voice!"; "She comes with her own voice. Let's use that.").
  **The voice, settled:** her shipped voice (HeyGen's "Claire Lawson Uplifting") is HeyGen's private copy, out of
  reach off camera, and HeyGen credits go only to her four on-camera segments; so the whole narration is ElevenLabs'
  **Constance Lee** (voice ID <ELEVENLABS_VOICE_ID>), and HeyGen lip-syncs her segments to that audio. *David,
  2026-10-18* ("whatever allows us to save those credits best is what works for me"; "02 Constance Lee works for
  me.").
  **Round 6 notes (this reel only):** David's own framing of Meilin (Scale 182%, Position 0.1927, 0.6778) is the
  plan's; captions on her beats move right of her; the speed and her gestures stay. New lines: the opening begins "My
  name is Meilin and I am an AI avatar." and ends "The following brief demo is the opening of a tutorial from David
  Baldwin of GiddyUp Data."; after the open, "The full 17-minute tutorial is on GiddyUp Data's YouTube channel. It
  was directed by David and resulted in a list of rules...", with the link on screen; the card says "Directed by
  David". A room-tone bed, as David's hand-made one did: built from the pauses in the narration, seamless, at the
  narration's own floor, from the start with fades, out under the tutorial's sound and the logo music; no white noise.
  *David, 2026-10-19* ("I agree with your three recommendations.").
- **R249 Visual work goes to David first as a contact sheet of real stills.** Before a full build or export of a
  layout change, render stills from the real compositions over the real footage (not mockups), at the moments that
  matter, and send one labelled contact sheet (beat name and full-sequence timecode under each still) plus a few
  full-size frames; David answers from his phone, and the build waits for his OK. *David, 2026-10-18* ("Nice way to
  share btw. Please make a note or a rule or whatever for future."). *Enforced by:* the session plan. **Amended by
  R534** (2026-11-09): short video snippets, not stills.
- **R250 The overnight one-shots: Athena, then the next Section B exercises; OpenRouter allowed inside the caps.**
  Amends R247's "Claude and Abacus only" for the overlay ideas: outside models through OpenRouter may be used, inside
  R246's $10 overlay cap per video (plus the frame review's about $4.50). If Athena is finished with night left, Claude
  goes on to Connect to S3 and Union, then Join Using Redshift, by the same rules (R245, R246), each with its own
  `ONE_SHOT.md`. Anything that won't work unattended (the S3 heat map's data labels, which may need a smaller window or
  other text sizes) is parked for David's morning, and the night moves on to what can be done. Hours by stage are
  logged so David can estimate future production. *David, 2026-10-26* ("Yes, within $10"; "All the way to final";
  "please continue to complete the next exercise or even two if there is time. Same rules apply regarding
  openrouter."; "keep working on what you can and I'll create the heat map in the morning"; "That would include
  moving on to other exercises."; "Please let me know how long everything takes you"). *Enforced by:* the session
  plan; each exercise's `ONE_SHOT.md`.
- **R251 The Redshift exercise's class password: a one-time exception to R4.** Claude may type the training
  password the course manual already prints (Join Using Redshift, the New Amazon Redshift data source form) during the
  Redshift exercise's mapping, rehearsals and take; the edit blurs the password field and the server address's
  account number for the whole time they show. R4 stands for every other secret and form. *David, 2026-10-26*
  ("Allow it for this class password", asked whether Claude may type the Redshift password the manual prints).
  *Enforced by:* the Redshift exercise's steps (a privacy pattern or fixed blur box on the field) and its
  `ONE_SHOT.md`.
- **R252 The reworked Athena and S3 keep the still avatar until they are locked.** The intro, the picture-in-picture
  oval and the outro stay the still picture R245's one-shots used until the script, the voice and the edit are
  locked; HeyGen renders come after that, and only with David's OK. *David, 2026-10-27* (asked whether the reworks go
  back to HeyGen for the intro and outro: "Let's just stick with stills until we're locked in."). *Enforced by:*
  `pipeline.edit.ppro.final_quick --still`; the session plan.
- **R257 The S3 video explains the manifest when it is uploaded.** A short aside at the upload says what the JSON
  tells Quick Sight (the bucket and folder, the format, that the files have headers, and that every file in the folder
  is unioned), with the file shown as an overlay of its JSON, each part lit as it is named. No "we'll cover it later".
  The manual already explains it (Connect to S3 and Union: the upload step, and "Manifest File Capabilities and
  Limitations" in its commentary), so only the video changes. *David, 2026-10-27* (the manifest "never explained";
  "Ok to each of these." to Claude's recommendation). *Enforced by:* the S3 exercise's steps and overlays.
- **R261 The goal: a pipeline that makes a video end to end with no human intervention; every place a person was
  needed is logged as a gap.** It may not be fully possible; the aim is to see how close it gets. Each build keeps an
  intervention log: every point where David was needed, or where Claude made a call no script makes, with the step,
  what happened and what automating it would take. The notes are kept in order so the next session can carry the goal
  on. *David, 2026-10-27* ("please understand that the goal is to make unattended videos. A pipeline that runs into
  end successfully with no human intervention. That goal may not be possible but let's see how close we can get.
  That said, please make sure that all the notes are in good order so that we can continue that goal").
  *Enforced by:* `docs/INTERVENTIONS.md` (one section a build); `CREATE_A_VIDEO.md`. **Restated 2026-10-28:** a
  purely automated pipeline. The AI reads David's manual, writes the script, records the screen, makes the artifacts
  (the ElevenLabs voice, the HeyGen avatar, the Remotion overlays) and puts it all together; every choice keeps that
  in view (David, 2026-10-28).
- **R262 The outside frame review calls Gemini 4 Argon on Google's own API, not OpenRouter; both rebuilt finals get
  it.** Same model, rubric and 2.5 frames a second (R191, R193), through the Google key DeepThink uses (a prepaid
  account since 2026-10-27), which avoids OpenRouter's surcharge on credit. R200's reminder still stands for each
  later video; this round's ask is answered (Athena's and S3's rebuilt finals, about $5.40 each). *David,
  2026-10-27* ("OpenRouter adds a surcharge. Can we use DeepThink? Are there enough credits on the Google api"; then
  "I switched the Google account to pre-pay", a test call reached Argon, and "Proceed"). *Enforced by:*
  `tools/video_review.py argon`.
- **R263 Every overlay is its own clip in the Premiere project, so a person can take one off.** Never burned into
  another layer or merged with a neighbour, so disabling or deleting one clip removes that overlay and nothing else
  (overlays that never overlap may share a track). Every video. *David, 2026-10-27* (on S3's three overlays back to back: "Keep all 3 but make sure that these are
  overlays in Premiere so that it is easy to simply take one off. The human can do it if desired."; Claude proposed
  it for every video and he didn't object). *Enforced by:* `tools/overlay_review.py xml`, `pipeline.edit.premiere`;
  checked in the built project before David's review.
- **R264 Athena's and S3's overlay calls, round 1.** The Copper Tide series card's title is Berlin Sans FB **Bold**
  (`cta.json` `series.designs.copperTide.titleWeight` 700), what David picked by eye; amends R243's Demi. Athena's
  count-up stops at 463 ("cancellations at DFW, Feb 16"). S3 keeps the wipe, the "56 rows" count-up and the map back
  to back (about 3:42 to 3:59), each removable (R263). The four overlays dropped for density stay out (Athena's
  "Our dataset" checklist and storm chip, AT11 and AT14; S3's "2/1/2021 = 02/01/2021" chip and union diagram, SU05
  and SU06). S3's storm chip ("Feb 2021: Texas winter storm | DFW: the deepest blue") is dropped. The figure's Kling
  clip starts about 2.5 s in, so its puff of breath lands on "two below zero". Section A's spice jars pop up again in
  S3 at "loads it into SPICE". The cloud's shiver (question 10) went unanswered and stays as built. *David,
  2026-10-27* ("Bold is fine."; "keep 463"; "Keep all 3"; "leave all 4 out."; "Drop it."; "Yes"; "Yes").
  *Enforced by:* each exercise's `overlays_review.json` and avatar file.
- **R265 S3's clipped "file" is re-voiced; no professional v4 clone yet; the audition dictionaries go.** The line
  "...A smaller box asks for a name and a manifest file." loses the end of "file" and is re-voiced with a small
  wording change (about 35 credits). The professional clone isn't trained on v4 for now (Voice D, the instant clone,
  stays, R260). The six `aidv-audition-v4-*` pronunciation dictionaries are deleted from the ElevenLabs account
  (nothing uses them). *David, 2026-10-27* ("The file was clipped. Please revoice."; "Not now."; "Yes").
  *Enforced by:* the S3 steps file; the session plan.
- **R266 Section A's master is `final_r6`; its live upload stays as is; Premiere stays the editor.** `final_r6`
  (final_r5 plus the folder-pane blur) is Section A's master from now on; `final_r5` is kept. The YouTube Studio blur
  on the live video and the duplicate upload (<UNLISTED_VIDEO_URL>) aren't pursued. The editor stays Premiere
  (`research/nle_alternatives_20261027.md`). Before the Redshift video, remind David to check that the
  `quicksight-class` workgroup is back to AVAILABLE. *David, 2026-10-27* ("Yes"; "Let's not worry about this."; "We'll
  stay with Premiere for now."; "Remind me when we get to that video."). *Enforced by:* `SESSION_HANDOFF.md`.
  **Replaced in part by R327** (2026-10-30): the editor is no longer Premiere by default.
- **R267 Athena and S3 get a second round, with round 1's findings fixed as pipeline rules and checks, not hand
  edits.** Round 1's merged review (21 findings in S3, 18 in Athena:
  `<DOCUMENTS_DIR>\Learning-David-Pc\REVIEW_aidv_qs1b_finals_r1.md`, and the
  "Review r1" markers on both finals) is fixed where each finding comes from, so later videos get the fix too (R261):
  chapter cards between the parts, never over a line about the screen (VIDEO_RULES G13, G20; each card gets a line
  of its own, R272); a caption check that fails a
  caption covering a row, field or label its line names (C2); a camera check that what a line names is in frame (W3,
  K5); marks drawn in their own line's lead-in, never the line before (P6); correction layers for the four recording
  flaws (S3's "Column not found" flash, the blinking three dots, "Union" and ".thena" in the typed tab names; X1,
  P9). Then both are rebuilt unattended, checked and reviewed as R200 says, and go to David as round 2. *David,
  2026-10-27* ("I agree with your recommendations on the 4 decisoins.", on the review file's four recommendations).
  *Enforced by:* round 2's pipeline changes and checks, fixes A to J (`docs/ROUND2_qs1b.md`'s status table), each
  reviewed by Fable (R108).
- **R268 Names the class environment gives its own resources aren't private.** Athena's database list ("instructor",
  "student01_db" to "student06_db", 00:02:20:16 to 00:02:29:05 on round 1's final) stays unblurred, as do names like
  them in later videos. R127's account name and anything personal are still blurred. *David, 2026-10-27* (as R267).
  *Enforced by:* the privacy report's patterns, which don't match them; reviewers don't raise them.
- **R269 Resource IDs in the address bar stay readable; the camera keeps the browser's own bar out of frame where it
  can.** R127 stands (only the account name is blurred, not the URL); the data source's and analysis's IDs in a Quick
  Sight URL open nothing without a sign-in. Zoomed shots frame below the browser's tab strip and address bar unless a
  line is about them, which also hides Edge's profile icon and its red dot; at full frame (K2) the bar shows. *David,
  2026-10-27* (as R267). *Enforced by:* `pipeline/edit/camera.py` (`safe_centre`, `shot`, `fits`); VIDEO_RULES K2,
  K3's house row.
- **R270 S3's and Athena's main bodies end without the "Built in this video" checklist; the outro's recap is the one
  recap.** The checklist (S3's SU13, Athena's AT17) and the outro's "Let's recap." said the same thing back to back;
  the outro's recap is the series' standard ending. *David, 2026-10-27* (S3: as R267; Athena: "I agree with each
  recommendation.", on Claude's "I recommend dropping it too"). *Enforced by:* `dropped=` on SU13 in
  `exercises/qs1_section_b_s3/make_overlays.py` and on AT17 in `exercises/qs1_section_b_athena/make_overlays.py`.
- **R271 Round 2's finals of Athena and S3 get Argon too.** The same review as R262's (Gemini 4 Argon on Google's
  API, 2.5 frames a second); round 1 cost $3.64 (S3) and $5.14 (Athena). R200's ask still stands for each later
  round and video. *David, 2026-10-27* ("I agree with each recommendation."). *Enforced by:* `tools/video_review.py
  argon`; the session plan.
- **R272 A chapter card plays over a short line of its own that names nothing on screen.** Each card between the
  parts gets a line-only step written for it ("Next, we prepare the data."), voiced alone, so the card is filled with
  narration (VIDEO_RULES S4) and covers nothing a line is about (G13). The card keeps its length (3.0 to 3.4 s plus
  a 0.6 s exit); the line is about that long. Amends R267's "in a pause between the parts". *David, 2026-10-27* ("I
  agree with each recommendation.", on Claude's recommendation over shortening the cards to 2 s). *Enforced by:* each
  exercise's `make_steps.py` (`card_line`, `card_s`; `card_until` on the first part's step) and `make_overlays.py`
  (the card on its line); `pipeline.edit.plan` (`card_beat`, the line-only hold); `pipeline.edit.checks.check_cards`,
  which `tools/overlay_review.py cards` stops on (`tests/test_cards_r272.py`); VIDEO_RULES G20.
- **R273 Every rule is filed by scope, and a call on one video becomes a general rule first.**
  - **Four tags:** every entry here carries one of four tags, and an entry that mixes kinds is split.
    - `[global]`: holds for every video; it goes in VIDEO_RULES Part 1, with its check.
    - `[house]`: how this house meets a rule today; VIDEO_RULES Part 2 and the house settings.
    - `[video: <exercise>]`: one video's pick; it lives in that exercise's data files.
    - `[approval]`: a one-time permission, spend or to-do; it expires when done.
  - **Generalise first:** when David makes a call on one video, Claude first writes the general rule it is an
    instance of, with a check. Only the value goes in the video's data, and pure taste stays data only.
  - **The settings:** house defaults are kept once, with each video's overrides on top, each override naming its R
    number. This is built after round 2 of Athena and S3, with a test that the merged settings equal today's.
  - **R1 to R266 are tagged afterwards,** as a table for David's OK before this file changes.

  *David, 2026-10-27* ("yes to all three", on `docs/PROPOSAL_rule_layers.md`'s three questions). *Enforced by:* not
  built yet: the next session. [global]
- **R274 S3's heat-map drag plays at full frame, its end at the recording's bottom edge accepted.**
  - The drag in p3.37 ends 20 px from the recording's bottom. No zoom frames it inside title-safe, and a retake is
    what R173 avoids. Round 1's S3 finding 17 asked for that framing.
  - The same shot shows the stretched heat map. At full frame its bottom row of labels sits below title-safe, which
    this accepts too (round 1's S3 finding 19). The line names no cell, so K7's size floor doesn't apply.
  - **General form:** a camera move that can't keep an action's end inside title-safe at any zoom shows it at full
    frame, rather than retaking. Captions still keep off what the line is about.

  *David, 2026-10-27* ("full frame"; on the stretched heat map: "doesn't the answer to the previous question settle
  this?", which it does, since it is the same line and the same shot). *Enforced by:* `pipeline.edit.plan` (the
  camera's needs: a drag whose drop no zoom keeps inside title-safe plays at full frame); VIDEO_RULES K8.
  [video: qs1_section_b_s3], general form [global]
- **R275 A value whose row or column label the zoom cuts off gets a small tag naming the label beside it.**
  - S3's -2 at 3x (R259) gets "DFW" beside it: at 3x the view is about 360 px of the recording tall, and the
    column's label is out of frame (round 1's S3 finding 20).
  - Every video: the zoom stays where it reads best, and the tag carries the label.

  *David, 2026-10-27* ("I agree", to Claude's proposal). *Enforced by:* VIDEO_RULES K9; a step's `values` (S3's
  p3.38) and the tag SU20 in S3's `make_overlays.py`; `pipeline.edit.checks.check_value_labels`, which the overlay
  round's `cards` stops on. [global]
- **R276 The reviewer test: Kimi K3 and DeepSeek V4 are scored against Argon as cheaper frame reviewers.**
  - First about $0.10: one frame each to Kimi K3, DeepSeek V4 pro and, if cheap, V4 flash, to see which read images.
  - Then up to about $10 in all: each model that reads images gets S3's round 2 frames (`final_r6\review_frames`,
    2.5 frames a second at 768 px) with Argon's rubric (R191, R193).
  - Each is scored against the findings already known for those frames: Argon's verified list, the blind Claude review
    and the recheck of round 1. The measures are found, missed, false alarms, cost and time. A finding no list has is
    checked by a Claude agent on full-size frames.
  - David gets cost and quality, each model against Argon ($3.67 for S3). He decides from that.
  - **General form:** a cheaper reviewer stands in for a dearer one only after it is scored on a video whose
    findings are known. [house]

  *David, 2026-10-28* (approved the test: "We're balancing cost and quality... are they good for our purposes?").
  *Enforced by:* `tools/video_review.py` (the Kimi and DeepSeek routes); the test's folder under
  `research/reviews/`. [approval], general form [house]
- **R277 A Remotion-only final, built without Premiere, to compare with Premiere's.**
  - The whole final renders in Remotion: the same layers `pipeline.edit.ppro.final_quick` puts in Premiere (the
    stage, the nested main body, the oval's stays, the series card, the subscribe animation, the logo outro). The mix
    is made with ffmpeg. The measured checks (mix, oval scan, call to action, privacy) run on its MP4.
  - Proved on S3 first, against Premiere's `final_r7` export frame by frame and in loudness. The differences go to
    David with stills.
  - Premiere may be built as well, to compare; David decides once the Remotion output exists. Until then R266's
    "the editor stays Premiere" and R73 stand, and the Premiere project stays available on request (R102: anything he
    may tweak stays an editable layer). Nothing in `pipeline/edit/ppro/` is deleted.
  - Creative Cloud stays for now: David uses Illustrator, Photoshop and After Effects too.
  - **General form:** prefer free or owned tools to paid apps and subscriptions wherever the result holds up; a
    switch is decided on a side-by-side comparison. [house]

  *David, 2026-10-28* ("see how it looks"; he wants "to move away from paid apps and subscriptions where possible",
  though Creative Cloud stays for now). *Enforced by:* `pipeline/edit/final_remotion.py`; the comparison's report.
  [approval], general form [house]
- **R278 The Redshift video ("Join Using Redshift") is built now, on today's pipeline, while David reviews Athena and
  S3.**
  - `CREATE_A_VIDEO.md` stages 0 to 7 run unattended; stages 8 to 11 use Premiere or the Remotion final (R277),
    whichever is ready.
  - Before the work, Claude checks that the `quicksight-class` workgroup is AVAILABLE (R266) with the read-only
    `aws redshift-serverless get-workgroup`, credentials by name only. R251 lets Claude type the class password the
    manual prints.
  - David keeps the right-hand monitor clear during rehearsals and the take, and stays out of Premiere while the
    pipeline needs it.
  - **General form:** before Claude needs the capture monitor or Premiere while David is working, it tells him first,
    with roughly how long. [house]

  *David, 2026-10-28* (start the Redshift video now; he keeps the monitor clear and stays out of Premiere: "Tell me
  beforehand when either is coming"). *Enforced by:* `exercises/qs1_section_b_redshift/` and its `ONE_SHOT.md`;
  the session plan. [approval], general form [house]
- **R279 Round 3 of Athena and S3 waits for David's notes on round 2b; then one pass. After his approval, HeyGen
  renders the avatars through the web app.**
  - Neither video is rebuilt before his notes come. Then his notes become R numbers (R200), and the notes, the
    review file's "Known, left for round 3" and each final's `check_2b\CHECK_2B.md` leftovers are fixed in one round.
  - Review file: `<DOCUMENTS_DIR>\Learning-David-Pc\REVIEW_aidv_qs1b_finals_r2.md`.
  - Once David approves both videos, the avatars are rendered through HeyGen's web app on his plan's credits (the
    API wallet is empty), on the look "David Baldwin" (R219), with `heygen_ui.py` over CDP 9338 and downloads by
    `curl -4`. R242 still holds: the segments and their total go to him before any credits are spent.
  - **General form:** a round's fixes are gathered (David's notes and the known leftovers) and built together; no
    rebuild runs between his review and his notes. [house]

  *David, 2026-10-28* (round 3 waits for his notes; HeyGen through the web app once he approves). *Enforced by:*
  `SESSION_HANDOFF.md`; the session plan. [approval], general form [house]
- **R280 Before the Redshift take, the account keeps only what a student would have by then; the rest goes.**
  - Kept: the final takes' objects from the exercises before it. That is Section A's Uploaded-MonthlySummary
    (2026-10-14), Athena's and S3's datasets and data sources (2026-10-27), and the analyses and dashboard built on
    them.
  - Deleted, once, with `tools/qs_cleanup.py orphans` (each logged in `runs/qs_cleanup_log.jsonl`): the manual
    walk's copies from 2026-10-13. Those are the Redshift-Join and Postgres datasets, the older Uploaded-MonthlySummary
    and S3-Feb2021Weather datasets, and their data sources. Also deleted: every Redshift-QuickSightClass data source,
    this morning's test connection included.
  - A data source a kept dataset uses, or may use, stays. An upload's file source can't be told apart, so the
    monthlysummary.xlsx file sources stay.
  - Extends R119 (Claude deletes only what its runs made) to these, once, as R245 did for Athena's.
  - **General form:** before a video's take, the account holds what a student would have at that point in the
    course, and nothing a later exercise makes. [house]

  *David, 2026-10-28* ("I'm ok with deleting everything except for the datasets and data sources that would have
  been created by the time we get to the Redshift exercise."). *Enforced by:* `tools/qs_cleanup.py orphans`; the
  Redshift exercise's `ONE_SHOT.md`. [approval], general form [house]
- **R281 A zoom change needs a reason the learner can see; a page load is not one by itself.**
  - The camera leaves its resting zoom only when the learner gains something: small text to read, a place to find,
    a whole dialog to see. It doesn't zoom out and back between clicks.
  - A click that loads another page stays zoomed unless the line is about the new page or its address. Then the full
    frame is held long enough to read.
  - Amends K2's "full frame while a navigation's address or new page matters". Round 2's `opens_page` made every
    page load a zoom-out of 0.6 to 1.3 s, which K2 never asked for. This removes S3's at about 00:05:17 and 00:05:23
    and Athena's at 00:02:50:26 to 00:02:52:13 (final_r7 and final_r5).

  *David, 2026-10-28* ("Weird zoom out and zoom in. I removed it. It was not serving any purpose I could see.";
  "Unless there is a reason the user needs to see something that cannot be seen when zoomed in there is no reason to
  zoom out between clicks."). *Enforced by:* `pipeline/edit/camera.py` (`opens_page`); VIDEO_RULES K1, K2. [global]
- **R282 When a line says something lands or appears in another place on screen, that place is pointed out as it is
  named.**
  - Examples: a field going into a well ("It goes in Columns"), a new step appearing ("Change data type 1"), a note
    or box that opens elsewhere.
  - P1's "a result or value read out as it appears" covers only a value where the viewer is already looking. A
    result that fills the view (a new page, a dialog the camera frames whole) needs no mark. **Amended by R306**
    (2026-10-29): what the line names on a new page or in a new dialog (its heading, its question) is marked.
  - It cures S3's 00:07:29:03 to 00:07:35:16, where David drew the boxes on the final sequence (the cursor must draw
    them too), and Athena's 00:05:09:07.

  *David, 2026-10-28* ("if something is referenced as going some where on the screen it should be shown via some sort
  of call out like an arrow or a rectangle"; "we clicked on a field and it went to a well which seems important to
  point out"; on Athena's new step: "Shouldn't we call it out?"). *Enforced by:* VIDEO_RULES P1; the steps' marks;
  `pipeline.edit.checks` (named). [global]
- **R283 What the viewer must read is readable on a phone held sideways; a mark around small text comes with a zoom
  that makes it readable.**
  - S3's "34" on the legend (00:08:27:06) was boxed but far too small for a phone. David zoomed it past 200% over
    00:08:25:22 to 00:08:32:01 and moved the captions off the legend.
  - The zoom serves the text; captions move off what the zoom shows.

  *David, 2026-10-28* ("Another 'judgment' kind of rule could be 'will it display on a phone well?'"; "a zoom in to
  200+% would be fine"). *Enforced by:* VIDEO_RULES K7, G3 (R161); `pipeline/edit/camera.py` (the size floor,
  added marks included). [global]
- **R284 Athena's and S3's round 3 notes beyond R281 to R283.**
  - Athena repeats the SPICE gag (Section A's spice jars) at 00:03:18:15, on "a menu that reads SPICE", as S3 does.
  - Athena's audio at 00:09:15:19 is checked and fixed.
  - Athena's 00:05:20:25, where "New Data Type" is marked about 4 s after it appears, stays as it is (the topic
    continues and the mark comes as it is needed).
  - These go into round 3 with R279's leftovers.

  *David, 2026-10-28* ("Repeat our spice gag at 00:03:18:15?"; "weird audio"; "I'm ok with that"). *Enforced by:*
  Athena's `make_overlays.py`; round 3. [video: qs1_section_b_athena]
- **R285 The learner test comes first; the rules are its defaults.**
  - The rulebook's first rule: "Would a learner watching on a phone find this clearer and easier to follow? If yes,
    do it; if no, don't." Every other rule serves it.
  - A rule that fails the learner test at a given moment is overridden there, and the reason is logged (in the
    steps' notes, or the review's).
  - Measured checks are kept for the mechanical slips a script catches well: size, overlap, timing, silence. Narrow
    rules of taste are no longer added; they become worked examples instead.
  - The worked examples: one file built from David's notes (each note's moment, what the learner needed, the fix),
    which every planner, builder and reviewer reads first, before the rulebook.
  - Claude drafts the top rule and the examples file (from Section A's and Section B's rounds) for David's OK before
    either changes VIDEO_RULES.

  *David, 2026-10-28* ("If I'm a learner, is there anything that we can do to make this clearer and more intuitive?
  If yes, do it. If not, well, don't."; "Yes, as proposed", to Claude's recommendation). *Enforced by:* not built
  yet: the draft (`D:\Videos\Global Assets\VIDEO_RULES.md` Part 0, `D:\Videos\Global Assets\EXAMPLES.md`). [global]
- **R286 Gemini watches Athena's and S3's round 2b finals whole, with sound, scored against David's notes.** The
  `video_review.py gemini` route on Google's API (prepaid), about $0.10 a video, on S3 `final_r7` and Athena
  `final_r5`. It is scored against R281 to R284 and the known findings, to test whether a model that sees and hears
  the video catches what frame reviews miss (the zooms, the audio). *David, 2026-10-28* ("Yes, about $0.20").
  *Enforced by:* `tools/video_review.py gemini`; the test's report. [approval]
- **R287 Round 2b's six calls, as recommended** (`REVIEW_aidv_qs1b_finals_r2.md`, "Your decisions"):
  1. Where a click line's lead-in is shorter than the mark's drawing, the mark starts with its own line and is
     released just after the name (P6 over R128's release on the name). [global]
  2. Athena's click-order panel (AT13) sits top right and is gone as "lands in Color" ends, before "up to 25".
     [video: qs1_section_b_athena]
  3. The four lines whose lead-in is too short for their mark are re-voiced with a few words before the name, after the
     fact check and the second read: S3 p3.34, Athena p2.28, p2.34 and p3.22. [video: each]
  4. The still-picture silences under the 2 s ceiling stay for now; the planner trims a still tail wherever the next
     footage allows. [global]
  5. Side captions are inset to title-safe's 96 px (the house setting); side captions get a little narrower. [house]
  6. S3's -2 keeps its arrow, the DFW tag and the cold figure up together. [video: qs1_section_b_s3]

  *David, 2026-10-28* ("Yes, all six (Recommended)"). *Enforced by:* round 3 (the planner, the caption grid, both
  exercises' steps and overlays).
- **R288 Redshift's first round is reviewed as the Remotion-only final's MP4.** No Premiere project unless David asks
  for one (R277's comparison is S3's). *David, 2026-10-28* ("Remotion MP4 first (Recommended)"). *Enforced by:*
  `pipeline/edit/final_remotion.py`; the session plan. [approval]
- **R289 Redshift's first round gets a four-arm blind review test,** to see whether an outside model judges the edit
  better when it reads the edit as text. A: Gemini 4 Argon watches the finished MP4 (R286's method, the baseline).
  B: Argon gets the finished MP4 plus the edit written out as text (every zoom, mark, overlay and avatar span, with
  times on the video and the line each one serves; none of our reasons, so it judges rather than agrees). C: Argon
  gets a bare cut (the recording, cursor, clicks and narration; the blurs kept; no zooms, marks, overlays or
  captions) plus the transcript with times, and proposes its own edit: zooms, callouts, the avatar's place and
  timing, asides, humor, items of interest. D: a fresh Claude agent gets B's text plus stills (free). $1 cap for the
  Argon calls. David reviews the MP4 first without seeing any arm's output; his notes are the answer key, and every
  arm is scored against them (C by whether it proposed something where he flagged a miss; its gags go to him to
  rate). Each kind of finding a reviewer gets right and David confirms becomes a rule or an example (R285), so the
  test feeds the rules rather than replacing them. A, B and D share one judge prompt, wider than R286's rubric (which
  never asked about the camera or the presenter: part of why R286 found none of David's zoom notes), so A against B
  measures the text alone. *David, 2026-10-28* ("Yes, as laid out (Recommended)"; "Worth a
  $1 certainly"). *Enforced by:* `tools/bare_video.py`, `tools/plan_timeline.py`, `tools/video_review.py gemini
  --context --prompt --who`; `research/reviews/redshift_four_arm_20261028/`. [review]
- **R290 A password box that shows only the browser's dots is not blurred.** The dots already hide it, and a blur over
  it makes a line like "dots hide it as it goes in" confusing. Amends R251's blur of the class password (the value is
  still never written anywhere). *David, 2026-10-28* (Redshift round 1, 02:31: "there's no need to have a blur
  there"). *Enforced by:* the run's `privacy_manual.json` (a dots-only box is "keep", `"shows": "dots"`);
  `pipeline.privacy.final_check`'s "dots" verdict. [privacy]
- **R291 A click's circle and a mark being drawn never show at the same time.** The mark is drawn and whole before
  the click's circle; when the line is too short for both, the pointer moves earlier (mark the thing, then click and
  drag). *David, 2026-10-28* (Redshift round 1, 10:11, 10:16 and 11:22: "That should be like a global video rule").
  *Enforced by:* `pipeline/edit/plan.py` `r291_time` (a click target's mark, a drag's included, is drawn and held
  before its click, never after it; any other mark waits until the circle has gone); `pipeline.edit.checks`
  `check_mark_timing` (R291: a drawing under a circle, or finished under 0.25 s before one); `tests/test_r291_marks.py`.
  [pointing]
- **R292 A routine action is said in full once, then briefly.** "I'll click in the box" for the first field; after
  that "I'll enter ..." or just the value. *David, 2026-10-28* (Redshift round 1, 02:11 to 02:31: "that gets a little
  tedious to listen to"). *Enforced by:* VIDEO_RULES W13 (R307); the second reader's read of each script. [words]
- **R293 A result is named in words a non-data learner can't mistake.** Right after joining tables, "and there's our
  visualization", not "our pivot table" (which reads as one more table); the visual's type can come after. *David,
  2026-10-28* (Redshift round 1, 11:38). *Enforced by:* VIDEO_RULES W14 (R307); the second reader. [words]
- **R294 The intro's opening stretch keeps the learner engaged:** a stretch over about 10 s with nothing new on
  screen gets small pop-ups on the things the line names (an airplane at "flights", a weather cloud at "weather").
  *David, 2026-10-28* (Redshift round 1, 00:00 to 00:15). *Enforced by:* the avatar steps file's `stage.quick.asides`
  (icon, word, until, side), timed and placed by `pipeline.edit.stage` (`ASIDE_PLACES`; gone before the move to the
  left third) and drawn by `AvatarStage.tsx` `AsidePop`, a layer of their own (`intro_asides`); since R312 item 8,
  `pipeline.edit.stage` `check_intro_still` (a stretch over `STILL_MAX_S`, 10 s, with nothing arriving fails, and the
  stage stops before rendering; `tests/test_stage_still_r294.py`). Athena's and S3's passed intros fail it (17.4 s and
  18.9 s), so a stage rebuild of either needs pop-ups first, or `--allow-still="<why>"` (David's call for an approved
  video; the reason kept in `check_still.json` and the stage plan's notes; Fable's M3). [graphics]
- **R295 The camera holds a close zoom rather than zooming out and back.** No cap on a tight hold while its line is
  still about what's framed (R42's "tight spots only" means only where the subject needs it); a box a line is about,
  or a dialog shown whole, gets its step's zoom, not the rest zoom (amends R125's note); a box too wide for any zoom
  keeps the zoom and pans to the part nearest the view, cutting its edge, instead of going to full frame. *David,
  2026-10-28* (all three as recommended, on the zoom-out-and-back fix for Athena round 3's six cases). *Enforced by:*
  `pipeline/edit/plan.py` (`tight_levels` after every beat, `hold_through`, `HOLD_BACK_S`, `early_mark_beats`);
  `tests/test_camera_r281.py`. [camera]
- **R296 Before David reviews, a fresh Claude reviews the final from stills plus the edit as text** (R289's arm D: free,
  and the most real finds), and **measured checks catch where the screen and the plan disagree**: every reviewer's
  hit in R289 was that kind (the wrong voice clip, a misplaced box), so each new kind becomes a check (the clip-words
  check first). Argon proposing its own edit (arm C, about $0.20) is optional, as an idea source whose suggestions
  go to David to pick from, never the source of the edit. Amends R276's open reviewer choice. *David, 2026-10-28* ("I'm
  ok with these recommendations"; disappointed Argon didn't do better, especially arm C). *Enforced by:* CREATE_A_VIDEO's
  review stage; `research/reviews/redshift_four_arm_20261028/` (prompts, `sheets.py`, `run_arms.py`). [review]
- **R297 Each video's loop: a rough first pass, David's spoken video review, a second pass, then the avatar.** David
  records himself watching the final and talking through it; Claude transcribes it (faster-whisper, offline), files
  his notes with their times on the final (`DAVID_NOTES_rN.md`), turns his general calls into rules, fixes the rest,
  and renders the HeyGen avatar only after he approves a pass. *David, 2026-10-28* ("that workflow is pretty decent
  from my perspective"; "a first rough pass followed by my video review followed by a second pass and then adding the
  avatar"). *Enforced by:* CREATE_A_VIDEO's stages; the session plan. [process]
  - **His review's frames are read, not only his words.** He reviews in VLC, maximized, its time in the lower left,
    and draws with Epic Pen. `tools/review_frames.py` finds the final's span at each place he stops, with his screen
    and his drawings, and his notes are checked against it before the second pass. Redshift round 1: he said
    "rectangle" and drew an arrow; his drawings placed N6 and N12; and the frames showed that N9's "square" was a
    planner fault his words didn't name (`research/reviews/redshift_round1/FRAMES_CHECK_r1.md`). *David, 2026-10-28*
    ("let's make that screenshots"). **Amended by R317** (2026-10-30): screenshots wherever a note leaves doubt.
- **R298 Avatar IV throughout: the intro, the ovals and the outro. No Avatar V.** Amends R279's Avatar V for the
  intro. *David, 2026-10-28* (approving Athena 3b for HeyGen: "let's use Avatar IV through out. No Avatar V.");
  S3's final keeps its Avatar V intro unless he asks. *Enforced by:* `research/heygen_plan/photo_look/heygen_draft.py`
  (the engine for the intro); the render plan. [avatar] **Amended by R347** (2026-10-31): Avatar III in the ovals.
- **R299 The avatar's oval is gone before its mouth moves in silence, and never jumps.** After a stay's last word
  the oval fades out before the avatar's idle mouth moves (it can look about to speak); fading over the last word is
  fine. Across every hand-over between renders (the intro into the oval, the oval into the outro) the face doesn't
  shift in the oval. *David, 2026-10-28* (S3 with the HeyGen avatar, 05:03: "the avatar looks like it is going to
  start to speak. It needs to be faded sooner"; 09:56: "the avatar actually jumps within the oval to the right a few
  pixels"). *Enforced by:* `pipeline.edit.pip` `quiet_tails` (a stay that hides after its last word fades out
  QUIET_HOLD_S after it; a line that only starts in its last ONSET_S doesn't hold it), so the uploads are silent from
  there (`pip_render`); `pipeline.edit.stage` `box_x` and `pip_render.oval_clips(centre_for=)` (the stage and the
  carried oval clip centre the same render alike); `final_quick.handovers` in the oval scan (the picture's shift where
  the box changes source in view, at most 1 px); `pip_render plan --rendered` keeps renders made before;
  `tests/test_avatar_r299.py`. A strip of stills at each stay's end in Claude's frame check. [avatar]
- **R300 An overlay never covers a chart while the chart is being built.** For later videos; Athena's AT13 stays as
  it is (no reshoot). *David, 2026-10-28* ("in the future, yes, it would be best if overlays didn't cover the chart
  when the chart is being created"). *Enforced by:* to be built (each overlay's box against the visual's box while
  it draws). [graphics]
- **R301 The camera never moves while a click's circle shows.** The circle is drawn on the recording, so a pan
  carries it across the screen, which "is a little odd" to see. A move that follows what a click opened waits until
  the circle has gone (0.65 s after the click); a move that brings the click into view ends before the click.
  *David, 2026-10-29* (Athena round 3, 02:50: "the circle moves as the screen pans ... something we should avoid",
  Athena kept as it is; Redshift round 2c, 03:16 and 08:44: "we should fix it here"). *Enforced by:*
  `pipeline/edit/camera.py` `wait_for_rings` (after `plan_shots`, in `pipeline/edit/plan.py`; it also waits for a
  mark drawn just after the circle when the view before shows it, and finishes before one drawn on the view after
  where there's room); `pipeline.edit.checks` `check_camera` (R301: a move under a circle; R301 mark: a mark drawn
  while the camera moves); `tests/test_camera_r301_r302.py`. [camera]
- **R302 Camera moves are decisive.** The camera is either clearly panning or zooming, or it holds still: no small,
  floating moves on their own. A moment of easing into and out of a real move is fine. *David, 2026-10-29* (Athena
  round 3, 03:51 to 03:52 and 04:03 to 04:04; Redshift round 2c, 07:11: "these small floating isolated movements
  should be removed"). *Enforced by:* `pipeline/edit/camera.py` `is_nudge` (a move whose view edges all shift under
  `NUDGE_MAX_PX`, 40 px on screen, with the zoom changing under 3%; David's three were 13 to 28 px, the smallest real
  move in the three Section B videos 55 px) and `no_nudges` (the nudge folded into the move before it, or dropped,
  whichever keeps every beat title-safe), the last step of `plan_shots`; `check_camera` (R302);
  `tests/test_camera_r301_r302.py`. [camera]
- **R303 A spoken word never sounds like something else in what the line is talking about.** Where a word in the
  line sounds like a different word or number in the item on screen the line is about (too or to beside a "(2)",
  for beside a "4", some beside "Sum"), the line is reworded. Only the item being talked about counts: a "for"
  elsewhere on the page doesn't, and even in the item it depends on the circumstances. *David, 2026-10-29* (Redshift
  round 2c, 10:34: "into Values too" while the well reads "Values (2)"; reworded to "And cancelled, which also goes in
  the Values well"; "anything we are talking about on the screen, not just anything on the screen"). *Enforced by:*
  VIDEO_RULES W15 (R307); `pipeline.edit.checks` `check_soundalike` (in `check_named`, off its frames: the text under
  each mark up during the line, `SOUNDALIKE` groups, a spoken word near the match also in the item);
  `tests/test_soundalike_r303.py`. [words]
- **R304 Repeated steps are shown once, then summarised.** Where the same steps are done for three or more items,
  the first is shown and said in full; then a line says what's left and what each gets ("We'll do the same for
  distance, flights and weather_delay. Each becomes Integer."), and the rest plays sped up (about 4x, when it's 20 s
  or less of recording) or dissolves to the finished state (longer), ending on a moment of that state so a learner
  following along can check theirs. Two repeats: "... and similarly, we'll do X again." Items that each get a
  different value (Redshift's five connection fields) aren't repeats: each is shown. *David, 2026-10-29* (Athena
  round 3, 07:03 to 07:52, four columns set to Integer one by one; Athena kept as it is; Claude's conditions, the
  values said before skipping and the end state shown, accepted). **Settled 2026-10-29:** no "4x" chip on
  sped-up repeats; R37 (no on-screen speed label) stands, since the summarising line already says what is happening
  (David, the notes pass's decision 5a). *Enforced by* (built 2026-10-29 night): a repeat group in the steps file
  (`pipeline.repeats.repeat_group`: the summarising line is a line-only step after the first item, carrying `repeat`;
  each rest step carries `repeat_of` and no line, marks or labels; the schema and `runner.load_steps` check it). The
  take records every repeat at the runner's own pace (`s1.narration_lengths` skips a rest step's old line).
  `plan.plan_repeat`: the rest's kept recording (the still waits cut) plays at 4x when it is 20 s or less, faster up to
  6x where the line is shorter (then a warning to lengthen it), else a 1.0 s Cross Dissolve to the finished state; it
  starts on the summarising line's first word and holds the finished state 1.5 s or to the line's last word, never
  slower than 4x; no marks, one camera shot on the rest's targets, the cursor and rings on the sped-up clip (hidden
  through a dissolve). House values in `plan.REPEATS`, an exercise's `edit_settings.json` `repeats` overrides them.
  `script.repeat_lint` warns on an unmarked candidate (three or more items, the same steps and the same value) and on a
  summarising line that doesn't name what's left or what each gets; `checks.repeat_waiver`;
  `tests/test_repeats_r304.py`. The 1.5 s hold, the 6x cap and the rings kept in the sped-up span are Claude's
  proposals, for David. [pacing]
- **R96 Every video ends with the logo outro,** after the avatar finishes speaking: a hard cut to black, then the
  "Outro" sequence in the ProjectMedia bin of `D:\Videos\QuickSeries\AmazonQuick.prproj` (`LogoAnimation.mp4` fading
  in, over the Rossini, William Tell, only). *David, 2026-10-12;* the sequence's second bed (Bach's "Quoniam tu
  solus") is muted on its track there, and David wants only the Rossini. *Enforced by:* `edit_settings.json`
  `logo_outro` (the sequence's times and level); `pipeline.edit.premiere` `logo_outro()` renders it and puts it last
  in `<run>_full.xml`.
- **R97 The avatar is the HeyGen look "David Baldwin (Eye Contact Correction)"** (`<HEYGEN_LOOK_ID>`),
  rendered through the v3 API (`POST /v3/videos`) on Avatar III (`avatar_iii`) for the CSC13 test, chosen from the
  engines' prices (III is the cheapest). *David, 2026-10-12.* *Enforced by:* `pipeline.edit.avatar` (the steps file's
  `heygen` block). **The look is superseded by R219.**
- **R219 The avatar is the HeyGen look "David Baldwin"** (`<HEYGEN_LOOK_ID>`): glasses, the navy
  GiddyUp Data shirt, recorded at 1920x1080 (the old look's footage is 1280x720), all three engines. Not "David
  Baldwin (Eye Contact Correction)" (R97's) nor "David Baldwin -- 1". The intro and outro are rendered again on it.
  It was recorded in front of the same penthouse picture as the others, so HeyGen's matte can show the same faint
  fringe (`runs/qs1a_20261014_full_take01/avatar/bg_test/`: Avatar IV, 10 s, HeyGen's own background replacement on
  the Brand Stage, $0.81). *David, 2026-10-16* ("I would like to rerun the intro/outro using 'David Baldwin' and NOT
  under the other two for HeyGen."). *Enforced by:* the steps file's `heygen.look` (`exercises/qs1_section_a/
  avatar_qs1a.json`), at the re-render; the engine waits on the wallet or a plan (R97's III fits the wallet; IV and
  V don't). **Engine settled by R220, R226 and R229:** the intro and outro on Avatar III through the API (rendered
  2026-10-16), the main body on Avatar IV through the web app on the Pro plan once the look is agreed. Open: David's
  remark on Avatar III (Open questions for David).
- **R95 The pipeline code may go public** as part of the blueprint for David's CSC13 talk (2026-10-20). What gets
  published is a clean copy, not this repo's history, without `runs/`, `audio_cache/` or study frames. It is scanned
  first for secrets, account IDs, and codespace and test-account names. David approves the file list before anything
  is pushed. It goes to a new public GitHub repo and must be live by 2026-10-20. *David, 2026-10-12.* *Enforced by:*
  `tools/blueprint.py` (built; released 2026-10-19) (the notes pass's audit, 2026-10-29). R4 already keeps secrets out of the code. **Hold lifted 2026-10-19 (R210 amended).**
- **R210 The blueprint is on hold.** No work on it until David says. *David, 2026-10-16* ("We're not ready for the
  blueprint yet. Hold off on that."). *Enforced by:* the session plan. **Amended 2026-10-19:** the hold is lifted.
  David released the pipeline for publication on 2026-10-19, as the public repo `ai-video-pipeline`, one of three
  behind giddyupdata.com/blueprints.html for the CSC13 talk. R95 still governs: a clean, scanned copy whose file list
  David approves. *David, 2026-10-19.*
- **R305 The blueprint run stops before it can leak what its scan would miss.** `tools/blueprint.py` copies nothing
  when (1) the client and contact names file (`--terms`, default David's profile) is missing or gives no names,
  since the scan would then pass client names without a word; or (2) a file it would stage holds the shared block
  that `update_cross_project_steering.py` writes into each project's AGENTS.md (marker `BEGIN GENERATED
  shared-context`), which carries the AWS account ID, local paths and the project list with client names. Its
  sanity check also fails on that marker, for a copy edited by hand and rescanned with `--scan-only`. *David,
  2026-10-29* ("Please proceed", on step 1 of the plan for leaving Kiro:
  `<DOCUMENTS_DIR>\AI-IDE Projects\.agents\tasks\kiro-exit-plan-2026-10-29.md`).
  *Enforced by:* `tools/blueprint.py` (`require_terms`, `shared_block_files`), `tests/test_blueprint_r305.py`.
  [house]

The notes pass (2026-10-29, `docs/NOTES_PASS_PLAN.md`): David's 67 notes on Section B traced to the lines that should
have prevented them (`docs/NOTES_TRACE.md`), two models' reads reconciled (`research/notes_pass/RECONCILE.md`), and
his answers to `docs/NOTES_PASS_DECISIONS.md` recorded here as R306 to R313.

- **R306 What a line names on a new page or in a new dialog is pointed out: its heading or its question.**
  - When a line names the page a click opens ("and the My stuff page opens") or what a new dialog asks ("a box asks
    for a data source"), the page's heading or the dialog's question gets a mark as it is named. A dialog framed whole
    no longer counts as pointing out what is named inside it.
  - R199's other waivers stay: a landmark that only helps find something else, text being typed, and a value read
    out where the viewer is already looking (Athena's "New Data Type", marked 4 s after it appeared, was fine).
  - Amends R199 (its fourth kind, the page or tab a click lands on, goes), R282's "a dialog the camera frames whole
    needs no mark" and R186's "a dialog the camera frames whole counts". From Redshift round 1's N8 and N2; the waivers
    had cost three earlier notes on where a field lands.

  *David, 2026-10-29* (decision 1a). *Enforced by:* VIDEO_RULES P1; `pipeline.edit.checks` `not_needed` and
  `check_named` (`ASKS`: what a box asks for; `NEW_PLACE`: a page, pane or dialog that opens is no read-out),
  `tests/test_pointing_r306.py` (N2 and N8, and the kept waivers). [global]
- **R307 The writing rules live in VIDEO_RULES' W lines, where the writer reads them.**
  - R292, R293 and R303 are VIDEO_RULES W13 to W15, and R308 is W16. CREATE_A_VIDEO's stage 3 reads every W rule,
    not "W1 to W12". "The writer's brief" in an entry's *Enforced by* means those W lines and the second reader
    (R254); each exercise's BRIEF.md holds that exercise's facts only.
  - NARRATION.md stays the record of how David's episodes sound, and says where the house has since ruled: no
    forward references ("We'll talk about the manifests folder in a future video", against R257 and the briefs' "no
    teasing"); asides are drafted with the overlays (W7, R294); definitions follow W12; the episode frame is W6's.
  - A brief's teaching point says what the screen shows, not a cause the video won't explain (Redshift's "the class
    workgroup is publicly accessible" seeded round 2c's 01:48 line).

  *David, 2026-10-29* (decisions 2a, 2c, 8c). *Enforced by:* VIDEO_RULES W13 to W16; CREATE_A_VIDEO stages 0 and 3;
  NARRATION.md. [house]
- **R308 A true sentence can still mislead: say what a default or setting is, not why, where the why needs ideas
  the video doesn't teach.** Redshift round 2c, 01:48: "Our Redshift database accepts connections from the internet.
  The details below come from whoever runs the database." was true of the class workgroup, and implied Public network
  is what makes a database reachable (it is how Quick Sight reaches it). *David, 2026-10-29* (decision 2b).
  *Enforced by:* VIDEO_RULES W16; the second reader (R254) looks for it. [global]
- **R309 A region a line names gets the highlighter, a pane included; beside an overlay, a rectangle.** R184 wins
  over R121's "a rectangle for ... a pane" (VIDEO_RULES P2 against P3). From Redshift round 2's "the Configure panel",
  marked on its tab label. *David, 2026-10-29* (decision 8f). *Enforced by:* VIDEO_RULES P2, P3; the steps' marks.
  [global]
- **R310 A box wider than the zoomed view keeps the zoom and pans; full frame only for something read whole
  there.** R295 wins for a box too wide for the zoom: the camera keeps the zoom and pans to the part being named. R197's
  zoom-out stays for something that reads whole at full frame and that the line talks about as a whole (round 8's
  large "You need to add or remove ..." message). *David, 2026-10-29* (decision 8a). *Enforced by:* VIDEO_RULES K1;
  `pipeline/edit/plan.py` (R295's pan); R197's zoom-out isn't built. [global]
- **R311 The outside frame review runs only when David asks.** The fresh Claude review from stills plus the edit as
  text (R296) and the measured checks are the standard before David sees a round; Gemini 4 Argon's frame review (about
  $5 a video) runs only on his ask. Amends R200's "once per video" and its reminder. The evidence is R289's test:
  Argon hit 2 of David's 12 Redshift notes, and the free Claude arm found the most real problems. *David, 2026-10-29*
  (decision 8g (a)). *Enforced by:* VIDEO_RULES V5; CREATE_A_VIDEO's review stage. [house]
- **R312 Each check covers its whole rule.** Where a check is narrower than the rule it serves, it is widened, each
  with a test and Fable's review (R108):
  1. K9 (R275): the check finds the numbers a zoomed line names by itself, not only a step's listed `values`.
  2. K7 (R198, R283): a mark whose framed text is under 14 px away from the rest zoom (12 at it) fails, not lists.
  3. W2 (R24): the script lint warns on a click line with no words after the click word, unless a line-only step
     confirms the result.
  4. P4 (R84): each mark's box is read again on the frame where it is drawn; the label it names must be inside it,
     else it is measured again there (a box measured before a pill lands sits a row too high).
  5. R300: an overlay's box against a visual's box while the visual is changing on the recording.
  6. W3 (R75, R81): the "named but not on screen" list keeps only interface names and the pointing nouns, and fails
     what is left.
  7. A narration clip says its own line's words (a new rule: Redshift's "and type dev." said "Under username"): the
     clip-words check runs in `pipeline.narration.build` after every voicing.
  8. R294: a stretch over about 10 s in the intro with nothing new on screen fails.
  9. P6 (R128): CREATE_A_VIDEO's stage 3 asks for about 2 s of words before a click target's label (the pointer's
     approach, then the draw and the hold); a check at script time warns on a shorter lead-in, from the rehearsal's
     measured approach.
  10. X4 (R16): pre-flight checks Edge's profile button, its dot and the link preview, as well as Copilot and
      Favorites.

  *David, 2026-10-29* (decision 6: "I agree with your proposed checks"). *Enforced by* (built 2026-10-29, each with its tests;
  Fable's review in `research/reviews/review_code_fable_notes_pass.md`):
  1. `pipeline.edit.checks` `check_values_listed` (`tests/test_values_r312.py`);
  2. and 4. `check_mark_frames` (`tests/test_mark_frames_r312.py`): text in a view the planner widened below the rest
     zoom is held to 12 px (R198, R202); click-target marks are skipped by P4 (their box is the clicked element's own);
  3. `pipeline.narration.script` `confirm` (`tests/test_script_lint_r312.py`): a line ending in a comma, or a click
     whose result is the typing after it, is skipped;
  5. `check_overlay_building`: 20% of an overlay's box changing on the recording while it is up (fitted to Athena's
     AT13, 28%; every other overlay of the three videos measured 0%) (`tests/test_overlay_build_r312.py`);
  6. `pipeline.edit.linecheck` `w3_findings`: an unreadable label or quoted word fails; capitalised terms and the
     pointing nouns are listed (`W3_FAIL`) (`tests/test_w3_r312.py`);
  7. `pipeline.narration.clipwords`, run by `build` on every clip without a kept verdict (`heard_ok`; a failed clip
     stops `lines.json`; `accept <key> --why=` for a false alarm) (`tests/test_clip_words_r312.py`);
  8. `pipeline.edit.stage` `check_intro_still` (R294);
  9. `pipeline.narration.script` `lead_ins` (warnings; the approach from the newest voiced rehearsal's run log, 0.58 s
     plus the draw otherwise; 2.74 words a second for an unvoiced line). Its 0.25 s tolerance stays, though it lists
     15 to 23 lines a video (*David, 2026-10-29:* a bigger margin and "the timing might drag"); a click before a paste
     is checked like any other (*David, 2026-10-29,* agreeing with Fable's re-check);
  10. `pipeline.preflight` `hidden()` (R16). [house]
- **R313 How a round goes to David.**
  1. Each review file has "Changed beyond your notes": this round's final and the last one's compared by kind
     (captions' spots, the oval's stays and corners, camera moves, marks), with stills. Round 3c of Redshift moved 28
     things beyond his notes without saying so. The stills matter most (David, 2026-10-29: "This is a visual medium").
  2. A question a rule already answers isn't asked: it is done and listed "done by rule" (the DFW tag K9 required).
  3. A call of Claude's that changes how a rule behaves across the whole video goes in "Your decisions" with stills,
     not in "What changed" (round 2's page-load zoom).
  4. Each `DAVID_NOTES_rN.md` gives every note its R number, or "data only" and why, before the round is built
     (R273's generalise-first; N2 and N8 had stayed one video's data).
  5. The HeyGen figure David approves is the badges' sum, the intro's and outro's included, never the by-the-second
     total (Redshift: 159 by the second, 165 in badges).
  6. An exercise without a BRIEF.md isn't scripted (S3 had none, so the manual's manifest commentary never reached its
     script).
  7. The series' spellings (Quick Sight, IATA, JSON) are in `exercises/pronunciation_common.json`; a brief's
     "Pronounce" line names only the exercise's own terms.

  *David, 2026-10-29* (decision 7: "I agree with your proposed"). *Enforced by:* CREATE_A_VIDEO's review stage; 1:
  `tools/compare_rounds.py <before final> <after final> --out=<review folder>/CHANGED_rN.md` (by kind, keyed by line;
  a still pair for every change on contact sheets in `CHANGED_rN_stills/`, each row linked to its sheet; the same
  change four or more times shown by two examples, the rest "like these"; a round without its video says "no video for
  stills"; Remotion finals only, since a Premiere `final_rN` has no `final_props.json`;
  `tests/test_compare_rounds_r313.py`, `tests/test_compare_rounds_stills.py`); 5: `pipeline.edit.pip_render` `summary()`, its total `heygen_charges`
  (`tests/test_heygen_badges_r313.py`); 6: `pipeline.narration.script` `need_brief` (the folders from before the rule
  listed in `BRIEF_BEFORE_R313`); 7: `exercises/pronunciation_common.json` with `skip_exercises` for Section A's three,
  read by `respell.entries` and `phonemes.load` (every exercise's spoken text checked byte-identical,
  `tests/test_pronunciation_common_r313.py`). [house]
- **R314 Connect to PostgreSQL, the video's own calls.** The manual's "Extra Credit: PostgreSQL" (Section B's last
  exercise) is titled "Connect to PostgreSQL", like the section's other three; the intro says it is the section's
  extra-credit exercise. The schema list's other entries (public, and two named for a client) stay visible, unblurred:
  they are schema names only. The class table (`amazon.monthly_summary_flights`) runs January 2020 to December 2025
  with every month present (queried 2026-10-29; the walk's June 2026 end and its straight-line gap are gone), so the
  line chart needs no line about a gap. *David, 2026-10-29.* [video: qs1_section_b_postgres]
  **Amended by R320** (2026-10-30): the intro no longer says it is the extra-credit exercise.
- **R315 The PostgreSQL video is built overnight through a review round, without David.** Brief, script, rehearsal,
  take, ElevenLabs voice (about 10k characters), overlays, a Remotion final with the still avatar (HeyGen has 3 credits
  until Nov 16) and a fresh Claude review; David reviews it in the morning, script included. Overlays are built in code;
  paid image or video generation on Abacus where it serves the content, up to 3,000 credits for this video. No paid
  frame review (R311). *David, 2026-10-29* ("Fine to move forward with 11Labs", "I'd be fine with you using up to 3k").
  [approval]
- **R316 A product with a common short name is said in full once, at its first mention, then by its short name.**
  PostgreSQL is "PostgreSQL" (ElevenLabs' "Postgress Q L", which David checked is right) the first time and
  "Postgres" every time after, in every video. The screen, the overlays and the series card keep what they show;
  the captions follow the voice. The PostgreSQL video itself is not re-voiced for this (its lines keep "PostgreSQL";
  about 4,000 ElevenLabs credits a full re-voice, with 103,780 left until Nov 27). *David, 2026-10-30* (the review,
  00:17: "the first time that we say it, saying PostgreSQL is fine. It's a little bit awkward, however, thereafter
  ... that can be a rule that's applied to all videos"; in chat: "I don't want to re-render the 11 labs audio ...
  not the PostgreSQL"). *Enforced by:* VIDEO_RULES W17; the brief's names list and the second reader (W11). [global]
- **R317 David's spoken review is read from the screen as well as the words.** After the transcript, every note
  whose words leave any doubt (a time, what "this" or "here" is, what David drew or showed) gets screenshots of the
  recording at that moment: a few a second around it where needed, never every frame. The web pages David shows (icons,
  the channel) are captured too. The notes file links the screenshots beside each note. Amends R297's frames bullet.
  *David, 2026-10-30* ("Please take lots of screenshots and don't just look at the text ... any point where there is
  confusion should have accompanying screenshots ... maybe you'll need to take a few per second around a section
  you have questions about"). *Enforced by:* CREATE_A_VIDEO's review stage; `research/reviews/postgres_round1/
  david_r1/screens/`. [process]
  - **Restated as a standing rule, 2026-10-31.** No screenshot where the words make it clear; several a second before and
    after where they don't. David now records the review in Zoom (`Documents\Zoom\<date> ...\video*.mp4`, his webcam top
    right), and his message may name only the final, so look for the recording before asking. *David, 2026-10-31* ("There
    will be times when I say something that it will be clear what is going on and there will be no need for a screenshot.
    There will be other times when it will be necessary to take several screenshots per second before and after";
    "I will review via video, you'll need to extract the text and take screenshots as necessary").
- **R318 The opening's graphics catch the eye.** The pop-ups in the first seconds aren't the body's flat icons in a
  disc: richer art (3D, gradients; David's examples: a glossy metal database with glowing bands, a soft white
  cloud), motion that brings them in (spinning or rolling in), and a light sound matched to the motion (a thunder
  rumble with a cloud's lightning and rain, a rolling sound as a database rolls in, not the same sound twice).
  Brainstorm the options with David first. Abacus, models through OpenRouter, Blender (David is fine with installing
  it) and code are all open; never copy a paid icon. *David, 2026-10-30* (00:15 to 00:17: "these opening frames need
  to be attention grabbing ... something that spins in"; David showed the icons). *Enforced by:* VIDEO_RULES G22;
  the overlay brief. [global]
- **R319 When the data shows something viewers will recognise, the narration names it.** The PostgreSQL chart's
  spring 2020 low is the COVID drop and the climb after it the recovery; a line that points at the low without its
  cause "feels a little strange". Replaces the brief's "name the drop as what the chart shows, not its cause".
  *David, 2026-10-30* (07:33: "we didn't mention the reason for the low and most viewers are going to be aware of what
  that reason is ... we need to acknowledge that"). *Enforced by:* VIDEO_RULES W18; the fact check (W10) sources the
  cause. [global]
- **R320 The PostgreSQL video's round 1 notes, data only.** The intro drops "It's the extra-credit exercise in our
  section on data sources." (the course's 2027 layout may move it; no other video names its place), going straight
  from "and chart its flights by month" to "Your data won't always sit ..." (cut from the voiced clip, no re-voice);
  "It's short for PostgreSQL." is cut after "and type Postgres" (R316 makes it unneeded); an elephant comes in on "the tile with the elephant": either our own
  art that moves its head or trunk, or the official PostgreSQL logo itself (the wiki's 3-colour SVG,
  `research/overlay_build/qs1bpostgres/brainstorm_r1/assets/`) shown as published: no change of colour, shape or
  proportion, a plain fade or scale in and out, clear of other logos (its trademark policy: "should not be modified
  in any way", "not ... presented with other trademarks or logos"); then the video's description carries the
  policy's trademark line (without "used with their permission" unless the project grants it). David, 2026-10-30:
  "if we can find a vector version or even a high res version we can just show that picture on the screen". Answers: the Amazon RDS line is right (the user guide: the tile autodiscovers RDS instances in your
  own account and Region; another account's database goes through its engine's tile); no data source versus dataset
  explanation is fine here. *David, 2026-10-30.* [video: qs1_section_b_postgres]
- **R321 The video ends in silence.** The closing music fades out completely before the last frame. The PostgreSQL
  final's music was still at about -28 dB when it stopped: the logo outro is 7.2 s long and its fade ran to 7.33 s.
  The published Quick Series videos fade to about -60 dB. *David, 2026-10-30* (08:23: "it kind of gets cut off there
  at the end ... that one fades out a bit nicer, it fades out to infinity"). *Enforced by:* VIDEO_RULES S11;
  `pipeline.edit.premiere.logo_outro` (the fade ends inside the clip); the Remotion final's mix check's last-frames
  level (`pipeline.edit.tail`; a Premiere export isn't measured by its own mix check: run `python -m
  pipeline.edit.tail <export.mp4>` on it). [global]
- **R322 On a held frame the drawn pointer holds still.** Where a click's picture is held (round 1c's correction at
  05:40), the drawn pointer stays on the click; its move to the next target starts once the live picture resumes.
  At 05:40 it swept from Select to the dialog's title over the frozen dialog in 0.5 s, which David took for a
  player glitch (the round 1 review file called it "drifts a little"). *David, 2026-10-30* (05:43: "I had an
  artifact that appeared on the screen there"). *Enforced by:* VIDEO_RULES P11; `pipeline.edit.plan` `held_spans`, `hold_still` (a move over a freeze or a
  correction sets off at its end at its own speed, its edit-drawn mark drawn later to make room if that mark still
  holds its minimum; else shortened to fit before the next click, never under 0.25 s or over 2,000 px/s; a mark drawn
  on the held frame, with its approach and retreat, is exempt); `pipeline.edit.checks`
  `check_held_pointer` (within 2 px through each held span). Built 2026-10-30. Found on the way: R128's re-timing can
  push a click's move into the next approach, so the pointer leaves the target a few px before the click (about
  once a Section B video; logged, not fixed). [global]
- **R323 A course past the first level skips how to do routine steps.** Quick Sight Journey 1 keeps its full walk
  (W13). In a second-level course (Quick Sight 2, Tableau 2 or 3) a routine step is named with its result only ("I'll
  click Add for a new sheet, and rename it Postgres"), not how, and the demo uses the quickest way (double-click a tab
  to rename it). Nothing changes in this series. **Superseded for a first-level course by R341 (2026-10-31):** from
  the Row vs Aggregate video on, Journey 1 shortens a step it has already taught too. *David, 2026-10-30* (06:09 to 06:13: "as a learner, wouldn't even
  want to listen to that ... I'm not saying making any changes now, nor ... in videos within this series"). *Enforced
  by:* VIDEO_RULES W19; the course's brief (its level). [global]
- **R324 The viewer is told the presenter is David's avatar.** An "Avatar David" label comes onto the screen for
  about 3 s in the intro's first seconds (after the series card, from about 00:06, before the first pop-ups), on the
  left or along the bottom, never the right, moving the caption if needed; it may come in like the giddyupdata.com
  write-on, but isn't the same. The outro says "consider bringing David in", not "me". David asked for published
  best practice on disclosing an avatar before this is final (`research/avatar_options/DISCLOSURE_r1.md`); a spoken
  "As David's avatar, I'll lead you through ..." near "So, let's get started" is the other idea. A real-David channel
  intro video is still to come. *David, 2026-10-30* (08:09 to 08:14 and 00:06: "instead of saying bring me in, bring
  David in ... I think that that's fine, just to have avatar David pop up on the screen at the first part").
  *Enforced by:* the avatar file's outro text; the intro's stage (to build). [global]
- **R325 A finished video keeps only what can't be rebuilt.** While a video is in review, its current and previous
  rounds' folders stay. Once David passes it, its run keeps the published MP4 (and its report), the take (`raw/`:
  Quick Sight's screens change, so it can't be recorded again), the voice clips (`audio/`, paid), the avatar renders
  (`avatar/`, paid), corrections' plates, every data, plan, log and review file (JSON, Markdown, XML, SRT) and any
  Premiere project; every other round's rendered layers, finals, stills, frames and stems are deleted (rebuildable
  from what's kept; a rebuild months later runs on newer code, so the published MP4 is the master). No archive codec:
  the bulk is transparent ProRes, which H.264 can't carry and which is rebuildable anyway. Section B's three passed
  runs held 208 GB (Athena 84.9, S3 74.9, Redshift 47.9), of which Athena keeps about 3.6 GB. *David, 2026-10-30*
  (the review, rec 23:08: "once we've rendered a video, do we really need to keep the other smaller rendered videos
  ... I think it's worth keeping the very final results around"; on the proposal: "Good"). *Enforced by:*
  `tools/prune_run.py` (a dry run lists what goes, then deletes on David's OK); CREATE_A_VIDEO's clean-up step.
  S3's final_r7/mix_check stays: tests read it as real audio (`--also-keep=final_r7/mix_check`).
  [process]
- **R326 The PostgreSQL round 1 calls.** The script is approved with the round 1 notes (R320); the COVID lines (R319)
  and the outro's "David" (R324) are re-voiced as worded in `DAVID_NOTES_r1.md` (about 450 ElevenLabs credits).
  *David, 2026-10-30* ("I approve/agree"; "Fine"). [video: qs1_section_b_postgres]
- **R327 Remotion makes the final; Premiere is a backup, built only when David asks.** David reviews and passes the
  Remotion MP4, and that MP4 is what's published. The ability to build a Premiere project stays (R102's editable
  first pass, on request). The layers step still writes its timeline as Premiere-format XML, which the Remotion final
  reads and which the backup needs: it works, so it stays, and nothing is rebuilt to remove it. Its output folder is
  renamed from `premiere_rN` to `layers_rN` so the name stops suggesting Premiere (built 2026-10-30: new rounds write `layers`, then `layers_r2`, ...; old runs keep their folders, every reader takes both names, and a run's numbers carry on across them, so `layers_r5` follows `premiere_r4`;
  the module keeps its name); it opens no Premiere. Replaces R73's "the final video is David's export from Premiere" and
  R266's "the editor stays Premiere"; updates R61's export folders; settles R277's open choice. *David, 2026-10-30* ("Didn't we say that we'd just
  keep Premiere capabilities as a backup and work elsewhere such as remotion?"; on the XML: "If it works, why change it
  at all?"). *Enforced by:* CREATE_A_VIDEO's stages 8 and 12; VIDEO_RULES' Who and what; `pipeline.edit.premiere.next_round` and `pipeline.config.ROUND_PREFIXES` (`tests/test_layers_rounds_r327.py`, `tests/test_prune_run.py`). [process]
- **R328 The Row vs Aggregate video's calls: a review version first, in Microsoft's voice.** David reviews this video voiced
  by Microsoft's free neural voice before any ElevenLabs credit goes on it, accepting that the timing will change with the
  clone: Andrew (`en-US-AndrewNeural` at -15%, R22), which he first called "MS Anthony" and then confirmed ("Andrew").
  p3.19's line that the wrong field gives Central the highest percent stays. p3.06 reads "And similarly, the
  same steps for cancelled_%_wrong", in place of R304's "again" here. p2.08a says aggregate calculations can't go in data
  preparation, then "We'll cover aggregation shortly" (the same video, p2.14, so W6 isn't touched). The row-count overlay
  (the regions' row counts beside the table, for p3.17 and p3.19): "I think the answer is 'of course'". Commit later.
  *David, 2026-10-30.* *Enforced by:* `exercises/qs1_section_c_rowagg/make_steps.py`, `voice_andrew.json`. [video:
  qs1_section_c_rowagg]
- **R329 Two sessions on the machine: a completion file says when one has finished.** A commit doesn't say so (a session
  commits before it finishes), and neither does idle (it can idle with a background render running). The session that holds
  the machine writes `runs/_<prefix>_session_done.txt` (the time, its last commit, what's left) only when nothing of its is
  running or about to start, and deletes it before using the machine again, checking for `aidv_take.lock` first. The other
  stays off Quick Sight, OBS and the capture monitor until the file exists, then checks that no job is running. *David,
  2026-10-30* ("Would it help if it writes out to a file when completed so that you know?"; "Even though it committed. The
  other workspace is still working."). *Enforced by:* the sessions' handoffs; not yet by `pipeline.s1`
  (`docs/INTERVENTIONS.md` E2). [process]
- **R330 The Quick Sight recording browser may stay signed in to Microsoft; it doesn't sync.** Edge signs this profile back
  in by itself: David signed it out twice on 2026-10-30, and each time the new profile came back signed in, the second time
  with Edge's auto sign-in flag off. So a sign-out is no longer asked for and the launcher no longer refuses. Each start
  turns sync off, so none of David's favorites, history or saved details come down into the profile. What matters stays
  X4's: nothing personal on camera, checked on the take's stills and in the fresh review, not by the sign-in state.
  Replaces R113's "never signed in to Microsoft". R7 still holds for the workshop's profile, which isn't affected so far.
  *David, 2026-10-30* ("It keeps logging me in. Please change the rule and make the recording. I'm 95% sure nothing
  sensitive will display."). *Enforced by:* `pipeline.capture.browser` (`LAUNCH_FLAGS`, `status` reports a profile that
  has synced), `pipeline.preflight.sync_off` (a take stops on an Edge without the flag; `tests/test_browser_r330.py`). [process]
- **R331 The PostgreSQL video's round 2 calls.** The ending's fade and the pause before "Your data" (00:06 to 00:08) are
  good. The backup table `amazon.monthly_summary_flights_bak_20261013` is dropped from the class database, replacing his
  "stays" of 2026-10-14 (exported first, since it alone held the Jan to Jun 2026 rows:
  `...\QuickSight1\Course Design\automation\_work\monthly_summary_flights_bak_20261013.csv.gz`), and p2.03 loses "Be sure
  you pick this exact name, not the longer one just below it." and its mark, cut from the voiced clip with nothing voiced
  again; this take still shows the row. The port isn't said. The oval at 04:26 to 04:33 stays over `dest_state`. The still
  avatar stays for now; he revisits HeyGen on 2026-10-31. The elephant is the official logo (R320's option). From the reels
  (R333), B for both the database and the cloud (the Abacus art; the cloud with moving rain), with the sounds as they were.
  *David, 2026-10-30* ("Yes. Please drop the backup table and remove that line"; "No"; "Leave it"; "Still for now. We'll
  revisit tomorrow."; "B is fine for both"; "The sounds are fine"). *Enforced by:* `make_steps.py`, the avatar file's
  `asides`. [video: qs1_section_b_postgres]
- **R332 The avatar label is David's own "Avatar David" art, flashing on the centre of the shirt.** Not a plate, a tab or
  a panel: the words of `D:/Videos/Tableau/TableauJourney1/Avatar David.ai` as he made them (Cascadia Code Italic, cream,
  its own soft glow, two lines with "David" stepped in), centred on the presenter's shirt under the collar (it may cover
  the shirt's logo), pulsing as his Descript video does (`Avitar David Descript.mp4`, measured: brightest 0.3 s in, a 0.8 s
  period, down to about a quarter, four pulses, about 3 s). The captions go to the side (middle left, as the call to
  action's) for the sentence it starts on, changing place only at a cue's edge, and come back to the bottom after. Replaces
  R324's label style and its "never the right"; R324's timing stands (after the series card, before the first pop-ups). "AI"
  isn't in the words, nor is it up from the first frame, which `research/avatar_options/DISCLOSURE_r1.md` asks for: David's
  call, the flag and the description line (R334) carrying the disclosure. His projects in `D:\Videos\AvitarCreation` don't
  hold the art; the `.ai` does. *David, 2026-10-30* ("the Avitar has a flashing "Avatar David" text flashing over his
  shirt"; "Can we move the CC to the side and put the Avitar David more in the center of the shirt? I'm not worried about it
  covering the logo on the shirt."; "I'm ok with Avitar David not including the word "AI""). *Enforced by:* VIDEO_RULES G23
  and C7; the intro's stage (`stage.OPENING_ART`, `check_c7_quick`). [global]
- **R333 A pick that turns on motion gets a reel.** Where options differ by how they move, David picks from a short
  video, not stills alone: each option at its real size and place, on the round's real frames with its voice and its
  sound, then side by side, close up, at real speed and half speed. Stills (R249) stay the first look at layout.
  *David, 2026-10-30* ("Please create a reel that shows A & B", of the database and cloud sheets). *Enforced by:* the
  session plan. [process]
- **R334 Every avatar video declares it when published.** YouTube's altered-or-synthetic-content flag is on, and the
  description opens with the research's line: "The presenter is an AI avatar of David Baldwin, voiced by an AI clone of his
  voice. David designed this exercise and approved the script." David publishes (the pipeline's uploads stay private only),
  so the line goes in each round's review file, ready to paste. Already published avatar videos get the flag too (David,
  2026-10-31: "Every video should get a synthetic-content [flag], right? If it uses an avatar it needs a flag. I think that
  is the rule."; "Do it now."): set on 17 through the API, `research/avatar_options/FLAG_AUDIT_20261031.md`. YouTube's page exempts
  cloning one's own voice, so the avatar is the test: a video with David's clone and no avatar needs no flag. *David,
  2026-10-30* ("I can [turn on] the synthetic-content flag and the include the description line"). *Enforced by:*
  `pipeline.publish.youtube` (the flag, on by default); the review file. [global]
- **R335 The Row vs Aggregate video's art: Abacus art on the opening, the planes in the body, nothing else.**
  - The opening (the opening reel, 0:16 to 0:32, route B): the graded papers as Abacus art animated in code, the green
    tick on 0.4% and the big red X onto 5,000%, then the small Remotion panels on "row by row, or on whole groups of rows".
  - The body (the teaching reel, 1:02 to 1:07): 1,000 Blender planes with 4 turning red, on "about 4 flights in every
    1,000", in place of the plain count-up.
  - Nothing else from either reel: not the Blender papers (Claude's recommendation, overruled), not the full-size row and
    group graphics in the body, not the coins.
  - The spans are read as whole clips: the opening's starts just after 0:16, once route A's panels have faded, and the
    planes run to about 1:08.

  *David, 2026-10-31* ("Let's use 0:16 - 0:32"; "Let's use 1:02 - 1:07"; "Nothing else from this reel"). *Enforced by:*
  `exercises/qs1_section_c_rowagg/make_overlays.py` and `stage.OPENING_ART`, once built. [video: Row vs Aggregate]
- **R336 What the viewer must read reaches a size a phone can read.** Typed text, a setting to copy and a value read out
  are at least 20 px tall in the output frame and aim at 26 px (Windows OCR's word box: `research/phone_text/PHONE_TEXT_r1.md`,
  a 6.3-inch phone held sideways at 35 cm). Text that is only named and marked keeps K7's numbers. A take already recorded
  at browser zoom 100% isn't reshot for it: the camera gets there, at 2.0 to 2.2x for the floor and 2.6 to 2.9x for the aim,
  past R42's 2x cap. So a step with `zoom.read` holds its zoom (it pans, never eases out, and is framed on its own inside a
  dialog framed whole), and its `reads` are measured. Whether new takes record at browser zoom 125 or 150% instead is still
  open: the research recommends a test. *David, 2026-10-31* ("For this video, I'm not willing to reshoot. Instead: 'At
  browser zoom 100%, the floor needs the camera at 2.0 to 2.2x and the aim needs 2.6 to 2.9x.'"). Amends R42. *Enforced by:*
  VIDEO_RULES K11; `pipeline/edit/camera.py`, `plan.py`; `checks.check_must_read` (`tests/test_camera_read_r336.py`). [global]
- **R337 The PostgreSQL video's round 3 calls.** The cloud is out, with its storm sound; the database stays. The "Avatar
  David" label's place is fine. The official logo now pops up on the word "PostgreSQL", not "elephant", so the pan for Next
  needn't move (the card is gone 0.18 s before it). David isn't concerned about the logo against PostgreSQL's trademark
  policy: no email to them, and it publishes as it is, on the word that names them. Still the still avatar. *David,
  2026-10-31* ("Lose the cloud. Keep the database."; "The Avatar david location is fine."; "I'm not worried about PostgreSQL
  logo usuage at this point"). *Enforced by:* the avatar file's `asides`, `make_overlays.py`'s PG13. [video:
  qs1_section_b_postgres]
- **R338 A hyphen in a name is spoken "dash".** A name with a hyphen in it (C-Calcs) is voiced "C dash Calcs", not "C,
  hyphen, Calcs". This is the default from the Row vs Aggregate video on; a case where "hyphen" reads better is decided
  when it comes up, and earlier videos aren't re-voiced for it. *David, 2026-10-31, on the Row vs Aggregate review* (01:48:
  "instead of saying C hyphen calcs, we should say C dash calcs. Indeed, that should be a rule ... moving forward, the
  default ... should be dash and not hyphen. There may be cases where we want to say hyphen, but we'll just have to
  determine those as they come up"). *Enforced by:* VIDEO_RULES W20; each exercise's `pronunciation.json`. [global]
- **R339 Inside a marked region, what a line names next is lit with the spotlight dim, one at a time.** When a line marks
  a region (a table, a pane, the field wells) and then names things inside it, the region's mark gives way to the dim and
  each named thing is lit in turn as its word is said, so the viewer drills down with the narration. Claude's conditions,
  since David asked for push-back: an overlay on screen stays above the dim and keeps its contrast (R159's reason), or
  the parts get rectangles as R159 says; parts named faster than a mark's minimum share one dim with each lit (P2); and
  it applies only when the parts are named in the same line as the region or the next. Amends R184 and P2, which gave a
  control inside a region a rectangle. *David, 2026-10-31, on the Row vs Aggregate review* (03:10: "what we're talking
  about here is nested annotation ... Let us consider setting up a rule that when that happens, we have sub-annotation
  ... that uses the darkening of the screen and then lighting up things. Now, I'm not 100% sure of that ... So push back
  if you see a reason why we shouldn't do it"; 02:22: "light up group by and then light up value as those words are
  said"). *Enforced by:* VIDEO_RULES P12; the steps' highlights. [global]
- **R340 Text the viewer is meant to focus on is made big enough to read, by the camera or else by an overlay.** R336's
  sizes hold for any on-screen text a line asks the viewer to look at (code, a formula, a value, a setting), not only
  for typed text, a setting to copy and a value read out. The easy way is the camera closing in; where something else
  must stay in frame and the camera can't get there, an overlay repeats the text at that size. *David, 2026-10-31, on
  the Row vs Aggregate review* (04:00: "when there's text on the screen that we want the user to be focused on, that
  text needs to be enlarged ... the easy win is simply zooming in. There are other cases when ... other things on the
  screen ... do not allow for a zoom-in, and therefore, we're going to have to create an overlay with a larger text").
  Amends R336. *Enforced by:* VIDEO_RULES K11; `checks.check_must_read`. [global]
- **R341 Within a course, a step is taught in detail the first time and shortened every time after.** In a first-level
  course too, the first time a concept or a step is explained, in that video or an earlier one of the same course, it
  gets the full walk; every time after, the line says what we're doing, or just the goal ("Let's name the analysis
  C-Calcs."), not how. The camera closes in where it happens so the clicks show the how, in place of a mark on each
  control (R186's check waives the controls a shortened line no longer names). The course's order is the manual's.
  This holds from the Row vs Aggregate video on; earlier videos aren't reworked. David weighed the viewer who jumps
  straight into one video and chose this anyway, since the pointer shows how. Supersedes R323's "Quick Sight Journey
  1 keeps its full walk" and its "Nothing changes in this series"; R323's second-level rule stands. *David, 2026-10-31,
  on the Row vs Aggregate review* (05:14: "Within a single course, within an introductory level course ... the first
  time a concept is discussed or instructions are provided, those instructions should be provided in detail and
  explained ... Every time thereafter, those instructions should be truncated or even just the end goal stated and no
  instructions provided"; "that doesn't mean that I want to go back through and rework these videos ... But I think in
  this video, we need to do that"; 01:42: "it could be accomplished by a zoom in as well, which I think is probably
  better"; 02:02: "if we're zoomed in on this region ... I don't think we need to draw the rectangles"). *Enforced by:*
  VIDEO_RULES W21; the brief lists what the course's earlier videos taught; the script review. [global]
  - **Confirmed, 2026-10-31:** "first time" is first in the course, across its videos (David, asked whether this
    video shortens what Section A taught: "Yes").
- **R342 Small things named together each get a small mark of their own.** Where a line names several small targets at
  once (a visual's resize handles, a row of icons), each gets its own small rectangle at the same moment, not one mark
  around what holds them. *David, 2026-10-31, on the Row vs Aggregate review* (07:01, "A selected visual has a border
  and resize handles": "We're drawing around the entire thing. Let's draw small squares around each resize handle
  instead"). *Enforced by:* VIDEO_RULES P13; the steps' marks. [global]
- **R343 The Row vs Aggregate video's round 1 calls.** The lines he reworded, voiced as he said them: 01:19 "Then at the
  bottom right, I'll click Select." and "I'll accept the defaults and click Create."; 01:31 "Let's name the analysis C
  dash Calcs." ("Clear names make our work easier to find" may stay or go: "I don't really care one way or the
  other"); 01:49 "Next, let's rename the sheet Row versus aggregate level."; 04:54 "To start a new calculated field, in
  the Data pane, I'll click plus Calculated field, and the panel reads Add calculated field." (plus Calculated field
  here because the line has just said "a new calculated field"; elsewhere "Calculated field" is fine); 05:04 and 05:13
  "I'll enter cancelled_%_correct, and then I'll define the calculation as the sum of cancelled divided by the sum of
  flights." with "The second name goes under Calculation name" and "Its formula goes in the large box below" cut. The
  first calculated field's explanation and the aggregate one at 05:20 keep their detail. *David, 2026-10-31* (the
  spoken review, `research/reviews/rowagg_round1/david_r1/transcript.txt`). *Enforced by:*
  `exercises/qs1_section_c_rowagg/make_steps.py`. [video: qs1_section_c_rowagg]
  - **04:34 keeps "Aggregate calculations can't go there."** David chose his original wording over Claude's
    "work differently there" (R348 gives the reason). *David, 2026-10-31* ("Original wording.").
- **R344 A line that fills in a field says plainly what is typed.** "I'll type the username, which is postgres, lowercase", not
  the field described in other words ("The account we sign in with goes under Username"). A value that isn't secret may be
  said where its spelling or case matters; a password or a server address never is. Amends R292's "each line says what goes
  in the field, label last" and R315's one-shot call that no line says a value; a mark on the field still needs its lead-in
  (R128). *David, 2026-10-31, on the PostgreSQL round 4* (02:15: "is awkward. Just say, 'I'll type in the username, which is
  postgres, lowercase.' or words to that effect"); R343's cuts at Row vs Aggregate's 05:04 were the same complaint. *Enforced
  by:* VIDEO_RULES W22; the script review. [global]
- **R345 A move too far to pan goes out to the rest zoom and back in.** K1's "pan rather than zoom" (R281) was written for short
  moves between clicks. Where a pan between two close shots would slide the picture further than K6's fastest for a second
  (1,450 px on screen, about 500 recording px at 2.9x), the camera goes out to rest, holds long enough to see the page, and
  goes back in. A move that starts or ends at rest takes its normal length, not a slowed one. David asked whether the rule
  could change rather than take an exception: it can, since what makes this case different can be measured. *David,
  2026-10-31* (the 2 s pan at 03:58 to 04:00: "a case where we should bend the rule and zoom out and back"). Amends R281.
  *Enforced by:* VIDEO_RULES K1, K6; `camera.too_far`, `FAR_HOLD_S` (`no_bounce` and `hold_through` don't fold it back into a
  pan); `checks.check_camera` lists a pan with no room to go out (`tests/test_camera_r345.py`). [global]
- **R346 The PostgreSQL video's round 4 calls.** The schema list's blur stays ("Good. I agree with your decision."). The chart's
  tooltips stay at the rest zoom ("fine as is"). Only 02:15's Username lines are reworded as R344 says; the other field lines
  stay. 03:18's caption keeps "Finish", the box's own title: he first asked for lowercase, then withdrew it ("You're right! Please
  don't make it lower case."). The flag is set on the 17 avatar videos on the channel (R334). *David, 2026-10-31*
  (`research/reviews/postgres_round4/DAVID_NOTES_r4.md`). *Enforced by:* `make_steps.py`. [video: qs1_section_b_postgres]
- **R347 The avatar's engines: Avatar IV on the intro and outro, Avatar III in the ovals.** (The intro's and outro's engine is now Avatar 6 Turbo: R637.) The intro's and outro's renders keep the
  first and last oval stays they carry (the face doesn't change render in view), on Avatar IV; every other stay is on Avatar III.
  About 77 credits a video against about 175, so about 12 videos on 1,000 credits against 5 (`research/avatar_options/
  AVATAR_CREDITS_r1.md`). It holds from the PostgreSQL video on; the videos already rendered aren't redone. Reverses R237's "never
  Avatar III in what viewers see" and amends R298's "Avatar IV throughout", knowing he'd said "Avatar III is not so fine". He has
  bought more HeyGen credits, so the balance is read from HeyGen's page before spending. R242 stands: the renders' badges go to him
  before any credits are spent. *David, 2026-10-31* ("I'm familiar with Avitar III. I'm willing to move forward with it. Update
  notes for the next session so that it knows I've purchased additional credits."). *Enforced by:* VIDEO_RULES' presenter row;
  `pipeline.edit.pip_render` (`--oval-engine`, Avatar III by default), `heygen_body.py` (each segment's engine; `--badge-only`
  reads a badge with nothing spent) (`tests/test_avatar_engines_r347.py`). [house]
- **R348 Quick Sight's data preparation takes only row-level calculated fields; a fact check weighs the product as it is
  now.** An aggregate calculation (sum, average, and so on) is built in the analysis, never during data preparation, so
  "Aggregate calculations can't go there" is right. The user guide's legacy pages (lines 68847 to 68858, an
  "unmaterialized calculated field") and David's February video, which built sum()/sum() in a dataset, describe the old
  data preparation. When sources disagree, the product as it is today wins over legacy pages and earlier recordings;
  Claude's and Fable's fact check of 2026-10-31 got this wrong by weighing the February video as current. *David,
  2026-10-31* ("Incorrect. The application has changed. only row level fields can be used in dataset calculations").
  *Enforced by:* VIDEO_RULES W23; each exercise's `FACT_CHECK.md`. [global]
- **R349 The Row vs Aggregate video is voiced in David's clone from round 2.** ElevenLabs is approved for this video:
  round 2 is built in the clone (`voice_file` back to `voice.json` in `make_steps.py` and the avatar file), on take 01,
  with the still avatar (no HeyGen). Claude's cap: 4,500 credits for the round, re-voices included, against the round 1
  estimate of about 3,850; over it, stop and ask. *David, 2026-10-31* ("I'm ready to send to 11labs"). [approval]
- **R350 An unvoiced action past the silence ceiling plays faster, up to about 2x; past that it gets a few words.** A
  shortened step (R341) can leave its action playing with no words for longer than R25's 2 s. Footage that would reach 2 s at
  about 2x or less plays faster, with no speed label (R37); footage that wouldn't gets a few words over it, a line-only step
  with `during`, because a mark or a held hover can't fill heard silence. Adds to R25, as R304 does for repeats. *David,
  2026-10-31* (of Row vs Aggregate round 2's three silences, chose "Speed up, words at 00:50": 00:42 and 03:46 play faster, and
  00:50, which would need about 2.4x, gets the words). *Enforced by:* VIDEO_RULES S4; a step's `speed_up` (schema: over 1x, at
  most 2x), `plan.speed_up_spans`, `Timeline.clip`; the line check's heard silences; `tests/test_rowagg_round2.py`. [global]
- **R351 Row vs Aggregate's values for R350.** 1.75x on the steps under 00:42's and 03:46's silences (3.16 s to 1.89 s, 2.73 s
  to 1.89 s). 00:50's words are "I'll choose Rename, and type the new name.", Claude's wording within David's "and nothing
  more" of the line before it, for him to confirm in `research/reviews/rowagg_round2/REVIEW_r2.md`. About 32 credits, inside
  R349's cap. *David, 2026-10-31.* *Enforced by:* `exercises/qs1_section_c_rowagg/make_steps.py`. [video: qs1_section_c_rowagg]
- **R352 The drawn pointer never jumps and never hurries.** The pointer is drawn in the edit, so cuts and speed-ups of the
  footage don't carry over to it. A step whose live mark isn't drawn doesn't play that mark's path: one direct move to the click.
  No move goes faster on screen than the house ceiling; one that would sets off earlier, into the pointer's rest, and still lands
  on its click. Where the pointer starts out of frame, only the part in frame counts: it comes in from the frame's edge. A
  repeat's rest at 4x (R304) is exempt, because the whole picture plays fast. Check a video's pointer frame by frame or by
  measure, since a one-frame jump is easy to miss at speed. *David, 2026-10-31, on Row vs Aggregate round 2* (04:27: "Mouse is
  moving really fast. I think we're going to have to redraw the cursor."; 01:23: "There's another mouse jump here ... so it
  doesn't jump around. If you have trouble seeing the jumping, I suggest exporting each frame."). Adds to R46 and R350. *Enforced
  by:* VIDEO_RULES P14; `plan.quiet_moves`, `plan.pace_moves`, `checks.check_pointer_pace` (in the line check);
  `tests/test_pointer_r352.py`. [global]
- **R353 While a calculated field is built, its name and its formula stay in frame together.** The camera doesn't scroll to the
  code alone, because the viewer forgets which field it belongs to. The same holds for any form where a name and what it names
  are filled in together. *David, 2026-10-31, on Row vs Aggregate round 2* (04:30: "There is no need to scroll down so that you can
  only see the code and not the calc field name. The user will forget. Ideally, when creating a calc field, both the name and
  the code should be visible."). *Enforced by:* VIDEO_RULES K12; a step's `keep_in_frame`, `checks.check_keep_in_frame` (in the
  line check). [global]
- **R354 Row vs Aggregate's values for R352 and R353.** The second field's name, click and formula share one shot, 2.9x, the same as
  the first field's, from 04:29 through the aggregate explanation; the drawn click into the editor lands in that shot (`pointer_at`),
  since the recorded click point is out of it; the "Aggregate-level" pop-up moves under the formula. His note at 06:20.9 on the
  eight resize handles drawn together: "Wow! That's an interesting effect. We'll keep it!" (R342 stands, as built). No note on the
  words at 01:32.3, "Saved" at 05:22.9 or the by-ear items, so they stay. *David, 2026-10-31*
  (`research/reviews/rowagg_round2/DAVID_NOTES_r2.md`). *Enforced by:* `exercises/qs1_section_c_rowagg/make_steps.py`,
  `make_overlays.py`. [video: qs1_section_c_rowagg]
- **R355 Row vs Aggregate goes on to HeyGen once R352 and R353 are fixed; ElevenLabs if needed.** R347's engines, about 77 credits by
  its plan. R347's procedure holds: read the Avatar IV badges free first, and tell him if they differ from the plan; Avatar III
  shows no price, so the balance is read before each oval. *David, 2026-10-31* ("Once the above is fixed, proceed to Heygen. Call
  11labs again if necessary."). [approval]
- **R356 The next three exercises are built unattended as first drafts.** Row Level, Table Calculations and Level-Aware
  Calculations, the manual's next three, each through to a first draft: Microsoft's Andrew (R22), the screen capture, overlays
  and the still avatar. Claude decides everything else, as R245 and R315 did, and no paid call runs, so overlays are built in
  code. David reviews them when he's back; nothing here is his approval of a script. *David, 2026-11-01* ("work through each
  exercise and have the first draft of the video designed with MS Andrew, screencapture, overlays, and still avitar ... I will
  not be at the computer today and you'd have free reign"). *Enforced by:* `docs/DRAFT_BATCH_qs1c.md`. [approval]
- **R357 Text a line names or clicks reaches a size a phone can read, and the camera stays close and pans.** K11's floor
  (20 px, OCR's box) holds for the names a line says and the controls it clicks, not only for typed text and values read out:
  the dataset's name on its page, the Data menu, the steps in data preparation. At browser zoom 100% that's a camera resting
  at about 2.2x (R336's top of the floor's range; 2x framed menu text at 18 to 19 px) instead of R125's 1.35x, which pans from one thing to the next ("not lots of zooming in and zooming out") and
  goes wider only where a line is about a whole dialog or page. It holds from the Row Level video on (its round 2), on every
  stretch, "and then thereafter". No retake: the camera gets there. Amends R336's "Text that is only named and marked keeps
  K7's numbers" and R125's resting zoom for takes at browser zoom 100% (R336's open question about recording at 125 or 150%
  stands). David asked whether the zoom rules already exist: R336 and R340 do, but they cover only what the viewer must read,
  which is why the data preparation stayed at 1.35x. *David, 2026-11-02, on the Row Level review* (00:54: "we should be, you
  know, zooming in to show how we're going to add this calculated field at the data set level ... look around for how we've
  defined zoom levels, particularly that those zoom levels can be used on a phone"; 01:15: "we should be zoomed in on this
  portion of the screen because we're talking about the uploaded monthly summary. The end user needs to be able to see that
  even on a phone and then thereafter"; "this whole section here could be zoomed in on quite a bit ... so not lots of zooming
  in and zooming out"). *Enforced by:* VIDEO_RULES K7; `edit_settings.json` `zoom.level` and `zoom.named_floor_px`;
  `checks.check_named`, `check_mark_frames`; a step's `about` entries marked `room` (framed for the overlays beside
  what the line is about, not guarded by G13) and `plan.about_beats` (`tests/test_rowlevel_round2.py`). [global]
- **R358 Code in a video is explained as it works, checked against the product's reference.** A formula's walk-through
  names each function as a function and each field as a field ("the function split", "the flight_date field is already set
  to a data type of date"), says what each argument does as the user guide defines it, and the fact check cites that entry.
  Where David's reading and the reference differ, the reference wins and goes to him with its line: on 2026-11-02 he read
  split's 2 as "two hyphens equals three columns"; the user guide (line 75618: "position ... The position of the item to
  return from the array. The position of the first item in the array is 1") has 2 return the second piece, Jul, so the line
  keeps that meaning and takes in his point that two dashes make three pieces. *David, 2026-11-02, on the Row Level review*
  (02:23: "There might be rules about making sure that the logic of any code is explained correctly"; 01:58:
  "the flight date field is already set to a data type of date"; 02:14: "the function toString"). *Enforced by:* VIDEO_RULES
  W24; each exercise's `FACT_CHECK_docs.md`. [global]
- **R359 A word the voice could say two ways gets a spoken spelling.** "The visuals read No data to display" is "reed"; David
  flagged Andrew's reading of it. The pronunciation file gives the line a spelling only one way can be read ("reed"), for Andrew and the
  clone alike, and the place goes to David to check by ear (a transcript can't prove it). The same for any word of two
  sounds: read, lead, live, close, record, present. *David, 2026-11-02, on the Row Level review* (03:15: "Maybe it's the
  visuals read, such as the noun read, that thing that grows by ponds, R-E-E-D, something to make sure that that is
  pronounced correctly ... Whatever needs to be done in 11 labs to ensure good voicing there"). *Enforced by:* VIDEO_RULES
  W25; each exercise's `pronunciation.json`. [global]
- **R360 A mark that ties two parts of a formula together grows from the first to the second.** Where a line names a part
  and then what it works with (a delimiter, then the position that picks a piece), the first part gets a small mark, and a
  second mark is drawn from the same corner to take in both as the second is named, so the box reads as stretching across.
  *David, 2026-11-02, on the Row Level review* (02:20: "draw a small rectangle around the dash and then expand that
  rectangle to the number two"). *Enforced by:* VIDEO_RULES P15; the steps' marks (a mark released at the next, then one
  from its corner). [global]
- **R361 A video covers its exercise's extra credit as a short last part, showing the goal, not the steps.** After the main
  exercise, an "Extra credit" chapter card and a few lines: each task said as the manual sets it, the finished result shown
  (pictures of the product, made off camera, or the screen with what gives the answer away kept out), the manual's hints
  said with it, and what to notice pointed out. Never a step-by-step walk: the viewer builds it. *David, 2026-11-02, on the
  Row Level review* (06:21 and on, 24:39 to 28:14 on his recording: "let's do a couple of extra credit activities ... don't show the user step-by-step how
  to do the extra credit ... maybe just show the visual itself like is here in the book and just say, hey, this is what we're
  trying to do ... and give the hints like right there"; of task 3, "I do think that it should be pointed out"). *Enforced
  by:* VIDEO_RULES W26; the brief (the manual's Extra Credit is in scope). [global]
- **R362 The opening's richer art is reused where its idea fits, with the video's own values.** Before anything new is made,
  the earlier videos' opening pieces are looked through: Row vs Aggregate's panel of rows worked one at a time and
  PostgreSQL's database rolling in suit Row Level's "runs once for every row" and "lives in the dataset". A reused piece shows
  this video's data (here, each row's date giving its month), not the earlier one's. *David, 2026-11-02, on the Row Level
  review* (00:12 to 00:17: "They should be better, higher quality. I think that some of them can be reused ... something
  demonstrating row level, which would be appropriate here"; "a data set that comes rolling in ... We could use that same
  video there"). He placed the database in Row vs Aggregate; it's PostgreSQL's (R331). *Enforced by:* VIDEO_RULES G22; the
  avatar steps file's `stage.quick.asides`. [house]
- **R363 The "Avatar David" label flashes again in the outro, in the same place.** On the line that names David ("consider
  bringing David in"), the label pulses on his shirt as it did in the intro, once the subscribe animation has left the shirt (its
  pill crosses it), and is gone before the web address writes on.
  Adds to R332. *David, 2026-11-02, on the Row Level review* (06:38: "even as it says, consider bringing David in, go ahead
  and flash avatar David across the avatar's chest at that point ... I just want to remind people that is avatar David ... at
  the beginning of the video, we've flashed avatar David. And at the end of the video, we also flash avatar David over the
  same place"). *Enforced by:* VIDEO_RULES G23; the avatar steps file's `stage.quick.outro_asides`, `stage.outro_label`. [house]
- **R364 Row Level's round 1 calls.** The lines reworded as he said them: 01:58 "The flight_date field is already set to a
  data type of date", "the function formatDate", "the function toString just ensures the result is set to a data type of
  text", with his added sentence that some earlier versions of Quick Sight needed toString (his claim, not in the user guide:
  he may reword it), "the function split breaks that text at each dash"; the 2 kept as the user guide has it (R358); 02:36
  "Scalar means one row at a time. This means that aggregating functions such as sum and average are not available for
  calculated columns."; 05:07 "Include this date is already checked, which is what we want." with the rest of that
  explanation kept ("No, that explanation is fine"); 03:15's "read" spoken "reed" (R359). The dash's mark grows to the 2
  (R360). The extra credit is the manual's three tasks (R361; the manual's "See example below" becomes "See example", his
  edit to make). The opening reuses the rows panel and the database (R362). The label in the outro (R363). "Each box is one
  step" (01:16) and the name-and-formula shot at 01:57 stay ("That's fine"; "this is great"). His 03:55 "What happened
  there? Something looks strange" isn't specific: on frames, the sheet tab's box showed "w Level" as the name was typed
  (corrected with the name whole, R173), and the camera pulled back from 2.9x to the whole page in about 0.4 s at 03:44,
  which R357's closer resting zoom replaces. *David, 2026-11-02* (the spoken review,
  `research/reviews/rowlevel_round1/david_r1/transcript.txt`; `DAVID_NOTES_r1.md` beside it). *Enforced by:*
  `exercises/qs1_section_c_rowlevel/make_steps.py`, `make_overlays.py`, `pronunciation.json`, `avatar_qs1crowlevel.json`.
  [video: qs1_section_c_rowlevel]
- **R365 Row Level's round 2 stays in Andrew's voice; no ElevenLabs in the next session.** *David, 2026-11-02* ("I do not want
  to record via 11 labs in the next session. I think we've got plenty of other work that needs to happen on this video").
  [approval]
- **R366 A round's fixes are checked on short renders of what changed; the whole video renders once, when they pass.** Every
  check that needs no render (the overlays' placement and timing, the plan's camera and captions) runs straight after the plan,
  before anything renders. Then only the spans the round changed render, each with about 2 s before and after, and are checked
  on their frames. The full layers and final render last, once. Row Level's round 2 showed the cost: each round took about 42
  minutes (layers 11.5, the final 20), and six rounds stopped at overlay checks after 16 to 21 minutes of rendering each,
  about 110 minutes spent before checks that needed only the plan. The first part is built (2026-11-02, `overlay_review.py
  precheck`: it reproduces five of those six stops in about a minute each); the span render isn't. *David, 2026-11-02*
  ("if there are 3 sections in a video that need to be adjusted, shouldn't we render out each section with appropriate
  lead/lag time, check the results, and then rerender everything? ... Our we rerendering the whole video when we could be
  rerendering parts of the video for checking?"). *Enforced by:* `CREATE_A_VIDEO.md`'s stage 7 and rounds; the overlay
  round's checks from the plan built 2026-11-02: `tools/overlay_review.py precheck` (what `cards`, `check` and stage 8's
  overlay checks would stop on, before the layers; `tests/test_overlay_precheck_r366.py`); built 2026-11-04: the
  precheck's stage step (`--avatar`, stage.precheck_quick: the avatar stage's stops that need no placement or render;
  `tests/test_stage_precheck_r366.py`) and the span render (`python -m pipeline.edit.span_render`, with
  pipeline.edit.spans finding what changed; `tests/test_spans_r366.py`, `tests/test_span_render_r366.py`; proved on
  Conditional Formatting r10 -> r11, `research/pipeline_r366/part2/prove_r10_r11/prove.json`, and end to end on Row vs
  Aggregate, `research/pipeline_r366/part2/e2e_rowagg_pass/`). Amended by R434 (2026-11-04): a passing span preview is
  the round's MP4, and the full final renders only when the video is about to be published. [global]
- **R367 Connect to PostgreSQL is complete.** `final_remotion_r12` (8:17, HeyGen: Avatar IV on the intro and outro, Avatar III in
  the ovals) passes as it is; publishing is his call, as for Section B's other three. *David, 2026-11-02* ("Let's mark this as
  complete."). [approval]
- **R368 A picture of a screen shown in the screen's place dims the screen behind it.** When a screenshot stands in for
  the recording (Quick Sight's own chart or menu on a card over the take's frame), everything around the card is dimmed
  as the highlighter dims (R142: black at 0.42), fading in and out with the card, so the eye goes to the picture and
  doesn't read the stale screen around it. A small picture inside a dark panel with the gold border (a callout, a chip)
  leaves the screen as it is. *David, 2026-11-02, on the Row Level round 2 review* (06:38: "when the stacked barchart
  screenshot shows up, the rest of the screen should be dimmed. This should be a rule. When displaying a screenshot
  instead of the underlying screenvideo, the screenvideo should be dimmed. I suppose if we had a small screenshot inside
  an overlay that has the dark brown background with the gold border, we would not dim out the screenvideo. 7:09 is
  another example"). *Enforced by:* VIDEO_RULES G24; the Aside card's `dim` (`remotion/src/overlays/Aside.tsx`, tokens
  `color.dim`, `color.dimOpacity`); `overlay_review.py check` counts the dim as see-through and measures the card with
  it taken out (`undim`), and `pipeline.edit.pip` places the oval by what the card draws, not its dim (`dim_floor`; Fable's
  R108 review found the dim sent the oval voice-only under every card); `tests/test_r368_r374.py`. Nothing yet checks that a
  screenshot card has it: the overlay manifest sets it. [global]
- **R369 A picture stays up while the narration is about it; the one that answers it replaces it.** A picture shown for
  a problem (the goal chart with its months out of order) stays through every line about that problem, its hint
  included, and the picture of the fix pops up over it on the line that shows the fix, with no stretch of the stale
  screen between. *David, 2026-11-02, on the Row Level round 2 review* (6:47: "the screenshot disappears. However, we're
  still talking about the sorting problem. This is confusing. I think the confusion goes away if we continue to keep the
  screenshot on the screen. Of course, at 7:03, the fixed version of the screenshot should pop up"). *Enforced by:*
  VIDEO_RULES G25; the overlay manifest's `until_line` and `until_word` (Row Level's RL18 holds to "Then" in p4.04, as
  RL20 comes in). [global]
- **R370 A line says what it's doing in a full sentence, and a list of examples says it isn't the whole list.** A turn
  to a new point is a sentence ("Let's make one more point before closing this video."), not a clipped fragment ("One
  more."); a few examples from a longer set end in "etc." (spoken "et cetera"), so the viewer doesn't take them as all
  there is. *David, 2026-11-02, on the Row Level round 2 review* (6:45: 'let's say, "April, August, December, etc."';
  7:06: 'the text reads "One more". Let's change that to, "Let's make one more point before closing this video."').
  *Enforced by:* VIDEO_RULES W27; the script's review. [global]
- **R371 Row Level's round 2 calls.** The four extra-credit screenshots dim the screen (R368); the goal chart stays from
  "Here's the goal" until the fixed chart pops up on "Then the months run from January to December" (R369); "April,
  August, December, etc., rather than in calendar order" and "Let's make one more point before closing this video." (R370;
  "etc." spoken "et cetera" in the pronunciation file). His times are on `final_remotion_r16` (8:15); his message named
  `final_remotion_r8`, round 1, which ends at 6:54. *David, 2026-11-02* (his written notes;
  `research/reviews/rowlevel_round2/DAVID_NOTES_r2.md`). *Enforced by:* `exercises/qs1_section_c_rowlevel/make_steps.py`,
  `make_overlays.py`, `pronunciation.json`. [video: qs1_section_c_rowlevel]
- **R372 A mark on what an action just put on screen waits until it has landed and held about a second.** A drag, a drop
  or a click that adds something (a field in a well, a new column) finishes, and the result sits still for about 1 to
  1.5 s, before a mark is drawn on it; the mark's approach starts only after the action's move has ended. Where the line
  is too short for that, the action starts earlier, during the line before, and the mark stays. Carries R291's "the
  pointer moves earlier" from a click's circle to any action's result; R352 (the drawn pointer never jumps) still holds
  between the action and the mark. *David, 2026-11-02, on the Table Calculations review* (01:35 to 01:37: "there needs to
  be a little bit of pause between dragging it over and actually drawing that rectangle. Otherwise, it looks like there's
  kind of a jump"; "when we're saying three more copies of flights right around 133, even now we can already be moving the
  cursor over to flights, clicking on it, dragging it. And in that way, when at 136, we start to draw the rectangle, it
  actually will have already been there for a second or a second and a half"; "So I don't think that means anything needs
  to be shot. The only editing that would need to happen is the cursor would just need to move sooner"; his 10:37: "when a
  movement has been made on the screen, there needs to be a little bit of a pause before drawing some sort of object on top
  of the object that was put on the screen"). On frames the drawn pointer leapt about 160 px in one frame at 01:36.25, and
  the box began before the drop landed (01:36.47). *Enforced by:* VIDEO_RULES P16; the exercise's steps (an earlier
  `during` for the action). Not built: a check that stops a mark whose approach starts before the move it follows has
  ended, or that is drawn less than about 1 s after a drop. [global]
- **R373 Copies of one field on screen are named "the first (second ...) instance of <field>".** Where the same field is
  on screen more than once (four columns all headed flights), a line names a copy as "the second instance of flights",
  never "the second flights". *David, 2026-11-02, on the Table Calculations review* (02:08: "in the value well, values well
  on the second instance of flights instead of just the second flights"; he names them so all through the review).
  *Enforced by:* VIDEO_RULES W28; the script's review. [global]
- **R374 In a repeat, each choice plays at real speed and is said briefly; only travel may play fast.** A repeat's clicks,
  menu picks and settings play at 1x, each named in a short line without the explanation and without marks, so the
  viewer sees the choice made; only the pointer's travel between choices plays faster. Amends R304's 4x for the rest:
  that speed-up stays for travel and waits, not for choices (Table Calculations' repeats showed a whole menu pick in
  about 0.6 s). R292 and R341 (briefer the second time) stand. *David, 2026-11-02, on the Table Calculations review*
  (03:10 to 03:16: "at 3.10, we're really accelerating this. And I know we're repeating this, but I think that that's so
  fast that the user's not actually going to be able to see this"; "We are going to need to do it in real time and even
  say what we're doing, but not go into detail ... We don't have to draw anything around it, but we do need to at least
  mention it so that the user understands and has time to see what we're doing. And the same thing should be true for
  the fourth instance"; "If a mouse is simply being moved from one point to another point, that's less of an issue ...
  But if certain choices are being made, like clicks and drill downs, the end user needs more time"). Whether a repeat's
  drags count as choices is open: his "And then we can just drag the other two over" (01:37.8, played at 4x) reads as
  keeping them fast; Claude's reading, to confirm with him. *Enforced by:* VIDEO_RULES T10 (amends T9); a step's `repeat_choice`
  (the id of the earlier step that showed the choice marked; `plan.added_marks_guard` checks it, and lets that step's
  `not_pointed` name its own click target; `tests/test_r368_r374.py`). Not built in `pipeline.repeats`' speed-up, which
  still plays a repeat group's choices at 4x: until it is, each choice in a repeat is its own step at 1x. [global]
- **R375 Table Calculations' round 1 calls.** The opening's flat "123" icon gives way to reused richer art with this video's
  numbers (R362); the camera rests at 2.2x (R357), the overlays placed again from the new plan; the drag at 01:35 starts
  during "We want three more copies of flights" so the drop has landed before its box is drawn (R372, no retake); every
  ordinal that names a copy of flights becomes "instance" (R373); the two repeats' menu picks (02:21, 03:11) play at 1x
  with short lines and no marks (R374). Kept, as he said: the box on flights at 01:25, the first table calculation's full
  walk-through (02:50 to 03:04), the third instance's Group down at 03:25, and everything from 03:05 to the end. *David,
  2026-11-02* (the spoken review, `research/reviews/tablecalcs_round1/david_r1/`; `DAVID_NOTES_r1.md` beside it; his
  19:02: "create a rule or rules and adjust any current rules as necessary based on what I've said"). *Enforced by:*
  `exercises/qs1_section_c_tablecalcs/make_steps.py`, `make_overlays.py`, `edit_settings.json`.
  [video: qs1_section_c_tablecalcs]
- **R376 A picture of a screen gets the marks the screen would.** On a card showing Quick Sight's own screen, what the line
  tells the viewer to open gets an arrow and what it names gets a box, drawn on the picture in the edit's own mark look (the
  orange drawn marks, as at the 2.2x rest) on their words, one at a time. Replaces round 2's "a mark can't sit on a picture
  card". *David, 2026-11-02, on Row Level round 3* (7:14 and 7:19: "an arrow should point to the three dot menu"; 7:23: "we
  should have rectangle built around 'Remove'"). *Enforced by:* VIDEO_RULES P17; the Aside card's items' `mark`
  (`remotion/src/overlays/Aside.tsx`, an arrow or a box in frame px, `until` to release it). [global]
- **R377 A picture stays up a second or two past its line, long enough to take in.** A picture that answers what was just
  said (the fixed chart) stays into the next line's first words, not only to the end of its own sentence. *David, 2026-11-02,
  on Row Level round 3* (7:04: "The popup for another 1 - 2 seconds to give the viewer sufficient time to see it").
  *Enforced by:* VIDEO_RULES G26; the overlay manifest's `until_line` and `until_word`. [global]
- **R378 Row Level goes to the clone and HeyGen.** Round 3's notes (R376, R377) built in the clone's voice (ElevenLabs, R260)
  with HeyGen's avatar (R347's engines: Avatar IV on the intro and outro, Avatar III in the ovals). Ends R365's "stays in
  Andrew's voice". R242 and R347 stand: the badges are read free first and the balance before spending. *David, 2026-11-02*
  ("Please make those changes and also send out to 11labs and Heygen."). [approval]
- **R379 Row vs Aggregate Level Calculations is complete.** `final_remotion_r12` (8:59, the clone, HeyGen: Avatar IV on the
  intro and outro, Avatar III in the ovals) passes as it is; publishing is his call. *David, 2026-11-02* ("I have reviewed and
  approve ...qs1crowagg_20261030_full_take01\final_remotion_r12\..."). [approval]
- **R380 The openings' art may be made with Blender, Abacus or Remotion.** For the Section C videos' intros, Claude may use the
  local Blender, the Abacus.ai account (its credits) or Remotion to make richer pop-ups, with "a little more excitement"; it
  lifts R356's "no paid call" for the openings. R362 comes first (reuse what fits, with the video's values), and R318's
  brainstorm with David and CATALOG's record of each paid run stand. He set no credit cap: each paid run's cost goes to him
  first, as for any spend. *David, 2026-11-02, on the Level-Aware review* (his 01:01 to 02:08: "You're welcome to use the local
  instance of Blender or to use the abacus .ai account. Make sure that rules say that you do have permission to use those items
  to make overlays for these intros"; 03:19: "be sure that the rules include that you are able to access Blender, abacus .ai, or
  use remotion to make better overlay videos"). [approval]
- **R381 Another way to a result already taught says what it can do that the earlier way can't,** briefly in the intro and again
  where the result shows (Level-Aware against Table Calculations: the level named whatever the visual shows). Checked against the
  user guide first (R358): his "table calculations only work for pivot tables" holds for the field menu's Add table calculation
  (`amazon-quicksuite-user.txt` lines 108742 to 108754) but not for the functions in a calculated field (percentOfTotal, 80099 to
  80156); the wording goes to him with those lines. *David, 2026-11-02, on the Level-Aware review* (05:05: "this is where we need
  to stress how this differs from a table calculation ... I think it should also be made at least briefly here in the
  beginning"). *Enforced by:* VIDEO_RULES W29; the script's review. [global]
- **R382 A question the narration asks itself is voiced as a question,** stressed, with a beat longer than a sentence's pause
  before its answer ("Why min? ..."); the place goes to David to check by ear. *David, 2026-11-02, on the Level-Aware review*
  (02:42: "Make sure that 11 Labs knows to kind of stress that. Why min? With a question kind of sound, just a little bit of
  space before we go into the next sentence"). *Enforced by:* VIDEO_RULES W30; the spoken text (a held pause). [global]
- **R383 A function or field name that starts a sentence gets a short pause after it** in the spoken text ("sumOver - adds up
  ..."), so it isn't run into the verb; checked by ear. *David, 2026-11-02, on the Level-Aware review* (05:21: "there's no space
  between the word sumover and then adds ... there should be a bit of a pause"). Measured: no gap at 01:34 or 05:21.
  *Enforced by:* VIDEO_RULES W31; the spoken text (the voice's label pause). [global]
- **R384 Level-Aware's round 1 calls.** The opening's "level" pop-up is Row vs Aggregate's rows panel with this video's totals
  (All 37,610,715, East 14,024,932; R362, R380); "Why min? ..." with his added sentence on max or average (R382); "Once again,
  I'll click to create a calculated field." (02:55); "The last calculated field is called ..." (03:01); "the same formula that
  we used in the previous calculation ... We'll discuss how we'll use these calculations differently as we continue." (03:04,
  "deploy" said as "use"); the repeat at 03:31 at real speed (R374); "There's our table." (04:04); "sum over - adds" (R383); the
  2.2x camera (R357). His pivot-table point (00:17, 05:05) waits for him with the user guide's lines (R381, R358), as does the
  second pop-up's art. *David, 2026-11-02* (the spoken review, `research/reviews/lac_round1/david_r1/`; `DAVID_NOTES_r1.md`
  beside it). *Enforced by:* `exercises/qs1_section_c_lac/make_steps.py`, `pronunciation.json`, `avatar_qs1clac.json`,
  `edit_settings.json`. [video: qs1_section_c_lac]
- **R385 Ideas for richer art go to David as small separate videos.** Whenever an opening's art (or any new piece) could be
  richer, Claude makes its ideas with Blender, Abacus and Remotion as short clips, one per idea, each its own file, and
  sends them for him to pick or direct before the round's art is built. Amends R318's brainstorm (videos, not descriptions)
  and R380; R362's reuse still comes first, and an Abacus idea's cost goes to him first (R380: no cap set). *David,
  2026-11-02, on Level-Aware round 2* (00:12: "make a rule that you will always deliver your ideas for richer art using
  Blender, Abacus, and Remotion. Create small separate videos showing these ideas so that I can choose or direct as
  desired"). *Enforced by:* VIDEO_RULES G22 (his pick, before the art is built). [global]
- **R386 A review file runs in the video's time order.** David's notes, the decisions and the known items are listed by
  their time in the video Claude made, never by when he said them in his review recording (his round-trips back to an
  earlier time land in their place). *David, 2026-11-02, on Level-Aware round 2* (his 04:23: "Please give me your comment in
  chronological order where chronological is defined, not by the time I say a comment within a review video, but by the
  time in the actual video that you create"; round 2's file had put 01:34 seventh). *Enforced by:* CREATE_A_VIDEO section
  12 (the review file and the notes file). [global]
- **R387 A repeat's brief lines are still whole sentences.** R374's "said briefly" means short, not fragments: "And
  similarly, on flights_%_per_region, I'll click the three dots." then "Under Show as, I'll choose Percent.", never "the
  three dots, / Show as, / and Percent." Amends R374. *David, 2026-11-02* (Level-Aware round 2, 03:44: "instead of the three
  dots, it should be I'll click the three dots ... Then we could say the same thing right here"; Table Calculations round 2,
  02:25 and 03:24: "not sentence fragments. And similarly, I'll click on the three dots for the third instance ... and choose
  Add table calculation"). *Enforced by:* VIDEO_RULES T10; the script's review. [global]
- **R388 Level-Aware's round 2 calls.** Passed by his ear or eye: "Why min?" (02:42, R382), 02:59, 03:03, 03:07 ("use" stays),
  04:16, the sumOver pause at 01:34 (R383), the 2.2x camera, the outro. Changed: 01:56 "I'll click to add another calculated
  field."; 02:25 "For the third, I'll add another calculated field" and "and I'll name it flights_%_overall." (no
  "and the panel's ready"; the name said without "underscore", as it already is); the repeat at 03:41 in whole sentences
  (R387); in the clone, "sumOver" said as one word stressed on "sum", both places (his ear picks from a short test). The
  second pop-up's art comes as idea videos (R385). His pivot-table point (R381): his Quick Sight test showed only a pivot
  table's field menu offers Add table calculation; the wording, his unqualified "table calculations only work in pivot
  tables" or limited to the field menu's, waits for his answer (`research/reviews/lac_round2/DAVID_NOTES_r2.md`, question
  1), as do the script's approval (the clone and HeyGen) and an Abacus cap. *David, 2026-11-02* (the spoken review,
  `research/reviews/lac_round2/david_r2/`; `DAVID_NOTES_r2.md` beside it). *Enforced by:*
  `exercises/qs1_section_c_lac/make_steps.py`, `pronunciation.json`, `avatar_qs1clac.json`. [video: qs1_section_c_lac]
- **R389 Every present-tense "read" is spoken "reed".** Wherever a script says "read" in the present tense ("Let's read
  Florida's row", "the visuals read ..."), its spoken text spells it "reed", for every voice, before the line is voiced: not
  only after a voice has said it wrong. The captions keep "read"; a past-tense "read" (rhyming with "red") keeps its spelling.
  Widens R359 (which was applied only where a voice had misread it). Applied 2026-11-02: Table Calculations' "Let's read
  Florida's row" and Level-Aware's "Now read Florida's row", beside Row Level's "the visuals read". *David, 2026-11-02*
  ("Please make a rule about the word read. When needed, we should use reed to ensure correct pronunciation."). *Enforced
  by:* VIDEO_RULES W25; each exercise's `pronunciation.json`; the script's review lists every bare "read" in `lines.json`.
  [global]
- **R390 Level-Aware's pivot-table wording, and the idea videos' cap.** The intro says "And unlike the table calculations you
  add from a field's menu, which only work in pivot tables, they work in any visual." (R381's point, limited to what his demo
  and the user guide show: a table calculation function in a calculated field works in other visuals too, which he agreed);
  05:09 says it's a plain table without dest_region, so a table calculation couldn't give each state's share of its region
  there, and these fields can. The art idea videos (R385) may spend up to 1,000 Abacus credits a video: pictures (68 to 149
  credits each, animated in Remotion or Blender); an Abacus video clip (about 1,000 on its own) only on his word. The
  script's approval (the clone and HeyGen) is still open. *David, 2026-11-02* ("Yes, you can add a table calc function to
  other viz types. Your altered wording is good."; "is 1000 credits reasonable?", Claude: yes, for pictures). *Enforced
  by:* `exercises/qs1_section_c_lac/make_steps.py`; CATALOG's ledger. [video: qs1_section_c_lac]
- **R391 Table Calculations' pop-up and round 3.** The opening's "table" pop-up is the clip of the video's own drill-down,
  version A (a fixed crop of the dots, the menu and the submenu; OpeningArt's `screen_clip`). His 02:25 sentence says "the
  third instance of flights". With the pop-up test passed, round 3 goes ahead as his round 2 notes and the handoff set
  out: the pop-up, the repeats' whole sentences (R387), the pause after "Calculate as", "reed" (R389), in the clone with
  HeyGen; HeyGen's badges go to him before anything is spent (R242). *David, 2026-11-02* (on `popup_test_A.mp4`: "This
  is fine."; "Let's say 'the third instance of flights'"). *Enforced by:*
  `exercises/qs1_section_c_tablecalcs/make_steps.py`, `avatar_qs1ctablecalcs.json` (quick.asides). [video:
  qs1_section_c_tablecalcs]
- **R392 Row Level Calculations is complete.** `final_remotion_r21` (8:08, the clone, HeyGen: Avatar IV on the intro and
  outro, Avatar III in the ovals) passes as it is; publishing is his call. Read as settling round 4's open items as built:
  the outro label's two pulses (decision 1, a), and round 2's split wording, its toString clause and "the visuals reed".
  *David, 2026-11-02, night* ("...qs1crowlevel_20261101_full_take01\final_remotion_r21\... is approved."; he first asked whether
  the outro is Avatar IV: it is, by the studio's Motion Engine, the driver's engine check and the 19-credit badge).
  [approval]
- **R393 Conditional Formatting: Background's overnight draft goes on to the clone and HeyGen.** The draft that R356's
  process began (Andrew, the still, nothing paid) goes as far as it can tonight: the clone's voice (ElevenLabs, R260), HeyGen's
  avatar (R347's engines), and the opening's idea videos (R385). R242 and R347 stand: HeyGen's badges are read free and their
  total goes to him before anything is spent, unless he sets a cap; R380's Abacus spend still needs a cap (none set). *David,
  2026-11-02, night, to the overnight session* ("Please continue as far as you can including 11labs, heygen, and also the
  videos for the opening."); on HeyGen's plan of 49 credits (`research/reviews/cfbg_round1/HEYGEN_PLAN_r1.md`), 2026-11-03,
  00:15: "Go". [approval]
- **R394 The Redshift intro's two pop-ups become art: the Abacus cloud for the weather, a flying plane for the flights.**
  At 00:11 of Join Using Redshift (`final_remotion_r4b`), the flat plane and cloud icons give way to the stage's
  `cloud_storm` (the Abacus cloud of R318 and R331, out of PostgreSQL since R337) and a plane flying, made through
  OpenRouter on a video model that suits it. David sees the plane before it goes into the video. This answers R146 for
  this asset. *David, 2026-11-03* ("~00:11 - Use our Abacus cloud animation for the weather. Create a plane flying for the
  plane. Use Openrouter please and an appropriate video engine there. Let me see the plane before we put it in the
  video."). Made: one Veo 3.1 Fast clip ($0.80) and its preview with the cloud,
  `research/overlay_build/qs1bredshift/plane_r1/`. [approval]
- **R395 Redshift built again with the plane, the snow cloud, the label and "bringing David in"; Athena's opening
  ideas.** Redshift's passed final (`final_remotion_r4b`) is rebuilt with: the plane as previewed (accepted) and the
  Abacus cloud snowing (the rain swapped for snow, the bolt dropped: `cloud_snow`); the logo's music fading to silence
  (R321, which r4b predates); the "Avatar David" label flashing in the intro and again in the outro (R332, R363); and the
  outro saying "consider bringing David in": its closing sentences taken from another video's HeyGen outro, voice and
  picture, spliced in the pause before "If you enjoyed this video" with a cross-dissolve during the avatar's move to
  full frame (`pipeline.edit.graft_outro`). A HeyGen render is allowed, but only after telling David. Athena
  (`final_remotion_r3`): idea videos for the opening (at about 00:11 a file folder with documents flying into it, then
  the Athena logo fading in on the right), shown to him before anything goes in; its label and outro as Redshift's.
  *David, 2026-11-03* ("Please use the plane and cloud. Please adjust the fade on the outro music so that it fades to
  nothing instead of getting cut off. Please do the blinking for 'Avitar David' at the beginning and at the end and,
  important, can we utilize the 'bring David in' instead of 'bring me in?' I think we might be able to use one of the
  other outros for this purpose ... if we need to make a call to heygen, that's possible but let me know before doing
  so"; "Sure, I like your idea of swapping the rain for the snow and dropping the bolt"). [approval]
  **Athena's picks** (`research/overlay_build/qs1bathena/intro_ideas_r1/IDEAS_r1.md`): the folder with the files flying
  in from idea B (OpeningArt `folder_files`), and the Athena logo whole on its white card from idea A (`logo_card`), not
  keyed: the keyed one is hard to read over the window. He takes the trademark risk (AWS's guidelines, Section 13, allow
  the name in plain text only). *David, 2026-11-03* ("Idea A - Let's use the Athena since it has the white background
  whereas the other Athena logo is hard to see with the transparent background. Idea B - Let's use the folder/files
  animation from this idea. I'll accept the legal risks.").
- **R396 Upload Files to S3's opening: the drawn folder, and the quill writing on its own.** S3's passed final
  (`final_remotion_r5`) is built again (`final_remotion_r6`) with idea B of
  `research/overlay_build/qs1bs3/intro_ideas_r1/IDEAS_r1.md`:
  - on the left, the flat folder with four documents dropping in on "one per day or one per site" (`folder_files`);
  - on the right, the flat scroll with its script writing on, **the quill alone, with no hand**.

  The sounds:
  - a soft whoosh for each sheet;
  - a quiet scratch made from filtered noise while the nib is down (free).

  The label in the intro and the outro, the music's fade and "bringing David in" go in as Redshift's (R395). The donor
  is Row Level: he named none, and it was Claude's pick because it needs no gain. Nothing is paid for and there is no
  HeyGen render. This is the second time he has picked the drawn version over Blender's (Athena's folder, R395). Read as
  the whole of preview B, with the whooshes beside the scratch; the review file says so. *David, 2026-11-03*
  ("PREVIEW_B_drawn_r1.mp4 - I think this will be fine if we lose the hand. In other words, jsut have the feather
  writing."; on the sounds: "Sounds good. I'd like the quiet scratch."). [approval]
- **R397 Section A gets today's opening and outro, and keeps its passed body.** Build an Interactive Dashboard
  (<UNLISTED_VIDEO_URL>, R266) keeps its master's body frame for frame. Two spans are rendered again:
  - **00:00 to 00:17.55**, joined to the master where no caption is on screen. It gets the Copper Tide banner flying in,
    the "Avatar David" label, and idea 2's pop-ups from
    `research/overlay_build/qs1a_open/intro_ideas_r1/IDEAS_r1.md`: the line chart tilted flat with the green arrow at
    its front, and Quick Sight's chips `Abc flight_date` and `Abc dest_state` ≠ a trend and a map.
  - **The outro.** It gets the label, the music fading to silence (R321), and "bringing David in", spliced from Row
    Level's outro **across the voice models**. Section A's outro is multilingual v2 and Row Level's is v4, so
    `graft_outro` refuses it by default; he passed the splice by ear (`AUDIO_TEST_A_outro_grafted_v2_to_v4.wav`).

  A new upload means a new link: ask him whether the old one matters before any upload. Nothing is paid for and there
  is no HeyGen render. *David, 2026-11-03* ("PREVIEW_2_tilt_chips_r1.mp4 - I prefer this one."; on "[replace] only the
  first 17.5 seconds and the outro": "I agree."; "AUDIO_TEST_A_outro_grafted_v2_to_v4.wav is fine."). [approval]
- **R398 Join Using Redshift and Connect to Athena are complete.** Redshift's `final_remotion_r5` (12:31.5) and
  Athena's `final_remotion_r4` (15:05.6) pass, with R395's changes: the plane and the snowing cloud, the folder and the
  logo card, the label in the intro and the outro, the music fading to silence, and the outros saying "bringing David
  in", spliced from Conditional Formatting's and Row Level's. The splices pass as they are: no HeyGen render. Publishing
  is David's call. *David, 2026-11-03* (Redshift's r5: "Looks great."; Athena's r4: "This is acceptable."). [approval]
- **R399 Table Calculations round 3: HeyGen goes ahead at 70 credits.** The plan's seven renders (`research/reviews/
  tablecalcs_round3/HEYGEN_PLAN_r3.md`: Avatar IV on the intro and outro, Avatar III in the five ovals), untrimmed, so the
  ovals keep their dissolve handles. Each live badge is still read before Submit, and a badge over the plan stops the
  submit and goes back to him. Then the final, its checks and the review file. *David, 2026-11-03* ("Let's go on Table
  Calcs."). [approval] [video: qs1_section_c_tablecalcs]
- **R400 S3's and Section A's builds go ahead; Section A's old link doesn't matter.** S3's `final_remotion_r6` and Section
  A's rebuild B go ahead as R396, R397 and the handoff set them out. The published unlisted Section A
  (<UNLISTED_VIDEO_URL>) is in no course material and nobody needs its link: it can be deleted once the new upload is
  up. The new upload is still private and still goes up only on his word. *David, 2026-11-03* (on the old link: "It can
  be deleted. It is of no importance."; on S3's r6 and Section A's rebuild: "I agree"). [approval]
- **R401 Upload Files to S3's round 6 and Section A's rebuild B are good to publish.** S3's `final_remotion_r6` (10:45)
  and Build an Interactive Dashboard's rebuild B (`rebuild_r1`, 17:26) pass as built to R396, R397 and R400. Read, as
  R392 was, as passing each review file's open items as built: S3's two readings (the drawn folder too; the whooshes
  beside the scratch), the splice at 10:23.5, the quill's pace and the sounds' levels; Section A's splice across the voice
  models at 17:04.4 and its two pops. "Good to publish" is read as his word for the uploads R400 waits on: each goes up
  private with `pipeline.publish.youtube` (R5; the synthetic-content flag and R334's description line), and the public
  release is his, by hand. Section A's old unlisted video (<UNLISTED_VIDEO_URL>) can be deleted once the new upload is
  up (R400); whether the new one goes unlisted, as R5's exception set the old one, is his to say. Recorded by a session
  in AI-IDE Projects; nothing uploaded. *David, 2026-11-03, about 16:20* (on S3's
  `runs\qs1bs3_20261027_full_take01\final_remotion_r6\...`: "This is good to publish."; on Section A's
  `runs\qs1a_20261014_full_take01\rebuild_r1\...`: "This is good to publish."). [approval]
- **R402 Table Calculations is complete and good to publish.** `final_remotion_r11` (5:36.7, the clone, HeyGen: Avatar
  IV on the intro and outro, Avatar III in the five ovals; R399) passes as it is. Read, as R392 was, as settling round
  3's open items as built: the repeated drags at 01:35 stay at 4x (decision 1), the small click at 03:33.3 stays (no
  re-voice), the outro label's two pulses (05:23.2). Its upload goes as R401's: private, with the flag and R334's line;
  the public release is his. Recorded by a session in AI-IDE Projects; nothing uploaded. *David, 2026-11-03, about
  16:20* (on `research\reviews\tablecalcs_round3\REVIEW_r3.md`, the video `final_remotion_r11`: "This is good to
  publish."). [approval] [video: qs1_section_c_tablecalcs]
- **R403 Level-Aware's "any visual" pop-up: idea 1's pivot table, then idea 3's Blender charts.** Of the four idea videos
  (`research/overlay_build/qs1clac/brainstorm_r1/IDEAS_r1.md`, R385), the pop-up shows idea 1's pivot table with its
  padlock on "pivot tables", followed by idea 3's Blender charts rising on "any visual". A draft joining the two clips
  with a plain cut (`ideas_r1/IDEA_1_3_combined_r1.mp4`) goes to him before the art is built into the video (R385, G22);
  the cut point and the transition are his to change (the IDEAS file lists them). The script's approval (the clone and
  HeyGen) is still open. *David, 2026-11-03, about 16:20* ("Can we combine ...\IDEA_1_opens_r1.mp4 and
  ...\IDEA_3_blender_r1.mp4 such that the 'Pivot Table' graphic displays followed by the blender visuals?").
  [video: qs1_section_c_lac]
- **R404 A replaced video's old upload goes when its replacement is up, even while the new one is private.** A passed
  video's new upload goes up private (R5) and stays private for David to release by hand; the old upload it replaces is
  deleted as soon as the new one is up, without waiting for his release. Section A's (<UNLISTED_VIDEO_URL>, R400) is the
  first. Each thread's own files may be committed (only that thread's paths), finished or not. *David, 2026-11-03,
  about 21:05* ("My ruling is stay private."; "Delete at upload."; "Yes you can commit each thread's own files.").
  [global] [approval]
- **R405 Level-Aware round 3 goes ahead: the pop-up as drafted, the script approved, the clone, the still avatar.** The
  draft joining idea 1's pivot table and idea 3's Blender charts (`ideas_r1/IDEA_1_3_combined_r1.mp4`, R403) passes as it
  is: the plain cut at 00:08.43, the padlock opening and the charts' size as drafted. The script is approved for the
  clone: round 3 is voiced in ElevenLabs and built with the round 2 notes (R388, R390). HeyGen waits: the still avatar
  stands in at every stay, and HeyGen's renders and their credits go to him only after he passes the round. *David,
  2026-11-03, about 21:00 to 21:05* ("...IDEA_1_3_combined_r1.mp4 looks good."; "Please go ahead with the Level-Aware
  script. You can build from 11labs but don't call Heygen yet, just use the stand in stills."). [approval]
  [video: qs1_section_c_lac]
- **R406 An intro that names a term the body defines on a card shows that card there too, on the term's word.** Beside
  the avatar, on the side the opening's picture doesn't use, reformatted to fit the stage; the captions move off that side
  while it's up. With the picture's pop-up it makes the opening's usual two pop-ups (his "one-two punch"), and the term is
  seen twice, which helps it stick. *David, 2026-11-03, on Conditional Formatting: Background round 1* (00:10: "some sort
  of definition of pre-attentive could pop up there in the beginning. And I think that it should. ... that would keep the
  one-two punch that we normally see at the beginning of these videos in place. And I think it would also be useful
  because we're bringing up a term and then we would be repeating it later in the video"). Value: CB06's "Pre-attentive /
  seen before we read a number" on "pre-attentive", left of him; the captions on the right. [global]
- **R407 Typed text never jumps from part of a word to the whole of it.** Where a box scrolls as it fills (the sheet tab
  past about six letters), as where it flickers (R183), the typing is dropped and the text appears whole, so no partial
  word or scrolled frame is shown. And the camera doesn't leap off it: the line over the typing frames what comes next
  too, so the next move is a short one. *David, 2026-11-03, on Conditional Formatting: Background round 1* (01:24:
  "there's a skip that happens ... And then suddenly we skip to in the Visuals pane."). Value: p1.11's typing dropped
  whole; p1.12a framed on the tab and the Visuals pane. [global]
- **R408 What's clicked is framed with its name.** A field's three dots, a well's chip, a menu's button: the camera shows
  the name of what's acted on beside it, not only the control, even when the same name is on screen elsewhere. *David,
  2026-11-03, on Conditional Formatting: Background round 1* (02:06, flight_date's three dots: "I would prefer to see
  flight date there. And it's not visible right now. If we moved this over to the right a little bit ... the word flight
  date show[s] up."). Value: p1.17's framing takes in the Columns well's whole chip. To build: the named check finding the
  name inside the clicked control's own box, not anywhere on screen. [global]
- **R409 A card's panel fits its text.** A term chip (and any panel of text) is as wide as its longest line plus its
  padding, never the width of the box it was placed in: no third or half of the panel left empty. *David, 2026-11-03, on
  Conditional Formatting: Background round 1* (05:16: "a half to a third of this rectangle that's not used at all ... the
  rectangles that we use should be better fitted to the text that we're putting on those rectangles."). Value: each
  chip's box set to its measured text (Segoe UI at 56 px) in `make_overlays.py`. To build: TermChip shrink-wrapping a
  wrapped panel, and a check of a panel's unused width on the overlay round's stills. [global]
- **R410 A spoken line has no commas where the speech runs on.** A short alternative or aside inside a sentence ("on time
  or early") isn't set off by commas: the voice pauses at every comma, and a person saying it wouldn't. Keep a comma where
  a speaker would breathe (after an opening phrase, "On average,"); drop the pair around two or three words that run on.
  *David, 2026-11-03, on Conditional Formatting: Background round 1* (05:01, "left on time, or early, that year":
  "grammatically, maybe we would put a comma there, but the way it's actually spoken, it really sounds better without the
  comma ... if we can make a rule out of that, it's probably worth rerecording."). Value: p3.16 "left on time or early
  that year", re-voiced. To build: the script lint flags ", or <one to three words>," inside a line. [global]
- **R411 An extra credit says its goal first.** Its first line after the card says what to find, as a goal ("Your goal is
  to find ..."); then the hint or the setup, with its picture; then straight into the outro. No "Here's the goal" before
  the goal is said. *David, 2026-11-03, on Conditional Formatting: Background round 1* (05:36 to 05:56: "we say 'here's
  the goal' and then 'find the airports'. What's ... wrong there ... We could just say at the beginning ... the goal of
  the extra credit is for you to discover airports ... pick one and just make that clearer."). Value: p4.01 "Your goal is
  to find the airports that had a year when the average departure delay was 60 minutes or more."; p4.02 "Here's a hint:
  add a second condition that colors any value of 60 or more red." (the pane's picture on "hint", its box on "60 or
  more"). No count of airports (the data has three, DHN, EAU and PPG; R361 keeps the answer the viewer's). [global]
  [video: qs1_section_d_cfbg]
- **R412 Every opening pop-up stays up at least 3 s.** Each of the intro's pop-ups (the picture, the term card, any
  other) is on screen 3 s or more before it starts to leave; if its words come too late for that, it comes in earlier
  or the move after it waits. *David, 2026-11-04, on Conditional Formatting: Background round 2* (00:11: "We need more
  breathing room for these initial overlay videos. The object on the left is on the screen for about 6 seconds which is
  fine. But the object on the right is only on the screen for 2 seconds which is not enough. It needs to be at least 3
  seconds."). Value: the right-hand picture's span in `avatar_qs1dcfbg.json`. [global]
- **R413 A caption sits away from the pointer's work.** While the pointer works in one part of the frame (a menu, a
  well, a header row), the caption goes to the corner farthest from it, bottom right by default, not beside or over the
  action, even where that spot would be workable. *David, 2026-11-04, on Conditional Formatting: Background round 2*
  (02:03.6 to 02:31: "Wouldn't it be better in the lower right corner? I think we could make a rule about this. I mean,
  as it is, it is workable but the caption is sitting in an area where there is action going on. In the lower right hand
  corner it is far away from where the user eye is focused on mouse action which, in this case, is good."). [global]
- **R414 Conditional Formatting: Background's opening picture is idea 1.** Of the four idea videos
  (`research/overlay_build/qs1dcfbg/brainstorm_r1/IDEAS_r1.md`, R385), the picture is idea 1: the dark panel with the
  table, its four cells of 0 or less filling blue one after another; R406's term card stays on the other side. *David,
  2026-11-04* ("...IDEA_1_glance_r1.mp4 is the one I want."). [video: qs1_section_d_cfbg]
- **R415 A voice line is never cut short.** The plan plays every recorded clip to its end; where its time is too short,
  the footage holds or the next line waits, never the voice. A measured check stops the round when a line's played part
  ends before its recording does, unless the dropped tail is silence. *David, 2026-11-04, on Conditional Formatting:
  Background round 2* (01:24: "we still have a cut problem at 1:24 ... The text displays but the audio is cut."; on the
  measured check proposed for it: "Thanks"). The case: p1.12a played 3.4 s of its 4.0 s clip. [global]
- **R416 Table Calculations' run is pruned; its release is David's.** The run keeps only what can't be rebuilt (R325,
  the dry run of 2026-11-03). *David, 2026-11-04* ("I'll worry about the release. You can prune its run."). [approval]
  [video: qs1_section_c_tablecalcs]
- **R417 Level-Aware round 3 passes; HeyGen goes ahead at 57 credits.** `final_remotion_r11` (6:04.7) passes as built,
  with its review file's decisions kept: the charts' 2.9 s and the move on "First", the pivot table's 1.9 s, the closing
  line without his oval, the shorter label. The 2:03 clip and the pop on "overall" (03:26) aren't worth a retake (R418
  covers them from now on). HeyGen's plan (`research/reviews/lac_round3/HEYGEN_PLAN_r3.md`: Avatar IV intro and outro,
  one Avatar III oval) goes ahead; each live badge is read before Submit, and a badge over the plan stops it (R242).
  *David, 2026-11-04* ("This is ok and not worth rerendering."; "Fine as is."; "Ready for Heygen."; "I'm ready to move
  forward with Heygen", in a new session). [approval] [video: qs1_section_c_lac]
- **R418 A voice edit point never sits at a word's end.** Where the plan trims a clip, splits it for a beat, or butts two
  lines together, the edit lands in the silence after the last word, clear of its decay, with a short fade, never on the
  word's tail: an edit there pops and can eat the word. R415's measured check covers it (the played part's end against
  the last word's aligned end and the level there). The fine tuning of R103's edge fades and R181's word-end beats.
  *David, 2026-11-04, on Level-Aware round 3* ("We need to be careful with cutting off 11labs audio. At 2:03 there is a
  clip. It's not bad. It's not worth a retake. But we need to make sure that we don't click the sound right at the end
  of words. It gets a pop and sometimes actually impacts the word itself. 03:26 at 'overall' is a small example ... it's
  probably some fine tuning that is required."). [global]
- **R419 A two-part opening pop-up goes on both sides.** Where the intro's picture comes in two parts (Level-Aware's
  pivot table, then its charts), the first part goes on one side of the avatar and the second on the other, so they can
  overlap and neither is squeezed for time; not one place cut from one to the other. Level-Aware keeps its cut (not worth
  a re-render). *David, 2026-11-04, on Level-Aware round 3* ("you could have the pivot viz on the left and then the
  blender vizzes on the right which, I think, would alleviate timing problems."). [house]
- **R420 Level-Aware Calculations is complete.** `final_remotion_r12` (6:05.1: round 3 as passed, R417, with HeyGen's
  avatar, Avatar IV on the intro and outro, Avatar III in the one oval, 57 credits) passes as it is, the 0.7 s opening
  before the first word included. Its upload goes as R401's: private, with the synthetic-content flag and R334's line; the
  public release is his (R404). *David, 2026-11-04, about 11:10* (on `research\reviews\lac_round4\REVIEW_r4.md`: "I pass
  final_remotion_r12"). [approval] [video: qs1_section_c_lac]
- **R421 Level-Aware Calculations' run is pruned.** The run keeps only what can't be rebuilt (R325), with
  `final_remotion_r12`, the uploaded MP4, as its kept final. *David, 2026-11-04, about 11:22* ("Prune", asked whether to
  prune its 31 GB run as Table Calculations', R416). [approval] [video: qs1_section_c_lac]
- **R422 A build makes only what the final uses, and captures its frames as JPEG.** The layers step lists the renders
  only Premiere uses (the transparent cursor, marks, cards and overlays, the privacy blur clips) instead of making them:
  the Remotion final draws all of them itself and the XML is the same; a Premiere build makes any it lacks first (R102
  holds). The Remotion final captures each frame as JPEG at quality 95 with 8 workers (more were no faster). Measured:
  the layers step 7 s instead of 11 to 15 minutes; the final's render 1.62x faster, 48.5 dB against PNG and nothing
  visible at 2x on text, marks or chips; about a third off each build in all. *David, 2026-11-04* ("I think your
  number of roughy 1/3 off of each build is good. Let's proceed with the render tweak."). *Enforced by:*
  `pipeline.edit.premiere` (DEFER_MEDIA, `deferred_media.json`, `--make-media`, `--render-deferred`),
  `pipeline.edit.ppro.project` (make_deferred), `pipeline.edit.final_remotion` (IMAGE_FORMAT, `--image-format`);
  `tests/test_render_tweaks_r366.py`; the measure in `research/pipeline_r366/part2/bench/bench.md`. [house]
- **R423 David's review rounds are not capped.** A round's polish notes are built into that video, not held for the
  next one; no "last round" rule. Speed comes from the pipeline instead (R366, R422). *David, 2026-11-04*, on a
  proposed ship bar (round 2 the last unless something is wrong): "I don't want to implement this for now."
  [house]
- **R424 How an agent reads the rules is its own call.** RULES.md (about 89k tokens) needn't be read whole: an agent
  reads `Global Assets/VIDEO_RULES.md` (the style, each rule with its R numbers and check), `CREATE_A_VIDEO.md` and the
  handoff, and looks up the R numbers a task touches and the entries for the video at hand. *David, 2026-11-04*
  ("Those rules are important because they do determine the style. However, I hear you that they are filling up
  context. If you think that you can handle the work by looking up the numbers per your suggestion here, that's fine.
  I'll leave that in your hands."). [house]
- **R425 Every complete video goes up private.** The five complete videos not yet on YouTube are uploaded as R401's:
  private (R5), the synthetic-content flag on and R334's line first in the description; the public release is his, by
  hand. Join Using Redshift (R398) <UNLISTED_VIDEO_URL>, Connect to Athena (R398) <UNLISTED_VIDEO_URL>,
  Connect to PostgreSQL (R367) <UNLISTED_VIDEO_URL>, Row Level Calculations (R392)
  <UNLISTED_VIDEO_URL>, Row vs Aggregate Level Calculations (R379) <UNLISTED_VIDEO_URL>; titles and
  descriptions in `research/reviews/uploads_20261104/do_uploads.py`, the flag confirmed by each update's response
  (`flag_confirm.json`). Nothing deleted: each lesson's older hand-made public video stays, as S3's, Table
  Calculations' and Level-Aware's did (R404 covered a pipeline upload being replaced); what happens to them at release
  is his. *David, 2026-11-04, about 14:33* ("Please upload and set to private all videos that are completed.").
  [approval]
- **R426 Conditional Formatting: Background round 3 passes; HeyGen goes ahead in the ovals.** `final_remotion_r13`
  (6:35.0) passes as built except the ovals: the cells stay blue on "reading" (round 3's decision 1 as built) and the
  narration as voiced stands as the approved script (decision 2). The two ovals get Avatar III renders (R347) on round
  3's plan (`pip_review_r10/avatar_iv_plan.json`: III-01 4 credits, III-02 1, 5 in all, each badge read before Submit,
  R242); round 1's HeyGen intro and outro stay. Nothing else in the video changes. *David, 2026-11-04, about 14:45*
  ("...final_remotion.mp4 is fine except for the ovals. Are we good to render those now?"). [approval]
  [video: qs1_section_d_cfbg]
- **R427 Conditional Formatting: Icon is built straight through to a first draft, and the build is timed.** The manual's
  next exercise (folder `qs1_section_d_cficon`, prefix `qs1dcficon`) goes as R356's drafts did: Microsoft's Andrew (R22), the
  screen capture, overlays in code and the still avatar in the ovals; nothing paid. Claude approves the script itself (no
  approval asked of David) and goes straight on to the rendered MP4. Every stage's start and end is logged in the
  exercise's `ONE_SHOT.md`, wall clock from David's go (2026-11-04 15:05:24) to the finished MP4, to measure the speed-ups
  of R366 and R422 to R424. Background's round 3 take stands as the start point (R426). *David, 2026-11-04, about 15:05*
  ("Please proceed but don't ask me for script approval. Go straight to rendering with a screenvideo, a still avitar oval,
  and MS Andrew. Let's time how long this takes since changes were just made to quicken our process."). [approval]
  [video: qs1_section_d_cficon]
- **R428 A video that starts from an earlier video's result names that video.** Where an exercise picks up what an earlier
  exercise built (Icon duplicates Background's sheet), the main body says so near its start and names the earlier video by
  its title, so a viewer who arrives here knows where the starting point came from. *David, 2026-11-04* ("Of course you'll
  need to mention that video.", of Background's, before Icon's build). *Enforced by:* VIDEO_RULES W34; the brief's start
  point; the script review. [global] **Superseded by R443** (2026-11-05): a video stands alone; what it starts from is
  "made earlier", not named by its video. Finished videos keep their lines.
- **R429 Conditional Formatting: Background is complete.** `final_remotion_r14` (6:35.0: round 3 as passed, R426, with
  HeyGen's Avatar III in the two ovals, 5 credits) passes and goes up private (R5), the synthetic-content flag on and
  R334's line first in the description; the public release is his, by hand. No older pipeline upload to replace.
  *David, 2026-11-04* ("...final_remotion_r14\qs1dcfbg_20261102_full_take01_final_remotion.mp4 is fine. Let's publish
  it."). [approval] [video: qs1_section_d_cfbg]
- **R430 Themes is built the way Icon is (R427), in a session of its own, alongside Icon's.** The manual's next exercise
  after Icon (folder `qs1_section_d_themes`, prefix `qs1dthemes`) goes to a first-draft MP4 on R427's terms: Microsoft's
  Andrew, the screen capture, overlays in code, the still avatar in the ovals, nothing paid, Claude approves the script,
  every stage timed in its `ONE_SHOT.md` from David's go (2026-11-04, about 15:55). Claude pushes through without him.
  It never steps on another session: it touches Quick Sight's Edge, OBS and D-Formatting only after Icon's session says
  its take is accepted (Themes starts from Icon's "Conditional Formatting2" sheet), renders only under a free
  `runs/_remotion_render.lock`, and undoes whatever its mapping and rehearsals add. *David, 2026-11-04* ("go through the
  same process that \"Next video browser login\" is going through ... apply that to the next video. Of course don't step
  on other sessions. Coordinate. Try to push through without my intervention."). [approval] [video: qs1_section_d_themes]
- **R431 Conditional Formatting: Icon's opening table gets bigger blue check marks.** In the intro's pop-up (the glance
  table with R427's `mark: "check"`), the checks are drawn bigger than round 1's 22 px, which sit small beside their values;
  the table's cells or font give way as needed so a check and its value still fit (Fable's M1: values of 5 characters at
  most). Built in the next session, before any other round of this video. *David, 2026-11-04, on round 1
  (`final_remotion_r5`)* ("Bigger blue checkmarks. In the opening overlay video during the intro. We'll take care of it in
  the next session."). [video: qs1_section_d_cficon]
- **R432 R280's student state covers custom themes, and the manual's step-13 fix goes to the next session.** Custom themes
  left in the account by the manual's own build, or by any earlier run, go before a take, as R280's leftover datasets did:
  the two Themes found ("D-Formatting Theme", "Student Theme") were rightly deleted. The manual's Themes step 13 (press
  Enter to keep the theme's name), which failed in the mapping, gets written instructions for the next session to update
  the manual: `research/reviews/themes_round1/MANUAL_FIX_themes_step13.md`. *David, 2026-11-04* ("No I didn't want to
  keep the custom themes." "For the next session, please provide instructions to update the manual."). [house] [approval]
- **R433 Conditional Formatting: Icon keeps round 1's two choices.** The intro keeps the sentence written for the opening
  table ("Here, a blue check marks every cell of 0 or less.", which gives the table the 4 s its motion needs), and the
  opening picture stays Background's glance table with blue checks (R414's piece with R427's `mark: "check"`). Round 2
  (`final_remotion_r6`, R431's bigger checks) built both as they were. *David, 2026-11-04, on round 2's review* ("This is
  fine."). [approval] [video: qs1_section_d_cficon]
- **R434 A fix round's passing span preview is its MP4: no full final after it.** When the span render (R366) passes (the
  final's own checks on the preview: mix, oval scan, call to action, privacy; each span's seams), its
  `<run>_span_preview.mp4` is the round's video for David's review, and the full final isn't rendered after it. This
  amends R366's "the whole video renders once, when they pass". The next round's span render still compares against the
  last full final (`--against=final_remotion_rN`, which it already requires), so the preview's frames outside its spans,
  decoded from that final and encoded again (one generation: 56 dB average, 47 dB at worst against the finals on Icon's
  round 2, visually the same), never become another round's source. Where the round moved the timing by part of a frame, a reused stretch can sit
  up to a frame from where a full render would draw it. The full final renders once, when a video is about to be
  published. Icon's round 2 measured the saving: the full final repeated the span render's plan and checks, 13 of
  the round's 30 minutes (INTERVENTIONS I11). *David, 2026-11-04* ("I agree that this skip could speed things up and I'm
  on board."). [house]
- **R435 Conditional Formatting: Icon's next round goes to HeyGen and ElevenLabs.** Round 3 replaces Andrew's voice with
  David's ElevenLabs clone and the still avatar with HeyGen's renders (R347: Avatar IV on the intro and outro, Avatar III in
  the ovals), as the earlier Quick Series videos were finished. Both are paid: the plan's characters and credits go to David
  before anything is submitted, and each HeyGen badge is read before Submit (R242). *David, 2026-11-04, on round 2* ("In the
  next round let's send to heygen and 11labs."). [approval] [video: qs1_section_d_cficon]
- **R436 A title spoken in the narration is voiced as one name, with no pause at its colon.** Where a line names a video,
  course or anything else by a title that holds a colon ("No Code Conditional Formatting: Icon", R428), the caption keeps
  the colon but the voice runs straight through it: the exercise's pronunciation file gives that title a spoken form
  without the colon, for every engine. A colon that ends a lead-in ("Here's a hint: ...") is a sentence's pause, not a
  title's, and stays. *David, 2026-11-04, on Themes round 1 (`final_remotion_r4`)* ("00:33. Make sure that the voicing to
  11labs doesn't pause at the colon."). *Enforced by:* VIDEO_RULES W34; each exercise's `pronunciation.json`; the script
  review. [global]
- **R437 An extra credit's hint points to one place and leaves the rest to the viewer.** The hint names where to explore
  (a section of the screen, boxed on the card's picture as it is named: its header, not a setting inside it), and doesn't
  list what to change there or the clicks that open it. The goal line before it (W33) says what to achieve. *David,
  2026-11-04, on Themes round 1* ("6:32 - ... "Here's a hint: Explore the various options in the theme editor under main."
  And then just draw a rectangle around the "Main" header. Don't even mention colors and font at this point. Also, remove
  the sentence, "To open it...Flight Pastels.""). *Enforced by:* VIDEO_RULES W33; the script review. [global]
- **R438 Themes round 2: round 1's notes, voiced by the clone; no HeyGen.** Round 2 of Themes (`qs1_section_d_themes`)
  builds David's round 1 notes and re-voices every line, intro and outro included, in his ElevenLabs clone (R260's
  settings, as Background's `voice.json`); the avatar stays the still picture in the ovals (no HeyGen yet). The notes:
  00:33, the title's colon (R436); 02:19, "Themes live in the menu bar" (R359 already asked for a spelling: the build
  now stops on a two-way word with none, W25); spelled "liv", then in IPA, the clone blurred "Themes" in both clips
  (heard "Fiends", "Things"), so Claude made it "Themes are in the menu bar"; 04:13, "Enter alone can leave it as Classic copy." cut
  (this replaces R432's "the video's line stays unless the re-test shows Enter works"; the Tab and its "so the name
  sticks" stay, and the manual's step-13 fix goes ahead as R432 says); 04:37, the large orange rectangle gone (a planner
  defect: the box added on the Properties pane was drawn while the take's own move to the Edit menu ran, and the Edit
  box took its start corner from it; the added box is dropped, and the planner now stops on a drawn shape that doesn't
  start from its own approach, which also caught round 1's p2.31 box on Data series, stretched the same way by p2.30a's
  swatches box: that box now comes on the line's first words); 06:32, the hint as R437 says, the card's box on the Main
  header. *David, 2026-11-04* ("Please send to 11labs but not Heygen."). [approval] [video: qs1_section_d_themes]
- **R439 Themes round 2 passes; HeyGen next, run from Cursor.** `final_remotion_r5` (6:57.0) passes as built, round 2's
  two decisions with it (p2.01's "Themes are in the menu bar"; the outro's label at 1.22 s, stage.LABEL_MIN_S). The next
  round adds HeyGen's avatar on R347's engines (Avatar IV on the intro and outro, Avatar III in the ovals), its credits to
  David before anything is submitted and each badge read before Submit (R242); nothing else in the video changes. David
  runs that session in Cursor, so its instructions are written for a Cursor agent (the thread's handoff, self-contained:
  no Claude Code skills, background waits or session messages). *David, 2026-11-04* ("...final_remotion_r5\...mp4 is
  ready for heygen. I'd like to try to use Cursor for that so please consider that as you write out instructions for the
  next session."). [approval] [video: qs1_section_d_themes]
- **R440 The next video is the Addendum's first exercise, Table.** With Section D fully drafted, the next build is the
  manual's Addendum (Visualization Types), starting with its first exercise, Table (`qs1_addendum_table`, run prefix
  `qs1adtable`): one video per exercise, in the manual's order. The manual ships no Addendum videos (its own note), so
  these are net-new: nothing to supersede or delete at release. The draft follows Icon's and Themes' mode (R427, R430):
  straight through to the MP4, Andrew's voice, the still avatar, overlays in code, nothing paid; Claude approves the
  script; every stage timed in `ONE_SHOT.md`. Themes' round 3 (the HeyGen final, R439) and its III-06 flag stay with
  David's other sessions, and so does Icon. *David, 2026-11-05* (in Cursor, to "do you have enough info to build the
  next video?": "I'm working on the icon vid in another session"; picked the Addendum over finishing Themes round 3 in
  this session). [video: qs1_addendum_table]
- **R441 A render's sound check measures only where the upload has sound.** When the check fails a render, the check is
  fixed before anything is re-rendered or waved through, if the failure is the check's own: Themes' oval III-06 failed
  on a window of 1.904 s of the upload's digital silence and 96 ms of speech (0.8751 at 5.3 ms) while the render was
  0.9996 at 0 ms from its first sound, its mouth opening with the voice. Windows open only at sound, exact silence over
  0.1 s is trimmed from both ends, and a phrase too short alone is measured in a window back to its stretch's start,
  never across a gap; sound left unmeasured is reported, not hidden. *David, 2026-11-05* (offered "fix the check" or
  "accept III-06 by hand this once": "Proceed with your recommendation."). *Enforced by:*
  `research/heygen_plan/photo_look/body_check.py` `sound()` (also `stage_check.py`'s), tested old against new on every
  earlier render (77 ovals: only III-06 changes; 12 intros and outros: none off in time) and reviewed twice by Fable
  (`research/reviews/themes_round3/_work/FABLE_body_check_review.md`). Known left: silence inside a window is still
  compared, and the trims key on exact zeros. [global]
- **R442 Themes is complete.** `final_remotion_r7` (6:57.4: round 2 as passed, R439, with HeyGen's Avatar IV intro and
  outro and six Avatar III ovals, 54 credits) passes and goes up private (R5), the synthetic-content flag on and R334's
  line first in the description; the public release is his, by hand. No older pipeline upload to replace. The series
  card meeting the beard (0 px, as every HeyGen video since R247) stays. *David, 2026-11-05* ("Publish." on
  `research/reviews/themes_round3/REVIEW_r3.md`). [approval] [video: qs1_section_d_themes]
- **R443 A video stands alone.** As far as it can, a video names no earlier or later video and not its place in the
  course (the manual's sections: "The Addendum's first chart is a table"). What it starts from that was made before (a
  dataset, an analysis) is called something made earlier, not named by the video that made it: "That leaves one
  dataset, which was uploaded earlier from the monthly summary file." Replaces R428's naming by title for new videos;
  finished videos aren't reworked for it. *David, 2026-11-05* (Table round 1, at 00:58 and 01:10: "Let's not mention
  the addendum."; "As much as possible, I want videos to be stand alone and not to reference previous or upcoming
  videos. There have to be some exceptions. For example, In this video, the updated monthly summary does have to be
  referenced as a data set that was previously created."). *Enforced by:* VIDEO_RULES W34 (rewritten); the script
  review. [global]
- **R444 A dialog kept at its defaults is passed in a few words.** "We'll accept the defaults here and click Create.":
  the defaults themselves aren't named or marked, even where the manual says to leave one selected (the New sheet
  dialog's Interactive sheet). W16 still holds where a line does name a default. *David, 2026-11-05* (Table round 1,
  01:24: "no need to mention interactive sheet. We can just say we'll accept the defaults and click Create."). *Enforced
  by:* VIDEO_RULES W35; the script review. [global]
- **R445 No fanning out to other models.** Claude doesn't send a video to other models to judge how it looks, nor run
  overlay ideas, builds or picks through several models (R139's ideas, R149's swarm, the blind judge): Claude builds
  and checks the overlays itself. Where it thinks an outside look would help, it asks David first (R311's paid frame
  review stays his call). The fresh Claude review of the stills (R190) stays: it is no other model and costs nothing
  extra. Begun as an experiment ("This is an experiment. We'll see how it goes."), **standing since R449**. *David, 2026-11-05* (Table round 1: "I am not so convinced that fanning out to other models to check how these
  videos look is a good use of time or money. Please skip that here as much as you can. If you need an outside look,
  let me know."; the overlay round had cost $5.12 for 24 versions from three builders and a judge). *Enforced by:*
  VIDEO_RULES Part 2's overlay row; CREATE_A_VIDEO stage 9. [house]
- **R446 Remotion stays the finish.** R327 stands: the final is Remotion's, and finishing in Premiere isn't brought
  back. The thread on finishing in Premiere and the four ideas to borrow
  (`Documents\Threads\NEXT_SESSION_AIDrivenVideo_premiere_path.md`) is parked, not closed. *David, 2026-11-05* ("let's
  not worry about using Premiere. Just keep with the Remotion apporach we've been woring on."). [house]
- **R447 Table starts over.** Round 1 (the Cursor draft, `spans_r6`) is set aside, not built on; the run stays on disk.
  The script keeps round 1's lines with David's notes applied (R443, R444) and Claude's fixes listed for him
  (`research/reviews/table_round2/SCRIPT_r2.md`), and David approves it before anything is voiced (not Claude, as R440
  had it). A new take on a fresh snapshot, take01's analysis undone first. Every mark is checked on the new take itself:
  the take's own click boxes, text read off its frames, or a box drawn on its frames and seen to fit there; none carried
  over from the mapping unchecked (P4: round 1's at 01:10 and 01:24 both missed; on take02, four of round 1's seven
  typed boxes missed too and were replaced). The intro's term card at 00:09 becomes a picture:
  two near-equal bars, Texas and California, turning into table rows with their exact flights, in Remotion. The rest of
  R440's mode holds (Andrew's voice, the still avatar, nothing paid). *David, 2026-11-05* ("the more I look at this the
  more I think I just want to start over"; "I just want to recreate the video. It's ok to reshoot."; "Overlay idea -
  Let's go with your recommendation."; "My notes above regarding the script should apply."; "I'm not concerned with
  the visuals. You will figure those out. i'm concerned with teh script."). [video: qs1_addendum_table]
- **R448 Table's script, as approved.** `research/reviews/table_round2/SCRIPT_r2.md` with two changes: the intro's
  "A table shows exact numbers in rows and columns, so every value is easy to look up." is cut (line 2 says it), and line
  11 is "I'll type its new name and press Enter." (R344, a fill-in line says what's typed, overridden for this line
  only). The cut left about 4 s of talk before the roadmap, too little for the series card, the avatar label (R332) and
  the opening picture, so Claude put in "When two numbers are nearly equal, bars look about the same, but a table shows the
  difference, digit by digit.", the line the picture (R447) plays on: David's to keep or cut at the review. *David, 2026-11-05* ("Please
  cut it."; "Let's override the rule for this case and just say your suggested line."; "Go"). [approval] [video:
  qs1_addendum_table]
- **R449 R445 stands: no outside models.** Sending a video, a rulebook or an overlay round to other models isn't
  helpful now; the rules will always need work, but they are close enough. *David, 2026-11-05* (on Table round 2: "The
  rules will always need work but I think we're close enough now that sending out to external models is not
  helpful."). *Enforced by:* R445. [house]
- **R450 A dialog's top matters more than its bottom.** A dialog a line is about is shown whole when it stays readable
  on a phone (zoom out a little if that does it); when it can't, the camera keeps the dialog's top (its title) and the
  part being worked in, and lets the bottom go. *David, 2026-11-05* (Table round 2, at 01:14, a dialog half off the top;
  at 03:40: "It is better to show the entire dialog box when we can. Of course, sizing for a phone is even more
  important. ... the top of a dialog box is usually more important than the bottom."). *Enforced by:* VIDEO_RULES K14
  (the camera's planner, to build: a step's `whole` today frames a dialog only when the steps file names it). [global]
- **R451 An overlay's text wraps in balanced lines.** No last line of one or two words under a full one (round 2's data
  bar chip: eight words, then two); as C5 already asks of captions. *David, 2026-11-05* (Table round 2, at 04:26: "text
  does not fit well in overlay. 8 words on 1st line and 2 words on second. Do we address this with a rule?").
  *Enforced by:* VIDEO_RULES G31; to build: balanced wrapping in the overlay kit (`text-wrap: balance`) and a check of
  the last line's word count on the round's stills. [global]
- **R452 Table round 3: David's notes on round 2.** In his ElevenLabs clone this time ("I think we should include
  11labs for that session"), R438's way. The script: the intro's second sentence becomes his "... but since a table
  shows values digit by digit, viewers are able to clearly see the differences" (his text read "but a since"; Claude
  suggested "you can clearly see the difference" for W1's "you": his to settle); 03:28's line says what the click does
  (W2: "... and the Properties pane opens"; he wrote "panel", the screen and the manual say "pane"); 04:11 "This causes a
  Total row to display that sums both columns ..." (to draw the eye from the switch to the result; Claude offered
  "That adds a Total row at the bottom that sums both columns"); 05:28 "... on fewer flights"; "About one male in
  twelve ..." (not "man"). The visuals: Group by and Value lit one at a time as 02:33's line names them (P12; round 1's
  waiver was wrong: Part 2's card comes after that line); the dialogs at 01:14 and 03:40 framed by R450; the data bar
  chip's text balanced (R451); round 2's two known items (FF8700 off camera at 05:20, the Blue and orange chip over the
  bars at 05:38). Kept: 00:33's line, the new title (03:51), the Total row (04:11) and the closing shot's orange bars.
  *David, 2026-11-05* (his notes on `research/reviews/table_round2/REVIEW_r2.md`). [video: qs1_addendum_table]
- **R453 The rules get a firming pass, by a model David starts.** A brief, `research/rules_revisit/RULES_FIRMING_BRIEF.md`:
  find the rules that contradict, overlap, go unchecked or no longer apply, propose rulings for David, restructure the
  rulebook by stage of work for faster reading, and turn his recurring script notes into script checks. The next
  session's first reply is that brief's path. *David, 2026-11-05* ("We have many rules? Do any contradict? Do we need to
  do a deep dive ...? Are there ways we can store rules for you to read easier/better/quicker? There are many videos
  left to create."; "make sure that you tell the next session to first return a pointer to an md document regarding
  what to do about firming up our rules so that I can have a model start working on that."). [house]
- **R454 Table round 3's wording, settled; Pivot Table drafted alongside.** R452's three open lines: the intro's second
  sentence is "When two numbers are nearly equal, bars look about the same, but since a table shows values digit by
  digit, you can clearly see the difference." (W1's "you"); 03:28 ends "..., and the Properties pane opens." ("pane", as
  the screen, the manual and the video's other lines say); 04:11 is "At the section's switch, I'll turn Totals on. That
  adds a Total row at the bottom that sums both columns: about thirty-seven point six million flights in all." While
  round 3 builds, a subagent drafts the next video's (Pivot Table) brief and script from the manual only (no Quick
  Sight, no voicing, nothing paid) for David's approval. *David, 2026-11-05* (the four questions at the pickup, each
  answered with Claude's recommendation). [approval] [video: qs1_addendum_table]
- **R455 The Pivot Table manual's errors, corrected in the draft docx.** Claude edited `QuickSight Journey 1 -
  draft.docx` (Course Design) as tracked changes by "Claude", for David to accept: the Takeaway's "drill-up and
  drill-down capabilities ... less scrolling" (the +/- buttons collapse and expand groups of rows; a pivot's drill-down
  is another feature) and the Commentary's "Deploying the +/- buttons are helpful" ("is"). Two of the draft's flags
  were left, with the reason told to David: the unchanged title is the manual's own choice (Table's Looking Ahead: "For
  most of the remaining exercises, we won't adjust table titles"), and "In the previous table exercise" is normal in a
  manual read in order (W34 binds the video, not the manual). The backup before the edit:
  `runs/_addendum_manual/backup_20261105/`. Otherwise the manual stays read-only (R1, R118); the earlier MANUAL_FIX
  items (Table's stale Completed Results image and step-13 gap, Themes' step 13) still wait for him. The script's
  "the pandemic year" (2020) stays: W18 (R319) names what viewers will recognise; Claude's flag under R307 was
  wrong. *David, 2026-11-05* ("Please correct those problems in the manual."; "I understand your reason but will
  override since this is common knowledge."). [approval] [video: qs1_addendum_pivot]
- **R456 Rule problems are fixed before they're raised; Fable narrows what's left.** When a rules pass finds
  contradictions, overlaps or stale text, Claude fixes everything an earlier David decision already settles (and pure
  wording, merging and obsolete-text cleanup that changes nothing a viewer sees or hears) in the rulebook and the
  process files, after Fable reviews the list, and brings David only the genuinely new choices, few and each with a
  recommended default. Applies to R453's pass first (`research/rules_revisit/`). *David, 2026-11-05* (on R453's
  34-row decision table: "Please call Fable to discuss and see if you can narrow down the list of things for me to
  look at. Ideally, I'd like for you to correct as many of these problems as possible before raising."). [house]
- **R457 The pointer and click ring keep their size at the 2.2x rest.** They are drawn in the recording's space, so
  they grew with R357's rest from 1.35x to 2.2x: about 79 px and 143 px on screen, 1.6 times R46's first size. That
  size stands (eight videos passed with it; bigger reads better on a phone); the settings (`cursor.height_px` 36,
  `ring_diameter_px` 65) don't change. *David, 2026-11-05* (agreeing with the rules pass's recommendation,
  `research/rules_revisit/SUMMARY.md` decision 1: "I agree with the three recommendations."). *Enforced by:*
  VIDEO_RULES Part 2's P5 row. [house]
- **R458 An opening picture beside the full-frame avatar may go down to 40 px text, and says less.** The room beside
  the full-frame avatar (about 500 px) can't hold G3's 48 px floor for a data picture, so there the floor is 40 px
  (about 28 px capitals, still above the phone floor for screen text), and the picture uses fewer words or rounder
  figures rather than shrinking further. Elsewhere G3's sizes hold. Finished videos stay as they are (Conditional
  Formatting: Background's 28 px picture). *David, 2026-11-05* (decision 2, as recommended). *Enforced by:* VIDEO_RULES
  G3 and its Part 2 row; the overlay check's size limits for the stage's pop-ups. [house]
- **R459 The public pitch: the human reviews the MP4, and the pipeline re-renders only what changed.** The public
  copy's README stops saying David "reviews and finishes" in Premiere (R102's pitch): he reviews and passes the
  Remotion MP4, his notes become changes to the plan's data, and only the changed stretch renders again (R327, R366,
  R434, R446); Premiere is optional, built on request. Since the public copy (2026-10-19) predates the Remotion final,
  the README changes with a refresh of the copy (`tools/blueprint.py`, its scans and a Fable review), not alone;
  pushing it stays David's call. *David, 2026-11-05* (decision 3, as recommended). [house]
- **R460 Table round 3 passes; HeyGen next.** `spans_r2` (6:59.9, his clone, the still picture) is passed with its known
  list as written in `research/reviews/table_round3/REVIEW_r3.md`; the next session renders HeyGen's avatar on
  `pip_review_r4` (Avatar IV on the intro and outro, Avatar III in the ovals, R347), the badges' total to David before
  anything is spent (R242), then the full final and the private upload (R5, R434). That session's first reply says
  where every video stands (`docs/VIDEO_STATUS.md`), so he can choose what to work on next. *David, 2026-11-05*
  ("Ready for heygen in next session. Next session should open where we are on each video so I know what to work on
  next."). [approval] [video: qs1_addendum_table]
- **R461 Pivot Table's script is approved as drafted; it starts after the rules builds.**
  `research/reviews/pivot_round1/SCRIPT_r1.md` is approved, and its three questions take Claude's recommendations:
  (1) line 2 doesn't say the analysis's name "Addendum-VizTypes" ("the analysis made earlier", with the mark on its
  name; R443 wins over W2's exact-label wording here); (2) the copy keeps the manual's title "Flights and
  Cancellations per Region and State", with no retitle for the years (R455); (3) the 2024 and 2025 jump in cancellations
  goes unmentioned (R307: a cause the video can't show would be a guess). The **[check on screen]** lines may still
  change in the mapping, and any changed wording goes back to David in bold. Work on the video (mapping, take) waits until
  the aidv-rules-builds session has finished, so the take uses the new script checks and K14's camera.
  *David, 2026-11-05* ("I agree with your recommendation", three times; "Wait until aidv-rules-builds is complete and
  then start the pivot table video."). [approval] [video: qs1_addendum_pivot]
- **R462 Icon round 3 passes and is published private.** `final_remotion_r8` (5:02.9; his clone, HeyGen, 48
  credits) is passed as built, its known list included (the series card touching his right shoulder). Uploaded private
  2026-11-05 18:11: <UNLISTED_VIDEO_URL>, "Amazon Quick Series | No Code Conditional Formatting: Mark Cells
  with an Icon" (the synthetic-media flag confirmed on, R334's line first in the description; record
  `research/reviews/cficon_round3/upload_result.json`, `flag_confirm.json`). The public release is David's.
  *David, 2026-11-05* ("... is good for publishing. Please do so while we wait."). [approval]
  [video: qs1_section_d_cficon]
- **R463 A visual too narrow for what the lines name is widened on camera.** When a changed visual no longer shows what
  its lines point at (a pivot's later years behind its own scroll bar), the take drags the visual's edge until it does,
  with a line saying why, even where the manual has no such step (R118). Pivot Table's mapping changes are approved as
  drafted in `research/reviews/pivot_round1/MAPPING_CHANGES_r1.md`: line 29a widens the visual to about 1,050 px ("Each
  year now needs just one column, but only three years fit. I'll drag the visual's right edge to make it wider, and all
  six years show."), lines 7, 18, 21, 23 and 28 reworded to the screen, line 38 cut (R461's fallback). *David,
  2026-11-05* ("I agree"). [global] [video: qs1_addendum_pivot]
- **R464 Finished runs may be pruned to make room, and the G: drive may hold run work.** Background's, Icon's and Themes'
  runs are pruned as R325 sets (each passed final, the take and the voice kept), so a new take doesn't fill D:. Claude
  may also put run work on G: (`G:\aidv_scratch`, `G:\aidv_archive`; Remotion's TEMP stays on C:, GOTCHAS).
  *David, 2026-11-05* ("You may. Also you may use the G drive."). [house]
- **R465 Table is complete.** `final_remotion_r3` (7:00.2: round 3 as passed, R460, with HeyGen's Avatar IV intro and
  outro and four Avatar III ovals, 60 credits) passes and goes up private (R5), the synthetic-content flag on and R334's
  line first in the description; the public release is his, by hand. The Addendum has no older video to replace. The
  outro render's two faint specks (stage_check, after the video's end) stay. The manual's tracked changes (R455) were
  accepted by Claude on his word. *David, 2026-11-05* ("... is ready to be published."; "I accept the Word edits.").
  [approval] [video: qs1_addendum_table]
- **R466 Tableau Desktop exercises: a test first.** The pipeline is to make Tableau Desktop exercise videos (Journey 1's
  manual, Starter and Solution workbooks). First comes one test session on 01-First Build, B. Bar Chart, as planned in
  `research/tableau_desktop/FEASIBILITY.md`: a desktop driver writing the same run log, one recording, the existing
  chain on it, and the list of what broke. *David, 2026-11-05* ("I approve 1 and 2 ... I'd like for you to get
  started."). [approval] [video: tableau_j1]
- **R467 In a desktop app's take, the real pointer works on the capture monitor.** A drag to a Tableau shelf needs the
  real mouse, so R15's parking (the real pointer off the capture monitor) doesn't hold for a desktop app's take. The
  real pointer still never shows in the recording (OBS's cursor capture off, checked on the frames), and the pointer
  the viewer sees is drawn in the edit (R17). Nobody touches the mouse or keyboard during such a take; the driver stops
  when it sees input it didn't send. *David, 2026-11-05* (approved; "I will keep off the keyboard"). [house]
  *Enforced by:* to build (the Tableau driver).
- **R468 Tableau Desktop records at 125% scaling,** so its text has more pixels before the edit zooms in (K1, K11).
  *David, 2026-11-05* ("pick 125%"). [house] *Enforced by:* to build (the Tableau driver).
- **R469 Text the viewer reads is made bigger in the app first, the camera second.** Where the app can draw its own
  text bigger (a setting, a font), the take sets it, since the camera's zoom softens what it enlarges (K11). Tableau's
  house value: the sheet's text (axis labels, headers, field labels) at 12 pt bold, set in the start workbook (its
  worksheet font, Format > Font > Worksheet). *David, 2026-11-05* (the 1080p test cut: "The text that displays in the
  viz is still pretty fuzzy ... I suggest we bump the font size up to 12 and bold it."). [global] *Enforced by:*
  `pipeline.desktop.tableau.build` (`worksheet_font` in the step list's `desktop.workbook`).
- **R470 A Tableau video hides the workbook's caption,** the course's written instructions under the view: the
  narration gives the steps, and the view gets the room. Set in the start workbook (the sheet's caption card removed).
  *David, 2026-11-05* ("we should hide the caption. No need to see instructions."). [house] *Enforced by:*
  `pipeline.desktop.tableau.build` (`hide_cards`).
- **R471 Tableau videos are tracked apart from Quick Sight's.** Their own tracker, `docs/VIDEO_STATUS_TABLEAU.md`,
  holds each Tableau video's status, rounds and work time per finished minute; `docs/VIDEO_STATUS.md` stays Quick
  Sight's. *David, 2026-11-06* ("Let's keep separate track of these videos from QuickSight."). [house]
- **R472 A Tableau start workbook's sheet titles show only the sheet's name.** The course's instructions after it ("B.
  Bar Chart - Create a *horizontal bar chart* based on [Flights] and [Reporting Airline].") are cut in the start
  workbook, as R470 cut the caption, on the exercise's sheet and on any sheet a dashboard exercise shows. From the next
  Tableau video on: Journey 1's four 01-First Build videos keep their takes and their titles (no retake for this).
  *David, 2026-11-06* (to "Strip the course's instructions from the sheet titles? That means new takes of Bar Chart,
  Map and Dashboard.": "Yes but don't worry about vids already produced."). [house] *Enforced by:*
  `pipeline.desktop.tableau.build` (`plain_titles` in the step list's `desktop.workbook`).
- **R473 The hand-over into the outro keeps S4's silence ceiling.** The heard silence from the main body's last word to
  the outro's first ("Let's recap.") counts as a part boundary: at most 2.0 s, aimed at about 1.7 s (the house value,
  VIDEO_RULES Part 2's S4 row). The main body's still tail after its last line (`end_pad` in the exercise's
  `edit_settings.json`) goes back to the house 1.0 s, and a video raises it only as far as the stage's own stops need
  (the outro's oval fading in after the last word and at least 0.5 s before its growth; the last caption gone before
  the growth), never past the ceiling. Table's 2.2 s (2026-11-05), copied to Pivot Table and the four Tableau videos,
  gave about 2.9 s. Every video's next build, Quick Sight's included. *David, 2026-11-06* (to "Shorten the 3 s silence
  before "Let's recap." in every video?": "Yes. Maybe 2 seconds? Use your judgement please."; Claude's judgement: S4's
  ceiling, with margin under it). [global] *Enforced by:* to build (a final's check measuring the hand-over's heard
  silence; until then the blind review and silencedetect on the MP4).
- **R474 After a video's first draft, Claude lists ideas for the intro's overlay videos.** For each video, two or three
  ideas for G22's richer opening art, each landing on the intro's own words, with its method, cost and Claude's pick,
  leaning to the higher-quality routes (Blender, Abacus art), since David wants the intro's pieces at a higher quality
  than the body's. Nothing is made until he picks; then idea videos, as G22 says. *David, 2026-11-06* ("When you finish
  the first stage of production ... please return list of ideas for overlay videos on intro. Usually those are vids that
  I like to be of higher quality if possible."). [house] *Enforced by:* CREATE_A_VIDEO (the first draft's hand-over).
  First: `research/overlay_build/tj1_intros/IDEAS_r1.md` (Tableau Journey 1, 01-A to 01-D).
- **R475 A Tableau video keeps the course's sheet titles, instructions and all.** R472 is withdrawn: the start workbook's
  titles stay as the course wrote them, in every Tableau video. `plain_titles` stays in the code, off. *David,
  2026-11-06* ("I've changed my mind. Keep those titles on."). [house] Replaces R472.
- **R476 Every note David gives on a video is checked for a rule beyond that video,** without contradicting the
  rulebook. This sharpens R273's "generalise first": the review file answers, for each note, one of three things, with
  the rule's number and a one-line synopsis: (1) an instance of an existing rule, so the rule stands and its check is
  tightened where the check missed it; (2) a new general rule (VIDEO_RULES Part 1, with its check), written only after
  the rulebook has been searched for one it would contradict; (3) this video only. A video's override of a general rule
  stays `[video: <exercise>]` and is never codified for other videos; a note that would contradict a standing rule
  for every video goes to David as a question before anything is written. *David, 2026-11-06* ("Let's make a rule that
  looks for rule opportunities ... We need to be careful not to contradict other rules. ... a single video may override
  a given rule, but we wouldn't want to codify that rule over multiple videos."). [global] *Enforced by:* review (each
  round's review file); first: Map's and Dashboard's round-1 notes (R477 to R480).
- **R477 A caption is placed for everything that will appear under it while it's up,** not only what's on screen when
  it appears: a menu, a submenu, a dialog or a tooltip that opens during its line (C2's "what changes on screen",
  read ahead). Where the place it would take is about to be covered, it takes a free fixed spot (C3's order), the
  bottom right first when the work is on the left or in the middle (C8). *David, 2026-11-06, on Map round 1* (00:44:
  "the CC is in the way of a menu path ... anticipates where a CC needs to go ... the CC could go in the bottom right
  corner"). [global] *Enforced by:* to build (the planner and the line check test each caption's spot against what
  changes on the recording over the caption's whole span, its activity map, not its first frame); until then each
  video's `caption_spot`.
- **R478 Map round 1, David's notes.** 00:44: the caption goes bottom right, clear of the Geographic Role submenu's
  path (R477). 00:52: the rectangle frames all of "State/Province", not "Prov" (P4, an existing rule; its check
  missed it and is tightened, to build). 01:03: no mark on the Detail button while the line says "Tableau puts a dot on
  each state"; the line instead points out Dest State Name's icon on the Marks card, matching the Detail button's icon
  (an arrow or a rectangle on that icon), in words like "We can tell Dest State Name is on Detail, because its icon
  matches the Detail button's." (one focus at a time: P5 and P7 stand; the wording is this video's). *David,
  2026-11-06* (his notes on `final_remotion_r2`). [video: tj1_01c_map]
- **R479 Dashboard round 1, David's notes.** 00:36: "Here's an empty one" becomes "Note that the Flights Dashboard is
  currently empty." (W36, R480). 01:52 and the rectangles before it: each frames the whole map, with the view wide
  enough to hold it (P4, an existing rule; its check missed it and is tightened, to build). *David, 2026-11-06* (his
  notes on `final_remotion_r2`). [video: tj1_01d_dashboard]
- **R480 Something new on screen is named by its on-screen name,** not "one", "it" or "this" ("Note that the Flights
  Dashboard is currently empty.", not "Here's an empty one."); later mentions may be brief (W13). *David, 2026-11-06,
  on Dashboard round 1* (00:36). [global] *Enforced by:* the second reader (W11); VIDEO_RULES W36.
- **R481 David's clone says "Tableau" as written.** Of the three readings (`research/voice_tableau_20261106/`), the
  plain word: `pronunciation_common.json` gives ElevenLabs no respelling (`by_engine`), and Andrew keeps "Tab Low".
  *David, 2026-11-06* ("All are fine. Let's go with plain."). [house]
- **R482 Every paid service's balance is reported with its spend.** When Claude reports a paid run, or a cost before
  one, it gives the account's balance after (or before) it, for each service: HeyGen's credits, ElevenLabs' credits
  (the free `/v1/user/subscription` read: used of the month's limit, and the reset date), Abacus credits, and
  OpenRouter's balance. *David, 2026-11-06* ("When reporting HeyGen credits, I think you tell me. Same should be true
  for 11labs."). [house] *Enforced by:* review (each report); `engines.ElevenLabs.account()` reads ElevenLabs'.
- **R483 Approved on 2026-11-06 for Tableau Journey 1.** (1) Intro previews of ideas A1, B1 and B2, C1 and C2, D1 and
  D2 (`research/overlay_build/tj1_intros/IDEAS_r1.md`), at $0 (Blender, Remotion); a paid step's cost goes to David
  first (R380). (2) Tableau's documentation fetched for the fact check (W10), from any source, code repositories
  included. (3) A check of the video-generation prices on Abacus and OpenRouter (reading prices only: nothing
  generated). *David, 2026-11-06* ("01-A Choice 1 / 01-B Choice 1 and 2 / 01-C Choice 1 and 2 / 01-D Choice 1 and 2";
  "Yes, please fetch whatever Tableau documentation you need"; "Can you check on Abacus and OpenRouter ... to
  determine other pricing?"). [approval]
- **R484 Hands-off work on the desktop is announced, and David can claim the machine from his phone.** Mapping,
  rehearsals and takes drive the real mouse; around each stretch the driver (Claude or a build agent) waits for the
  desktop and marks it busy with what and until when, and frees it after (`tools/desktop_status.py`: one owner at a
  time; David's hold stops any new stretch). Claude pushes a phone notice when a stretch starts and when the desktop is
  free, and keeps its own session idle (long work in the background) so a question from his phone ("can I touch the
  desktop?", "I need the desktop", "done") is answered at once. Touching mid-run stops the run (R467's guard): a
  retake, never damage. Builds that share the desktop take turns through the same lock. *David, 2026-11-06* ("I can
  ask you on the phone if/when I can touch the desktop ... set something up so that I can get a fairly quick
  response."). [house] *Enforced by:* `tools/desktop_status.py` (wait-free, busy, free, hold, release, show).
- **R485 A minute's warning, and a countdown on the main monitor, before Claude takes the desktop.** At least one minute
  before any hands-off stretch, a large graphic appears on the main (centre) monitor over whatever David is doing,
  on a transparent background and click-through so it covers and blocks nothing: "Counting down to work: 0:59 ..."
  ticking each second, then "Working: 1:59 ..." counting down to the stretch's estimated end, then gone. Flashing
  gently, visible from across the room, never obnoxious. It reads `tools/desktop_status.py`'s state; a new state
  "warning" with a start time comes before "busy". The phone ping goes out at the warning, not at the start.
  *David, 2026-11-06* ("Let me know at least a minute before you're going to take control ... a flashing, large,
  visible but not obnoxious graphic on the main monitor ... transparent background ... counting down to work ... then
  when it's working, it will say, working ... To completion."). [house] *Enforced by:* to build (next session: a small
  always-on-top, click-through overlay window, e.g. Python and Win32 layered window, started by the status tool).
- **R486 Connect, Bar Chart and Map, David's notes on round 1 (2026-11-06).** Connect 01:49: "Numbers like Flights,
  are measures": a spoken pause after "Flights" before "are" (in the spoken text; the caption keeps normal spelling,
  W9; W37). Bar Chart: "Bars are the quickest way to compare one number across many groups" becomes "Bars are the
  quickest way to compare a measure across many members of a dimension." (W38). Map: "... a map takes just a few
  drags" becomes "... a map is quick and easy to create." Dashboard 01:07 and 01:15: the Use as Filter icon is named
  as Tableau's help names it (the sheet's shortcut menu and its Use as Filter icon: *Use Actions in Dashboards*), not
  "the object menu". Bar Chart's intro: B1 is picked (preview 6, "looks great"). *David, 2026-11-06.* [video:
  tj1_01a_connect] [video: tj1_01b_bar_chart] [video: tj1_01c_map] [video: tj1_01d_dashboard]
- **R487 A field name that ends a sentence's subject gets a short spoken pause before the verb** ("Numbers like
  Flights - are measures"), so the field doesn't run into the verb; the pause is the voice's, the caption keeps
  normal punctuation (W9). Extends W31 (a field name starting a sentence). *David, 2026-11-06* (Connect 01:49: "Note
  the addition of the comma so that there is a pause between flights and are."). [global] *Enforced by:* the second
  reader; VIDEO_RULES W37.
- **R488 The narration uses the product's own terms, and never a word the product uses for something else.** In
  Tableau: measure, dimension, member (of a dimension), not "number" and "groups" (a group is a Tableau feature). A
  term a beginner may not know is defined once (W12, W13). *David, 2026-11-06* (Bar Chart: "we are trying to use
  Tableau terminology. A group, for example, means something different in Tableau."). [global] *Enforced by:* the
  second reader and the docs checker (the product's help as the glossary); VIDEO_RULES W38.
- **R489 02-A and 02-B, David's notes on their first drafts (2026-11-06).** 02-B (Table) teaches the hierarchy, 02-A
  only the group ("it's ok to cover 02-A in the second vid"); its series card is "Tableau Journey 1: Hierarchies";
  its intro is idea E1 (the map drilling from regions to states to a city, Blender). 01:47: when the line names
  "Other", an arrow or a highlight points at it (P1, an existing rule the build missed). The video also shows the other
  way to drill: hovering over the header in the view shows its + or − (as well as the pill's + on Rows). The closing
  line says "A hierarchy lets one visual ..." (not "table": hierarchies work on many chart types). 02-A's open
  questions (its series card name; the Central box missing Alabama and Indiana on purpose) aren't answered yet.
  *David, 2026-11-06.* [video: tj1_02a_groups] [video: tj1_02b_table]
- **R490 Tableau Journey 1's intro picks (R483's previews, numbered as David saw them in VLC).** Connect: A1 (5, the
  plug, then file, database and server). Bar Chart: B1 (6, as R486). Map: C2 (9, the field chip, the pin and the
  globe). Dashboard: D2D1 (14, the snap, then the clicks), with its map fixed: "Parts of Mississippi and Montana are
  carved out" (Blender's fill of those two outlines, `D/blender/dash_map.py`); "the map could just be 2D if that
  helps". Not picked: B2, C1, both C1+C2 cuts, D1, D2. A1 and B1 "need to be timed so that [they are] up on the
  screen for 1 to 2 more seconds": no new rule, G29 (the move after a pop-up waits for it) and G26 (a picture stays
  a second or two past its line), which the previews missed (the last piece lands 0.2 to 0.6 s before the avatar's
  move). So every picked intro holds its finished picture 1 to 2 s longer than the preview, by a longer pause before
  the roadmap sentence ("We'll work in two parts"), the move waiting for it, under S4's 2 s silence ceiling. *David,
  2026-11-06.* [approval] [video: tj1_01a_connect] [video: tj1_01b_bar_chart] [video: tj1_01c_map] [video:
  tj1_01d_dashboard]
- **R491 02-A's two answers.** The series card stays "Tableau Journey 1: Groups" (confirmed, as R489 implies). The
  Central box stays as built: rough boxes over the west, centre and east (the manual's steps 1 to 4), then the
  corrections in Edit Group (step 6: Alabama and Indiana dragged in from Other), which is what David described ("drag
  the mouse approximately in step 2, 3, 4 and then make corrections in step 6"); his question came from Claude's
  unclear wording, not from the video. *David, 2026-11-06.* [video: tj1_02a_groups]
- **R493 Avatar IV carries an oval stay for about 4 s at most.** The intro's Avatar IV render carries the oval's first
  stay, and the outro's its last (R205, R297), because a change of render in view shows as a jump; those stays ran 14 to
  24 s (Table 17 s and 16 s, about 17 of its 60 credits; Themes 24 s; Icon 14 s), at 31 credits a minute against
  Avatar III's 4. Each such stay now ends after about 4 s (the oval leaves; the next stay is Avatar III's), saving about
  6 to 15 credits a video. *David, 2026-11-06* (asked: "a prolonged Avatar IV will gobble up a lot of credits"; "Yes
  and I'd like to make this a rule"). [house] *Enforced by:* VIDEO_RULES' presenter row (4 s); the oval's placement
  (`pipeline.edit.pip`: `IV_STAY_MAX_S`, `iv_caps()`; `--iv-cap=0` only for a video whose renders predate R493); the
  render plan's totals show the saving (Table, measured dry: 60 credits to 49). Between the capped first stay and the
  next stay the oval is off (voice only).
- **R494 Tableau Journey 1, David's answers of 2026-11-06 (late morning).** R485's countdown is approved as shown
  (`tools/desktop_countdown.py --demo=10`: "looks good"). The intro holds (R490) take option 2 of
  `research/overlay_build/tj1_intros/HOLD_OPTIONS.md`: one short sentence after the art's last beat, the 1.7 s pause
  kept: Connect "Tableau connects to each of them the same way.", Bar Chart "Tableau does the rest.", Dashboard "All it
  takes is a few clicks."; Map unchanged. The picked art stands alone: no term card beside it in Connect, Bar Chart and
  Dashboard (G27's card is left out where the picked art shows the idea itself, as the previews did). Map: the Detail
  button's rectangle beside the icon's stays. 02-B: the other way to drill is shown in full (point at the header, click
  its minus, then its plus; ends expanded), and intro E1 is made as an idea video. *David, 2026-11-06.* [approval]
  [video: tj1_01a_connect] [video: tj1_01b_bar_chart] [video: tj1_01c_map] [video: tj1_01d_dashboard] [video:
  tj1_02b_table]
- **R495 02-A's intro is idea G1** (a 3D map of the lower 48 whose regions rise in the video's colours on "West",
  "Central" and "East", clipped together on "a group makes one"), made as an idea video first; its intro line stays
  as drafted ("...sort the states into three regions: West, Central, and East. The flight data has no region field,
  and a group makes one."). David gave the desktop for 02-B's header-drill mapping, rehearsal and retake (about 25
  minutes, behind R485's countdown). *David, 2026-11-06.* [approval] [video: tj1_02a_groups] [video: tj1_02b_table]
- **R496 02-B's intro is idea E1** (`research/overlay_build/tj1_intros/E/PREVIEW_E1_r1.mp4`: the gold lower-48 tile on
  "levels", Dest Region's three slabs on "region", Central's 19 states on "state", a pin on Dallas on "city", rolled up
  on "big questions", dipped to the pin on "small ones"), with R494's fix for its short hold: the sentence "A click
  moves between the levels." after "...big questions and small ones." and R490's pause before "We'll work in two
  parts"; the art alone, no term card (R494). *David, 2026-11-06.* [approval] [video: tj1_02b_table]
- **R497 An intro with opening art pauses before its roadmap sentence,** about 1.5 s of silence ("...and a group makes
  one. [pause] We'll work in two parts."), so the finished art holds while nothing is said; where the art's last beat
  lands on the sentence before, one short added sentence comes first (R494). House value: the pause before the
  roadmap's first word 1.7 s in all (`narration.pauses`, `pipeline.narration.pauses`, R490), under S4's 2 s ceiling.
  *David, 2026-11-06* (on the E1 and G1 previews: "there needs to be a pause, perhaps 1.5 seconds, before moving
  on"). [house] *Enforced by:* the intro's `pauses` entry on the left move's word; the stage's hold check (G29).
- **R498 02-A's intro is idea G1** (`research/overlay_build/tj1_intros/G/PREVIEW_G1_r1.mp4`) with the added sentence
  "We'll call it Dest Region." after "...and a group makes one." (R494's fix; R495's line otherwise as drafted) and
  R497's pause. *David, 2026-11-06* ("These two videos are fine except that there needs to be a pause").
  [approval] [video: tj1_02a_groups]
- **R500 An opening piece David passed in its idea video may come in while the series card is still up,** when its box
  is at least 48 px clear of the card's; the avatar label may then follow it or overlap it in time (R294 and G23 put
  pop-ups after the card and the label before them). G1 (02-A, R498) comes in at 3.6 s, under the card (to 6.28 s),
  and E1 (02-B, R496) at 8.75 s while the label flashes, exactly as David passed them. *Claude, from David's passes of
  2026-11-06; confirmed by David the same day* ("Yes"; R273: his call on one video, written as the general rule).
  [house] *Enforced by:* `pipeline.edit.stage.clear_of_series`: an aside's `series_why` names the approval, and its
  measured box clears the series card's by 48 px; without both, the stage stops as before.
- **R492 Pivot Table's round 1 answers, and straight on to the final.** (1) Line 11 (01:47) reads "Region and state are
  now in Rows, and the two measures are in Values." (2) Line p3.04 (03:19) reads "Under Values position, I'll choose
  Rows. Note that flights and cancelled stack under each state." (3) Line 9 (01:18, "Here, the visual types are folded
  into a single button.") stays as drafted: his notes didn't raise it (Claude's reading, put to him). (4) The opening
  picture is idea P1 (`research/overlay_build/qs1adpivot/intro_ideas_r1/IDEAS_r1.md`: Texas's row breaks into six
  rising year bars, a gold line and the green arrowhead), and the term card "Pivot table: one row, split by year" goes.
  (5) The extra-credit hint (05:30) "could stay up longer. It goes away before the sentence is completed ... things get
  kind of chopped at the end when they should be up for another second or so": no new rule, G26 (a picture stays a
  second or two past its line) and R185 already say it, as R490 found for Tableau's intros. The hint left on
  "Properties", mid-sentence, because its end was set to the boxed word (as Table's TB08, published that way); here
  every pop-up stays past its sentence, and G26 gets a measured check (a pop-up leaving before its sentence ends stops
  the round). (6) The fixes go straight into the final with his ElevenLabs clone and HeyGen, no review round between
  ("Do you think you can do the above and also call 11labs and heygen? If not, I'm willing to look at another round.").
  (7) HeyGen: up to 70 credits without another stop (R242's badges total read before each Submit; over 70, ask). The
  estimate put to him: ElevenLabs about 2,800 to 3,000 credits (Table 3,036), HeyGen 50 to 65 (Table 60, Icon 48).
  *David, 2026-11-06* ("I approve."). (8) P1's preview (`intro_ideas_r1/PREVIEW_P1_r1.mp4`, its panel mostly empty
  above the tile for about 2 s, as built) passed: "I think that looks good." (9) Line 9 (01:18) stays: "This is fine with Andrew".
  (10) Table's published hint (TB08, 06:08.8, the same early exit): "Yes, that is a problem. It shouldn't fade until
  after the word 'pane'": fixed under G26 (a span render, then a new private upload). (11) The manual's step-3 note ("On
  a duplicated sheet the visual types are collapsed into this one button", contradicted by the original sheet, m01):
  "Please fix it." (12) Once the fixed Table is uploaded private, the old private upload (<UNLISTED_VIDEO_URL>) is
  deleted: "Delete the old one". *David, 2026-11-06.* [video: qs1_addendum_pivot] [video: qs1_addendum_table] [approval]
- **R499 A mark still about the thing the next line clicks stays up through the zoom; it isn't drawn again.** Pivot
  Table round 1 drew a box on the folded "Table >" button at "single button" (01:21), released it, zoomed in on the
  button and drew a box on it again for the click (01:24). P1 already says nothing is marked a second time, and P5 that
  drawn marks grow with the zoom; no rule forbids zooming in on a drawn mark. Now such a mark is held through the
  camera's moves until the later step's click, as that click's mark, fading as the pointer heads off to click; the
  clicking step draws none of its own (`until_click` on the mark, `pipeline.edit.plan`). *David, 2026-11-06* ("It would
  be ok if the rectangle is drawn at 01:21 and simply stays on the screen as the zoom in happens. Do we have a rule that
  says don't zoom in on a drawn object?"). [global] *Enforced by:* the steps (`until_click`); a measured check of the
  same box marked in two lines in a row, to build. Pivot's value: p1.09's box held to p1.10's click. [video:
  qs1_addendum_pivot]
- **R501 The avatar's face never jumps while it is held still on screen.** A one-frame jump in what viewers see of the
  avatar, whether a render's own snap in a silence (HeyGen's Avatar IV makes them) or a change from one render or
  engine to another, falls inside a move (the zoom into the oval, the grow back, a fade), where the motion hides it.
  Found on Pivot Table's final: the intro's Avatar IV render snaps at 00:00:31:05 (its own frame, render 32.08 s; not a
  change to Avatar III, whose ovals start at 01:16), 0.18 s before the zoom into the oval at 00:00:31:10; a smaller
  one at 00:00:22:20, in the pause before "We'll work in three parts". David: "If that shift can happen during the
  shrink down, I don't think it will be noticable." Pivot was published as it is. *David, 2026-11-06* (the check:
  "Yes"). [global] *Enforced by:* VIDEO_RULES X10; `pipeline.edit.face_jumps` (a jump: one frame over 8 grey levels
  of the face's mean change, three times the median of the silent frames among the 6 before it, the next frame back
  under 60% of it, the render's sound quiet from 3 frames before to 0.3 s after, so a head that drops as the mouth
  opens to speak isn't one; a render with no sound stops) and `stage.plan_quick` through `face_jumps.judge`, for the
  stage and the final alike: a jump up to 0.5 s before the zoom into the oval starts the zoom 0.1 s before it, its end
  kept on the Part 1 card (Pivot's: 31.35 s for 0.6 s became 31.07 s for 0.87 s); one within 0.1 s before any move
  goes with it; one in the oval is listed; any other at full frame or in the left third stops, unless the steps file's
  `stage.face_jumps_ok` gives David's reason (an entry with no reason, or matching no jump, is listed as unused).
  Calibrated on the 26 Avatar IV intro and outro renders on disk, each hit looked at frame by frame: two snaps on a held
  shot, Pivot's (10 to 12 levels) and Level-Aware's outro 2.0 s into the left third (13.5; a rebuild of that video now
  stops there until David waives it or it is re-rendered); at 6 levels a blink's end and the eyes darting came in too.
  The second "smaller one at 00:00:22:20" above is the avatar starting to speak, not a jump. Fable's R108 review:
  `research/reviews/pivot_round2/FABLE_R108_r501_r502.md`.
- **R502 A sentence split across two lines keeps a sentence's pace.** Where a line ends mid-sentence (a comma, or no
  stop) and the next line finishes it, the silence between them is at most about a comma's pause (house value 0.8 s),
  not S4's 2 s ceiling for silence between sentences. Found on Pivot Table's final: 1.46 s at 00:00:51:26, between
  "From the tab's menu," and "I'll choose Duplicate" (the second line waits for the menu to open and its box to draw).
  David: "That's a bit too long ... my issue is that this is in the middle of sentence." Pivot was published as it
  is. Measured on the 20 latest rounds: 135 such joins, median 0.28 s, 33 over 0.8 s (most 1.2 to 1.6 s, each a wait
  for the screen). The fix, in order: shorten the screen's wait in the footage (a cut or speed-up, T1); start the next
  line's first words during the wait, with what it names still said after its mark is drawn (P-rules); or end the
  first line's sentence at its step (a wording change, so a script change for David's approval). *David, 2026-11-06*
  (the 0.8 s, Claude's value from the measures: "Yes"). [global] *Enforced by:* VIDEO_RULES S14;
  `plan.mid_sentence_silences` (a line ending on a comma, a colon, a semicolon, a dash or with no stop: only a full
  stop, a question or exclamation mark or an ellipsis ends the sentence, so "Then the same for the western group:" is
  held to it too; the pacing's `mid_sentence_max_s`, default 0.8 s): the planner's warning, `checks.check_mid_sentence`
  in the measured checks' voice group (so the line check fails on it) and a stop in the overlay precheck. It finds the
  33 joins measured above and 2 after a colon in Tableau 02-A, 35 in all.
- **R503 Two terms taught as a pair get a card each, in step with their marks.** When a line defines two contrasted
  terms, each shown by something on screen, each term gets its own card, coming in with the mark on the thing that
  shows it; both cards and both marks stay up together to the end of the line, the cards in the order the screen
  shows their things. Instance: Connect 01:45 to 01:55, where one card, "Dimensions and measures: fields that describe,
  fields that count", becomes "Dimensions: fields that describe" with the Reporting Airline rectangle and "Measures:
  numbers Tableau adds up" with the Flights rectangle, Dimensions above Measures as in the Data pane. *David,
  2026-11-06* ("we should split this out into two cards ... These should both be on the screen and should have
  rectangles that are synched with the rectangles that currently go over Reporting Airline and Flights"; "Measures:
  numbers Tableau adds up" is fine, matching Bar Chart's definition). [house] *Enforced by:* VIDEO_RULES G21; the
  exercise's overlays (`exercises/tj1_01a_connect/overlays_review.json`) and marks (`make_steps.py`).
- **R504 Bar Chart's round 3 notes: the measure and dimension reminders, and members.** 00:52: "A number like Flights
  is called a measure. A measure is a number that Tableau can add up." ("number" explains the term, so R488 isn't
  broken; the Measure chip stays). 01:05.6: "A field like Reporting Airline is called a dimension. A dimension is a
  field that describes the data. Each airline listed here is a member of the dimension." The Dimension chip covers the
  first two sentences; on the third a rectangle goes round the airline names down the view and a card says "Members
  are the unique values in a dimension." R487's spoken pause after "Flights" and "Reporting Airline" stays. A term an
  earlier video defined is reminded in a short sentence of its own (W34: a video stands alone; W12: a definition gets
  its own sentence). *David, 2026-11-06* ("Granted, dimensions and measures were defined in the first video above.
  However, i think a quick reminder is warranted here."; the members sentence as Claude reworded it: "sure").
  [video: tj1_01b_bar_chart] *Enforced by:* `exercises/tj1_01b_bar_chart/make_steps.py`, its overlays.
- **R505 A card that must be read isn't cut short by the next line.** Where a card needs longer than its line leaves
  before the next line starts, the next line waits (a pause, R490's `pauses`) and the card fades in that pause, never
  under the next line's words. Instance: Map's Keep Only card stays through "and Tableau adds a filter for them." and a
  1.5 s pause, fading in it, before "Last, I'll drag Flights onto Color," (about 01:40). *David, 2026-11-06* ("We
  should keep the overlay card up longer ... keep it up until 1:40 and pause just that additional 1 or 1.5 seconds
  before fading and starting in on the next text"). [house] *Enforced by:* VIDEO_RULES G26; the exercise's overlay
  (`until_word`) and the next step's `pauses`.
- **R506 Tableau Journey 1 round 3: passes and answers.** Dashboard (01-D) r5 passes ("Looks good"). 02-B's Drill
  down card, up 02:37 to 02:46, stays ("Plenty of time for the viewer to read."). Connect's Open dialog path ("New
  Volume (D:) > Tableau Journey 1 > Class Assets") is fine. Everything David didn't mention in Connect r3, Bar Chart
  r5, Map r6 and 02-B r2 passes (Claude's reading, said to him and not contradicted). R500 is confirmed. *David,
  2026-11-06.* [approval]
- **R507 The clone voices a round before HeyGen renders it.** HeyGen lip-syncs to the final audio, so a line voiced
  again after HeyGen means paying for that render again. A video whose words or timing still change gets a round in
  David's ElevenLabs clone (the still picture for the avatar), which he watches; HeyGen renders only audio he has
  passed. The re-timing after a new voice is automatic (marks, cards and captions are tied to words). *David,
  2026-11-06* ("Yes. At least I think so. ... Probably makes sense to do when there's just a few calls back to 11labs
  that might be requried."). [house] *Enforced by:* VIDEO_STATUS's next steps; R242's credit total before any render.
- **R508 Every spoken line is a complete sentence, checked before it is voiced.** W1 and W27 already say it;
  shorthand still got through ("Back to the regions." in 02-B). A bare phrase, a list after a colon ("Connect to Data,
  Microsoft Excel, and then MonthlySummary") and place words tacked onto a sentence's end become full clauses. *David,
  2026-11-06* ("The script should be in complete sentences. There are places where it's a bit of a shorthand which
  really sounds odd out loud. Example, 02-B Hierarchies. '... and I'll click it. Back to the regions.' Should be
  somethign like, '... and I'll click it. This collapses the view back to the regions level.'"). [global] *Enforced
  by:* VIDEO_RULES W27; the script lint's fragment check (`pipeline.narration.script`, W27, a warning before
  voicing); the script stage's checklist reviewer (R512).
- **R509 The camera spares the viewer whiplash, with the phone first.** A wider view held under 4 s (was 1 s, K6)
  between two zoomed shots that share part of their view becomes one shot or a pan; a zoom in held under 1.5 s before
  going straight back out is dropped. The phone floor (K7, K11: what a line names or clicks is readable on a phone)
  wins over both; within it the planner takes the gentlest path (zoom out only as far as a result needs, a pan and a
  zoom as one move, an icon with no text zoomed only enough to be seen). Measured on round 3: Bar Chart 01:28 (out
  2.9 s and back), Map 01:03 and 01:33 to 01:42 (four zooms in 10 s), Dashboard 01:09 and 01:35; zoom changes a
  minute, Connect 3.3, Hierarchies 3.0, Map 6.7, Bar Chart 7.7, Dashboard 10.2. *David, 2026-11-06* ("Sometimes,
  there will be a zoom in on a given point of the screen folllowed by a quick zoom out and then a quick zoom in to
  another place on the screen quite close to the original zoom in. ... We don't want to whip lash our viewers."; the
  4 s and 1.5 s: "Sure"; "I think it is more important to see things on the phone. That said, I still think we can
  pan and zoom more efficiently and give our viewers less whiplash while still serving those on the phone."). [global]
  *Enforced by:* VIDEO_RULES K1, K6 (Part 2's values); `pipeline.edit.camera.no_bounce` (`BOUNCE_HOLD_S`), the short
  zoom's drop; the line check reports zoom changes a minute.
- **R510 The presenter appears at least about once a minute.** In the main body a voice-only stretch lasts at most
  about 60 s; the oval comes back, in Avatar III, at the clearest spot within it (amends R493, where the oval stayed
  off from the capped first stay to the next). Measured on round 3: Dashboard 108 s (00:37 to 02:25), 02-B 58 s, Bar
  Chart 46 s, Map 39 s, Connect 19 s. Avatar III costs about 4 credits a minute. *David, 2026-11-06* ("It would be nice
  to not have too much time with voice only ... Avitar III is pretty cheap so making sure that it's up at least once
  a minute seems ok."; Claude found no better number than his 60 s). [house] *Enforced by:* VIDEO_RULES X6 (Part
  2's value); the oval's placement (`pipeline.edit.pip.fill_gaps`, `--max-voice-only`; where no corner is clear, a
  warning, and the case goes to David: Dashboard round 4).
- **R511 A field a line drags is outlined as its name is said, unless the drag is one of a run.** A drag that stands
  alone gets a rectangle on its field as the field's name is spoken, gone as the pointer picks it up (R372: nothing
  is boxed while it moves). A run, the same action on two or more items back to back (the fields added to a
  hierarchy one after another), gets no rectangle per item: the pointer's path shows each (P1's repeat exemption).
  Instances: 02-B's hierarchy drags (00:53, 01:17, 01:25) stay unmarked; Dest Region to Rows (01:38) and Dep Delay to
  Text (01:57) get one; Bar Chart's and Map's drags get one; Dashboard's two sheet drags, a run, stay as passed.
  *David, 2026-11-06* ("Drawing a rectangle around every field as it is said when there are multiple fields begin
  addressed at once is pedantic. For a stand alone field, yes, of course. ... For many fields to which we are doing
  the same thing back to back... no."; "two or more" is Claude's reading, said to David). [house] *Enforced by:*
  VIDEO_RULES P1; each exercise's marks (`make_steps.py`).
- **R512 Rules are kept by checks and checklists, not by reading.** Of the 135 rules indexed on 2026-11-05, 75 had a
  check, 42 relied on a reader noticing and 12 checks were never built; today's misses were one of the 42 (complete
  sentences), one check with too loose a number (the zoom's 1 s) and one rule that didn't exist (the presenter's
  60 s). So: every rule that can be measured gets a check, today's three first (R508's fragments, R509's zoom limits,
  R510's 60 s), then the rest one at a time; and each stage's judgment rules go to a fresh reviewer as a checklist
  (the script's 20 before voicing, the overlays' 16, the edit's 5), answered for every line in a file David can skim.
  VIDEO_RULES.md stays the one source; the index (`rules.yaml`, by stage and how each rule is checked) is generated
  from it. No database or binary: the format isn't the problem. *David, 2026-11-06* ("Is the reason we had some rule
  breaking here because we didn't put these latest rules in the script? Should we put the rules in a database? ... We
  could put them in binary for all I care."; to Claude's plan: "Sounds good."). [global] *Enforced by:* VIDEO_RULES
  V1, V2; `tools/rules_checklist.py`; the index regenerated from the rulebook.
- **R513 02-B's round 2 notes.** "Back to the regions." (03:01) becomes "This collapses the view back to the regions
  level." 02:30's plus-click line says where before the action: "Up on the shelf, at the left of the Dest Region pill,
  I'll click the plus sign." (W2). *David, 2026-11-06* ("That sounds ok to me."). [video: tj1_02b_table] *Enforced
  by:* `exercises/tj1_02b_table/make_steps.py`.
- **R514 Tableau Journey 1's next-round scripts are approved as written.** All 22 rewrites in
  `research/reviews/tj1_round4/SCRIPTS_for_approval.md` (items 1 to 4 and 6 to 23; item 5 was withdrawn and its line
  stays as passed), including 02-A's five (8 to 12), the fresh checklist reviewer's (13 to 23) and the four that end a
  sentence at its step for R502's 0.8 s (15, 17, 19, 20); the spoken pauses W37 and W31 already require go in as
  applied. Item 24 ("one visual" or "one view" in 02-B) wasn't answered, so R489's "one visual" stands. The clone
  voices these lines next (R507). *David, 2026-11-06* ("I approve."). [approval] *Enforced by:* the exercises'
  `make_steps.py` and avatar files (each changed line commented "R514 <item>").
- **R515 Tableau Journey 1's round 4 answers.** Passed for HeyGen: Connect r5, Bar Chart r6, Map r7, Dashboard r6 and
  02-B r3. The pause before "Let's recap." stays at the clone's 1.2 to 1.3 s in these five (the aim is 1.7 s). 02-A's
  items 25 to 29 in `research/reviews/tj1_round4/SCRIPTS_for_approval.md` are approved. HeyGen renders as R347 and
  R493 say (Avatar IV intro and outro, each carrying about 4 s of the first or last oval; Avatar III in every other
  oval): 214 credits for the five, against the 397 David read on HeyGen's page. Claude's alternative, switching to
  Avatar III at the moment the intro shrinks into the oval, is declined: about 16 of the 214 credits saved, against an
  engine change inside a move in the video's first 35 s, never seen. HeyGen waits for David's go. *David, 2026-11-06
  evening* ("Ready for Heygen" on each of the five; "I do" to the recap pause; "25 - 29 are fine"; "Keep current
  plan"; "397 credits left on Heygen"; "Hold off on HeyGen"). [approval] *Enforced by:* 02-A's `make_steps.py` and
  avatar file (items 25 to 29 commented "R515"); `pipeline.edit.pip_render plan` (the engines and the 4 s carry).
- **R516 Dashboard keeps voice only from 00:35 to 02:24.** 109 s without the presenter, an exception to R510's minute:
  its keep-clear list ("the dashboard and its legend") blocks every corner over that stretch (X6), so no stay fits.
  *David, 2026-11-06 evening* ("Correct", to "accept voice only for this one video"). [video: tj1_01d_dashboard]
  *Enforced by:* `runs/tj1d_20261105_full_take01/pip_review_r6`, the placement as built.
- **R517 A repeated routine is said as a whole, not click by click.** A routine of several clicks (select, Rename,
  type, Enter) walked through in full once gets, each time it repeats, one or two short whole sentences (R387), not a
  line a click. Its clicks play at real speed and unmarked, the travel and the waits faster (R374), and the shot that
  framed it the first time holds through it: no zoom in for each click and back out for the next line. Amends R374's
  "each named in a short line" for routines; a single repeated choice (one menu pick) keeps R374's short line. It is
  R341 within a video. *David, 2026-11-06 evening* (02-A r2 at 02:31: "The first region that is named can go through
  all the detailed steps but the next two really shouldn't. I think we have a rule about that."; to Claude's "East
  keeps its full detail, West and Central get a sentence": "I agree"). [global] *Enforced by:* VIDEO_RULES T10; the
  script's checklist review (`tools/rules_checklist.py script`); the plan's S4 warning (the silent clicks under 2 s).
- **R518 02-A's round 2 notes.** 01:49's "and drag Indiana in too" becomes "and drag Indiana in as well." (David's
  words). 02:07's zoom in and straight out: the Edit Group dialog stays framed whole from West's line to Central's
  Enter (`whole` until each group's Enter key, not the next click, which K5 takes as the dialog closing). 02:08 to
  02:30, by R517: East keeps its four lines; West says "I'll do the same for the western group." and, as it types,
  "I'll call it West."; Central "Last is the central group, which now has Alabama and Indiana." and "I'll call it
  Central." Two short sentences each, not the one David passed ("I'll do the same for the western group and name it
  West."): one sentence left the Rename, typing and Enter silent for 4.1 s and 5.3 s (S4's 2 s). The stretch runs
  15.8 s against r2's 22.3 s. *David, 2026-11-06 evening* (on
  `runs/tj102a_20261106_full_take01/final_remotion_r2`; `research/reviews/tj1_round4/02A_r2_NOTES_for_approval.md`).
  [video: tj1_02a_groups] *Enforced by:* `exercises/tj1_02a_groups/make_steps.py` (commented "R518").
- **R519 Tableau Journey 1, the evening's calls: 02-A passes, the extra credits, the overnight run.** 02-A's round 3
  passes (`runs/tj102a_20261106_full_take01/final_remotion_r3`), its two short sentences each for West and Central
  included. The Tableau videos get the manual's extra credit as R361 says; the one-shots' briefs had missed it. 01-D
  gets its "Extra Credit Flights Dashboard" as a Part 4 in a new round, and its passed r6 stays untouched as the
  version without, in case the new one doesn't work; David picks one, and HeyGen for 01-D waits for that pick. HeyGen
  tonight for the other five passed videos (01-A r5, 01-B r6, 01-C r7, 02-A r3, 02-B r3; 217 credits of the 397 on
  HeyGen). Overnight, in a new session from the thread's handoff: the first drafts of 02-C, 02-D, 03-A, 03-B, 03-C and
  03-D in that order, each with its extra credit where the manual has one (02-D, 03-C, 03-D). *David, 2026-11-06,
  about 21:15* ("Looks good. The two short sentences each are fine."; "Let's try to add that extra credit to 01-D.
  Let's create two vids of 01-D one with extra credit and one without in case it doesn't work."; "I think I agree with
  everything."). [approval] *Enforced by:* the thread's handoff (`NEXT_SESSION_AIDrivenVideo_tableau.md`); each new
  exercise's `BRIEF.md` (its Extra Credit in scope, R361).
- **R520 A drawn box covers everything it is about.** All the rows, cities or bars a line names go inside the box
  (the axis does not), with P4's margin, unless something that must stay clear would be covered. From 2026-11-07 on:
  videos already passed aren't redone for it. Instances: 03-C 00:44 (the box stopped at Bangor, Maine, with three
  cities below it), 02:44 and 03:16 (the bars). *David, 2026-11-07* ("the rectangle that is drawn over our
  destination city name only goes down to Bangor, Maine. And there are three cities listed below that are not
  displaying."). [global] *Enforced by:* VIDEO_RULES P4; the box-cover check (`pipeline.edit.checks`, `box_cover`).
- **R521 A caption never hides what is pointed at or drawn, or the dialog being talked about.** This holds even when
  the part under discussion is itself clear; keeping the caption close to it comes second. A caption may run three or
  four lines to fit a free corner. Where no spot is free, partly covering a dialog is accepted. Instances: 03-C 00:43
  ("Note that the bullet sheet is still empty", lower left, three lines) and 01:56 (lower left); 03-B 01:44, 02:38 and
  02:48 (lower left, four lines); 03-D 02:43 accepted as it is. *David, 2026-11-07* ("the closed caption is currently
  interfering with the dialog box that is up. And we have plenty of space on the left-hand side"; "It could go to four
  lines"). [global] *Enforced by:* VIDEO_RULES C2, C3; the caption-over check (`pipeline.edit.checks`,
  `caption_over`: a caption over a mark's box or a dialog's box while either is up); the per-line caption override in
  each exercise's overlay data (`caption.corner`, `caption.lines`).
- **R522 A box's line clears text, an arrow replaces a box that would hide its mark, and a wide stroke is only for a
  magnified inset.** A box whose stroke would run through text moves a little to clear it where a small move can
  (03-D 01:52, "Dest Region"). A box that would cover the mark it is about becomes an arrow whose tip touches the mark
  (03-D 04:42, the orange mark). On the screen and on pictures of it, boxes keep the normal stroke; the wide stroke
  goes only on a magnified inset (03-C 03:16, 03:27). *David, 2026-11-07* ("it might be pretty difficult to actually
  draw a rectangle that's not going to go through some text"; "maybe we need to draw an arrow there instead ... Make
  sure that the tip of the arrow is directly pointing to the orange mark."; "that stroke will need to be thinner").
  [global] *Enforced by:* VIDEO_RULES P3, P5; review.
- **R523 A term card stays up long enough to read.** It comes in a beat before its word and holds to the end of the
  sentence that names it; cards shown together leave together. Instance: 03-B 01:20 to 01:28 (Measure Names in at
  about 01:20 for the words at 01:21, Measure Values before its words, both held until "Measure Values holds their
  values" ends, both fading together as the zoom starts). *David, 2026-11-07* ("They should both fade out. ... We
  could have these actually pop in just before we say the words."; "Make sure that that sentence is completed. And
  then as we're zooming in, we can fade out."). [global] *Enforced by:* VIDEO_RULES G21, G32; review.
- **R524 The camera lets a drop land, pauses after it, and zooms once.** A drop is seen landing before the camera
  moves on (03-B 00:45: Dest Region onto Rows before the pan). After a drop the camera holds a moment before it zooms
  in, even if that adds a little space between words (03-B 00:53 to 00:56). One zoom goes straight to its target,
  never in and then back out a little (03-D 02:27 to 02:28). *David, 2026-11-07* ("we do need to see it arrive in the
  row shelf before we pan down. Yeah, I'm feeling a little bit of whiplash here."; "Even if there's a little bit of
  extra spacing there in our words."; "There's no need for the double zooming effect there, just zoom in right to
  where we want."). [global] *Enforced by:* VIDEO_RULES K1, K15; the camera checks (`pipeline.edit.checks`,
  `zoom_back`: a zoom whose scale goes in then reverses within 1.5 s; `drop_hold`: a camera move starting within the
  house hold after a drop lands).
- **R525 The first mouse button or modifier key a video needs gets a gentle card, and the Mac key is named once.**
  The first time a step needs a mouse button other than the plain left click, or a modifier key, a card flashes two or
  three soft pulses (never harsh): the mouse with that button lit, or the key beside its Mac equivalent. The line
  names the Mac key once ("Ctrl, or Command on a Mac"), and the on-screen text says "Ctrl/Command + drag". A later
  video may say it once more. Instances: 02-C 01:24 and 01:28 (the right-button drag), 01:57 (Ctrl). *David,
  2026-11-07* ("we also want to have that gently flashing overlay with a picture of a control key or Windows and a
  picture of a command key or Mac"; "We'll say it here. We might say it once in a future video, like the next time it
  comes up."). [global] *Enforced by:* VIDEO_RULES G33, W39; the house's mouse and key cards (`remotion/`, the
  overlay kit); review.
- **R526 A picture shown as an aside is big enough to read.** The camera zooms out less far, and the avatar's oval
  steps aside where it would be in the way. Instance: 03-D 04:20 (the extra credit's picture). *David, 2026-11-07*
  ("that image that pops up on the screen is a little small and hard to read. ... it could be larger. ... we don't
  have to be zoomed out so far."). [global] *Enforced by:* VIDEO_RULES G34 (with G3's floors); review.
- **R527 A magnified inset appears only when its line talks about it, and its box is drawn twice at once.** It fades
  in on its line, not before. The box on the inset and a box on the same spot of the screenshot are drawn at the same
  moment, the screenshot's with the thinner, normal stroke. Instance: 03-C 03:20 to 03:27 (the menu bar's inset, with
  Analysis boxed on both). *David, 2026-11-07* ("Let's not have it there until it's being addressed. And when it's
  being addressed, I want it to fade in."; "simultaneously draw a rectangle around analysis here"; "that stroke will
  need to be thinner"). [global] *Enforced by:* VIDEO_RULES G35; review.
- **R528 The opening art may take the larger right side, with the avatar shrunk to the lower left.** Where the left
  third is too cramped for the opening art, the avatar shrinks to the lower left of the frame and the art uses the
  larger space on the right. Not required; for cases that need the room (03-C's K1 first). *David, 2026-11-07* ("it
  would, I think, be okay if we shrunk the avatar down to the bottom left-hand portion of the screen. And then
  utilize this larger amount of space on the right-hand side. I'm not saying that we have to do that."). [house]
  *Enforced by:* VIDEO_RULES X7 (Part 2's layouts); the stage's checks (C7, X7) on the new layout.
- **R529 Tableau Journey 1, the review of 2026-11-07: titles, uploads, Blender, and the batch's limits.** 01-B r7,
  01-C r8, 02-A r4 and 02-B r4 pass and go up private, titled "Tableau Series | Journey 1: <the series card's exercise
  name>" ("Tableau Series | Journey 1: Bar Chart", "... Map", "... Groups", "... Hierarchies"), with the AI-avatar flag
  on and R334's line first in the description, as the Table and Icon uploads. 01-A after its fix (01:24 to 01:29 of
  r6, the preview grid still loading) and 01-D r10 after its HeyGen run go up private if every check passes, with a
  to-do for David to watch them. Gemini Omni is declined: the intro art is made in Blender (02-C H1, 02-D D1, 03-A I1,
  03-B H1, 03-C K1, 03-D D1), with a look at Blender repos, add-ons and libraries that would make it faster or better.
  The overnight decisions David didn't mention stay as built: the series card wording ("Highlights", "Paired Bars"),
  02-D's open-menu picture, 03-B's Part 1 rebuild, 03-D's routes around the double-click, 03-C's picture and gray. The
  finished-product picture on the outro is a contact sheet on two videos first (R249), not built into the round 2s.
  Module 04's first drafts only while the batch would otherwise sit idle on its own renders. Caps: HeyGen about 41
  credits (01-D only), ElevenLabs up to 25,000 credits, nothing else paid. *David, 2026-11-07, about 10:45*
  (`research/reviews/tj1_david_20261107/BATCH_PLAN.md`, "David's answers"). [approval] *Enforced by:* the batch plan;
  `docs/VIDEO_STATUS_TABLEAU.md`.
- **R530 A fixed final may go up private on its checks, and a batch's review items reach David together.** When David
  has passed a video but for a named fix (or a HeyGen run on a round he passed), the fixed final goes up private once
  every check passes, and the batch's review file carries a to-do for him to watch it at the fixed moment. Everything a
  batch run without him produces for his review reaches him at once, at the end, in one file, with the review windows
  ready: nothing piecemeal. *David, 2026-11-07* (the batch plan; "review items at once"). [house] *Enforced by:* the
  batch's review file (`MORNING.md`); R5 (private only).
- **R531 Tableau Journey 1's six uploads go unlisted.** 01-A Connect, 01-B Bar Chart, 01-C Map, 01-D Dashboard, 02-A Groups and
  02-B Hierarchies, uploaded private on 2026-11-07 (R529), are set to unlisted, the AI-avatar flag kept on. New uploads stay
  private (R5) unless David says otherwise. *David, 2026-11-07, about 17:30* ("Please set uploaded videos to unlisted and
  return links."). [approval] *Enforced by:* `research/reviews/tj1_batch_20261107/uploads/set_unlisted.py` (each result in
  `<key>_unlisted.json` beside it); `docs/VIDEO_STATUS_TABLEAU.md`.
- **R532 The frame's space goes to what the viewer must read now (screen space as a first principle).** Everything is
  as large as its room allows, and no card or frame keeps an empty band that something on screen could use. Its place
  among the picture and camera rules: (1) never cover what the line is about (G13); (2) readable on a phone (K7, K11);
  (3) use the space; (4) close to what is being discussed (G14); (5) a calm camera (K6). The rules already about size
  sit under it, each keeping its floor and gaining a space measure: G3, G28, G34, K7, K11 (with R469's bigger app text),
  X7 with R528, and C3's longer captions. Its card case: a card's picture uses the card's space, the subject as large
  as the card allows with no wide empty band across it; a piece may run partly off the card's edge as it moves in;
  where two layouts are possible, the one that fills the card wins. Measures, reported in the line check and in each
  review file, worst first: a card's largest empty band (over a quarter of its inner height or width fails, a starting
  value); a picture's scale against the largest that fits its free area; the stage's roadmap and recap cards' fill;
  the camera's subject's share of the frame at rest against the phone floor. The blind reviewer's checklist (R512) asks
  "where is space wasted?". Instances: 02-D 00:11 to 00:15 (D1's empty top), 03-D 00:14 to 00:17 (D1 zoomed further),
  the outro sheet (MORNING.md of 2026-11-07, section 4). The six videos already uploaded aren't redone for it.
  *David, 2026-11-07* ("we have all of this space that is just not being utilized at the top of our card ... I would
  size the map bigger and that drop down card bigger as well"; "It all has to do with how we're utilizing our space");
  proposal A approved 2026-11-09 ("Proposal A looks fine"). [global] *Enforced by:* VIDEO_RULES F1, G36;
  `pipeline.edit.space` (`card`, `fit`); the checklist's question (`tools/rules_checklist.py`).
- **R533 The marks a picture is about stand out from what is right behind them, by at least 3:1.** WCAG's level for
  graphics (1.4.11); text keeps G6's 7:1. On the house's dark brown card and on gray bars, mid and dark grays fail: use
  the house orange (#F16F05, P5's) or a light tone, even where the software's own chart uses other colours; the card
  stays dark brown. Instances: 03-C 00:14 to 00:16 (K1's dark gray lines become orange), 03-D 00:11 to 00:17 (D1's gray
  box on the dark brown). The 3:1 is Claude's number (WCAG); David didn't object to it in the approved plan. *David,
  2026-11-07* ("That dark gray is just hard to see ... Let's make those orange. A highly visible orange."; "a dark
  brown background is just not serving us well. I don't want to change it ... that gray on this dark background isn't
  working"; "I don't even really care if it matches exactly what we end up doing later"). [global] *Enforced by:*
  VIDEO_RULES G37; `pipeline.edit.space` (`marks`: the key marks' colour against what is right around them, on the
  piece's held frame).
- **R534 What David is shown to choose or check is a short video, not stills.** Layout, motion and visual choices go
  to him as short snippets (a few seconds each; low-quality renders are fine; side by side when comparing), labelled
  with the video and its timecode, opened in titled VLC windows or attached; an animated GIF where it saves work or
  must sit inline in a review file. Amends R249 (a contact sheet of stills first); the build still waits for his pick
  where R249 asked it to. *David, 2026-11-09* ("The stills are not actually that useful. Better to send videos - even
  snippets are ok. If animated gifs are what is needed so that we don't use too many resources ... I'm open to it.").
  [global] *Enforced by:* VIDEO_RULES V8; each batch's review file.
- **R535 Tableau Journey 1: the review of 2026-11-07 and the batch of 2026-11-09.** The eight pass: 01-A r8 and 01-D
  r13 (up, unlisted), and the six round 2s (02-C, 02-D, 03-A, 03-B, 03-C, 03-D), with only the opening art of 02-D, 03-C
  and 03-D redone (R532, R533) and nothing in 03-D's body ("I'm not willing to redo anything in this video"; its art
  confirmed: "Please proceed"). 03-C's clipped "t" at 03:17 stays ("not worth redoing, but be careful"). HeyGen is on
  hold: nothing spent until David says when and how many (139 credits, about three videos). Every MORNING.md call he
  didn't mention stays as built; 02-D keeps "locking" ("Keep locking. That's fine."). The outro's finished-product
  picture goes into the six round 2s: layout B on 03-A, C on 03-C, the others by R532's measure (the values in each
  exercise's avatar steps file). Blender: "Anything that makes it better or faster, you're welcome to do." Proposal B
  only as three or four test lines with a trailing `[short pause]` (about 300 to 400 ElevenLabs credits): no completed
  video is voiced again and no test clip goes into a video ("Too many. I do not wish to rework any videos that have
  already been completed. You may run a few tests so we can see if pausing creates silence or breathing."). Not a
  rule: a box the pointer draws needn't be traced by the pointer (03-D 02:15; "This is not a rule."). *David,
  2026-11-07 16:08 (the review) and 2026-11-09 (his answers on `research/reviews/tj1_david_20261107b/BATCH_PLAN.md`).*
  [approval] *Enforced by:* the batch plan; `docs/VIDEO_STATUS_TABLEAU.md`.
- **R536 New ElevenLabs lines end with a `[short pause]` tag, its pause trimmed to 0.30 s.** Proposal B's test
  (2026-11-09, 261 credits): the tag after the last word finished all three cut words (03-C "taxi out", 02-C
  "highlighted", 02-D "yet") and left silence, not a breath, in all four (03-C's then had a stray onset 0.57 s in). Untagged
  v4 clips end with 0 to 0.49 s of silence (median 0.26, a fifth none); the tagged ones 0.29 to 0.57 s, so the build caps
  the pause at 0.30 s and cuts whatever follows it (on the audio, by stream copy: nothing before the cut moves). New lines
  only: a line voiced before the tag keeps its clip (the cache key falls back), so turning it on voices nothing again. A
  voice without it gets a note at the first line a build pays for. First used in module 04's clone round. S12's tail
  check stays either way. *David, 2026-11-09* (BATCH_PLAN's proposal B, approved: "If the tag gives clean silence, it goes
  on new lines by default from the next clone round"). [house] *Enforced by:* `engines.ElevenLabs` (`tail_tag`),
  `pipeline.narration.tailtrim`, `build.cache_key`; the tag in each new clone voice's `voice.json` (module 04's set);
  `tests/test_tail_tag_r536.py`.
- **R537 Tableau Journey 1: the review of 2026-11-09 14:08.** The six's new intros and outros pass (02-C r5b, 02-D r6,
  03-A r7, 03-B r8b, 03-C r9, 03-D r5) and wait for HeyGen, the last step before publishing: nothing is uploaded
  without it. HeyGen stays on hold, nothing spent (139 credits), until David raises it. 03-D's tall opening box stays.
  03-C's recap picture stays as it is (R539). The fitted cards, the outro picture and its layouts (B, C) pass, and
  R536's `[short pause]` is welcome. Module 04's intro art: L1 for 04-A, A1 for 04-B, S1 for 04-C, built in Blender and
  put straight into the round (each checked first as a short snippet against R532 and R533's measures). Module 04's
  round 2 (the clone round, R507) runs on this review's notes; the round-1 calls he didn't mention stay as built. His
  amendments at 15:40, for this review's two sessions: ElevenLabs spending is allowed for what the plan needs (the
  credits counted and the balance read first, R482; a finished video is still not voiced again; HeyGen still nothing);
  the machine may take over Tableau, with the countdown on the middle monitor first (`desktop_status.py` wait-free,
  warn, busy, free; never over his hold). *David, 2026-11-09, recorded review from 14:08* ("Yes, I do pass the six
  intros and outros.", rec 22:52; "Let's just leave those undone for now. We will circle back around and address
  HeyGen.", rec 23:11; "the videos that I've reviewed in this session are good and ready for HeyGen. And that's the
  last step before publishing.", rec 23:27; "Number three is fine the way it is.", rec 24:02; "for 04-A continuous
  line, our opening art will be L1", rec 26:17; "your recommendation of A1, the tangle settles into layers, is fine",
  rec 43:47; "I guess that's picked then", rec 56:45, S1; and at 15:40: "I'm ok with spending 11labs money"; "I'm ok
  with the machine taking over Tableau however I do ask that I get the warning overlay on the middle screen.").
  [approval] *Enforced by:* `research/reviews/tj1_david_20261109_1408/BATCH_PLAN.md`; `docs/VIDEO_STATUS_TABLEAU.md`.
- **R538 The Mac key is said once in a course; after that the card carries it.** In a course's first video that needs
  a mouse button other than the plain left click, or a modifier key, the line names the Mac key once (R525). Later
  videos in the course don't say it ("I'll right-click the YEAR pill.", with no "or Control-click on a Mac"); the
  gentle card (G33, "Right-click / Mac: Control-click" or "Ctrl/Command") still shows in each video that needs it, as
  the reminder. Amends R525's "A later video may say it once more". Tableau Journey 1 named it in 02-C (R525's
  instances), so module 04 on carries it on the card only. Instances: 04-A 01:43, 04-B 01:23 (p1.07, by the rule),
  04-C 01:55. *David, 2026-11-09* ("Drop the text that says or control-click on a Mac. That's already been covered
  thoroughly up to this point. However, the overlay card that says right-click or Mac control-click is good. Just
  leave that overlay card as it is. That will give the end user sufficient reminder that things are a little different
  on a Mac.", rec 32:10 to 32:27; "we do not need to talk about control clicking on a Mac. Of course, keep the overlay
  up as it is.", rec 1:01:44). [global] *Enforced by:* VIDEO_RULES W39, G33; the script checklist
  (`tools/rules_checklist.py`).
- **R539 The recap card's finished-product picture shows the main exercise's result, never the extra credit's.** An
  extra credit changes the chart after the main exercise; the recap picture stays the main exercise's finished chart,
  and the viewer who expects the extra credit's lives without it. As built: the picture is cut from the take at the
  main exercise's end (the extra credit is shown as its goal, W26). Instance: 03-C 03:43 to 03:52 (kept as it is).
  *David, 2026-11-09* ("the screenshot that you've used does not include the extra credit. So then the question becomes,
  should this screen include the extra credit? And I think the answer is no, because there will be many cases where we
  have extra credit. ... Would the end user be expecting to see extra credit here? Well, they might, but I think that
  they'll just have to live without it.", rec 10:24 to 11:03). [global] *Enforced by:* VIDEO_RULES G36, X7; review.
- **R540 A drawn mark is seen at rest before the camera moves on, and a change of subject gets a beat.** The camera
  holds still while a mark is drawn and for about a second after its draw ends (house value 1.0 s) before it zooms or
  pans away; where that would cut the mark short, the mark is drawn earlier in its line or the next line waits. Where
  the next line turns to a new subject, a pause of 1 to 2 s (S4's ceiling) falls before it, the mark still up.
  Instances: 04-A 01:00 to 01:03 (the box on the single bar, then the zoom at once: drawn from "adds up" instead, or a
  pause; "Either way ... would be good with me"); 04-B 01:44 to 01:46 (the axis box, then "Dest State is ..."). *David,
  2026-11-09* ("we zoom in immediately, and I think it just needs to pause for a little bit, or that single bar needs to
  be on the screen just a second longer or so", rec 29:33; "the topic has changed, and so we need to have a little bit
  of a breather there so that the end user realizes that, okay, something different is happening, and also enough time
  ... for the end user to register the rectangle that was drawn around the axis. So add at least a second, on up to our
  max of two seconds", rec 50:58 to 51:25). [global] *Enforced by:* VIDEO_RULES K16, S15; the measured checks
  `mark_then_move` and `subject_beat` (`pipeline.edit.checks`, built in this review's batch); a step's
  `"beat": "subject"` with `pause_before_s` (`pipeline/edit/plan.py`, R505's field); the script checklist's question
  "where does the subject change?" (`tools/rules_checklist.py`).
- **R541 Tableau Journey 1: the review of 2026-11-10 06:16.** 04-B Continuous Area r3 passes whole, its opening art
  (A1) included, and waits for HeyGen with the six (R537). 04-A Continuous Line r3 and 04-C Discrete Bar r3 pass but
  for their opening art, which is redone and goes in by a span round (round 4 of each): 04-A's line chart (L1, 00:09 to
  00:22) straight on, its line straight from point to point, thinner, the fall in red or orange (R542, R543); 04-C's
  storm cloud (S1, 00:12) gives way to four season pictures that sort with the bars, the bars straight on (R542, R544).
  The nine intro sounds are fine. The panel's colour behind 04-A's line goes to David as variations to pick from (not
  brown; a desaturated brown at the same hue; one of the GiddyUp colours; a brighter hue): he asked to look, so R533's
  "the card stays dark brown" stands until he picks. HeyGen stays on hold (R537): "ready for HeyGen and then for
  publication" is each video's status, not the go, and he named no videos; 139 credits cover about three of the nine
  now waiting. What he didn't mention stays as built (the four points the last review file listed, whether "the
  pointer always draws the box with it" becomes a rule, 03-D's unsure note). Animated season pictures wait ("let's not
  do that initially"). *David, 2026-11-10* (04-A: "I've watched the rest of the video, and it's fine. Once we get the
  Blender straightened out, it is ready for HeyGen and then for publication.", rec 08:03; "I think the sound effects
  were fine.", rec 05:36; 04-B: "It is fine and ready for HeyGen and then for production.", rec 09:11; 04-C: "The rest
  of the video is fine", rec 14:17; the panel: "we might have to look at some variations that are not a brown
  background. Or maybe our brown background ... Maybe it's desaturated or something, but it stays the same hue ...
  Maybe use one of the different GiddyUp Data colors. Perhaps something with a brighter hue that we can use some
  different colors against.", rec 03:35 to 04:23). [approval] *Enforced by:*
  `research/reviews/tj1_david_20261110_0616/` (`DAVID_NOTES.md`, `BATCH_PLAN.md`, `REVIEW.md`);
  `docs/VIDEO_STATUS_TABLEAU.md`.
- **R542 Art that pictures a chart keeps the chart true and faces the viewer straight on.** Its marks are drawn as the
  software draws them: a line chart's line runs straight from point to point, with a sharp corner at every point, never
  smoothed (a smoothed line reads as a moving average, which is different data). The chart is seen squarely: no tilted
  or turned view; depth comes from bevels, gloss and lighting. It needn't look like the software. For new art: Section
  A's opening line chart "tilted flat" (R397, his pick of 2026-11-03) and 04-B's A1 (passed in this same review) stay.
  This video only, in its data: 04-A's line about half as thick as L1's, not as thin as Tableau's. *David, 2026-11-10*
  (04-A 00:11: "it looks like it has ... a moving average smoothing. The lines are not sharp, but I think that they
  should be.", rec 01:20 to 01:45; at 02:37 of the video: "Notice how Tableau draws its lines. It draws them best
  straight. So every corner is an abrupt corner. Every point that differs from a previous point has some sort of abrupt
  angle. So the same should be true for our opening video", rec 02:01 to 02:30; "I don't think I like the slant. This
  line chart that looks like it's at an angle, I think, is an issue. Let's just keep the line chart facing the user
  straight on.", rec 04:24 to 04:45; 04-C: "I would like the bar chart, in this case, not to be at an angle, but just
  straight on facing the user. There can be some beveling and some 3D effects on the look of the bar chart itself. It
  doesn't have to look like Tableau, but I think it does need to be straight on", rec 13:00 to 13:30). [global]
  *Enforced by:* VIDEO_RULES G38 (review: the overlay checklist lists it, `tools/rules_checklist.py overlays`);
  04-A's L1b and 04-C's S2 (`research/overlay_build/tj1_intros/R5/`: an orthographic camera, a point-to-point line).
- **R543 A colour that carries meaning means what the viewer expects, and stands out from what is behind it.** A fall
  or a loss in red or orange, a rise or a gain in green; never a colour that says nothing there (04-A's fall glowed
  yellow). It still passes R533's 3:1 against what is right behind it; where the card's colour can't carry the expected
  colour, the card's colour is the thing to look at. *David, 2026-11-10* (04-A 00:12: "we have this drop at 12 seconds,
  and that's represented as yellow, which is peculiar. One would expect to see a red or an orange color there because
  it's a drop. But again, that's not going to work well against our brown background.", rec 03:13 to 03:40; "the color
  would need to be a color that will stand out against our brown background. I don't know that the yellow is the right
  color for that.", rec 02:56 to 03:11). [global] *Enforced by:* VIDEO_RULES G39 (review: the overlay checklist lists
  it), with G37's measure (`pipeline.edit.space marks`) for the contrast; 04-A's L1b (the fall red-orange; green kept
  for "continuous" alone).
- **R544 The opening art's pictures are simple enough to recognise at a glance at the size they are shown, and each
  shows the idea its word names.** Seasonality is the four seasons (a sun, a snowflake, a flower, a leaf), not one
  storm cloud; a picture that moves with what it stands for (the season pictures sorting with their bars) says more
  than one that sits still. Pictures are made for the piece, never copied from a found image. *David, 2026-11-10*
  (04-C 00:12: "that seasonality shows a single picture of a cloud representing a storm cloud ... I would like to
  change that.", rec 10:22 to 10:40; "a sun, a snowflake, a flower, and a leaf, or summer, winter, spring, and fall",
  rec 10:49 to 11:10; "I do not expect them to be copied, nor do I expect the images to even be particularly close to
  these. However, the concept would be the same", rec 11:19 to 11:46; "I did particularly choose very simple type of
  images so that they could be quickly recognized. I think that they could be recognized while being quite small",
  rec 11:46 to 12:15; "we could see each of our four images sorting as the bar chart sorts", rec 12:22 to 12:36).
  [global] *Enforced by:* VIDEO_RULES G22 (its last sentence; review and David), with G3's size floors and T6 (an
  overlay item says what its sentence says); 04-C's S2 (`research/overlay_build/tj1_intros/R5/s2/`). This video only,
  in its data: which picture sits over which months, and the snowflake over January and February with December
  marked as winter's.
- **R545 Tableau Journey 1: 04-A and 04-C round 4 pass; 04-A keeps the brown panel.** 04-A Continuous Line r4 (`runs/tj104a_20261107_full_take01/spans_r4`, L1b on the house brown panel) and 04-C Discrete Bar r4 (`runs/tj104c_20261107_full_take01/spans_r4`, S2 with the four season pictures and their rising notes) pass whole and join 04-B and the six as ready for HeyGen and then publishing. The panel colour is not changed for now: R533's dark brown stands for the opening art, so 04-A uses the brown round; the cream round (`spans_r4_light`, also checked off) and the C and D snippets stay on disk, unused. HeyGen stays on hold (R537, R541): he named no videos and no credits, so "ready for HeyGen" is the status, not the go. Section 6's other calls (R542 for all new art, the 27 px labels, the pointer rule, 03-D) stay as built and unanswered. *David, 2026-11-10* ("These are all checked off and ready for Heygen and then publishing. We'll not change the background colors for now.", with the two 04-A previews and 04-C's listed). [approval] *Enforced by:* `docs/VIDEO_STATUS_TABLEAU.md`; `research/reviews/tj1_david_20261110_0616/REVIEW.md` (the round he passed).
- **R546 Tableau Journey 1: David's answers to the 06:16 review's last calls.** (1) R542 is not a rule for new art: "straight on" and the point-to-point line hold for 04-A's L1b and 04-C's S2 only, as their data, and VIDEO_RULES G38 is withdrawn (R543 and R544 stand). (2) 04-A's 27 px year labels and month initials stay as built (asked "leave, or every other year at 40 px", he answered "Yes" to them, read as leave; 04-A passed whole in R545). (3) "The pointer always draws the box with it" becomes a rule (R547), reversing R535's "not a rule" clause. (4) 03-D's "unsure" note (rec 12:46 of the 2026-11-09 review: "I think we may have zoomed in here on the extra credit, which looks good") was praise, not a fix: closed, nothing done. *David, 2026-11-10* ("whether straight-on art applies to all new chart art (R542) - No; the 27 px year labels - Yes; the 'pointer draws the box' rule - Yes; your note on 03-D - What note?"). [approval] *Enforced by:* `docs/VIDEO_STATUS_TABLEAU.md`; VIDEO_RULES (G38 withdrawn, P18).
- **R547 The pointer draws every box it marks.** A drawn box (a mark) never appears or grows on its own: the drawn pointer is at the box's starting corner when the draw begins, moves with the drawing edge to the opposite corner, and only then leaves; there is one pointer on screen throughout, never a second one or a box drawing itself while the pointer is elsewhere. Instance: 03-D 02:14 to 02:20 (the box drawn while the pointer sat apart: "do we have a mouse in two places here?"), fixed in the batch of 2026-11-09. *David, 2026-11-10* ("the 'pointer draws the box' rule - Yes"; reverses R535's "Not a rule" of 2026-11-09). [global] *Enforced by:* VIDEO_RULES P18; by construction (the marks' draw path in the cursor track, `pipeline.post.s2_cursor`); review (not built: a measured check that the pointer sits on the drawing edge for each mark's draw).
- **R548 [global] A double-click is drawn as a double-click.** For a step with `clicks: 2`, the drawn pointer shows two quick rings at the click point, not one; the line may also say "double-click", but the picture alone must read as one. Checked on the round's frames (a still on each ring), not assumed from the code: David expects it to be fiddly ("take lots of screenshots in order to see if it is actually working out"). Instance: 05-A at 1:18 to 1:19 of r4 shows one ring. *David, 2026-11-10* (proposed by the 05-A build, Fable's review point 3).
- **R549 [global] When the manual and the Solution disagree on how a field is saved, the video follows the manual.** The take's end check compares against a copy of the Solution with that one field swapped to the manual's form, and the video's ONE_SHOT.md says so. Instances: 05-A's MDY(Flight Date) (the Solution saved a truncated day); 05-C's bottom DAY(Flight Date) (`tdy:` against the Solution's `none:`). *David, 2026-11-10* ("I agree").
- **R550 [global] A step done only for the video is said with how it's done,** or left silent and played fast. Never "I'll zoom in" without the how (05-A's blind review, stop 2: the editor's text zoom). Where the step changes what the viewer sees, do it where its effect shows (05-A: Ctrl and plus after the formula is typed, so the text visibly grows). *David, 2026-11-10* ("I agree"; the timing from his review of 05-A r4).
- **R551 [global] An abbreviation Tableau shows on screen is said letter by letter:** "AGG" is "A, G, G", never "ag". The letters run at a normal spelling pace, with no long silence between them: tune the voice's spelling (pronunciation.json, R359) and check the line's gaps by ear and in the voice check. 05-A's voice is Andrew (Microsoft, free), not ElevenLabs. *David, 2026-11-10* ("say each letter individually... not too much silence between each letter").
- **R552 [video: tj1_05a] David's review of 05-A r4 (`spans_r4`, 2026-11-10 evening).** (1) 1:08 to 1:09: a zoom in and straight back out ("weird"): one move or none. (2) 1:18 to 1:19: the double-click shows one ring (R548). (3) 1:25: the line says "Tableau puts Sum of Distance on the Text shelf, and..." (4) 1:34: "...so the Flights field contains the number 1 for each row of data." (5) About 2:20 to 2:30: Ctrl and plus come after the typing, so the viewer sees it work (R550), with a card that makes the point. (6) The Aggregate level card reads "works out on the totals, after adding up" (not "worked out"). (7) "AGG" letter by letter (R551). Item 5 needs a new take. The intro art waits for his pick (`research/reviews/tj105a_round1/INTRO_IDEAS_r1.md`). Later the same evening: (8) 05-A is voiced with David's ElevenLabs clone (`voice.json`, R260; a paid call), not Andrew; 05-B, C and D stay on Andrew (R427). (9) The intro art is A1, the flight cards in two lanes (Blender, $0). (10) The Quick Sight Row vs Agg run folder (`runs/qs1crowagg_20261030_full_take01`, 51 GB) deleted at his word: the video is uploaded and he doesn't need it. Also: 05-D's R-squared is said as the screen shows it (about 0.66; the manual's 0.643015 is to be corrected, R480). *David, 2026-11-10.*
- **R553 [global] A round's blind review is done when no rule-backed stop is left.** From round 2 on, the reviewer gets the last round's findings and checks those first (fixed or not); a new stop names the VIDEO_RULES rule it breaks; where a measured check covers the point and passes, the reader's stop becomes a "should" unless the reader says what the check misses, and that gap becomes a check to build. The editor's own review is untouched: this only decides when a video is ready for him. *David, 2026-11-11* (`research/loop_speed/DECISIONS.md` call 1: "Yes"). *Enforced by:* VIDEO_RULES V2; the blind review's brief (`tools/video_round.py blind-prep`; the convergent form: loop build 4).
- **R554 [house] Captions keep off the avatar; over its shirt only when space requires.** A caption is preferably never on the avatar, in the full-frame intro too: before the stage move the intro's captions go on the clear side, as they do after it (a short tail joins the cue before it). Where the screen has no other workable spot, a caption over the avatar's shirt is acceptable, even over the shirt's logo; never over the face. Replaces C7's "while the avatar is full frame, captions stay bottom centre over the shirt" (R213). Every future video's intro; passed videos stay as they are unless rebuilt. *David, 2026-11-11* (DECISIONS call 2: "Yes"; his review, rec 0:19:20: "It is preferable that the closed caption never be on the avatar. However, if because of spacing requirements on the screen, it would be advantageous to put the closed caption over the shirt of the avatar that is acceptable, even if the closed caption covers the logo on the shirt."). *Enforced by:* VIDEO_RULES C7; the intro stage's caption spots (loop build 3).
- **R555 [global] Text that grows is seen and heard growing.** Each time the editor's text is enlarged (Ctrl/Command + =), a short power-up sound plays on that growth, and the keys card (G33) is up for it. The line says how the first time in a video (R550); later times aren't said again: card and sound only, the presses in quick succession. Instances: 05-A 02:31 and 03:26, 05-B 01:53, 05-C 01:44 (the third time through: "don't verbally say it"). *David, 2026-11-11* (review rec 0:11:45, 0:14:52, 0:43:29: "each time the text grows, we could have some sort of power-up ... because my eye was not drawn to that immediately"). *Enforced by:* VIDEO_RULES G40 (the sound: S9's cue, house value in Part 2); review.
- **R556 [global] A number read aloud is spotlit.** While a line reads out values from a table or chart, the rest of the screen dims and the value being read is lit; as the line moves to the next value the lit area moves or grows to it. The box drawn around what's discussed is drawn tight around just those values (not the table's whole width), so the camera can zoom further in on it. For phone viewers and to hold attention. Instance: 05-B 03:02 to 03:28 (5,476 long flights, then 6,282, then distance per flight at the far right). *David, 2026-11-11* (review rec 0:30:10 to 0:33:14). *Enforced by:* VIDEO_RULES G41; review.
- **R557 [global] A caption that can't fit between two things it must not cover is split into shorter cues.** Where a line's caption would cover one of two things on both sides of the screen (05-C 04:27: the chart's two axes), the line is split into two cues at a natural break, each on two lines, narrow enough to sit between them. *David, 2026-11-11* (review rec 0:53:24: "make this two closed captions ... it would fit in the middle and then it would not cover either axis"). *Enforced by:* VIDEO_RULES C2; the planner's caption placement (loop build 2).
- **R558 [global] No jumps and no black frames.** A camera move (zoom or pan) runs smooth from start to end: a skip of a few frames inside it is a defect to fix, not a style (05-A 02:40.8 to 02:41.8, 05-C 02:12.2; "it's happened twice now ... that does need to be addressed"). The picture never goes black inside the video (05-A 03:56.7 to 04:00.0, about 3 s). Both get a measured check on the round's MP4 before the reviewing editor sees it. *David, 2026-11-11* (review rec 0:13:44, 0:17:08, 0:45:10). *Enforced by:* VIDEO_RULES K17 and X11; checks to build (frame-to-frame motion inside a camera move; ffmpeg `blackdetect` on the final).
- **R559 [house] Remotion Lambda is set up for final renders.** Remotion's AWS renderer in the GiddyUp account (us-east-1), so a final's Remotion work runs split across cloud machines; cost per render recorded in `docs/VIDEO_STATUS_TABLEAU.md`'s round rows. The licence check (free for a company of up to three people) comes before setup. Blender's GPU renders (the intro art, 6 to 8 min) are not covered by Lambda; a cloud option for them is to be looked into. *David, 2026-11-11* (DECISIONS call 3: "Yes", against Claude's "later"; review rec 0:24:13: "if we can outsource that ... and it's only going to cost us a couple of cents, I'm definitely interested").
- **R560 [house] Who does what in the loop.** A cheaper model is used only to save money. The foreman (runs the next step, applies written fixes) is Sonnet 5.5 at medium effort, never higher (at high effort Sonnet can cost more than Opus), and makes no judgment calls. Judgments about what goes on screen (caption spots, zoom depth, highlighting, which object) are Opus 5.5 at extra-high effort, as are the script, its checklist and every round's blind review; the last blind review before a video reaches the editor is Fable 5.2 (more cost for fewer drafts is the right trade). Haiku only for mechanical steps, after a replay test. The trial (module 06's first video on the new loop) runs on David's subscription, measured from each run's reported cost. *David, 2026-11-11* (DECISIONS call 4: "Yes"; "Sonnet medium is fine but ... if you dial up the effort on Sonnet it can actually exceed the cost of Opus"; review rec 0:34:04: "Tell me what model and what effort would get the best results for these judgments"). *Enforced by:* `research/loop_speed/PLAN.md` (seats); loop build 4's runbook.
- **R561 [global] A take starts from the Starter workbook as it is and ends on the Solution.** No start state is invented: whatever the exercise's Starter holds is where the take begins; the end check compares with the Solution (with R549's swap where the manual and the Solution disagree on a field, and the Solution then corrected to match the manual: 05-C's Day). *David, 2026-11-11* (review rec 0:25:56: "whatever's in the starter workbook is where we start. Whatever's in the solution workbook is where we're aiming to finish"; rec 0:38:19).
- **R562 [video: tj1_05] David's review of module 05 (2026-11-11 08:17).** None of the four pass; the fix list is `research/reviews/tj105_david_20261111_0817/REVIEW.md` (05-A A1 to A9, 05-B B1 to B7, 05-C C1 to C15, 05-D D2). Picks: intro art B1, C1, D1 (the flight-card set, Blender). 05-C's series card goes back to the manual's name, "Combo Chart", in a smaller font (renaming would mean changes all through the manual); its "Dual Axis" card stays. 05-D's payoff line (airport size explains much of the fit) stays; the manual's commentary is corrected where the data says it's wrong, as tracked changes (R455's way), with its R-squared (R480). 05-C's Solution is corrected to Day (R561). The next drafts of all four use David's ElevenLabs clone (amends R552's item 8: B, C and D leave Andrew). His idea, not for now: a small app where he moves captions himself, if automatic placement keeps failing. *David, 2026-11-11* ("make any changes necessary in all these videos go ahead and render the next draft go ahead and use 11 labs also for that next draft"). [video: tj1_05a, tj1_05b, tj1_05c, tj1_05d] *Enforced by:* `docs/VIDEO_STATUS_TABLEAU.md`.
- **R563 [approval] Module 06's first drafts overnight, after build 4a, in David's clone.** On 2026-11-11 (about 19:50, weekly limit at 77%, away for the night) David approved: build 4a first (the fixes for what cost module 05 stage 3 its rounds: heard silence, stale lines, the spotlight's zoom, intro captions at full frame, Lambda's chunk-boundary black frame, the round tool's import, other windows in a take; `research/loop_speed/build4a/BRIEF.md`), then module 06's first drafts from scratch; the first video on the API credit (the overage key, about $44 left) as the exact-cost probe, the rest on his subscription; all of it stopping at about $200 notional (about 91% of the week). Module 06 is voiced with his ElevenLabs clone (extends R562's ElevenLabs approval from module 05 to module 06's first drafts). Intro art stays ideas for his pick; no HeyGen. The morning report compares module 06 with module 05's first drafts in time and dollars per finished minute and rounds per video. Added about 20:10: once the API credit is spent (after the probe), 05-C is finished too on the subscription (Fable's three stops, R561's start with a re-take, its data-fix shoulds; `research/tj1_06/BRIEF_05C.md`), ahead of module 06's other videos. *David, 2026-11-11* (his picks: "Build 4, then 06 (Recommended)", "Your clone (Recommended)"). *Enforced by:* the module 06 chain's brief.
- **R564 [house] David reviews in mpv, not VLC.** His review player is mpv with the house config
  (`~\AppData\Local\Programs\mpv\portable_config\mpv.conf`: opens paused, holds the last frame, the
  exact time and frame number always shown top left). One window, maximized, titled "<n> - <video>", so a recording
  of his spoken review can be read by its title and on-screen time (`research/reviews/tj105_david_20261111_0817/osd.py`).
  Replaces VLC wherever R297, R490 or R534 say VLC; `tools/review_frames.py` still assumes VLC's lower-left time and
  needs the mpv reading before its next use. He may review on the laptop (secondary laptop): the same mpv config is copied there.
  *David, 2026-11-12.* *Enforced by:* the review setup notes (`research/reviews/LAPTOP_REVIEW_20261112.md`).
- **R565 [global] One phone-size floor, and no oval where no corner is clear.** (1) K7 and K11 become one rule: a name
  a line says, a control it clicks and a value it reads reach 20 px (OCR's box) on every video, at the rest too; the
  checks fail under 20 px, not under 12 to 14 (no "before Row Level" exception). Tableau Desktop gets a rest zoom: the
  camera zoom that puts its 12 pt sheet text at 20 px. (2) X6 amended: where no corner stays clear for at least 4 s,
  no presenter oval is placed, and the tracker row says so; the oval never moves onto content to meet "about once a
  minute". *David, 2026-11-12* (calls 1 and 3 of `research/egm_eval/MODULE07_SETUP.md`: "Yes to both"). *Enforced
  by:* loop build 5 (`research/loop_speed/build5b/BRIEF.md`): the merged check, the rest zoom, the precheck's corner.
- **R566 [approval] Use the week's last 11% on the checks and module 07.** On 2026-11-12 (about 11:05, weekly limit at
  89% used, resetting 16:00) David asked for both: loop build 5 (the checks the cold read found missing, with R565)
  and module 07 (Dashboard & Story: A Dashboard Formatting, B Dashboard Actions, C Story) lined up and started the
  way module 06 was (R563's process on his subscription: his ElevenLabs clone, Fable's last blind review, finals on
  Remotion Lambda, intro art as ideas only, no HeyGen). Takes don't wait on his review or his OK: the R485 countdown and phone ping tell him to get off the desktop (added about 11:20: "Go ahead without my ok. If I'm at the desktop I'll see the notification and will get off."); the video jobs A to C start when the setup ends.
  *David, 2026-11-12* ("I'd suggest doing both the checks and the module. We can at least line up the exercises and
  try."). *Enforced by:* `research/tj1_07/run_chain.py` and its briefs.
- **R567 [global] A box goes round the visible part of what the line names, and comes before the click or drag.** The
  box encloses what the viewer's eye goes to: the whole text of a title or tab, a chart's visible area, a filter's
  visible words, never a fragment of it and never its empty space; its line never crosses that text (R522). A handle or
  small click target is boxed where the click lands (07-A frame 8253, right as it is). Draw, then click or drag (R49),
  drags included. Model: 07-B frames 2540 to 2590 (the map's visible part, top left to bottom right, then the click
  inside it). Instances that broke it: 07-A frames 1550, 2800, 6250, 8200, 13200, and the Map, Tree and Area drags
  boxed after the drag. *David, 2026-11-14* ("Draw a rectangle around the visible portion of the object, then click in
  that object"; "we should draw a rectangle around what the user's eyes are going to be drawn to", rec 2:33:43 and
  3:01:48 of his review). *Enforced by:* review (`research/reviews/tj1_david_20261114/REVIEW.md`); a box-coverage check
  to build.
- **R568 [global] A move the viewer can't follow gets a mark at its end.** When a drag or resize ends somewhere small,
  far from the camera's subject, or without the pointer moving with it, an arrow (or a box) shows where it landed, or
  the pointer tracks the moving part. Instances: 07-A frames 8534 to 8615 (the filter into the container), 9057 to
  9100 (the edge dragged, the dashed line moving alone). *David, 2026-11-14* ("We're going to need to draw an arrow
  because otherwise it's just not going to be visible"; "either an arrow or a rectangle ... or actually the cursor
  tracking exactly with that vertical dashed line"). *Enforced by:* review; a check to build.
- **R569 [global] One camera move between two framings, and what is being changed stays in view.** No pan then zoom,
  no zoom out and back in, no slow start then a fast finish, no detour out and back: the camera goes from one framing to
  the next in one move at one speed (amends K6 and R524: their checks missed a pan followed by a zoom). While settings
  change an object, the settings and the object or its values stay in one held framing for the whole section; the take
  places the object so that one framing holds both (07-A Part 3: the floating container dragged only just onto the
  dashboard, beside the Dashboard pane). Instances: 07-A frames 4100 to 4216, 6485 to 6500, 7185 to 7231, 11344 to
  11360, 15185 to 15260, 15560 to 15680, 18080 to 18150, 18485 to 18500; 07-C frames 2590 to 2635, 3465 to 3495,
  4750 to 4850. *David, 2026-11-14* ("Really, there should only be one movement there, not two movements"; "size,
  width, and height should remain on the screen the whole time"). *Enforced by:* K6's checks extended to a pan and a
  zoom within 1 s of each other; review.
- **R570 [global] A blind review's clear defects are fixed in the round; only taste goes to David.** Every stop is
  fixed (as now), and so is any should that is a defect with a mechanical fix (06-C's one-word caption "how" at 0:08);
  what comes to David is a matter of taste or a choice between two good options. *David, 2026-11-14* ("If Fable is
  finding some things that you're fixing and finding some other things that you're like, 'Yeah, I don't know if that's
  worth fixing or not,' I'm okay with that type of workflow"; the "how" caption "really should be addressed").
  *Enforced by:* the video jobs' briefs.
- **R571 [house] Reports give out-of-pocket money only.** Calls David pays for outside the subscription (ElevenLabs,
  AWS Lambda, HeyGen, other models' APIs) are reported in dollars and keep their caps; work on the Claude subscription
  is reported, if at all, as a share of the weekly limit and is not capped by Claude (David watches the limit). No
  "dollars per finished minute" built from subscription work. *David, 2026-11-14* ("if the cost is included under the
  subscription, I'm not really concerned about capping that. However, if we're making calls out to external AIs, and
  then I'm paying out of pocket for those, I am concerned with capping those"). *Enforced by:* review files; the
  video jobs' reports.
- **R572 [global] The voice has no clicks, gaps or repeats.** No click or glitch before a line's first word, no
  drop-out inside a line, no line said twice; measured on the final's own audio, and a find stops the round.
  Instances: 05-C about 3:00.5 (before "Next"), 06-D frame 8110 (before "Now"), 06-E frame 3150 (before "Next"); 07-A
  frames 7630 to 7685 ("Next, we'll tidy the top with a container" silent after "we'll") and 10300 / 10350 ("I'll open
  Border" twice). The passed videos are not re-rendered for it. *David, 2026-11-14* ("these are a problem, and I do
  want them fixed for future videos, but I don't want to pause to address these now"; "there's just that blank audio,
  that dead air there, and that's a problem"). *Enforced by:* a voice check to build (R415's check extended).
- **R573 [global] The narration says what the screen shows, and reads a name as a viewer would say it.** A line about
  the screen is checked against it: 07-C frame 7115 said Delaware was "not selected" when it was selected and only its
  label hidden ("The one the pointer is over is Delaware, whose 159 flights make a box too small to see"). A name with a
  symbol in it is read as words: 07-B's "Tree 2 / from Area" is said "Tree 2 from Area", not "slash". *David,
  2026-11-14.* *Enforced by:* the script's fact check; the pronunciation list.
- **R574 [global] A link action shows the page it opens; a step only the author takes is said to be the author's.** A
  URL action's click is followed by the page it opens: the real browser in the take where Tableau allows it, otherwise a
  screenshot of that page shown over the screen as the click lands (07-B: the Wikipedia page of Texas's airports;
  reverses 07-B's earlier call that showed the link only). A step only an author does is named as such: 07-A's
  Alt+click (Option+click on a Mac) on the Show/Hide button is for the author; a viewer just clicks. *David,
  2026-11-14.* *Enforced by:* the script; review.
- **R575 [approval] David's review of 2026-11-14: modules 05 and 06 pass; module 07 gets a round; the open calls
  answered.** 05-A to 06-E pass and go on to HeyGen; 07-A (with a re-take of Part 3), 07-B and 07-C get a fix round.
  Intro art: 06-A E1 in three.js, 06-B F1 in Blender EEVEE tuned, 06-C G1 in three.js; 06-D, 06-E and module 07 get the
  four-way comparison (Cycles, EEVEE tuned, three.js, EEVEE untuned) for his pick. Calls: 05-D gets fresh manual
  screenshots; module 06's Solution files are corrected to match the manual; 06-E's manual commentary is corrected
  (tracked changes); no change for 05-A's leftover stops, the power-up level, 05-B's art and re-take, 05-D's zoom, the
  presenter's absences, 06-B's Florida caption, Quick Sight's gaps. All 24 rules proposed in
  `OVERNIGHT_REVIEW_20261112.md` section 3 accepted as recommended. *David, 2026-11-14.* *Enforced by:*
  `research/reviews/tj1_david_20261114/REVIEW.md`.
- **R578 [house] The clone voices every video again: ElevenLabs is on Pro.** R577 lapses. David upgraded the plan the
  same evening (17:50: Pro, 601,987 characters, the 1,987 left carried in; next reset 2026-12-14). Drafts, fix rounds
  and finals all use his clone (R260); no rationing, though each voicing run still estimates first and DONE files
  report the characters (R571). *David, 2026-11-14* ("I've reloaded 11labs. Use that voice please."). [approval]
- **R577 [approval] (lapsed by R578 the same day) Until ElevenLabs resets (2026-11-27), new drafts are voiced in Andrew.** The Creator plan had 1,987
  of 125,835 characters left at 17:30 on 2026-11-14. A video already in its fix rounds in the clone (07-A) stays in
  the clone as far as the credit lasts, then waits: it builds everything that needs no new voice and lists the lines
  waiting for the clone. A new video's drafts are voiced in Microsoft's Andrew (R22) until the reset, and the switch to
  the clone is a re-timing round of its own. Claude advised staying in the clone (Andrew's timing differs, so the swap
  moves every timed mark after David's review); the call is David's because the credit is his money. *David,
  2026-11-14* (picked "Andrew for new drafts").
- **R576 [house] Intro art: three.js; Claude's best idea goes in the video, the others to a folder for David.** From
  now on each video's intro art is made in three.js (the four-way comparison of R575 is done: David picked three.js
  for 06-D, 06-E, 07-A, 07-B and 07-C, after three.js for 06-A and 06-C; 06-B keeps his earlier pick, F1 in Blender
  EEVEE tuned). For every later video Claude still writes the ideas list (R474), builds its best idea into the video's
  intro itself (no waiting for a pick), and renders each other idea in three.js into a folder for David's review,
  where he can swap one in. Today's picks are wired into the videos now, not left for the HeyGen stage: 06-A E1, 06-B
  F1 (EEVEE tuned), 06-C G1, 06-D H1, 06-E J1, 07-A A-K1, 07-B B-K1, 07-C C-K1. Amends R474 and R563's "ideas only".
  *David, 2026-11-14* ("Let's have you still go through the process of generating various ideas for subsequent
  videos. You should place your best idea in the main video. You should also generate the other videos and put them
  in a folder for me to review. All using three.js."). *Enforced by:* the video jobs' briefs; `pipeline/edit/stage.py`'s
  picks table (R490).
- **R579 [global] Intro art that shows a chart shows the chart the video builds.** Where the opening art draws a chart,
  it is the kind the video ends with (a line with its reference line for a line chart; not day bars for it), so the
  opening previews the finished product. *David, 2026-11-15, on 02-C's blind review (triage #1).* *Enforced by:*
  VIDEO_RULES G22; the video job's own frame check of the intro; review.
- **R580 [approval] Journey 2 02-C's three calls.** The intro art CX1 is redrawn as the finished line chart (R579);
  the line at 1:45.7 drops "from January through March" (the preview shows only 1 January; the rule that a line says
  what the screen shows); the peak's tooltip left up at 2:55 to 3:06 is accepted for the draft and cleared only if
  another reason forces a re-take. *David, 2026-11-15 ("Yes to all 3").* *Enforced by:* job F2
  (`research/tj2/BRIEF.md` "Added 13:30").
- **R581 [global] A re-take on older steps leaves the old take's gestures out:** each line anchors on its click in the
  new take, never on a gesture kept from the old one (07-A had 28 voice gaps from it). *David, 2026-11-16* (round 4's
  proposed rules, "added as written unless you strike one": none struck, review rec 1:42:39). *Enforced by:*
  `research/reviews/david_20261116/REVIEW.md`; the round tools.
- **R582 [global] A click's result is looked for from a frame or two before its logged action, and never placed
  before it** (the take's calibration put changes a frame early). *David, 2026-11-16* (as R581). *Enforced by:* the
  result finder.
- **R583 [global] A small change still counts as a click's result:** a menu opening or a toggle (0.1 to 0.2% of the
  frame was under the activity floor). *David, 2026-11-16* (as R581). *Enforced by:* the result finder.
- **R584 [house] A plan-try runs every check the round's precheck stops on** (07-A: no stop in its plan-try, then 31
  in the precheck). *David, 2026-11-16* (as R581). *Enforced by:* `tools/video_round.py`.
- **R585 [global] A line that continues the previous line's sentence is voiced as a sentence of its own** (the
  doubled "I'll open Border"). *David, 2026-11-16* (as R581). *Enforced by:* `pipeline.narration.build`.
- **R586 [global] The camera holds from a mark's draw until 0.65 s after its click,** the zoom out after OK included
  (OK was clicked mid-move). *David, 2026-11-16* (as R581). *Enforced by:* `camera.py`; K16's check.
- **R587 [global] A full stop inside a respelled name ("B. Dashboard Actions") isn't a sentence's end, and a respelled
  term may not span a real one** (the split caption at 07-B 01:16). *David, 2026-11-16* (as R581). *Enforced by:* the
  caption cutter.
- **R588 [global] A key a silent step presses is said within a second of the press** (End was said 4 s early).
  *David, 2026-11-16* (as R581). *Enforced by:* review; a check to build.
- **R589 [global] A picture card standing in for an unrecorded window is visible within 0.5 s of the click,** measured
  on its first visible frame (the card was 2 s late; only the frames caught it). *David, 2026-11-16* (as R581).
  *Enforced by:* the final's frame check.
- **R590 [global] An aside card sits inside title-safe, above the caption band, clear of the pointer.** *David,
  2026-11-16* (as R581). *Enforced by:* the stage's placement check.
- **R591 [house] A take never opens a page in David's own browser on camera;** the page is shown as a picture card
  (R574). *David, 2026-11-16* (as R581). *Enforced by:* the take's preflight.
- **R592 [global] A box comes before the pointer reaches its target,** a hover that opens a submenu included.
  *David, 2026-11-16* (as R581). *Enforced by:* R567's box-order check.
- **R593 [global] Captions run to at most two lines,** unless the slot's width forces more (Fable flagged six in
  07-C). *David, 2026-11-16* (as R581). *Enforced by:* the caption planner.
- **R594 [global] A highlight is gone by the first word of the next line that names something else** (West lingered
  a second). *David, 2026-11-16* (as R581). *Enforced by:* the marks check.
- **R595 [house] A manual picture redone for new data keeps the old one's size, framing and callouts,** and goes in
  as a tracked change, so David can reject it. *David, 2026-11-16* (as R581). *Enforced by:* the manual jobs' brief.
- **R596 [house] A Solution file is corrected in Tableau, never by hand,** then checked sheet by sheet against its
  backup. *David, 2026-11-16* (as R581). *Enforced by:* the manual jobs' brief.
- **R597 [house] A check's measuring box must be on what it measures:** a check that reads OCR boxes verifies one known
  word's box each run (Windows OCR had turned its boxes 12.8 degrees and failed six good labels). *David, 2026-11-16*
  (as R581). *Enforced by:* the contrast check.
- **R598 [house] The stage's still checks skip each aside's own fade in and out,** as they skip the move and the exit
  (06-D's word cloud measured mid-fade: 20 false notes). *David, 2026-11-16* (as R581). *Enforced by:* `stage.py`.
- **R599 [house] Picked intro art goes in as a span round of the passed final, only the intro changing;** a flaw
  David deferred in the passed body is listed with his deferral, not fixed by re-planning the body. *David,
  2026-11-16* (as R581). *Enforced by:* `pipeline.edit.span_render`.
- **R600 [house] A chained round that was never rendered or watched doesn't relabel the files of the round David
  passed** (06-C's keep-clear list). *David, 2026-11-16* (as R581). *Enforced by:* the round tools.
- **R601 [approval] David's review of 2026-11-16: Journey 1 and Journey 2's verdicts and calls.** Pass: 06-A to 06-E,
  07-B, 07-C (Journey 1), 02-C and 04-A (Journey 2); 07-A gets round 8; ten Journey 2 videos get his fix lists. Intro
  swaps: 01-C takes CF3 (five rails into one), 02-A takes CU3 (arrows across a table); 02-B keeps GR1, reworked (R612);
  03-A's LX1 is re-rendered without its flicker; 03-B's FM1 fixed (a label fading out) and laid out as R612 says, 03-C
  likewise. Calls: R565 wins over "about once a minute" (S2); the 2.1 s hand-over silence stays (S3); 07-A Part 2 keeps
  one 2.2x framing per control (S4 (c)); the series card is fine as is, 02-C and 04-A both "Cancelled Flights", with
  YouTube titles that differ (S6); every other hub call takes its default, among them 04-A's recap card picture added
  by a span round (P2). Journey 2's 24 proposed rules stay proposals. 07-B's notes (an arrow at the 2020 fall, the
  captions over the tab's menu and East, two boxes back to back on "A. Dashboard Formatting") are kept for later
  videos, not built: two marks back to back on one thing is P1's "nothing is marked a second time". *David,
  2026-11-16* (rec 0:02:21 to 4:20:41). *Enforced by:* `research/reviews/david_20261116/REVIEW.md`.
- **R602 [global] Settings and the object they change, in one held framing where it can be done.** While settings
  change an object, the settings and the object (or its values) stay in one framing; it's a judgment call, and where
  the object is too far from its settings for both to be readable, the camera stays in on the settings and, once
  they're done, zooms out and points out the object that changed. Nothing is built for 07-A Part 2: it keeps one 2.2x
  framing per control (S4 (c)). *David, 2026-11-16* ("Yes, I do like that. ... ideally that's what we want to happen
  ... we may just have to be zoomed in, but we would still want to zoom out once the settings were done and point out
  whatever object had been changed", rec 1:43:25; "I think I agree that C is fine for this", rec 0:09:03). *Enforced
  by:* review; VIDEO_RULES K5.
- **R603 [global] A finished animation stays up 1 to 2 s before it leaves.** An overlay or mark that animates in holds
  its finished state long enough to be read (the house value is set from the median of the current animations'
  holds, the highs and lows thrown out); its exit may overlap the next move. Instance: 01-A's context-filter piece at
  0:19.0 (frame 571), gone the moment "before the top filter" ends: at least 0.5 s more, no re-take. *David,
  2026-11-16* ("after the last animation is completed ... the finished animation needs to stay on the screen for some
  period of time ... somewhere between one and two seconds", rec 1:53:50 to 1:55:56). *Enforced by:* a hold check to
  build; VIDEO_RULES G8.
- **R604 [global] A mark is in view from its first stroke to its release.** It isn't drawn while the camera is still
  bringing it into view, and the camera doesn't pan it off before its hold is over. Instances: 07-A frames 11058 to
  11080 (the map handle's box panned off at once), 12130 to 12134 (drawn before it was on screen). *David, 2026-11-16*
  ("An annotation needs to be visible ... while it's being drawn", rec 1:03:43; "that annotation needs to stay visible
  on the screen for longer", rec 0:58:51). *Enforced by:* K16's check extended; VIDEO_RULES P6.
- **R605 [global] Where a step needs more screen time than the take gives, the edit holds a frame.** A held (frozen)
  frame keeps the setup on screen through its line, and every later cut moves out by as much; no re-take for it.
  Instance: 07-A's handle drag, its setup at frame 8253 held until after "Then let go" (8343). *David, 2026-11-16* ("I
  don't think that this requires a reshot ... it just requires ... a freeze frame ... and push out ... all cuts after
  this", rec 0:53:04). *Enforced by:* the edit plan; VIDEO_RULES T-section.
- **R606 [global] A selection the viewer must notice is said and shown.** When a click selects something whose only sign
  is subtle (a container's blue outline), a line says so ("Note the blue outline: the container is selected") and the
  outline is made to stand out (a pulse, arrows round it, or the highlighter dimming all but it), so the viewer ties
  the sign to its meaning ("blue rectangle equals container"). Instances: 07-A frames 9921 and 17857. *David,
  2026-11-16* (rec 0:56:52, 1:14:20 to 1:15:25). *Enforced by:* the script; review; VIDEO_RULES P1.
- **R607 [global] A drag whose drop shows nothing where it lands gets an arrow that tracks with the pointer to the
  drop,** and an arrow at a drop target is drawn as the pointer reaches the target, not after. Instances: 01-B frame
  5975 (Top N per Dest to the Filters shelf: the drop opens a dialog, the shelf shows nothing), 07-A frame 8547 (the
  drop target's arrow drawn at 8571), 07-A frame 8196 (the handle's drag; the blue rectangle it lands on emphasised as
  R606 says). Extends R568. *David, 2026-11-16* (rec 2:17:07 to 2:17:39; 0:55:27; 0:51:03). *Enforced by:* R568's check;
  VIDEO_RULES P-section.
- **R608 [global] A line that reads part of a formula marks that part as it's read; nothing the line doesn't name is
  marked.** Instances: 01-C's WHEN 1 and WHEN 5 lines (frames 7092, 7188); 02-E's calculation, its first two lines on
  "on the parameter's day", its last two on "the field gives a percentage", all four on "the share of the quarter's
  cancellations so far", then none (frames 7673 to 7940); no box on 02-E's END (it reads as if END returns the null) or
  on 02-D's "Default Table Calculation" link (frame 6168: it sets the calculation's scope, and the line isn't about it).
  *David, 2026-11-16* (rec 2:29:17, 3:31:10 to 3:39:05, 3:25:17). *Enforced by:* the named check; review; VIDEO_RULES P1.
- **R609 [global] Colours picked in a take follow the manual's pictures, and never put red with green on one view**
  (colour-blind viewers). Where the manual doesn't name the colours, its picture does; a chart may also stay in its
  default blue. Instance: 02-B's red and green (frame 6892) become the manual's grey, blue and orange (page 40).
  *David, 2026-11-16* ("the problem with the red-green is that's a colorblind issue", rec 3:04:54). *Enforced by:* the
  steps; review; VIDEO_RULES V-section.
- **R610 [global] The body's last camera move is one zoom out to the whole finished view;** no move after it.
  Instance: 02-B, the zoom out at 4:58.0 (frame 8941) replaced by one at about 4:51.7 (8750). *David, 2026-11-16* ("once
  we hit frame about 8750, we should just zoom out to show the entire visualization, and then that would be the last
  zoom of the screen capture", rec 3:10:23). *Enforced by:* the camera planner; VIDEO_RULES K-section.
- **R611 [house] A concept a video touches but doesn't teach gets one line saying so, and where to learn more.**
  Instance: 02-A's data densification: "To know more about data densification, ask your favourite chatbot or search
  engine; it's beyond the scope of this course", or words to that effect. *David, 2026-11-16* (rec 2:49:57). *Enforced
  by:* the script; VIDEO_RULES W-section.
- **R612 [global] Opening art's small text: first cut what the idea doesn't need, then give text-heavy art the room.**
  Remove what doesn't serve the idea so what's left is larger (02-B's GR1: only 2020 to 2022, no "Jul-Aug" bar, larger
  years and percentages, and each arrow drawn on its words); where the art is still text-heavy, the intro is laid out
  for it: the presenter starts in the lower-left oval (not full frame), the captions sit upper left, and the art fills
  the right side (03-B's FM1, 03-C's FD1). Art whose small text reads well enough stays (01-C's CF1; the rest of
  Journey 2: S1's default). *David, 2026-11-16* (rec 2:58:00 to 2:59:00; 3:57:28 to 3:59:02; 4:10:44; "No need to
  change the font size, not on this one at least", rec 2:22:54). *Enforced by:* `stage.py`'s intro layouts; review;
  VIDEO_RULES G22.
- **R613 [approval] Fix rounds after the 2026-11-16 review: re-render on AWS, no HeyGen.** Finals render on Remotion
  Lambda without asking (R559; about 3 min and $0.11 to $0.20 a final; the local fallback when Lambda fails); span
  rounds stay local where cheaper; the dollars go in each DONE file and the next review set (R571). No HeyGen work this
  round: Journey 1 stays on hold for HeyGen and nothing is uploaded. *David, 2026-11-16* ("there is some rerender work
  and I want the session to have the goahead to use our aws process"; "No Heygen work"). *Enforced by:*
  `research/reviews/david_20261116/BRIEF.md`.
- **R614 [approval] The 2026-11-16 fix rounds build on Fable 5.2, and the week's allowance is spent toward 100%.**
  New build jobs this week run on Fable (jobs already running finish on their model). The usage guard stops jobs at
  99% overall, not 97%, so the Fable meter and the overall meter fill together (the closer to 100%, the larger the
  credit boost). The big rounds (07-A round 8, 02-B, 01-B, 03-B, 03-C) start now, not after Thursday's reset. A blind
  review of a Fable-built video stays on another model (R570). *David, 2026-11-16* ("Would be best to use Fable. The
  closer to 100%, the greater the credit boost"). *Enforced by:* `research/reviews/david_20261116/run_chain.py`.
- **R615 [global] Opening art stays up at least 0.5 s after the last word of the sentence it shows.** Its exit starts no
  sooner. Instance: 04-C's RL1 left on "needs", before "both" (0:16.7, frame 500); 04-D's JN1 at 0:15.0 (frame 450) is
  the model. Amends R603's hold, which timed the art's own motion, not the words over it. *David, 2026-11-18* ("an
  intro art animation needs to stay on the screen a half second beyond the last word", rec 0:23:47). *Enforced by:* the
  stage's precheck and build (`stage.art_exits`, built 2026-11-18 by job X05); VIDEO_RULES G29.
- **R616 [global] One pronunciation for a term across a series.** A term the series file sets
  (`exercises/pronunciation_common.json`, e.g. IATA's IPA /aɪˈɑːtə/, David's 2026-10-27 pick) is never respelled in an
  exercise's own file; a respelling read as plain text ("eye-AH-tuh") came out differently line to line. A lint stops an
  exercise entry whose display text matches a series term case-insensitively. Instance: the Journey 2 module 04 files
  overrode IATA, mispronounced in 04-B (3:59.7), 04-C (5:02.4, 5:46.7) and 04-E (1:55.8, 5:08.0, 5:27.5, 5:46.7); every
  IATA line in 04-A to 04-E is re-voiced. *David, 2026-11-18* ("we've had to specify, I think via JSON, the exact
  pronunciation of IATA. We'll need to use that", rec 0:19:21). *Enforced by:* `pipeline.narration.respell.series_conflicts`, run by
  the narration build (built 2026-11-18, X05); VIDEO_RULES W25.
- **R617 [video: Tableau Journey 2 module 04] TMIN is said "tee-min",** one word, in place of R551's letters for this
  field, since its lines are re-voiced anyway (R616). The caption keeps TMIN. *David, 2026-11-18* ("let's call it
  T-men... obviously I don't want the word dash in there. T-M-I-N is acceptable if we're not going to be re-rendering
  anyway", rec 0:20:24). *Enforced by:* each exercise's `pronunciation.json`.
- **R618 [global] A word keeps one meaning in a video.** Where "table" names the data (a data source's tables), the
  view built from it is "the visual", never "the table". Instance: "Then we'll build the table" (04-B 3:19.3, frame
  5980) becomes "Then we'll build the visual", and the same words in 04-C, 04-D and 04-E (intro, body, recap). Takes in
  module 04's proposal 16 (a word an earlier video used for something else is told apart). *David, 2026-11-18*
  ("confusing because we've been working with database tables", rec 0:14:00). *Enforced by:* the script checklist;
  VIDEO_RULES W-section.
- **R619 [global] A spotlight never marks a dark area, or a number on one; an arrow does.** The spotlight's dim barely
  changes a dark fill, so the lit area doesn't stand out. Instance: 05-A's hexagons (Texas at 7:28.0, frame 13440; from
  8:24.3, frame 15130): arrows, and Rhode Island's (8:40.0) too for consistency, though its light fill showed well. No
  extra zoom: the numbers are large. *David, 2026-11-18* ("I think arrows would be better", rec 1:21:17; Rhode Island
  "doesn't have to be an arrow", rec 1:22:30, decided for consistency). *Enforced by:* `pipeline.edit.checks_r625`
  spot_contrast (built 2026-11-18 by job X05: the lit area against its dimmed surround, under 1.15 a stop); VIDEO_RULES P2.
- **R620 [global] K7's phone floor covers icons a line names, not only text.** An icon or symbol has no OCR box, so the
  check never measured it; its box (from the step's mark) reaches the floor's size, or the camera zooms. Instance: 04-E
  6:42.7 (frame 12080), the blend's link icons lit at full frame. *David, 2026-11-18* ("it won't be possible to see
  those link icons on a phone. Therefore, there should be a zoom in", rec 0:59:11). *Enforced by:* `pipeline.edit.checks_r625`
  icon_floor (built 2026-11-18, X05); VIDEO_RULES K7.
- **R621 [global] Files a line names that the screen doesn't show get a card listing them.** The card says which one
  the screen shows and that the others are there and needed. Instance: 05-A 1:29.2, the shapefile's .shp, .dbf, .shx
  and .prj (the Open dialog lists only the .shp). *David, 2026-11-18* ("an overlay that pops up that lists out each of
  those... indicate that the .shp file displays while the other files don't display, but are there and are necessary",
  rec 1:10:28 to 1:11:34). *Enforced by:* the script checklist (W3); VIDEO_RULES W-section.
- **R622 [global] Prepared data whose making the viewer can't see gets a line on where it came from, and is shown.**
  Instance: 05-A's hexagon shapefile: a mapping tool such as QGIS or ArcGIS made it, one hexagon per state, each tagged
  with its two-letter code; QGIS installed (free) to show the shapefile and its table on screen, so "State Abbr equals
  Dest State" is a match-up the viewer has already seen. Goes past R611 (a line and where to learn more): here the
  video shows it. *David, 2026-11-18* ("right now it's just a little bit of a mystery to my end user... how the
  shapefile came into being", rec 1:24:04 to 1:25:12). *Enforced by:* the script checklist; VIDEO_RULES W-section.
- **R623 [global] S4's ceiling is 2.15 s, and G33's mouse card shows once a video.** S4 written as its check stops
  (2.0 s had been flagged by every reviewer at 2.05 s; nothing rebuilt). G33 reads as R538: the card at the first step
  that needs a button or key, not every time (module 04's proposals 21 and 22). *David, 2026-11-18* ("I'll take your
  word for that one", rec 0:10:12; the card: "the default is once a video. I would imagine that would be fine", rec
  0:02:54). *Enforced by:* VIDEO_RULES S4, G33; `plan.SILENCE_MARGIN_S` unchanged.
- **R624 [house] Desktop takes work inside one open Tableau.** Once a Tableau is up, the next take or rehearsal opens
  its start workbook in it (File > Open, or undo back to the start) rather than launching Tableau again, to get round
  the "License Has Changed" dialog; the standing Tableau and the relaunch after about 2.5 minutes (never clicking the
  dialog, R4) stay as the fallback. To build and try before the next take. *David, 2026-11-18* ("if we work within a
  single instance of Tableau, we should get around that problem", rec 0:04:02 and 0:04:47). *Enforced by:*
  `pipeline.desktop.take` and `pipeline.desktop.session` (built 2026-11-18, X05; on by default after three
  rehearsals in a row reused one Tableau); VIDEO_RULES Part 2, the recorder.
- **R625 [approval] David's review of 2026-11-18 (Tableau Journey 2, 04-B to 05-B).** 05-B passed: its full final on
  Lambda, then HeyGen with the others (R613). Fix rounds for 04-B, 04-C, 04-D, 04-E and 05-A (R615 to R622), with the
  four open shoulds of the review file's call 1 and 05-A's two (a caption over the Open dialog, the caption's hop),
  since every one is re-voiced anyway; 04-A's IATA lines re-voiced (R616). 05-A's tab line is "the Hex Map tab"
  (R573: "A. HexMap" was heard as "a hex map"). Left: Tableau's own display ("Canc..", "Avg. .."), the outro picture
  missing in 04-C (not this video's subject), the standing Tableau (kept open). The overnight shared code is committed
  once the fix round passes. Module 04 and 05's proposed rules A to F are accepted (C10: a held shot is the camera's
  still framing; C11: a caption may cover text the line isn't about), built by a job after the fix rounds. Review
  record: `research/reviews/tj2_david_20261118/REVIEW.md`. *David, 2026-11-18.* *Enforced by:*
  `research/tj2_04_fix/BRIEF.md`.
- **R626 [approval] David passed the 2026-11-18 fix rounds (Tableau Journey 2, 04-A to 05-A) for HeyGen.** He
  watched all seven in `Review_20261119_tj2_fix` ("They all look good to me"), so every call in its REVIEW.md
  stands at its default: IATA and TMIN as voiced (the series IPA; "teemin"); R615 met by the 1.6 to 1.9 s pause
  before the roadmap, kept; 04-A keeps "table" (one meaning inside it); 04-D passes as it is, so the drawn
  pointer on its digits and "now joined" 2 s early get no further round (B8's pointer_park is for videos to
  come); 04-A's two long pans accepted; 05-A's QGIS picture without a title bar; QGIS left installed; the raw
  review transcripts stay out of git. The seven wait for HeyGen with the rest (R613's hold). *David, 2026-11-18.*
  *Enforced by:* `docs/VIDEO_STATUS_TABLEAU.md`.
- **R627 [approval] Journey 2 module 06 (Dashboarding: 06-A, 06-B, 06-C) is made unattended, and all work
  stops at 95% of the overall weekly meter.** The three first drafts to module 04 and 05's standard, started as
  soon as the dispatcher is ready; the chain's meter lane stops every job (module 06's and job X05's) at 95%
  overall, in place of R614's 99%, and if the three aren't done by then David and the dispatcher talk before
  anything more runs. HeyGen stays on hold (R613). *David, 2026-11-18* ("Go on 06, but let's stop at 95% overall
  usage. If we don't make it through the last three videos by 95%, we'll chat"; "Still holding on HeyGen for
  now"). *Enforced by:* `research/tj2_06/run_chain.py` (METER_STOP_95), `research/tj2_06/BRIEF.md`.
- **R628 [approval] David's review of 2026-11-19 (Tableau Journey 2 module 06).** 06-B and 06-C pass for HeyGen as
  they are. 06-A passes once its three notes are fixed (R629, R630) by a span round and a final on Lambda, with every
  check passing; no further review asked ("there's only a little bit of work that needs to be done for module six").
  The review file's nine calls: 1 (06-B's row below the fold at 04:58) left; 2 the last shot stays the whole window;
  3 (no term card in a side-layout intro) and 4 (the oval away over 60 s where the fill can't return) at their
  defaults; 5 (06-C's 19 px caret) kept, its waiver's reason this approval; 6 not run (the 06-A shoulds "don't bother
  me", 06-A 06:14 "okay the way it is", 06-B 01:06.6 "fine", 06-C's typed path "different on everybody's machine
  anyway"); 7 (the Map's stale title) left; 8 every pronunciation heard is fine ("Dest region is fine"); 9 the
  overnight shared code is committed. Calls 10 to 29 stand at their defaults. 06-C's "States" at 01:16.9 (frame
  2308), half a second longer: David then called it trivial, no fix. Module 06's proposed rules stay proposals.
  Review record: `research/reviews/tj2_david_20261119/REVIEW.md`. *David, 2026-11-19* (rec 0:00:22 to 0:43:33).
  *Enforced by:* `docs/VIDEO_STATUS_TABLEAU.md`.
- **R629 [global] A caption never covers a click target or its mark; the mark outranks the dialog it sits in.** Where
  no caption spot clears both the mark and the dialog around it, the caption takes a spot that partly covers the
  dialog but not the mark (or a narrower wrap, or a split); a spot over the mark is never the fallback. Instances:
  06-A 03:51.3 (frame 6940), the Edit Aliases OK's box under "I'll click OK. 2020's rows now read Q1, ..."; 06-A
  06:09.5 (frame 11084), the Actions dialog's OK box under "I'll click OK again to close the Actions dialog." The line
  check had found both and only listed them ("no spot clears every mark and dialog"). Tightens C2's "where no spot is
  free, partly covering a dialog is accepted". *David, 2026-11-19* ("partially blocked by a caption", rec 0:08:12;
  "obstructed by the closed caption", rec 0:12:43). *Enforced by:* the planner's caption chooser and
  `checks_r52x` caption_over (job F06A, `research/tj2_06_fix/`); VIDEO_RULES C2; and the round precheck's
  `round_lints.r629_targets`, a stop on any caption over a click target in the second before its click, a silent
  step's included (rule-checks 2026-12, `docs/rule-checks-2026-12.md`).
- **R630 [global] An option in a menu or list keeps its finished mark about half a second longer before the click
  that closes it:** whole at least 1.1 s before the click (P6's 0.6 s floor plus 0.5 s), so its label reads before it
  goes; where the line is too short, the footage holds before the click (R605). For new exercises and 06-A; videos
  already passed keep their plans. Instance: 06-A 01:13.3 (frame 2200), the box on Parameter... in the Create menu.
  *David, 2026-11-19* ("That needs to stay up on the screen just a little bit longer before clicking ... maybe a half
  a second longer. That is the word parameter should display on the screen perhaps a half second longer", rec
  0:06:52 to 0:07:39). *Enforced by:* the planner (an exercise's marks setting, job F06A); VIDEO_RULES P6.
- **R631 [approval] HeyGen: go for every Tableau video still without its avatar (lifts R613's hold).** 42 videos:
  Journey 1 02-C to 07-C, then Journey 2 01-A to 05-B, then module 06 once passed (R628); a video David hasn't passed
  gets no renders. Budget: the balance on HeyGen's page (2,139 credits on 2026-11-19); every video planned first and
  the badges totalled; the balance read before the first submit and after every video; stop and tell David if the
  plan's total exceeds the balance less 30, or a video costs more than its plan. Never buy credits or change the
  plan. Engines as R347 and R493. 02-D, 03-A and 03-B, whose saved edit no longer matches their passed final, get a
  plan rebuilt against that final, without changing what David passed. The 24 older intros that break R615: where
  fixing the art's exit changes neither the intro's audio nor its length, render now and fix the art in the same
  final; where it does, fix the timing first, so no credit is spent twice. The web app through its own Edge window
  (CDP 9338, its own tab), each final on Lambda with its renders and every check passing (R558 included), copied to a
  review folder with an `open_review.cmd` (mpv, R564); nothing uploaded. Work stops at 95% of the overall weekly
  meter. *David, 2026-11-19* (the session's brief; "If there are enough credits to cover all of our Tableau avatar
  needs, then please proceed. If there are not, please stop and let's talk", rec 0:47:39 to 0:48:39). *Enforced by:*
  `research/heygen_tableau/BRIEF.md`.
- **R632 [approval] David's look at the Tableau HeyGen finals (2026-11-20).** J1 07-B and J2 01-C pass with their
  Avatar IV intros' face jumps waived (07-B at render 23.36 s and 26.32 s, 01-C at 26.32 s: he watched the snippets,
  "fine"); both build as they are. Every other item in the review file is fine: the four flagged finals pass as built
  (J1 02-C's R558 flag, J1 07-A's oval hand-over frame, J2 03-B's 0.02 dB mix overshoot, J2 04-E's pane-divider
  pixels); the R572 clicks let through in passed bodies stay; the intros' lip sync stands; J1 03-A's opening art
  stays as passed (no 23-credit intro re-render, R615 waived for it); J2 01-A's carry-less hand-over passes. J1 03-A
  and 03-D pass too, their Avatar IV outros' one-frame head snaps waived (render 45.00 s and 40.20 s) after he watched
  the snippets in the review folder's `snippets\`; no re-render. *David, 2026-11-20* ("J1 07-B Dashboard Actions is
  fine. J2 01-C Choose Field is fine. 03-A and 03-D aren't built yet. Where can I see these two? The rest are fine.";
  then "03-A and 03-D avatars are fine. No re-render required."). *Enforced by:* the avatar steps files'
  `stage.face_jumps_ok` (07-B, 01-C, 03-A, 03-D), `docs/VIDEO_STATUS_TABLEAU.md`,
  `research/heygen_tableau/hg_r632.sh`, `hg_r632b.sh`.
- **R633 [approval] The Tableau Journeys on YouTube: unlisted, Look A thumbnails with the code, the drafted titles and descriptions,
  two playlists.** All 48 Tableau Journey videos (the 42 HeyGen finals and the six already up) go up **unlisted** (an
  exception to R5's private-only, as R531 was for the first six): uploaded private by `pipeline.publish.youtube`, then
  set unlisted, the AI-avatar flag on and confirmed (R334). Thumbnails in Look A of
  `Laptop2Setup/Review_20261120_youtube`, with the code chip (its `Look_A_06-C_with_code.png`): the light look, a
  cream page, the GiddyUp circle logo (`GiddyUp/Logo/In Production/CircleOnly.svg`) as it is on the left, "TABLEAU
  JOURNEY N" in copper over the name in dark brown, the course code (e.g. "06-C") in a small deep-red chip under it
  (the code in the description too). His first answer ("the one in the bottom left") was read as Look C, built, and
  corrected the same morning with an arrow on the sheet. Titles as that review file lists them (`Tableau Series | Journey N: <name>`, 23
  renamed). Descriptions in its format: R334's line first, what the video does, "What we cover", chapters from the
  final's part cards, the exercise code and playlist link, David and the Calendly link; tags as the Amazon Quick
  videos'. Playlists "Tableau Journey 1" (27) and "Tableau Journey 2" (21), course order, unlisted like the videos. The
  six already up get the new thumbnail and description and join their playlist. The API's quota (about six uploads a
  day) sets the pace. The superseded final and span rounds on D: may be deleted (their media; the records stay).
  *David, 2026-11-20* ("I like the one in the bottom left. Titles are fine. Description format with chapters is fine.
  I'm ok with moving forward. Please set videos to unlisted instead of private."; "These can be deleted"; then,
  with an arrow on the top-right sample: "THis is the one I want"). *Enforced
  by:* `research/thumbnails_tableau/`, `research/heygen_tableau/prune_superseded.py`.
- **R634 [global] After upload, R325 goes further: the locally made avatar cut-outs, our own catalogued Remotion
  renders, span, reel and failed rounds, and replaced takes' media all go; what stays is backed up first and
  proved by a rebuild drill.** Extends R325. Deleted too, once a video is uploaded: the avatar oval cut-outs
  (`avatar/**/ovals/*.mov`, ProRes made here by `pip_render` from the HeyGen MP4s that stay beside them); our own
  Remotion renders that CATALOG.md lists under a run's round folders (overlay, CTA and final rounds, "nothing new made
  or bought"; a catalogued HeyGen render such as `graphics/*_avatar_*` from the web app, `avatar_iii_proof`, and
  catalogued audio stay); span rounds (`spans_rN`), reels (`reel_rN`), and failed, stopped, superseded and scratch
  render folders (`_failed_*`, `_stopped_*`, `_superseded_*`, `_r*scratch`, `_r*_first_*`) as rounds; and a take
  that was replaced (no upload anywhere for it) is editing-room floor: all its media goes, the take and voice too,
  its records stay (tests read some). Anything named for YouTube stays. The HeyGen originals (MP4, WebM, WAV in
  `avatar/`) stay: HeyGen doesn't keep renders for us. Before any of it: every kept file is in Glacier Deep Archive and
  verified file by file, and one video is pruned (its media moved aside, not deleted), rebuilt from what's kept and
  compared with its uploaded MP4; the rest are pruned only on a pass. Archive copies that stay move back into D:'s run
  folders (no junctions). The ordinary D: backup skips caches, scratch and render frames. *David, 2026-11-20* ("Do we
  need all those renders? ... I don't know that we need art renders if we have the files to regenerate. Also we
  don't need Editing room floor renders."; then "Revised list is fine. sure we can move the 23 gb etc. Yes finish the
  ordinary d backup"). The drill (J2 03-C, `runs/_prune_after_upload_20261120/drill_tj203c/`): rebuilt 6,964 of
  6,964 frames, 0 differing (lowest SSIM 0.993), loudness identical, every check passed. **Rebuilding a pruned
  final:** `tools/overlay_review.py render --all` and `xml` on the approved overlay round, `pipeline.edit.avatar
  webapp` for the intro and outro (open head from `research/heygen_tableau/v/<pfx>_open_head.txt`), then
  `pipeline.edit.final_remotion` as the original (`research/prune_after_upload/drill_tj203c.sh`). *Enforced by:*
  `research/prune_after_upload/` (`inventory.py`, `prune_apply.py`, `backup_kept_archive.py`, `move_home.py`).
- **R635 [house] Quick Sight 2027 videos: every intro has three.js opening art and R612's side layout.** Each new
  Quick Sight video (research/qs2027, N01 to N31) gets its own three.js intro art (R576), and its intro is laid out as
  the Tableau videos' were: the presenter starts small in the lower-left oval, the captions sit upper left, and the art
  fills the right side, so the opening picture is more visible (R528, R612; the avatar file's
  `stage.quick.intro_layout: "side"`). *David, 2026-11-24* ("In Tableau, we created three.js intro vids for each
  exercise. Also the Avitar size was reduced and placed in left corner so that into viz was more visible.").
  *Enforced by:* `stage.py` `intro_layout`; the stage's checks (C7, X7); VIDEO_RULES G22.
- **R636 [house] The side layout's presenter is the stage's left-third pose, not the small oval.** In the intro's
  side layout the presenter stands in the left third at X7's 75%, against the frame's bottom edge, from the first
  frame; the small oval comes only at the hand-over to the screen. This corrects R612's and R635's "lower-left oval",
  which paraphrased David's "lower left-hand corner"; the word "oval" was never his. *David, 2026-11-17*
  (`Laptop2Setup\Review_20261117_fixes\REVIEW.md` call 2 passed with this default; on 03-A: "Let's rework this one so
  that it is like 03-B and 03-C; i.e., so that the avatar is in the bottom left corner"), and *2026-11-24* (R635's
  "Avitar size was reduced and placed in left corner"). Checked 2026-11-25 by job F1: the 2027 finals' shoulders span
  x 42-638, the Tableau J2 side layout's x 34-633 (`research/qs2027/F1/intro_layout_tableau_vs_qs2027.png`).
  *Enforced by:* `stage.py` `intro_layout` with `quick.left_scale`; VIDEO_RULES G22.
- **R637 [house] The avatar's engines: Avatar 6 Turbo on the intro and outro, Avatar III in the ovals.** The intro
  and outro render on HeyGen's Avatar 6 Turbo with calm motion ("More expressive motion" off; Motion Calm where the
  flow offers it), replacing R347's Avatar IV there; the ovals stay on Avatar III as R347 says. Turbo is about 20
  credits a minute against IV's 31. Removing the background on this PC (Robust Video Matting) is parked: David saw
  it and judged it not ready, and transparency isn't the priority now, so the transparent renders still come from
  HeyGen (AI Studio's background Remove and WebM, the pipeline's route). AI Studio has no Calm preset, so the first
  Turbo intro there is checked for hands in frame before it is used; R242 (badges to David before credits are
  spent) stands. Evidence: `research/avatar_oss/heygen_avatar6/NOTES.md` (Turbo Calm intro and oval clip with no
  hands; the local cut-out). *David, 2026-12-01* ("For now, it seems best to stay with HeyGen and to use Avitar 6
  Turbo. I think I still want to stay with Avitar III for the ovals."; on the cut-out: "Robust Video Matting is
  decent but the example I saw is not ready for primetime. Let's put this on the backburner. Transparancy isn't the
  high priority right now."). Amends R347. *Enforced by:* not yet: `heygen_body.py` and `heygen_stage.py` still
  choose Avatar IV for the intro and outro. [house]
- **R638 [approval] David's review of Quick Sight 2027 Journey 1 (00 to 07), 2026-11-30 and 12-01.** Pass, ready for
  publication: 02a, 04a, 05a (alterations). Pass, on to HeyGen: 00 (its oval from 0:55.7 to 1:02.0 re-rendered there,
  as it mouths the old words), 01. Pass once fixed, then HeyGen: 02 (A-FirstBuild named, boxed and clicked while
  zoomed in, the caption off it), 06 (the analysis named). Fix: 03 (five notes, one a take: Add's arrow clicked so its
  grid of chart types shows), 04 and 05 (the analysis named), 06a (seven notes and new intro art, R642), 07 (the
  presenter's fade-out and back in 2.3 s removed; the camera stays on the back arrow until the line reaches Publish
  dashboard; the analysis named). J1 call 5 settled: 03's scroll-back line is cut, not explained. Every other call's
  default stands. No HeyGen until there are credits (David 2026-12-01 21:58). *David, 2026-11-30 and 2026-12-01*
  (four recorded reviews). The notes, his words and times:
  `research/reviews/qs27j1_david_20261201/REVIEW.md`. *Enforced by:* the fix jobs E1 to E3
  (`research/qs2027/BRIEF.md`, "Added 2026-12-01 22:10"). [approval]
- **R639 [global] A line that opens something saved earlier says its on-screen name.** "In the list that appears, I'll
  click C dash Calcs", not "our analysis" or "the analysis from earlier": the name the viewer sees in the list,
  spoken as the series speaks it (R338: a hyphen is "dash"), with the mark on its row. R443 stands for videos (no
  video names another video or its place in the course); an item's own name on screen isn't a video's. Reverses J1
  review call 3's default. For every video from here on, and for each Journey 1, 2 and 3 video still before David's
  review. *David, 2026-12-01* (05 at frame 1600: "should say C-Calcs ... I've actually already mentioned this on some
  previous videos. I think it should be clear from this point forward, so I'll not mention that on future videos,
  but of course, we do need to fix that."; 02: "We should mention the name of that analysis, that is the
  A-FirstBuild"). *Enforced by:* the lines (`make_steps.py`); since 2026-12-02 the narration build stops before
  voicing a line that clicks a saved item's row without its name (or with a hyphen not spoken "dash"), the script
  lint lists it, and the round precheck stops on it (`pipeline/narration/saved_names.py`,
  `round_lints.r639_r640`; `docs/rule-checks-2026-12.md`). [global]
- **R640 [global] A click on a row in a list (an analysis in the Analyses list) waits for its whole name.** The line
  says the full name, a short beat, then the click, then the words that confirm the result ("and it opens"), as R630
  already does for list options: the step is planned as an option (`option_mark`). W2's click 0.35 s after a name
  starts stays for other targets. *David, 2026-12-01* (06a at frame 1148: "we need to wait a little bit before we
  click on D-formatting after we say, 'I'll click on D-formatting.' ... normally we would say, 'I'll click
  D-formatting,' and then click, and then say, 'And it opens.' Push back if I'm misremembering rules." He was half
  right: W2 clicks 0.35 s after the name starts, which on a long name lands on its first letter). *Enforced by:*
  the steps' `option_mark` and R630's planner; `mark_timing`; since 2026-12-02 the round precheck stops a click on
  a saved item's row before the name's last word ends plus a 0.3 s beat (`round_lints.r639_r640`;
  `docs/rule-checks-2026-12.md`). [global]
- **R641 [house] The outro's closing call to action is rendered on HeyGen once and reused.** The closing sentences
  every outro shares ("If you enjoyed this video, please subscribe ... Visit GiddyUpData.com to see David's courses and
  services.") are rendered once per look and engine and spliced onto each video's own outro render
  (`pipeline.edit.graft_outro`, R395's method: the cut in the pause before "If you enjoyed this video", under the
  dissolve while the presenter moves to full frame), so each outro render is only its recap. For the Quick Sight 2027
  HeyGen batch on. *David, 2026-11-30* (rec 1 38:21: "the ending seconds always end the same. Are we re-rendering
  that each time, or did we render those ending frames once ... That would be preferred since it would save on our
  rendering cost."). *Enforced by:* not yet: the HeyGen batch's plan. [house]
- **R642 [video: qs1_section_d_themes] Themes (06a) gets three.js intro art.** Three ideas rendered in three.js as the
  new videos' (R635), the best placed in the video, the other two in the review folder's `intro_alternates\` for
  David to choose from. *David, 2026-12-01* (rec 4 33:01: "Let's go ahead also and create some intro art ... create
  three options for that. You choose the best one and place it within the video, and then we'll choose from
  there."). *Enforced by:* job E3. [video: qs1_section_d_themes]
- **R643 [global] A value or item a line reads aloud with no mark on it stops the round, not just a listing.** K9's
  measure (`checks.check_values_listed`: a number the line names, found on screen past the camera's rest zoom, is in
  the step's `values` so its labels can be checked) and the "read aloud, no mark" findings the line check lists today
  become a round precheck stop. As with R639, R640 and R629's click check: listed on a video David passed, and
  waivable with the reason in the step's `lint` ("K9"). Found in 5 reviews (`docs/rule-checks-2026-12.md`, the
  table). *David, 2026-12-02* (call 3 of the rule-checks job: "Yes"). *Enforced by:* to build (the rule-checks
  thread's next step). [global]
- **R644 [approval] The rule-checks backfill's video findings are not fixed.** Its 13 Quick Sight videos whose row
  click comes before the whole name (R640; 28 RLS/CLS the worst, five clicks 1.3 to 3.2 s early) and its 4 Quick
  Sight 2027 videos with a caption over a click target as it comes (R629: LAC-W, Joins, Custom SQL, Capstone) stay as
  they are: no re-voice, no new round for them. The checks stand for every new round. *David, 2026-12-02* (calls 1
  and 2: "No"). [approval]
- **R645 [approval] David's review of 2026-12-02 evening: 03, 06a, 08 to 12.** Pass, ready for HeyGen: 03 Sankey.
  Pass, ready for publication: 06a Themes (the 1:47.2 oval's 30 fps render left as it is; the outro hand-over's oval
  out and back in accepted, no rule), 08a and 09a (their cards). Fix: 08 (21 lines' "workbook", a sound cut), 09
  (marks on the new empty visual and the table, the Properties pane closed for them, a cut word, a shorter sentence,
  the sparkline limits said to be a table's), 10, 11, 12 (marks, captions, zoom, a card, wording). 13 to 22 not yet
  reviewed. *David, 2026-12-02 19:22* (one recording). The notes, his words and frames:
  `research/reviews/qs27_david_20261202_eve/REVIEW.md`. *Enforced by:* jobs H1 to H4 (`research/qs2027/BRIEF.md`,
  "Added 2026-12-02 22:15"). [approval]
- **R646 [house] An analysis with one sheet "opens on its single existing sheet".** Never "opens on its one sheet",
  which the clone voices confusingly. For every video, the ones already built and not yet published included.
  *David, 2026-12-02* (10 at frame 1874: "Let's change the wording to be, 'And it opens on its single existing
  sheet.'"; 11: "For all future videos, we're just going to need to reword that as discussed earlier."). *Enforced
  by:* the lines (`make_steps.py`); job H4 greps every Quick Sight exercise. [house]
- **R647 [global] A Quick Sight line names a file by its type: "Excel workbook", never a bare "workbook".** In Quick
  Sight a viewer who knows Tableau reads "workbook" as Tableau's; the uploaded file is an "Excel workbook" (a "CSV
  file"), the thing made from it a "dataset", and where a field's type is set the line says where ("set as a date in
  SPICE", not in Excel). Lines, cards, captions and intro art alike. *David, 2026-12-02* (08 at frames 120 to 3176:
  "for every instance of the word workbook, we're replacing it with the phrase Excel workbook"; frame 590: "we're
  setting it as a date in SPICE and not in Excel"). *Enforced by:* the lines; job H4 greps every Quick Sight
  exercise. [global]
- **R648 [approval] David's review of 2026-12-03 on the second laptop: 08 to 12 re-checked, 13 to 16 watched.** Pass, ready
  for HeyGen: 08, 09 (its two default calls stand: the pane closed once, note 8's wording), 10 (the unmarked
  Properties pane at 3:48.8 let go), 11 (the unmarked new visual at 1:54.8 let go), 12. Fix: 13 (a Custom card; the
  tree map's title shows the parameter, so the exercise and manual change; the "beyond the scope" lines go), 14
  (a click hold, a caption's "+All", "alphabetically", a box on "Saved", a pause inside "Group by well", a card for
  the three steps, a box on the categories, a fact check on parameter values), 15 (a pointer to the playlist, one
  sentence dropped, "we discussed"), 16 (a click hold, two boxes in order, a mark on Furniture, captions off the
  panel). 17 to 22 not yet reviewed. *David, 2026-12-03 11:44* (one recording). The notes, his words and frames:
  `research/reviews/qs27_david_20261203/REVIEW.md`. *Enforced by:* jobs K1 to K4 (`research/qs2027/BRIEF.md`,
  "Added 2026-12-03 16:45"). [approval]
- **R649 [global] A step that needs something set up in an earlier video says so, and points to the playlist.** The
  line says it was set up in an earlier video and sends the viewer to the series playlist ("We set up Navigate to
  Details in an earlier video. Check out the Quick Sight Journey 2 playlist to review it."), never the video's name.
  The exception R443 allows for a setup the step can't do without; R443 holds everywhere else. *David, 2026-12-03*
  (15 at 2:29.8: "We don't have to say the name of the video. In fact, I think that we should not, but we can
  reference the playlist."). *Enforced by:* the script review (VIDEO_RULES W48). [global]
- **R650 [global] A caption never covers a panel the step works in while there is room elsewhere.** The whole open
  panel (the Properties or Actions panel, an editor), not only the click target: the caption moves (bottom centre, or
  the centre of the screen when that is clear) or wraps taller and narrower (three lines, R53) before it sits on the
  panel. Sharpens R182. *David, 2026-12-03* (16 at 5:28.1, 6:26.4 and 6:40.5: "there's no reason for it to cover up
  any portion of the Properties panel"; "we could put more than two lines, and thus make it taller as opposed to
  wider"). *Enforced by:* `plan.keep_clear` (to add: the open panel's box for the step's lines), the captions check
  (job K4). [global]
- **R651 [global] A click holds until its ring has gone before the pointer moves on.** When the pointer leaves the
  click target at once, the viewer can miss the click. In a take, the move waits; on a finished take, the picture
  holds after the click (a held frame, no reshoot). *David, 2026-12-03* (14 at 1:48.5: "the circle that pulsates
  around the cursor disappears before movement happens"; 16 at 2:56.9: "I think we can pause a little bit without
  having to reshoot anything"). *Enforced by:* the marks check (job K4: a click whose pointer moves before its ring
  ends is listed). [global]
- **R652 [global] Steps the voice counts off ("First ... Then ... And ...") get a card listing them.** Or, where it
  reads better, a full fade from the screen to a graphic of the steps. *David, 2026-12-03* (14 at 10:08.8 to 10:23:
  "a card that has those three steps listed out, or even if it makes sense, a complete fade out of that screen onto a
  graphic ... whatever works for the best clarity"). *Enforced by:* the script review (W49). [global]
- **R653 [global] A name on screen is voiced with no pause inside it.** "Group by well" is said as one name, with no
  gap between its words (a hyphenated spelling for the voice, a re-voice, or a cut of the gap); measured on the voice
  file. *David, 2026-12-03* (14 at 6:28.0: "there needs to be no pause between those three words"). *Enforced by:*
  the voice check (job K4: a gap over about 0.15 s inside a quoted or capitalised name is listed). Widened
  2026-12-04: every well's name ("Values well", "Group by well", "Color well"), every function's name ("sumOver"),
  and any name of several words, so nothing sounds strange to a native speaker (David, 14 rec 0:16:57: "any other
  place where we would potentially have an issue with spacing that's just going to sound strange to a native
  speaker is something that we should address in a rule"; 22 at 16:26.2, "sum over" voiced as two words). [global]
- **R654 [global] A visual whose measure a parameter switches shows the choice in its title.** The title carries the
  parameter, so it updates with the control, as the bar chart's does in Measure Switching; never a title naming a
  measure the control isn't on. Exercises and manuals alike. *David, 2026-12-03* (13 at 5:09.7: "I think we're going
  to need to do the same thing for the title for the tree map, and this also means that the exercise itself is going
  to need to be updated in the Word document and PDF"). *Enforced by:* the manual review; job K3 for 13. [global]
- **R655 [global] The recap claims only what the video did.** "We discussed" for what was only talked about, "we
  saw" for what was shown. *David, 2026-12-03* (15 at 4:32.6: "we didn't see necessarily ... every example of when a
  pie or a donut is honest ... we should therefore just say, 'We discussed when a pie or a donut is honest'").
  *Enforced by:* the script review (W50). [global]
- **R656 [approval] David's review of 2026-12-03 evening on the second laptop: 17 to 19 watched.** Fix all three. 17: intro
  art remade with real country outlines (Blender), the parameter's earlier setup pointed to, a box on Publish, what was
  set up before said near the start, the two native map kinds named with a picture each, the pin icon shown, the
  recap's last two sentences dropped. 18: the same early setup line, a box shown whole, one confusing line said
  plainly, "show the navigation pane". 19: "no bullet chart natively, but the Highcharts visual ... from JSON", JSON
  for "code" where it fits and voiced jay-SAHN, a box on the starting chart, "which we copied from the manual" and the
  chatbot alternative, the JSON brought back for the 200%, the Extra Credit's colours (no red and green; the manual
  too); the caption's "652 143" stays; Rick Astley stays. *David, 2026-12-03 20:39* (one recording, on the morning's
  copies: 17 r9, 19 r8). The notes (21 to 41), his words and frames: `research/reviews/qs27_david_20261203/REVIEW.md`,
  "Recording 2". *Enforced by:* jobs L1 to L3 (`research/qs2027/BRIEF.md`, "Added 2026-12-03 22:45"). [approval]
- **R657 [global] What a video builds on from earlier videos is said near its start.** A short line early on names, at
  a high level, what was set up before (in 17: the parameter, the linked dashboards, the filter) and sends the viewer to
  the series playlist ("Check out the Quick Sight Journey 2 playlist for more information"), never a video's name.
  Widens R649 (each step's own pointer) to the whole video. *David, 2026-12-03 evening* (17, rec 0:18:16: "we are going
  to have to tell the end user early on what was set up previously, at least at a high level"; 18, rec 0:31:58:
  "anything in this video that is built on previous videos' work does need to be mentioned near the beginning").
  *Enforced by:* the script review (VIDEO_RULES W55). [global]
- **R658 [global] A kind or a state the line names that the take doesn't show gets a picture on screen.** Two kinds
  named together (a filled map and a points-on-map visual) each get a picture, with a line drawn from each name on the
  card to its picture; a state the take never shows (a field with the pin icon beside one without) gets a picture made
  for it, by a short retake or a temporary change to a dataset if need be, and the script is reworked round it.
  Sharpens R75. *David, 2026-12-03 evening* (17 at 5:49.5, 5:58.7, 6:03.2 and 6:05.7: "we may even need to put up on
  the screen examples. In fact, I think that we do need to do that"; "That's probably another place where we need a
  picture up on the screen"). *Enforced by:* the script review (W56). [global]
- **R659 [global] Map art uses real outlines.** Countries, states and regions drawn from boundary data (the Census
  Bureau's cartographic files, Natural Earth; public domain), never hand-simplified shapes. *David, 2026-12-03 evening*
  (17's intro: "the countries' shapes are just too far away from what they actually should be shaped like, especially
  the US ... The concept is fine"). *Enforced by:* the art review (W57). [global]
- **R660 [global] Every line is one a viewer of this video alone can follow.** Plain words that say what the thing is
  for ("This dashboard stands in for any dashboard a reader might want next" is not), the thing named rather than "it"
  where the screen holds several ("to show the navigation pane"), and no closing line that leans on ideas the video
  didn't teach (17's "A filter that covers every visual takes each new visual along with it"): such a line is said
  plainly or dropped. Sharpens R12. *David, 2026-12-03 evening* (17 at 6:32.2: "difficult to understand, especially as
  a standalone kind of video ... I think the way to handle it is simply to drop those last sentences"; 18 at 1:19.6 and
  2:07.2). *Enforced by:* the script review (W58). [global]
- **R661 [global] A mark shows whole on screen.** Its whole outline is inside the frame with a margin while it shows;
  where the camera is too close for that, the camera eases out, and the box hugs the thing (R84). *David, 2026-12-03
  evening* (18 at 2:28.4: "most of it's not displaying on the screen, or it's displaying near the edge ... we're
  probably going to have to zoom out a little bit ... and try to tighten up that rectangle"). *Enforced by:* the marks
  check (to build: a box whose drawn outline runs within about 12 px of the frame's edge, or off it, while it shows is
  listed). [global]
- **R662 [global] A line that refers back to something shown earlier brings it back on screen.** "That's the target
  option setting again" shows that setting again (the JSON, or the part of it with the 200%), so the viewer ties the
  words to it. *David, 2026-12-03 evening* (19 at 5:49.0: "I think that we should actually bring up the JSON again at
  that point ... The idea is that that will help the learner make the connection"). *Enforced by:* the script review
  (W59). [global]
- **R663 [house] What the viewer pastes is named for what it is.** In the Highcharts videos, the chart's JSON is
  "JSON", not "code", except where the screen's own word is code (the code editor, Apply code); the Highcharts visual is
  introduced as drawing charts Quick Sight has no native visual for, from JSON; where the JSON comes from the manual,
  the line says so and adds that a chatbot can write it from the data for anyone without the manual. JSON is voiced
  jay-SAHN (2026-10-27's pick), checked by ear on the clone, not by a transcript. *David, 2026-12-03 evening* (19 at
  0:19.7, 0:40.9, 3:01.9, 3:03.5: "At every point where it makes sense, I would rather say JSON ... than simply code";
  "if you do not have access to the manual, work with a chatbot to generate JSON that will work with Highcharts").
  *Enforced by:* the script review (W60), `exercises/pronunciation_common.json`. [house]
- **R664 [global] A field added to a visual "is added to" it, never "joins" it.** "Join" is a Quick Sight feature (two
  datasets joined), so "Region joins the table" sounds like one. Say "is added to the pivot table", or name the well it
  lands in and show it. The same holds for any word that names another feature of the product (join, filter, group,
  parameter, action): used only for that feature. *David, 2026-12-04* (21 at 1:54.1: "it sounds as if we are creating
  a join between two different datasets, which of course is not the case"; 22 at 10:14.2 and 12:45.7: "Again, the use
  of the word joins is confusing in that place. So we could say, 'And it is added to the pivot table'"). *Enforced
  by:* the script review (W62); a lint of every line for "join" outside a join step (job U4). [global]
- **R665 [global] The presenter oval stays at least 5 s, or isn't shown.** A stay that can't last 5 s (no corner clear
  that long) is dropped, even if that leaves the presenter away more than a minute: a short stay is worse than a late
  one. Amends X6 and R510 ("about once a minute"). *David, 2026-12-04* (19 at 3:17.3 to 3:21.7: "I think we need to
  make a rule that says that an avatar needs to display for at least five seconds ... We should not show the avatar if
  it can't display for at least five seconds"; 21 at 0:58.6: "If we have a choice between an avatar not displaying
  every minute and an avatar displaying less than five seconds, we will simply delay the display of the avatar beyond a
  minute"). *Enforced by:* `pipeline.edit.pip` (a stay under 5 s is lengthened where its corner stays clear, else
  dropped) and the stage's precheck (a stay under 5 s stops), job U4. [global]
- **R666 [house] LAC is said letter by letter, with its dash.** "L A C dash A", "L A C dash W" (LAC alone "L A C"),
  never "lack" (amended 2026-12-04 afternoon: David, "I want 'L A C dash A' or 'L A C dash W'"). *David, 2026-12-04* (21 at 1:40.0
  and 3:30.0: "LAC is pronounced lack. That is incorrect. We should refer to this as the literal letters L-A-C"; "It
  should be spelled out one letter at a time ... for this and all future videos"). *Enforced by:*
  `exercises/pronunciation_common.json` (job U4), checked by ear on the clone. [house]
- **R667 [global] Less camera movement: mark and click before the camera moves, and don't move when both fit.** A
  click's target stays in view until the viewer has seen it chosen (16's Actions); a box is drawn and a click made
  before any pan away from it; a title and the thing under it (a panel's title and its formula) stay in one view when
  both fit at a readable size, with no pan between them; the camera zooms out before an arrow or box is drawn, never
  while; showing where a field landed (a well and the visual) is one gentle move, not a bounce. Sharpens R509 and R651.
  *David, 2026-12-04* (16 at 5:42.4: "it needs to pause long enough so that the end user can see the actions was
  clicked on"; 22 at 3:33.0: "we can draw the rectangle around the title and also click on it before we pan"; 22 at
  11:13.1: "there's really no need to pan at all ... In general, less movement is better"; 22 at 13:49.2: "We should
  zoom out earlier so that we can see the drawing of that arrow"; 21 at 1:58.3: "We'll need to be careful not to
  whiplash our users"). *Enforced by:* the marks check (a mark drawn during a camera move, a pan starting before a
  click's mark is whole, listed) and `camera.py` (job U4 builds both). [global]
- **R668 [house] Re-checks come as one review reel.** After a video's first review, David's re-check of the changed
  parts is one MP4 per sitting: each range from the sheet's time table, 1.5 s either side, with a banner naming the
  video, its time on the review file and what to check, and an mpv chapter per range; the full review files stay beside
  it for anything he wants to see whole. *David, 2026-12-04* (rec 0:09:10: "for any subsequent review, we could have a
  special review video that only shows the changes ... on the screen we would see the number 14 ... followed by a
  timestamp ... and would only show that portion of the video, or maybe a second or two before and a second or two
  after ... That could be a real time saver for me"). *Enforced by:* `tools/review_reel.py` (job U4). [house]
- **R669 [house] Each line that points to the playlist or an earlier video gets a YouTube card.** A playlist card (the
  Journey's playlist) at the builds-on line (R657) and at each line naming something added in an earlier video, up to
  YouTube's 5 a video, each timed for a moment when the player's top right corner (where the teaser shows) has nothing
  the viewer needs. Listed per video in `youtube_cards.json` beside its steps when the video is finished; added in
  YouTube Studio after the private upload (the API has no cards). *David, 2026-12-04* (14 at 1:39.9: "would it be
  possible for you to put the little link card that shows up on YouTube videos that somebody could click on to get to
  that playlist directly?"; 16 at 1:45.7: "the card that shows up on YouTube needs to be placed so it doesn't
  interfere with anything important on the screen"; 17 at 4:22.4, 18 at 1:03.0). *Enforced by:* the card list (job
  U4); the upload checklist. [house]
- **R670 [global] An explanation over several sentences gets a card that follows the words.** A function's syntax
  (sumOver's measure, partition list, calculation level), a keyword in a formula, or two ideas set side by side (a table
  calculation against a LAC-W at PRE_FILTER): a card shows each part as it is said and fades when the explanation
  ends. Widens R652 (steps counted off). *David, 2026-12-04* (22 at 1:45.4: "It would be useful to have a card pulled
  up here to go along with the dialogue to help the learner track"; 21 at 12:58.9: "We should pull up a card to
  demonstrate that"; 22 at 15:42.8: "It would be nice to have a card displaying on the screen as we're discussing
  this. This will help the learner focus"). *Enforced by:* the script review (W65). [global]
- **R671 [global] What a video says about the product is true even at a high level, and its sources are named
  plainly.** A behaviour with exceptions says so in a phrase (LAC-A respects the filters; some level-aware calculations
  run before them), checked against the user guide with sources in the job's DONE; the details may stay out. "The user
  guide" is never said bare: the course manual, and for anyone without it, AWS's Quick Sight user guide. *David,
  2026-12-04* (21 at 7:57: "We do need to mention that that is the case. There are LACs that react differently with
  filters"; 22 at 9:09.8: "make sure that anything that is stated in that previous video is factually correct, even if
  it's only stated at a very high level"; 22 at 9:38.1: "It may not be obvious to the learner what we mean by user
  guide ... the manual provides additional information, but also ... if you don't have access to the manual, you can
  look this up in AWS's user guide"). *Enforced by:* the fact check (FACT_CHECK.md per exercise), the script review
  (W67). [global]
- **R672 [approval] David's review of 2026-12-04 on the second laptop: 13 to 22.** 13, 14, 15 and 18 pass, ready for HeyGen
  (13's manual change confirmed done by K3). Fix: 16 (hold on the Actions click), 17 (intro art: the contiguous US
  only; France and Australia stay), 19 (a presenter stay under 5 s), 20 (a box on the starting chart; reword "and say
  it has no type"), 21 (notes 54 to 63), 22 (notes 64 to 85). Calls: JSON clip 4 confirmed by ear; every other call's
  default stands. *David, 2026-12-04 07:51* (one recording). The notes (42 to 85), his words and frames:
  `research/reviews/qs27_david_20261204/REVIEW.md`. *Enforced by:* jobs U1 to U5 (`research/qs2027/BRIEF.md`,
  "Added 2026-12-04 12:55"). [approval]
- **R673 [global] A line may point ahead only to a video already made.** The no-teasing rule (R443, W34; June's
  "no future-episode teasing") is about promising videos that don't exist yet. When the later video is made, a line may
  say it covers the topic, as "a later video in this playlist" (never its name, R657). Amends R443. *David, 2026-12-04*
  (on note 74, 21's PRE_FILTER mention: "The point of the house rule from June is to not promise videos I haven't
  created yet. One of our videos already covers the promised video so I think this isn't a problem."). *Enforced by:*
  the script review (W34). [global]
- **R674 [global] An abbreviation is expanded the first time a video says it,** in the product's own words, then
  said as letters (W41): "a level-aware calculation, aggregate, or L A C dash A" (the user guide: "level-aware
  calculation - aggregate (LAC-A)", "level-aware calculation - window (LAC-W)"). *David, 2026-12-04* ("Probably we
  should say what those letters stand for the first time we say them"). *Enforced by:* the script review (W68); the
  fact check for the expansion's wording. [global]
- **R675 [global] Nine pulls between earlier decisions, settled.** Each pair below pulled against each other and
  neither named the other; the combined rulebook (job U5, note 46) sent each to the editor. David's answers:
  (1) The presenter's two carried stays (on from the full-screen intro, and into the outro) keep about 4 s (R493);
  every other stay is at least 5 s or not shown (R665). Amends R665.
  (2) A stay too short for 5 s grows at its start first, and ends later only where that can't reach 5 s (R665 against
  R299's fade before the idle mouth).
  (3) A box drawn in one line for the next line's click stays up while the camera zooms in to it (R499 stands); the
  camera holds still from when it arrives through the click and 0.65 s after (R586).
  (4) R588's "a key a silent step presses is said within a second" covers a key a line names; a step done only for the
  video may still play silent and fast (R550, R555).
  (5) A move too far to pan still goes out to the resting view, holds and goes back in (R345 stands); every other
  change of view is one move (R569, R667).
  (6) R594's "highlight" is any mark; where a mark can't both stay up its floor (1.8 s) and be gone by the next naming
  line's first word, the floor wins and the mark stays a moment into the next line.
  (7) A picture card standing in for a window the take didn't record comes up as the click's ring goes (about 0.9 s),
  not over the ring (R589's 0.5 s, R574's "as the click lands", against T8 and R651's hold).
  (8) On a rebuild of a video David passed, the presenter-placement stops (R665's short stay, R625's A3) are listed,
  not stops: a passed video isn't re-opened for what David accepted (as R643 does).
  (9) R582's slack (a click's result looked for a frame or two before the logged click) holds only where the take's
  log can be late (Tableau Desktop); R583 (a menu opening or a toggle counts as a click's result) is on by default for
  every take.
  *David, 2026-12-04* ("Correct" to each recommendation in
  `research/qs2027/U5/QUESTIONS_DAVID.md`). *Enforced by:* the combined rulebook (X6, K6, K10, P7, X9, W40, W2);
  `pipeline.edit.pip` (`r665_fix`'s order, the carried stays, `run_passed`); the card timing and R582/R583 defaults
  (job V2). [global]
- **R676 [house] A re-check's checks are lettered under each video.** On a re-check sheet and its review reel, the
  rows under each video are lettered A, B, C (then AA, AB), starting again at A for each video, so David says "21 C
  passes", not a time range. The letter shows on the sheet (a Letter column), the clip's full-screen card, the banner
  ("21 C  3:01.5-3:39.0 ...") and the mpv chapter. Amends R668. *David, 2026-12-04 18:42* (re-check recording, 10:05:
  "put letters as sub-markers under each video ... should simply be the letter A. That's a lot easier to say").
  *Enforced by:* `tools/review_reel.py` (`letter`, `tag`), `research/qs2027/scripts/make_recheck.py`,
  `tests/test_review_reel_r668.py`. [house]
- **R677 [approval] David's re-check of 2026-12-04 evening (the reel): 16, 17, 19, 20 pass, ready for HeyGen.** 21 fix
  (notes 86, 87: "however the visual is grouped" cut; the visualDimensions hint rewritten as a built-in parameter, per
  Fable's check), 22 fix (note 89: "on a plain field" removed from voice, caption and card; note 88, the box round Edit
  gone before the camera moves, since 22 re-renders anyway; note 90, the listed breath, passes). *David, 2026-12-04
  18:42* (one recording). Notes 86 to 91, his words: `research/reviews/qs27_david_20261204_eve/REVIEW.md`.
  *Enforced by:* jobs Y1 and Y2 (`research/qs2027/BRIEF.md`, "Added 2026-12-04 19:50"). [approval]
- **R678 [approval] David's re-check of 2026-12-05 07:40 (the lettered reel): 13, 14, 15, 18 and 22 pass; 22 is ready
  for HeyGen.** 13 to 20 and 22 are now ready (9 videos). 21: A, D, E, F, G, H pass; B (the hint) and C (the Region
  chip) wait for his re-check after job Z1's explainer of visualDimensions, built through the API only, as he asked
  (note 92: "don't build it via the browser. Build it via AWS CLI."). His question whether the manual has it: yes, the
  Journey 2 manual's LAC-A Extra Credit, pages 197 and 198 (note 93). R676 amended (note 95): the sheet letters each
  video's checks in time order, the order the reel plays them. *David, 2026-12-05 07:40* (one recording). Notes 92 to
  95: `research/reviews/qs27_david_20261205/REVIEW.md`. *Enforced by:* job Z1 (`research/qs2027/BRIEF.md`, "Added
  2026-12-05 08:40"); `research/qs2027/scripts/make_recheck.py` and its test. [approval]
- **R679 [approval] 21 LAC-A passes whole (David, 2026-12-05, after reading the visualDimensions explainer).** His
  words: "I've read the bit about ${visualDimensions} and I understand. Video 21 is fine in that regard." That settles
  21's two open checks, B (the hint, 13:25 to 13:53) and C (the Region chip, 13:45 to 13:50, which plays inside the
  hint). 13 to 22 are now all passed (10 videos). HeyGen still waits: "I'm not ready for HeyGen yet", so no HeyGen spend
  until he says go. *David, 2026-12-05* (chat). Note 96: `research/reviews/qs27_david_20261205/REVIEW.md`. [approval]
- **R680 [global] How strict three of the new checks are (David, 2026-12-05, "all ok" to the rules jobs' calls).** (1) A
  click made off the screen (the camera has left it) stops the round before render; a step waives it only with its
  `lint` "R667" and a written reason; on a video already passed it is listed. This amends the "less camera movement"
  row, which said "listed, never a stop". (2) An overlay's finished state holds at least 1.6 s before its exit (T7's
  house value, the median of 291 measured holds, R603's method); a mark keeps P7's 1.0 s floor; a chapter card runs 3.2
  s so it holds 1.6 s. (3) A plan's voice edit within 50 ms of a word's end stops the round only when it is louder than
  -30 dB; a quieter one is listed (S13, R418: David heard -16 and -22 dB on 22's round 9 as a skip and a cut word, and
  not -33 to -48 dB). Also decided by the dispatcher and not objected to: W41 lists a one-word name voiced as two with
  no gap; the run-on trim never cuts into a word on any video (where it cannot trim, the two clips overlap by up to 50
  ms: a stop before render on a video not passed, listed on a passed one; settled by the dispatcher 12-05 after job Q3).
  *David, 2026-12-05* (chat). Calls: `research/qs2027/CALLS_20261205_Q2.md` items 4 to 6; detail
  `research/qs2027/Q1/DONE_Q1.md` sections 8 and 9. *Enforced by:* job Q3 (`research/qs2027/BRIEF.md`). [global]
- **R681 [video: qs1 Section B, k3patch_tree_map, qs1_section_d_themes] Three recorded exceptions on passed videos
  (David, 2026-12-05, "all ok").** (1) The Section B videos (Redshift, S3, Athena) and their job-Q patches keep the JSON
  sound they were published with on 10-27 ("jason"), not the series' "jay-SAWN" (R663, R672); waiver text "Section B
  keeps the 10-27 JSON it was published with". (2) Video 13's patched take, step p3.14b, keeps `late_start_s: -1.3` (the
  schema's minimum stays 0 for every other step list). (3) Themes (Altered 06a), step p1.04, keeps `pause_before_s: 1.7`
  (the cap stays 1.5), re-cut to 1.5 if Themes is ever touched again. *David, 2026-12-05* (chat). Calls:
  `research/qs2027/CALLS_20261205_Q2.md` items 1 to 3; detail `research/qs2027/Q2/DONE_Q2.md` section 5. *Enforced by:*
  job Q3. [video]
- **R682 [video: qs1_section_d_themes] Themes' 16 px arrow stays (David, 2026-12-05, "arrow ok").** Themes (Altered 06a,
  passed), step p2.07, keeps its first mark's 16 px arrow into the gap under "Data series"; the schema's 20 px minimum
  stays for every other mark and step; re-cut to 20 px if Themes is ever touched again. A recorded exception like
  R681's: one entry in `schemas/steps_exceptions.json`, whose `field` may now name a path inside the step
  (`marks/0/arrow_len_px`), matched exactly. *David, 2026-12-05* (chat; `research/qs2027/CALLS_20261205_Q2.md` item 7).
  *Enforced by:* `pipeline.driver.runner.excepted`;
  `tests/test_q3_r680_r681.py::test_r682_themes_arrow_is_excepted_on_its_one_mark_only`. [video]
- **R683 [global] W41's no-gap listing skips two kinds of name voiced in pieces by design (David, 2026-12-05: "We can
  loosen that").** R680 lists a one-word name voiced as two words even with no gap inside it. That listing now skips
  a name with an underscore, said as its words ("airport_code" "airport code", "PRE_AGG" "pre agg"), and a lowercase
  abbreviation spelled letter by letter ("https", "txt"). Camel-case and compound names ("sumOver", "PopTotal",
  "ifelse") keep R680's listing, and a gap over 0.15 s inside any name is still listed. It only ever listed, never
  stopped. *David, 2026-12-05* (chat, on `research/qs2027/Q3/W41_COUNT.md`'s 202 listings). *Enforced by:*
  `pipeline.narration.name_split.said_as_meant`;
  `tests/test_q1_name_split_w41.py::test_r683_underscore_names_and_spelled_lowercase_abbreviations_list_only_for_a_gap`.
- **R98 The CSC13 test cut is short:** the avatar intro, steps p2.10a to p2.10f of full_take02 (the dashboard prompt,
  with its overlay and the four highlights drawn on it, plus David's line p2.10a2 over the typing, R25) in the clone
  (R94), the avatar outro, and the logo outro (R96). It's built in a new folder, `runs/csc13_test_20261012/`, with its
  own Premiere project; full_take02 and David's project stay as they are. A retake is allowed. Its work blocks go in `docs/TIMING.md`, and the total David quotes
  covers this test only. *David, 2026-10-12.* *Enforced by:* `steps_csc13.json` (`excerpt`, `voice_file`),
  `avatar_csc13.json`.
- **R188 One rulebook, in one place, for every video.** The standing rules for what the viewer meets (sound,
  captions, pointing things out, timing, picture, camera, graphics) live in one file in `D:\Videos\Global Assets\`,
  replacing `motion-styles/CHECKLIST.md` (a pointer is left there). Every builder brief, visual review and
  pre-export check reads it; each rule there gives its numbers, the R numbers behind it and how it is checked
  (automatic, Claude's visual review, or David). RULES.md stays the record of decisions. *David, 2026-10-15* ("I'd
  rather have it in one place. I doubt the AI cares that will be reading the rules"). Replaces R170's checklist file.
  *Enforced by:* `D:\Videos\Global Assets\VIDEO_RULES.md`, read by `tools/overlay_build.py` and `tools/ideas_run.py`; `BUILDER_BRIEF.md` (built (the notes pass's audit, 2026-10-29)).
- **R189 GPT-6 Astra and Gemini 4 Argon review the rulebook for rules tied to one video or tool.** One call each,
  blind to each other, asking which rules are tied to this video, app, recorder or layout and how to state them so
  they hold for whole courses. Their answers and Claude's merge go to David, not into the file. *David, 2026-10-15*
  ("I want to call Astra and Argon to review the rules to ensure that locally centric rules we've been creating can be
  applied to future videos"). **Superseded by R449** (2026-11-05): no rulebook is sent to other models.
- **R190 Each round, a fresh Claude subagent reviews the stills before David sees them.** Stills at every line,
  mark, caption and overlay, judged against the rulebook (R188), with no outside call; Claude checks each finding
  against the frames. Outside models are for the rules review (R189) and occasional non-Claude checks. *David,
  2026-10-15* ("Can't you call a subagent so that we don't phone out?").
- **R191 The video review experiment: two outside reviewers, blind.** "Gemini" (Gemini 3.1 Pro through Google's API)
  watches a finished round's video with sound; "Argon" (Gemini 4 Argon through OpenRouter) reads 5 frames a second of
  it, no sound. Neither knows of the other or of David's notes; both get the same rubric and return findings by
  timecode, scored against David's notes (a hit is the same issue within about 2 s) and every other finding checked
  against the frames, with each one's cost and time. No Grok. *David, 2026-10-15* ("Let's run both Gemini and Argon
  ... make sure they don't know about each other and then compare the results ... No need to call Grock").
  *Enforced by:* `tools/video_review.py`; `docs/ROUND8_NOTES.md` section 5. **Amended by R193:** Argon reads 2.5
  frames a second. **Amended by R262:** Argon is called on Google's own API.
- **R193 Argon reads 2.5 frames a second, not 5.** A pilot chunk measured about 1,120 tokens a frame ($0.135 for 60
  frames, against an estimate made at 258), so 5 fps would have cost about $10.70 for round 7; 2.5 fps is about $5.35.
  Amends R191. *David, 2026-10-15* (offered 5 fps, 2.5 fps or holding Argon: "2.5 fps"). *Enforced by:*
  `tools/video_review.py frames --fps=2.5`.
- **R200 Every round works the way round 8 did; the outside frame review runs once per video, with a reminder.**
  Every round: David's notes become R numbers before any work, and the rulebook (R188) is what every check and review
  reads; the measured checks run before every export, and a new check must first find the note it came from; a fresh
  Claude subagent reviews the stills before David sees a round, each finding checked in Premiere's own frames (R190);
  Fable reviews the code (R108). Each video's overlays come from the overlay build of 2026-10-15 (ideas from several
  models, R139; the swarm, R149; David's picks in a Premiere review project, R163). Once per video, on its first full
  round (the edit with its overlays), Gemini 4 Argon reads its frames blind (R191, R193: about $5.40 for a 16-minute
  video) and each finding is checked against the frames; it costs money, so Claude reminds David and asks before
  running it. *David, 2026-10-16* (round 8 "seems to be a winning formula"; on Claude's recommendation: "let's go with
  your recommendation but you will need to remind me about the external checking"). Round 8 ran on Claude Opus 5.5,
  as round 7 did (the session logs), so the difference was the way of working. *Enforced by:* VIDEO_RULES.md section
  9; `SESSION_HANDOFF.md`'s next steps. **Amended by R311** (2026-10-29): the outside frame review runs only when
  David asks; no reminder per video. **Overlays:** Section B's came from library layouts with Claude's picks, R245's
  one-shot way (noted in the notes pass).
- **R201 The rulebook in two layers, with the ten wording fixes (R189's review accepted).** VIDEO_RULES.md states
  what the viewer must get, free of tool, app and people names, with the viewer-based numbers (7:1, 56 px, 2 s); the
  house defaults (style numbers and tool bindings: 0.35 s, 1.35x, Page Peel, Epic Pen's look, the fonts, who reviews)
  are listed apart, each naming the rule it serves and the setting that holds it, so a course made with other tools
  keeps the rules and swaps the defaults. The ten contradictions in `research/rules_review/round8/MERGE.md` are fixed
  as worded there. No decision changes. *David, 2026-10-16* ("I agree", to the split, the ten fixes and everything
  else MERGE.md lists). *Enforced by:* `D:\Videos\Global Assets\VIDEO_RULES.md`.

## Quick Sight Journey 1, Section A (the second exercise)

The source is Section A ("A-First Build") of `QuickSight Journey 1 - draft.docx` in the course's Course Design folder,
read-only like the workshop folder (R1). Its code copies go in `pipeline/vendor/quicksight/`.

- **R109 Section A records as the Quick Sight admin, on the Standard edition.** No Author is created (none exists
  since 2026-10-14). The admin's user name is the AWS account ID, so it shows wherever an owner is listed (the
  dataset picker's Owner column); the privacy report flags it and David decides (R56). The exercise and its copied
  Quick Sight code are course material and never go public. *David, 2026-10-14* ("There shouldn't be any difference
  between the admin interface and the author interface for what we are doing here"; "We're running Standard").
  *Enforced by:* `tools/blueprint.py` `NEVER` (`exercises/qs1_section_a/`, `pipeline/vendor/quicksight/`). **Since
  2026-10-29** (the notes pass, decision 0) `NEVER` and the sanity check keep out every `exercises/qs1_*` folder, now
  and later (`tests/test_blueprint_r109.py`); before, Section B's three were missing from it.
- **R110 Login is left out of the first pass.** David signs in by hand, off camera, once in the Quick Sight profile
  (R113), and the video starts signed in. The manual's Login page prints the class password: it never appears on
  screen. *David, 2026-10-14.* *Enforced by:* `steps_full.json` starts at My stuff; `pipeline.capture.browser` keeps the sign-in in the
  profile.
- **R111 Essential Concepts waits for the second pass, if it is made at all** (no screen work; cards would suit it).
  *David, 2026-10-14* ("We may skip").
- **R112 The upload's Windows Open dialog is shown whole,** never intercepted, so the edit can keep it, cut it or blur
  parts of it later. It is driven by the keyboard and UI Automation, never the real pointer (R15); the drawn cursor
  shows the clicks. The folder it shows is a copy of the course Data folder outside OneDrive. *David, 2026-10-14*
  ("show the whole dialog box. That way, we can choose to cut later or maybe just blur stuff out"). *Enforced by:* `pipeline.driver.osdialog` (UI Automation through comtypes),
  the runner's `action.os` clicks (`os_click`), `pipeline.capture.browser` (stages the Data folder, seeds
  `selectfile.last_directory`).
- **R113 Quick Sight takes use their own Edge profile and port (9335),** outside OneDrive, toolbar items hidden (as
  R16). (R330 replaced "never signed in to Microsoft": it may be, with sync off.) The workshop's Edge (9333) and the
  course's Chrome (9334) are left as they are. *David, 2026-10-14* ("Edge, I think, should be fine"). *Enforced by:*
  `pipeline.capture.browser` (`start quicksight`, `status`), the step list's `browser`, `config.BROWSERS`.
- **R114 Section A has captions,** as editable titles (R102). *David, 2026-10-14.* *Enforced by:* `captions.titles` in
  Section A's `edit_settings.json`; `export.full_without_graphics` gives the first pass its full sequence, where the
  titles go.
- **R115 The full Section A take is recorded now,** Connect to Data and Create Analysis (no Login, R110; no Essential
  Concepts, R111), without a separate test slice; the rework demo (a changed line, cursor move and mark, then a new
  export round from the same take) runs on it. The draft is recorded as it stands, though the student walk's 35
  Section A findings are still unruled. *David, 2026-10-14* ("Go ahead and do the full take for the section A - minus
  the login," after Claude's note on the unruled findings).
- **R116 Privacy masks reach the Premiere export.** Each blur David chooses (R56) is its own clip inside the nest,
  above the recording: a blurred crop of the same frames, so it follows the zoom, and he can trim, move or switch it
  off. It is never baked into the recording. *David, 2026-10-14* (approved Claude's proposal; until then masks
  existed only in the Remotion render). *Enforced by:* `pipeline.edit.premiere` (`privacy_blurs`, `blur_media`: one
  ProRes 4444 clip per recording piece a blur spans, in `<export>/privacy/`, on the nest's blur tracks below the
  cursor; a marker at each blur's full-sequence timecode, R106); `pipeline.edit.ppro.project` bin "Privacy blurs".
  Tested on scratch copies of the CSC13 run (`runs/_scratch_csc13_masks/`); not yet imported into Premiere.
- **R117 Order of work after 2026-10-14: the videos, then the talks, then the blueprint** (R95; its QR code still
  has to open a live repo by 2026-10-20). The CSC13 cut needs no more work from the pipeline. *David, 2026-10-14*
  ("There's nothing I want to do with this"; "I don't wish to work on the blueprint until later"). **Amended by
  R130** (the overlay plan runs alongside the videos) **and R210** (the blueprint on hold; its date open).

- **R118 The video may show steps the manual doesn't have; the manual stays as it is.** Where the screen needs
  more than the manual says, the video does it and the narration says why: Fit to width before the charts are
  moved ("you can also just use the scrollbar"), the scroll to the new flight_date row, Done on the tip that pops up
  after publishing, and, after the manual's last step, a click on the East bar to show the filter action working.
  None of these goes into the manual. *David, 2026-10-14* (on the narration draft's questions: "Don't add step to
  manual, you should mention that in the video. The student may choose to just use the scrollbar"; the East bar:
  "Yes. Don't add to manual"; the added steps: "yes but don't add to manual").
- **R119 Claude may delete the Quick Sight datasets, analyses and dashboards its own runs create,** and nothing
  else: rehearsals and failed takes leave them behind, and they would show in the next take's lists. Only assets
  that appeared during Claude's own run (snapshot before, compare after) are deleted; analyses keep Quick Sight's
  recovery window. Data sources and users are not covered: leftovers are listed for David. *David, 2026-10-14* ("You
  can delete the quick sight data set and analysis and dashboard"). *Enforced by:* `tools/qs_cleanup.py`. The five
  file data sources left by uploads stay as they are (*David, 2026-10-14:* "Don't worry about them").
- **R120 Round 2's line and cue changes are reverted; its SPICE arrow stays.** p2.17 keeps round 1's line ("Both
  charts now fit on the screen, one above the other, so there's no need to resize them."): the added "If yours don't,
  drag a chart's bottom-right corner to resize it." was unnecessary wording. p2.43's cue word is "On" again ("I'll"
  made the click land 1.5 s after "East"; David had no opinion on the word itself). *David, 2026-10-14, on round 2.*
  *Enforced by:* `steps_full.json`; R121 for the arrow.
- **R127 The account name is blurred for the whole video:** `<QUICKSIGHT_ACCOUNT_NAME>` in the Quick Sight header (every
  frame) and in the address bar (wherever the browser bar shows), as standing masks in the Premiere export (R116).
  *David, 2026-10-14* ("Agreed. Blur it."). *Enforced by:* `privacy.patterns` in Section A's `edit_settings.json`
  (the name as a regex that survives OCR's spacing, with the standing decision `blur` and a 4 s merge gap, so two
  missed OCR samples leave no hole); `pipeline.privacy.report` (the exercise's patterns beside the built-in ones; the
  match's own characters get the box, so in the address bar only the name is blurred, not the URL; a finding takes
  its pattern's decision unless `privacy_decisions.json` says otherwise); `plan.py` masks every blur finding; R116's
  clips in the export. The header shows the name at the same place on every page but the analysis editor, so the
  report's findings, not a fixed box, say where and when. Built 2026-10-14 (round 4).
- **R130 The overlay plan runs alongside the videos.** David's motion-style brief (2026-10-14) becomes, first, an
  overlay plan for these videos, worked out from his own Quick Series overlays rather than third-party styles:
  `D:\Videos\QuickSeries\AmazonQuick.prproj`, sequence 03-QuickArch03 (an overlay at 00:00:01:00, a text scroll at
  00:00:09:13, motion graphics at 00:01:14:18, 00:02:23:14, 00:02:42:06, 00:03:00:14, 00:03:45:02, 00:04:55:17,
  00:06:14:07, 00:06:43:19, 00:07:21:14, 00:07:31:10) and the many overlays in 04-Knowledge_Bases04. David finds it
  hard to describe what he wants, so the plan is discussed in detail from those examples. It runs alongside the
  videos, ahead of the talks; the blueprint must still be live by Tue 2026-10-20 (R95). Amends R117. *David,
  2026-10-14* (asked when: "Alongside the videos"; on the brief's style catalogue: "I'm not really sure what this is
  going to get us ... Perhaps we need to have one of our future steps as discussing an overlay plan in more detail").
  **R210 (2026-10-16):** the blueprint is on hold; whether R95's 2026-10-20 date still stands is open.
- **R131 Motion-style answers (David's brief, step 1's questions).** Get away from Motion Array altogether (he uses
  its templates, music, sound effects and footage today). Nobody else works for GiddyUp, so Remotion's licence is
  free (up to 3 people, contractors counted from Remotion 5.0). Fonts: free OFL fonts (Inter, Archivo, Geist) may be
  installed, and fonts already on the PC may be used too; check each one's licence for video. The default energy
  is iart-ai's "Neutral data-story". David's brand colours seed the look's colour tokens. A new composition set,
  not BulletPanel and TitlePanel extended, informed by his Premiere and After Effects overlays (R130). Spotlight
  dimming is R122. *David, 2026-10-14.* The resource assessment is
  `<DOCUMENTS_DIR>\Learning-David-Pc\motion_styles_step1_assessment.md`.
  **Amended by R232 (2026-10-16):** the call to action uses the original subscribe animation from David's Quick Series,
  in place of R209's Remotion rebuild. R232 doesn't name Motion Array, but the animation is the Motion Array element
  R209 set out to replace (`D:\Videos\MotionArray\`).
- **R134 Where the overlay work lives.** The new composition set (R131) goes inside `AIDrivenVideo/remotion/`: one
  Remotion project, the pipeline renders the overlays from the plan, and it ships in the blueprint (R95). The brand
  tokens and the style document go to `D:\Videos\Global Assets\motion-styles\`, where other projects can use them.
  *David, 2026-10-14* ("Your recommendation is fine"). *Enforced by:* `remotion/src/overlays/`, placed by `plan.py`'s `plan_overlays` (built (the notes pass's audit, 2026-10-29)).
- **R135 Fonts are installed only with David's OK.** Until then the overlays use fonts already on the PC; when a
  free OFL font (Inter, Archivo, Geist) would be needed, Claude says so and waits. Refines R131. *David, 2026-10-14*
  ("let me know when/if they need installation").
- **R136 Section A's avatar is the intro and outro only;** no picture-in-picture avatar during the screen work
  (R57 holds for this video). *David, 2026-10-14* ("I'll only use Avatar for intro and outro for this video").
  **Superseded by R231 (2026-10-16):** the avatar goes on through Section A's main body as picture-in-picture.
- **R203 Section A's avatar intro and outro are approved as drafted, with the call to action.** The intro carries
  R30's promise, why, roadmap and "So, let's get started."; the outro the recap and the standard call to action. What
  decides the call to action (R30, R68) is whether David wants it in the video, not whether it is "published".
  *David, 2026-10-16* (on `exercises/qs1_section_a/script_avatar_qs1a.md`: "Yes to both. I think by Section A is
  published you mean that I want to have the call to action. I do."). *Enforced by:* `avatar_qs1a.json` (status
  approved); `pipeline.narration.build` and `pipeline.edit.avatar`; `pipeline.edit.ppro.final` built the final
  sequence 2026-10-16 (`runs/qs1a_20261014_full_take01/final_r2/`: the intro, the approved sequence nested, the outro,
  the logo outro, R96), its joins' loudness checked in Premiere's own mix.
- **R204 The logo outro's music plays at about the voice's loudness.** In Section A's final the music sat about 13 dB
  under the avatar's voice (-24.1 against -11.3 LUFS in Premiere's mix); in David's published Knowledge Bases episode
  the logo music measures -27.0 LUFS against his voice's -27.3 over the minute before it. So the music matches the
  voice before it, measured in Premiere's mix, peaks held under -1 dBTP. Applies to every video's logo outro (R96).
  *David, 2026-10-16* ("The music seems a bit low in volume compared to the avatar speech"). *Enforced by:*
  `pipeline.edit.ppro.final` `logo_at()` (the logo file raised through the voice's limiter to the narration's level
  in Premiere's mix; its two channels panned to their sides, `premiere.audio_pan`, since a first-channel clip played
  the left channel alone) and `mix_check` (the logo against the outro's voice, and its stereo); built in `final_r3`
  (2026-10-16: -11.5 against -11.3 LUFS, -1.6 dBTP). The review projects' full sequence (`pipeline.edit.premiere`)
  plays the logo in stereo but at the Outro sequence's own level, a placeholder: the final sets R204's.
  **Confirmed by David on `final_r3`, 2026-10-16** ("Music volume is good."): the limiter's 5.3 dB off the music's
  peaks stands.
- **R137 A quiet click sound on each mouse click.** One short sample at each click the edit draws a ring for, "not
  too loud": Claude's proposal is about -24 dBFS peak, nothing on drawn marks or releases, and David sets the level
  in Premiere if he wants it changed. *David, 2026-10-15* ("what do you think of a click sound when clicking with
  the mouse? Not too loud"). Built since: `pipeline/edit/click_sound.py` and the Clicks track (`pipeline.edit.premiere`) (the notes pass's audit, 2026-10-29).
- **R138 Attention grabbers, not humour: two or three a minute, each tied to the content.** The word for R129's
  asides is "attention grabber": anything that brings something onto the screen, or says something, that holds the
  eye a little; humour is one kind, not the only one. Not every one is big (ep03's magnifying glass counts). Each
  ties into what is being said (no dancing aliens for no reason), and none leans on a cultural reference (no Spice
  Girls: a viewer in India should get it as well as one in Texas; US cities are fine). The spoken text stays as it
  is unless a line is rewritten on purpose. *David, 2026-10-15.* Sharpens R129; the plan is
  `docs/OVERLAY_PLAN_qs1a.md`.
- **R139 Overlay ideas come from four models through OpenRouter, and Claude shortlists before David looks.** Each
  model gets the script, the inventory of David's own overlays and the rules, and is asked for three or four ideas a
  minute, more than will be used; Claude picks a first "best candidates" list; David reviews that list. The artwork:
  built locally in Remotion (or HyperFrames where it fits) when the layout must be exact (a table laid out just so),
  or generated through OpenRouter's image and video models when there's leeway (spice bottles); a few pennies a call
  is fine, and the cheapest and quickest good result wins. *David, 2026-10-15.* Built since: `tools/ideas_run.py` (ask, judge) (the notes pass's audit, 2026-10-29).
- **R140 A panel contrasts with what it sits on:** dark on a light screen, light on a dark one. *David,
  2026-10-15.* Built since: `plan.py`'s `overlay_variants` (the notes pass's audit, 2026-10-29).
- **R141 Full-screen chapter markers at a video's section transitions** (before the dashboard is published, say),
  rather than lower-third cards. *David, 2026-10-15.* Built since: `ChapterCard.tsx`; `checks.check_cards` (R272) (the notes pass's audit, 2026-10-29).
- **R142 Marks first; highlighters for large regions.** Clarity decides what is used: arrows and rectangles for most
  things, and a highlighter (the spotlight dim, R122) only where a large section of the screen is meant, such as the
  whole Data pane, or both sides of a dialog (round 4 at 00:08:18:21, the Create analysis box, had an arrow and a
  rectangle where two highlighters would read better). *David, 2026-10-15.* Built since: the `highlight` mark kind (R122) (the notes pass's audit, 2026-10-29).
- **R143 Display fonts: Segoe Print for a word list, Courier New for data.** David likes the Segoe Print list of ep03
  (00:00:11:19) and the Courier New of ep04's Remotion graphics (00:01:47:13 on 04-Knowledge_Bases02); more fonts
  are welcome. Both are on the PC; R135 still holds for installs. *David, 2026-10-15.*
- **R144 The overlay ideas go out first, so David reviews the shortlist while Claude works on the edit.** In a
  session that has both, the ideas run and Claude's shortlist come before the edit round, and the shortlist goes to
  David as soon as it exists. *David, 2026-10-15* ("Can you send the work to openrouter first so that we can get
  the list of ideas that you shortlist so that I can review them while you're working on other things such as
  reworking the prproj?"). *Enforced by:* the session order; `tools/ideas_run.py`.
- **R145 Overlay ideas runs compare the mid tier with the frontier tier, on cost and quality.** The same bundle
  goes to the frontier models as well as the mid-tier ones, and the result reports each model's cost and what it
  contributed, so the choice of models for later videos rests on measurements: David plans to do a lot of this.
  Quality is judged twice: Claude's shortlist (which versions it used) and blind scores from non-Claude judges
  (`ideas_run.py judge`), since the shortlister and three contestants are Claude models. *David, 2026-10-15* ("I'd
  like to compare the cost and quality of the mid tier and frontier models regarding our 'interesting overlays'.
  It will drive future video work since I'm planning on doing lots of this."). *Enforced by:* `tools/ideas_run.py`
  (`ask`, `judge`, `costs.json`); the comparison in `research/overlay_ideas/qs1a/SHORTLIST.md` section D.
- **R146 No more OpenRouter calls until David asks.** The ideas run is done and David is working in the shortlist
  (`research/overlay_ideas/qs1a/SHORTLIST.md`); Claude doesn't call OpenRouter again (ideas, judges or images) until
  he asks, and leaves the shortlist file to him. *David, 2026-10-15* ("Please stop calling openrouter. I've already
  done that work in shortlist.md"). Before his message: seven idea calls ($2.77), two judges ($0.46) and five images
  ($0.24). *Enforced by:* Claude; `tools/ideas_run.py` and `tools/gen_image.py` are run only on his say-so.
- **R147 Round 5 answers.** The ".csv" in p1.04 stays under the both-files mark (no mark of its own, no reword, no
  pause); the Visuals pane keeps its highlighter beside the Data pane's (R142 applied to it); overlay panels stay at
  96% opacity; how the map covers the two-minute geospatial stretch is David's to work out later; the blueprint's ten
  answers and the talk's QR code come from him later (R95's 2026-10-20 deadline stands). *David, 2026-10-15* ("It is
  fine as is"; "Good call. Leave it"; "The opacity is fine as is. Don't worry about the 2 minute geospatial stretch
  and how we do the map. I'll work on that later"; on the blueprint: "I'll work on this later"). **Amended by R152**
  (the map is in the overlay build after all), **R179 and R194** (panels opaque, not 96%) **and R210** (the blueprint
  on hold; its date open).
- **R148 Three free OFL fonts are installed: Inter, Caveat and JetBrains Mono.** They are installed on the PC and
  bundled with the overlay compositions (their OFL licences beside them), so the public copy renders the same
  anywhere. On this PC R143's picks stay first (Segoe Print for word lists, Courier New for data) with Segoe UI for
  headings and body; the OFL fonts stand in wherever those Windows fonts are missing (Inter for Segoe UI, Caveat for
  Segoe Print, JetBrains Mono for Courier New). R135's OK, given for these three. *David, 2026-10-15* ("I would like
  the extra fonts installed," on Claude's question about the public copy). *Enforced by:* `remotion/src/overlays/fonts/`
  and `kit.tsx`'s font stacks.
- **R149 Section A's overlays are all built and judged in Premiere, by a swarm.** Every idea is generated and placed
  on the round's full sequence in a separate Premiere review project, and David judges them there: the shortlist's
  new ideas, its changes to planned spots and its runners-up (`research/overlay_ideas/qs1a/SHORTLIST.md`), and the
  overlay plan's twenty spots (`docs/OVERLAY_PLAN_qs1a.md`). Anything that sits over the screen is transparent. The
  build is swarmed: outside models (OpenRouter, the provider keys DeepThink uses, Abacus) and parallel Claude
  builders, and each builder's cost, time and keep rate is logged, since the swarm goes into the talks. Artwork is
  built in Remotion (or HyperFrames), or generated by image and video models and brought in through Remotion. One prop
  is tried in a few looks before the rest are made. Spending is capped at $25 cash across the paid APIs for this
  round; Abacus credits are reported separately. npm installs into `AIDrivenVideo/remotion/` are fine. This is David
  asking for OpenRouter calls again (R146), for the build. *David, 2026-10-15* ("generate every idea in the
  shortlist.md and overlay in Premiere. We'll judge it by what it looks like there"; "transparancy is going to be
  important in many cases"; "I want to swarm this. This will actually be good for the talks"; "$25 seems wise";
  "NPM installs are fine"; "Testing first is good"; on the twenty spots: "Didn't we say to move forward with all of
  them?"). *Enforced by:* the build plan, `docs/OVERLAY_BUILD_PLAN_qs1a.md` (built and run: `tools/overlay_build.py`, `research/overlay_build/qs1a/` (the notes pass's audit, 2026-10-29)).
- **R150 Claude makes Abacus video in the Studio, through David's signed-in browser.** Abacus has no video API
  (checked 2026-10-15: the Studio runs on private web calls, the Python SDK has no generate call, and RouteLLM lists
  no video endpoint), so Claude drives the Abacus Studio in a separate Edge window (CDP port 9337, profile
  `~\.abacus-probe\edge-profile`), which stays signed in for later use. David accepts that Abacus's
  terms may not allow automated use of its web app. Claude never touches the sign-in (R4) and never enables API
  metering or buys credits without asking. The plan is Pro: 30,000 credits a month, refreshed on the 22nd. *David,
  2026-10-15* (offered by hand or by Claude: "(b)"; "I'll leave the Abacus sign-in open so that we can use it as
  needed moving forward"). *Enforced by:* the build plan.
- **R151 The build plan is reviewed before the swarm runs, by Fable 5.1 and Gemini 4 Argon.** A Fable subagent and
  one non-Claude critic, Gemini 4 Argon (the newest Gemini; DeepThink still defaults to gemini-3.1-pro-preview), poke
  holes in the plan and offer alternatives before anything is built. Outside models for this work are each vendor's
  newest. *David, 2026-10-15* ("do you think we should make a call to a subagent - Fable - to ponder our plan and
  poke holes in it or offer alternatives?"; "We should use the later models for these. We have a later Gemini model
  that will give us better results"; "The reviewers are fine").
- **R152 The map stays up through the whole geospatial stretch, clear of what matters on screen.** Section A's
  two-minute geospatial stretch (00:04:05 to 00:06:25 on round 5's full sequence) is in the overlay build after all:
  the map (the overlay plan's spot 7, the shortlist's B2 to B4) may stay up the entire time, provided it never covers
  what the viewer needs (the click targets, the marks, the fields being set, the captions). Amends R147's "I'll work
  on that later". *David, 2026-10-15* ("The two minute mapping stretch is something that I want to address. I'm ok
  with having the map up the entire time provided it doesn't get away of important stuff"). *Enforced by:* the build
  plan (placement from the plan's click targets and marks over the stretch). **Amended by R175:** the map builds
  with the line (the coordinates fade as it arrives; the states, latitude lines, longitude lines and cities come with
  their words).
- **R153 Overlay resources go into a library for later tutorials, and existing art is reused.** The overlay work is
  meant to serve many tutorials in this style, so what's made here (compositions, icons, generated art, sounds) is
  kept where later projects can pick from it, not only inside this video's project; nothing that already exists is
  remade (the spice jars and padlocks generated on 2026-10-15 in `research/overlay_ideas/qs1a/art/` are used as
  they are). *David, 2026-10-15* ("My hope is to use our efforts here to make many tutorials using a simliar style.
  That means that resources can be reused ... I also want resources in a library that can be picked form in the
  future so that we don't reinvint the wheel"; "If we have existing artifacts such as spice jars and padlocks, we
  need to keep them and use them"). Extends R134. *Enforced by:* the build plan.
- **R154 One catalogue says where every overlay asset is and what it cost.** `D:\Videos\Global
  Assets\motion-library\CATALOG.md` lists every asset made for the overlays (compositions, icons, generated art and
  video, sounds, fonts) with where it lives, what it is, what made it, its licence, its cost and the videos that use
  it, and every paid run (ideas, reviews, builders) with its cost and where its outputs are. Nothing paid for is
  deleted: unpicked versions stay where they are and stay listed. The library itself (R153): compositions in
  `AIDrivenVideo/remotion/src/overlays/`, art, icons and sounds in `D:\Videos\Global Assets\motion-library\`, style
  rules in `D:\Videos\Global Assets\motion-styles\STYLE.md`; builders' versions stay in the review area until David
  picks. *David, 2026-10-15* ("I do ask that you record somewhere so that we can easily see where the
  bodies are buried in the future. I don't want to lose assets we spend money and time on if they look like they'll
  be useful in the future"; "The above is fine"). *Enforced by:* the catalogue; pointers in `AIDrivenVideo/CLAUDE.md`
  and the workspace's `context-index.md`.
- **R155 Captions sit above every overlay.** A chapter card or any overlay must never cover the captions; the caption
  layer is the top of the stack. *David, 2026-10-15* (the Part 1 card at 00:00:01:02 "obscures the captions. Captions
  should be on top"). Built since: the overlay round puts its tracks below the caption tracks (`tools/overlay_review.py`), and the stage puts captions on top (`pipeline/edit/stage.py`) (the notes pass's audit, 2026-10-29).
- **R156 1.35x stays the norm, but small typed text may get more zoom.** Where the viewer must read something small
  being typed (the dataset name at 00:06:28:16, the analysis name at 00:11:34:02, the dashboard name at 00:14:17:19),
  the camera may go to about 2x and pan; other places may qualify. Amends R125. *David, 2026-10-15* ("135% should be the
  max normally ... at 00:06:28:16 is one of the places we might think of breaking that guideline ... I zoomed in to
  200% and panned a bit ... it looked ok and, I think, would be helpful"). Built since: `camera.py`'s `reframe_on_level` (the notes pass's audit, 2026-10-29).
- **R157 When an action changes something on screen, the viewer sees everything it changes.** A guideline, not an
  absolute: a minor change in a corner may stay off screen, but the East bar's filter at 00:14:59:19 needs both the
  bar chart and the line chart in view, and the claim at 00:11:18:25 that both charts fit needs them shown fitting. The
  camera zooms out as needed, and a caption moves when it would cover what changes. *David, 2026-10-15* ("when an
  action impacts something on the screen, everything that is being impacted should be seen. I guess I'd call that more
  of a guideline"; "The CC is covering the portion of the line chart ... the CC will need to go somewhere else"). Built since: a step's `fit: "zoom"` (`camera.py`); the captions keep clear of what a click brings up (round
  2b) (the notes pass's audit, 2026-10-29); extends R133.
- **R158 The overlay sound pass stays.** Each overlay's sound cues the viewer that something worth noticing is happening
  (David unmuted it and liked it: clicks, explanatory notes, section cards); a ticked item that appears gets its tick
  sound too (the rename lines at 00:12:12:15 and 00:12:38:27 had none). *David, 2026-10-15* ("I like them. The
  different sound effects help cue the viewer ... It was intuitive to associate the noises used with the action"). Not
  built: the sounds are switched off in the review project and one sound per overlay is placed.
- **R159 A tip or a highlight next to an overlay is a rectangle, not the dim.** Where an overlay graphic is on screen,
  the spotlight dim (R122, R142) would darken it and lose its contrast, so the thing to look at gets an R51 rectangle
  instead (the tip at 00:14:37:12). Refines R142. *David, 2026-10-15* ("I'm concerned that the graphic will be less
  visible if we darken the rest of the screen"). Partly built: `tools/overlay_review.py` reports a dim beside an overlay (`dims_beside`); nothing swaps it for a rectangle (the notes pass's audit, 2026-10-29).
- **R160 Explain data source against dataset, with new narration.** At 00:00:24 (p1.02) the video explains what a
  data source is, what a dataset is, and how they differ, with an example of each (the guide's glossary; the plumbing
  analogy: the source is the pipe, the dataset the water drawn through it; one source feeds many datasets; uploaded
  files keep no connection), in new lines voiced with David's ElevenLabs clone and a bigger overlay than the one-line
  chip. *David, 2026-10-15* ("There should be a bit more explanation here and thus a bit more overlay ... we'll need to
  send to 11labs for a little more vocal"). Built since (settled by R162): Section A's line-only step p1.02a and its overlay (the notes pass's audit, 2026-10-29).
- **R161 Overlays are sized for a phone held sideways (landscape-first).** At 1080p: body and label text at least
  56 px (was 40), headings 60 (was 46), Courier New data text at least 52 px (its small x-height reads like 44 px
  Segoe UI), nothing under 48 px; icons at least 64 px; a labelled diagram at least 480 px wide (or 360 px tall);
  strokes at least 4 px. Captions stay 48 px (R126). Portrait viewing isn't the target: there no text under about
  55 to 95 px reads comfortably. *David, 2026-10-15* (picked "Landscape-first" from the phone research: no published
  standard covers text in video on phones; the numbers come from reading thresholds (ISO 9241-303's 16 to 22
  arcminute capitals, Legge's 0.2 degree x-height) on a 65 to 73 mm tall landscape video at 30 to 35 cm, cross-checked
  with the BBC's 67.5 px subtitles, CEA-608's 44 px and the UK and French TV-advert minimums). Answers his notes 3
  and 4. *Enforced by:* `remotion/src/overlays/tokens.json` (`type.minPx`, `type.sizePx`; graphics floors in
  `layout`), the harness's lint (`tools/overlay_review.py`). Built since: the overlay tokens' floors and the harness's lint (the notes pass's audit, 2026-10-29).
- **R162 The data source passage (R160) is the full version (about 46 s), and David reviews its words first.** No
  line goes to ElevenLabs until he has read it with the lines before and after it. *David, 2026-10-15* ("Full but I
  need to review the text before you send to 11labs. Also, be sure to include before and after text"). He approved
  the draft as written the same day ("Voice it as written"; `research/overlay_build/qs1a/DATASET_PASSAGE_draft.md`):
  p1.02 loses its last sentence and the new line is the line-only step p1.02a.
- **R163 David's picks for Section A's overlays (review round 1).** The version he keeps of each piece, the props
  answer (the spice jars coded, not video) and the pieces he dropped (the Interactive / Pixel-Perfect panel, the
  pin-icon text chip) are listed, with his reasons, in `research/overlay_build/qs1a/PICKS_DAVID_r1.md`; they are the
  talks' keep rate. *David, 2026-10-15 evening* (by track in the round 1 project). Built since: the picks are in
  `exercises/qs1_section_a/overlays_review.json` (`dropped`) and `research/overlay_build/qs1a/picks.json` (the notes pass's audit, 2026-10-29). **Amended by R169:** B01 is Builder A's version, not
  Builder E's.
- **R164 Informational overlays have no see-through background.** The screen showing through an explanatory graphic
  distracts; transparency stays possible elsewhere (a cut-out prop, a drop-in), but an overlay that informs sits on
  a solid panel. *David, 2026-10-15* ("I find the transparancy of V8 a little distracting and would prefer none. I
  guess I have a leaning to not use transparancy for informational graphics since the 'shining through' of
  underlying stuff on the screen is a bit distracting. I'm not saying we'd never use transparancy"). Whether R147's
  96% panels count as see-through is to confirm with him. Built since: `checks.see_through`, panels opaque (the notes pass's audit, 2026-10-29). **Settled by R167** (the 96% panels don't
  count), **then R179 and R194** (the panels opaque).
- **R165 An overlay earns its place, and a picture beats words.** No overlay where the screen already says it
  clearly (a highlight on the interface's own labels, 00:08:26 in round 1). Where a graphic can say it without text,
  it does: reading takes attentive processing, so text is slower to understand (00:05:01). *David, 2026-10-15.*
- **R166 What David's picks taught (overlay design).** Bigger reads better, within R161 (several picks); different
  kinds of text get different colours, such as a setting's name against its value, so the eye needn't read to tell
  them apart (00:13:32); motion carries meaning, so in a group move every item or none (one spice jar moving begs a
  reason, 00:06:52); nothing arrives while a click ring or mark is being drawn (00:05:01; R51's collision report);
  never cover what the line is about (00:09:36's total over the line chart); keep proportions (narrow charts looked
  stretched, 00:11:09); a panel that opens at its full size tells the viewer more is coming (00:03:10); a graphic
  that mirrors the screen's own layout reads at once (00:15:05); a drawn arrow helps the eye track (00:09:41); a
  graphic placed inside the dialog keeps attention on the dialog (00:02:50). Times are on round 5's sequence (the
  round 1 review project). *David, 2026-10-15.* Built since as VIDEO_RULES G3 to G18, which R188 made the checklist (the notes pass's audit, 2026-10-29).
- **R167 The house panels at 96% opacity are not see-through under R164.** R164 is about the builders' see-through
  backgrounds (and anything as transparent); the library compositions' panels stay at R147's 96%. *David,
  2026-10-15* ("I'm ok with the house panels at 96% opacity"). **Superseded by R179 and R194:** the house panels
  are opaque; 96% is retired.
- **R168 The pieces R163 didn't name.** A05 (text date to real date): Builder E's version (V4 in round 1). A11 (the
  region map): as it is. C01 (a second document retracts): dropped (A01 is kept). S06 (MM = month chip): dropped (B01
  replaced it). The padlock: the coded version (S19, V5); the video (S19v) leaves the video but stays in the library
  and the catalogue (R154). A14s: dropped (A14 kept). The library pieces stay as built; S12 and S16, the text-only term
  chips, stay too: R165 doesn't bar a text chip where no picture says it ("I don't see how we could have a picture
  that communicates what we want to communicate"). The click sound's level stays (-24 dBFS peak, R137). *David,
  2026-10-15.*
- **R169 B01 is Builder A's version: a panel opens at its full height at once.** The viewer sees the empty space and
  expects more to come; a preference for panels that will grow (R166). Replaces R163's B01 pick (Builder E); R164
  applies (an opaque panel), and it sits close to what the viewer looks at, his reason for E's version. *David,
  2026-10-15* ("I prefer the Argon version because I want the full height right away. That way the user sees the empty
  space and expects additional information to display. That is a preference").
- **R170 Claude makes the post-pick fixes; in the talks that is the human in the loop, written down as rules.** The
  fixes David asks for after his picks are Claude's, not sent back to the builders. In the talks it isn't "training":
  the models don't change; David's preferences become written rules (R164 to R169 and on) that go into every builder
  brief and Claude review through a checklist, built this round. Whether later videos go faster is measured (the next
  video's first-pass keep rate and fix requests against Section A's), not assumed. *David, 2026-10-15* ("I want you to
  make the fixes. Regarding the talk, this is part of human in the loop ... training the AI with my preferences";
  on the rulebook wording: "granted"; on the checklist: "agreed"). **Amended by R188:** the checklist is the one
  rulebook, `D:\Videos\Global Assets\VIDEO_RULES.md`.
- **R171 What the narration names on screen is pointed out.** In most cases, information on the screen that a line
  refers to gets a visual pointer (an R51 rectangle or an arrow), and one mark covers everything the line names
  together: latitude and longitude both at 00:04:50:24, the Geospatial type's "State" at 00:05:44:01, the X axis well at
  00:10:03:02 (round 6's full sequence). Extends R85 and R142. *David, 2026-10-15* ("This is another case of info on
  the screen being referenced which, in most cases, should result in the information being pointed out visually").
- **R172 A click waits until the words it depends on are read, and what is read stays clear of the frame's edge.**
  At 00:02:59:01 (round 6) the Select a data type dropdown was clicked before its text was read (00:03:02:07), so the
  viewer never saw the text: the rectangle holds on the text until it is read, then the click. Text near the bottom
  breaks R123's title-safe; zooming in and panning up is preferred, for readability too. Refines R128. *David,
  2026-10-15* ("The click should be delayed until the text has been read"; "One way to address this would be to zoom
  in which would be fine and even preferable for readability").
- **R173 A recording flaw is corrected in the edit, not retaken, where it gets in the viewer's way.** Edge's "Saved
  info" list over the Edit date format box (00:03:38:15 to 00:03:57:15, round 6) covers the Validate button the line
  talks about: it is covered with a clean picture of the same place from before it appeared, a correction layer, as
  David would build a correction sequence in Premiere. Where a flaw is in nobody's way, it stays (the same list over
  the Publish dashboard box, 00:14:56). Typed text shown pasted is a fine fallback where the typing can't be shown
  clean; typing is preferred, since it shows movement. *David, 2026-10-15* ("retake or fake it ... I'd probably create
  a 'correction' sequence in Premiere"; "It doesn't bother me there because it isn't getting in the way of anything the
  viewer needs to be looking at"; "Here you paste instead of type. That is fine! ... I prefer the typing as it shows
  some movement, but pasting is a reasonable fall back").
- **R174 A caption keeps the side of the one before it.** A caption that finishes the previous one's sentence doesn't
  jump across the screen ("them." at the far left at 00:12:05:00, round 6, after a caption at the far right) unless
  its place there would cover what matters. *David, 2026-10-15.*
- **R175 The map through the geospatial stretch builds with the line.** The coordinates (00:04:52:15, round 6) fade
  when the map arrives (00:04:56:00); the map comes alone, without the orange pin dropping on Houston; the three states
  (Texas, Illinois, New York) light up with dest_state's rectangle (00:04:58:21), the latitude lines come with
  latitude (00:05:34:00), the longitude lines with longitude (00:06:08:13), and the cities with dest_city (about
  00:06:30:10), held until the map leaves, so they're on screen long enough to read. The pin-icon zoom (B04, 00:05:40)
  stays. Amends R152's placement plan. *David, 2026-10-15* ("the bit about the lat long coordinates sticking around for
  the whole time seems odd. Better that they should fade").
- **R176 Labels and their values line up row by row.** In a two-column overlay (A14's Renamed list, A16's defaults),
  each label sits on the same line as its value. *David, 2026-10-15* (00:13:19:16 and 00:14:20:18, round 6).
- **R177 The whole mix is raised to YouTube's loudness by one shared gain.** The voice and every sound effect go up
  by the same amount, so the program sits near -14 LUFS integrated (YouTube's playback level; David's Quick Series
  episodes measured -25.5 and -26.5) and the balance he approved stays; a true-peak limiter at -1 dBTP keeps the
  loudest syllables from clipping. The gain is in the pipeline's audio, so his Premiere mixer stays at 0 dB and the
  export adds no loudness normalization of its own. *David, 2026-10-15* ("please raise ALL of the sound to typical
  YouTube volume ... the voice should be increased by x% ... The sound effects should have their volume raised by
  x%"). Keeps R137's click level relative to the voice. Measured 2026-10-16 in the mix Premiere itself renders
  (Section A's final, GOTCHAS "Loudness as Premiere plays it"): the narration plays at about -11.3 LUFS, not -14,
  because `pipeline.edit.loudness` measures the mono files and Premiere plays them in both channels at full level.
  Section A stays as approved (YouTube turns a loud video down to its level; true peaks hold at -1.4); the next video's
  loudness pass should aim 3 dB lower, checked in Premiere's mix.
- **R178 Review round 2 answers.** Kept as Claude made them: A14 fully opaque, gold rather than orange in B01's minutes
  line, C05's + and = and A09's outline, S04's options in their order, C05's illustrative numbers, A13 below R161's
  diagram size; the Publish dashboard box's autofill list stays (R173). *David, 2026-10-15* ("These are all fine").
  **Amended by R196:** for later work an overlay keeps the screen's order; S04's order stays as built in Section A
  (R195).
- **R179 Text contrast is measured: at least 7:1 for all text against what is right behind it.** WCAG's enhanced
  level, for overlays, captions (R192) and any text the pipeline draws. Nothing see-through sits behind any text,
  panel or element inside a composition (R164 reaches inside compositions). Claude's reading, 2026-10-15: the house
  panels go opaque, replacing R167's 96%, because at 96% the screen showed through SourceFlow's panel and R180's
  muted gold measured 6.24:1 over a white screen (7.05:1 opaque); the wells (the boxes behind an option's or a
  card's text) moved a shade off the panel so the heading and body keep 7:1 on them. Reversible in the tokens. *David, 2026-10-15, on overlay round 3* (00:00:37:22 and 00:01:04:25 on round 7's sequence: SourceFlow's
  "no data inside" and "no connection", grey text on the see-through grey pipe; "7:1"; "It would be helped if there
  was no transparency on the grey background but even then I think the text would need to be lighter"). *Enforced
  by:* `pipeline.edit.checks` tokens (every text colour pair in the look's tokens and the captions' settings) and
  text_contrast (OCR'd words of an overlay on its settled stills, ink against what is behind it, and the overlay's
  alpha opaque behind it), in `tools/overlay_review.py check`. Built 2026-10-15 (round 8): note 1 found.
- **R180 The palette at 7:1.** Muted gold on the dark variant `#d0b68b`, copper headings on the light variant
  `#7b4622`, teal `#335964`; orange for shapes only (marks, ticks, pins, outlines), never for text. *David,
  2026-10-15* ("Yes", to the nearest shades that pass). *Enforced by:* built (`giddyup.tokens.json`, STYLE.md's
  colour table; A18's "East" and C06's stamp lose their orange text).
- **R183 Typed text that flickers is shown pasted.** Where Edge's autofill preview or anything else makes typed text
  blink, the typing is dropped and the text appears whole: R173's fallback becomes the rule there. Typing stays the
  default where it shows clean. *David, 2026-10-15, on round 7* (00:03:38:13, the format box: "Better to simply
  paste in the text rather than to have the blinking effect"). *Enforced by:* a step's `drop`; the check
  `pipeline.edit.checks` flicker (a typing step's field returning to an earlier picture three or more times in what
  the edit shows; Edge's preview alternates two frames each). Built 2026-10-15 (round 8): note 4 found; p1.14 dropped.
- **R185 An overlay's last part stays up long enough to read.** Its last revealed part stays at least 2 s, plus about
  0.3 s a word past five words, before the overlay's exit. If that runs into the next overlay, the next one waits up
  to 1 s past its word; anything longer flags both. *David, 2026-10-15, on overlay round 3* (00:10:15:11 to
  00:10:17:12, C05's total up under a second; "let's say 2 s"; on the reading allowance: "sounds good"; on the
  collision default: "Yes"). *Enforced by:* `pipeline.edit.checks` hold_for_reading (in `tools/overlay_review.py
  cards`) and display_time (in `check` and the collisions report). Built 2026-10-15 (round 8): note 6 found; C05 and
  ten more held; S09, C04 and A18 flagged (the next piece, or the video's end, is too close).
- **R187 Mixed fonts on one line share their capital height and baseline.** Where two fonts sit on one row (a label
  in Segoe UI, a value in Courier New), each is sized so their capitals are the same height, on one baseline. At
  56 px Segoe UI that means Courier New at about 64 to 66 px; the panel widens, or the value wraps under its label.
  *David, 2026-10-15, on overlay round 3* (00:13:24:07, A14 and A16: "Can you see how the text to the right is lower
  than the text on the left?"; round 3's 4 px lift centred the rows, but Courier New's 29 px capitals against Segoe
  UI's 38 still started lower). *Enforced by:* built (the alignment check, `checks.alignment`: per row, capital tops and baselines
  within 2 px; columns' left edges within 2 px). Built 2026-10-15 (round 8): `pipeline.edit.checks` alignment
  (baselines from words with no descending letters, capital tops from words starting with a capital, columns by ink
  with an allowance for letter shapes), in `tools/overlay_review.py check`; it found note 8 on round 3's A14 and A16.
  It doesn't cover labels placed on a map or picture (A11's region labels), R195.
- **R194 Panels are opaque: R179's reading confirmed.** The house panels, wells and chapter cards stay fully opaque;
  R167's 96% is retired. *David, 2026-10-16, on overlay round 4* ("Yes, let's make panels opaque"; the panel at
  00:00:34:09 on round 8's sequence). *Enforced by:* `giddyup.tokens.json` 1.2.0; the contrast check's see-through
  test.
- **R195 Round 8 and overlay round 4 answers: Section A's edit is final.** Round 8 with overlay round 4
  (`runs/qs1a_20261014_full_take01/overlays_review_r4/`) is the cut, with no more edits; the avatar intro and outro
  (R136) are added to it. Kept as built: the three overlays R185 flags (the SPICE card at 00:07:26, Cancel to Close at
  00:07:57, the last one at 00:15:44, each 0.3 to 0.4 s short); the defaults overlay's values under their settings
  (00:14:20); the Properties pane at 1.35x (00:13:38 to 00:14:32); the last 39 s at full frame (00:15:07); the new
  visual's crop (00:10:56, R197) and the data-prep options' order (00:02:14:21, R196), neither worth a re-render; the
  map's region labels as they are (00:11:13:27), so R187 doesn't reach labels placed on a map. Times on round 8's
  sequence. *David, 2026-10-16* ("The results this time are quite good. There were subtle changes made here and there
  that were very much for the better. I'm quite happy with the video as is and would be good with no more edits";
  "Yes"; "It's fine"; "It looks fine. No alignment adjustments are required"). **Amended by R231:** the avatar's
  picture-in-picture goes over the main body too, with R136 superseded; the approved cut itself is nested untouched.
- **R196 An overlay that shows what the screen shows keeps the screen's order and layout.** Options are listed in
  the order the screen lists them; a value sits where the screen puts it (under its setting when the screen does). In
  every video, where it applies: it reads at once (R166), and a mark and its overlay twin land on the same side.
  *David, 2026-10-16, on overlay round 4* (00:02:14:21: the data-prep options overlay listed its options opposite to
  the dialog, so two rectangles sat on Edit/Preview data on opposite sides: "our 'for all videos' set of rules should
  have a rule saying that overlays should reflect screen order layout where applicable"; on the defaults overlay's
  values under their settings, 00:14:20: "it now more exactly reflects the layout of the screen, but also because it
  uses the space better and has larger text"). Replaces R178's kept order of S04 for later work; Section A's stays as
  built (R195). *Enforced by:* the builders' briefs (VIDEO_RULES G21); Claude's visual review.

## Superseded text (the newer rule won)

| Old text | Where | Replaced by |
|---|---|---|
| S6 and later wait until after 2026-10-08; send nothing to Claude, change no repo | R2; PLAN; CLAUDE.md | R64 (start now) |
| Zoom cap 1.5x with 1080p capture | SPEC §1.2 item 6, §7.3; CLAUDE.md "up to 1.5x"; `zoom.rule` | R42 (2x) |
| Zoom eases in over 0.6 s, finishing as the cursor arrives | SPEC §7.2 rule 7 | R45 (linear) |
| Zoom only groups that dwell 4 s; one zoom per group | SPEC §7.2 rules 1–3 | R40–R44 (beat-based camera, `camera.py`) |
| "About 1.2x while the work stays in the page"; zoom level 2.0 | STYLE_PROFILE §8.1; `zoom.level` | R42 (rest 1.35x, tight spots to 2x) |
| Mark hold "at least 2 s" | old CLAUDE.md | R50 (1.8 s floor) |
| "×N" speed badge | SPEC §6.5; `EditPass` | R37 (no badge) |
| S4 zoom starts about 0.35 s before the clause | STYLE_PROFILE §1 | R41 (in at once when the full-frame need ends) |
| Every cut gets a 4-frame crossfade | SPEC §6.4 rule 6 | R34 |
| Holds over 2 s are flagged; retake if a hold is over 2 s | SPEC §1.2 item 2, §8 warnings; PLAN appendix §10 | R20, R36 (`hold_warn_s` 6) |
| `pause_after_result` 0.8 s | SPEC §6.4 table | `edit_settings.json` (0.5); numbers live there |
| R55: approve a 540p proxy before the final render | R55; `pipeline.edit.review`, `final` | R73 (review in Premiere) |
| R27: about one dry aside a minute, with drop-ins | R27; NARRATION §6; PLAN Phase 1 | R65 (no humor) |
| David adds the Page Peel by hand (R83's transitions import as a dissolve) | R83; GOTCHAS | R105 (the pipeline places them in Premiere) |
| Outlined and shadowed caption text | R52 | R101, R102 (David's plain TitleTest look) |
| R65: no humor, the script is straight | R65; NARRATION.md §2 | R129 (a little humor, with overlays) |
| The camera's first line starts after the intro's dissolve; the avatar is gone before anyone else speaks | R100 | R205 (the avatar speaks the main body's first sentence) |
| The logo's music at the outro clip's level, keeping the Outro sequence's balance | `pipeline.edit.ppro.final` | R204 (at the voice's loudness) |
| A dialog that can't fit at 1.35x: zoom out, to full frame if needed | R123 | R125 (1.35x the norm; a dialog at its own size, or a pan) |
| A click target's mark held to the end of its sentence, then the click | R49, R50 | R128 (drawn while talking; the click on the name) |
| Caption 40 px (TitleTest look) | R101, R102 | R126 (48 px, plain) |
| Caption box #5E5E5E (#5F5F5F in R52): 6.48:1 with white text | R52, R101, R102 | R192 (#575757, 7.23:1) |
| `motion-styles/CHECKLIST.md` as the builders' and reviewers' checklist | R170 | R188 (`Global Assets/VIDEO_RULES.md`) |
| House panels at 96% opacity | R147, R167 | R179, R194 (opaque; confirmed by David 2026-10-16) |
| S04's options in the order David kept, opposite to the dialog's | R178 | R196 (the screen's order; Section A's stays, R195) |
| No zoom out from 1.35x without the whole screen being needed | R125 | R197 (zoom out while what's talked about stays readable) |
| Motion-style work after the talks and blueprint | R117 (as Claude read it) | R130 (alongside the videos) |
| Highlights: rounded #ED7D31 outline, 3 px, 150 ms fades | SPEC §7.4 | R48, R51 (text highlights in S6 are still to be styled) |
| Click ring #ED7D31 | SPEC §7.1; `constants.ts` | R51 (#F16F05) |
| Cursor and marks at a constant size under zoom; square 6 px Epic Pen marks | R46, R51 (first versions) | R46, R51 (grow with zoom; David's live look) |
| "No fixed line limit" vs a 42 × 2 limit | STYLE_PROFILE §8.4; `edit_settings.json` | R59 (guidelines) |
| Captions exported as SRT, burning optional | SPEC §8 | R52 |
| Caption box #1E1E1E at 88%, square corners | `edit_settings.json` | R52 (#5F5F5F opaque, 7 px corners) |
| 2 s of silence between lines is fine | planner behaviour under R25 | R25 (0.4 s default; up to 2 s only with screen activity) |
| `pause_at_part_boundary` 1.5 s (1.9 s between lines at a part change) | SPEC §6.4 table; `edit_settings.json` | R82 (0.8 s, about 1.2 s between lines) |
| Upload by hand; "there is no API uploader" | SPEC §2 stage 8; PLAN appendix §11 | R5 (private uploads allowed; public by hand) |
| Editing a line regenerates it and its two neighbours | R32 | R99 (neighbours are unbilled context; only the changed line is voiced) |
| No call to action because the video isn't published | R68; VIDEO_RULES W6 | R203 (whether David wants it in the video) |
| The map "I'll work on that later" | R147 | R152 (in the overlay build), R175 (it builds with the line) |
| B01: Builder E's version | R163 | R169 (Builder A's, full height at once) |
| Argon at 5 frames a second | R191 | R193 (2.5) |
| Argon through OpenRouter | R191 | R262 (Google's own API) |
| The series card's title in Berlin Sans FB Demi | R243; VIDEO_RULES G11 | R264 (Bold, as picked) |
| Chapter cards in a pause between the parts | R267 | R272 (over a short line of their own) |
| The avatar in the intro and outro only, no picture-in-picture | R57, R136; PLAN | R231 (picture-in-picture through Section A's main body) |
| The look "David Baldwin (Eye Contact Correction)" | R97 | R219 ("David Baldwin") |
| No HeyGen subscription; Avatar III until a plan is chosen | R221 | R226, R229 (Pro plan; Avatar IV in the web app once the look is agreed) |
| The avatar leaves when the main body's first sentence ends, by an exit David picks | R205 | R215, then R231 (it zooms down into the oval and stays) |
| The intro's avatar leaves by dissolving (exit C) | R215 | R231 (the zoom-down into the oval, no dissolve, no gap) |
| The avatar may slide anywhere while it speaks | R208 | R224 (never the box), R232 (the stage's move to the left third) |
| The avatar and its background shrink together into the box straight from full frame | R220 | R232 (first the avatar moves over the still cityscape into the left third beside the card; into the oval at the hand-over, R231) |
| An openly artificial brand stage; the white neon sign; B1's teal wall | R218, R223, R225; SESSION_HANDOFF | R232 (the Quick Series cityscape) |
| Teal inside the picture-in-picture oval | R224, R225, R231 | R232 (the cityscape) |
| The oval at ep04's spot, (0.9266, 0.8236) and mirrored | R222; VIDEO_RULES X6 | R231 (further in from the edges; 54 px in round 6) |
| The subscribe card rebuilt in Remotion, the brand look | R209, R211 | R232 (the original Quick Series subscribe animation, placed as in QuickArch03) |
| Away from Motion Array altogether | R131 | R232 (for the call to action's subscribe animation) |
| The write-on cream; a soft shadow if it falls under 7:1 | R212, R228 | R232 (the url footage in its own copper, as in QuickArch03, exempt from 7:1) |
| A video that starts from an earlier video's result names that video by its title | R428; VIDEO_RULES W34; CREATE_A_VIDEO stage 0 | R443 (the video stands alone; what it starts from is "made earlier") |
| Overlay ideas from several models, built by a swarm, picked by a judge | R139, R149; VIDEO_RULES Part 2 | R445 (Claude builds and checks them itself) |
| Table's script approved by Claude (R440's draft mode) | R440 | R447 (David approves it before voicing) |
| Premiere is where David reviews and finishes; the final is his Premiere export | R73; CLAUDE.md's `pipeline.edit.final` line | R277, R288, R327, R446 (a Remotion MP4; a Premiere project only when he asks) |
| Premiere is the edit surface; every overlay its own clip in the Premiere project | R61, R263; VIDEO_RULES V4 | R327 (a Premiere project only on request); R263's intent, one removable piece per overlay, holds as V4's entry per overlay |
| Never Avatar III in what viewers see; Avatar IV throughout | R237, R298; CREATE_A_VIDEO stage 10 | R347 (Avatar IV on the intro and outro, Avatar III in the ovals) |
| Astra and Argon review the rulebook, blind | R189; VIDEO_RULES Part 2 | R449 (no rulebook sent to other models) |
| A judge model and the rulebook pick the one-shot's overlays | R245; CREATE_A_VIDEO stage 9 | R445 (Claude builds and picks them itself) |
| The whole video renders once a fix round's spans pass | R366 | R434 (a passing span preview is the round's MP4; the full final only before publishing) |

## Open questions for David

**All seven settled since (the notes pass's audit, 2026-10-29):** 1 to 3 by R235 (captions middle left through the call
to action; "Thanks for Watching!" exempt from 7:1; the whoosh, bell and click), then moot for 2 and 3 once R242 and R243
replaced the original subscribe animation; 4 in part by R235 (the oval up as the main body ends, growing into the
outro; no rule restates the 0.2 s); 5 by R239 (every video); 6 by R237 (never Avatar III in what viewers see), then
R298 (Avatar IV throughout); 7 by R239 and R210's amendment (released 2026-10-19). Kept below as the record.

Where two live rules meet and David hasn't decided (found in the consistency pass of 2026-10-16 night,
`research/reviews/rules_consistency_20261016.md`). Round 6's other decisions (the left third's size, the window's
shape, the call to action's timing, the oval's inset, how often the box moves) are picks, not conflicts: they are in
`stage_review_r6c` and `pip_review_r2e`'s READMEs.

1. **Captions through the call to action:** R213 keeps captions bottom centre while the avatar is full frame; round 6
   puts them middle left, at QuickArch03's place, because the subscribe animation and the url hold the bottom
   (`stage_review_r6c` decision 4).
2. **The subscribe animation's lettering and 7:1:** R179 and VIDEO_RULES G6 ask 7:1 for all text, exempting only the
   logo and the write-on (R232); R232 also asks for the original animation placed as in QuickArch03, where the tip of
   "Thanks for Watching!"'s "T" measures 1.7:1 at the shirt's edge (decision 7: widen the exemption, or accept it).
3. **The subscribe animation's sound:** R158 and VIDEO_RULES S9 give every overlay its sound cue; R232's original,
   placed as in QuickArch03, plays with no sound (decision 6).
4. **The outro's start:** R100 and R205 start the outro's voice 0.2 s after the dissolve into it, and R34 (VIDEO_RULES
   T3) gives the dissolve into the recap 0.8 s; with R232's mirror, round 6 has no dissolve there (the oval fades in
   and grows after the main body's last caption) and counts the 0.2 s from the main body's end instead (decision 3).
5. **Later videos:** R231 replaces R57 for Section A only, and R232 doesn't say. Do the picture-in-picture through the
   main body and the Quick Series stage hold for every video, or does R57 (the avatar in the intro and outro only)
   stand for the next ones?
6. **Avatar III in what viewers see:** R219 and R220 put the intro and outro on transparent Avatar III renders (the
   ones in round 6); David said tonight "Avatar IV is fine. Avatar III is not so fine.", with Avatar V for the intro
   and Avatar IV for the outro to confirm (SESSION_HANDOFF section 0, item 4). Not an R number yet.
7. **The blueprint's date:** R210 holds the blueprint and leaves open whether R95's 2026-10-20 still stands; R117,
   R130 and R147 still give the date.

**Still open (not a conflict):** the default browser zoom (100% now; SPEC said 125% for VS Code) waits for David's
phone check. R232 had won over R131's "away from Motion Array" for the subscribe animation; since R242 and R243
(2026-10-17) the subscribe animation is the Remotion rebuild, so the Motion Array licence question no longer arises
(noted in the notes pass, 2026-10-29).
