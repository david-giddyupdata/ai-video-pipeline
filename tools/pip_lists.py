"""Write an exercise's pip_keep_clear.json and pip_presence.json from a short spec, timed on a plan (CREATE_A_VIDEO
stage 10: both lists written from the steps before any review).

    python tools/pip_lists.py <run dir> <exercise dir> [--approved=overlays_review_r1]

Reads <exercise dir>/pip_spec.json:
    {"keep_clear": [{"what": "...", "box": [x0, y0, x1, y1], "from": "<step id>", "to": "<step id>"[, "to_in": <s>][, "from_in": <s>]},
                    {"what": "...", "free": "br|bl|tr|tl", "from": ..., "to": ...},   # F5: no box; see below
                    ...],
     "presence":   [{"step": "<step id>", "from": "<first words>"[, "to": "<first words of its last sentence>"], "kind": "part|idea", "tier": 1, "why": "..."}]}
Boxes are recording px; "from" and "to" are step ids whose lines' starts on the plan bound the item: it runs from the
start of "from"'s line to the start of "to"'s, so "from" == "to" covers none of the line (a WARNING says so). "to":
"end" runs to the plan's end. "to_in": <s> (V01B) ends it that many plan seconds after the start of "to"'s line instead
(plan time: a beat inside the line counts), for a box that must cover a last voiced line up to its last words without
meeting the outro's oval as "end" would. It is seconds on one voicing: each run prints its margin to the line's end, so
a re-voiced line's change shows in the round's log. "from_in": <s> (V05B) starts it that many plan seconds after the
start of "from"'s line (at least 0, under the line's length), for a box that only appears partway through its line (a
dialog opened by a click late in the line), so the oval may stay over the line's first seconds. The placement already
blocks a box two fades (0.6 s) before its start (pipeline.edit.pip), so don't pad "from_in" for them; each run prints
it, so a re-voiced line that moves the click shows in the round's log. An item with "free": "<corner>" and no box (F5) says that corner
shows nothing the lines from "from" to "to" are about, though a framed whole covers it: the oval's placement doesn't
count the whole there (pipeline.edit.pip.free_windows; everything else still counts). Writes both files with their
anchors, as
tools/rederive_keep_clear.py and tools/move_presence.py expect.
"""
import json
import sys
from pathlib import Path


def to_in(k, lid, lengths):
    """A keep-clear item's "to_in" in seconds (0.0 without one), checked: a number, not with "to": "end", inside the
    "to" line (above 0, at most its length). Prints the margin left to the line's end (Fable on to_in, S2)."""
    if k.get("to_in") is None:
        if "to_in" in k:
            raise SystemExit(f"pip_spec.json: {k['what']!r}: \"to_in\" is null; give seconds or leave it out")
        return 0.0
    try:
        into = float(k["to_in"])
    except (TypeError, ValueError):
        raise SystemExit(f"pip_spec.json: {k['what']!r}: \"to_in\" {k['to_in']!r} isn't a number of seconds")
    if k["to"] == "end":
        raise SystemExit(f"pip_spec.json: {k['what']!r}: \"to_in\" goes with a step's \"to\", not \"end\"")
    length = lengths[lid(k["to"])]
    if not 0 < into <= length:                          # (NaN fails this too)
        raise SystemExit(f"pip_spec.json: {k['what']!r}: \"to_in\" {into} is outside {lid(k['to'])}'s line "
                         f"(0 to {length:.2f} s)")
    print(f"  {k['what'][:50]!r}: ends {length - into:.2f} s before {lid(k['to'])}'s end (to_in {into:g} of "
          f"{length:.2f} s)")
    return into


