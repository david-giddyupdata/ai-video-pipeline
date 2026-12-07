"""Moves an exercise's pip_keep_clear.json onto a new approved sequence, by its lines (R261: no hand step per round).

    python tools/rederive_keep_clear.py exercises/<ex>/pip_keep_clear.json <old plan.json> <new plan.json>
           --approved=<new approved folder's name> [--dry]
    python tools/rederive_keep_clear.py exercises/<ex>/pip_keep_clear.json --check   # the warning below, nothing else

A list with `planned` items and an empty `items` gets a WARNING naming the file and the count: the oval's placement
reads only `items`, so it keeps clear of none of them and there is nothing here to move (docs/INTERVENTIONS.md D2). A
warning only: the run carries on.

Each item's t0 and t1 are times on the old approved sequence, which are its source round's plan times. Each is tied
to the narration line it falls in (or the gap after it) on the old plan, and put at the same place on the new plan:
inside a line, at the same offset from its start, capped at the line's new length; in the gap after a line, at the
same offset after its new end, never past the next line's new start (or the new plan's end); before the first line,
at the same offset before its new start. A line the new plan lacks stops the run, and so does a file already moved
to --approved (no second move). The old file is kept beside it as pip_keep_clear.<old approved>.json; the new one
names the new approved folder and says it was re-derived. Boxes are recording px and don't move. An item that ends
up under one frame long is reported.
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path


def spans(plan):
    """[(line_id, start, end)] in edit seconds, in order."""
    out = [(n["line_id"], n["start"], n["start"] + n["length"]) for n in plan["narration"]]
    return sorted(out, key=lambda s: s[1])


def anchor(t, old):
    """Where t sits on the old plan: (line_id, "in" or "after", offset): inside a line, its offset from the line's
    start; in the gap after a line, its offset after the line's end; before the first line, a negative offset from
    its start."""
    before = [s for s in old if s[1] <= t + 1e-6]
    if not before:
        return old[0][0], "in", t - old[0][1]
    lid, a, b = before[-1]
    return (lid, "in", t - a) if t <= b + 1e-6 else (lid, "after", t - b)


def place(lid, where, off, new, end_s=float("inf")):
    i = next((k for k, s in enumerate(new) if s[0] == lid), None)
    if i is None:
        raise SystemExit(f"line {lid} isn't in the new plan: re-derive this item by hand")
    _, a, b = new[i]
    if where == "in":
        return round(max(0.0, a + min(off, b - a)), 4)
    nxt = new[i + 1][1] if i + 1 < len(new) else end_s
    return round(min(b + off, nxt), 4)


def planned_only(kc, path):
    """The warning for a list whose `items` is empty while `planned` isn't, else None."""
    n = len(kc.get("planned") or [])
    if n and not kc.get("items"):
        return (f"WARNING: {path} has {n} planned item{'' if n == 1 else 's'} and an empty items: the oval keeps clear of "
                "none of them and nothing moves. Fill items from the steps before any review (CREATE_A_VIDEO stage 10).")
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("keep_clear")
    ap.add_argument("old_plan", nargs="?")
    ap.add_argument("new_plan", nargs="?")
    ap.add_argument("--approved")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--check", action="store_true", help="only warn of a list with planned items and no items")
    a = ap.parse_args(argv)
    if not a.check and not (a.old_plan and a.new_plan and a.approved):
        ap.error("old_plan, new_plan and --approved are needed to move a list (--check only warns)")
    kc_p = Path(a.keep_clear)
    kc = json.loads(kc_p.read_text(encoding="utf-8"))
    warning = planned_only(kc, kc_p)
    if warning:
        print(warning)
    if a.check:
        return
    if kc.get("approved") == a.approved:
        raise SystemExit(f"{kc_p} is already on {a.approved}: moving it again would shift every time twice")
    old = spans(json.loads(Path(a.old_plan).read_text(encoding="utf-8")))
    new_plan = json.loads(Path(a.new_plan).read_text(encoding="utf-8"))
    new = spans(new_plan)
    end_s, fps = new_plan.get("duration_s", float("inf")), new_plan.get("fps", 30)
    for it in kc["items"]:
        moved = {}
        for k in ("t0", "t1"):
            lid, where, off = anchor(it[k], old)
            moved[k] = place(lid, where, off, new, end_s)
            it.setdefault("anchors", {})[k] = {"line": lid, where: round(off, 4)}
        short = "  (UNDER ONE FRAME: check it by hand)" if moved["t1"] - moved["t0"] < 1 / fps else ""
        print(f"{it['what'][:60]:60} {it['t0']:8.2f}-{it['t1']:8.2f} -> {moved['t0']:8.2f}-{moved['t1']:8.2f}{short}")
        it["t0"], it["t1"] = moved["t0"], moved["t1"]
    if a.dry:
        return
    old_name = kc.get("approved", "old")
    keep = kc_p.with_name(f"{kc_p.stem}.{old_name}.json")
    if keep.exists():
        raise SystemExit(f"{keep} exists: an earlier move kept it; not overwriting it")
    shutil.copy2(kc_p, keep)
    kc["about"] = (kc.get("about", "") + f" Re-derived from {old_name} to {a.approved} by tools/rederive_keep_clear.py "
                   "(each time kept at its place against its narration line; anchors give the line).").strip()
    kc["approved"] = a.approved
    tmp = kc_p.with_suffix(".tmp")                       # whole or not at all
    tmp.write_text(json.dumps(kc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, kc_p)
    print(f"{len(kc['items'])} items -> {kc_p} (the old file kept as {keep.name})")


if __name__ == "__main__":
    sys.exit(main())
