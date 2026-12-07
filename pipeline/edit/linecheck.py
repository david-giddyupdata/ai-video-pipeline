"""The line check (R85): every narration line against the screen at its moments, before an export round.

    python -m pipeline.edit.linecheck runs/<run_id> [--no-stills] [--no-second-reader]
                                      [--overlays=runs/<run_id>/overlays_review_rN]   # the round's cards.json (R267)

Each of David's round-2 notes on s7_take06 maps to one check (docs/S7_R2_REVIEW.md). Writes runs/<run_id>/linecheck/:

  report.md     the findings, then a table per line: each sentence with the screen's names it says that are not
                readable while it is spoken (W3, R75, R81; R312: a label or quoted word fails, a capitalised term or a
                pointing noun is listed), overlay items beside their sentences (R80), sentence-end pauses
                (R31), silences over a still picture (R25, R82), caption overlaps, the cursor in live steps (R47),
                em dashes in any text the plan shows (R93)
  marks/        every mark cropped at full resolution with its box drawn (R84): does it frame the whole thing?
  sheets/       EditPass stills (what the viewer sees, captions on) at each line's first word, each mark, each overlay
                item and each transition, six to a sheet with the line beside each, for Claude to read through

On screen: the source frame cropped to the camera's view at that moment, OCR'd with Windows OCR, less what an overlay
card covers, plus the card's own text and a title card's. Content words of four or more letters (no stop words) count
as readable when an OCR word matches them closely. R227: a named word (a label, a quoted word, an interface term)
Windows OCR didn't read is looked for again by RapidOCR (pipeline.ml.ocr.second_read) on those frames only, never
instead of Windows OCR; what only RapidOCR read is listed in its own table (--no-second-reader, or the exercise's
edit_settings.json "checks": {"second_reader": false}, turns it off). The check advises: Claude reads the report and the sheets, fixes
what is wrong, and lists what it can't settle as questions for David with the round.
"""
import difflib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from pipeline.config import ROOT, tool
from pipeline.edit import activity, sentences
from pipeline.edit import marks as mk
from pipeline.edit.camera import cam_at
from pipeline.ml import ocr as ml_ocr
from pipeline.narration import timing
from pipeline.narration.build import r93

CACHE = ROOT / "audio_cache"
REMOTION = ROOT / "remotion"
LISTED_ENDINGS = (" repeat", " waived", " small", " second reader", " unread", " aim", " listed")   # a measured
# check's rule ending so is listed (checks/report.md and the report's Listed section), never made a finding or marker
STOP = set("""about above after again against also among another because been before being below between both but
could does doing down during each even every from further have having here into itself just like made make many
more most much must near only other over same should since some such than that their them then there these they
this those through under until upon very what when where which while will with within without would your yours
it's isn't don't we'll i'll you'll that's what's here's there's let's we're you're they're won't can't doesn't
didn't each else ever first last next once still them they'll time way well were whose case""".split())


def src_at(plan, t):
    """Source time and segment at edit time t."""
    seg = plan["segments"][0]
    for s in plan["segments"]:
        if s["t"] <= t:
            seg = s
    return (seg["src_t"] if seg["type"] == "hold" else seg["src_in"] + (t - seg["t"]) * seg["speed"]), seg


def shown_change(plan, act, fps, t):
    """The picture change (activity %) in the frame the viewer sees at edit time t: none in a freeze."""
    s, seg = src_at(plan, t)
    if seg["type"] == "hold":
        return 0.0
    i = int(round(s * fps))
    return float(act[i]) if 0 <= i < len(act) else 0.0


def frames(run, plan, times, out):
    """Source frames at edit times, cropped to the camera's view and scaled to the output size: what the viewer sees
    of the recording (without the edit's layers)."""
    from PIL import Image
    W, H = plan["width"], plan["height"]
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, t in enumerate(times):
        p = out / f"f{i:04d}_{t:08.3f}.png"
        if not p.exists():
            s, _ = src_at(plan, t)
            raw = out / "_raw.png"
            subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{s:.3f}", "-i", str(run / plan["video"]),
                            "-frames:v", "1", str(raw)], check=True)
            k, cx, cy = cam_at(plan["camera"], t, W, H)
            box = (cx - W / 2 / k, cy - H / 2 / k, cx + W / 2 / k, cy + H / 2 / k)
            Image.open(raw).crop(tuple(round(v) for v in box)).resize((W, H)).save(p)
        paths.append(p)
    return paths


def ocr(folder):
    """{file name: [(text, x, y, w, h)]} for every image in the folder (Windows OCR, one PowerShell call)."""
    res = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                          str(ROOT / "pipeline" / "privacy" / "winocr.ps1"), str(folder)],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    out = {}
    for rec in (json.loads(l) for l in res.splitlines() if l.strip().startswith("{")):
        out[rec["file"]] = [(w["t"], w["x"], w["y"], w["w"], w["h"]) for ln in rec["lines"] for w in ln["words"]]
    return out


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def content_words(text):
    return [w for w in dict.fromkeys(re.findall(r"[A-Za-z0-9][A-Za-z0-9'.,-]*[A-Za-z0-9]", text))
            if len(norm(w)) >= 4 and w.lower() not in STOP and not re.fullmatch(r"[\d,.]+", w) or re.fullmatch(r"\d{3,}", w)]


