"""One round tool for every video (loop build 1, research/loop_speed/PLAN.md): the per-worker round.sh, final.sh,
stretch.sh, blind_prep.py and plan_try.py of research/tj1_05_stage2/{b,c,d}/ as one command, the video's names read
from exercises/<ex>/video.json. Same steps, timeouts, locks and floors as those scripts.

    python -X utf8 tools/video_round.py round <ex> <N> [--old-plan=<plan.json>|-] [--from=plan|layers]
                                              [--stop-after=precheck|linecheck] [--dry]
    python -X utf8 tools/video_round.py final <ex> <N> [--cap-min=90] [--dry]
    python -X utf8 tools/video_round.py span <ex> <N> --against=<final folder> [--cap-min=90] [--dry]
    python -X utf8 tools/video_round.py stretch <ex> open "<what>" <minutes> | rehearse [--to=<step>] [--fast] | take
                                              | close ["<what>"] [--steps=<step list>] [--dry]
    python -X utf8 tools/video_round.py blind-prep <ex> <N> [<final folder>] [--dry]
    python -X utf8 tools/video_round.py plan-try <ex> [--variant=<file.json>] [--set <step>.<key>=<json>]...
                                              [--pop <step>.<key>]... [--drop <step>]... [--t0=S --t1=S]
                                              [--out=<scratch folder>] [--no-precheck] [--no-named]
                                              [--frames=<frame store>]

stretch rehearse and take run the video's step list (<ex>/steps_full.json, or --steps: a copy fixed outside the
video's own folder). A list that names a `browser` (R113: "quicksight") is a browser take, `python -m pipeline.s1
--steps=<list> [--rehearse [--to=<step>] [--fast]]` in the pipeline's own Edge, refused (exit 5) when that Edge doesn't
answer on its CDP port; any other list is the Tableau Desktop take, `pipeline.desktop.take`. Either way the stretch
returns the take's exit code and prints the lines of its log that say how it ended (take_report). A browser take gets
twice the desktop take's time (TIMEOUTS). <ex> may be any folder holding a video.json (run, avatar) and a step list,
e.g. a work folder's copy of an existing video's list (the Quick Sight 2027 M jobs).

plan-try runs the planner and then the round's whole precheck on the plan in memory (R625, proposal A1: the same
function `tools/overlay_review.py precheck` runs), nothing written under runs/ or exercises/: every STOP the round's
precheck would raise is printed, wherever it falls. The named frames are cut once per (recording time, camera view)
into a store shared by the take's plan-tries (default <out's folder>/_plan_try_frames/<run>). Its exit: 0 no stop,
1 a stop, 2 a run file changed; a check that didn't run makes the last line UNCHECKED, never a pass (review A, F5.1).
What the precheck printed is in <out>/checks/precheck_try.log (F5.2). The redirect knows a run's folder by every
name (runs/<run> and the G: folder its junction points to: job L5, K4's proposal 7); a file new in the run's content
caches (audio/, holds/, marks_ocr/, appear/: frames and clips ffmpeg cut) is a note, never exit 2.

<ex> is the exercise folder's name (tj1_05d_scatterplot) or its path. video.json:
    {"run": "<run id>", "avatar": "avatar_<x>.json", "review": "research/reviews/<x>_round1", "voice": "<voice>",
     "owner": "<desktop and lock owner>", "label": "05-D", "title": "<the blind review's title>",
     "what": "<the blind review's 'what happens' text>", "work": "<round logs; default research/rounds/<ex>>",
     "ping": "<the phone-ping file the dispatcher watches; default research/tj1_05_stage2/PING.txt, one for all>"}

round_rN.json (in <work>): every step's command, exit and seconds, and every finding as {"kind", "rule", "tc", "step",
"what", "fix", "stop"} read from the checks' own JSON (the precheck's overlay_precheck.json with its lints and the card
rules' fixes, the line check's findings.json, stage 8's checks/findings.json, each overlay version's check JSON, the
final's checks.json), never from a log. `fix` is the edit where the check knows it (caption_over's free corner, a
card's box moved into title-safe), else null. `final` and `span` add their steps and findings to the same file.

A round's folders (layers_rN, overlays_review_rN, pip_review_rN, final_remotion_rN) move aside to
_failed_<folder>_<n> beside them before a rerun only on evidence that this tool's own last attempt at that round failed
or stopped (round_rN.json in <work> says so; from this process, whose working directory is the project root, never
inside them: GOTCHAS 05-C). Otherwise it refuses as round.sh did ("exists: never reuse a round's folder") and names the
next free round number: with no round file (a round run before this tool, or --work pointing elsewhere), a passed or
chained round, a last attempt still running, the render lock naming this run's round, or a final_remotion_rN / spans_rN
holding an MP4. --from=layers and --from=chain obey the same test. `final` and `span` move their folder only once the
render lock is held. --dry prints the commands and writes nothing (no round file, no log, no status line).
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:                     # build 4a: `pipeline` importable from any working directory (round_mp4,
    sys.path.insert(0, str(ROOT))                 # blind-prep: "No module named 'pipeline'", 05-A, 05-B)
from pipeline.edit import render_tmp  # noqa: E402  (R625: each step's Remotion temp folders swept after it)
from pipeline.edit import render_lock  # noqa: E402  (job F3: the render lock lent while Lambda renders, off by default)

PY = [sys.executable, "-X", "utf8"]
TEMP = r"~\AppData\Local\Temp"
TEMP_FLOOR_GB = 5                # R625 (proposal F, 04-C): free space on TEMP's drive (C:) under which round, final and
                                 # span stop before starting anything. 04-C's span render died at 0.26 GB (ENOSPC copying
                                 # its bundle); a round's line check and chain left about 1 GB a round, and the span went
                                 # through once the sweep had freed 6.1 GB (GOTCHAS 2026-11-17)
SWEEP_HINT = ("run `python -X utf8 research/tj2_04/sweep_temp.py --dry` to see the old aidv-render-* folders, then "
              "without --dry to remove them, and start again")
LOCK = ROOT / "runs" / "_remotion_render.lock"
OLD_LOCK = Path(TEMP) / "aidv_render.lock"
GIT_BASH = "C:/Program Files/Git/bin/bash.exe"
DEFAULT_PING = ROOT / "research" / "tj1_05_stage2" / "PING.txt"   # the one file the dispatcher watches (R485)
FINAL_RAM_GB = 6                 # final.sh: free RAM at least 6 GB before the render lock is taken and once taken
FINAL_RAM_GB_LAMBDA = 4          # 2026-11-12: a Lambda final renders its picture in AWS (R559); 06-C's r6 sat 26 min
                                 # under 6 GB (David's Chrome) with nothing local to render. The take's 4 GB holds.


def final_ram_gb():
    return FINAL_RAM_GB_LAMBDA if os.environ.get("AIDV_FINAL_LAMBDA") == "1" else FINAL_RAM_GB
TAKE_RAM_GB = 4                  # stretch.sh: 4 GB before a rehearsal or take
ROUND_DIRS = ("layers", "overlays_review", "pip_review", "final_remotion")
TIMEOUTS = {"plan": 900, "privacy": 900, "plan2": 900, "piplists": 300, "precheck": 1200, "linecheck": 2400,
            "layers": 900, "chain": 3600, "final": 3600, "span": 3600, "rehearse": 1200, "take": 1800,
            # a browser take (pipeline.s1): Section A's recorded 1,067 s and Athena's 945 s before their reports
            # (a Tableau take, about 300 s), so the stretch gives a browser take and its rehearsal twice the time
            "rehearse_browser": 2400, "take_browser": 3600}


# ------------------------------------------------------------------------------------------------------ video
class Video:
    def __init__(self, ex, work=None):
        p = Path(ex)
        cands = [p] if p.is_absolute() else [ROOT / "exercises" / p, ROOT / p]
        self.ex_dir = next((c for c in cands if (c / "video.json").exists()), cands[0]).resolve()
        vj = self.ex_dir / "video.json"
        if not vj.exists():
            raise SystemExit(f"no {vj}: write the video's names first (run, avatar, review, voice, owner, what)")
        self.v = json.loads(vj.read_text(encoding="utf-8"))
        for k in ("run", "avatar"):
            if not self.v.get(k):
                raise SystemExit(f"{vj}: no {k!r}")
        self.name = self.ex_dir.name
        self.run_id = self.v["run"]
        self.run = ROOT / "runs" / self.run_id
        self.avatar = self.ex_dir / self.v["avatar"]
        self.work = Path(work).resolve() if work else ROOT / self.v.get("work", f"research/rounds/{self.name}")
        self.ping = ROOT / self.v["ping"] if self.v.get("ping") else DEFAULT_PING
        self.owner = self.v.get("owner") or self.run_id.split("_")[0]
        self.label = self.v.get("label") or self.name

    def rel(self, p):
        try:
            return Path(p).resolve().relative_to(ROOT).as_posix()
        except ValueError:
            return str(p)


# ------------------------------------------------------------------------------------------------- round file
class RoundFile:
    """<work>/round_rN.json, written after every step so a stop loses nothing."""

    def __init__(self, video, n, dry=False):
        self.path = video.work / f"round_r{n}.json"
        self.status_path = video.work / f"round_r{n}.status"
        self.video, self.n, self.dry = video, n, dry      # dry: nothing written (the review's MUST-FIX 2)
        self.doc = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {
            "video": video.name, "run": video.run_id, "round": n, "attempts": []}

    def start(self, kind, args):
        self.doc["attempts"].append({"kind": kind, "args": args, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
                                     "steps": [], "findings": [], "status": "running", "moved_aside": [],
                                     "pid": os.getpid()})
        self.save()
        return self.doc["attempts"][-1]

    @property
    def cur(self):
        return self.doc["attempts"][-1]

    def say(self, msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        if self.dry:
            return
        self.video.work.mkdir(parents=True, exist_ok=True)
        with open(self.status_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")

    def save(self):
        if self.dry:
            return
        self.video.work.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.doc, indent=1, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    def end(self, status, why=None):
        self.cur["status"] = status
        self.cur["ended"] = time.strftime("%Y-%m-%d %H:%M:%S")
        if why:
            self.cur["why"] = why
        self.doc["status"] = status
        self.save()

    def real(self):
        """The attempts that ran (an attempt marked dry, from before build 1b, never counts)."""
        return [a for a in self.doc.get("attempts", []) if not a.get("dry") and not (a.get("args") or {}).get("dry")]

    def passed(self, for_final=False):
        """True once a round, final or span attempt passed. for_final: whether a full final of this round is refused.
        A passed span doesn't refuse it (R434: a passing span preview is the round's MP4, and the full final, made only
        before publishing, is the same round; build 2, the dispatcher's call on 1b's review finding 3)."""
        kinds = ("round", "final") if for_final else ("round", "final", "span")
        return any(a.get("status") == "passed" and a.get("kind") in kinds for a in self.real())

    def span_passed(self):
        return any(a.get("status") == "passed" and a.get("kind") == "span" for a in self.real())


def pid_alive(pid):
    """True while process pid runs (a Python one on Windows: a reused pid is some other program)."""
    if not pid:
        return False
    if os.name == "nt":
        try:
            out = subprocess.run(["tasklist", "/FI", f"PID eq {int(pid)}", "/NH", "/FO", "CSV"], capture_output=True,
                                 text=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError):
            return True                                  # can't tell: treat it as running (refuse)
        return any(f'"{int(pid)}"' in ln and "python" in ln.lower() for ln in out.splitlines())
    try:
        os.kill(int(pid), 0)
        return True
    except OSError:
        return False


def next_free(run, n):
    k = n + 1
    while any((Path(run) / f"{d}_r{k}").exists() for d in ROUND_DIRS + ("spans",)):
        k += 1
    return k


def lock_names(v, n):
    """The render lock's owner.txt text when it names this run's round n (`<run> <mode> r<n>`), else None."""
    o = LOCK / "owner.txt"
    if not o.exists():
        return None
    t = o.read_text(encoding="utf-8", errors="replace")
    return t if re.search(rf"{re.escape(v.run_id)} \w+ r{n}\b", t) else None


def may_reuse(v, rf, n, names):
    """None when round n's folders (names) may be moved aside or reused: this tool's own last attempt at the round
    failed or stopped (or ran in a process now gone). Else the refusal, as round.sh's ("exists: never reuse a round's
    folder"), naming the next free round."""
    R = v.run
    nxt = next_free(R, n)
    there = [f"{d}_r{n}" for d in names if (R / f"{d}_r{n}").exists()]
    tell = lambda why: (f"exists: never reuse a round's folder: {why}; run round {nxt} instead "
                        f"(tools/video_round.py round {v.name} {nxt})")
    atts = rf.real()
    last = atts[-1] if atts else None
    if last and last.get("status") == "running" and (not last.get("pid") or pid_alive(last["pid"])):
        return tell(f"round {n}'s last attempt ({last.get('kind')}, started {last.get('started')}, pid "
                    f"{last.get('pid')}) is still running")
    if lock_names(v, n):
        return tell(f"the render lock {v.rel(LOCK)} names {v.run_id} round {n}")
    for_final = tuple(names) == ("final_remotion",)
    for d in ("final_remotion", "spans"):                 # before `there`: a span on a round whose final holds an MP4
        if d == "spans" and for_final and rf.span_passed():
            continue                                      # R434: the full final after this tool's passed span
        f = R / f"{d}_r{n}"
        if f.is_dir() and any(f.glob("*.mp4")) and not (for_final and d == "final_remotion" and chunk_black_final(f)):
            return tell(f"{d}_r{n} holds an MP4")
    if (tuple(names) == tuple(ROUND_DIRS) and last and last.get("status") == "failed"
            and last.get("kind") in ("final", "span") and last.get("why") in ("lock", "ram")):
        return (f"refused: round {n}'s last attempt was a {last['kind']} that failed on {last['why']!r} before "
                f"rendering; its layers, overlays and pip are good: rerun tools/video_round.py {last['kind']} "
                f"{v.name} {n}, not round {n}")
    if not there:
        return None
    if not last:
        return tell(f"{', '.join(there)} in {v.rel(R)}, and no {v.rel(rf.path)} says this tool's last attempt at "
                    f"round {n} failed (a round run before this tool, or --work pointing elsewhere)")
    if rf.passed(for_final=for_final):
        return tell(f"round {n} passed")
    st = last.get("status")
    if for_final and st == "passed" and last.get("kind") == "span":
        return None                                       # a failed final's empty folder, then a passed span
    if st in ("failed", "stopped") or st == "running":   # running here: its process is gone
        return None
    return tell(f"round {n}'s last attempt ended {st!r}, not failed")


