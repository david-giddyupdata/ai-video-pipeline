"""Outside models review a finished video for defects, blind to each other (R191; docs/ROUND8_NOTES.md section 5).

    python tools/video_review.py frames <video.mp4> <out_dir> [--fps=5]     # frames for a frame reviewer
    python tools/video_review.py argon <frames_dir> <out_dir> [--per=60] [--jobs=6] [--via=google|openrouter]
                                                                            # Gemini 4 Argon: Google's own API (R262)
    python tools/video_review.py gemini <video.mp4> <out_dir> [--model=gemini-3.1-pro-preview]   # Google, the video
        [--prompt=<file>] [--context=<file> ...] [--who=gemini_video] [--max-usd=N]   # R289's arms
    python tools/video_review.py kimi <frames_dir> <out_dir> [--model=kimi-k3] [--effort=high]   # R276: Moonshot's API
    python tools/video_review.py deepseek <frames_dir> <out_dir> [--model=deepseek-flash]       # R276: DeepSeek's API
        the frame routes also take [--per=60] [--jobs=6] [--only=0,1] (those chunks alone, a pilot) and
        [--max-usd=N] (no new chunk is called once the run's chunks have cost N; up to jobs-1 chunks already in
        flight still finish, so a run can pass N by that much; a model RATES doesn't price is refused with it)

All get the same rubric (RUBRIC) and none of David's notes; each returns findings as JSON by video time, written to
<out_dir>/findings_<who>.json with the call's tokens, cost and seconds (costs.json beside it). Frames are 768 px wide,
about what Gemini samples a video at, so the two see the same detail. Kimi and DeepSeek report tokens, not cost: the
cost is their usage times RATES, marked as an estimate (check it against the account's balance). Secrets only through
pipeline.config.get_section (R4).
"""
import argparse
import base64
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.config import get_section, tool  # noqa: E402

RUBRIC = """You are reviewing a finished, narrated screen-recording tutorial (software: Amazon Quick Sight; 1920x1080;
captions burned in; animated graphics laid over the screen) just before it is published on YouTube, for viewers
watching on phones held sideways. Find every defect a careful human editor would fix before publishing. Look at least
for:
- Sound (if you can hear it): double breaths or a breath cut in two, clicks or pops, a word cut off, a level that
  jumps, a silence longer than about 2 seconds.
- Captions: a caption covering something the narration is talking about, something about to be clicked, or
  something changing on screen; captions jumping from side to side; wrong words.
- Pointing things out: the narration (or the caption) names something visible on screen (a button, field, pane,
  value, label) but nothing points to it: no rectangle, arrow or highlight.
- Timing: a graphic, or the last part of it, gone before it can be read (under about 2 seconds); a click before the
  narration has said or read what is clicked; something shown before it is mentioned.
- Picture: flicker, flashing or blinking text, a jump, a stray frame, a browser pop-up or autofill list in the way,
  something covering what the viewer needs, important things too close to the frame's edge.
- Graphics: text hard to read (low contrast), see-through backgrounds behind text, text not lined up (rows or
  columns), text cut off or overflowing its box, text too small for a phone.
Report only what you can actually see or hear; no guesses, no praise, no general advice. Answer with JSON only:
{"findings": [{"t_start": "MM:SS.s", "t_end": "MM:SS.s", "category": "sound|captions|pointing|timing|picture|graphics",
"what": "one sentence", "severity": "high|medium|low"}]} with times measured from the start of the video."""

OR_URL = "https://openrouter.ai/api/v1/chat/completions"
# Gemini 4 Argon on Google's API, $ a million tokens in and out (thinking is billed as output), one rate at any length;
# the newest start date that has come applies (DeepThink's gemini_adapter PRICING and SCHEDULED_PRICING)
ARGON_RATES = [("2026-12-01", 4.0, 20.0), ("0000-00-00", 2.0, 10.0)]


def argon_rate(day=None):
    day = day or time.strftime("%Y-%m-%d")
    return next((pin, pout) for start, pin, pout in ARGON_RATES if day >= start)


# OpenAI-compatible APIs that read images (R276): the chat endpoint, the <SECRET_STORE> section holding the key (as
# DeepThink's credentials.py names it) and the default model. deepseek-v4-pro reads no images (its API says so).
OAI = {"kimi": ("https://api.moonshot.ai/v1/chat/completions", "kimi", "kimi-k3"),
       "deepseek": ("https://api.deepseek.com/chat/completions", "deepseek", "deepseek-flash")}