def readable(word, seen):
    """A content word is readable when an OCR word (or two joined) matches it closely."""
    n = norm(word)
    if any(n in s or (len(s) >= 4 and s in n and len(s) >= len(n) - 2) for s in seen):
        return True
    return any(difflib.SequenceMatcher(None, n, s).ratio() >= 0.8 for s in seen)


W3_FAIL = ("label", "quoted")     # what a sentence says is on screen in the author's own words: fails when unread


def screen_names(words, sentence, labels):
    """W3 (R312 item 6; R75, R81): of a sentence's content words (`words`, those not readable on screen), the ones
    that name something on screen, [(word, kind, term)]: inside an occurrence in the sentence of one of its step's
    labels ("label"), a quoted word ("quoted") or a capitalised term (checks.line_terms: "term"), else a pointing noun
    (checks.POINT_NOUN: "noun", the term the word itself). The rest ("click", "left", "first") are words about ideas,
    which filled the old list (181 rows on Redshift's report) so nobody acted on it; a word of a label used on its own
    ("choose" beside the label "Choose your table") isn't the label."""
    from pipeline.edit import checks as ck
    rank = {"label": 0, "quoted": 1, "term": 2}
    spans = []
    for term in ck.line_terms(sentence, labels):
        kind = "label" if term in (labels or []) else \
            "quoted" if re.search(r"[\"“]" + re.escape(term) + r"[\"”]", sentence) else "term"
        spans += [(m.start(), m.end(), kind, term)
                  for m in re.finditer(r"(?<!\w)" + re.escape(term) + r"(?!\w)", sentence)]
    spans.sort(key=lambda s: rank[s[2]])
    point = re.compile(r"(?:" + ck.POINT_NOUN + r")", re.I)
    out = []
    for w in words:
        at = [m.start() for m in re.finditer(r"(?<![\w'])" + re.escape(w) + r"(?![\w'])", sentence)]
        hit = next(((k, term) for a, b, k, term in spans for o in at if a <= o < b), None)
        if hit or point.fullmatch(w):
            out.append((w, *(hit or ("noun", w))))
    return out


def w3_findings(sents, by_id):
    """W3 (R312 item 6; Athena round 1's 03:29, SPICE named before it was on screen): each sentence's words still
    unread after both readers (s["missing"]) cut to the screen's names (screen_names, kept as s["unseen"] for the
    report's table); a label or a quoted word among them fails, one finding per sentence. Capitalised terms and
    pointing nouns are listed, not failed: on Section B's three runs they were 64 and 117 words, nearly all ideas
    ("Texas", "Dallas Fort Worth", "Enter") or nouns the screen never prints ("pane", "menu", "list"), against one
    label (Athena's "SPICE is Quick Sight's in-memory engine."). sents: check's sentences; by_id: the steps by id."""
    out = []
    for s in sents:
        labels = ((by_id.get(s["step"]) or {}).get("narration") or {}).get("labels") or []
        s["unseen"] = screen_names(s["missing"], s["text"], labels)
        bad = list(dict.fromkeys(f"\"{term}\" ({k})" for w, k, term in s["unseen"] if k in W3_FAIL))
        if bad:
            out.append(f"W3: {s['step']} names {', '.join(bad)} at {s['t0'] - 0.15:.2f} s, and no reader reads it on "
                       f"screen while it is spoken: \"{s['text'][:70]}\"")
    return out


