# AI video pipeline: a worked example (v0.2)

**This is my personal setup built specifically for screencapture tutorials, not turn-key software and not a general
filmmaking tool.** It is the pipeline an AI coding agent (Claude Code) and I built to turn a browser-based or native
Windows desktop lesson (such as Tableau Desktop or a cloud BI workspace) into a narrated, zoomed, annotated, and
checked training video. It is wired to my Windows machine, my tools, and my folders.

**Point your own AI coding agent at this repository.** Ask it to read `README.md`, `AGENTS.md`, and
`CREATE_A_VIDEO.md`, explain how the stages fit together, and help you design and build your own screencapture video
pipeline (start small: one short recording, a free stock voice, and a Remotion render, then add rules as you review
real drafts). To pair video production with social media distribution and reply alerts, see the companion repository
[ai-social-pipeline](https://github.com/david-giddyupdata/ai-social-pipeline).

In the documents this project is **AIDrivenVideo**, its folder name in my workspace; **AIDV** (environment variables,
locks, the optional Premiere panel) is the same thing.

By David Baldwin, GiddyUp Data LLC. Sibling repositories:
- [ai-workspace-blueprints](https://github.com/david-giddyupdata/ai-workspace-blueprints) (starter kit to set up an
  AI workspace in ~15 minutes with no programming)
- [ai-social-pipeline](https://github.com/david-giddyupdata/ai-social-pipeline) (queue, rule checks, guarded composer
  fills, YouTube Shorts upload, and reply alerts)
- [ai-documentation-pipeline](https://github.com/david-giddyupdata/ai-documentation-pipeline) (automated course manuals)

## How it works in 30 seconds (and the benefit)

**The benefit:** Creating polished software-walkthrough tutorials by hand means hours of rehearsing clicks, re-recording
mistakes, cutting dead air, adding zooms, and repeating the same fixes on every video. This pipeline turns that into a
repeatable, reviewable loop where the AI handles capture, assembly, and routine QA, and your feedback permanently
improves every future video.

At a high level, every video follows five stages:

1. **Start from source material.** The pipeline needs something concrete to look at (such as a course manual, lab
   guide, or written exercise steps). From that source, the agent drafts a narration script and a structured step list.
2. **Drive the app and capture with OBS.** The step list drives the browser or desktop application step by step while
   OBS records the screen. The pipeline then generates voice narration, aligns timing, plans zooms and callouts, and
   renders a draft MP4 (using Remotion and ffmpeg).
3. **Automated checks and second-LLM review.** Before a human watches anything, the pipeline runs deterministic
   heuristic checks on its own work (timing, loudness, captions, pointer/mark placement, privacy OCR) and can also call
   a second LLM for an independent review (for example, one model driving the build calling another model to critique
   the draft).
4. **Human-in-the-loop review.** Once automated checks pass, you watch and listen to the initial video while recording
   spoken feedback (I record my review on Zoom, though any recorder works). The pipeline transcribes your spoken notes
   (I run both Whisper and ElevenLabs Scribe and reconcile differences so misheard words do not introduce bad edits)
   and maps every note to a concrete fix.
5. **Turn fixes into rules and re-render.** One-off fixes are applied and re-rendered (often only the changed spans),
   and recurring notes become numbered rules and automated checks so the next video avoids the same mistake from the
   start.

## What changed in v0.2 (December 2026)

- **Adobe Premiere Pro is no longer required.** `pipeline/edit/final_remotion.py` (R277) renders the complete final
  MP4 directly in Remotion and mixes audio with ffmpeg. Optional AWS Remotion Lambda rendering (R559, ~3 minutes for
  ~$0.16) speeds up full renders; `pipeline/edit/span_render.py` (R366) and `pipeline/edit/surgical.py` re-render only
  what changed on fix rounds. The Premiere Pro bridge stays in the repo as an optional review/finishing path when you
  want to tweak a cut by hand.
- **Native Windows desktop capture (`pipeline/desktop/`).** Beyond browser exercises (Playwright over CDP), the
  pipeline now drives and records native Windows desktop apps using Windows UI Automation, workbook start/end
  verification, a hidden reusable app session (R624), and a desktop lock/countdown (`tools/desktop_status.py`,
  `tools/desktop_countdown.py`). A scrubbed Tableau Desktop example ships in `exercises/tj1_01b_bar_chart/`.
- **Full rulebooks and pre-render QA.** `RULES.md` (R1 through R677+, scrubbed in full, not summarized),
  `VIDEO_RULES.md` (180+ indexed visual and audio rules), `GOTCHAS.md` (full tool-quirk log), `CREATE_A_VIDEO.md`
  (end-to-end order of work), `tools/video_round.py` (`plan-try`), `tools/plan_stills.py`, and dozens of automated
  frame, caption, mark, camera, and narration checks.

## What it does

- **Records a screencapture take.**
  - *Browser lessons (`pipeline/s1.py`):* Drives a dedicated Edge profile over Chrome DevTools Protocol (CDP) through
    a step list, logging every click, drag, timing, and element box while OBS records a clean capture monitor.
  - *Windows desktop apps (`pipeline/desktop/`):* Drives native apps (such as Tableau Desktop) via Windows UI
    Automation and real mouse moves with a hidden pointer, start-workbook preparation, and end-state verification.
- **Narrates and checks speech.** Voices each line in a cloned voice (ElevenLabs) or a free stock voice (edge-tts),
  measures word timings locally (Qwen3-ForcedAligner / Whisper), trims pops and tails, and lints pauses, commas, and
  joins before rendering.
- **Plans the edit and checks before rendering.** Cuts dead air and loading waits, aligns narration to on-screen
  actions, plans zooms, highlights, captions, and picture-in-picture avatar stays, and verifies every frame with
  `plan-try` (`tools/video_round.py`) and `tools/plan_stills.py` before spending render time.
- **Draws overlays and renders finals in code.** Remotion (React) renders the cursor, click rings, zooms, callouts,
  chapter cards, opening art, and full final MP4 (`pipeline/edit/final_remotion.py`), with span-only fix rounds
  (`pipeline/edit/span_render.py`) and an optional Premiere Pro XML + CEP bridge (`pipeline/edit/ppro/`).
- **Checks its own work.** Automated checks on every round (captions against screen content, OCR privacy scan for
  names/account numbers, loudness, flicker, breaths, mark timing, camera stutter, pointer rest).
- **Optional avatar.** Still-frame avatar placeholder for free draft rounds (`pipeline/edit/still_avatar.py`), or
  HeyGen avatar renders (official API in `pipeline/edit/avatar.py`).

The documents matter as much as the code. `RULES.md` holds hundreds of real numbered decisions (R1, R2, ...) scrubbed
in full rather than summarized, because seeing how rules accumulate from real review feedback is the core pattern.
`VIDEO_RULES.md` distills those into an indexed rulebook that automated checks read. `GOTCHAS.md` records how each
tool misbehaves in practice.

**Where to start:** `AGENTS.md` (if you are pointing an AI at this repo), `CREATE_A_VIDEO.md` (the end-to-end loop),
`GOTCHAS.md` (reusable tool quirks), `VIDEO_RULES.md` (how rules map to code checks), and `exercises/tj1_01b_bar_chart/`
or `exercises/build_an_interactive_dashboard/` (concrete step lists).

## What's here: for use, or as an example

| Path | What it is | Use or example |
|---|---|---|
| `AGENTS.md` | Brief for your coding agent to explain this repo and help you adapt it | **For use.** Point your agent here first |
| `CREATE_A_VIDEO.md` | End-to-end order of work from an exercise brief to a checked Remotion MP4 | **For use as a pattern.** Shows how stages and gates chain together |
| `GOTCHAS.md` | Full scrubbed log of how Playwright, UI Automation, Tableau Desktop, OBS, edge-tts, ElevenLabs, HeyGen, Remotion, and Premiere behave in practice | **For use.** Read the relevant section before automating any of these tools |
| `VIDEO_RULES.md` | The indexed rulebook every automated check reads (180+ rules with numbers and check hooks) | **For use as a pattern.** Shows how review notes become enforced checks |
| `RULES.md` | Full scrubbed numbered decision log (R1 through R677+), kept unedited in length to show how a production rulebook grows over time | **For use as a pattern.** Copy the method, not my specific taste |
| `tools/blueprint.py` | The staging and privacy scanner used to prepare clean public copies from the private workspace | **For use**, with edits for your folder layout |
| `pipeline/desktop/` | Native Windows desktop screencapture via UI Automation, Tableau workbook prep, and session reuse | **An example.** Working Windows desktop-capture pattern |
| `pipeline/edit/final_remotion.py`, `span_render.py`, `surgical.py` | Premiere-free Remotion final rendering, changed-span fix renders, and locked surgical edit plans | **Close to reusable.** Replace brand tokens and stage artwork |
| `remotion/src/overlays/` | Overlay components (callouts, checklists, maps, charts, chapter cards, opening art) with vendored MIT/ISC pieces | **Close to reusable.** Replace colors and fonts (`tokens.json`) |
| `pipeline/edit/ppro/` | Optional Premiere Pro bridge (CEP panel, ExtendScript, local token-guarded Python client) | **An example.** Optional; tied to Premiere Pro 2026 |
| `pipeline/` (the rest), `remotion/` (the rest), `schemas/`, `tools/` | Capture, narration, edit planning, QA checks, privacy scanning, YouTube publishing | **An example.** Wired to my Windows monitor layout, paths, and profiles |
| `exercises/build_an_interactive_dashboard/` | Browser/codespace tutorial example (step lists, narration, edit settings) | **An example** of browser-capture inputs |
| `exercises/tj1_01b_bar_chart/` | Scrubbed Tableau Desktop tutorial example (`make_steps.py`, `steps_full.json`, `BRIEF.md`, `edit_settings.json`, `avatar_tj1b.json`) | **An example** of native Windows desktop UI Automation inputs |
| `SPEC.md`, `CLAUDE.md` | Design specs and file formats; my agent's command reference | **An example** of how I brief my own agent |
| `research/style_study/` | Measured editing style and narration habits from published videos | **An example** of turning personal taste into numbers an agent can check |

Values removed from this public copy appear as placeholders in angle brackets: `<CLIENT>`, `<YOUR_GITHUB_ACCOUNT>`,
`<YOUR_REPO>`, `<CODESPACE_NAME>`, `<CODESPACE_DISPLAY_NAME>`, `<GITHUB_REPO_ID>`, `<S3_BUCKET>`,
`<ELEVENLABS_VOICE_ID>`, `<HEYGEN_LOOK_ID>`, `<QUICKSIGHT_ACCOUNT_NAME>`, `<DOCUMENTS_DIR>`, `<SECRET_STORE>`,
`<USER>`, and `<UNLISTED_VIDEO_URL>`. Paths such as `D:\Videos\...` and `G:\aidv_scratch\...` are my machine's folders
and are left as settings to change.

The documents also cite files that stay private and are not published here: `PLAN.md`, `SESSION_HANDOFF.md`, `docs/`,
other `research/` folders, `runs/` (raw recordings), `tests/`, `remotion/review/`, `remotion_lambda/` (AWS Lambda
deploy config naming my AWS account and bucket), paid course exercise folders, brand media (logo, music, avatar
stills, background art), and the workshop's `start_browser.ps1`. Start Edge yourself with:
`msedge --remote-debugging-port=9333 --user-data-dir=<dir> --profile-directory="Profile 1"`.

## Companion project: `SocialClips` (described, not shipped)

Alongside the long-form tutorials in `AIDrivenVideo`, I run a separate local Remotion + three.js project
(`SocialClips`) that turns raw screencapture takes into 30 to 45 second muted social Shorts (9:16 for YouTube Shorts
and 4:5 for LinkedIn native video) with 3D data visuals, cropped real-app footage, and public-domain classical music.
The posting queue, Shorts upload spec (`tools/upload_short.py`), and reply alerts live in the sibling repository
[ai-social-pipeline](https://github.com/david-giddyupdata/ai-social-pipeline).

## What it needs, and what it costs

**Windows only as built.** It uses Windows OCR, Windows UI Automation (native desktop apps, Open dialogs, window
placement), and a second monitor for clean captures. Python 3.12 or later, Node.js, Git, and an AI coding agent. Main
Python packages are in `requirements.txt`. Local ML models (word timings, Whisper, second OCR reader, background
cutouts) run in a separate venv, `~/.venvs/aidv-ml` (`torch`, `transformers`, `faster-whisper`, `onnxruntime-gpu`,
`rapidocr`, `rembg`; see `pipeline/ml/paths.py`), with weights downloaded once into `~/.aidv-tools/models`.

> **Core screencapture and Remotion rendering requires no paid video editor.** You can record with OBS + Playwright/UIA,
> voice drafts with free `edge-tts`, and render finished MP4s locally with Remotion + ffmpeg at $0 in editing software
> (for individuals and companies of up to 3 people under Remotion's license). Paid voice cloning, avatars, cloud Lambda
> renders, and Adobe Premiere Pro are all optional.

| Tool | What it's for | Required? | Cost | Free alternative |
|---|---|---|---|---|
| AI coding agent (Claude Code, Codex, Cursor, Gemini, etc.) | Writes steps, runs checks, iterates on rules | Required | Paid plan (e.g. $20 to $200/mo) | Any coding agent; the repo practices are tool-neutral |
| OBS Studio + obs-websocket | Records the clean capture monitor | Required | Free | n/a |
| Remotion 4 (React, TypeScript) | Overlays, captions, cursor, and full final MP4 renders | Required | Free for individuals and companies of up to 3 people; 4+ needs a company license ([remotion.dev/license](https://www.remotion.dev/license)) | n/a |
| ffmpeg / ffprobe | Audio mixing, joins, loudness, span splicing | Required | Free | n/a |
| Playwright (Python), Edge, Windows UI Automation | Drives browser or native Windows desktop apps | Required | Free | Chrome (for browser exercises) |
| Python packages (`requirements.txt`) + local ML venv | Frame analysis, OCR, Whisper, forced alignment, cutouts | Required as built (GPU helps) | Free | n/a |
| **ElevenLabs** | Narration in your own cloned voice | Optional | Starter ~$6/mo or Creator ~$22/mo | `edge-tts` (free stock voice) |
| **HeyGen** | Avatar intro, outro, and picture-in-picture ovals | Optional | Web plans ~$29 to $49/mo; API billed per minute | Still avatar (`still_avatar.py`) or no avatar |
| **Remotion Lambda (AWS)** | Fast cloud final renders (~3 min per video) | Optional | About $0.16 per rendered video on AWS | Local Remotion render (`final_remotion.py` without `--lambda`) |
| **Adobe Premiere Pro 2026** | Optional manual finishing / review project | Optional (was required in v0.1) | Paid (~$23 to $35/mo) | Remotion-only finals (`final_remotion.py`) |
| Outside AI models (OpenRouter) | Blind outside frame/rule reviews | Optional | Pay per use | A fresh session of your main agent |
| YouTube Data API v3 | Private-only uploads | Optional | Free (10,000 units/day quota) | Upload by hand |

## Secrets

Nothing here contains a key, password, or token. Every credential is read through `get_section()` in
`pipeline/config.py`, which reads a JSON file **outside the repository and outside cloud-synced folders**, named by
`AIDV_SECRETS_FILE` (default `~/.aidv/secrets.json`), with sections such as `elevenlabs`, `heygen`, `obs`,
`youtube_oauth`, `openrouter`, and `google`. Swap in your OS keyring or a secrets manager (`AIDV_SECRETS_HELPER`) if
you prefer.

## Described, not shipped: web-app automation and AWS Lambda deploy

- **HeyGen and Abacus web apps:** Steps that drive third-party web apps rather than official APIs are **not shipped**
  in this repository (automating web apps can breach their terms of service). `RULES.md` and `GOTCHAS.md` describe
  the concepts in prose; the shipped HeyGen code (`pipeline/edit/avatar.py`) uses HeyGen's official API.
- **Remotion Lambda deploy scripts (`remotion_lambda/`):** Excluded because they embed private AWS account/bucket
  configuration; Remotion's official Lambda docs cover deployment cleanly, and `pipeline/edit/final_remotion.py` shows
  the Python call site.

## Safety

- **Dedicated capture browser profile.** Always run browser takes in a separate Edge profile on its own debug port,
  never your everyday browser.
- **Keep permission prompts on.** I run my personal machine with fewer prompts; do not copy that on a shared or
  company computer. Start from stricter settings in `ai-workspace-blueprints`.
- **`pipeline/vendor/claude_watch.py` is for throwaway test accounts only.** Do not copy its pattern-based
  auto-approver into a real account.
- **Uploads go to YouTube as private only.** Publishing is always a human decision.
- **Synthetic media disclosure.** Disclose realistic cloned voices and avatars per each platform's policy, and clone
  only your own voice and likeness.
- **Run the privacy scan (`python -m pipeline.privacy.report`)** and inspect frames before publishing any screencapture.

## License and contact

MIT License, copyright 2026 GiddyUp Data LLC (see [`LICENSE`](LICENSE)). Vendored components, fonts, and map data keep
their own licenses, listed in [`THIRD_PARTY.md`](THIRD_PARTY.md). **The GiddyUp Data name and logo are not licensed
for reuse.** Questions or errors: open an issue. For anything sensitive, see [`SECURITY.md`](SECURITY.md).
