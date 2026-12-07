"""The final export's blurs, checked on its own frames (INTERVENTIONS row 31; R56, R116, X3): every frame of each
blur's span and EDGE_S either side, read by Windows OCR, against what the recording shows under that blur.

    python -m pipeline.privacy.final_check runs/<run_id> <final folder> <approved review folder> [--edge-s=2]
                                           [--inside-every=1] [--video=<export.mp4>] [--out=<dir>]

The private words are never written anywhere: for each blur (the approved plan's privacy_masks), the recording
(raw.mp4) is read under the blur's box at a few moments inside its span, and the words whose centre lies in the box
are held in memory as that blur's reference. Then each checked frame of the final's H.264 (pipeline.edit.ppro.exports,
which must be fresh) is cropped where the box sits through the camera, and a word in the box that matches a reference
word (or any privacy pattern, report.with_exercise) is a leak, reported masked (report.masked) by its timecode on the
final; one shorter or fuzzy match alone is "suspect", listed for a look but not a failure. A blur whose
reference reads nothing is "unverified" (a password box the manual list marks `"shows": "dots"` is "dots", passed on a
frame look: OCR reads no dots): OCR can't read what it hides, so the check can't vouch for
it (a frame-by-frame look is the fallback); one the camera keeps out of every checked frame is "off screen". Identical
crops are read once. Exit 1 on any leak or unverified blur.

Proved on S3 (2026-10-27): final_r4 fails at 00:02:16:05 to 00:02:16:08 (the Open dialog's folder pane, one frame
inside the blur's span and three after it: the leak Argon found); final_r5 passes.

Times: the main body sits on the final at final_report.json's layout.nest_at (frames), from its first frame (a final
rebuilt by tools/final_blur.py has build_result.json's nest_on_final instead). --video: an export made outside
pipeline.edit.ppro.exports (final_blur's, or the Remotion final's, R277), read instead of the exports manifest.
"""
import argparse
import difflib
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from pipeline.config import ROOT, run_path
from pipeline.edit import camera as cam
from pipeline.edit import linecheck
from pipeline.edit.ppro.exports import Exports, Seq, _count_frames
from pipeline.privacy import report as rp

EDGE_S = 2.0            # either side of a span: where a leak shows (S3's final_r4: the dialog outlived its blur 5 frames)
PAD_PX = 24             # around the box, so a word half in it is still read whole
SCALE = 2               # crops are read at twice their size: the account name is 13 px tall on the frame
MIN_TOKEN = 4           # shorter words are too common to tell anything
MATCH = 0.8             # difflib ratio for a word to match a reference word (OCR misreads a letter or two)
LONG_TOKEN = 5          # an exact match this long is a leak on its own; a shorter or fuzzy one needs a second word
REF_SAMPLES = 5         # moments inside a span the reference is read at


def tc(k, fps):
    s, f = divmod(int(k), int(round(fps)))
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}:{f:02d}"


def _abs(p):
    """A path round.json records (ROOT-relative), where it is now: an archived run's on G: (config.run_path)."""
    return run_path(p)


def norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def crop(arr, box, pad=PAD_PX):
    """The box (frame px) plus pad, clamped to the frame, as a SCALE-times image; and where the box sits in it."""
    h, w = arr.shape[:2]
    x0, y0 = max(0, int(box[0] - pad)), max(0, int(box[1] - pad))
    x1, y1 = min(w, int(np.ceil(box[2] + pad))), min(h, int(np.ceil(box[3] + pad)))
    if x1 <= x0 or y1 <= y0:
        return None, None
    im = Image.fromarray(arr[y0:y1, x0:x1]).resize(((x1 - x0) * SCALE, (y1 - y0) * SCALE), Image.LANCZOS)
    inner = ((box[0] - x0) * SCALE, (box[1] - y0) * SCALE, (box[2] - x0) * SCALE, (box[3] - y0) * SCALE)
    return im, inner


def inside(words, inner):
    """The OCR words of one crop whose centre lies in the box."""
    return [w for w in words if inner[0] <= w[1] + w[3] / 2 <= inner[2] and inner[1] <= w[2] + w[4] / 2 <= inner[3]]


def matches(word, refs):
    """The reference word this OCR word matches (exactly, or within MATCH), or None."""
    n = norm(word)
    if len(n) < MIN_TOKEN:
        return None
    if n in refs:
        return n
    return next((r for r in refs if len(r) >= MIN_TOKEN and difflib.SequenceMatcher(None, n, r).ratio() >= MATCH),
                None)