def chunk_black_final(folder):
    """Build 4a: why a final folder may be rendered into again, or None: its MP4's only stop is R558's black on a
    Lambda chunk boundary (its own checks_remotion.json and render.json; r558.lambda_chunk_black). 05-A r2's frame 1525
    was moved aside by hand (final_remotion_r2_x_lambda_black); final_remotion now renders such a final once more
    itself, and a folder left so (that second render's frame too, or a build from before) is moved aside, not refused."""
    folder = Path(folder)
    try:
        chk = json.loads((folder / "checks_remotion.json").read_text(encoding="utf-8"))
        info = json.loads((folder / "render.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if info.get("lambda_rerender"):     # Fable 4a finding 3: already rendered twice; a black that stays is the picture's
        return None
    from pipeline.edit import r558
    return r558.lambda_chunk_black(chk, info)


def run_step(rf, name, cmd, log, timeout=None, env=None, dry=False):
    """One step: its command under a timeout, its output to log; the step's exit and seconds into the round file."""
    t = timeout or TIMEOUTS.get(name, 900)
    rec = {"step": name, "cmd": [str(c) for c in cmd], "log": rf.video.rel(log), "timeout": t,
           "started_ts": time.time()}
    if dry:
        print("DRY", name, " ".join(rec["cmd"]))
        rec.update(exit=0, seconds=0, dry=True)
        rf.cur["steps"].append(rec)
        return 0
    log.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    sc = step_scope()
    e = dict(os.environ, TEMP=TEMP, TMP=TEMP, **(env or {}))
    e[render_tmp.SCOPE_ENV] = sc                          # R625: the step's Remotion temp roots carry its scope
    try:
        with open(log, "w", encoding="utf-8", errors="replace") as f:
            rc = run_tree([str(c) for c in cmd], t, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env=e)
    finally:
        swept = sweep_step(rf, sc)
    rec.update(exit=rc, seconds=round(time.time() - t0, 1))
    if swept:
        rec["temp_swept"] = swept
    rf.cur["steps"].append(rec)
    rf.save()
    rf.say(f"{name} exit {rc} ({rec['seconds']:.0f} s)")
    return rc


_STEP_N = [0]


def step_scope():
    """R625 (proposal F): a scope of this process's own for one step's Remotion temp roots (pipeline.edit.render_tmp):
    v<pid>s<k>, k counting the steps this process ran. No other running process can make a root of it."""
    _STEP_N[0] += 1
    return f"v{os.getpid()}s{_STEP_N[0]}"


def sweep_step(rf, scope):
    """R625: the roots of the step's scope still in TEMP once its process tree has ended (a child killed at its
    timeout runs no `finally`; a held file outlasted its own retries), removed. Returns how many went; a fault here
    is said, never raised (it never decides the step)."""
    try:
        gone, left = render_tmp.sweep(scope, parent=TEMP, say=rf.say)
    except Exception as e:                                # noqa: BLE001
        rf.say(f"temp sweep of aidv-render-{scope}-*: {e}")
        return 0
    if gone:
        rf.say(f"removed {len(gone)} temp folder(s) the step left in TEMP (aidv-render-{scope}-*)")
    return len(gone)


def kill_tree(pid):
    """The process and every child it started (a final's node and ffmpeg workers too)."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=60)
    else:
        try:
            os.killpg(os.getpgid(pid), signal.SIGKILL)
        except OSError:
            pass


def run_tree(cmd, timeout, **kw):
    """subprocess.run with a timeout that kills the whole process tree, not only the direct child (timeout(1) and
    subprocess.run(timeout=) leave the grandchildren running); 124 on a timeout, as timeout(1)."""
    if os.name != "nt":
        kw["start_new_session"] = True
    p = subprocess.Popen(cmd, **kw)
    try:
        return p.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_tree(p.pid)
        try:
            p.wait(timeout=30)
        except subprocess.TimeoutExpired:
            p.kill()
        return 124


# ----------------------------------------------------------------------------------------------- findings
_RULE = re.compile(r"\b(R\d{1,3}|[A-Z]\d{1,2})\b")
_TC = re.compile(r"\b\d{2}:\d{2}:\d{2}:\d{2}\b")


def _f(kind, rule, tc, step, what, fix=None, stop=True, src=None):
    return {"kind": kind, "rule": rule, "tc": tc, "step": step, "what": what, "fix": fix, "stop": stop, "src": src}


def from_text(kind, text, stop, src):
    """A finding from a check's own JSON that holds only its words (the precheck's stops): rule and tc read off them."""
    m, t = _RULE.search(text), _TC.search(text)
    st = re.search(r"\b(p\d+\.\d+[a-z]?)\b", text)
    return _f(kind, m.group(1) if m else None, t.group(0) if t else None, st.group(1) if st else None,
              text.strip(), None, stop, src)


def caption_fix(f):
    """caption_over (R521): the step's caption to the free corner the check names."""
    free = f.get("free")
    if not free or not f.get("step"):
        return None
    return {"file": "make_steps.py", "step": f["step"], "caption": {"corner": free}}


def check_finding(f, src, kind=None, stop=False):
    """A finding as pipeline.edit.checks writes it ({check, rule, t, tc, what, step, ...}). Its file holds no verdict
    per finding, so `stop` is the caller's: the step's own (the line check never stops a round; a final's stop is its
    exit), never guessed from the rule's words."""
    rule = f.get("rule") or ""
    fix = caption_fix(f) if f.get("check") == "caption_over" else None
    return _f(kind or f.get("check") or "check", rule.split()[0] if rule else None, f.get("tc"), f.get("step"),
              f.get("what") or f.get("text"), fix, stop, src)


def title_safe_fix(key, problem, card_layer, width=1920, height=1080, safe_x=96, safe_y=54):
    """`check`'s G15 title-safe problem on a version's drawn extent: the card's box moved by its overhang."""
    m = re.search(r"\((\d+), (\d+), (\d+), (\d+)\)", problem)
    b = (card_layer or {}).get("box")
    if not m or not isinstance(b, dict):
        return None
    x0, y0, x1, y1 = map(int, m.groups())
    dx = max(0, safe_x - x0) - max(0, x1 - (width - safe_x))
    dy = max(0, safe_y - y0) - max(0, y1 - (height - safe_y))
    if not dx and not dy:
        return None
    return {"file": "make_overlays.py", "id": card_layer["id"], "box": dict(b, x=b["x"] + dx, y=b["y"] + dy),
            "was": b}


def collect(video, n, steps_done):
    """Every finding the round's checks wrote as JSON during this attempt, in the round file's shape. steps_done: the
    attempt's step records ({"step", "started_ts", "exit"}; bare names count as started now). A file older than its
    step's start is stale (the step died before writing it): skipped, and noted as a `stale` finding. Stops are the
    checks' own verdicts: the precheck's stops and its lints' own `stop`, an overlay version's `check` status "fail",
    a final's exit; the line check's findings (and the measured checks it runs) are listed, never stops (round.sh went
    on past the line check). Each finding once."""
    R, out = video.run, []
    J = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    recs = {}
    for s in steps_done:
        r = s if isinstance(s, dict) else {"step": s, "started_ts": None}
        recs[r["step"]] = r
    since = lambda name: recs[name].get("started_ts")

    def fresh(p, name):
        p = Path(p)
        if name not in recs or not p.exists():
            return False
        t0 = since(name)
        if t0 is None or p.stat().st_mtime >= t0 - 0.5:
            return True
        out.append(_f("stale", None, None, None, f"{video.rel(p)} was written before {name} started this attempt "
                      f"({time.strftime('%H:%M:%S', time.localtime(p.stat().st_mtime))}): skipped, not this "
                      "attempt's findings", None, False, video.rel(p)))
        return False
    pre = R / "checks" / "overlay_precheck.json"
    if fresh(pre, "precheck"):
        d = J(pre)
        lint_lines = set()
        for f in d.get("lints") or []:
            out.append(dict(f, stop=f.get("stop", True), src=video.rel(pre)))
            lint_lines.add(f["what"])
        for f in d.get("fixes") or []:
            out.append(dict(f, stop=False, src=video.rel(pre)))
        for s in d.get("stops") or []:
            if s["step"] == "lint" and any(w in s["text"] for w in lint_lines):
                continue
            out.append(from_text(f"precheck_{s['step']}", s["text"], True, video.rel(pre)))
        for s in d.get("listed") or []:
            if s.startswith("fixed by rule") or any(w in s for w in lint_lines):   # the fixes and lints above
                continue
            out.append(from_text("precheck_listed", s, False, video.rel(pre)))
    ck = R / "checks" / "findings.json"
    measured = []
    if fresh(ck, "linecheck"):
        measured = J(ck)
        out += [check_finding(f, video.rel(ck)) for f in measured]
    said = [f"{f.get('rule')}: {f.get('what')}" for f in measured]
    lc = R / "linecheck" / "findings.json"
    if fresh(lc, "linecheck"):
        for f in J(lc):
            text = f.get("text") or f.get("what") or ""
            if any(text.startswith(w) for w in said):    # a measured check's, collected above
                continue
            out.append(_f("linecheck", f.get("rule"), None if f.get("t") is None else _tc(f["t"]),
                          None, text, None, False, video.rel(lc)))
    ov = R / f"overlays_review_r{n}"
    if "chain" in recs and (ov / "checks").is_dir():
        cards = {}
        for c in (ov / "cards").glob("*.json"):
            try:
                cards[c.stem] = J(c)["layer"]
            except (KeyError, ValueError):
                pass
        for c in sorted((ov / "checks").glob("*.json")):
            if not fresh(c, "chain"):
                continue
            try:
                d = J(c)
            except ValueError:
                continue
            if not isinstance(d, dict) or d.get("status") != "fail":
                continue
            key = d.get("key") or c.stem
            for p in d.get("problems") or []:
                fix = title_safe_fix(key, p, cards.get(key.split(".")[0])) if "title-safe" in p else None
                out.append(from_text("overlay_check", f"{key}: {p}", True, video.rel(c)) | {"fix": fix})
    mode = "span" if "span" in recs else "final"
    fin = R / (f"spans_r{n}" if mode == "span" else f"final_remotion_r{n}") / "checks.json"
    if fresh(fin, mode):                                  # its stills' findings: listed (the exit is the verdict)
        out += [check_finding(f, video.rel(fin), "final_check") for f in J(fin).get("findings") or []]
    gate = R / f"final_remotion_r{n}" / "audio_gate.json"   # speed build (b), Fable A5: why a final stopped early
    if mode == "final" and gate.exists() and recs.get(mode, {}).get("exit") not in (None, 0):
        try:
            g = json.loads(gate.read_text(encoding="utf-8"))
        except ValueError:
            g = {}
        if g.get("ok") is False:
            out += [_f("audio_gate", None, None, None, f"stopped before the picture: {s}", None, True, video.rel(gate))
                    for s in g.get("stops") or []]
    if mode in recs and recs[mode].get("exit") not in (None, 0):
        out.append(_f("final_exit", None, None, None, f"{mode} exit {recs[mode]['exit']}: its mix, scan or privacy "
                      f"check failed, or it stopped (log {recs[mode].get('log')})", None, True, recs[mode].get("log")))
    return out


def _tc(t, fps=30):
    f = round(t * fps)
    return f"{f // (fps * 3600):02d}:{f // (fps * 60) % 60:02d}:{f // fps % 60:02d}:{f % fps:02d}"


# ----------------------------------------------------------------------------------------- move a round aside
def move_aside(run, n, why, names=ROUND_DIRS, retries=3, wait_s=5, say=print, on_move=None):
    """Each of the round's folders that exists moves to _failed_<name>_r<N>_<k> beside it (k the next free number),
    a _why.txt inside naming the step that failed. Run from the project root (os.getcwd() never inside them, GOTCHAS
    05-C). A folder another process holds (a shell's cwd inside it) is retried, then named in the error. on_move(rec)
    is called after each move, so the round file records it before the next one is tried."""
    run = Path(run)
    if Path.cwd().resolve().is_relative_to(run.resolve()):
        os.chdir(ROOT)
    moved = []
    for base in names:
        src = run / f"{base}_r{n}"
        if not src.exists():
            continue
        k = 1
        while (run / f"_failed_{base}_r{n}_{k}").exists():
            k += 1
        dst = run / f"_failed_{base}_r{n}_{k}"
        for i in range(retries):
            try:
                os.rename(src, dst)
                break
            except OSError as e:
                if i == retries - 1:
                    raise SystemExit(f"{src} can't move aside ({e}): a shell or program has its working directory "
                                     "or a file open inside it (GOTCHAS 05-C); cd out of it, close it, and rerun")
                time.sleep(wait_s)
        (dst / "_why.txt").write_text(f"moved aside {time.strftime('%Y-%m-%d %H:%M:%S')} by tools/video_round.py: "
                                      f"{why}\n", encoding="utf-8")
        moved.append({"from": src.name, "to": dst.name})
        if on_move:
            on_move(moved[-1])
        say(f"{src.name} -> {dst.name} (moved aside: {why})")
    return moved


# ------------------------------------------------------------------------------------------------------ round
def cmd_round(a):
    v = Video(a.ex, a.work)
    n = a.n
    rf = RoundFile(v, n, dry=a.dry)
    if rf.passed():
        raise SystemExit(f"{rf.path}: round {n} passed; a new round is r{next_free(v.run, n)}")
    refuse = may_reuse(v, rf, n, ROUND_DIRS)              # --from=layers and --from=chain too
    if refuse:
        raise SystemExit(refuse)
    real = rf.real()
    last = real[-1] if real else None
    R, EX = v.run, v.ex_dir
    if a.from_ == "chain" and not (R / f"layers_r{n}").exists():
        raise SystemExit(f"--from=chain needs {R}/layers_r{n}")
    chain_aside = ()
    if a.from_ == "chain":                                # R625 (04-D): a failed chain's own folders go aside
        chain_aside, why_not = chain_leftovers(v, rf, n)
        if why_not:
            raise SystemExit(why_not)
    disk = disk_floor(rf, f"round {n}", a.dry)            # R625 (04-C): C: under the floor stops before anything
    rf.start("round", vars(a))
    L = v.work / f"logs_r{n}"
    rf.say(f"start {v.run_id} r{n}; {disk}")
    if chain_aside and a.dry:
        print("(dry) would move aside:", ", ".join(f"{d}_r{n}" for d in chain_aside))
    elif chain_aside:
        moved_aside(rf, R, n, f"r{n}'s chain of {last['started']} failed; --from=chain makes them again", chain_aside)
    if a.from_ == "plan":
        there = [d for d in ROUND_DIRS if (R / f"{d}_r{n}").exists()]
        if there and a.dry:
            print("(dry) would move aside:", ", ".join(f"{d}_r{n}" for d in there))
        elif there:
            why = f"r{n}'s attempt of {last['started']} ({last.get('status')}, at {last.get('why') or '?'})"
            moved_aside(rf, R, n, why, ROUND_DIRS)
    done, steps = [], []
    rel_r, rel_ex = v.rel(R), v.rel(EX)
    if a.from_ == "plan":
        steps += [("plan", PY + ["-m", "pipeline.edit.plan", rel_r, f"{rel_ex}/steps_full.json"]),
                  ("privacy", PY + ["-m", "pipeline.privacy.report", rel_r]),
                  ("plan2", PY + ["-m", "pipeline.edit.plan", rel_r, f"{rel_ex}/steps_full.json"]),
                  ("piplists", PY + ["tools/pip_lists.py", rel_r, rel_ex, f"--approved=overlays_review_r{n}"]),
                  ("precheck", PY + ["tools/overlay_review.py", "precheck", rel_r, f"{rel_ex}/overlays_review.json",
                                     f"--avatar={v.rel(v.avatar)}"]),
                  ("linecheck", PY + ["-m", "pipeline.edit.linecheck", rel_r])]
    if a.from_ in ("plan", "layers"):
        steps += [("layers", PY + ["-m", "pipeline.edit.premiere", rel_r, f"--out={(R / f'layers_r{n}').as_posix()}"])]
    bash = GIT_BASH if Path(GIT_BASH).exists() else "bash"   # never WSL's bash.exe
    steps += [("chain", [bash, "tools/rebuild/chain_remotion.sh", rel_r, rel_ex, v.rel(v.avatar), f"layers_r{n}",
                         a.old_plan, f"final_remotion_r{n}"])]
    for name, cmd in steps:
        env = {"NO_FINAL": "1", "OR": f"overlays_review_r{n}", "PIP": f"pip_review_r{n}"} if name == "chain" else None
        if name == "chain":
            os.environ.pop("FROM", None)                  # round.sh: env -u FROM
        rc = run_step(rf, name, cmd, L / f"{name}.log", env=env, dry=a.dry)
        done.append(name)
        if not a.dry:                                     # a dry run read nothing: its files would be stale
            rf.cur["findings"] = collect(v, n, rf.cur["steps"])
            rf.save()
        if rc != 0 and name != "linecheck":               # round.sh goes on past a failed line check
            stops = [f for f in rf.cur["findings"] if f.get("stop")]
            rf.say(f"STOP at {name}" + (f": {len(stops)} stop(s) in round_r{n}.json" if stops else ""))
            rf.end("failed", name)
            return 1
        if name == "precheck" and a.stop_after == "precheck":
            rf.say("stopped after the precheck (--stop-after)")
            rf.end("stopped", "after precheck")
            return 0
        if name == "linecheck" and a.stop_after == "linecheck":
            rf.say("stopped after the line check (--stop-after)")
            rf.end("stopped", "after linecheck")
            return 0
    rf.say("chained: ready for `final`")
    rf.end("chained")
    return 0


def moved_aside(rf, run, n, why, names):
    """move_aside with each move written to the round file as it happens; a move that fails ends the attempt
    failed (the round half moved is on record) and stops."""
    def rec(m):
        rf.cur["moved_aside"].append(m)
        rf.save()
    try:
        move_aside(run, n, why, names=names, say=rf.say, on_move=rec)
    except SystemExit as e:
        rf.end("failed", f"move aside: {e}")
        raise


CHAIN_DIRS = ("overlays_review", "pip_review")   # what the chain makes (chain_remotion.sh's OR and PIP): never layers_rN
                                                 # (the chain reads it) nor final_remotion_rN (the chain runs NO_FINAL)
CHAIN_SLACK_S = 60               # a folder counts as the failed chain's when it was made inside that step's run, give or
                                 # take this (the step's clock is read before the child starts and after it ends)


def birth(p):
    """When a folder was made (st_birthtime where the system keeps it; Windows' st_ctime is its creation time)."""
    st = Path(p).stat()
    return getattr(st, "st_birthtime", st.st_ctime)


def chain_leftovers(v, rf, n):
    """R625 (proposal F, 04-D): with --from=chain, the folders of CHAIN_DIRS that round n's failed chain left, which
    chain_remotion.sh would refuse ("exists: never reuse a round's folder"). Returns (names to move aside, None), or
    ((), None) when none is there, or ((), why) to refuse. They move only on this evidence: the round file's last
    attempt is this tool's own round, ended failed at its chain step, and each folder was made while a chain step ran
    in that attempt or in the failed-at-the-chain attempts straight before it (04-D's try 3 came after a try that the
    leftovers had refused in 0.2 s). Anything else (no round file, a failure in another step, a folder made outside
    those chains) is refused, every folder left where it is."""
    R = v.run
    there = [d for d in CHAIN_DIRS if (R / f"{d}_r{n}").exists()]
    if not there:
        return (), None
    names = ", ".join(f"{d}_r{n}" for d in there)
    tell = lambda why: (f"--from=chain: {names} left where they are: {why}. The chain would refuse them (\"exists: "
                        f"never reuse a round's folder\"): rerun with --from=layers or --from=plan, or round "
                        f"{next_free(R, n)}")
    atts = rf.real()
    last = atts[-1] if atts else None
    if not last:
        return (), tell(f"no {v.rel(rf.path)} says this tool's last attempt at round {n} failed at its chain")
    chain_failed = lambda x: x.get("kind") == "round" and x.get("status") == "failed" and x.get("why") == "chain"
    if not chain_failed(last):
        return (), tell(f"round {n}'s last attempt ({last.get('kind')}, {last.get('status')}, at "
                        f"{last.get('why') or '?'}) is not a failed chain")
    windows = []                                          # (start, seconds) of each failed chain step, newest first
    for x in reversed(atts):
        if not chain_failed(x):
            break
        for s in x.get("steps") or []:
            if s.get("step") == "chain" and s.get("exit") not in (0, None) and s.get("started_ts") is not None:
                windows.append((s["started_ts"], s.get("seconds") or 0))
    if not windows:
        return (), tell("its round file has no record of the chain step's exit and start")
    for d in there:
        b = birth(R / f"{d}_r{n}")
        if not any(t - CHAIN_SLACK_S <= b <= t + secs + CHAIN_SLACK_S for t, secs in windows):
            t, secs = windows[0]
            return (), tell(f"{d}_r{n} was made at {time.strftime('%H:%M:%S', time.localtime(b))}, not while a "
                            f"failed chain ran (the last from {time.strftime('%H:%M:%S', time.localtime(t))}, "
                            f"{secs:.0f} s)")
    return tuple(there), None


def disk_free(path):
    """Free GB on path's drive."""
    return shutil.disk_usage(path).free / 2**30


def disk_floor(rf, what, dry=False):
    """R625 (proposal F, 04-C): the free space on the project's drive and on TEMP's (C:), as a line for the status;
    under TEMP_FLOOR_GB on C: it stops what was about to start, before anything is started, locked or written in the
    round file (SystemExit naming research/tj2_04/sweep_temp.py). The project's drive stays a figure only, as before.
    A dry run says it would stop and goes on."""
    d, c = disk_free(ROOT), disk_free(TEMP)
    drive = Path(TEMP).drive or "C:"
    line = f"disk {int(d)} GB free, {drive} {c:.1f} GB free"
    if c >= TEMP_FLOOR_GB:
        return line
    low = f"{drive} has {c:.1f} GB free (under {TEMP_FLOOR_GB} GB): {what} not started; {SWEEP_HINT}"
    if dry:
        print(f"(dry) would stop: {low}")
        return line
    rf.say(f"STOP before {what}: {low}")
    raise SystemExit(low)


# ------------------------------------------------------------------------------------------------- final, span
def free_gb():
    """Available memory in GB: psutil's available (standby cache counted, as the renders can use it). 2026-11-24: the
    old Win32 FreePhysicalMemory leaves the cache out and dips under the floor as a render ends, so a waiter reading
    it lost every handover to one reading psutil (N02 waited 85 min). FreePhysicalMemory only without psutil."""
    try:
        import psutil
        return int(psutil.virtual_memory().available // (1 << 30))
    except Exception:
        pass
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "[math]::Floor((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1MB)"],
                             capture_output=True, text=True, timeout=60).stdout
        return int(re.sub(r"\D", "", out) or 0)
    except (OSError, subprocess.SubprocessError):
        return 0