def check(run_dir, stills=True, second_reader=True, overlays=None):
    """second_reader False (--no-second-reader), or the plan's settings "checks": {"second_reader": false}: Windows
    OCR alone, as before R227. overlays (--overlays=runs/<run_id>/overlays_review_rN, the chain's OR): the overlay
    round whose cards.json the check reads (R267 round 2: it had none, Athena round 1's finding 12); without it, the
    newest round timed on this plan (checks.review_layers). Its picked track joins the plan's overlays for what is
    readable on screen, R80 and R93, and the measured checks test it (G13 with the named terms, G15, T6, K9). A round
    named here that was timed on another plan is a finding; none at all is a note at the report's top."""
    from pipeline.edit import checks as ck
    run = Path(run_dir).resolve()
    plan = json.loads((run / "edit_plan.json").read_text(encoding="utf-8"))
    W, H, fps = plan["width"], plan["height"], plan["fps"]
    st = plan["settings"]
    with (run / "runlog.jsonl").open(encoding="utf-8") as f:   # the run's own exercise: two exercises have a
        ex = json.loads(f.readline()).get("exercise", "")       # steps_full.json, and a glob found the other one
    sp = ROOT / "exercises" / ex / plan["steps_file"]
    sp = sp if sp.exists() else next(ROOT.glob(f"exercises/*/{plan['steps_file']}"))
    doc = json.loads(sp.read_text(encoding="utf-8"))
    voice = json.loads((sp.parent / doc.get("voice_file", "voice.json")).read_text(encoding="utf-8"))   # as the build
    steps = doc["steps"]
    by_id = {s["id"]: s for s in steps}
    out = run / "linecheck"
    shutil.rmtree(out, ignore_errors=True)            # (a sheet open in a viewer can't be removed; it is replaced)
    out.mkdir(exist_ok=True)
    findings, rows = [], []
    metas = {n["line_id"]: timing.of(n) for n in plan["narration"]}     # R227: the times each line was built with
    review, ov_note = ck.review_layers(run, plan, overlays)            # R267 round 2: the overlay round's cards
    if overlays and review is None:
        findings.append(f"{ov_note}: run `tools/overlay_review.py cards --review={overlays}` on this plan, then the "
                        "line check again")
    ovs = (plan.get("overlays") or []) + (review or [])
    from_review = {id(o) for o in review or []}

    def ov_box(o, t):                                 # a step's R77 card by its edge; a composition as checks has it
        return ck.overlay_screen_box(o, plan, t) if o.get("plan_overlay") or id(o) in from_review \
            else mk.overlay_box(o["edge"], W, H)

    def at(n, o):                                     # audio offset in a line -> edit time
        return next((p["at"] + o - p["in"] for p in reversed(n["parts"]) if p["in"] <= o + 1e-6), n["start"] + o)

    # sentences and the moments to look at: each sentence's first and last word
    sents = []
    for n in plan["narration"]:
        m = metas[n["line_id"]]
        ws, text = m["words"], m["display_text"]
        cuts = [b["after"] for b in sentences.breaks(text, ws)] + [len(ws) - 1]
        a = 0
        for z in cuts:
            sents.append({"line": n["line_id"], "step": n["step"], "text": text[ws[a]["char"][0]:ws[z]["char"][1] + 1].strip(),
                          "t0": at(n, ws[a]["start"]) + 0.15, "t1": at(n, ws[z]["start"]) + 0.15})
            a = z + 1
    times = sorted({round(t, 2) for s in sents for t in (s["t0"], s["t1"])})
    fdir = out / "frames"
    paths = frames(run, plan, times, fdir)
    words = ocr(fdir)

    def visible(t, ws):
        """The normalised words the viewer can read at t: the frame's OCR words less what an overlay card covers,
        plus the card's own text (a title card covers the frame), and adjacent pairs joined."""
        cards = [ov_box(o, t) for o in ovs if o["t0"] <= t <= o["t1"]]
        vis = [norm(w[0]) for w in ws
               if not any(c[0] <= w[1] + w[3] / 2 <= c[2] and c[1] <= w[2] + w[4] / 2 <= c[3] for c in cards)]
        for o in ovs:                                   # the card's own text, as far as it is up (an aside's items
            if o["t0"] <= t <= o["t1"]:                 # name its prop, not words it shows)
                vis += [norm(x) for x in " ".join(str(o.get(k) or "") for k in ("title", "text", "term", "meaning"))
                        .split()]
                vis += [norm(x) for it in o.get("items", []) if it["at"] <= t and o.get("layout") != "aside"
                        for x in it.get("text", "").split()]
        _, seg = src_at(plan, t)
        if seg.get("card"):                              # a title card covers the frame
            vis = [norm(x) for x in (seg["card"]["title"] + " " + seg["card"].get("sub", "")).split()]
        seen = {v for v in vis if v}
        for i in range(len(vis) - 1):                   # OCR splits "CLAUDE. md": joined pairs count too
            seen.add(vis[i] + vis[i + 1])
        return seen

    seen_at = {t: visible(t, words.get(p.name, [])) for t, p in zip(times, paths)}
    for s in sents:
        seen = seen_at[round(s["t0"], 2)] | seen_at[round(s["t1"], 2)]
        cw = content_words(s["text"])
        s["missing"] = [w for w in cw if not readable(w, seen)]
        s["found"] = [w for w in cw if w not in s["missing"]]
    # R227: a named word (a label, a quoted word, an interface term) Windows OCR didn't read is looked for again by
    # RapidOCR, on those frames only; what only it reads is listed as such, since it can invent a number or a word
    on = second_reader and (st.get("checks") or {}).get("second_reader", True)
    second = {"frames": 0, "words": 0, "note": None if on else "off: --no-second-reader or the settings"}
    if on:
        named = {}
        nar = {n["line_id"]: n for n in plan["narration"]}
        for s in sents:
            labels = ((by_id.get(nar[s["line"]]["step"]) or {}).get("narration") or {}).get("labels") or []
            toks = {norm(x) for term in ck.line_terms(metas[s["line"]]["display_text"], labels) for x in term.split()}
            named[id(s)] = [w for w in s["missing"] if norm(w) in toks]
        again = sorted({round(t, 2) for s in sents if named[id(s)] for t in (s["t0"], s["t1"])})
        if again:
            path_at = dict(zip(times, paths))
            try:
                read2 = ml_ocr.second_read([path_at[t] for t in again])
            except Exception as e:                               # the venv or the GPU unavailable: Windows OCR's
                read2 = None                                     # results stand, and the report says so
                second["note"] = f"not run: {type(e).__name__}: {str(e)[-200:]}"
            if read2 is not None:
                second["frames"] = len(again)
                seen2 = {t: visible(t, ml_ocr.words_of(read2[str(Path(path_at[t]).resolve())])) for t in again}
                for s in sents:
                    if not named[id(s)]:
                        continue
                    both = seen_at[round(s["t0"], 2)] | seen_at[round(s["t1"], 2)]
                    both |= seen2.get(round(s["t0"], 2), set()) | seen2.get(round(s["t1"], 2), set())
                    s["second"] = [w for w in named[id(s)] if readable(w, both)]
                    s["missing"] = [w for w in s["missing"] if w not in s["second"]]
                    s["found"] += s["second"]
                    second["words"] += len(s["second"])

    findings += w3_findings(sents, by_id)             # W3 (R312 item 6): the screen's names still unread

    # R80: overlay items beside their sentences
    items = []
    for o in plan.get("overlays") or []:
        for k, it in enumerate(o["items"]):
            s = next((x for x in sents if x["t0"] - 0.4 <= it["at"] <= x["t1"] + 1.0), None)
            label = it["text"].split(":")[0]
            shared = [w for w in content_words(label) if s and readable(w, {norm(x) for x in s["text"].split()})]
            items.append({"overlay": o["id"], "item": k + 1, "text": it["text"], "at": it["at"],
                          "sentence": s["text"] if s else None, "label_in_sentence": bool(shared)})
            if not shared:
                findings.append(f"R80: overlay {o['id']} item {k + 1} \"{label}\" is not what its sentence is about: "
                                f"\"{s['text'] if s else '?'}\"")

    # R31: every sentence end is heard
    for n in plan["narration"]:
        m = metas[n["line_id"]]
        floor = timing.pause_min(voice, n.get("words_from"))   # each source's own floor, as the build (R227)
        bts = n.get("beats") or []                  # a beat the planner placed in the pause is heard too (round 2)
        for b in sentences.breaks(m["display_text"], m["words"]):
            w0, w1 = m["words"][b["after"]], m["words"][b["after"] + 1]
            if b["pause_s"] + sum(bt for at, bt in bts if w0["start"] <= at <= w1["start"]) < floor:
                findings.append(f"R31: {n['line_id']} runs on at \"{b['before_text'][-30:]}\" ({b['pause_s']:.3f} s pause)")

    # R25, R82: silences over a still picture beyond what the rules allow
    pace, act = st["pacing"], activity.load(run, plan["video"])
    silences = []
    for n1, n2 in zip(plan["narration"], plan["narration"][1:]):
        end = n1["parts"][-1]["at"] + n1["parts"][-1]["out"] - n1["parts"][-1]["in"]
        p1, p2 = (by_id.get(n1["step"]) or {}).get("part"), (by_id.get(n2["step"]) or {}).get("part")
        allow = pace["gap_between_lines"] + (pace["pause_at_part_boundary"] if p1 != p2 else 0.0)
        gap = n2["start"] - end
        if gap > allow + 0.1:
            # what the viewer sees in the gap, frame by frame (a cut's skipped footage isn't seen; a freeze is still);
            # as the planner's quiet_until, the silence may run on a gap after the picture last changed (R25)
            seen = [(t, shown_change(plan, act, fps, t)) for t in
                    [end + k / fps for k in range(int((n2["start"] - end) * fps) + 1)]]
            moving = [t for t, v in seen if v >= pace["activity_min_pct"]]
            if moving:
                allow = max(allow, min(moving[-1] - end + max(pace["gap_between_lines"], pace["pause_after_result"]),
                                       pace["max_silence_s"]))
            still = gap > allow + 0.1 and not [t for t in moving if t > end + allow]
            silences.append({"between": [n1["step"], n2["step"]], "gap": round(gap, 2), "allow": round(allow, 2),
                             "still": still, "at": round(end, 2)})
            if still:
                findings.append(f"R25: {gap:.2f} s of silence at {end:.2f} s ({n1['step']} -> {n2['step']}), "
                                f"{gap - allow:.2f} s over the {allow:.2f} s allowed, over a still picture")
    # 2 s is a ceiling, moving picture or not (sped-up typing too: David, csc13 test, 2026-10-12), a part boundary
    # included; heard silence, from the last word to the next, and failed at the ceiling (round 2, Athena 17: 2.64 s
    # heard where the clips sat 2.0 s apart)
    from pipeline.edit.plan import heard_silences
    prev = {n2["step"]: n1["step"] for n1, n2 in zip(plan["narration"], plan["narration"][1:])}
    for gap, said, n2 in heard_silences(plan["narration"], pace["max_silence_s"]):
        findings.append(f"R25: {gap:.2f} s of silence heard at {said:.2f} s ({prev[n2['step']]} -> {n2['step']}), at "
                        f"or over the {pace['max_silence_s']:.1f} s ceiling; close it with narration")

    # captions never overlap; the cursor is hidden in live steps (R47)
    cues = plan["captions"]["cues"]
    for c0, c1 in zip(cues, cues[1:]):
        if c0["end"] > c1["start"] + 1e-3:
            findings.append(f"captions overlap at {c1['start']:.2f} s: \"{c0['text'][:30]}\" / \"{c1['text'][:30]}\"")
    hidden = plan["cursor"].get("hidden", [])
    gestures = [(m["t0"] - 0.3, m["t1"] + (2.0 if m.get("gesture") == "approve" else 0.5))   # the planner shows
                for m in plan["cursor"]["moves"]                    # an approval's cursor until 1.5 s after the click
                if m.get("gesture") in ("approach", "rect", "arrow", "retreat", "approve")]
    for n in plan["narration"]:
        stp = by_id.get(n["step"]) or {}
        if stp.get("segment") == "live" and (stp.get("action") or {}).get("type") in ("scroll", "none", "wait_claude"):
            shown = [t for t in (n["start"] + n["length"] * k for k in (0.25, 0.5, 0.75))
                     if not any(a <= t <= b for a, b in hidden) and not any(a <= t <= b for a, b in gestures)]
            if shown:
                findings.append(f"R47: the cursor shows during live step {n['step']} at {shown[0]:.1f} s "
                                "(not drawing a mark)")

    # R93: no em dash in anything the viewer reads (captions, overlays, cards, titles)
    def texts(o, at=""):
        if isinstance(o, dict):
            for k, v in o.items():
                yield from texts(v, f"{at}.{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                yield from texts(v, f"{at}[{i}]")
        elif isinstance(o, str) and " " in o:            # words, not ids or paths
            yield at, o
    for at, t in list(texts(plan)) + list(texts({"review_overlays": review or []})):   # the round's cards too
        for i, w in r93(t):
            findings.append(f"R93: {w!r} in {at.lstrip('.')}: \"{t[max(0, i - 30):i + 30]}\"")

    # R123: what a line refers to sits inside title-safe, whole
    findings += framing(plan)

    # R84: every mark cropped at full resolution, with its box
    mark_rows = mark_crops(run, plan, out / "marks")

    # what the viewer sees, for reading through: EditPass stills
    shots = []
    if stills:
        shots = sheets(run, plan, sents, out / "sheets")

    # R179 to R187: the measured checks (pipeline.edit.checks), in the same report
    measured, _ = ck.run_edit(run, second_reader=second_reader, review=overlays)   # its overlay checks read the
                                                                                     # same round's cards
    findings += [f"{f['rule']}: {f['what']}" + (f" at {f['t']:.2f} s ({f['tc']})" if f["t"] is not None else "")
                 for f in measured if not f["rule"].endswith(LISTED_ENDINGS)]
                 # those are listed in checks/report.md, not made into markers (R198's small text: 1.35x puts Quick
                 # Sight's at 12-13 px; R227's terms pointed out only as RapidOCR reads them; R312's P4 text OCR
                 # doesn't read near its mark; R336's words between the floor and the aim; R520-R524's listed ones)

    listed = [f"{f['rule']}: {f['what']}" + (f" at {f['t']:.2f} s ({f['tc']})" if f["t"] is not None else "")
              for f in measured if f["rule"].endswith(LISTED_ENDINGS)]   # job Q1 (Y2's proposal 1)
    write_report(out / "report.md", plan, findings, sents, items, silences, mark_rows, shots, second, ov_note,
                 listed=listed)
    (out / "findings.json").write_text(json.dumps([   # R106: the export puts a marker at each timed finding
        {"rule": f.split(":", 1)[0].split(" ")[0],
         "t": None if f.startswith(("R31", "R80", "R93"))      # these quote narration: a time in it isn't theirs
         else float(m.group(1)) if (m := re.search(r" at (\d+(?:\.\d+)?) s\b", f)) else None,
         "text": f} for f in findings], indent=1), encoding="utf-8")
    return findings, out


def framing(plan):
    """R123: each mark (drawn, and as it starts to fade), each click target at its click and each whole dialog (as it
    appears, and before it closes) inside the title-safe area of the view (zoom.safe_px, output px). A side where the
    view stops at the screen's own edge (or, zoomed, at the page's top: R269) can't have the margin: round 2 reports it
    as known rather than skipping it, and fails what is cut off there (round 1's S3 15: marks off the frame's left
    edge). Runs only with safe_px."""
    z = plan["settings"]["zoom"]
    if not z.get("safe_px"):
        return []
    W, H, keys = plan["width"], plan["height"], plan["camera"]
    sp, stroke = z["safe_px"], plan["marks"]["style"].get("stroke_px", 5)
    page_top = plan.get("page_top") if z.get("crop_chrome") else None
    targets = {}
    for e in plan.get("click_targets") or []:
        targets[e["step"]] = e["box"]
    out, seen = [], set()

    def test(what, step, t, b, margins=None):
        m_ = margins or sp
        s, x, y = cam_at(keys, t, W, H)
        v0x, v0y, v1x, v1y = x - W / (2 * s), y - H / (2 * s), x + W / (2 * s), y + H / (2 * s)
        at_page = page_top is not None and s > 1.0 and abs(v0y - page_top) < 1.0
        gaps = {"left": ((b[0] - v0x) * s, m_["left"], v0x > 0.5),
                "top": ((b[1] - v0y) * s, m_["top"], v0y > 0.5 and not at_page),
                "right": ((v1x - b[2]) * s, m_["right"], v1x < W - 0.5),
                "bottom": ((v1y - b[3]) * s, m_["bottom"], v1y < H - 0.5)}
        bad = [(side, g, m, movable) for side, (g, m, movable) in gaps.items() if g < m - 2 and (movable or g < -2)]
        edge = [(side, g, m) for side, (g, m, movable) in gaps.items() if -2 <= g < m - 2 and not movable]
        if bad and (step, what) not in seen:
            seen.add((step, what))
            side, g, m, movable = min(bad, key=lambda x: x[1] - x[2])
            where = f"the {side} of the view" if movable else f"the frame's {side} edge"
            out.append(f"R123: {what} ({step}) at {t:.2f} s " + (f"is cut off at {where} ({-g:.0f} px out)"
                       if g < 0 else f"sits {g:.0f} px from {where} (title-safe {m} px)"))
        elif edge and (step, what, "edge") not in seen:
            seen.add((step, what, "edge"))
            side, g, m = edge[0]
            out.append(f"K3 known: {what} ({step}) at {t:.2f} s sits {g:.0f} px from the "
                       + ("page's top, where a zoomed view stops (R269)" if side == "top" and at_page else
                          f"recording's {side} edge, inside the frame") + f"; no zoom gives it the {m} px margin (K8)")

    box_of = lambda p: (min(p["from"]["x"], p["to"]["x"]) - stroke, min(p["from"]["y"], p["to"]["y"]) - stroke,
                        max(p["from"]["x"], p["to"]["x"]) + stroke, max(p["from"]["y"], p["to"]["y"]) + stroke)
    # R125: inside a dialog framed at its own size (the Open dialog), its edge is the frame's edge, so marks and
    # click targets there (the Open button at its bottom right) can't have the title-safe margin either; only the
    # pad may fall outside. Captions keep off them (R53).
    loose = {"left": -8, "top": -8, "right": -8, "bottom": -8}
    owns = [(w["t0"], w["t1"]) for w in plan.get("wholes") or [] if w.get("framed", True) and w.get("fit") == "own"]
    in_own = lambda t: any(a <= t <= b for a, b in owns)
    for ly in plan["marks"]["layers"]:
        if ly.get("path"):                                # an overview arrow: each stop as it rests there
            for k in ly["path"]:
                test(f"the {ly['kind']} mark", ly["step"], max(k["t"], ly["draw1"]), box_of(k))
            continue
        fb = ly.get("frame_box")                         # job K1 (note 12): a box meant to run off the view is
        what = f"the {ly['kind']} mark" + (" (its framed part)" if fb else "")   # tested on its framed part
        for t in (ly["draw1"], ly["fade0"] - 0.05):      # a highlighted region (R142) may be a pane at the frame's
            test(what, ly["step"], t,                     # edge: in view is enough
                 (fb[0] - stroke, fb[1] - stroke, fb[2] + stroke, fb[3] + stroke) if fb else box_of(ly),
                 margins=loose if in_own(t) or ly["kind"] == "highlight" else None)
    for c in plan["cursor"]["clicks"]:
        if c["step"] in targets:
            test("the click target", c["step"], c["t"], targets[c["step"]], margins=loose if in_own(c["t"]) else None)
    for w in plan.get("wholes") or []:
        if not w.get("framed", True):                     # a panned dialog (R125) isn't framed whole: nothing to test
            continue
        own = w.get("fit") == "own"                       # framed at its own size: its edge may be the frame's edge
        if w.get("top"):                                  # K14: a dialog too small to read whole: its top as it
            test("the top of what it opened (K14)", w["step"], w["t0"] + z.get("ramp_s", 0.6), w["box"])   # opens;
            continue                                      # a beat far down it may take its own shot after
        for t in (w["t0"] + z.get("ramp_s", 0.6), w["t1"] - 0.05):
            test("what it opened, whole" + (" (at its own size)" if own else ""), w["step"], max(w["t0"], t),
                 w["box"], margins=loose if own else None)
    return out


def mark_crops(run, plan, out):
    from PIL import Image, ImageDraw
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    color = plan["marks"]["style"].get("color", "#F16F05")
    for i, m in enumerate(plan["marks"]["layers"]):
        t = m["draw1"] + 0.3
        s, _ = src_at(plan, t)
        raw = out / "_raw.png"
        subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{s:.3f}", "-i", str(run / plan["video"]),
                        "-frames:v", "1", str(raw)], check=True)
        im = Image.open(raw).convert("RGB")
        a, c = m["from"], m["to"]
        x0, y0, x1, y1 = min(a["x"], c["x"]), min(a["y"], c["y"]), max(a["x"], c["x"]), max(a["y"], c["y"])
        d = ImageDraw.Draw(im)
        if m["kind"] in ("rect", "highlight"):
            d.rectangle([x0, y0, x1, y1], outline=color, width=3)
        else:
            d.line([a["x"], a["y"], c["x"], c["y"]], fill=color, width=4)
        pad = 70
        box = (max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad))
        crop = im.crop(tuple(round(v) for v in box))
        crop = crop.resize((crop.width * 2, crop.height * 2))
        p = out / f"mark_{i:02d}_{m['step']}_{m['kind']}.png"
        crop.save(p)
        rows.append({"i": i, "step": m["step"], "kind": m["kind"], "t": round(m["draw0"], 2), "file": p.name})
    (out / "_raw.png").unlink(missing_ok=True)
    return rows


