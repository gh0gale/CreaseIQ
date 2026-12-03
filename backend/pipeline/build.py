"""Build the versioned analytical store (Parquet + DuckDB) from the pinned snapshot.

Usage (from backend/):
  uv run python -m pipeline.build            # build if missing (idempotent: existing identical build is kept)
  uv run python -m pipeline.build --force    # rebuild this version from scratch

Output: data/builds/<build_version>/{parquet/<table>/*.parquet, cricket.duckdb, build_info.json}
build_version = <snapshot_id>.s<SCHEMA_VERSION>; it changes whenever the pinned data or the schema changes.
"""
import argparse
import csv
import datetime as dt
import json
import shutil
import sys
import time
import zipfile
from collections import defaultdict
from pathlib import Path

import duckdb

from pipeline.normalise import COMPETITIONS, TEAM_RENAMES, canonical_team_name, normalise_match, team_id
from pipeline.sources import BUILDS_DIR, MATCH_ARCHIVES, read_lock, snapshot_dir, verify_snapshot

SCHEMA_VERSION = 3  # 2: derived analytical tables (derive.sql, M2); 3: team_dot + explicit dismissal allowlists (M3)
SCHEMA_SQL = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
DERIVE_SQL = Path(__file__).with_name("derive.sql").read_text(encoding="utf-8")
DERIVED_TABLES = ("delivery_context", "over_summaries", "batting_innings", "bowling_innings", "phase_aggregates",
                  "player_appearances")
FACT_TABLES = ("matches", "match_outcomes", "match_players", "innings", "powerplays", "deliveries", "dismissals",
               "replacements")
_CONVERTER = duckdb.connect()  # in-memory engine for NDJSON -> Parquet conversion


def build_version(lock: dict) -> str:
    return f"{lock['snapshot_id']}.s{SCHEMA_VERSION}"


def table_schemas() -> dict[str, dict[str, str]]:
    con = duckdb.connect()
    con.execute(SCHEMA_SQL)
    cols = con.execute("SELECT table_name, column_name, data_type FROM information_schema.columns "
                       "ORDER BY table_name, ordinal_position").fetchall()
    out: dict[str, dict] = defaultdict(dict)
    for t, c, typ in cols:
        out[t][c] = typ
    return out