def take_lock(v, what, cap_min, say, free=free_gb, sleep=time.sleep, now=time.time):
    """final.sh's lock: the old TEMP lock gone, free RAM at least FINAL_RAM_GB, then runs/_remotion_render.lock made
    (a folder holding owner.txt). Returns the minutes waited, or None at the cap."""
    t0 = now()
    end = t0 + cap_min * 60
    while True:
        if not OLD_LOCK.exists() and free() >= final_ram_gb():
            try:
                LOCK.mkdir()
                break
            except FileExistsError:
                pass
        if now() >= end:
            return None
        sleep(10)
    (LOCK / "owner.txt").write_text(f"owner: {v.owner} ({v.label}, tools/video_round.py, headless)\nwhat: {what}\n"
                                    f"start: {time.strftime('%H:%M')}\n", encoding="utf-8")
    return (now() - t0) / 60


def release_lock(token=None):
    """Remove the render lock; returns what happened, for the log. With a token (job F3's AIDV_LAMBDA_LOCK_LIGHT=1),
    only when owner.txt still carries it: a final that died while it had lent the lock never removes another job's."""
    if token:
        if render_lock.release(token, lock=LOCK):
            return "released"
        if render_lock.holds(token, lock=LOCK):
            return f"NOT removed ({LOCK} still carries this final's token: a handle held open on it; remove it by hand)"
        return "left alone (not this final's now: lent while Lambda rendered and taken by another job, or gone)"
    shutil.rmtree(LOCK, ignore_errors=True)
    return "released"


