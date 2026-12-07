"""Moves an exercise's pip_presence.json onto a new approved overlay round (R261: no hand step per round).

    python tools/move_presence.py exercises/<ex>/pip_presence.json --approved=<new approved folder's name> [--dry]

The presence list (P55, R237) names its moments by words in the lines, not by times, so a new round needs only a check
that every moment's line is still voiced and its `from` and `to` words are still in it (lines.json beside the file,
the words as `pipeline.edit.pip.presence` finds them). Any miss stops the run; nothing is written. The old file is kept
beside it as pip_presence.<old approved>.json; the new one names the new folder. Round 2 of Athena and S3
(2026-10-28): `pipeline.edit.pip` refused round 1's file for overlays_review_r4, and the chain stopped.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path


def misses(doc, lines):
    """The moments whose line or words aren't in lines.json: ["<line_id> <field> <words>", ...]."""
    out = []
    for m in doc.get("moments", []):
        line = lines.get(m["line_id"])
        if not line:
            out.append(f"{m['line_id']}: not in lines.json")
            continue
        text = line.get("display_text") or line.get("text") or ""
        for k in ("from", "to"):
            if m.get(k) and m[k] not in text:
                out.append(f"{m['line_id']} {k} {m[k]!r}: not in the line")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--approved", required=True)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()
    p = Path(a.path)
    doc = json.loads(p.read_text(encoding="utf-8"))
    if doc.get("approved") == a.approved:
        print(f"{p} already names {a.approved}")
        return
    bad = misses(doc, json.loads((p.parent / "lines.json").read_text(encoding="utf-8")))
    if bad:
        sys.exit("the presence list's words don't match the lines; nothing moved:\n  " + "\n  ".join(bad))
    old = doc.get("approved", "unknown")
    if a.dry:
        print(f"would move {len(doc.get('moments', []))} moments from {old} to {a.approved}")
        return
    shutil.copyfile(p, p.with_name(f"{p.stem}.{old}.json"))
    doc["approved"] = a.approved
    doc["about"] = doc.get("about", "") + (f" Moved to {a.approved} by tools/move_presence.py (every moment's words "
                                           "checked against the current lines).")
    p.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(doc.get('moments', []))} moments -> {p} (approved {a.approved}; the old file kept as "
          f"{p.stem}.{old}.json)")


if __name__ == "__main__":
    main()