def sheets(run, plan, sents, out):
    """EditPass stills at the moments that matter, six to a sheet with the words being spoken."""
    from PIL import Image, ImageDraw, ImageFont
    out.mkdir(parents=True, exist_ok=True)
    fps = plan["fps"]
    want = []
    for n in plan["narration"]:
        want.append((n["start"] + 0.3, f"{n['step']} starts"))
    for m in plan["marks"]["layers"]:
        want.append((m["draw1"] + 0.2, f"{m['step']} {m['kind']} mark"))
    for o in plan.get("overlays") or []:
        for k, it in enumerate(o["items"]):
            want.append((it["at"] + 0.6, f"{o['id']} item {k + 1}"))
        for h in o.get("highlights") or []:
            want.append((h["draw1"] + 0.2, f"{o['id']} highlight"))
    for tr in plan.get("transitions") or []:
        want.append((tr["t"] - 0.2, f"{tr['type']} (before the cut)"))
        want.append((tr["t"] + 0.2, f"{tr['type']} (after the cut)"))
    for r in plan.get("repeats") or []:               # R304: mid-way through the rest, and its finished state
        if r["mode"] == "speed":
            want.append(((r["t0"] + r["settled"]) / 2, f"{r['summary']} repeat's rest ({r['speed']:g}x)"))
        want.append((min(r["settled"] + 0.3, r["t1"] - 0.05), f"{r['summary']} repeat's finished state"))
    want.sort()
    jobs = [{"frame": max(0, min(plan["durationInFrames"] - 1, round(t * fps))), "t": t, "why": why} for t, why in want]
    for i, j in enumerate(jobs):
        j["out"] = f"s{i:03d}_{j['frame']:06d}.png"
    # one bundle for every still (remotion/scripts/stills.mjs), its public dir the media EditPass uses, hard-linked
    pub = out.parent / "_public"
    shutil.rmtree(pub, ignore_errors=True)
    from pipeline.edit.plan import plan_media
    for rel in plan_media(plan):                          # R137's click, R173's correction plates included
        src, dst = run / rel, pub / rel
        if src.exists() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            try:
                dst.hardlink_to(src)
            except OSError:
                shutil.copy2(src, dst)
    (out / "_jobs.json").write_text(json.dumps([{"frame": j["frame"], "out": j["out"]} for j in jobs]), encoding="utf-8")
    from pipeline.edit import render_tmp                 # R625: the renderer's temp folders removed here, pass or fail
    with render_tmp.own("linecheck") as tmp:             # (04-C: 1,297 left behind had filled C:)
        subprocess.run(["node", "scripts/stills.mjs", str(run / "edit_plan.json"), str(pub), str(out),
                        str(out / "_jobs.json"), "0.5"], cwd=REMOTION, check=True, capture_output=True,
                       env=render_tmp.env(tmp))
    shutil.rmtree(pub, ignore_errors=True)
    shots = []
    for j in jobs:
        s = next((x for x in sents if x["t0"] - 0.6 <= j["t"] <= x["t1"] + 1.2), None)
        shots.append({"t": round(j["t"], 2), "why": j["why"], "file": out / j["out"], "said": s["text"] if s else ""})
    try:
        font = ImageFont.truetype("arial.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    for k in range(0, len(shots), 6):
        group = shots[k:k + 6]
        sheet = Image.new("RGB", (2 * 960 + 30, 3 * (540 + 70) + 10), "white")
        d = ImageDraw.Draw(sheet)
        for j, sh in enumerate(group):
            x, y = 10 + (j % 2) * 970, 10 + (j // 2) * 610
            sheet.paste(Image.open(sh["file"]).convert("RGB").resize((960, 540)), (x, y))
            label = f"{sh['t']:.2f} s  {sh['why']}:  {sh['said']}"
            lines = [label[i:i + 105] for i in range(0, len(label), 105)][:3]
            for li, ln in enumerate(lines):
                d.text((x, y + 545 + li * 20), ln, fill="black", font=font)
        sheet.save(out / f"sheet_{k // 6 + 1:02d}.png")
    return shots


def write_report(path, plan, findings, sents, items, silences, marks, shots, second=None, ov_note=None, listed=None):
    L = [f"# Line check: {plan['run_id']} ({plan['duration_s']:.1f} s)", "",
         "R85. Advisory: Claude reads this and the sheets, fixes what is wrong, and asks David about the rest.", ""]
    L += [ov_note + " (R267 round 2: the overlay round's cards, checks.review_layers)", ""] if ov_note else []
    L += ["## Findings", ""]
    L += [f"- {f}" for f in findings] or ["- none"]
    if listed is not None:                            # job Q1 (Y2's proposal 1; 22's r12, note 88): the measured
        L += ["", "## Listed (measured checks that list, never stop; also in checks/report.md)", ""]   # checks'
        L += [f"- {f}" for f in listed] or ["- none"]  # listings, so a reviewer reading this file sees them too
    L += ["", "## Sentences: named words not readable on screen while spoken (W3, R75, R81)", "",
          "Only the screen's names (R312 item 6): a **label** or a **quoted** word unread fails (a W3 finding above); "
          "a capitalised term and a pointing noun are listed for a look (most are ideas, or nouns the screen never "
          "prints).", "", "| t | step | sentence | not on screen |", "|---|---|---|---|"]
    for s in sents:
        unseen = s.get("unseen", [(w, "", w) for w in s["missing"]])
        if unseen:
            L.append(f"| {s['t0']:.1f} | {s['step']} | {s['text'][:110]} | "
                     + ", ".join(f"**{w}** ({k})" if k in W3_FAIL else f"{w} ({k})" if k else w for w, k, _ in unseen)
                     + " |")
    second = second or {}
    L += ["", "## Read by RapidOCR alone (R227, the second reader)", "",
          "Named words (four letters or more, as above) Windows OCR didn't read and RapidOCR did, on those frames "
          "only "
          f"({second.get('frames', 0)} frames read again" + (f"; {second['note']}" if second.get("note") else "")
          + "). RapidOCR can invent a number or a word: check each on the sheet before relying on it.", "",
          "| t | step | sentence | read by RapidOCR alone |", "|---|---|---|---|"]
    L += [f"| {s['t0']:.1f} | {s['step']} | {s['text'][:110]} | {', '.join(s['second'])} |"
          for s in sents if s.get("second")] or ["| | | none | |"]
    L += ["", "## Overlay items and their sentences (R80)", "", "| item | appears | sentence | label in it |",
          "|---|---|---|---|"]
    L += [f"| {i['overlay']} {i['item']}: {i['text']} | {i['at']:.2f} | {i['sentence']} | "
          f"{'yes' if i['label_in_sentence'] else '**no**'} |" for i in items]
    L += ["", "## Silences over the default gap (R25, R82)", "", "| at | between | gap | allowed | still picture |",
          "|---|---|---|---|---|"]
    L += [f"| {s['at']:.2f} | {' -> '.join(s['between'])} | {s['gap']:.2f} | {s['allow']:.2f} | "
          f"{'**yes**' if s['still'] else 'no'} |" for s in silences]
    L += ["", "## Marks at full resolution (R84): marks/", ""]
    L += [f"- {m['t']:.2f} s {m['step']} {m['kind']}: `marks/{m['file']}`" for m in marks]
    if shots:
        L += ["", f"## Stills: sheets/ ({len(shots)} moments, six to a sheet)", ""]
        L += [f"- {s['t']:.2f} s {s['why']}" for s in shots]
    L += ["", "## Transitions (R83, R34)", ""]
    L += [f"- {t['type']} at {t['t']:.2f} s (the join of the two recordings, before {t['before_step']}, R70)"
          if t.get("section") else
          f"- {t['type']} at {t['t']:.2f} s ({t['skipped_s']:.2f} s of a repeat's rest skipped to its finished state, "
          f"after {t['repeat']}, R304)" if t.get("repeat") else
          f"- {t['type']} at {t['t']:.2f} s ({t['skipped_s']:.2f} s of Claude's work skipped"
          + (", on a mark or gesture" if t.get("crosses_mark") else "") + ")"
          for t in plan.get("transitions") or []] or ["- none"]
    if plan.get("repeats"):                           # R304: what each repeat's rest became, to look at on the sheets
        L += ["", "## Repeats shown once, then summarised (R304)", ""]
        L += [f"- {r['t0']:.2f} to {r['t1']:.2f} s, after {r['summary']}: {', '.join(r['items'])} ("
              + (f"{r['kept_s']:.1f} s of recording sped up {r['speed']:g}x" if r["mode"] == "speed" else
                 f"{r['kept_s']:.1f} s of recording, a dissolve to the finished state")
              + f"); the finished state from {r['settled']:.2f} s, held {r['hold_s']:.2f} s"
              + ("" if r.get("line_voiced", True) else "; its summarising line not voiced (timed on an estimate)")
              for r in plan["repeats"]]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ov = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--overlays=")), None)
    f, out = check(args[0], stills="--no-stills" not in sys.argv, second_reader="--no-second-reader" not in sys.argv,
                   overlays=ov)
    print(f"{len(f)} finding(s); report: {out / 'report.md'}")
    for x in f:
        print(" -", x)
