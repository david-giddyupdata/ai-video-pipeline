"""R668 (David, 2026-12-04): a review reel. One MP4 of only the moments a review sheet asks David to check, so a
re-check round is watched in minutes, not in whole videos.

    python -X utf8 tools/review_reel.py <sheet.md> <videos folder> <out.mp4> [--pad=1.5] [--only=13,14] [--dry]

The sheet: "## NN Title" sections (NN the video's number, as its file name starts: "13 - Chart Spotlight Tree Map.mp4"),
each with a "| Time | Check |" table. A Time cell is a range "a-b", a list "a, b, c", or "about t" (times m:ss.s,
h:mm:ss.s or s; a range's end may drop the decimals: "10:26.5-10:41"). Each range, and each single time as a range of
SINGLE_S, is cut with the pad before and after (clamped to the video; two cuts of one video that overlap become one),
re-encoded (frame-accurate: the seek is decoded, not a keyframe's), its sound kept. A banner at the top
("14 C  1:23.7-1:39.5  builds-on line", the check's letter after the number (R676); a cut that merged checks shows each one's in turn, from its own chapter), BANNER_W
px wide at most and centred, clear of the captions (bottom) and of the presenter's oval (a corner). Before each clip, a
full-screen card (David, 2026-12-04 14:35): the video's number and title, then each of the clip's checks, its time
range over its words, for CARD_S (CARD_MANY_S when the clip holds several); the first clip's card also marks the change
of video (the 0.5 s card between videos it replaced said only the number and title). An mpv chapter at each range
(ffmetadata, muxed into the MP4: mpv's chapter list, PgUp/PgDn), starting at the card where the range starts its clip.
Prints the reel's length against the videos' own.

Sections with no table (a "watch whole" note, a paragraph) are left out; a video the folder doesn't have is named and
skipped; a Time cell that doesn't parse, or a time at or past its video's end, is named and skipped (and listed in
the reel's JSON). --only: the sections to cut (their numbers; "8" and "08" alike). --dry: the
cut list, nothing made.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

PAD_S = 1.5                  # R668: each range plus this before and after
SINGLE_S = 1.0               # a single time ("2:27.2", "about 4:06") is the range t to t + this, then padded
CARD_S = 2.5                 # R668 (David, 2026-12-04 14:35): a full-screen card before each clip, 2 to 3 s ...
CARD_MANY_S = 3.0            # ... the longer where the clip holds several checks
CARD_WORD_PX = 60            # the card's words (the time range a tenth larger), shrunk to fit several checks
CARD_MAX_LINES = 4           # a check's words on its card at most (then an ellipsis; the banner and chapter keep it)
W, H, FPS = 1920, 1080, 30
BANNER_W = 1100              # centred: an oval in a top corner reaches about 330 px in from the side (1920 wide)
BANNER_H = 56
BANNER_Y = 24
FONT = "C:/Windows/Fonts/segoeui.ttf"
FONT_B = "C:/Windows/Fonts/segoeuib.ttf"

SECTION = re.compile(r"^#{2,3}\s+(?:\d+\.\s+)?(\d{1,2}[a-z]?)(?=\s|$)\s*(.*?)\s*$")   # "## 13 Tree Map", "### 08 ...";
# the number stands alone ("## 3. Journey 2" is a heading, not video 3: U4's R108 review, N6)
TIME = r"(?:\d+:)?\d{1,2}:\d{2}(?:\.\d+)?|\d+(?:\.\d+)?"
RANGE = re.compile(rf"^({TIME})\s*(?:[-\u2013]|\bto\b)\s*({TIME})$")   # "1:23.7-1:39.5", "0:00 to 0:52"
ONE = re.compile(rf"^(?:about\s+)?({TIME})$", re.I)
TIME_HEADS = ("time", "play")   # the sheet's time column: "| Time | Check |" (R668); 12-03's "| Your note | Play | ... |"


def secs(t):
    """'1:23.7' -> 83.7; '1:02:03.5' -> 3723.5; '12.5' -> 12.5."""
    parts = [float(p) for p in t.strip().split(":")]
    out = 0.0
    for p in parts:
        out = out * 60 + p
    return out


def mmss(s):
    return f"{int(s // 60)}:{s % 60:04.1f}"


def parse_time_cell(cell):
    """[(t0, t1, label)] for a Time cell, or None when it doesn't parse. A single time is (t, t + SINGLE_S)."""
    cell = cell.replace("*", "").replace("`", "").strip()
    about = cell.lower().startswith("about ")
    body = cell[6:].strip() if about else cell
    out = []
    for item in [x.strip() for x in body.split(",") if x.strip()]:
        m = RANGE.match(item)
        if m:
            a, b = secs(m.group(1)), secs(m.group(2))
            if b < a:
                return None
            out.append((a, b, item))
            continue
        m = ONE.match(item)
        if not m:
            return None
        t = secs(m.group(1))
        out.append((t, t + SINGLE_S, ("about " if about else "") + item))
    return out or None


