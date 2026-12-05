"""Packages, installs and verifies the pinned analytical build for deployment (M9.1, M9.2). Never rebuilds or
refreshes data.

    python -m tools.package_dataset package [--out ../dist]   # zip cricket.duckdb + build_info.json + licence notice,
                                                               # write <build>.manifest.json with SHA-256 checksums
    python -m tools.package_dataset install --url URL --dest /data
                                                               # Docker build: download the pinned archive (streamed,
                                                               # size-bounded), check its SHA-256, extract only the
                                                               # expected files, then verify the database
    python -m tools.package_dataset verify [--db PATH]         # check a deployed cricket.duckdb against
                                                               # backend/dataset.artifact.json before serving it

backend/dataset.artifact.json (committed) pins the build version, schema version, size and SHA-256 of cricket.duckdb
and of the published archive. The server opens the file read-only (shared/db.py); install and verify exit non-zero on
any mismatch, so a bad build or deploy stops.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from shared.db import default_db_path

ARTIFACT = Path(__file__).resolve().parents[1] / "dataset.artifact.json"
NOTICE = ("Ball-by-ball data and register from Cricsheet (https://cricsheet.org), licensed under the Open Data Commons "
          "Attribution License (ODC-By) v1.0: https://opendatacommons.org/licenses/by/1-0/. This file is a derived "
          "analytical build of the pinned snapshot listed in build_info.json.\n")
EXTRACT = ("cricket.duckdb", "build_info.json", "NOTICE.txt")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def describe(db: Path) -> dict:
    info = json.loads((db.parent / "build_info.json").read_text(encoding="utf-8"))
    return {"build_version": info["build_version"], "schema_version": info["schema_version"],
            "snapshot_id": info["snapshot_id"], "file": "cricket.duckdb", "bytes": db.stat().st_size,
            "sha256": sha256(db), "counts": {k: info["counts"][k] for k in ("matches", "deliveries", "players")},
            "licence": info["licence"]["name"]}


def package(out: Path) -> dict:
    db = default_db_path()
    meta = describe(db)
    out.mkdir(parents=True, exist_ok=True)
    zpath = out / f"{meta['build_version']}.zip"
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        z.write(db, f"{meta['build_version']}/cricket.duckdb")
        z.write(db.parent / "build_info.json", f"{meta['build_version']}/build_info.json")
        z.writestr(f"{meta['build_version']}/NOTICE.txt", NOTICE)
    meta["archive"] = {"file": zpath.name, "bytes": zpath.stat().st_size, "sha256": sha256(zpath)}
    (out / f"{meta['build_version']}.manifest.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    ARTIFACT.write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8")
    return meta


def install(url: str, dest: Path) -> list[str]:
    """Download, check and extract the pinned archive into dest. Entries are written by base name only, so no path
    inside the archive can escape dest; anything other than the expected files is ignored."""
    archive = json.loads(ARTIFACT.read_text(encoding="utf-8"))["archive"]
    if not url.startswith(("https://", "file://")):        # file:// for local checks only
        return ["DATASET_URL must be an https:// URL"]
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        zpath = Path(tmp) / "dataset.zip"
        with urllib.request.urlopen(url, timeout=120) as r, zpath.open("wb") as f:
            size = 0
            for chunk in iter(lambda: r.read(1 << 20), b""):
                size += len(chunk)
                if size > archive["bytes"]:
                    return [f"archive is larger than the pinned {archive['bytes']} bytes"]
                f.write(chunk)
        if sha256(zpath) != archive["sha256"]:
            return ["archive SHA-256 does not match dataset.artifact.json"]
        with zipfile.ZipFile(zpath) as z:
            for item in z.infolist():
                base = item.filename.rsplit("/", 1)[-1]
                if base in EXTRACT and not item.is_dir():
                    with z.open(item) as src, (dest / base).open("wb") as out:
                        shutil.copyfileobj(src, out, 1 << 20)
    return verify(dest / "cricket.duckdb")


def verify(db: Path) -> list[str]:
    want = json.loads(ARTIFACT.read_text(encoding="utf-8"))
    if not db.exists():
        return [f"{db} does not exist"]
    errors = []
    if db.stat().st_size != want["bytes"]:
        errors.append(f"size {db.stat().st_size} != {want['bytes']}")
    if sha256(db) != want["sha256"]:
        errors.append("SHA-256 does not match dataset.artifact.json")
    info = db.parent / "build_info.json"
    if info.exists() and json.loads(info.read_text(encoding="utf-8"))["build_version"] != want["build_version"]:
        errors.append("build_info.json names a different build")
    return errors


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m tools.package_dataset")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("package").add_argument("--out", type=Path, default=Path(__file__).resolve().parents[2] / "dist")
    sub.add_parser("verify").add_argument("--db", type=Path, default=None)
    ins = sub.add_parser("install")
    ins.add_argument("--url", required=True)
    ins.add_argument("--dest", type=Path, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "package":
        print(json.dumps(package(a.out), indent=1))
        return 0
    errors = install(a.url, a.dest) if a.cmd == "install" else verify(a.db or default_db_path())
    print("dataset verified" if not errors else "dataset verification FAILED: " + "; ".join(errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
