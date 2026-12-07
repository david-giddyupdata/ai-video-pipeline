# AIDrivenVideo: automated training-video pipeline

> **Public copy (v0.2):** `SESSION_HANDOFF.md`, `PLAN.md`, `docs/`, `remotion_lambda/`, and paid course exercises are
> not published; this file is kept as an example of the agent's command map. Start with `README.md` and `AGENTS.md`.

Turns a browser-based or Windows desktop exercise into a narrated YouTube tutorial. Example exercises shipped here:
*Build an Interactive Dashboard* (`exercises/build_an_interactive_dashboard/`, browser/codespace) and *Bar Chart*
(`exercises/tj1_01b_bar_chart/`, Tableau Desktop UI Automation).

**Starting a session (in the private working repo):** Read `SESSION_HANDOFF.md` first (not shipped in this public copy;
for readers adapting this repo, start with `README.md` and `AGENTS.md`).
**Wrapping up (private repo):** Rewrite `SESSION_HANDOFF.md` (current state only, no history). A new decision goes into
`RULES.md` as the next R number, and nowhere else; other files point to it. A lesson about how a tool or the pipeline
misbehaves goes into `GOTCHAS.md`, and nowhere else.

**Writing a rule (R273):** tag every new entry `[global]`, `[house]`, `[video: <exercise>]` or `[approval]`, and split
one that mixes kinds. When David makes a call on one video, generalise first: write the general rule it is an
instance of (VIDEO_RULES Part 1, with its check; the house value in Part 2), and put only the value in that video's
data (`make_steps.py`, `make_overlays.py`, the settings). Pure taste stays data only.

| File | Holds |
|---|---|
| `RULES.md` | Every David decision, numbered R1, R2, ... Don't relitigate them. |
| `VIDEO_RULES.md` | The one rulebook for every video (R188): each rule, its numbers, its R numbers, how it's checked. Briefs and reviews read it. (In the private workspace this lives in a shared assets folder; here it is at the repo root.) |
| `CREATE_A_VIDEO.md` | End-to-end order of work for building one video. |
| `GOTCHAS.md` | How the tools misbehave (Playwright, Codespaces, OBS, edge-tts, Remotion). |
| `SPEC.md` | Design and file formats. |
| `research/style_study/` | David's measured style (`STYLE_PROFILE.md`) and narration (`NARRATION.md`). |
| `docs/VIDEO_STATUS*.md`, `PLAN.md`, `CATALOG.md` | Private production tracking files (not shipped in this public copy). |

## Hard limits (details in RULES.md)

