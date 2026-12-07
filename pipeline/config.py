"""Project paths and machine settings. Secrets are read at run time, never stored in this repo.

Public copy: get_section() reads a JSON file outside the repo (AIDV_SECRETS_FILE, default ~/.aidv/secrets.json:
{"elevenlabs": {"api_key": ...}, "heygen": {"api_key": ...}, "obs": {"websocket_password": ...},
"youtube_oauth": {...}, "openrouter": {"api_key": ...}, "google": {"api_key": ...}}).
The author's own copy reads a secrets manager through a private helper instead (AIDV_SECRETS_HELPER: the folder
holding the helper module exposing get_section(name)). Swap in your OS keyring or vault if you prefer.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "schemas"
EXERCISES = ROOT / "exercises"
RUNS = ROOT / "runs"
ARCHIVE_RUNS = Path(os.environ.get("AIDV_ARCHIVE_RUNS", str(ROOT / "runs_archive")))
# R327: round folder prefixes (<prefix>, <prefix>_rN). New rounds are layers*; older runs keep premiere*.
ROUND_PREFIXES = ("layers", "premiere")


def run_dir(name):
    """A run's folder: runs/<name>, else its archived copy when moved to ARCHIVE_RUNS."""
    p = RUNS / name
    if p.exists() and not (RUNS / f"{name}.MOVED.md").exists():
        return p
    a = ARCHIVE_RUNS / name
    return a if a.exists() else p


def run_path(p):
    """Resolve a ROOT-relative 'runs/<name>/...' or absolute RUNS path through run_dir(name)."""
    p = Path(p)
    if p.is_absolute():
        parts = p.relative_to(RUNS).parts if p.is_relative_to(RUNS) else ()
    else:
        parts = p.parts[1:] if p.parts[:1] == ("runs",) else ()
    if parts:
        return run_dir(parts[0]).joinpath(*parts[1:])
    return p if p.is_absolute() else ROOT / p


CDP_URL = "http://127.0.0.1:9333"          # the workshop's Edge profile (start_browser.ps1); a step list's
                                           # `browser` switches it (pipeline.capture.browser.use)
GH_DIR = Path.home() / ".workshop" / "gh"  # the test account's gh sign-in (R58)

# Dedicated Edge profiles for browser capture (live outside cloud-synced folders).
BROWSERS = {
    "workshop": {"cdp": 9333, "start_url": "https://github.com", "host": "github.com"},
    "quicksight": {"cdp": 9335, "dir": Path.home() / ".qs-video" / "edge-profile",
                   "start_url": "https://us-east-1.quicksight.aws.amazon.com/sn/start",
                   "host": "us-east-1.quicksight.aws.amazon.com",
                   "ready": "[data-automation-id=start-button-dataset]",
                   # R112: the Open dialog shows a copy of the course download, never a cloud-synced original
                   "data_src": Path(os.environ.get("AIDV_COURSE_DATA_SRC", "<DOCUMENTS_DIR>/CourseData")),
                   "data_dir": Path.home() / "Downloads" / "CourseData"},
}
# Optional read-only course manual path for pipeline.class_values (R251)
COURSE_MANUAL = Path(os.environ.get("AIDV_COURSE_MANUAL", "<DOCUMENTS_DIR>/CourseManual.docx"))
CAPTURE_MONITOR_X = 1920                   # right-hand monitor (DISPLAY1); no taskbar there
FRAME = (1920, 1080)

OBS_HOST, OBS_PORT = "localhost", 4455
OBS_PROFILE = "AIDV"                       # pipeline's own OBS profile and scene collection;
OBS_COLLECTION = "AIDV"                    # your everyday ones are restored after each take
OBS_SCENE = "AIDV Capture"
OBS_SOURCE = "AIDV Right Monitor"

_HELPER = os.environ.get("AIDV_SECRETS_HELPER")      # optional private secrets-manager helper folder
_SECRETS_FILE = Path(os.environ.get("AIDV_SECRETS_FILE", Path.home() / ".aidv" / "secrets.json"))


def get_section(name):
    """One section of the secrets ({key: value}). Values are never written to files or printed."""
    if _HELPER:
        if _HELPER not in sys.path:
            sys.path.insert(0, _HELPER)
        from giddyup_secrets import get_section as _get
        return _get(name)
    if not _SECRETS_FILE.is_file():
        raise SystemExit(
            f"no secrets: set AIDV_SECRETS_FILE to a JSON file outside the repo (section {name!r} needed)"
        )
    return json.loads(_SECRETS_FILE.read_text(encoding="utf-8"))[name]


def tool(name):
    """ffmpeg/ffprobe: PATH first, then winget's Links folder (a shell opened before the install lacks it)."""
    import shutil
    found = shutil.which(name)
    if found:
        return found
    winget = Path.home() / "AppData/Local/Microsoft/WinGet"
    for cand in [winget / "Links" / f"{name}.exe", *sorted(winget.glob(f"Packages/Gyan.FFmpeg*/*/bin/{name}.exe"))]:
        if cand.exists():
            return str(cand)
    raise FileNotFoundError(f"{name} not found; install with: winget install Gyan.FFmpeg")
