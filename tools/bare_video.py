"""A bare cut of a run's main body, for an outside model's own edit proposal (R289, arm C): the EditPass of the approved
plan with no camera moves, marks, plan overlays or burned-in captions. The recording, cursor, clicks, narration,
corrections and blurs are kept (the blurs always: nothing private leaves the machine). Also its transcript, a line
at a time with times on the body's own clock.

    python tools/bare_video.py <run dir> <approved plan.json> <out dir>

Writes <out dir>/bare.mp4, bare_plan.json (the props) and transcript.md. The render is scripts/final.mjs's, in parts
joined by ffmpeg; it works in a temp folder of its own and removes it (Remotion leaves a copy of every input there).
It waits while a take or a Premiere job holds its lock, as the final does.
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.config import tool  # noqa: E402
from pipeline.edit.final_remotion import lock_wait  # noqa: E402
from pipeline.edit.plan import bridge_masks  # noqa: E402
from tools.plan_timeline import mmss  # noqa: E402

REMOTION = ROOT / "remotion"
PART_FRAMES = 2400                 # frames a render call, as final_remotion


def blurs_complete(run_dir, plan):
    """Every finding the run's privacy report blurs (David's decision, else the pattern's standing one, as the planner
    reads them; the manual entries such as the class password are in the report too) is a blur in the plan. An empty
    blur list passes a plan built before its report (Fable, R108), so the report itself is required."""
    rep_p, dec_p = run_dir / "privacy_report.json", run_dir / "privacy_decisions.json"
    if not rep_p.exists():
        raise SystemExit(f"no {rep_p}: nothing leaves the machine before its privacy report")
    decisions = json.loads(dec_p.read_text(encoding="utf-8")) if dec_p.exists() else {}
    want = {f["id"] for f in json.loads(rep_p.read_text(encoding="utf-8"))["findings"]
            if decisions.get(f["id"], f.get("decision")) == "blur" and "src_t0" in f}
    missing = want - {i for m in plan.get("privacy_masks") or [] for i in [m["id"]] + m.get("bridged", [])}
    if missing:
        raise SystemExit(f"the plan lacks {len(missing)} of the report's blurs ({sorted(missing)}): re-plan first")
    return len(want)


def bare_plan(plan):
    """The plan as the EditPass draws it with nothing of the edit's pointing: the camera held at the whole screen, no
    marks, no plan overlays or hold cards (R39), no burned-in captions. Everything else (the pieces, cursor, clicks,
    narration, blurs, corrections) as it is."""
    W, H = plan["width"], plan["height"]
    out = {**plan, "camera": [{"t": 0.0, "s": 1.0, "x": W / 2, "y": H / 2}], "overlays": [],
           "captions": {**plan["captions"], "burn": False},
           "segments": [{k: v for k, v in s.items() if k != "card"} for s in plan["segments"]],
           # the whole screen shows what the camera kept out of frame: the account name's gaps bridged (R127)
           "privacy_masks": bridge_masks(plan.get("privacy_masks") or [])}
    out.pop("marks", None)
    return out


def transcript(plan):
    rows = [f"# Transcript (times on the video's own clock, MM:SS.s)\n"]
    for n in plan["narration"]:
        rows.append(f"{mmss(n['start'])} to {mmss(n['start'] + n['length'])}  {n.get('display_text') or n['text']}")
    return "\n".join(rows) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("run_dir")
    ap.add_argument("plan")
    ap.add_argument("out_dir")
    a = ap.parse_args(argv)
    run_dir, out = Path(a.run_dir).resolve(), Path(a.out_dir).resolve()
    if (out / "bare.mp4").exists():
        raise SystemExit(f"{out / 'bare.mp4'} exists: never reuse a round's folder")
    out.mkdir(parents=True, exist_ok=True)
    plan = json.loads(Path(a.plan).read_text(encoding="utf-8"))
    n_blur = blurs_complete(run_dir, plan)
    props = out / "bare_plan.json"
    props.write_text(json.dumps(bare_plan(plan)), encoding="utf-8")
    (out / "transcript.md").write_text(transcript(plan), encoding="utf-8")
    lock_wait("the bare render")
    # in parts, as the final renders (scripts/final.mjs): one CLI render of the whole body lost the compositor
    # ("Request closed") at frames 566 and 833, on a busy machine and on a quiet one
    pdir = out / "parts"
    pdir.mkdir(exist_ok=True)
    n = plan["durationInFrames"]
    parts = [{"a": a0, "b": min(n, a0 + PART_FRAMES) - 1, "out": str(pdir / f"part_{i:02d}.mp4")}
             for i, a0 in enumerate(range(0, n, PART_FRAMES))]
    job = pdir / "parts.json"
    job.write_text(json.dumps({"parts": parts, "crf": 23, "concurrency": 6, "locks": [], "composition": "EditPass",
                               "muted": False}), encoding="utf-8")
    for attempt in range(3):                              # a part can fail on a busy machine (a font's delayRender
        subprocess.run([shutil.which("node") or "node", "scripts/final.mjs", str(props), str(run_dir), str(job)],
                       cwd=REMOTION, check=True)          # timing out); final.mjs skips the parts already made
        missing = [p["out"] for p in parts if not Path(p["out"]).exists()]
        if not missing:
            break
        print(f"{len(missing)} parts failed; again ({attempt + 1})", flush=True)
    else:
        raise SystemExit(f"parts still missing after 3 tries: {missing}")
    listing = pdir / "list.txt"
    listing.write_text("".join(f"file '{Path(p['out']).as_posix()}'\n" for p in parts), encoding="utf-8")
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(listing),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(out / "bare.mp4")], check=True)
    got = float(subprocess.run([tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(out / "bare.mp4")], capture_output=True, text=True, check=True).stdout)
    if abs(got - n / plan["fps"]) > 1.0:                  # a part left out of the join (round 1: 80 s of 672)
        (out / "bare.mp4").unlink()
        raise SystemExit(f"the join is {got:.1f} s, the plan {n / plan['fps']:.1f} s")
    shutil.rmtree(pdir, ignore_errors=True)
    print(f"{out / 'bare.mp4'}; {n_blur} blurs; {len(plan['narration'])} lines in transcript.md")


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    main()