- **Workshop folder is read-only** (R1). Copy into `pipeline/vendor/` with a provenance header.
- **Test account <YOUR_GITHUB_ACCOUNT>:** the whole exercise may be built now, class key included (R64, lifting
  R2's date). Create repos and codespaces, never delete them (R3).
- **Secrets** only through `pipeline.config.get_section()`; never written or printed; Claude never touches secret
  forms (R4).
- **YouTube uploads are private only** (R5). **Phase 0 uses no paid APIs** (R6).

## Commands

```
python -m pipeline.preflight                       # monitor, taskbar, topmost window, Edge window, zoom
python -m pipeline.capture.screen [clear|restore]  # R89: other windows off the capture monitor and back (s1 does it)
python -m pipeline.capture.obs                     # OBS dry check: switch to AIDV, report, switch back
python -m pipeline.s1 [--dry] [--steps=steps_s4.json]   # record a take (silent, logged); --dry records nothing
                                                   # a step list with a `pause` stops before Part 5 (R70), tabs kept open
python -m pipeline.s1 --rehearse --steps=<ex>/steps_full.json [--to=<step id>] [--fast]   # every step off camera, no
                                                   # OBS: runs/_rehearse/<prefix>_<date>_NN/rehearse.json, a still a step
python -m pipeline.desktop.take <ex>/steps_full.json [--rehearse] [--to=<step id>] [--keep-open]   # R466-R468: a
                                                   # Tableau Desktop take (the step list's `desktop` block): the start
                                                   # workbook built from the Solution, its own Tableau at 125%, UI
                                                   # Automation and the real mouse (pointer hidden, input guard), the
                                                   # end check against the Solution; then s1_report as for s1. R624 (on
                                                   # by default; --no-one-tableau or AIDV_ONE_TABLEAU=0 off): the take
                                                   # reuses the Tableau the pipeline launched (File > Close, then the
                                                   # start workbook opened in it) and leaves it open, hidden (no
                                                   # taskbar button; session list shows it); --fresh launches anyway,
                                                   # --close ends it; never David's Tableau; one not as the last take
                                                   # left it (shown again, another workbook) is handed over, shown on
                                                   # the taskbar, never reused or closed, as is a --keep-open take's;
                                                   # two handed over still running stop the take; a licence dialog:
                                                   # closed, 150 s, launched again (three at most)
python -m pipeline.desktop.session show|list|close [--anyway]   # R624: the pipeline's own Tableau (session file
                                                   # runs/_desktop/tableau_session.json); list: every tableau.exe, ours
                                                   # or not, nothing touched; close: ends ours only (not one in use or
                                                   # one someone may have used, unless --anyway)
python tools/desktop_status.py show|wait-free|warn "<what>" --minutes=N|busy "<what>" [--no-wait]|free|hold|release
          [--owner=X]                              # R484, R485: who has the desktop; around every mapping, rehearsal
                                                   # or take: warn (a minute's countdown on the main monitor,
                                                   # tools/desktop_countdown.py; send David the phone ping it prints),
                                                   # then busy (waits the minute out), free after
python -m pipeline.ml.gpu show|hold|release        # new ML jobs (aligner, OCR, Whisper) on the CPU while a take
                                                   # records, the desktop's stretch is live or this hold is set: hold
                                                   # before a take, wait for the GPU under 25%, release after; free RAM
                                                   # over 4 GB before a take and 6 GB before a final (GOTCHAS 2026-11-07)
python tools/qs_cleanup.py snapshot|diff <file.json>   # R119: the account before a rehearsal or take; what it added
python tools/qs_cleanup.py delete <file.json> --names=A,B [--data-sources] [--yes]   # only what that run made (R245:
                                                   # --data-sources its data source too); orphans --name= --before= [--yes]
python -X utf8 tools/qs_state.py save <state> --analyses="A,B" [--note=]   # a Quick Sight start state by definition:
                                                   # the analyses a take or rehearsal left, to
                                                   # research/qs2027/states/<state>.json (no ARN, no account id; it
                                                   # waits until each one's last change is a minute old)
python -X utf8 tools/qs_state.py restore <state> [--dry]   # before every Quick Sight rehearsal and take: each analysis
                                                   # created, or updated in place when one has its name; its datasets
                                                   # found by name; it and they given to the Edge's admin user; read
                                                   # back and compared, logged in runs/qs_cleanup_log.jsonl; exit 1
                                                   # refused or FAILED (read the lines: a change can come first), 3 a
                                                   # read-back differs; diff <state>: the live analyses against it;
                                                   # grant|revoke --datasets= --dashboards= --analyses= --data-sources=:
                                                   # what a take opens with no restore; list
python -X utf8 tools/video_round.py stretch <ex> open "<what>" <minutes> | rehearse [--to=<step>] [--fast]
          [--steps=<list>] | take [--steps=<list>] | close "<what>"   # the desktop's stretch round a rehearsal or
                                                   # take: a step list that names a `browser` runs pipeline.s1 in that
                                                   # browser's Edge (--fast, --steps: a list outside the video's
                                                   # folder), any other the Tableau Desktop take; the take's end report
                                                   # printed after `<verb> exit N`; exit 5 the Edge isn't running,
                                                   # 6 refused and nothing ran (no step list, a bad --steps or --fast),
                                                   # 124 the time ran out (its take lock removed)
python -m pipeline.generated.explore runs/<run_id> inventory|try '<json>'|shot|reload   # Part 5, off camera
python -m pipeline.generated.merge runs/<run_id>   # runs/<id>/generated.json -> exercises/<ex>/steps_<tag>.json
python -m pipeline.s1 --resume=runs/<run_id>       # record the rest of a paused take, join the recordings, report
python -m pipeline.post.s1_report runs/<run_id>    # flashes -> calibration.json, raw.mp4, debug_boxes.mp4, stills/
python -m pipeline.post.s2_cursor runs/<run_id>    # cursor_track.json -> Remotion (remotion/) -> cursor.mp4
python -m pipeline.post.live runs/<run_id> <steps.json>   # live steps: Claude's session log + stills -> live_harvest.md (R33 drafts)
python -m pipeline.narration.build <steps.json>    # voice changed lines -> audio_cache/, exercises/<ex>/lines.json
python -m pipeline.narration.script <steps.json>   # the script for David's approval -> exercises/<ex>/script_<name>.md
python -m pipeline.edit.slides <ex> <opening|recap> <out_dir> --still=<png> [--render]   # R69 graphics -> <seq>.mp4
                                                   # out_dir runs/<id>/graphics: the export adds <run>_full.xml (splice)
python -m pipeline.edit.avatar <avatar_steps.json> runs/<run_id> [--no-render] [--rerender]   # R97: HeyGen (paid)
                                                   # -> graphics/opening.mp4, recap.mp4; cost in avatar/avatar.json
python -m pipeline.edit.avatar webapp <avatar_steps.json> runs/<run_id> opening|recap <render.webm> <upload.wav>
          --engine=avatar_v|avatar_iv [--open-head=0.58] [--notes=...]   # R244: register a HeyGen web-app render
                                                   # (no upload, no payment): its edges fixed for the web app's double
                                                   # premultiplication (alpha.PREMULTIPLIED); it becomes the stage's
python -m pipeline.edit.still_avatar register <avatar_steps.json> runs/<run_id>   # R245: the still avatar as the run's
                                                   # intro and outro "render" (the uploads built, nothing sent; a held
                                                   # transparent WebM each); make <render> --at=<s> / sheet: the still
                                                   # (D:\Videos\Global Assets\avatar\david_baldwin_still_1080p.png)
python -m pipeline.edit.s3 runs/<run_id> <steps.json> [--gap=cut|swipe|speed|all]   # plan + 540p proxy (on request, R73)
python -m pipeline.edit.linecheck runs/<run_id> [--overlays=runs/<run_id>/overlays_review_rN]   # R85: every line
                                                   # against the screen, before each export round (runs the measured
                                                   # checks too: captions and C4's moves, named, pointing, mark timing,
                                                   # flicker, breaths, recording flaws, voice (R415: a line cut short
                                                   # stops; R418: an edit on a word's end is listed), and with an
                                                   # overlay round timed on this plan its G13, G15, T6, K9; RapidOCR
                                                   # reads again where Windows OCR missed, R227)
python -m pipeline.edit.checks runs/<run_id> [--plan=<edit_plan.json>] [--only=...] [--overlays=<round>]   # the
                                                   # measured checks alone (--only: tokens, named, captions, pointing,
                                                   # marks, must_read, flicker, breaths, flaws, voice, overlays;
                                                   # R520, R521, R524: box_cover, caption_over, zoom_back, drop_hold;
                                                   # R540 and 2026-11-09: zoom_stutter, mark_then_move, subject_beat,
                                                   # mark_dup; R625: spot_contrast, icon_floor (R619, R620),
                                                   # ring_close, click_mark, list_mark, result_lead, pointer_rest,
                                                   # drag_arrow (B4 to B9), edge_cut (C10); a step's marks_ok waives
                                                   # one of B4 to B9 with its reason, pointer_park parks the pointer;
                                                   # C10 lists unless AIDV_C10_STOP=1; C11's gap read-ahead is the
                                                   # exercise's captions.gap_read_ahead, AIDV_C11_GAP=0 off everywhere)
python -m pipeline.edit.premiere runs/<run_id> [--test-overview] [--no-render] [--make-media]   # the XML + layers (R61),
                                                   # in layers_rN (older runs' premiere_rN stay); opens no Premiere (R327);
                                                   # R422: the Premiere-only renders listed in deferred_media.json, not
                                                   # made (--make-media makes them; ppro.project makes missing ones)
python -m pipeline.edit.premiere --render-deferred runs/<run_id>/layers_rN   # R422: make a layers round's deferred renders
python -m pipeline.edit.ppro.project runs/<run_id>/layers_rN [--frames=all]   # Premiere builds
                                                   # <run>_full.prproj there: binned, an editable title per cue (R102)
python -m pipeline.edit.ppro.bridge install|ping|start|eval "<jsx>"   # the AIDV panel: Premiere driven from Python
python -m pipeline.edit.ppro.markers <built.prproj> <markers.json>   # R106: "Round N check" markers on the full sequence
python -m pipeline.edit.ppro.framecheck <built.prproj> <out_dir> <tc>[,<tc>...]   # Premiere's own frames + sheet (R104-safe)
          [--exports[=h264|png|best]]              # R233, R240: the sheet from the round's H.264 export (made if missing;
                                                   # png and best use the PNG sequence too, made for them)
python -m pipeline.edit.ppro.exports export|where|clean <built.prproj> [--sequence=<name>] [--only=png]   # R240: an
                                                   # H.264 of each sequence in G:\aidv_scratch\exports (--only=png: the
                                                   # 10 fps PNG sequence instead); clean when the round's checks and
                                                   # reviews are done (in code: Exports(prproj).seq(name).frame/png/pull/scan)
python -m pipeline.edit.ppro.final runs/<run_id> <approved review folder> [--out=final_rN]   # R195, R203: avatar
                                                   # intro + the approved sequence nested + outro + logo outro
python -m pipeline.edit.ppro.final_quick runs/<run_id> <avatar steps.json> <approved review folder> --pip=<pip folder>
          --renders=<renders folder>|--still [--out=final_rN] [--clips=<folder>] [--flat|--avatar-render]
          [--no-premiere|--build-only|--mix-check|--scan|--frames|--cta-check]
                                                   # the Quick Series final (R231 to R243): the stage with the series
                                                   # card and the Remotion subscribe animation, the approved sequence
                                                   # nested, the Avatar IV renders in the oval (pip_render.oval_clips)
                                                   # or with --still the placement's still at every stay (R245), url.mov,
                                                   # the logo; --scan checks Premiere's H.264 export. Since 2026-10-27
                                                   # (David: layered, not burned in) the stage is one layer per track:
                                                   # cityscape, cards, the avatar (still + keys; only the two oval moves
                                                   # are renders), series card, subscribe; --flat builds the old single
                                                   # stage clip, --avatar-render renders the still avatar instead
python -m pipeline.edit.final_remotion runs/<run_id> <avatar steps.json> <approved review folder> --pip=<pip folder>
          (--still | --renders=avatar/body_iv) --out=final_remotion_rN [--clips=<folder>] [--check-only] [--compare=<premiere export.mp4>]
          [--image-format=png|jpeg] [--lambda]     # R277: the same final rendered by Remotion and mixed by ffmpeg,
                                                   # R559: --lambda renders the picture on Remotion Lambda (AWS,
                                                   # about 3 min, $0.16; local fallback; remotion_lambda/README.md);
                                                   # tools/video_round.py final adds it when AIDV_FINAL_LAMBDA=1
                                                   # no Premiere (final_quick.plan_final's plan); its checks on the
                                                   # MP4; --compare: frame by frame and in loudness, COMPARE.md;
                                                   # R422: frames captured as JPEG (quality 95, 8 workers) by default
python -m pipeline.edit.span_render runs/<run_id> <avatar steps.json> <approved review folder> --pip=<pip folder>
          (--still | --renders=avatar/body_iii) --against=final_remotion_rM --out=spans_rN [--spans=|--also=<from>-<to>,...]
                                                   # R366: a fix round renders only what changed (pipeline.edit.spans),
                                                   # a full-length preview from the last final's frames, the final's
                                                   # checks on it, each span's seams; R434: a passing preview is the
                                                   # round's MP4 (the full final only before publishing); each span's
                                                   # exact frames, two a second, in frame_sheets/ (INDEX.md) as soon as
                                                   # it has rendered: look there before any full final. R625: the exit
                                                   # code is the verdict's (0 SPANS PASS, 1 SPANS FAIL; a fault after
                                                   # the verdict is a warning in spans_verdict.json); a camera move the
                                                   # copy would break renders whole; a scan flag on a frame copied from
                                                   # the last final, which passed it there, is listed, not a stop
python -m pipeline.edit.span_render sheets <span folder> [--out=<dir>] [--per-s=2] [--cols=2] [--rows=2] [--tile=960]
                                                   # those frame sheets for a span folder already rendered
python -m pipeline.edit.span_render prove <before final> <after final> <out dir> [--reuse]   # the method on two finals
python -m pipeline.edit.spans diff <before final> <after final | final_props.json> [--json=<out>]   # what a round changed
AIDV_SURGICAL=1 python -m pipeline.edit.plan runs/<run_id> <steps.json>   # surgical fix round (job FG, 2026-11-16;
                                                   # off by default, awaiting David's go): the plan keeps the last
                                                   # round's (the newest layers_rN/edit_plan.json, or
                                                   # AIDV_SURGICAL_LOCK=<plan>) outside a window round each step whose
                                                   # inputs changed (found by fingerprints, never a hand list); a
                                                   # re-voiced line's change of length goes into the pause after it, a
                                                   # changed pause moves what follows; anything unsafe: the full plan
                                                   # with a warning saying why. AIDV_SURGICAL_ALSO=<step>,<step>: steps
                                                   # a fix in the planner's code changed (the plan warns when the fresh
                                                   # plan differed where the lock was kept)
python -m pipeline.edit.surgical seed <edit_plan.json> <steps.json>   # fingerprints for a lock planned with the switch
                                                   # off (edit_plan.surgical.json beside it), BEFORE the fix is made:
                                                   # refused when an input was written after the plan
                                                   # (--inputs-unchanged: seed anyway); show <edit_plan.json>: what a
                                                   # surgical plan locked, changed and moved, and where the fresh plan
                                                   # differed and the lock was kept
python -m pipeline.edit.ppro.logo runs/<run_id> [--dry]   # R96, R204: the logo outro the stage and final use (the
                                                   # newest final's, else made from the dashboard's logo_outro)
python -m pipeline.edit.cta fit <avatar steps.json>   # the series card's words against its box (stage stops >2% over)
python -m pipeline.edit.stage runs/<run_id> <avatar steps.json> <approved review folder> [--out=stage_review_rN]
          [--stills-only] [--only=<jobs>] [--no-render] [--clips=<folder>] [--no-build] [--mix-check]
          [--no-premiere] [--build-only] [--pip=<pip review folder>] [--allow-still="<why>"]   # R205-R209: the
                                                   # avatar's stage + review (--allow-still: past R294's still-intro stop);
                                                   # stage "design": "quick" is round 6's (R231, R232: the cityscape,
                                                   # the left third, the oval; --pip for its hand-over spots), "box" r5's
python -m pipeline.edit.pip runs/<run_id> <approved review folder> [--out=pip_review_rN] [--no-build|--build-only]
          [--keep-clear=exercises/<ex>/pip_keep_clear.json] [--iv-cap=0] [--max-voice-only=0]   # R222, R224, R231,
                                                   # X6: the oval's place (pip_spans.json); R493: the stays the intro's
                                                   # and outro's Avatar IV renders carry end after about 4 s (--iv-cap=0:
                                                   # renders made before); R510: a stay added where voice only runs past
                                                   # 60 s and a corner is clear (--max-voice-only=0: off)
                                                   # + a Premiere review on a still (R229); keep-clear: what a line is
                                                   # about that no measure sees (Section A's list: always pass it)
python -m pipeline.edit.pip_render plan runs/<run_id>/<pip folder> <approved> --steps=<avatar steps.json>
          [--oval-engine=avatar_iii]               # the render plan (R237; R347: IV on the intro and outro, III in the
                                                   # ovals; avatar_iv for a video before it); audio, verify: its uploads
python research/heygen_plan/photo_look/heygen_body.py submit <plan.json> <upload dir> <id> [--badge-only]
                                                   # one render through the web app (paid; --badge-only: steps up to
                                                   # the coins badge, nothing named or spent, R242)
python tools/overlay_review.py init runs/<run_id>/layers_rN exercises/<ex>/overlays_review.json --out=overlays_review_r1
          --work=research/overlay_build/<prefix>   # an exercise's overlay round; then cards, check <key>, render,
                                                   # judge-input, xml [--require-picks], build, each --review=<folder>
                                                   # (none: Section A's round 4); overlay_build.py ... --review= too
python tools/overlay_review.py precheck runs/<run_id> exercises/<ex>/overlays_review.json [--avatar=<avatar steps.json>]
          [--no-named]                             # R366: before any render, the overlays' checks, the voice cut and,
                                                   # with --avatar, the avatar stage's (stage.precheck_quick)
python -X utf8 tools/video_round.py plan-try <ex> [--variant=<file.json>] [--set <step>.<key>=<json>]... [--pop
          <step>.<key>]... [--drop <step>]... [--t0=S --t1=S] [--out=<scratch>] [--no-precheck] [--no-named]
          [--frames=<store>]                       # R625 (A1): the planner on a variant of the steps, then the round's
                                                   # whole precheck on that plan (overlay_review.precheck_findings),
                                                   # nothing written under runs/ or exercises/; every STOP printed;
                                                   # about a minute on a 9-minute video (run with the chain's switches);
                                                   # exit 1 on a stop, 2 if a run file changed, 3 UNCHECKED when a
                                                   # check didn't run or with --no-precheck (R108 review B2a);
                                                   # the precheck's lines in <out>/checks/precheck_try.log
python -X utf8 tools/plan_stills.py <edit_plan.json> <run dir> <out dir> [--steps=p2.03,p2.04] [--ex=<exercise>]
          [--per=3] [--t0=S --t1=S]                # R625: a plan (a round's or a plan-try's) as stills before any
                                                   # render: each line's start, every mark once drawn, middle, end, on
                                                   # the render's frames; marks, the caption's box, the exercise's own
                                                   # cards (never another video's); sheet_NN.png + INDEX.md;
                                                   # check <run dir>: the picture against the line check's rendered
                                                   # stills (exit 1 when the median is over 0.2 s off)
python -X utf8 -m pipeline.edit.render_tmp sweep --scope=<scope> [--dry] | list   # R625: one scope's aidv-render-*
                                                   # temp folders (video_round sweeps each step's own; "own" refused);
                                                   # a round, final or span render refuses to start with C: under
                                                   # 5 GB free (run research/tj2_04/sweep_temp.py); round
                                                   # --from=chain moves a failed chain's review folders aside itself
python tools/ideas_run.py bundle <export> <steps.json> <out> [--about=<file>] [--plan-doc=<file>|none] [--rulebook]
                                                   # Section A's model fan-out: not run since R445 (no other models)
python tools/regress_csc13.py --tag=<tag> --known=runs/_scratch_csc13_base/known_r477.json   # the CSC13 gate (G1; known_r477: R477 explained 2026-11-06)
python tools/rules_index.py [--check]              # R512: VIDEO_RULES.md's index by stage and check ->
                                                   # Global Assets/VIDEO_RULES.index.yaml (the rulebook stays the source)
python tools/rules_checklist.py script|overlays|edit exercises/<ex>/steps_full.json [--avatar=<avatar json>]
          [--out=<file.md>]                        # R512: a stage's judgment rules and every line, for a fresh reviewer
                                                   # to answer rule by rule (the script's before anything is voiced)
python tools/compare_builds.py <before> <after> [--also <b> <a>] [--allow=<file>]   # two builds' JSON and XML (G2)
python tools/avatar_alpha_test.py runs/<run_id> <avatar steps.json> [--seconds=10]   # R207: a look's transparency (paid)
python tools/video_review.py frames|argon|gemini ...   # R191: outside models review a finished video, blind (costs;
                                                   # only when David asks, R311, R445)
python research/heygen_plan/photo_look/heygen_draft.py intro|outro <upload.wav> "<title>" <s> <credits>   # R297:
                                                   # an AI Studio draft for heygen_stage.py submit (no Generate)
python tools/review_frames.py <review.mp4> <final.mp4> <out dir>   # R297: David's spoken review (VLC maximized)
                                                   # as frames: each stop's span of the final, his screen with his
                                                   # pen and pointer outlined, his words (offline; REVIEW_FRAMES.md)
python tools/rules_review.py <out_dir>             # R189: Astra and Argon review VIDEO_RULES.md, blind (costs;
                                                   # not used since R449: no rulebook sent to other models)
python -m pipeline.edit.readback runs/<run_id> [--against=<edit_plan.json>]   # David's .prproj edits vs the export
python -m pipeline.privacy.report runs/<run_id>    # advisory privacy findings by video time (R56); an exercise
                                                   # pattern named like a built-in replaces it (the 12-digit one's "blur");
                                                   # hand-added findings from privacy_manual.json (seen_frames)
python -m pipeline.privacy.settle runs/<run_id> [--write]   # every finding's span settled on the recording frame by
                                                   # frame, fades included (only widens); the report does it itself
python tools/final_blur.py plan|build|export|verify <job.json>   # a blur added to a BUILT final without rebuilding
                                                   # its cut (R116, R195): clips in a copy's source nest, the export,
                                                   # the check against the published export (Section A's final_r6)
python -m pipeline.ml.cutout <art.png> [...]       # R227: BiRefNet cutout beside it (<name>_alpha.png); new art:
                                                   # tools/gen_image.py --cutout (--key-white: the flood-fill fallback)
python -m pipeline.edit.review runs/<run_id>       # proxy + timeline.html (on request only, R73)
python -m pipeline.edit.final runs/<run_id> [--approve]   # 1080p render + gate (unused: the final is
                                                   # pipeline.edit.final_remotion's, R327)
python -m pipeline.publish.youtube <video.mp4> --title="..." [--description="..."]   # private upload (R5)
```

The Edge window must be running with CDP on port 9333 (the workshop's `automation\start_browser.ps1`).