def from_in(k, lid, lengths):
    """A keep-clear item's "from_in" in seconds (0.0 without one), checked: a number inside the "from" line (0 up to
    its length). V05B: the mirror of to_in for an item that only appears partway through its line."""
    if k.get("from_in") is None:
        if "from_in" in k:
            raise SystemExit(f"pip_spec.json: {k['what']!r}: \"from_in\" is null; give seconds or leave it out")
        return 0.0
    try:
        into = float(k["from_in"])
    except (TypeError, ValueError):
        raise SystemExit(f"pip_spec.json: {k['what']!r}: \"from_in\" {k['from_in']!r} isn't a number of seconds")
    length = lengths[lid(k["from"])]
    if not 0 <= into < length:                          # (NaN fails this too)
        raise SystemExit(f"pip_spec.json: {k['what']!r}: \"from_in\" {into} is outside {lid(k['from'])}'s line "
                         f"(at least 0, under {length:.2f} s)")
    print(f"  {k['what'][:50]!r}: starts {into:.2f} s into {lid(k['from'])}'s line (from_in, of {length:.2f} s)")
    return into


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    approved = next((a.split("=", 1)[1] for a in argv if a.startswith("--approved=")), "overlays_review_r1")
    run, ex = Path(args[0]), Path(args[1])
    plan = json.loads((run / "edit_plan.json").read_text(encoding="utf-8"))
    spec = json.loads((ex / "pip_spec.json").read_text(encoding="utf-8"))
    starts = {n["line_id"]: n["start"] for n in plan["narration"]}
    lengths = {n["line_id"]: n["length"] for n in plan["narration"]}
    prefix = next(iter(starts)).split(".", 1)[0]
    def lid(step):
        if f"{prefix}.{step}" not in starts:            # a bare KeyError named nothing (Fable r2, 7)
            raise SystemExit(f"pip_spec.json names step {step!r}, and the plan has no line {prefix}.{step}")
        return f"{prefix}.{step}"
    end = plan["duration_s"]
    items = []
    for k in spec["keep_clear"]:
        into0 = from_in(k, lid, lengths)                   # V05B: seconds into the "from" line (0: its start)
        t0 = starts[lid(k["from"])] + into0
        into = to_in(k, lid, lengths)                      # V01B: seconds into the "to" line (0: its start)
        t1 = end if k["to"] == "end" else starts[lid(k["to"])] + into
        if t1 <= t0:                                       # Fable on to_in, S1: "from" == "to" blocks one frame
            print(f"WARNING: pip_spec.json: {k['what']!r} ends at {t1:.2f} s, not after its start ({t0:.2f} s): the "
                  "oval keeps clear of it for none of its line; give it a later \"to\" or a \"to_in\" (or an earlier \"from_in\")")
        anchors = {"t0": {"line": lid(k["from"]), "in": round(into0, 4)}}
        if k["to"] != "end":
            anchors["t1"] = {"line": lid(k["to"]), "in": round(into, 4)}
        if k.get("free"):                                  # F5: a corner a framed whole leaves free (pip.free_windows)
            if "box" in k:
                raise SystemExit(f"pip_spec.json: {k['what']!r}: \"free\" names a corner, so no \"box\"")
            items.append({"what": k["what"], "free": k["free"], "t0": round(t0, 3), "t1": round(t1, 3),
                          "anchors": anchors})
            continue
        items.append({"what": k["what"], "box_src": k["box"], "t0": round(t0, 3), "t1": round(t1, 3),
                      "anchors": anchors})
    keep = {"about": f"What the oval keeps clear of, written by Claude from the steps and the plan "
                     f"({run.name}; tools/pip_lists.py). Times are seconds on the main body's plan; boxes recording "
                     f"px; the anchors re-derive them.", "approved": approved, "items": items}
    pres = {"about": f"Presence moments, drafted by Claude from the lines (P55): each part's start, each new idea "
                     f"(tools/pip_lists.py).", "approved": approved,
            "moments": [{"line_id": lid(m["step"]), "from": m["from"], "kind": m["kind"], "tier": m["tier"],
                         "why": m.get("why", ""), **({"to": m["to"]} if m.get("to") else {})}   # F5: "to", the
                        for m in spec["presence"]]}                     # first words of its last sentence (pip.presence)
    (ex / "pip_keep_clear.json").write_text(json.dumps(keep, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (ex / "pip_presence.json").write_text(json.dumps(pres, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(items)} keep-clear items, {len(pres['moments'])} presence moments -> {ex}")


if __name__ == "__main__":
    main(sys.argv[1:])