def verdict(ws, refs, pats):
    """(kind, what was read) for one frame's words in the box: "leak" on a privacy pattern, an exact match of a
    reference word of LONG_TOKEN letters or more, or two different reference words; "suspect" on one shorter or fuzzy
    match alone (an interface word under a loose box, "Datasets" against a card's "dataset": Fable, R108); else
    None."""
    text = " ".join(w[0] for w in ws)
    pat = [mt.group(0) for _, pt in pats for mt in re.finditer(pt, text)]
    got = [(w[0], matches(w[0], refs)) for w in ws]
    got = [(w, r) for w, r in got if r]
    read = [w for w, _ in got] + pat
    if pat or len({r for _, r in got}) >= 2 or any(norm(w) == r and len(r) >= LONG_TOKEN for w, r in got):
        return "leak", read
    return ("suspect", read) if got else (None, [])


def _ocr(images, folder):
    """{key: [(text, x, y, w, h)]} for {key: PIL image}, one Windows OCR call; identical images read once."""
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    try:                                              # crops of private text: never left on disk, even on a failure
        names, seen = {}, {}
        for key, im in images.items():
            h = hashlib.sha1(im.tobytes()).hexdigest()[:16]
            if h not in seen:
                seen[h] = f"{h}.png"
                im.save(folder / seen[h])
            names[key] = seen[h]
        got = linecheck.ocr(folder) if seen else {}
        return {key: got.get(n, []) for key, n in names.items()}, len(seen)
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def check(run_dir, final_dir, approved_dir, edge_s=EDGE_S, inside_every=1, out=None, video=None):
    run, final, approved = Path(run_dir).resolve(), Path(final_dir).resolve(), Path(approved_dir).resolve()
    rnd = json.loads((approved / "round.json").read_text(encoding="utf-8"))
    plan = json.loads((_abs(rnd["source_round"]) / "edit_plan.json").read_text(encoding="utf-8"))
    fps, W, H, keys = plan["fps"], plan["width"], plan["height"], plan["camera"]
    if (final / "final_report.json").exists():
        lay = json.loads((final / "final_report.json").read_text(encoding="utf-8"))["layout"]
        nest_at, N = lay["nest_at"], lay["N"]
    else:                                             # final_blur's rebuild: where it put the nest
        nb = json.loads((final / "build_result.json").read_text(encoding="utf-8"))["nest_on_final"]
        if nb.get("in_frame", 0):
            raise SystemExit("the main body's nest starts inside itself (in_frame); not handled")
        nest_at, N = nb["start"], nb["end"] - nb["start"]
    res = {"run": str(run), "final": str(final), "plan": str(_abs(rnd["source_round"]) / "edit_plan.json"),
           "edge_s": edge_s, "inside_every": inside_every, "problems": [], "masks": []}
    if N != plan["durationInFrames"]:
        res["problems"].append(f"the final's main body is {N} frames, the approved plan {plan['durationInFrames']}: "
                               "not the plan this final was built from")
    prproj = next(final.glob("*_final.prproj"), None)
    if prproj is None and not video:                  # (--video: a final with no Premiere project, R277's)
        raise SystemExit(f"no *_final.prproj in {final}")
    if video:
        vp = Path(video).resolve()
        seq = Seq({"name": vp.name, "fps": fps, "frames": _count_frames(vp), "dir": str(vp.parent),
                   "h264": {"path": str(vp)}})
    else:
        seq = Exports(prproj).seq(f"{plan['run_id']} final")
    raw_path = run / "raw.mp4"
    raw = Seq({"name": "raw", "fps": fps, "frames": _count_frames(raw_path), "dir": str(run),
               "h264": {"path": str(raw_path)}})
    st = json.loads((ROOT / "exercises" / _exercise(run) / "edit_settings.json").read_text(encoding="utf-8"))
    pats = rp.with_exercise((st.get("privacy") or {}).get("patterns") or [])
    tmp = Path(out or final / "privacy_final") / "_ocr"
    shutil.rmtree(tmp, ignore_errors=True)            # a killed run's crops (a timeout skips every finally)
    try:
        mp = Path(run_dir) / "privacy_manual.json"         # the hand-added blurs, by id (a password box's "shows")
        manual = {f["id"]: f for f in json.loads(mp.read_text(encoding="utf-8")).get("findings", [])} if mp.exists() else {}
        _masks(plan, res, raw, seq, pats, tmp, nest_at, N, edge_s, inside_every, manual)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    res["ok"] = not res["problems"] and all(r["verdict"] in ("clean", "off screen", "dots") for r in res["masks"])
    d = Path(out or final / "privacy_final")
    d.mkdir(parents=True, exist_ok=True)
    (d / "privacy_final.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    return res


def _masks(plan, res, raw, seq, pats, tmp, nest_at, N, edge_s, inside_every, manual=None):
    """Each privacy mask: its reference words from the recording, then its frames on the final (check's loop)."""
    fps, W, H, keys = plan["fps"], plan["width"], plan["height"], plan["camera"]
    for m in plan.get("privacy_masks") or []:
        k0, k1 = round(m["t0"] * fps), min(N - 1, round(m["t1"] * fps))
        # the reference: the recording under the box, at REF_SAMPLES moments inside the span
        ts = [m["t0"] + (m["t1"] - m["t0"]) * (i + 0.5) / REF_SAMPLES for i in range(REF_SAMPLES)]
        src_k = sorted({round(rp.src_at(plan, t) * fps) for t in ts})
        ref_imgs = {}
        for k, arr in raw.frames_at(src_k).items():
            im, inner = crop(arr, m["box"])
            if im is not None:
                ref_imgs[k] = (im, inner)
        got, _ = _ocr({k: v[0] for k, v in ref_imgs.items()}, tmp)
        refs = {norm(w[0]) for k, (_, inner) in ref_imgs.items() for w in inside(got[k], inner)
                if len(norm(w[0])) >= MIN_TOKEN}
        # a password box (privacy_manual.json's "shows": "dots"): the browser shows dots, which OCR can't read, so what
        # the recording gives as its reference is the page's own text (Redshift's placeholder "Password", read at the
        # span's edge, failed the final as a leak on the unblurred frames before it: 2026-10-28). Its blur is vouched
        # for by a frame look ("checked"); the privacy patterns are still read on every frame. Words the recording
        # shows before any other blur stay in its reference: a private one can be cut from the edit or kept out of
        # frame there, so dropping them would weaken the check (two account names went "unverified" that way)
        dots = (manual or {}).get(m["id"], {}).get("shows") == "dots"
        if dots:
            refs = set()
        # the final: every frame within edge_s of either end, every inside_every-th frame between
        e = round(edge_s * fps)
        ks = set(range(max(0, k0 - e), min(N - 1, k0 + e) + 1)) | set(range(max(0, k1 - e), min(N - 1, k1 + e) + 1))
        ks |= set(range(k0, k1 + 1, max(1, inside_every)))
        imgs, where = {}, {}
        for a, b in _runs(sorted(ks)):
            for kf, _, arr in seq.scan(start=(nest_at + a) / fps, end=(nest_at + b) / fps):
                k = kf - nest_at
                if k not in ks:
                    continue
                t = k / fps
                (x0, y0), (x1, y1) = (cam.to_screen(keys, t, (m["box"][0], m["box"][1]), W, H),
                                      cam.to_screen(keys, t, (m["box"][2], m["box"][3]), W, H))
                im, inner = crop(arr, (x0, y0, x1, y1))
                if im is not None:
                    imgs[k], where[k] = im, inner
        read, unique = _ocr(imgs, tmp)
        leaks, suspect = [], []
        for k in sorted(read):
            kind, hit = verdict(inside(read[k], where[k]), refs, pats)
            if kind:
                (leaks if kind == "leak" else suspect).append(
                    {"frame": nest_at + k, "tc": tc(nest_at + k, fps), "main_body_s": round(k / fps, 3),
                     "side": "before" if k < k0 else "after" if k > k1 else "inside",
                     "read": [rp.masked(h) for h in hit]})
        row = {"id": m["id"], "why": m.get("why"), "span_tc": [tc(nest_at + k0, fps), tc(nest_at + k1, fps)],
               "frames_checked": len(read), "crops_read": unique, "reference_words": len(refs),
               "verdict": ("leak" if leaks else "off screen" if not read else
                           ("dots" if dots else "unverified") if not refs else "clean"),
               "leaks": leaks[:50],                   # off screen: the camera keeps the box out of every checked frame
               "leak_frames": len(leaks), "suspect": suspect[:50], "suspect_frames": len(suspect)}
        res["masks"].append(row)
        print(json.dumps({k: row[k] for k in ("id", "why", "frames_checked", "reference_words", "verdict",
                                              "leak_frames", "suspect_frames")}), flush=True)


def _exercise(run):
    with (run / "runlog.jsonl").open(encoding="utf-8") as f:
        return json.loads(f.readline()).get("exercise", "")


def _runs(ks):
    """Consecutive runs of sorted frame numbers, as (first, last): each is one decode."""
    out = []
    for k in ks:
        if out and k - out[-1][1] <= 30:              # a short gap is decoded through rather than sought again
            out[-1][1] = k
        else:
            out.append([k, k])
    return [tuple(r) for r in out]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m pipeline.privacy.final_check")
    ap.add_argument("run")
    ap.add_argument("final")
    ap.add_argument("approved")
    ap.add_argument("--edge-s", type=float, default=EDGE_S)
    ap.add_argument("--inside-every", type=int, default=1)
    ap.add_argument("--out")
    ap.add_argument("--video")
    a = ap.parse_args(argv)
    res = check(a.run, a.final, a.approved, a.edge_s, a.inside_every, a.out, a.video)
    print(json.dumps({"ok": res["ok"], "problems": res["problems"],
                      "masks": [{k: r[k] for k in ("id", "verdict", "leak_frames")} for r in res["masks"]]}, indent=1))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