# $ a million tokens: input not cached, input cached, output (reasoning is billed as output). Kimi K3 has one rate
# (DeepThink's kimi_adapter); DeepSeek's are its peak rates, halved off-peak (outside 9-12 and 14-18 Beijing time on
# weekdays), from api-docs.deepseek.com/quick_start/pricing, read 2026-10-28
RATES = {"kimi-k3": (3.00, 3.00, 15.00), "deepseek-flash": (0.30, 0.006, 1.20), "deepseek-v4-pro": (1.32, 0.044, 3.96)}


def deepseek_peak(when=None):
    """True in DeepSeek's peak hours: 9-12 and 14-18 Beijing time, Monday to Friday (holidays not counted)."""
    bj = (when or dt.datetime.now(dt.timezone.utc)).astimezone(dt.timezone(dt.timedelta(hours=8)))
    return bj.weekday() < 5 and (9 <= bj.hour < 12 or 14 <= bj.hour < 18)


def oai_cost(model, u, peak=True):
    """A call's cost from its usage fields and RATES (None for a model RATES doesn't know)."""
    if model not in RATES:
        return None
    pin, pcache, pout = RATES[model]
    if model.startswith("deepseek") and not peak:
        pin, pcache, pout = pin / 2, pcache / 2, pout / 2
    cached = u.get("cached_tokens") or 0
    return round((((u.get("prompt_tokens") or 0) - cached) * pin + cached * pcache +
                  (u.get("completion_tokens") or 0) * pout) / 1e6, 4)


def oai_call(url, model, content, key, extra=None):
    """The chunk on an OpenAI-compatible API (Kimi, DeepSeek): one user message of text and images, JSON back. A rate
    limit (429), a timeout (408), a server error or a dropped connection is retried, slower each time; any other HTTP
    error raises Fatal at once. Usage is read defensively: nothing after the paid call may lose its text."""
    payload = {"model": model, "max_tokens": 32768, "messages": [{"role": "user", "content": content}], **(extra or {})}
    body = json.dumps(payload).encode("utf-8")
    t0, started = time.time(), dt.datetime.now(dt.timezone.utc)
    for attempt in range(4):
        req = urllib.request.Request(url, data=body, headers={"Authorization": f"Bearer {key}",
                                                              "Content-Type": "application/json"})
        try:
            resp = json.load(urllib.request.urlopen(req, timeout=900))
            break
        except urllib.error.HTTPError as e:
            detail = f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}"
            if e.code not in (408, 429) and e.code < 500:
                raise Fatal(detail) from e
            if attempt == 3:
                raise RuntimeError(detail) from e
        except Exception:
            if attempt == 3:
                raise
        time.sleep(15 * (attempt + 1))
    raw_u = resp.get("usage") or {}
    choice = (resp.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    det = raw_u.get("completion_tokens_details") or {}
    u = {"prompt_tokens": raw_u.get("prompt_tokens"), "completion_tokens": raw_u.get("completion_tokens"),
         "thinking_tokens": det.get("reasoning_tokens"),   # inside completion_tokens, not added again
         "cached_tokens": raw_u.get("prompt_cache_hit_tokens", raw_u.get("cached_tokens",
                                    (raw_u.get("prompt_tokens_details") or {}).get("cached_tokens"))),
         "estimated": True, "finish_reason": choice.get("finish_reason"), "block_reason": None,
         "served_model": resp.get("model"), "peak": deepseek_peak(started) if model.startswith("deepseek") else None,
         "reasoning_chars": len(msg.get("reasoning_content") or ""), "usage_raw": raw_u}
    try:
        u["cost"] = oai_cost(model, u, peak=u["peak"] is not False)
    except Exception:
        u["cost"] = None
    return msg.get("content"), u, round(time.time() - t0, 1)


def mmss(t):
    return f"{int(t // 60):02d}:{t % 60:04.1f}"


def cmd_frames(a):
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", a.video, "-vf", f"fps={a.fps},scale=768:-2",
                    "-q:v", "4", str(out / "f_%05d.jpg")], check=True)
    n = len(list(out.glob("f_*.jpg")))
    (out / "frames.json").write_text(json.dumps({"fps": a.fps, "count": n, "video": a.video}), encoding="utf-8")
    print(f"{n} frames at {a.fps} fps -> {out}")