def light_lock(mode):
    """Job F3: True when this final may lend the render lock while Lambda renders its picture: a full final on
    Lambda (AIDV_FINAL_LAMBDA=1) with AIDV_LAMBDA_LOCK_LIGHT=1. Span renders keep the lock whole."""
    return mode == "final" and os.environ.get("AIDV_FINAL_LAMBDA") == "1" and render_lock.light_on()


def cmd_final(a, mode="final"):
    v = Video(a.ex, a.work)
    n = a.n
    rf = RoundFile(v, n, dry=a.dry)
    if rf.passed(for_final=(mode == "final")):
        raise SystemExit(f"{rf.path}: round {n} passed already; a new round is r{next_free(v.run, n)}")
    R = v.run
    out_dir = "final_remotion" if mode == "final" else "spans"
    refuse = may_reuse(v, rf, n, (out_dir,))
    if refuse:
        raise SystemExit(refuse)
    disk = disk_floor(rf, f"{mode} r{n}", a.dry)          # R625 (04-C): before the lock, before anything is started
    rf.start(mode, vars(a))
    L = v.work / f"logs_r{n}"
    rf.say(f"{disk}; waiting for the render lock (cap {a.cap_min} min)")
    token = None
    if a.dry:
        waited = 0
    else:
        waited = take_lock(v, f"{v.run_id} {mode} r{n}", a.cap_min, rf.say)
        if waited is None:
            rf.say("render lock: cap hit, not taken")
            rf.end("failed", "lock")
            return 1
    how = "released"
    try:
        if not a.dry and light_lock(mode):                # job F3: the lock this final holds, marked as its own
            try:                                          # (inside the try: a failed write still frees the lock)
                token = render_lock.new_token()
                render_lock.stamp(token, lock=LOCK)
            except OSError as e:
                rf.say(f"render lock: its token not written ({e}): held whole, not lent")
                token = None
        held = R / f"{out_dir}_r{n}"
        black = mode == "final" and held.is_dir() and chunk_black_final(held)
        if held.is_dir() and any(held.glob("*.mp4")) and not black:   # made while this waited for the lock (1b
            rf.say(f"{out_dir}_r{n} holds an MP4 now the lock is held: another process finished it; refused")   # #1)
            rf.end("failed", "exists")
            return 1
        if (R / f"{out_dir}_r{n}").exists():              # a failed attempt's: moved only now, the lock held
            if a.dry:
                print(f"(dry) would move aside: {out_dir}_r{n}")
            else:
                moved_aside(rf, R, n, f"a {mode} rerun" + (f" ({black})" if black else ""), (out_dir,))
        need = final_ram_gb()
        f = free_gb() if not a.dry else need
        rf.say(f"render lock taken after {waited:.0f} min; free RAM {f} GB")
        if f < need:
            rf.say(f"free RAM under {need} GB once taken: given back, no render")
            rf.end("failed", "ram")
            return 3
        common = [v.rel(R), v.rel(v.avatar), f"{v.rel(R)}/overlays_review_r{n}", f"--pip=pip_review_r{n}", "--still"]
        if mode == "span":
            cmd = PY + ["-m", "pipeline.edit.span_render"] + common + [f"--against={a.against}", f"--out=spans_r{n}"]
        else:
            cmd = PY + ["-m", "pipeline.edit.final_remotion"] + common + [f"--out=final_remotion_r{n}"] \
                + (["--lambda"] if os.environ.get("AIDV_FINAL_LAMBDA") == "1" else [])   # R559, opt-in
        light = {"env": {render_lock.TOKEN_ENV: token},   # job F3: final_remotion lends the lock while Lambda
                 "timeout": TIMEOUTS[mode] + render_lock.RETAKE_CAP_S} if token else {}   # renders, takes it back
        if token:
            rf.say("render lock: lent while Lambda renders the picture (AIDV_LAMBDA_LOCK_LIGHT=1), taken back after")
        rc = run_step(rf, mode, cmd, L / f"{mode}.log", dry=a.dry, **light)
        if mode == "span" and not a.dry:                  # R108 review A, F4.2: a crash after its verdict
            rc = span_exit_rc(rf, R / f"spans_r{n}", rc)
    finally:
        if not a.dry:
            how = release_lock(token)
    rf.say(f"render lock {how}; {mode} exit {rc}")
    if not a.dry:
        rf.cur["findings"] = collect(v, n, [x for x in rf.cur["steps"] if x["step"] == mode])
    rf.end("passed" if rc == 0 else "failed", None if rc == 0 else mode)
    return 0 if rc == 0 else 1


VERDICT_SLACK_S = 2    # span_exit_rc: a file's time can trail time.time() by a clock tick (about 16 ms on Windows);
                       # 2 s is far under any span step's length (minutes), so an older attempt's verdict never counts


def span_exit_rc(rf, folder, rc):
    """R108 review A (F4.2; 04-D's span r2, 2026-11-18 00:50: SPANS PASS written, then exit 3221226505 at the
    interpreter's exit): a span render that ended with a code other than 0 or 1 is judged by its own verdict when
    it wrote spans_verdict.json during this step (the file newer than the step's start): 0 when the verdict passed,
    else 1, as span_render's own exit would have been. The step's record keeps the real code ("exit_raw") and the
    verdict; the status says it. Any other case (no verdict, an older one, one that can't be read) keeps the code."""
    if rc in (0, 1):
        return rc
    rec = rf.cur["steps"][-1] if rf.cur.get("steps") else {}
    vp = Path(folder) / "spans_verdict.json"
    try:
        if not vp.exists() or vp.stat().st_mtime < rec.get("started_ts", time.time()) - VERDICT_SLACK_S:
            return rc
        v = json.loads(vp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return rc
    if not isinstance(v, dict) or "ok" not in v:
        return rc
    got = 0 if v.get("ok") else 1
    rec.update(exit_raw=rc, exit=got, verdict=v.get("verdict"))
    rf.save()
    rf.say(f"span exit {rc} after its verdict ({v.get('verdict')}, written in this step): taken as exit {got}")
    return got


# --------------------------------------------------------------------------------------------------- stretch
def gpu_quiet(cap_s, under=25, hold_s=30, sleep=time.sleep):
    """stretch.sh's quiet(): True once the GPU has been under `under`% for hold_s in a row, False at the cap."""
    end, since = time.time() + cap_s, None
    while True:
        try:
            out = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=30).stdout.split()
            u = int(out[0]) if out else None
        except (OSError, subprocess.SubprocessError, ValueError):
            u = None
        now = time.time()
        if u is not None and u < under:
            since = since or now
            if now - since >= hold_s:
                return True
        else:
            since = None
        if now >= end:
            return False
        sleep(2)


def wait_mem(need_gb, cap_min, sleep=time.sleep):
    """waitmem.sh: free RAM over need_gb for 60 s in a row (polled every 10 s), cap cap_min minutes."""
    end, since = time.time() + cap_min * 60, None
    while True:
        f, now = free_gb(), time.time()
        if f >= need_gb:
            since = since or now
            if now - since >= 60:
                return True
        else:
            since = None
        if now >= end:
            return False
        sleep(10)


class StretchRefused(Exception):
    """The stretch's own refusal of what it was asked (a step list that isn't there or can't be read, a browser
    pipeline.config doesn't know, --fast where it can't go): nothing ran. cmd_stretch prints `EXIT <why>` and
    returns 6, so a caller never takes it for a take that ran and failed (exit 1)."""


TAKE_LOCK = Path(os.environ.get("TEMP", ".")) / "aidv_take.lock"   # pipeline.s1.TakeLock.PATH (not imported: heavy)


def step_list(v, steps=None):
    """The step list a stretch's rehearsal or take runs, as (the path the take module is given, "browser" or
    "desktop", the browser profile's name or None). The list is the exercise folder's steps_full.json, or --steps
    (a copy fixed outside the video's own folder: an absolute path, or one under the project root, the exercise
    folder or exercises/). It is a browser take (pipeline.s1) when the list names a `browser` (R113: "quicksight")
    and has no `desktop` block; anything else, a folder with no step list yet included, is the Tableau Desktop take
    as before. Both take modules read a path under exercises/; any other is given whole."""
    if steps:
        p = Path(steps)
        if not p.is_absolute():
            p = next((c for c in (ROOT / p, v.ex_dir / p, ROOT / "exercises" / p) if c.is_file()), ROOT / p)
        if not p.is_file():
            raise StretchRefused(f"no step list {steps} (looked under the project root, {v.rel(v.ex_dir)} and "
                                 "exercises/)")
    else:
        p = v.ex_dir / "steps_full.json"
        if not p.is_file():
            return f"{v.name}/steps_full.json", "desktop", None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise StretchRefused(f"no step list: {v.rel(p)} can't be read as one ({type(e).__name__})")
    try:
        arg = p.resolve().relative_to((ROOT / "exercises").resolve()).as_posix()
    except ValueError:
        arg = p.resolve().as_posix()
    if "/" not in arg:                                    # a bare name is the dashboard exercise's to pipeline.s1
        arg = p.resolve().as_posix()
    prof = doc.get("browser") if isinstance(doc, dict) and not doc.get("desktop") else None
    return arg, ("browser" if prof else "desktop"), prof


def drop_take_lock(began, path=None):
    """The take lock a killed take left (%TEMP%/aidv_take.lock, which final_remotion's renders wait on with no age
    limit), removed when it was written since `began` (so it is this take's, never another's). True when removed."""
    path = Path(path or TAKE_LOCK)
    try:
        if path.stat().st_mtime >= began - 1:
            path.unlink()
            return True
    except OSError:
        pass
    return False


def browser_answers(prof, probe=True):
    """The browser profile's Edge answers on its CDP port (pipeline.capture.browser): a take in a window that isn't
    running is refused before anything waits on RAM or the GPU. A profile pipeline.config doesn't know is refused
    in a dry run too (probe=False: the name is checked, no port is asked)."""
    from pipeline import config
    if prof not in config.BROWSERS:
        raise StretchRefused(f"the step list names the browser {prof!r}; pipeline.config.BROWSERS has "
                             f"{', '.join(config.BROWSERS)}")
    port = config.BROWSERS[prof]["cdp"]
    if not probe:
        return True, port
    from pipeline.capture import browser
    return bool(browser.answers(port)), port


_BROWSER_KEY = re.compile(r"^(FAIL |NOT BUILT |PAUSED |TYPED |rehearsed |rehearsal|recorded:|take stopped|"
                          r"flashes found|corners:|pre-flight|dry run|claude session|--)|"
                          r"nothing (recorded|rehearsed)|Traceback|Error|steps need capabilities")
