"""Reproducible acquisition of the pinned Cricsheet dataset.

Usage (from backend/):
  uv run python -m pipeline.acquire                      # ensure pinned snapshot is present and verified
  uv run python -m pipeline.acquire --from-dir DIR       # import local copies (e.g. the audited P2 archives)
  uv run python -m pipeline.acquire --refresh            # intentionally fetch latest upstream into a new snapshot

Without --refresh the pinned lock is never changed. Cricsheet republishes archives frequently, so a pinned
snapshot generally cannot be re-downloaded byte-identically; a checksum mismatch is reported, not accepted.
"""
import argparse
import datetime as dt
import shutil
import sys
import urllib.error
import urllib.request
from pathlib import Path

from pipeline.sources import LICENCE, RAW_DIR, SOURCE_URLS, read_lock, sha256, snapshot_dir, verify_snapshot, write_lock

USER_AGENT = "cricket-companion-data-pipeline/0.1"
TIMEOUT_S = 120


def download(url: str, dest: Path, headers: dict | None = None) -> dict | None:
    """Download url to dest atomically. Returns response metadata, or None on HTTP 304 (unchanged)."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    part = dest.with_suffix(dest.suffix + ".part")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp, part.open("wb") as out:
            shutil.copyfileobj(resp, out)
            meta = {"last_modified": resp.headers.get("Last-Modified"), "etag": resp.headers.get("ETag")}
    except urllib.error.HTTPError as e:
        part.unlink(missing_ok=True)
        if e.code == 304:
            return None
        raise SystemExit(f"Download failed: {url} -> HTTP {e.code}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        part.unlink(missing_ok=True)
        raise SystemExit(f"Download failed: {url} -> {e}") from e
    part.replace(dest)
    return meta


def ensure_pinned(from_dir: Path | None) -> None:
    lock = read_lock()
    target = snapshot_dir(lock)
    target.mkdir(parents=True, exist_ok=True)
    for name, meta in lock["files"].items():
        dest = target / name
        if dest.exists() and sha256(dest) == meta["sha256"]:
            print(f"ok       {name} (already present, checksum verified)")
            continue
        if from_dir:
            src = from_dir / name
            if not src.exists():
                raise SystemExit(f"{src} not found")
            if sha256(src) != meta["sha256"]:
                raise SystemExit(f"{src} does not match the pinned checksum; refusing to import")
            shutil.copy2(src, dest)
            print(f"imported {name} from {from_dir}")
            continue
        print(f"fetching {name} ...")
        download(meta["url"], dest)
        if sha256(dest) != meta["sha256"]:
            bad = dest.with_name(name + ".upstream-mismatch")
            dest.replace(bad)
            raise SystemExit(
                f"Upstream {name} no longer matches the pinned snapshot {lock['snapshot_id']} (saved as {bad.name}). "
                "Restore the pinned files with --from-dir, or adopt a new snapshot intentionally with --refresh.")
        print(f"fetched  {name} (checksum verified)")
    problems = verify_snapshot(lock)
    if problems:
        raise SystemExit("Snapshot verification failed: " + "; ".join(problems))
    print(f"Pinned snapshot {lock['snapshot_id']} ready at {target}")


def refresh() -> None:
    """Fetch the latest upstream files. A new snapshot is pinned only if any file changed."""
    try:
        old = read_lock()
    except SystemExit:
        old = None
    today = dt.date.today().isoformat()
    snap = f"cricsheet-{today}"
    staging = RAW_DIR / f".staging-{snap}"
    staging.mkdir(parents=True, exist_ok=True)
    files, changed = {}, False
    for name, url in SOURCE_URLS.items():
        prev = (old or {}).get("files", {}).get(name, {})
        cond = {"If-Modified-Since": prev["last_modified"]} if prev.get("last_modified") else {}
        print(f"fetching {name} ...")
        meta = download(url, staging / name, cond)
        if meta is None:  # 304: unchanged, reuse pinned copy
            shutil.copy2(snapshot_dir(old) / name, staging / name)
            files[name] = prev
            print(f"unchanged {name} (HTTP 304)")
            continue
        digest = sha256(staging / name)
        changed |= digest != prev.get("sha256")
        files[name] = {"url": url, "sha256": digest, "bytes": (staging / name).stat().st_size,
                       "retrieved_at": today, **meta}
    if not changed and old:
        shutil.rmtree(staging)
        print(f"No upstream change; pinned snapshot {old['snapshot_id']} kept.")
        return
    final = RAW_DIR / snap
    if final.exists():
        shutil.rmtree(final)
    staging.replace(final)
    write_lock({"snapshot_id": snap, "retrieved_at": today, "source": "Cricsheet", "licence": LICENCE,
                "files": files})
    print(f"New snapshot {snap} pinned in dataset.lock.json. Rebuild with `python -m pipeline.build`.")


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--from-dir", type=Path, help="import pinned files from a local directory")
    g.add_argument("--refresh", action="store_true", help="fetch latest upstream and pin a new snapshot if changed")
    a = p.parse_args(argv)
    refresh() if a.refresh else ensure_pinned(a.from_dir)


if __name__ == "__main__":
    main(sys.argv[1:])