def letter(i):
    """R676 (David, 2026-12-04 evening): the sheet's rows under each video are lettered A, B, C ... (then AA, AB ...),
    so a check is said "21 C", not by its time range."""
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _cells(row):
    return [c.strip() for c in row.strip().strip("|").split("|")]


def parse_sheet(text):
    """[{"nn", "title", "checks": [{"t0", "t1", "label", "check"}], "skipped": [cell, ...]}] for each "## NN ..."
    section with a "| Time | Check |" table, in the sheet's order."""
    out, cur, in_table = [], None, False
    tcol = ccol = note = lcol = None
    for raw in text.splitlines():
        m = SECTION.match(raw)
        if m:
            title = re.split(r"\s+\(|:\s", m.group(2), maxsplit=1)[0].strip()
            cur = {"nn": m.group(1), "title": title, "checks": [], "skipped": [], "rows": 0}
            out.append(cur)
            in_table = False
            continue
        if raw.startswith("#"):
            cur, in_table = None, False
            continue
        if cur is None:
            continue
        if raw.lstrip().startswith("|"):
            cells = _cells(raw)
            head = [c.lower() for c in cells]
            at = next((i for i, c in enumerate(head) if c in TIME_HEADS), None)
            if at is not None and len(cells) >= 2:
                # the check is the "Check" column, else the last one; a first column that is neither is the note
                tcol = at
                ccol = next((i for i, c in enumerate(head) if c.startswith("check")), len(cells) - 1)
                lcol = next((i for i, c in enumerate(head) if c == "letter"), None)
                note = 0 if 0 not in (tcol, ccol, lcol) and not head[ccol].startswith("check") else None
                in_table = ccol != tcol
                continue
            separator = all(set(c) <= set("-: ") for c in cells) and any("-" in c for c in cells)   # "|---|---|"
            if not in_table or separator or len(cells) <= max(tcol, ccol):
                continue
            got = parse_time_cell(cells[tcol])
            # R676: the row's letter, the sheet's own when it has a Letter column, else its place under the video
            row_letter = (cells[lcol].strip() if lcol is not None and lcol < len(cells) else "") or letter(cur["rows"])
            cur["rows"] += 1
            if got is None:
                cur["skipped"].append(cells[tcol])
                continue
            check = re.sub(r"[*`]", "", cells[ccol]).strip()
            if note is not None and cells[note]:
                check = f"note {re.sub(r'[*`]', '', cells[note]).strip()}: {check}"
            for a, b, label in got:
                cur["checks"].append({"t0": a, "t1": b, "label": label, "check": check, "letter": row_letter})
        else:
            in_table = in_table and raw.strip() == ""
    return [s for s in out if s["checks"] or s["skipped"]]


def _num(nn):
    """A section number as --only compares it: "08", "8" and " 8" alike ("13a" stays)."""
    return nn.strip().lstrip("0") or "0"


def find_video(folder, nn):
    """The file in `folder` whose name's first word is the section's number ("13 - ..."); None if none."""
    for p in sorted(Path(folder).glob("*.mp4")):
        if p.name.split(" ", 1)[0] == nn:
            return p
    return None