_BROWSER_DETAIL = re.compile(r"^(UNMEASURED|SLOW EXPECT) ")
BROWSER_DETAILS = 8              # a browser rehearsal's UNMEASURED and SLOW EXPECT lines printed; the rest counted
BROWSER_TAIL = 3                 # a browser take that didn't exit 0: its log's last lines, whatever they say


def take_report(log, kind, rel=str, rc=0):
    """The lines of a take's or rehearsal's log that say how it ended. The desktop take's as before (its last eight
    of FAIL, PASS, end check, frames). A browser take's (pipeline.s1): every line of its end report (pre-flight's
    FAIL lines, NOT BUILT, every TYPED line (a typed box that doesn't hold what was typed is exit 1 with no failed
    step), `rehearsed N of M steps`, `rehearsal stopped`, the rehearsal's folder, `recorded:` and the run folder,
    `flashes found`, `take stopped early`, an error), then the first BROWSER_DETAILS of its UNMEASURED and SLOW
    EXPECT lines with the count of the rest, so a long list never hides the result. When it didn't exit 0, the
    log's last BROWSER_TAIL lines too: an error whose last line names no "Error", or where a take killed at its
    time limit had got to."""
    text = Path(log).read_text(encoding="utf-8", errors="replace").splitlines()
    if kind != "browser":
        return [x for x in text if re.search(r"FAIL|PASS|end check|frame|dropped|lagged|ERROR|Error", x)][-8:]
    key = [x for x in text if _BROWSER_KEY.search(x)]
    det = [x for x in text if _BROWSER_DETAIL.search(x)]
    more = [f"({len(det) - BROWSER_DETAILS} more UNMEASURED or SLOW EXPECT lines in {rel(log)})"] \
        if len(det) > BROWSER_DETAILS else []
    out = key + det[:BROWSER_DETAILS] + more
    if rc:
        tail = [x for x in [y for y in text if y.strip()][-BROWSER_TAIL:] if x not in out]
        out += ([f"(the last lines of {rel(log)}:)"] + tail) if tail else []
    return out


def cmd_stretch(a):
    v = Video(a.ex, a.work)
    fast = getattr(a, "fast", False)
    try:
        steps, kind, prof = step_list(v, getattr(a, "steps", None)) if a.verb in ("rehearse", "take") \
            else (None, None, None)
        if fast and (a.verb != "rehearse" or kind != "browser"):
            raise StretchRefused("--fast goes with a browser rehearsal (pipeline.s1 --rehearse --fast)")
        up, port = browser_answers(prof, probe=not a.dry) if kind == "browser" else (True, None)
    except StretchRefused as e:                           # the stretch's own refusal: nothing ran (never exit 1,
        print(f"EXIT {e}", flush=True)                    # a failed take's)
        return 6
    L = v.work / "logs"
    ds = PY + ["tools/desktop_status.py"]
    own = f"--owner={v.owner}"

    def sh(cmd, capture=False):
        print(("DRY " if a.dry else "") + " ".join(map(str, cmd)), flush=True)
        if a.dry:
            return 0, ""
        p = subprocess.run([str(c) for c in cmd], cwd=ROOT, capture_output=capture, text=True)
        return p.returncode, (p.stdout or "") + (p.stderr or "")

    def ping(line):
        if a.dry:
            print("DRY ping:", line)
            return
        v.ping.parent.mkdir(parents=True, exist_ok=True)
        with open(v.ping, "a", encoding="utf-8") as f:
            f.write(f"[{v.label}] {time.strftime('%H:%M:%S')} {line}\n")

    if a.verb == "open":
        if not a.what or not a.minutes:
            raise SystemExit('stretch open "<what>" <minutes>')
        if sh(ds + ["wait-free", own])[0]:
            print("EXIT never free")
            return 3
        rc, out = sh(ds + ["warn", a.what, f"--minutes={a.minutes}", own], capture=True)
        print(out)
        line = next((ln for ln in out.splitlines() if "PING DAVID NOW" in ln), None)
        ping(line or f"PING DAVID NOW (phone notice, R485): {a.what}, about {a.minutes} min")
        if sh(ds + ["busy", a.what, f"--minutes={a.minutes}", own])[0]:
            print("EXIT busy refused")
            return 3
        sh(PY + ["-m", "pipeline.ml.gpu", "hold"])
        print(f"stretch open: {a.what}")
        return 0
    if a.verb in ("rehearse", "take"):
        if not getattr(a, "steps", None) and not (v.ex_dir / "steps_full.json").is_file():
            why = f"no step list {v.rel(v.ex_dir / 'steps_full.json')}: run the exercise's make_steps.py"
            if not a.dry:
                print(f"EXIT {why}")
                return 6                                  # before anything waits (the take could only crash on it)
            print(f"DRY note: a real run would EXIT 6 here ({why})")
        if not up:                                        # before anything waits: the take's own Edge is running
            print(f"EXIT the {prof} Edge doesn't answer on CDP {port}: python -m pipeline.capture.browser "
                  f"start {prof} (David signs it in, R4)")
            return 5
        if a.verb == "take" and a.to:
            print(f"note: --to={a.to} is a rehearsal's; a take runs the whole step list")
        if not a.dry and not wait_mem(TAKE_RAM_GB, 10):
            print(f"EXIT RAM under {TAKE_RAM_GB} GB for 10 min")
            return 4
        if a.verb == "take" and not a.dry and not gpu_quiet(300):
            print("EXIT the GPU busy (5 min)")
            return 2
        k = len(list(L.glob(f"{a.verb}_*.log"))) + 1 if L.exists() else 1
        log = L / f"{a.verb}_{k}.log"
        rehearse = ["--rehearse"] + ([f"--to={a.to}"] if a.to else []) + (["--fast"] if fast else []) \
            if a.verb == "rehearse" else []
        if kind == "browser":                             # qs2027 job T: the Quick Sight take, in its own Edge
            cmd = PY + ["-m", "pipeline.s1", f"--steps={steps}"] + rehearse
        else:
            cmd = PY + ["-m", "pipeline.desktop.take", steps] + rehearse
        print(("DRY " if a.dry else "") + " ".join(cmd), "->", v.rel(log))
        if a.dry:
            return 0                                      # a dry run makes no folder (1b review finding 5)
        L.mkdir(parents=True, exist_ok=True)
        limit = TIMEOUTS[f"{a.verb}_browser" if kind == "browser" else a.verb]
        began = time.time()
        with open(log, "w", encoding="utf-8", errors="replace") as f:
            rc = run_tree(cmd, limit, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)
        print(f"{a.verb} exit {rc}")
        for ln in take_report(log, kind, v.rel, rc):
            print(ln)
        if rc == 124:                                     # killed at its time limit: its `with TakeLock()` never
            gone = drop_take_lock(began)                  # ended, and every render waits on that file
            print(f"the {a.verb} was killed at its time limit ({limit} s); "
                  + ("its take lock removed" if gone else "it left no take lock of its own")
                  + "; before the next take: stretch close, and check OBS isn't still recording")
        return rc
    if a.verb == "close":
        sh(PY + ["-m", "pipeline.ml.gpu", "release"])
        sh(ds + ["free", own])
        ping(f"DESKTOP FREE: {v.label} {a.what or 'stretch'} finished")
        print("closed")
        return 0
    raise SystemExit(f"stretch: no verb {a.verb!r} (open, rehearse, take, close)")


# ------------------------------------------------------------------------------------------------ blind-prep
def cmd_blind_prep(a):
    v = Video(a.ex, a.work)
    n = str(a.n)
    for k in ("review", "what", "title"):
        if not v.v.get(k):
            raise SystemExit(f"{v.ex_dir / 'video.json'}: no {k!r} (blind-prep needs review, what, title)")
    R = v.run
    F, mp4 = round_mp4(R, v.run_id, n, a.folder)
    if mp4 is None and not a.dry:
        raise SystemExit(f"no MP4 in {F}")
    OUT = ROOT / v.v["review"] / "blind"
    jobs = [("sheets", PY + ["research/reviews/redshift_four_arm_20261028/sheets.py", str(mp4), str(OUT / f"sheets_r{n}"),
                             "--every=2"]),
            ("timeline", PY + ["tools/plan_timeline.py", str(R / f"layers_r{n}" / "edit_plan.json"),
                               str(OUT / f"timeline_r{n}.md"), f"--cards={R / f'overlays_review_r{n}' / 'cards.json'}",
                               f"--pip={R / f'pip_review_r{n}' / 'pip_spans.json'}", f"--final={F}"])]
    if a.dry:
        for name, cmd in jobs:
            print("DRY", name, " ".join(cmd))
        return 0
    (OUT / "frames").mkdir(parents=True, exist_ok=True)
    for name, cmd in jobs:
        with open(OUT / f"{name}_r{n}.log", "w", encoding="utf-8", errors="replace") as log:
            subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                str(mp4)], capture_output=True, text=True).stdout.strip())
    t = fill_prompt((ROOT / v.v.get("prompt_template", "research/reviews/tj104a_round1/_work/blind_prompt.md"))
                    .read_text(encoding="utf-8"), mp4, dur, v.v["title"], v.v["what"], OUT, n)
    t += convergent_brief(OUT, int(n), F)                   # R553: from round 2, the last findings first
    (OUT / f"PROMPT_r{n}.md").write_text(t, encoding="utf-8")
    print(mp4, f"{int(dur // 60)}:{dur % 60:04.1f}")
    print("unfilled:", re.findall(r"\{[A-Z]+\}", t))
    print((OUT / f"timeline_r{n}.log").read_text(encoding="utf-8", errors="replace")[-300:])
    return 0


def round_mp4(R, run_id, n, folder=None):
    """The round's MP4 (R434, loop builds 3, 3b and 3c): the round's newest span preview (spans_rN, or a second
    attempt beside it, spans_rN<suffix>: span_render refuses an existing folder) is the round's MP4 when its own
    verdict passed (span_render's spans_verdict.json, or the SPANS line of its span_report.md: seams and checks, and
    the checks run), unless a full final of the same round was made after it (the one before publishing): that wins.
    An older attempt is never taken over a newer one. Else the full final (final_remotion_rN). A folder given is read
    for its final, else its span preview (never review.mp4 or video.mp4, the preview's own pieces); a span preview
    there whose verdict failed stops, and one with no verdict or unchecked is used with a printed warning (David named
    it). Returns (folder, mp4)."""
    from pipeline.edit.span_render import read_verdict

    def pick(F, spans=True):
        pats = (f"{run_id}_final_remotion.mp4", f"{run_id}_span_preview.mp4", "*_final_remotion.mp4",
                "*_span_preview.mp4")
        for pat in pats if spans else pats[::2]:
            got = sorted(F.glob(pat))
            if got:
                return got[0]
        return None
    if folder:
        F = R / folder
        mp4 = pick(F)
        if mp4 is not None and mp4.name.endswith("_span_preview.mp4"):
            v = read_verdict(F)
            if v and not v.get("ok"):
                raise SystemExit(f"{F}: its span preview's verdict failed ({v.get('verdict') or v}): not a round's MP4")
            if not (v and v.get("checked")):
                print(f"round_mp4: {F.name}'s span preview has {'no verdict' if not v else 'no checks run'}; "
                      f"used because it was named")
        return F, mp4
    F = R / f"final_remotion_r{n}"
    fp = pick(F, spans=False) if F.is_dir() else None
    # every attempt counts, with or without a preview (one that died in the render, or is still rendering, is the
    # newest attempt all the same: its folder's creation time stands in, which later writes into it don't move;
    # dispatcher fix after build 3c's review, F5 and F6). An attempt is spans_rN, spans_rN<letter> or spans_rN_<n>:
    # a variant such as spans_r4_light is not one (build 2d's review, finding 2)
    tries = []
    for S in R.glob(f"spans_r{n}*"):
        if S.is_dir() and re.fullmatch(rf"spans_r{n}(?:[a-z]|_\d+)?", S.name):
            sp = pick(S)
            tries.append((sp.stat().st_mtime if sp else S.stat().st_ctime, S, sp))
    if tries:
        t_try, S, sp = max(tries, key=lambda x: x[0])          # the newest attempt is the round's
        if fp is not None and fp.stat().st_mtime > t_try:      # a full final made after it wins
            return F, fp
        v = read_verdict(S) if sp is not None else None
        if sp is not None and v and v.get("ok") and v.get("checked"):
            return S, sp
        why = ("has no preview (it died in the render, or is still rendering)" if sp is None else
               f"verdict {'is missing' if not v else v.get('verdict') or 'did not pass'}")
        print(f"round_mp4: {S.name} is round {n}'s newest span attempt and its {why}; "
              + ("no full final either" if fp is None else
                 f"{F.name}'s full final is older than it, so it is not used"))
        return F, None
    return F, fp


