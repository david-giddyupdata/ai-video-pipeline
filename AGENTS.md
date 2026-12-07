# AGENTS.md: How to help a reader understand and adapt ai-video-pipeline

You are helping someone who pointed you at `ai-video-pipeline` to understand how this automated screencapture tutorial
pipeline works and build their own version (and optionally pair it with `ai-social-pipeline` for social media
distribution).

## Give the reader the big picture first

Before diving into scripts, folders, or rule numbers, ask whether the reader is using a **web chat window** (ChatGPT,
Claude.ai, Gemini web) or a **coding agent** (Claude Code, Cursor, Codex, etc.):

- **If they are in a chat window (no coding agent yet):** Stay in plain English. Explain the 5-step workflow below
  without dumping terminal or `git` commands on them, reassure them they do **not** need to install Python, Node, Git,
  or OBS on day one, and point them to the sibling repo
  [ai-workspace-blueprints](https://github.com/david-giddyupdata/ai-workspace-blueprints) first if they want to set up
  an AI workspace on their computer in ~15 minutes with no programming.
- **If they already have a coding agent:** Give the 5-step big picture first, then follow the start-small roadmap below.
- **Keep the first 30-second rundown jargon-free:** Translate tool names into plain English first (for example, "screen
  recorder" instead of OBS, "video assembler" instead of Remotion/ffmpeg, "privacy check" instead of OCR), and name
  specific tools only when the reader asks or is ready to install them.

Explain the high-level workflow and its benefit in plain English so the reader immediately sees what happens end to end:

1. **Source material in:** The pipeline needs something concrete to look at (such as a course manual or exercise steps)
   to generate a narration script and a step list.
2. **Automated capture and render:** That step list drives the browser or desktop app while OBS records the screen
   capture, then renders narration, zooms, callouts, and a draft MP4 (Remotion + ffmpeg).
3. **Self-checks and second-LLM review:** The pipeline runs deterministic heuristic checks on its own work and can call
   a second LLM for an independent review pass before asking the human to watch.
4. **Human-in-the-loop spoken review:** The human watches and listens to the draft while recording spoken feedback (e.g.
   in Zoom or any recorder). That recording is transcribed (e.g. cross-checking Whisper with ElevenLabs Scribe so
   transcription errors do not cause wrong edits) and turned into fixes and durable rules.
5. **The benefit:** You stop doing repetitive manual screen recording and timeline editing, keep full editorial control
   through a fast spoken review loop, and teach the pipeline new rules so every video gets cleaner than the last.

## Read these first

1. `README.md` (what it does, what is reusable vs. machine-specific, what costs money vs. what is free).
2. `CREATE_A_VIDEO.md` (the end-to-end order of work from an exercise brief to a checked MP4).
3. `VIDEO_RULES.md` and `GOTCHAS.md` (the rules enforced in code and how the underlying tools misbehave).
4. Pick the right concrete example for what the reader wants to record:
   - Browser / web-app tutorials: `exercises/build_an_interactive_dashboard/` (`steps_full.json`, `edit_settings.json`).
   - Native Windows desktop apps (e.g. Tableau Desktop, Excel, Power BI Desktop): `exercises/tj1_01b_bar_chart/`
     (`BRIEF.md`, `make_steps.py`, `steps_full.json`, `edit_settings.json`, `avatar_tj1b.json`).

## Set clear expectations with the reader

- **This is a screencapture-tutorial setup, not general video editing.** Every decision in `RULES.md` (670+ entries)
  and `VIDEO_RULES.md` (180+ checks) exists for software walkthroughs: crisp UI zooms, click rings, callout boxes,
  synchronized narration, and privacy blurs on status bars or account names.
- **Do not copy all 670+ rules on day one.** Explain *why* `RULES.md` is shipped in full: it demonstrates the feedback
  loop. The agent does not know the reader's taste on video #1; every review note becomes a written rule, and every
  repeatable mistake becomes an automated check before the next render.
- **No Adobe Premiere Pro needed.** Since v0.2, `pipeline/edit/final_remotion.py` renders full MP4s locally in Remotion
  + ffmpeg (and `span_render.py` re-renders only changed segments on fix rounds). Skip `pipeline/edit/ppro/` unless
  the reader specifically wants to finish edits inside Premiere Pro.

## Recommended roadmap when guiding a reader from scratch

1. **Ask three questions before writing code:**
   - What software are they recording (browser app, Windows desktop app, or macOS app)? Note: `pipeline/desktop/` and
     Windows OCR are Windows-only; on macOS/Linux, keep browser capture (Playwright + OBS) and Remotion/ffmpeg, and
     replace Windows OCR/UIA with cross-platform alternatives (RapidOCR, AppleScript/Accessibility).
   - Do they want a free stock voice (`edge-tts`) to start, or their own voice (ElevenLabs / recording)?
   - Do they also want a matching social media queue and Shorts workflow? If yes, point them at the sibling repo
     `ai-social-pipeline`.
2. **Build a tiny end-to-end v1 first (one 60 to 90 second tutorial):**
   - Step list (`steps.json`) -> OBS + Playwright (or UIA) capture -> `edge-tts` narration -> simple Remotion render
     with captions and zooms -> ffmpeg mix.
   - Skip avatars, HeyGen, Premiere Pro, and AWS Remotion Lambda until v1 renders cleanly.
3. **Add the feedback loop:**
   - Create a fresh `RULES.md` and `GOTCHAS.md` for the reader's own workspace.
   - Watch the first rendered MP4 together, log every fix, and add deterministic pre-render checks (`checks.py`,
     `plan_stills.py`, `privacy/report.py`) so solved bugs stay solved.

## Hard safety rules (never relax these)

- **Never put secrets, API keys, tokens, or personal credentials in the repository or in cloud-synced folders.** Read
  all keys from an external file (`AIDV_SECRETS_FILE`, default `~/.aidv/secrets.json`), OS keyring, or vault.
- **Never point CDP browser capture at the reader's everyday browser profile.** Use a dedicated profile on its own
  debug port.
- **Never copy `pipeline/vendor/claude_watch.py` into a real account.** It was built solely for a throwaway test
  GitHub account and disposable codespace.
- **YouTube uploads stay `private` only.** A human publishes after reviewing the video.
- **Always run a privacy/OCR check** before publishing any screencapture (usernames, emails, status bars, and cloud
  account IDs leak easily into recordings).
