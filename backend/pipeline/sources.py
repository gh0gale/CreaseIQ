"""Cricsheet source definitions and dataset lock handling.

The lock file (backend/dataset.lock.json, committed) pins the exact archives a build uses:
URL, SHA-256, size and retrieval date per file. Raw files live in data/raw/<snapshot_id>/ (git-ignored).
"""
import hashlib
import json
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_DIR = BACKEND_DIR.parent
DATA_DIR = REPO_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
BUILDS_DIR = DATA_DIR / "builds"
LOCK_PATH = BACKEND_DIR / "dataset.lock.json"

# Archive file name -> competition id. Register CSVs carry identity data only.
MATCH_ARCHIVES = {"ipl_json.zip": "ipl", "t20s_male_json.zip": "t20i", "odis_male_json.zip": "odi"}
REGISTER_FILES = ("people.csv", "names.csv", "venues.csv", "venue_names.csv")
SOURCE_URLS = {
    **{name: f"https://cricsheet.org/downloads/{name}" for name in MATCH_ARCHIVES},
    **{name: f"https://cricsheet.org/register/{name}" for name in REGISTER_FILES},
}
LICENCE = {
    "name": "Open Data Commons Attribution License (ODC-By) v1.0",
    "url": "https://opendatacommons.org/licenses/by/1-0/",
    "attribution": "Ball-by-ball data and register from Cricsheet (https://cricsheet.org), "
                   "licensed under ODC-By 1.0.",
    "notice_files": "LICENSE.txt and README.txt inside each match archive are preserved unmodified.",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_lock() -> dict:
    if not LOCK_PATH.exists():
        raise SystemExit(f"Dataset lock not found: {LOCK_PATH}. Run `python -m pipeline.acquire --refresh` "
                         "to create one intentionally.")
    return json.loads(LOCK_PATH.read_text(encoding="utf-8"))


def write_lock(lock: dict) -> None:
    LOCK_PATH.write_text(json.dumps(lock, indent=2) + "\n", encoding="utf-8")


def snapshot_dir(lock: dict) -> Path:
    return RAW_DIR / lock["snapshot_id"]


def verify_snapshot(lock: dict) -> list[str]:
    """Return a list of problems; empty means every pinned file is present with the pinned checksum."""
    problems = []
    for name, meta in lock["files"].items():
        path = snapshot_dir(lock) / name
        if not path.exists():
            problems.append(f"missing {path}")
        elif sha256(path) != meta["sha256"]:
            problems.append(f"checksum mismatch {path}")
    return problems