def _review_round(p_):
    """The round a blind review file belongs to: REVIEW_blind.md is round 1, REVIEW_blind_rK.md round K."""
    m_ = re.fullmatch(r"REVIEW_blind(?:_r(\d+))?\.md", p_.name)
    return None if not m_ else int(m_.group(1) or 1)


def convergent_brief(out, n, F):
    """R553's convergent blind review (loop build 3): from round 2 on, the reviewer checks the last round's findings
    first (fixed or not), names the VIDEO_RULES rule of each new stop, and where a measured check covers the point
    and passed, writes a "should" unless it says what the check misses (that gap becomes a check to build).
    The last review is the newest earlier round's (never this round's own, loop build 3b); with none, the brief
    names no file."""
    if n < 2:
        return ""
    earlier = sorted((r_, p_) for p_ in out.glob("REVIEW_blind*.md")
                     if (r_ := _review_round(p_)) is not None and r_ < n)
    prev = earlier[-1][1] if earlier else None
    checks = [p_ for p_ in (F / "checks_remotion.json", F / "checks_final.json", F / "span_report.md") if p_.exists()]
    W = lambda p_: str(p_).replace("/", "\\")  # noqa: E731
    first = (f"1. **The last round's findings first.** Read `{W(prev)}`. For each of its stops and shoulds, say at the "
             "top of your review whether it is fixed in this video (with the time you checked) or not." if prev else
             "1. **No earlier round's review was found** for this video: review it whole, as in round 1.")
    L = ["", "", "## This is round " + str(n) + ": converge (R553)", "", first,
         "2. **A new stop names the VIDEO_RULES rule it breaks** (`D:/Videos/Global Assets/VIDEO_RULES.md`, by "
         "its letter and number, with a one-line synopsis). A point no rule backs is a \"should\", not a stop.",
         "3. **Measured checks that passed.** Where one of these covers your point and passed, your stop is a "
         "\"should\" unless you say what the check misses (that gap becomes a check to build): "
         + (", ".join(f"`{W(p_)}`" for p_ in checks) or "none recorded for this round") + ".",
         "4. The round is done when no rule-backed stop is left: say so in one line at the end if that is the case.", ""]
    return chr(10).join(L)


def fill_prompt(t, mp4, dur, title, what, out, n):
    """blind_prep.py's template filling, as the three workers' copies did it."""
    W = lambda p: str(p).replace("/", "\\")
    rep = {"{MP4}": W(mp4), "{DUR}": f"{int(dur // 60)}:{dur % 60:04.1f}", "{TITLE}": title, "{WHAT}": what,
           "{SHEETS}": W(Path(out) / f"sheets_r{n}"), "{TIMELINE}": W(Path(out) / f"timeline_r{n}.md"), "{OUT}": W(out)}
    for k, val in rep.items():
        t = t.replace(k, val)
    t = t.replace("Time limit: 15 minutes.", "Time limit: 20 minutes.")
    if str(n) != "1":
        t = t.replace("REVIEW_blind.md", f"REVIEW_blind_r{n}.md")
    return t


# -------------------------------------------------------------------------------------------------- plan-try
def apply_variant(doc, sets=(), pops=(), drops=()):
    """Edits to a steps doc: sets [(\"<step>.<key>[.<key>...]\", value)], pops [\"<step>.<key>...\"], drops [step id]."""
    st = {s["id"]: s for s in doc["steps"]}

    def walk(path, make=False):
        sid, *keys = _split(path)
        if sid not in st:
            raise SystemExit(f"plan-try: no step {sid!r}")
        o = st[sid]
        for k in keys[:-1]:
            o = o[int(k)] if isinstance(o, list) else (o.setdefault(k, {}) if make else o[k])
        return o, keys[-1]
    for path, val in sets:
        o, k = walk(path, make=True)
        if isinstance(o, list):
            o[int(k)] = val
        else:
            o[k] = val
    for path in pops:
        o, k = walk(path)
        o.pop(int(k) if isinstance(o, list) else k, None)
    if drops:
        doc["steps"] = [s for s in doc["steps"] if s["id"] not in set(drops)]
    return doc


def _split(path):
    """\"p1.09b.zoom.read\" -> [\"p1.09b\", \"zoom\", \"read\"]: a step id keeps its own dot (p<part>.<nn><x>)."""
    m = re.match(r"^(p\d+\.\d+[a-z]*)\.(.+)$", path)
    if not m:
        raise SystemExit(f"plan-try: {path!r} isn't <step id>.<key>")
    return [m.group(1)] + m.group(2).split(".")


RUNS_ON_G = "aidv_runs"          # 2026-12-03: runs/<run> are junctions to G:\aidv_runs\<run> (move_runs_to_g.log)


def guard_forms(guard):
    """The folders a Redirect guards, in every form a write may name them: each as given (made absolute, links kept),
    resolved, and the resolved target of each link or junction directly inside it (runs/<run> -> G:\\aidv_runs\\<run>).
    Job L5 (K4's proposal 7): with only the resolved forms, a run on G: was outside runs/ by its resolved path, so
    nothing was redirected and every plan-try wrote the run's edit_plan.json, captions.srt and cursor_track.json."""
    out = []
    for g in guard:
        g = Path(g)
        out += [Path(os.path.abspath(g)), g.resolve()]
        try:
            with os.scandir(g) as it:
                for e in it:
                    if e.is_symlink() or getattr(e, "is_junction", lambda: False)():
                        try:
                            out.append(Path(e.path).resolve())
                        except OSError:
                            pass
        except OSError:
            pass
    return list(dict.fromkeys(out))


class Redirect:
    """Every write the planner (and the precheck) make under runs/ or exercises/ goes to `out` instead, by file name;
    reads of what it redirected read the redirected copy. The run folder's files are listed before and after, and any
    change is reported."""

    def __init__(self, out, guard, run=None):
        self.out = Path(out)
        self.guard = guard_forms(guard)
        self.run = None if run is None else list(dict.fromkeys(self._forms(run)))   # the run whose caches pass
        #   through (plan-try names it; the third R108 pass: another run's caches, a "runs" folder elsewhere, are
        #   redirected like any other write)
        self.outs = [self.out.absolute(), self.out.resolve()]
        self.redirected = []
        self._where = {}                                  # every form of each path redirected -> its copy, for _rd
        self._taken = {}                                  # copy name -> the path that has it

    @staticmethod
    def _forms(f):
        """The path as written made absolute (links and junctions kept: runs/<run>) and resolved (G:\\aidv_runs\\<run>
        since the runs moved to G:, 2026-12-03)."""
        p = Path(f)
        forms = [Path(os.path.abspath(p))]
        try:
            forms.append(p.resolve())
        except OSError:
            pass
        return forms

    def _to(self, f):
        p = Path(f)
        forms = self._forms(p)
        if self._cache_write(forms):
            return f            # 2026-11-12, module 07 B: a run's audio/ is a cache keyed by content (cleaned clips,
            #                     their side .json, the loudness files), already written there through ffmpeg; on a
            #                     fresh run the redirect left it empty and the loudness measure crashed. Job L5: the
            #                     same for every one of RUN_CACHES, files and work folders under them: dialogs.py
            #                     crops a frame into appear/_k14_<frame>/a.png and OCRs that folder in another
            #                     process; redirected, the OCR read nothing, and K14 framed every dialog of a
            #                     plan-try (16, 17, 18) as if it had no words. What stays there is checked by
            #                     run_changes (CACHE_NAMES: anything else is a run file changed)
        if (any(q.is_relative_to(g) for q in forms for g in self.guard)
                and not any(q.is_relative_to(o) for q in forms for o in self.outs)):
            keys = [str(q).lower() for q in forms]
            known = next((self._where[k] for k in keys if k in self._where), None)
            if known is None:                     # the first path of a name keeps it (writes/edit_plan.json); another
                sub = self.out / "writes"         # path of the same name gets its own copy (the R108 review: a read
                sub.mkdir(parents=True, exist_ok=True)   # of one must never get the other's)
                name = p.name
                if self._taken.get(name.lower(), keys[-1]) != keys[-1]:
                    name = hashlib.sha1(keys[-1].encode()).hexdigest()[:8] + "_" + p.name
                self._taken.setdefault(name.lower(), keys[-1])
                known = sub / name
            self.redirected.append(str(p))
            self._where.update({k: known for k in keys})
            return known
        return f

    def _cache_write(self, forms):
        """A write into one of RUN_CACHES of the run named (else of any run of a guarded runs/ folder, or a run's
        folder on G: the guard holds): <run>/<cache>/<more>, in any of the path's forms."""
        def under(q, root, depth):                    # q's part `depth` below root is a cache, with more below it
            if not q.is_relative_to(root):
                return False
            rel = q.relative_to(root).parts
            return len(rel) > depth + 1 and rel[depth] in RUN_CACHES
        for q in forms:
            if self.run is not None:
                if any(under(q, r, 0) for r in self.run):
                    return True
                continue
            for g in self.guard:
                if (g.name.lower() == "runs" and under(q, g, 1)) or (g.parent.name.lower() == RUNS_ON_G
                                                                     and under(q, g, 0)):
                    return True
        return False

    def _rd(self, f):
        """A read of a file this run wrote and redirected reads the redirected copy (2026-11-12, module 07 B: plan.place
        writes a clip's side .json and reads it back at once; the read found no file under runs/ and plan-try crashed;
        job L5, 2026-12-04: also where the original exists, so a plan-try reads what its own planner wrote, as it did
        while the redirect missed the runs on G:)."""
        if not self._where:
            return f
        try:
            q = self._where.get(os.path.abspath(f).lower())
            if q is None and Path(f).name.lower() in {c.name.lower() for c in self._where.values()} | {
                    n for n in self._taken}:          # resolve (a walk through the junction) only for a name it wrote
                q = next((self._where[str(x).lower()] for x in self._forms(f) if str(x).lower() in self._where), None)
            if q is not None and q.exists():
                return q
        except (TypeError, OSError, ValueError):
            pass
        return f

    def __enter__(self):
        import builtins
        import io
        self._wt, self._wb, self._po, self._open, self._io = (Path.write_text, Path.write_bytes, Path.open,
                                                              builtins.open, io.open)
        me = self

        def wt(path, data, *x, **k):
            return me._wt(Path(me._to(path)), data, *x, **k)

        def wb(path, data):
            return me._wb(Path(me._to(path)), data)

        def po(path, mode="r", *x, **k):
            return me._po(Path(me._to(path)) if any(c in mode for c in "wax+") else Path(me._rd(path)), mode, *x, **k)

        def op(f, mode="r", *x, **k):
            if isinstance(f, (str, os.PathLike)) and any(c in mode for c in "wax+"):
                f = me._to(f)
            elif isinstance(f, (str, os.PathLike)):
                f = me._rd(f)
            return me._open(f, mode, *x, **k)
        Path.write_text, Path.write_bytes, Path.open, builtins.open = wt, wb, po, op
        return self

    def __exit__(self, *e):
        import builtins
        Path.write_text, Path.write_bytes, Path.open, builtins.open = self._wt, self._wb, self._po, self._open


def snapshot(folder):
    """{relative path: (size, mtime)} of every file under a folder, recursively (the planner also writes through
    ffmpeg and clean_clip into holds/, audio/, marks_ocr/ and fonts/, which the Redirect can't catch)."""
    root, out = Path(folder), {}
    for dp, _, fs in os.walk(root):
        for f in fs:
            p = Path(dp) / f
            try:
                st = p.stat()
            except OSError:
                continue
            out[p.relative_to(root).as_posix()] = (st.st_size, st.st_mtime)
    return out


FRAME_WORKERS = 4                # R625 (A1): ffmpeg seeks at once for the frames a plan-try's store lacks. One by one,
                                 # 05-B's 181 named frames took 88 of the precheck's 122 s (2026-11-18)