def or_call(model, content, key):
    payload = {"model": model, "max_tokens": 16000, "usage": {"include": True},
               "response_format": {"type": "json_object"}, "messages": [{"role": "user", "content": content}]}
    t0 = time.time()
    for attempt in range(3):
        req = urllib.request.Request(OR_URL, data=json.dumps(payload).encode("utf-8"), headers={
            "Authorization": f"Bearer {key}", "Content-Type": "application/json", "X-Title": "AIDV video review"})
        try:
            resp = json.load(urllib.request.urlopen(req, timeout=900))
            break
        except Exception as e:                            # a dropped connection or a short read: retried
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))
    u = resp.get("usage") or {}
    if u.get("cost") is None:                             # the paid answer is kept; the missing cost is flagged in
        print(f"WARNING: no cost reported: {json.dumps(u)[:300]}", flush=True)   # the chunk's record (R149)
    return resp["choices"][0]["message"]["content"], u, round(time.time() - t0, 1)


def or_part(p):
    """A chunk part (text, or a JPEG's bytes) as OpenRouter's chat content."""
    if isinstance(p, str):
        return {"type": "text", "text": p}
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(p).decode()}}


class Fatal(Exception):
    """An error no retry fixes (a wrong model, a dead key): the run stops calling instead of failing chunk by chunk."""


def google_client():
    from google import genai
    from google.genai import types
    # the SDK sends no timeout at all unless given one, so one stalled read would park a worker for good (Fable, R108)
    return genai.Client(api_key=get_section("google")["api_key"], http_options=types.HttpOptions(timeout=900_000))


def google_call(model, parts, client):
    """The chunk on Google's own API (R262): text and JPEG parts in order, JSON back. Google reports tokens, not cost,
    so the cost is worked out from argon_rate and marked as an estimate. A rate limit (429), a timeout (408), a
    server error or a dropped connection is retried, slower each time; any other API error raises Fatal at once."""
    from google.genai import errors, types
    contents = [types.Part.from_text(text=p) if isinstance(p, str) else
                types.Part.from_bytes(data=p, mime_type="image/jpeg") for p in parts]
    cfg = types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=32768)
    t0 = time.time()
    for attempt in range(4):
        try:
            r = client.models.generate_content(model=model, contents=contents, config=cfg)
            break
        except errors.APIError as e:
            if e.code not in (408, 429) and e.code < 500:
                raise Fatal(str(e)[:300]) from e
            if attempt == 3:
                raise
            time.sleep(15 * (attempt + 1))
        except Exception:
            if attempt == 3:
                raise
            time.sleep(15 * (attempt + 1))
    # nothing after the paid call may lose its text: every field read defensively
    um = getattr(r, "usage_metadata", None)
    cand = (getattr(r, "candidates", None) or [None])[0]
    fb = getattr(r, "prompt_feedback", None)
    pin, pout = argon_rate()
    u = {"prompt_tokens": getattr(um, "prompt_token_count", None),
         "completion_tokens": getattr(um, "candidates_token_count", None),
         "thinking_tokens": getattr(um, "thoughts_token_count", None), "estimated": True,
         "finish_reason": str(getattr(cand, "finish_reason", None) or "") or None,
         "block_reason": str(getattr(fb, "block_reason", None) or "") or None}
    u["cost"] = round(((u["prompt_tokens"] or 0) * pin + ((u["completion_tokens"] or 0) +
                                                          (u["thinking_tokens"] or 0)) * pout) / 1e6, 4)
    try:
        text = r.text
    except Exception:                                     # a blocked reply can refuse .text
        text = None
    return text, u, round(time.time() - t0, 1)


def reply(text):
    """The reply's JSON object, or None when it isn't one (cut off, say)."""
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def parse(text):
    """The findings, or None when the reply isn't the JSON asked for (cut off, say): never read as 'no findings'."""
    o = reply(text)
    return o.get("findings", []) if isinstance(o, dict) else None


def cmd_argon(a):
    if a.via == "google":
        model = a.model or "gemini-4-argon"
        client = google_client()
        call = lambda parts: google_call(model, parts, client)  # noqa: E731
    else:
        model = a.model or "google/gemini-4-argon"
        key = get_section("openrouter")["api_key"]
        call = lambda parts: or_call(model, [or_part(p) for p in parts], key)  # noqa: E731
    review_frames(a, "argon_frames", "argon_chunks", a.via, model, call)


