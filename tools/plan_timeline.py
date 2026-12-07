"""The edit written out as text, for a reviewer who would otherwise catch it only at a frame a second (R289): every
line, camera move, click, mark, overlay, caption move and avatar span, and each repeat's rest played sped up or
dissolved over (R304), with times on the video's own clock and the words being spoken at each. None of the planner's
reasons (notes, waivers, what a line is about, the overlay round's sources), so a reviewer judges the edit rather than
agreeing with it.

    python tools/plan_timeline.py <approved plan.json> <out.md> [--cards=<overlay round>/cards.json]
        [--pip=<pip round>/pip_spans.json] [--final=<final folder>]

With --final the times are on the final MP4 (the main body at its layout's nest_at; final_report.json and
stage_plan.json there) and the intro and outro are described; without it, on the main body's own clock.
"""
import argparse
import json
import re
from pathlib import Path

SPOTS = {"br": "bottom-right", "bl": "bottom-left", "tr": "top-right", "tl": "top-left"}
TEXT_KEYS = ("kicker", "title", "term", "meaning", "label")


def mmss(t):
    m, s = divmod(round(max(t, 0.0), 1), 60)        # rounded first: 419.97 s is 07:00.0, not 06:60.0
    return f"{int(m):02d}:{s:04.1f}"


def box(a, b=None):
    """[x0, y0, x1, y1] from a box or two corners, whole pixels."""
    v = [a["x"], a["y"], b["x"], b["y"]] if b else a
    return "[" + ", ".join(str(round(x)) for x in v) + "]"


class Lines:
    def __init__(self, plan):
        self.n = sorted(plan["narration"], key=lambda n: n["start"])

    def at(self, t):
        """The words spoken at t, or the next line's start when t falls between lines."""
        for n in self.n:
            text = n.get("display_text") or n.get("text", "")
            if n["start"] - 0.05 <= t <= n["start"] + n["length"]:
                return f'during "{text}"'
            if n["start"] > t:
                return f'before "{text[:70]}{"..." if len(text) > 70 else ""}"'
        return "after the last line"


def narration(plan, T):
    out = ["## Narration (each line, as spoken)\n"]
    for n in sorted(plan["narration"], key=lambda n: n["start"]):
        out.append(f"- {T(n['start'])} to {T(n['start'] + n['length'])}  {n.get('display_text') or n.get('text', '')}")
    return out + [""]


def camera(plan, W, H, T, L):
    out = ["## Camera\n", "Each key is where the camera is at that time; it moves smoothly from one key to the next, "
           "and two equal keys in a row are a hold. The view is the part of the recording shown full frame.\n"]
    prev = None
    for k in plan.get("camera") or []:
        if k["t"] < 0:
            continue
        cur = (round(k["s"], 3), round(k["x"]), round(k["y"]))
        hw, hh = W / 2 / k["s"], H / 2 / k["s"]
        view = box([k["x"] - hw, k["y"] - hh, k["x"] + hw, k["y"] + hh])
        same = " (hold)" if cur == prev else ""
        out.append(f"- {T(k['t'])}  {k['s']:.2f}x, view {view}{same}; {L.at(k['t'])}")
        prev = cur
    return out


def clicks(plan, T, L):
    tg = {}
    for c in plan.get("click_targets") or []:
        tg.setdefault(c["step"], c["box"])
    out = ["\n## Clicks\n"]
    for c in plan["cursor"]["clicks"]:
        b = tg.get(c["step"])
        out.append(f"- {T(c['t'])}  click at ({round(c['at']['x'])}, {round(c['at']['y'])})"
                   f"{f' on the element at {box(b)}' if b else ''}; {L.at(c['t'])}")
    return out


def marks(plan, T, L):
    out = ["\n## Marks (drawn over the recording; they move with the camera)\n"]
    for m in sorted((plan.get("marks") or {}).get("layers") or [], key=lambda m: m["draw0"]):
        if m["kind"] == "arrow":
            what = f"an arrow from ({round(m['from']['x'])}, {round(m['from']['y'])}) to " \
                   f"({round(m['to']['x'])}, {round(m['to']['y'])})"
        elif m["kind"] == "highlight":
            what = "the rest of the screen dimmed around " + ", ".join(
                box(e["from"], e["to"]) for e in [m] + (m.get("extra") or []))
        else:
            what = f"a {m['kind']} outline around {box(m['from'], m['to'])}"
        out.append(f"- {T(m['draw0'])} to {T(m['fade1'])}  {what}; {L.at(m['draw0'])}")
    return out