FRAMES_ENV = "AIDV_PLAN_TRY_FRAMES"   # a folder for the plan-tries' frame store, in place of the one beside `out`
PRECHECK_LOG = "precheck_try.log"     # review A, F5.2: what the precheck printed in a plan-try, in <out>/checks


def frame_key(plan, t):
    """The picture linecheck.frames makes for edit time t, named by what makes it: the recording's time its ffmpeg
    call seeks to (to the ms, as it does) and the camera's crop (whole px, as it crops). Two plans that show the
    same moment through the same view share the picture, whatever their edit times."""
    from pipeline.edit import linecheck as lc
    W, H = plan["width"], plan["height"]
    s, _ = lc.src_at(plan, t)
    k, cx, cy = lc.cam_at(plan["camera"], t, W, H)
    box = [round(b) for b in (cx - W / 2 / k, cy - H / 2 / k, cx + W / 2 / k, cy + H / 2 / k)]
    return f"s{s:09.3f}_" + "_".join(str(b) for b in box)


def seed_frames(run):
    """{frame key: picture} of the frames the run's own precheck and line check kept for its current plan
    (runs/<run>/checks/named_frames_<sig>, read only): a plan-try's first pictures, where its plan shows the same."""
    import hashlib
    pp = Path(run) / "edit_plan.json"
    if not pp.exists():
        return {}
    try:
        plan = json.loads(pp.read_text(encoding="utf-8"))
        sig = hashlib.sha256(json.dumps([plan["camera"], plan["segments"]], sort_keys=True).encode()).hexdigest()[:10]
    except (ValueError, KeyError):
        return {}
    seed = {}
    for d in (Path(run) / "checks" / f"named_frames_{sig}", Path(run) / "checks" / f"box_cover_frames_{sig}"):
        for p in d.glob("f*_*.png") if d.is_dir() else []:
            try:
                seed.setdefault(frame_key(plan, float(p.stem.split("_")[1])), p)
            except (ValueError, IndexError, KeyError):
                continue
    return seed


class FrameStore:
    """The pictures a plan-try's precheck reads, kept once per (recording time, camera view) for every plan-try of
    the take (R625, A1). `frames` stands in for linecheck.frames while the precheck runs: the same pictures under
    the same names in `out`, each a link to (or a copy of) the store's, the missing ones cut `workers` at a time by
    linecheck.frames itself, so a picture is exactly the round's. seed: seed_frames' pictures (the run's own named
    frames), copied in where the store has none. The second reader's readings (RapidOCR, pipeline.ml.ocr: 45 of
    05-B's 57 s once the pictures were there) travel with the pictures: each folder `frames` fills gets the store's
    readings of its pictures, and `harvest` takes the new ones back. made, reused: what it did."""

    def __init__(self, store, seed=None, workers=FRAME_WORKERS, real=None):
        from pipeline.edit import linecheck as lc
        from pipeline.ml import ocr as ml_ocr
        self.store, self.seed, self.workers = Path(store), seed or {}, max(1, workers)
        self.real, self.cache_name = real or lc.frames, ml_ocr.CACHE_NAME
        self.made = self.reused = 0
        self.filled = {}                                  # {folder: {file name: frame key}}
        self._seed_read = {}                              # {seed folder: its second reader's cache}

    @staticmethod
    def _json(path):
        try:
            return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).is_file() else {}
        except (OSError, ValueError):                     # a cache cut short: read again
            return {}

    def _keep(self, read):
        """The store's second-reader cache with `read` ({<key>.png: reading}) added."""
        if not read:
            return
        f = self.store / self.cache_name
        tmp = self.store / f"{self.cache_name}.{os.getpid()}.tmp"
        tmp.write_text(json.dumps(dict(self._json(f), **read)), encoding="utf-8")
        os.replace(tmp, f)

    def frames(self, run, plan, times, out):
        from concurrent.futures import ThreadPoolExecutor
        out, store = Path(out), self.store
        out.mkdir(parents=True, exist_ok=True)
        store.mkdir(parents=True, exist_ok=True)
        keys = [frame_key(plan, t) for t in times]
        todo, seeded = {}, {}
        for t, k in zip(times, keys):
            if k in todo or (store / f"{k}.png").exists():
                continue
            src = self.seed.get(k)
            if src and Path(src).exists():
                shutil.copy2(src, store / f"{k}.png")     # its time kept: the second reader's reading names it
                had = self._seed_read.setdefault(src.parent, self._json(src.parent / self.cache_name))
                if src.name in had:
                    seeded[f"{k}.png"] = had[src.name]
            else:
                todo[k] = t
        self._keep(seeded)

        def make(item):
            k, t = item
            work = store / f"_work_{os.getpid()}_{k}"
            made = self.real(Path(run), plan, [t], work)[0]
            os.replace(made, store / f"{k}.png")
            shutil.rmtree(work, ignore_errors=True)
        if todo:
            with ThreadPoolExecutor(max_workers=self.workers) as pool:
                list(pool.map(make, todo.items()))
        self.made += len(todo)
        self.reused += len(set(keys)) - len(todo)
        paths, names = [], self.filled.setdefault(out, {})
        for i, (t, k) in enumerate(zip(times, keys)):
            p = out / f"f{i:04d}_{t:08.3f}.png"
            if not p.exists():
                try:
                    os.link(store / f"{k}.png", p)        # no second copy where `out` and the store share a drive
                except OSError:
                    shutil.copy2(store / f"{k}.png", p)
            names[p.name] = k
            paths.append(p)
        read = self._json(store / self.cache_name)        # the store's readings of these pictures, under their names
        mine = {n: read[f"{k}.png"] for n, k in names.items() if f"{k}.png" in read}
        if mine:
            f = out / self.cache_name
            f.write_text(json.dumps(dict(mine, **self._json(f))), encoding="utf-8")
        return paths

    def harvest(self):
        """The readings the second reader made in the folders `frames` filled go back to the store, by picture."""
        new = {}
        for folder, names in self.filled.items():
            for n, rec in self._json(folder / self.cache_name).items():
                if n in names:
                    new[f"{names[n]}.png"] = rec
        self._keep(new)


def seed_ocr_cache(run, cache):
    """A plan-try's scratch OCR cache (AIDV_NAMED_OCR_CACHE) starts as a copy of the take's own
    (runs/<run>/named_ocr/<run>_ocr.json, read only), so the planner and the checks read no frame of the recording
    a second time (R625, A1: an empty scratch cache made 05-B's plan-try read them all again). A scratch cache
    already there is kept. Returns True when it copied."""
    src = Path(run) / "named_ocr" / f"{Path(run).name}_ocr.json"
    dst = Path(cache) / src.name
    if dst.exists() or not src.is_file():
        return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)                                # its time kept: an old cache is trusted by its date
    return True


class Standing:
    """obj.name is `value` inside the block, and what it was after."""

    def __init__(self, obj, name, value):
        self.obj, self.name, self.value = obj, name, value

    def __enter__(self):
        self.was = getattr(self.obj, self.name)
        setattr(self.obj, self.name, self.value)
        return self

    def __exit__(self, *e):
        setattr(self.obj, self.name, self.was)


def precheck_try(v, out, p, doc, named=True, frames=None, second_reader=True):
    """The round's precheck (tools/overlay_review.py precheck_findings: the one function `precheck` runs) on a
    plan-try's plan in memory (R625, A1; R584: a plan-try runs every check the precheck stops on), nothing written
    under runs/ or exercises/. doc: the variant steps, which stand in for the exercise's file wherever a check reads
    it (checks._steps_doc). The named frames come through stored_frames (frames: its store; default
    <out's folder>/_plan_try_frames/<run>, or AIDV_PLAN_TRY_FRAMES); with no recording to read, the named check says
    "not run in plan-try: needs ..." in the list, never silently skipped. Writes <out>/checks/overlay_precheck.md
    and .json as `precheck` does. Returns (findings in the round file's shape, as collect() reads the precheck's
    JSON, {"stops", "listed", "not_run", "seconds", "frames"})."""
    import contextlib
    import io
    import overlay_review as orv
    from pipeline.edit import checks as ck, linecheck as lc
    out = Path(out)
    man = v.ex_dir / "overlays_review.json"
    full = json.loads(man.read_text(encoding="utf-8"))
    store = Path(frames or os.environ.get(FRAMES_ENV) or out.resolve().parent / "_plan_try_frames") / v.run.name
    video = v.run / str(p.get("video") or "")
    fast = FrameStore(store, seed_frames(v.run))

    def reader(run, plan, where, second_reader=True):
        if not video.is_file():                           # an archived take: said, not skipped (R625)
            raise orv.NotRun(f"needs the take's recording ({video})")
        return ck.check_named(run, plan, where, second_reader=second_reader)
    seconds, t0 = {}, time.perf_counter()
    printed = io.StringIO()                               # the precheck's own printed lines: kept in
    with Redirect(out, [ROOT / "runs", ROOT / "exercises"], run=v.run), contextlib.redirect_stdout(printed), \
            Standing(ck, "_steps_doc", lambda run, plan: (doc, v.ex_dir)), Standing(lc, "frames", fast.frames):
        try:
            got = orv.precheck_findings(v.run, p, doc, full, man, v.ex_dir, out / "checks", avatar=v.avatar,
                                        named=named, second_reader=second_reader, named_reader=reader,
                                        timings=seconds)
        finally:
            fast.harvest()
            (out / "checks").mkdir(parents=True, exist_ok=True)   # <out>/checks/precheck_try.log (review A, F5.2),
            (out / "checks" / PRECHECK_LOG).write_text(printed.getvalue(), encoding="utf-8")   # a fault's too
        L = orv.precheck_report(got, p, f"plan-try (R625): the plan in `{out / 'edit_plan.json'}` with "
                                        f"`{orv._rel(man)}` and `{out / 'steps_full.json'}`", named=named)
        if not named:
            got["not_run"].append("K7 and K9 on the named frames (checks.check_named) not run in plan-try: "
                                  "--no-named; G13 is judged without the named boxes")
            got["listed"].append(got["not_run"][-1])
    (out / "checks").mkdir(parents=True, exist_ok=True)
    (out / "checks" / "overlay_precheck.md").write_text("\n".join(L), encoding="utf-8")
    listed = list(dict.fromkeys(got["listed"]))
    (out / "checks" / "overlay_precheck.json").write_text(json.dumps(
        {"plan": str(out / "edit_plan.json"), "manifest": orv._rel(man), "steps": str(out / "steps_full.json"),
         "stops": [{"step": s, "text": t} for s, t in got["found"]], "listed": listed,
         "named_boxes": len(got["named"]), "lints": got["lints"], "fixes": got["fixes"],
         "x6_tracker": got["x6_tracker"]}, indent=1, ensure_ascii=False), encoding="utf-8")
    src = "plan-try"
    found, lint_lines = [], set()
    for f in got["lints"]:                                # as collect() reads overlay_precheck.json
        found.append(dict(f, stop=f.get("stop", True), src=src))
        lint_lines.add(f["what"])
    found += [dict(f, stop=False, src=src) for f in got["fixes"]]
    for s, t in got["found"]:
        if s == "lint" and any(w in t for w in lint_lines):
            continue
        found.append(from_text(f"precheck_{s}", t, True, src))
    for s in listed:
        if s.startswith("fixed by rule") or any(w in s for w in lint_lines):
            continue
        found.append(from_text("precheck_listed", s, False, src))
    seconds["total"] = round(time.perf_counter() - t0, 1)
    not_run = list(got["not_run"])                        # R108 review B2a, S5: a lint or check that says it wasn't
    for f in found:                                       # run (a lint raised, P3 with no recording) is counted too,
        said = f"{f.get('rule') or ''} {f.get('what') or ''}"   # so the verdict can't read "pass"
        if "not run" in said and not any(f["what"] in n or n in f["what"] for n in not_run):
            not_run.append(f["what"])
    return found, {"stops": len(got["found"]), "listed": len(listed), "not_run": not_run, "seconds": seconds,
                   "frames": {"store": str(store), "made": fast.made, "reused": fast.reused}}