def cmd_oai(a):
    """Kimi or DeepSeek on the frames (R276): Argon's rubric, chunks and findings format, so they score like for like."""
    url, section, default = OAI[a.cmd]
    model = a.model or default
    key = get_section(section)["api_key"]
    extra = {"max_tokens": a.max_tokens}                 # reasoning counts against it: Flash thought 13,500 tokens
    if a.cmd == "kimi":                                   # over one frame in the R276 probe
        extra["reasoning_effort"] = a.effort              # K3 always reasons: low, high or max (its default)
    elif a.thinking:
        extra["thinking"] = {"type": a.thinking}
    if a.json_mode:
        extra["response_format"] = {"type": "json_object"}
    call = lambda parts: oai_call(url, model, [or_part(p) for p in parts], key, extra)  # noqa: E731
    review_frames(a, f"{model}_frames", f"{model}_chunks", a.cmd, model, call)


def review_frames(a, who, chunk_dir, via, model, call):
    """The frames in chunks of a.per, a.jobs at a time, each chunk's paid answer kept as it lands (a re-run skips it);
    then findings_<who>.json and costs_<who>.json. a.only limits the run to those chunks; a.max_usd stops new calls
    once the chunks called in this run have cost that much."""
    src, out = Path(a.frames_dir), Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    meta = json.loads((src / "frames.json").read_text(encoding="utf-8"))
    fps, frames = meta["fps"], sorted(src.glob("f_*.jpg"))
    chunks = [frames[i:i + a.per] for i in range(0, len(frames), a.per)]
    done_dir = out / chunk_dir                            # each paid chunk is kept as it lands; a re-run skips it
    done_dir.mkdir(exist_ok=True)
    stop, lock, errs = threading.Event(), threading.Lock(), []   # three chunks failing alike (an empty prepaid
                                                                 # balance) or one Fatal stops the calls
    only = {int(x) for x in str(a.only).split(",")} if getattr(a, "only", None) not in (None, "") else None
    cap, spent, wall = getattr(a, "max_usd", None), [0.0], time.time()

    def run(k):
        done = done_dir / f"chunk_{k:03d}.json"
        if done.exists():
            try:
                d = json.loads(done.read_text(encoding="utf-8"))
                c = d["cost"]
                if (c.get("via", "openrouter"), c.get("model", model)) != (via, model):
                    print(f"chunk {k}: kept from {c.get('via', 'openrouter')} {c.get('model', '?')}", flush=True)
                return k, d["findings"], c
            except (ValueError, KeyError):                # a record cut short: not done, so called again
                print(f"chunk {k}: unreadable record, calling again", flush=True)
        fs = chunks[k]
        t0 = (k * a.per) / fps
        if only is not None and k not in only:
            return k, None, {"chunk": k, "t0": t0, "skipped": True, "cost_usd": 0.0, "seconds": 0}
        if stop.is_set():
            return k, None, {"chunk": k, "t0": t0, "error": "not called: the run stopped (see the first error, or "
                             "--max-usd)", "cost_usd": 0.0, "seconds": 0}
        parts = [RUBRIC + f"\n\nYou see frames {mmss(t0)} to {mmss(t0 + len(fs) / fps)} of the video, {fps} frames a "
                 "second, each labelled with its time. There is no sound."]
        for i, f in enumerate(fs):
            parts += [f"Frame at {mmss((k * a.per + i) / fps)}", f.read_bytes()]
        try:
            text, u, secs = call(parts)
        except BaseException as e:                        # one failed chunk doesn't lose the others' paid results
            msg = str(e)[:300]
            with lock:
                errs.append(msg[:60])
                if isinstance(e, Fatal) or errs.count(msg[:60]) >= 3:
                    stop.set()
            return k, None, {"chunk": k, "t0": t0, "error": msg, "cost_usd": 0.0, "seconds": 0}
        fnd = parse(text)
        cost = {"chunk": k, "t0": t0, "frames": len(fs), "seconds": secs, "parsed": fnd is not None,
                "prompt_tokens": u.get("prompt_tokens"), "completion_tokens": u.get("completion_tokens"),
                "thinking_tokens": u.get("thinking_tokens"), "cost_usd": u.get("cost"),
                "cost_estimated": u.get("estimated", False), "via": via, "model": model,
                "finish_reason": u.get("finish_reason"), "block_reason": u.get("block_reason")}
        cost.update({x: u[x] for x in ("cached_tokens", "served_model", "peak", "reasoning_chars", "usage_raw")
                     if x in u})
        with lock:
            spent[0] += cost["cost_usd"] or 0
            if cap is not None and spent[0] >= cap:
                stop.set()
            with open(done_dir / "calls.jsonl", "a", encoding="utf-8") as led:   # every paid call, re-runs too
                led.write(json.dumps(cost) + "\n")
        if fnd is not None:
            tmp = done.with_suffix(".tmp")                # whole or absent: a re-run never reads half a record
            tmp.write_text(json.dumps({"findings": fnd, "cost": cost, "raw": text}, indent=1), encoding="utf-8")
            os.replace(tmp, done)
        else:
            (done_dir / f"chunk_{k:03d}.unparsed.txt").write_text(
                (text or "") + f"\n\n[finish_reason {cost['finish_reason']}, block_reason {cost['block_reason']}]",
                encoding="utf-8")
        return k, fnd, cost
    findings, costs, failed = [], [], []
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        for k, fs, c in ex.map(run, range(len(chunks))):
            if c.get("skipped"):                          # outside --only: neither called nor failed
                continue
            costs.append(c)
            if fs is None:
                failed.append(k)
                print(f"chunk {k}: FAILED ({c.get('error') or 'reply not JSON'}), ${c['cost_usd'] or 0:.4f}", flush=True)
                continue
            findings += fs
            print(f"chunk {k}: {len(fs)} finding(s), ${c['cost_usd'] or 0:.4f}" + ("" if c["cost_usd"] is not None
                  else " (cost NOT reported)") + f", {c['seconds']}s", flush=True)
    if failed:
        print(f"chunks {failed} failed: run again to retry only those")
    vias = sorted({c.get("via", "openrouter") for c in costs if c.get("frames")} or {via})
    (out / f"findings_{who}.json").write_text(json.dumps({"model": model, "via": vias[0] if len(vias) == 1 else vias,
                                                          "input": f"{fps} fps frames, 768 px, no sound",
                                                          "findings": findings}, indent=1), encoding="utf-8")
    (out / f"costs_{who}.json").write_text(json.dumps(costs, indent=1), encoding="utf-8")
    print(f"{len(findings)} findings, ${sum(c['cost_usd'] or 0 for c in costs):.3f}, "
          f"{sum(c['seconds'] for c in costs):.0f}s of calls, {time.time() - wall:.0f}s wall")