def overlays(cards, T, L):
    out = ["\n## Overlays (graphics over the screen, in screen pixels)\n"]
    for c in sorted(cards, key=lambda c: c["layer"]["t0"]):
        ly = c["layer"]
        text = [f'{k} "{ly[k]}"' for k in TEXT_KEYS if ly.get(k)]
        if ly.get("lines"):
            text.append("lines: " + " / ".join(x.strip() for x in ly["lines"]))
        items = [f'"{i["text"]}" at {T(i["at"])}' for i in ly.get("items") or [] if i.get("text") and i.get("at")]
        if items:
            text.append("parts lit: " + ", ".join(items))
        b = ly.get("box")
        where = f" in {box([b['x'], b['y'], b['x'] + b['w'], b['y'] + b['h']])}" if isinstance(b, dict) else ""
        # what it shows comes from its own text fields only: the round's description ("the shivering cloud (F5, look
        # A)", "Section A's spice jars") names how it was made and other videos (Fable, R108)
        out.append(f"- {T(ly['t0'])} to {T(ly['t1'])}  {ly.get('layout', 'overlay').replace('_', ' ')}{where}: "
                   f"{'; '.join(text) or 'a picture, no text'}; {L.at(ly['t0'])}")
    return out


def repeats(plan, T, L):
    """R304: each repeat's rest as the picture plays it (only in a plan that has one, so other plans' text is as it
    was): sped up or a dissolve, and the finished state held."""
    out = ["\n## Repeated steps, summarised (the rest of the items, not narrated)\n"]
    for r in plan.get("repeats") or []:
        how = (f"their recording ({r['kept_s']:.1f} s) sped up {r['speed']:g}x" if r["mode"] == "speed" else
               f"a {r['transition']['s']:.1f} s dissolve to the finished state ({r['kept_s']:.1f} s of recording "
               "not shown; no pointer)")
        out.append(f"- {T(r['t0'])} to {T(r['settled'])}  {', '.join(r['items'])}: {how}; {L.at(r['t0'])}")
        out.append(f"- {T(r['settled'])} to {T(r['t1'])}  the finished state, held; {L.at(r['settled'])}")
    return out


def captions(plan, T):
    out = ["\n## Captions (burned in; where they sit, each time they move)\n"]
    last = None
    for c in plan["captions"]["cues"]:
        w = (c.get("pos") or {}).get("where", "bottom-centre")   # plan.ts: pos is optional (the default spot)
        if w != last:
            out.append(f"- {T(c['start'])}  {w}")
            last = w
    return out


def pip(spans, T):
    b = spans["box"]
    out = [f"\n## The presenter's oval (picture in picture, {b['oval_px'][0]}x{b['oval_px'][1]} px, in a corner or "
           "hidden)\n"]
    for s in spans["spans"]:
        where = "hidden (voice only)" if s["spot"] == "hidden" else f"{SPOTS[s['spot']]} corner"
        out.append(f"- {T(s['start'])} to {T(s['end'])}  {where}")
    return out


def bookends(final, fps):
    L, sp = final["report"]["layout"], final["stage"]
    out = ["## Intro and outro\n"]
    for ly in sorted(L.get("layers") or [], key=lambda x: x["start"]):
        out.append(f"- {mmss(ly['start'] / fps)} to {mmss(ly['end'] / fps)}  {ly['what']}")
    for part in ("intro", "outro"):
        rows = ((sp.get(part) or {}).get("card") or {}).get("rows") or []
        if rows:
            out.append(f"- the {part} card's rows: " + " / ".join(("  " * r.get("level", 0)) + r["text"] for r in rows))
    out.append(f"- the main body (the screen recording) runs {mmss(L['nest_at'] / fps)} to "   # outro_at is 0.8 s
               f"{mmss((L['nest_at'] + L['N']) / fps)}, the outro fading in over its last moments; "  # before its end

               f"the logo from {mmss(L['logo_at'] / fps)} to the end, {mmss(L['end'] / fps)}\n")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("plan")
    ap.add_argument("out")
    ap.add_argument("--cards")
    ap.add_argument("--pip")
    ap.add_argument("--final")
    a = ap.parse_args(argv)
    rd = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))
    plan = rd(a.plan)
    fps, W, H = plan["fps"], plan["width"], plan["height"]
    final = {"report": rd(Path(a.final) / "final_report.json"), "stage": rd(Path(a.final) / "stage_plan.json")} \
        if a.final else None
    off = final["report"]["layout"]["nest_at"] / fps if final else 0.0
    T = lambda t: mmss(t + off)
    L = Lines(plan)
    head = [f"# The edit as text\n", f"Times are MM:SS.s from the start of the video "
            f"({'the final, intro included' if final else 'the main body'}). Boxes are [x0, y0, x1, y1] in the "
            f"recording's pixels ({W}x{H}, x right, y down) unless an overlay's box says screen pixels.\n"]
    body = (bookends(final, fps) if final else []) + narration(plan, T) + camera(plan, W, H, T, L) + clicks(plan, T, L) + marks(plan, T, L)
    if plan.get("repeats"):                              # R304 (absent from other plans: their text unchanged)
        body += repeats(plan, T, L)
    if a.cards:
        body += overlays(rd(a.cards), T, L)
    body += captions(plan, T)
    if a.pip:
        body += pip(rd(a.pip), T)
    Path(a.out).write_text("\n".join(head + body) + "\n", encoding="utf-8")
    print(f"{a.out}: {len(body)} rows")


if __name__ == "__main__":
    main()
