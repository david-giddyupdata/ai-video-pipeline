"""Move finished run folders off D: to an archive drive, never deleting anything that wasn't verified copied.

    python -X utf8 tools/move_runs.py <archive runs dir> <log.md> <run> [<run> ...]

Each run: robocopy D:/Videos/AIDrivenVideo/runs/<run> -> <archive>/<run> (/E, restartable, no /PURGE), then the file
count and total bytes compared; only when both match is the D: copy removed. A destination that already exists is
refused (a half copy from before would merge). One line per run in the log (the folder's README for bringing one back
is written once at its top)."""
import shutil
import subprocess
import sys
import time
from pathlib import Path

RUNS = Path(r"D:\Videos\AIDrivenVideo\runs")


def tally(d):
    n = b = 0
    for p in d.rglob("*"):
        if p.is_file():
            n += 1
            b += p.stat().st_size
    return n, b


def main():
    dest_root, log = Path(sys.argv[1]), Path(sys.argv[2])
    runs = sys.argv[3:]
    if not log.exists():
        log.write_text(f"# Runs moved off D: to {dest_root} ({time.strftime('%Y-%m-%d')})\n\n"
                       "Finished, superseded or replaced runs; moved, not deleted. To bring one back, move its folder "
                       "back into runs/. Paths inside its files still name D:.\n\n", encoding="utf-8")
    for r in runs:
        src, dst = RUNS / r, dest_root / r
        if not src.is_dir():
            print(f"{r}: not on D:, skipped", flush=True)
            continue
        if dst.exists():
            print(f"{r}: already at {dst}, refused (check it by hand)", flush=True)
            continue
        t = time.time()
        n0, b0 = tally(src)
        code = subprocess.run(["robocopy", str(src), str(dst), "/E", "/Z", "/R:2", "/W:5", "/NFL", "/NDL", "/NP",
                               "/NJH", "/NJS"], capture_output=True, text=True).returncode
        n1, b1 = tally(dst)
        if code >= 8 or (n0, b0) != (n1, b1):
            msg = f"- {r}: COPY MISMATCH (robocopy {code}; {n0} files {b0} B vs {n1} files {b1} B): D: copy kept"
        else:
            shutil.rmtree(src)
            msg = f"- {r}: {n0} files, {b0 / 1e9:.1f} GB -> {dst} ({time.time() - t:.0f} s)"
        print(msg, flush=True)
        with open(log, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    free = shutil.disk_usage("D:\\").free / 1e9
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"\nD: free after: {free:.1f} GB ({time.strftime('%H:%M')})\n")
    print(f"D: free {free:.1f} GB")


if __name__ == "__main__":
    main()