def cmd_gemini(a):
    from google import genai
    from google.genai import types
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    client = google_client()
    t0 = time.time()
    f = client.files.upload(file=a.video)
    try:
        gemini_review(a, client, f, out, t0, types)
    finally:
        try:
            client.files.delete(name=f.name)              # the upload isn't kept at Google, whatever happened
        except Exception:
            pass


GEMINI_MAX_OUT = 32768                                    # the reply's tokens, thinking included (billed as output)


def gemini_review(a, client, f, out, t0, types):
    while f.state and f.state.name == "PROCESSING":       # the video is processed before it can be used
        time.sleep(10)
        f = client.files.get(name=f.name)
    if f.state and f.state.name != "ACTIVE":
        raise SystemExit(f"upload failed: {f.state}")
    # R289: a prompt of the test's own, and text the reviewer reads beside the video (the edit as text, a transcript)
    text = (Path(a.prompt).read_text(encoding="utf-8") if a.prompt else RUBRIC) + \
        "\n\nYou are given the whole video, with its sound."
    for c in a.context or []:
        text += "\n\n" + Path(c).read_text(encoding="utf-8")
    if a.max_usd is not None:                             # counting is free; the reply is taken at its longest (an
        pin, pout = argon_rate() if a.model == "gemini-4-argon" else (4.0, 18.0)   # 8,000-token guess let a call
        n = client.models.count_tokens(model=a.model, contents=[f, text]).total_tokens   # pass that could cost more
        est = (n * pin + GEMINI_MAX_OUT * pout) / 1e6     # than the cap: Fable, R108)
        if est > a.max_usd:
            raise SystemExit(f"{n} prompt tokens: up to ${est:.2f}, over --max-usd={a.max_usd}")
    r = client.models.generate_content(model=a.model, contents=[f, text], config=types.GenerateContentConfig(
                                           response_mime_type="application/json", max_output_tokens=GEMINI_MAX_OUT))
    um = r.usage_metadata
    secs = round(time.time() - t0, 1)
    usage = {"prompt_tokens": um.prompt_token_count, "completion_tokens": um.candidates_token_count,
             "thinking_tokens": getattr(um, "thoughts_token_count", None), "seconds": secs}
    # Google reports tokens, not cost: DeepThink's table ($2 / $12 per million for gemini-3.1-pro-preview, corrected
    # there 2026-10-17), and Gemini Pro's long-context tier (twice the input, 1.5x the output) above 200,000 prompt
    # tokens; gemini-4-argon has one rate at any length (argon_rate)
    long_ctx = (usage["prompt_tokens"] or 0) > 200_000
    pin, pout = argon_rate() if a.model == "gemini-4-argon" else (4.0, 18.0) if long_ctx else (2.0, 12.0)
    usage["cost_usd_estimate"] = round(((usage["prompt_tokens"] or 0) * pin + ((usage["completion_tokens"] or 0) +
                                        (usage["thinking_tokens"] or 0)) * pout) / 1e6, 4)
    who = a.who
    (out / f"raw_{who}.txt").write_text(r.text or "", encoding="utf-8")   # the paid reply, kept whatever its shape
    obj = reply(r.text)
    findings = obj.get("findings", []) if isinstance(obj, dict) else None
    usage["parsed"] = findings is not None
    (out / f"findings_{who}.json").write_text(json.dumps({"model": a.model, "input": "the video with sound (Google's "
                                                          "default sampling)", "prompt": a.prompt or "RUBRIC",
                                                          "context": a.context or [], "findings": findings or [],
                                                          "reply": obj}, indent=1), encoding="utf-8")
    (out / f"costs_{who}.json").write_text(json.dumps(usage, indent=1), encoding="utf-8")
    print(f"{len(findings) if findings is not None else 'UNPARSED'} findings; usage {json.dumps(usage)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    f = sp.add_parser("frames")
    f.add_argument("video")
    f.add_argument("out_dir")
    f.add_argument("--fps", type=float, default=5)
    def frame_route(name):
        p = sp.add_parser(name)
        p.add_argument("frames_dir")
        p.add_argument("out_dir")
        p.add_argument("--per", type=int, default=60)
        p.add_argument("--jobs", type=int, default=6)
        p.add_argument("--only", default=None)            # e.g. 0 or 0,1: those chunks alone (a pilot)
        p.add_argument("--max-usd", type=float, default=None)
        p.add_argument("--model", default=None)
        return p
    g = frame_route("argon")
    g.add_argument("--via", choices=("google", "openrouter"), default="google")   # R262: Google's own API
    # --model: gemini-4-argon on Google, google/gemini-4-argon on OpenRouter
    k = frame_route("kimi")                               # R276: kimi-k3 by default
    k.add_argument("--max-tokens", type=int, default=32768)
    k.add_argument("--effort", choices=("low", "high", "max"), default="high")
    k.add_argument("--json-mode", action="store_true")    # response_format json_object (parse() copes without it)
    d = frame_route("deepseek")                           # R276: deepseek-flash by default (V4 Pro reads no images)
    d.add_argument("--max-tokens", type=int, default=65536)
    d.add_argument("--thinking", choices=("enabled", "disabled"), default=None)   # None: the API's default
    d.add_argument("--json-mode", action="store_true")
    v = sp.add_parser("gemini")
    v.add_argument("video")
    v.add_argument("out_dir")
    v.add_argument("--model", default="gemini-3.1-pro-preview")
    v.add_argument("--prompt", default=None)              # R289: a prompt file in place of RUBRIC
    v.add_argument("--context", action="append")          # text files read beside the video, in order
    v.add_argument("--who", default="gemini_video")       # the output files' name
    v.add_argument("--max-usd", type=float, default=None)   # refused before the call when the estimate passes it
    a = ap.parse_args(argv)
    if a.cmd in ("kimi", "deepseek") and a.max_usd is not None:   # a model RATES doesn't price never trips the cap
        model = a.model or OAI[a.cmd][2]                   # (Fable 2026-10-28, finding 4)
        if model not in RATES:
            raise SystemExit(f"--max-usd needs a price for {model}: add it to RATES first")
    {"frames": cmd_frames, "argon": cmd_argon, "gemini": cmd_gemini, "kimi": cmd_oai, "deepseek": cmd_oai}[a.cmd](a)


if __name__ == "__main__":
    main()