def write_parquet(rows: list[dict], schema: dict[str, str], path: Path) -> None:
    """Write rows to Parquet with the exact schema.sql column types (staged as NDJSON, converted by DuckDB)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_suffix(".ndjson")
    with staging.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")
    if rows:
        cols = "{" + ", ".join(f"'{c}': '{t}'" for c, t in schema.items()) + "}"
        src = f"read_json('{staging.as_posix()}', format='newline_delimited', columns={cols})"
    else:
        src = "(SELECT " + ", ".join(f"CAST(NULL AS {t}) AS {c}" for c, t in schema.items()) + " WHERE false)"
    _CONVERTER.execute(f"COPY (SELECT * FROM {src}) TO '{path.as_posix()}' (FORMAT parquet, COMPRESSION zstd)")
    staging.unlink()


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def normalise_archives(snap: Path, pq: Path, schemas: dict) -> tuple[dict, dict]:
    """Normalise every match archive; write fact tables per archive. Returns dimension sources and counts."""
    dims = {"player_names": {}, "team_sources": {}, "venue_sources": {}}
    seen_ids: dict[str, str] = {}
    licence_text = {}
    for archive, comp in MATCH_ARCHIVES.items():
        rows = {t: [] for t in FACT_TABLES}
        with zipfile.ZipFile(snap / archive) as z:
            licence_text[archive] = z.read("LICENSE.txt").decode("utf-8") if "LICENSE.txt" in z.namelist() else None
            for name in sorted(z.namelist()):
                if not name.endswith(".json"):
                    continue
                mid = Path(name).stem
                if mid in seen_ids:  # duplicate ingestion guard
                    raise SystemExit(f"Duplicate match id {mid} in {archive} and {seen_ids[mid]}")
                seen_ids[mid] = archive
                out = normalise_match(mid, comp, json.loads(z.read(name)), f"{archive}/{name}")
                for t in FACT_TABLES:
                    rows[t].extend(out[t])
                for r in out["player_names"]:
                    dims["player_names"][(r["player_id"], r["source_name"])] = r
                for r in out["team_sources"]:
                    prev = dims["team_sources"].setdefault(r["source_name"], r)
                    if prev["team_type"] != r["team_type"]:
                        raise SystemExit(f"Team name {r['source_name']} used as both club and international")
                for r in out["venue_sources"]:
                    dims["venue_sources"][(r["venue_id"], r["source_name"])] = r
        for t in FACT_TABLES:
            write_parquet(rows[t], schemas[t], pq / t / f"{comp}.parquet")
        print(f"  {comp}: {len(rows['matches'])} matches, {len(rows['deliveries'])} deliveries")
    return dims, licence_text


def build_dimensions(snap: Path, dims: dict, pq: Path, schemas: dict) -> None:
    write_parquet([dict(competition_id=k, **v) for k, v in COMPETITIONS.items()], schemas["competitions"],
                  pq / "competitions" / "all.parquet")
    teams = {}
    for src, r in dims["team_sources"].items():
        tid = team_id(src)
        if tid in teams and teams[tid]["team_type"] != r["team_type"]:
            raise SystemExit(f"Team id collision across team types: {tid}")
        teams[tid] = dict(team_id=tid, name=canonical_team_name(src), team_type=r["team_type"])
    write_parquet(list(teams.values()), schemas["teams"], pq / "teams" / "all.parquet")
    write_parquet([dict(source_name=s, team_id=team_id(s), is_rename=s in TEAM_RENAMES) for s in dims["team_sources"]],
                  schemas["team_aliases"], pq / "team_aliases" / "all.parquet")

    used = {pid for pid, _ in dims["player_names"]}
    people = {r["identifier"]: r for r in read_csv(snap / "people.csv")}
    missing = used - people.keys()
    if missing:
        raise SystemExit(f"{len(missing)} player ids missing from Register people.csv, e.g. {sorted(missing)[:5]}")
    write_parquet([dict(player_id=p, name=people[p]["name"], unique_name=people[p]["unique_name"] or None,
                        key_cricinfo=people[p]["key_cricinfo"] or None) for p in sorted(used)],
                  schemas["players"], pq / "players" / "all.parquet")
    write_parquet(list(dims["player_names"].values()), schemas["player_names"], pq / "player_names" / "all.parquet")

    reg_venues = {r["identifier"]: r for r in read_csv(snap / "venues.csv")}
    vids = {vid for vid, _ in dims["venue_sources"]}
    city = {vid: r["city"] for (vid, _), r in dims["venue_sources"].items()}
    write_parquet([dict(venue_id=v, name=reg_venues[v]["name"] if v in reg_venues else
                        next(s for vv, s in dims["venue_sources"] if vv == v), city=city.get(v)) for v in sorted(vids)],
                  schemas["venues"], pq / "venues" / "all.parquet")
    vnames = {(v, s) for v, s in dims["venue_sources"]}
    vnames |= {(r["identifier"], r["name"].strip()) for r in read_csv(snap / "venue_names.csv") if r["identifier"] in vids}
    write_parquet([dict(venue_id=v, source_name=s) for v, s in sorted(vnames)], schemas["venue_names"],
                  pq / "venue_names" / "all.parquet")


def load_duckdb(db: Path, pq: Path, info: dict) -> dict:
    con = duckdb.connect(str(db))
    con.execute(SCHEMA_SQL)
    order = ["competitions", "teams", "team_aliases", "players", "player_names", "venues", "venue_names",
             *FACT_TABLES]
    for t in order:  # PRIMARY KEY constraints reject duplicate ingestion
        con.execute(f"INSERT INTO {t} BY NAME SELECT * FROM read_parquet('{(pq / t).as_posix()}/*.parquet')")
    t0 = time.perf_counter()
    con.execute(DERIVE_SQL)
    derive_seconds = round(time.perf_counter() - t0, 1)
    counts = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in (*order, *DERIVED_TABLES)}
    checks = {
        "deliveries_without_match": "SELECT count(*) FROM deliveries d ANTI JOIN matches m USING (match_id)",
        "matches_without_deliveries": "SELECT count(*) FROM matches m ANTI JOIN deliveries d USING (match_id)",
        "unresolved_people": "SELECT coalesce(sum(unresolved_people), 0) FROM matches",
        "delivery_players_not_in_register": "SELECT count(*) FROM (SELECT batter_id p FROM deliveries UNION "
                                            "SELECT bowler_id FROM deliveries UNION SELECT non_striker_id FROM deliveries)"
                                            " ANTI JOIN players ON p = player_id",
        "matches_without_venue_id": "SELECT count(*) FROM matches WHERE venue_id IS NULL",
        "unknown_team_ids": "SELECT count(*) FROM matches WHERE team1_id NOT IN (SELECT team_id FROM teams) "
                            "OR team2_id NOT IN (SELECT team_id FROM teams)",
    }
    quality = {k: con.execute(q).fetchone()[0] for k, q in checks.items()}
    info = {**info, "counts": counts, "quality_checks": quality, "derive_seconds": derive_seconds}
    con.executemany("INSERT INTO dataset_info VALUES (?, ?)", [(k, json.dumps(v)) for k, v in info.items()])
    con.execute("CHECKPOINT")
    con.close()
    return info


def build(force: bool = False) -> Path:
    lock = read_lock()
    problems = verify_snapshot(lock)
    if problems:
        raise SystemExit("Pinned snapshot not ready (run `python -m pipeline.acquire`): " + "; ".join(problems))
    version = build_version(lock)
    final = BUILDS_DIR / version
    if (final / "build_info.json").exists() and not force:
        print(f"Build {version} already exists at {final} (use --force to rebuild).")
        return final
    t0 = time.perf_counter()
    tmp = BUILDS_DIR / f".tmp-{version}"
    shutil.rmtree(tmp, ignore_errors=True)
    pq = tmp / "parquet"
    snap = snapshot_dir(lock)
    schemas = table_schemas()
    print(f"Building {version} from {snap}")
    dims, licence_text = normalise_archives(snap, pq, schemas)
    build_dimensions(snap, dims, pq, schemas)
    info = load_duckdb(tmp / "cricket.duckdb", pq, {
        "build_version": version, "schema_version": SCHEMA_VERSION, "snapshot_id": lock["snapshot_id"],
        "built_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "sources": lock["files"], "licence": lock["licence"], "licence_text": licence_text})
    info["build_seconds"] = round(time.perf_counter() - t0, 1)
    (tmp / "build_info.json").write_text(json.dumps({k: v for k, v in info.items() if k != "licence_text"}, indent=2),
                                         encoding="utf-8")
    if final.exists():
        shutil.rmtree(final)
    tmp.replace(final)
    size = sum(p.stat().st_size for p in final.rglob("*") if p.is_file())
    print(f"Built {version} in {info['build_seconds']}s; {size / 1e6:.1f} MB at {final}")
    print("quality checks:", info["quality_checks"])
    return final


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--force", action="store_true")
    build(p.parse_args(argv).force)


if __name__ == "__main__":
    main(sys.argv[1:])