def duration(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def cuts(checks, pad, length, past=None):
    """The checks' ranges padded and clamped to the video, sorted; overlapping ones merged into one cut that keeps
    each check (its own start in the cut gives its chapter). [{"a", "b", "checks": [...]}]. A check whose time starts
    at or past the video's end is no cut: appended to `past` (a list) when given, so the reel names it."""
    rs = sorted(({**c, "a": max(0.0, c["t0"] - pad), "b": min(length, c["t1"] + pad)} for c in checks),
                key=lambda c: c["a"])
    out = []
    for c in rs:
        if c["t0"] >= length or c["b"] <= c["a"]:
            if past is not None:
                past.append(c)
            continue
        if out and c["a"] <= out[-1]["b"]:
            out[-1]["b"] = max(out[-1]["b"], c["b"])
            out[-1]["checks"].append(c)
        else:
            out.append({"a": c["a"], "b": c["b"], "checks": [c]})
    return out


def banners(nn, cut):
    """[(s0, s1, text)] in the cut's own time: each check's banner from its own start in the cut (where its chapter
    starts) to the next one's, so a cut that merged two checks shows each in turn (U4's R108 review, S3); checks that
    start together share one banner, the first's words and "(+n)"."""
    groups = []
    for k in cut["checks"]:
        s = max(0.0, k["a"] - cut["a"])
        if groups and abs(groups[-1][0] - s) < 1e-6:
            groups[-1][1].append(k)
        else:
            groups.append((s, [k]))
    out = []
    for i, (s, ks) in enumerate(groups):
        e = groups[i + 1][0] if i + 1 < len(groups) else cut["b"] - cut["a"]
        more = f"  (+{len(ks) - 1})" if len(ks) > 1 else ""
        out.append((s, e, f"{tag(nn, ks[0])}  {ks[0]['label']}  {ks[0]['check']}{more}"))
    return out


def tag(nn, check):
    """R676: "21 C", the video's number and the check's letter (the number alone for a check with no letter)."""
    return f"{nn} {check['letter']}" if check.get("letter") else nn


def banner_png(text, path):
    from PIL import Image, ImageDraw, ImageFont
    f = ImageFont.truetype(FONT, 30)
    fb = ImageFont.truetype(FONT_B, 30)
    nn, rest = text.split("  ", 1)
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    w_nn = probe.textlength(nn + "  ", font=fb)
    room = BANNER_W - 32 - w_nn
    while rest and probe.textlength(rest, font=f) > room:
        rest = rest[:-2].rstrip() + "\u2026" if not rest.endswith("\u2026") else rest[:-2].rstrip() + "\u2026"
    w = int(min(BANNER_W, 32 + w_nn + probe.textlength(rest, font=f)))
    im = Image.new("RGBA", (W, BANNER_H + BANNER_Y), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0 = (W - w) // 2
    d.rounded_rectangle((x0, BANNER_Y, x0 + w, BANNER_Y + BANNER_H), 10, fill=(18, 26, 33, 225))
    d.text((x0 + 16, BANNER_Y + BANNER_H // 2), nn, font=fb, fill=(255, 196, 64, 255), anchor="lm")
    d.text((x0 + 16 + w_nn, BANNER_Y + BANNER_H // 2), rest, font=f, fill=(248, 246, 243, 255), anchor="lm")
    im.save(path)


def card_s(cut):
    """R668 as David added to it (2026-12-04 14:35): the card before a clip, 2 to 3 s; a cut holding several checks
    gets the longer card (more to read)."""
    return CARD_S if len(cut["checks"]) == 1 else CARD_MANY_S


def _wrap(draw, text, font, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        nxt = (cur + " " + w).strip()
        if cur and draw.textlength(nxt, font=font) > width:
            lines.append(cur)
            cur = w
        else:
            cur = nxt
    return lines + ([cur] if cur else [])


def card_png(nn, title, cut, path):
    """The full-screen card before a clip (David, 2026-12-04 14:35: "readable: the video's number and title, the time
    range, and what to check, in the sheet's words"): the number and title at the top, then each of the cut's checks,
    its time range over its words, as large as they fit (CARD_WORD_PX down to half of it; past CARD_MAX_LINES lines a
    check's words end in an ellipsis)."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (W, H), "#1e2a33")
    d = ImageDraw.Draw(im)
    left, width, top, bottom = 160, W - 320, 300, H - 90
    d.text((left, 150), nn, font=ImageFont.truetype(FONT_B, 120), fill="#ffc440", anchor="lm")
    x_title = left + d.textlength(nn + "  ", font=ImageFont.truetype(FONT_B, 120))
    tf = ImageFont.truetype(FONT, 64)
    t_lines = _wrap(d, title, tf, W - 160 - x_title)
    d.text((x_title, 150), t_lines[0] + (" …" if len(t_lines) > 1 else ""), font=tf, fill="#c9d6de", anchor="lm")
    seen, checks = set(), []
    for k in cut["checks"]:
        if (k.get("letter"), k["label"], k["check"]) not in seen:
            seen.add((k.get("letter"), k["label"], k["check"]))
            checks.append(k)
    def layout(scale, most, shown):
        lf = ImageFont.truetype(FONT_B, int(CARD_WORD_PX * scale * 1.1))
        wf = ImageFont.truetype(FONT, int(CARD_WORD_PX * scale))
        step, gap = int(CARD_WORD_PX * scale * 1.3), int(CARD_WORD_PX * scale * 0.7)
        blocks = []
        for k in shown:
            lines = _wrap(d, k["check"], wf, width)
            if len(lines) > most:
                lines = lines[:most]
                lines[-1] = lines[-1].rstrip(".,;:") + " …"
            blocks.append(((f"{k['letter']}   " if k.get("letter") else "") + k["label"], lines))
        if len(shown) < len(checks):
            blocks.append((f"+ {len(checks) - len(shown)} more", ["(each in the banner over the clip, and a chapter)"]))
        need = sum(step * (1 + len(ls)) + gap for _, ls in blocks) - gap
        return lf, wf, step, gap, blocks, need
    # as large as fits: the type shrinks to half, then each check gets fewer lines, then only the first checks are listed
    tries = [(1.0 - 0.1 * i, most, n) for n in range(len(checks), 0, -1) for most in range(CARD_MAX_LINES, 0, -1)
             for i in range(6)]
    for scale, most, n in tries:
        lf, wf, step, gap, blocks, need = layout(scale, most, checks[:n])
        if need <= bottom - top:
            break
    y = top + max(0, (bottom - top - need) // 2)
    for label, lines in blocks:
        d.text((left, y), label, font=lf, fill="#ffc440", anchor="lt")
        y += step
        for ln in lines:
            d.text((left, y), ln, font=wf, fill="#f8f6f3", anchor="lt")
            y += step
        y += gap
    im.save(path)


ENC = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
       "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"]


def run(cmd):
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-v", "error", *cmd], check=True)


def make_clip(video, cut, shown, out):
    """The cut, frame-accurate (the seek decoded), scaled to 1920 x 1080, its sound kept; each banner of `shown`
    [(s0, s1, png)] over its top from s0 to s1 in the cut's time (the last to the cut's end)."""
    ins, chain, last = [], [], "v0"
    for i, (s0, s1, png) in enumerate(shown):
        ins += ["-i", str(png)]
        when = f"gte(t,{s0:.3f})" + (f"*lt(t,{s1:.3f})" if i + 1 < len(shown) else "")   # quoted: commas kept
        chain.append(f"[{last}][{i + 1}:v]overlay=0:0:enable='{when}'[v{i + 1}]")
        last = f"v{i + 1}"
    run(["-ss", f"{cut['a']:.3f}", "-i", str(video), *ins, "-t", f"{cut['b'] - cut['a']:.3f}",
         "-filter_complex", f"[0:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,"
         f"setsar=1,fps={FPS},setpts=PTS-STARTPTS[v0];" + ";".join(chain) + ";[0:a]aresample=48000[a]",
         "-map", f"[{last}]", "-map", "[a]", *ENC, str(out)])


def make_card(png, out, seconds):
    run(["-loop", "1", "-framerate", str(FPS), "-i", str(png), "-f", "lavfi", "-i",
         "anullsrc=channel_layout=stereo:sample_rate=48000", "-t", f"{seconds:.3f}", "-map", "0:v", "-map", "1:a",
         *ENC, str(out)])


def build(sheet, folder, out, pad=PAD_S, only=None, dry=False):
    text = Path(sheet).read_text(encoding="utf-8")
    only = {_num(x) for x in only} if only else None
    sections = [s for s in parse_sheet(text) if not only or _num(s["nn"]) in only]
    plan, total, notes = [], 0.0, []
    for s in sections:
        for cell in s["skipped"]:
            notes.append(f"{s['nn']}: Time cell {cell!r} doesn't parse: skipped")
        v = find_video(folder, s["nn"])
        if v is None:
            notes.append(f"{s['nn']}: no video in {folder} starts with {s['nn']!r}: skipped")
            continue
        length = duration(v)
        total += length
        past = []
        plan.append({"nn": s["nn"], "title": s["title"], "video": v, "length": length,
                     "cuts": cuts(s["checks"], pad, length, past)})
        for c in past:                               # U4's R108 review, S4: named, never dropped without a word
            notes.append(f"{s['nn']}: {c['label']} ({c['check']}) is at or past the video's end ({mmss(length)}, "
                         f"{v.name}): skipped")
    reel_s = sum(c["b"] - c["a"] + card_s(c) for p in plan for c in p["cuts"])
    for n in notes:
        print(n)
    for p in plan:
        print(f"{p['nn']} {p['title']}: {len(p['cuts'])} cut(s) from {p['video'].name}")
        for c in p["cuts"]:
            print(f"   {mmss(c['a'])}-{mmss(c['b'])}  " + "  |  ".join(b[2] for b in banners(p["nn"], c)))
    print(f"reel about {mmss(reel_s)} for {mmss(total)} of video ({100 * reel_s / total:.0f}%)" if total else
          "nothing to cut")
    if dry or not plan:
        return plan, reel_s, total
    tmp = Path(tempfile.mkdtemp(prefix="review_reel_"))
    try:
        parts, chapters, t = [], [], 0.0
        for i, p in enumerate(plan):
            for j, c in enumerate(p["cuts"]):
                card, cm = tmp / f"k_{i:02d}_{j:03d}.png", tmp / f"k_{i:02d}_{j:03d}.mp4"
                card_png(p["nn"], p["title"], c, card)
                make_card(card, cm, card_s(c))
                t_card = t
                parts.append(cm)
                t += duration(cm)
                cp = tmp / f"c_{i:02d}_{j:03d}.mp4"
                shown = []
                for q, (s0, s1, words) in enumerate(banners(p["nn"], c)):
                    bp = tmp / f"b_{i:02d}_{j:03d}_{q:02d}.png"
                    banner_png(words, bp)
                    shown.append((s0, s1, bp))
                make_clip(p["video"], c, shown, cp)
                for k in c["checks"]:              # a chapter starting the clip starts at its card (read, then see)
                    s = max(0.0, k["a"] - c["a"])
                    chapters.append((t_card if s < 1e-6 else t + s, f"{tag(p['nn'], k)}  {k['label']}  {k['check']}"))
                parts.append(cp)
                t += duration(cp)
        lst = tmp / "list.txt"
        lst.write_text("".join(f"file '{q.as_posix()}'\n" for q in parts), encoding="utf-8")
        joined = tmp / "joined.mp4"
        run(["-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(joined)])
        end = duration(joined)
        meta = [";FFMETADATA1"]
        chapters.sort(key=lambda x: x[0])
        for k, (start, title) in enumerate(chapters):
            stop = chapters[k + 1][0] if k + 1 < len(chapters) else end
            title = title.replace("\\", "\\\\").replace("=", "\\=").replace(";", "\\;").replace("#", "\\#")
            meta += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={int(start * 1000)}",
                     f"END={max(int(start * 1000) + 1, int(stop * 1000))}", f"title={title}"]
        (tmp / "meta.txt").write_text("\n".join(meta) + "\n", encoding="utf-8")
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        run(["-i", str(joined), "-i", str(tmp / "meta.txt"), "-map", "0", "-map_metadata", "1", "-map_chapters", "1",
             "-c", "copy", "-movflags", "+faststart", str(out)])
        got = duration(out)
        print(f"{out}: {mmss(got)} ({len(chapters)} chapters) for {mmss(total)} of video ({100 * got / total:.0f}%)")
        (Path(out).with_suffix(".json")).write_text(json.dumps({
            "sheet": str(sheet), "videos": str(folder), "pad_s": pad, "length_s": round(got, 2),
            "videos_s": round(total, 2), "chapters": [{"t": round(a, 2), "title": b} for a, b in chapters],
            "skipped": notes}, indent=1, ensure_ascii=False), encoding="utf-8")
        return plan, got, total
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    opts = dict((a[2:].split("=", 1) + [""])[:2] for a in argv if a.startswith("--"))
    if len(args) != 3:
        print(__doc__)
        return 2
    only = {_num(x) for x in opts["only"].split(",") if x.strip()} if opts.get("only") else None
    build(args[0], args[1], args[2], pad=float(opts.get("pad") or PAD_S), only=only, dry="dry" in opts)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