def plan_try(v, out, sets=(), pops=(), drops=(), variant=None, precheck=True, named=True, frames=None):
    """The planner on a variant of the video's steps_full.json, every write sent to out/writes; returns
    (plan, precheck findings or None, changed run files). precheck: the round's whole precheck on that plan
    (precheck_try; R625, A1), each finding a stop or a note as the round would have it; named False leaves out the
    named frames (said in the list). plan_try.json keeps the findings, what wasn't run and the seconds of each part."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    doc = json.loads((v.ex_dir / "steps_full.json").read_text(encoding="utf-8"))
    if variant:
        var = json.loads(Path(variant).read_text(encoding="utf-8"))
        sets = list(sets) + list((var.get("set") or {}).items())
        pops = list(pops) + list(var.get("pop") or [])
        drops = list(drops) + list(var.get("drop") or [])
    apply_variant(doc, sets, pops, drops)
    doc["voice_file"] = str((v.ex_dir / doc.get("voice_file", "voice.json")).resolve())   # read beside the steps
    vp = out / "steps_full.json"                          # its name goes in the plan's steps_file, as the run's
    vp.write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    before = snapshot(v.run)
    sys.path.insert(0, str(ROOT))
    sys.path.insert(0, str(ROOT / "tools"))
    from pipeline.edit import plan as P
    t0 = time.perf_counter()
    with Redirect(out, [ROOT / "runs", ROOT / "exercises"], run=v.run) as rd:
        p = P.plan(str(v.run), str(vp))
    plan_s = round(time.perf_counter() - t0, 1)
    (out / "edit_plan.json").write_text(json.dumps(p, indent=2), encoding="utf-8")
    found, pre = None, None
    if precheck:
        try:
            found, pre = precheck_try(v, out, p, doc, named=named, frames=frames)
        except SystemExit as e:                           # a check that exits (a card's file missing): a stop, said
            found = [from_text("precheck_cards", str(e), True, "plan-try")]
            pre = {"stops": 1, "listed": 0, "not_run": [f"the rest of the precheck: it stopped at {str(e)[:200]}"],
                   "seconds": {}, "frames": {}}
    after = snapshot(v.run)
    changed, caches = run_changes(before, after)
    (out / "plan_try.json").write_text(json.dumps({"video": v.name, "run": v.run_id, "set": [list(x) for x in sets],
                                                   "pop": list(pops), "drop": list(drops),
                                                   "redirected": sorted(set(rd.redirected)),
                                                   "run_files_changed": changed, "run_caches_added": caches,
                                                   "plan_seconds": plan_s, "precheck": pre, "findings": found},
                                                  indent=1, ensure_ascii=False), encoding="utf-8")
    return p, found, changed


RUN_CACHES = ("audio", "holds", "marks_ocr", "appear")   # a run's caches keyed by content, filled through ffmpeg and
#                     the OCR (no redirect reaches them): a file new in one is a cache added, not a run file changed,
#                     when its name is one the cache's writer gives (CACHE_NAMES; the R108 review: anything else new
#                     there, a bug's file, is a run file changed)
CACHE_NAMES = re.compile(
    r"holds/hold_\d{6}\.png"                                   # plan.py's freezes (the recording's frame number)
    r"|appear/\d{6}\.png"                                      # appear.frame
    r"|marks_ocr/\d{6}/frame\.png"                              # marks.ocr_box, plan.py
    r"|audio/[0-9a-f]{20}\.c\d+(?:\.json|(?:\.ld[0-9a-f]{8})?\.wav(?:\.breaths\.json)?)"   # clean, loudness, breaths
    r"|audio/(?:click|powerup)_[0-9a-f]{8}\.wav"                  # click_sound.name, powerup_sound.name
    r"|audio/loudness_[0-9a-f]{8,16}\.json")                    # loudness.py


def run_changes(before, after):
    """(run files changed, cache files added) between two snapshots (job L5, K4's proposal 7). A file new in one of
    RUN_CACHES, named as its writer names it (CACHE_NAMES), is a cache added: the planner cut a frame or cleaned a
    clip no earlier plan needed. Every other
    difference (a file added elsewhere, removed, or changed anywhere, a cache's own files included) is a run file
    changed: exit 2, as before."""
    diff = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    caches = [k for k in diff if k not in before and CACHE_NAMES.fullmatch(k)]
    return [k for k in diff if k not in caches], caches


def cmd_plan_try(a):
    v = Video(a.ex, a.work)
    out = Path(a.out) if a.out else ROOT / "research" / "loop_speed" / "scratch" / f"plan_try_{v.name}"
    os.environ.setdefault("AIDV_NAMED_OCR_CACHE", str(out / "named_ocr"))   # loop build 2: the take's OCR cache in
    # scratch, not runs/<run>/named_ocr (the Redirect moves write_text, not the cache's rename into place)
    seed_ocr_cache(v.run, Path(os.environ["AIDV_NAMED_OCR_CACHE"]))
    sets = []
    for s in a.set or []:
        k, _, val = s.partition("=")
        try:
            sets.append((k, json.loads(val)))
        except ValueError:
            sets.append((k, val))
    p, found, changed = plan_try(v, out, sets, a.pop or [], a.drop or [], a.variant, not a.no_precheck,
                                 named=not a.no_named, frames=a.frames)
    t0, t1 = a.t0, a.t1 if a.t1 is not None else p.get("duration_s", 1e9)
    ranged = a.t0 > 0 or a.t1 is not None                 # a time range was asked for
    stops = 0                                             # the precheck's stops (none without it)
    unchecked = found is None                             # R108 review B2a, S5: no precheck, or part of it not run
    print(f"# plan-try {v.name}: writes in {out}")
    print("## camera keys")
    for c in p["camera"]:
        if t0 <= c["t"] <= t1:
            print(f"  {_tc(max(0, c['t']))}  {c['t']:8.2f}  s {c['s']:.3f}  x {c['x']:.0f}  y {c['y']:.0f}")
    print("## captions")
    for c in (p.get("captions") or {}).get("cues") or []:
        if c["end"] >= t0 and c["start"] <= t1:
            print(f"  {_tc(c['start'])}  {c['pos']['where']:14s} {c['text'][:60]!r}")
    if found is not None:
        # R625 (A1): the round's whole precheck (precheck_try). A STOP is printed wherever it falls, since it would
        # stop the round; a note in the time range; the precheck's other listed lines only when a range was asked
        # for (05-B has 240), else counted by kind: every one is in plan_try.json and checks/overlay_precheck.md.
        print("## precheck (the round's: lints, card rules, named frames, overlay gate, voice, boxes, the avatar "
              "stage): every STOP, and the notes in the time range")
        sec = lambda c: (int(c[0:2]) * 3600 + int(c[3:5]) * 60 + int(c[6:8]) + int(c[9:11]) / p.get("fps", 30))
        is_stop = lambda f: bool(f.get("stop", True)) and not f["kind"].startswith("card_")
        held = []
        for f in found:
            stop = is_stop(f)
            if not stop and f.get("tc") and re.fullmatch(r"\d{2}:\d{2}:\d{2}:\d{2}", f["tc"]) \
                    and not t0 <= sec(f["tc"]) <= t1:
                continue
            if not stop and f["kind"] == "precheck_listed" and not ranged and "not run" not in f["what"]:
                held.append(f["what"])
                continue
            print(f"  {'STOP' if stop else 'note'} {f['kind']} {f['rule']} {f['tc'] or ''} "
                  f"{f['what'][:(400 if stop else 180)]}")
        if held:
            from pipeline.edit import round_lints as rl
            print(f"  note {len(held)} more listed by the precheck ({rl.listed_kinds(held)}): "
                  f"{out / 'checks' / 'overlay_precheck.md'} (--t0/--t1 prints a range's)")
        stops = sum(1 for f in found if is_stop(f))
        pre = json.loads((out / "plan_try.json").read_text(encoding="utf-8")).get("precheck") or {}
        unchecked = bool(pre.get("not_run"))
        print(verdict_line(stops, pre.get("not_run") or [])
              + f" (plan {json.loads((out / 'plan_try.json').read_text(encoding='utf-8')).get('plan_seconds')} s, "
              f"precheck {(pre.get('seconds') or {}).get('total')} s, frames made "
              f"{(pre.get('frames') or {}).get('made')}, reused {(pre.get('frames') or {}).get('reused')})")
    else:
        print("## UNCHECKED: --no-precheck (the round's precheck wasn't run on this plan)")
    for w in p.get("warnings") or []:
        if any(s in w for s in (a.steps or "").split(",") if s):
            print("W", w[:220])
    added = json.loads((out / "plan_try.json").read_text(encoding="utf-8")).get("run_caches_added") or []
    if added:
        print(f"note: {len(added)} file(s) added to the run's caches ({', '.join(RUN_CACHES)}), e.g. {added[0]}: "
              "frames and clips keyed by content, not a run file changed")
    if changed:
        print(f"WARNING: {len(changed)} file(s) under the run folder were written (the planner's ffmpeg caches "
              "included):")
        for c in changed[:40]:
            print("  ", c)
        return 2
    return 1 if stops else 3 if unchecked else 0          # review A, F5.1: a stop is not a pass; review B2a, S5:
                                                          # nor is a check not run (3, UNCHECKED)


def verdict_line(stops, not_run):
    """The plan-try's last line (review A, F5.1): the stops, and, when part of the precheck wasn't run (an archived
    take with no recording, --no-named), UNCHECKED with what wasn't, never "pass"."""
    head = f"## {stops} stop(s)"
    if not not_run:
        return head + ": the round's precheck would " + ("STOP on this plan" if stops else "pass this plan")
    gaps = "; ".join(x[:160] for x in not_run)
    return (head + f", {len(not_run)} check(s) not run: the round's precheck would "
            + ("STOP on this plan, and is" if stops else "be") + f" UNCHECKED on the rest (not run: {gaps})")


# ------------------------------------------------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    com = argparse.ArgumentParser(add_help=False)
    com.add_argument("--work", help="round files and logs here instead of video.json's work (tests, dry runs)")
    r = sp.add_parser("round", parents=[com])
    r.add_argument("ex")
    r.add_argument("n", type=int)
    r.add_argument("--old-plan", default="-", help="the previous approved plan.json, or - (chain_remotion.sh's)")
    r.add_argument("--from", dest="from_", default="plan", choices=("plan", "layers", "chain"))
    r.add_argument("--stop-after", choices=("precheck", "linecheck"))
    r.add_argument("--dry", action="store_true")
    for name in ("final", "span"):
        f = sp.add_parser(name, parents=[com])
        f.add_argument("ex")
        f.add_argument("n", type=int)
        f.add_argument("--cap-min", type=int, default=90)
        f.add_argument("--dry", action="store_true")
        if name == "span":
            f.add_argument("--against", required=True)
    s = sp.add_parser("stretch", parents=[com])
    s.add_argument("ex")
    s.add_argument("verb", choices=("open", "rehearse", "take", "close"))
    s.add_argument("what", nargs="?")
    s.add_argument("minutes", nargs="?")
    s.add_argument("--to")
    s.add_argument("--steps", help="a step list other than the exercise folder's steps_full.json (a fixed copy)")
    s.add_argument("--fast", action="store_true",
                   help="a browser rehearsal before the lines are voiced (pipeline.s1 --rehearse --fast)")
    s.add_argument("--dry", action="store_true")
    b = sp.add_parser("blind-prep", parents=[com])
    b.add_argument("ex")
    b.add_argument("n", type=int)
    b.add_argument("folder", nargs="?")
    b.add_argument("--dry", action="store_true")
    t = sp.add_parser("plan-try", parents=[com])
    t.add_argument("ex")
    t.add_argument("--variant")
    t.add_argument("--set", action="append", help="<step>.<key>[.<key>]=<json value>")
    t.add_argument("--pop", action="append", help="<step>.<key>")
    t.add_argument("--drop", action="append", help="<step id>")
    t.add_argument("--t0", type=float, default=0.0)
    t.add_argument("--t1", type=float)
    t.add_argument("--steps", help="comma-separated step ids whose plan warnings to print")
    t.add_argument("--out")
    t.add_argument("--no-precheck", action="store_true")
    t.add_argument("--no-named", action="store_true", help="the precheck without the named frames (said in its list)")
    t.add_argument("--frames", help="the plan-tries' frame store (default <out's folder>/_plan_try_frames)")
    a = ap.parse_args(argv)
    os.chdir(ROOT)                                       # never inside a round folder (GOTCHAS 05-C)
    if a.cmd == "round":
        return cmd_round(a)
    if a.cmd == "final":
        return cmd_final(a)
    if a.cmd == "span":
        return cmd_final(a, "span")
    if a.cmd == "stretch":
        return cmd_stretch(a)
    if a.cmd == "blind-prep":
        return cmd_blind_prep(a)
    return cmd_plan_try(a)


if __name__ == "__main__":
    sys.exit(main() or 0)
