"""Speed build (b), 2026-11-14: the final's sound checked before its picture is drawn.

07-B's first final r4 failed S4 (heard silence over its stop) only after its stage clips and its picture were made:
11 minutes for a verdict its sound alone gives. The sound needs no picture (final_remotion.sound mixes the two XMLs'
audio clips), so final_remotion now mixes first and runs, on that lossless mix:
  * S4 (pipeline.edit.s4_heard.check_mp4, R25, R473): heard silence from a last word to the next first word;
  * R572 without the hearing (pipeline.edit.r572.final_findings, hear=False): a click before a line's first word, a
    drop-out inside a line (the heard repeat test stays on the MP4, after the render, as before).
A stop here ends the final before the picture (audio_gate.json, exit 1). The same checks run again on the MP4 after
the render, as they always did: the gate only stops earlier, it never passes anything the MP4's checks would stop.
The mix it made is the one the MP4 gets (finish uses it, so the sound is mixed once).

AIDV_AUDIO_GATE=0 turns it off.
"""
import json
import os
import re
import time
from pathlib import Path


def enabled():
    return os.environ.get("AIDV_AUDIO_GATE", "1") != "0"


def clear_stale(out, mp4):
    """A gate stop leaves no earlier attempt's verdict behind (Fable A1): the MP4, limiter.json and render.json
    removed, checks_remotion.json moved to checks_remotion.before_gate.json (tools/video_round.py reads the folder's
    checks_remotion.json)."""
    out = Path(out)
    for p in (Path(mp4), out / "limiter.json", out / "render.json"):
        p.unlink(missing_ok=True)
    c = out / "checks_remotion.json"
    if c.exists():
        os.replace(c, out / "checks_remotion.before_gate.json")


MARGIN_S = 0.03                  # Fable A2: the mix is measured before the limiter and the AAC encode, the MP4 after;
MARGIN_DB = 3.0                  # a reading this close to a stop's line is left to the MP4's checks (listed, not a stop)
LOUDEST = re.compile(r"loudest (-?\d+(?:\.\d+)?) dB")


def borderline_dropout(f, silent_db):
    """An R572 drop-out whose loudest window is within MARGIN_DB of the silence line: the encode can move it."""
    m = LOUDEST.search(f.get("what", ""))
    return f.get("check") == "voice_dropout" and m is not None and float(m.group(1)) > silent_db - MARGIN_DB


def run(out, ctx, stems):
    """S4 and R572 (no hearing) on stems["mix"]. {"ok", "stops": [text], "borderline": [text], "s4": ..., "r572":
    ...}; written to out/audio_gate.json. A check that can't measure is a stop (never a silent pass); a reading
    within the margin of a stop's line is listed for the MP4's checks to decide."""
    from pipeline.edit import r572, s4_heard
    out, t0 = Path(out), time.time()
    plan, fps, mix = ctx["plan"], ctx["sp"]["fps"], Path(stems["mix"])
    stops, near, res = [], [], {"source": str(mix)}
    try:
        events = json.loads((out / "sound_events.json").read_text(encoding="utf-8")).get("final") or []
        s4 = s4_heard.check_mp4(mix, events, plan, fps, cache=out / "audio_gate_s4.npz")
        res["s4"] = {k: v for k, v in s4.items() if k != "listed"}
        line = s4.get("stop_at")
        for g, s in zip(s4.get("gaps") or [], s4.get("stops") or []):
            (near if line is not None and g.get("gap", 1e9) <= line + MARGIN_S else stops).append(f"S4: {s}")
        stops += [f"S4: {s}" for s in (s4.get("stops") or [])[len(s4.get("gaps") or []):]]
    except Exception as err:                                   # noqa: BLE001
        res["s4"] = {"ok": False, "error": repr(err)}
        stops.append(f"S4 not measured on the mix ({err!r})")
    try:
        r = r572.final_findings(out, plan, fps, mp4=mix, hear=False)
        res["r572"] = {k: v for k, v in r.items() if k != "findings"}
        if r.get("skipped"):
            stops.append(f"R572 not measured on the mix ({r['skipped']})")
        for f in r.get("findings") or []:
            text = f"R572: {(f['tc'] + ' ') if f.get('tc') else ''}{f['rule']} {f['check']}: {f['what']}"
            (near if borderline_dropout(f, r572.SILENT_DB) else stops).append(text)
    except Exception as err:                                   # noqa: BLE001
        res["r572"] = {"ok": False, "error": repr(err)}
        stops.append(f"R572 not measured on the mix ({err!r})")
    res.update(ok=not stops, stops=stops, borderline=near, took_s=round(time.time() - t0, 1))
    for s in near:
        print(f"audio gate, borderline (the MP4's checks decide): {s}")
    (out / "audio_gate.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    for s in stops:
        print(f"AUDIO GATE STOP: {s}")
    print(f"audio gate (S4, R572 on the mix before the picture): {'pass' if not stops else f'{len(stops)} stop(s)'}"
          f" in {res['took_s']} s")
    return res
