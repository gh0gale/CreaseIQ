"""Catalogue queries. LEAKAGE RULE: never select from match_outcomes, innings, deliveries, dismissals,
replacements, match_players-by-match or outcome-implying quality flags here. Catalogue data is pre-match only.
Replay availability is the single exception, exposed as a boolean (see known-issues KI-017).
"""
import datetime as dt

from shared.db import Database

SCOPE_NOTE = ("Counts and totals are calculated from available Cricsheet ball-by-ball data, "
              "not official complete career or competition records.")

MATCH_COLUMNS = """
    m.match_id, m.competition_id, m.format, m.season, m.start_date, m.event_name, m.event_stage,
    m.event_match_number, m.team1_id, t1.name AS team1_name, m.team2_id, t2.name AS team2_name,
    m.venue_id, m.venue_source_name AS venue_name, m.city, m.replay_eligible AS replay_available"""
MATCH_FROM = """
    FROM matches m JOIN teams t1 ON t1.team_id = m.team1_id JOIN teams t2 ON t2.team_id = m.team2_id"""


def like(text: str) -> str:
    """Escape LIKE wildcards in user text; used with ESCAPE '\\'."""
    return "%" + text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _page(rows: list[dict], page: int, page_size: int) -> dict:
    total = rows[0].pop("_total") if rows else 0
    for r in rows[1:]:
        r.pop("_total")
    return {"items": rows, "total": total, "page": page, "page_size": page_size}


def _match_summary(r: dict) -> dict:
    r["team1"] = {"team_id": r.pop("team1_id"), "name": r.pop("team1_name")}
    r["team2"] = {"team_id": r.pop("team2_id"), "name": r.pop("team2_name")}
    return r


def list_matches(db: Database, page: int, page_size: int, competitions: list[str] | None, season: str | None,
                 team_id: str | None, q: str | None, date_from: dt.date | None, date_to: dt.date | None,
                 replay_available: bool | None) -> dict:
    where, params = [], []
    if competitions:
        where.append(f"m.competition_id IN ({', '.join('?' for _ in competitions)})")
        params += competitions
    if season:
        where.append("m.season = ?")
        params.append(season)
    if team_id:
        where.append("? IN (m.team1_id, m.team2_id)")
        params.append(team_id)
    if q:
        where.append("(t1.name ILIKE ? ESCAPE '\\' OR t2.name ILIKE ? ESCAPE '\\' OR m.venue_source_name ILIKE ? "
                     "ESCAPE '\\' OR m.city ILIKE ? ESCAPE '\\' OR m.event_name ILIKE ? ESCAPE '\\')")
        params += [like(q)] * 5
    if date_from:
        where.append("m.start_date >= ?")
        params.append(date_from)
    if date_to:
        where.append("m.start_date <= ?")
        params.append(date_to)
    if replay_available is not None:
        where.append("m.replay_eligible = ?")
        params.append(replay_available)
    sql = (f"SELECT {MATCH_COLUMNS}, count(*) OVER () AS _total {MATCH_FROM} "
           f"{'WHERE ' + ' AND '.join(where) if where else ''} "
           "ORDER BY m.start_date DESC, m.match_id DESC LIMIT ? OFFSET ?")
    rows = db.query(sql, params + [page_size, (page - 1) * page_size])
    out = _page(rows, page, page_size)
    out["items"] = [_match_summary(r) for r in out["items"]]
    return out


def get_match(db: Database, match_id: str) -> dict | None:
    rows = db.query(f"""
        SELECT {MATCH_COLUMNS}, m.match_type, m.match_type_number, m.gender, m.team_type, m.end_date,
               m.scheduled_overs, m.balls_per_over, m.toss_winner_team_id, tw.name AS toss_winner_name,
               m.toss_decision, m.source_file, m.data_version, m.source_created, m.source_revision
        {MATCH_FROM} LEFT JOIN teams tw ON tw.team_id = m.toss_winner_team_id
        WHERE m.match_id = ?""", [match_id])
    if not rows:
        return None
    r = _match_summary(rows[0])
    tid, tname = r.pop("toss_winner_team_id"), r.pop("toss_winner_name")
    r["toss"] = {"team": {"team_id": tid, "name": tname} if tid else None, "decision": r.pop("toss_decision")}
    r["provenance"] = {"source": "Cricsheet", "source_file": r.pop("source_file"),
                       "data_version": r.pop("data_version"), "source_created": r.pop("source_created"),
                       "source_revision": r.pop("source_revision")}
    return r


def search_players(db: Database, q: str, page: int, page_size: int, competition: str | None) -> dict:
    pat = like(q)
    rows = db.query("""
        WITH hits AS (
            SELECT DISTINCT p.player_id FROM players p LEFT JOIN player_names n USING (player_id)
            WHERE p.name ILIKE ? ESCAPE '\\' OR p.unique_name ILIKE ? ESCAPE '\\' OR n.source_name ILIKE ? ESCAPE '\\'),
        stats AS (
            SELECT mp.player_id, m.competition_id, count(DISTINCT m.match_id) AS n,
                   min(m.start_date) AS f, max(m.start_date) AS l
            FROM match_players mp JOIN matches m USING (match_id)
            WHERE mp.player_id IN (SELECT player_id FROM hits) GROUP BY ALL)
        SELECT p.player_id, p.name, p.unique_name,
               list({'competition_id': s.competition_id, 'matches': s.n} ORDER BY s.competition_id)
                   FILTER (WHERE s.competition_id IS NOT NULL) AS matches,
               min(s.f) AS first_match, max(s.l) AS last_match, count(*) OVER () AS _total
        FROM hits JOIN players p USING (player_id) LEFT JOIN stats s USING (player_id)
        GROUP BY p.player_id, p.name, p.unique_name
        HAVING ? IS NULL OR list_contains(list(s.competition_id), ?)
        ORDER BY coalesce(sum(s.n), 0) DESC, p.name, p.player_id LIMIT ? OFFSET ?""",
                    [pat, pat, pat, competition, competition, page_size, (page - 1) * page_size])
    for r in rows:
        r["matches"] = r["matches"] or []
    return _page(rows, page, page_size)


def search_teams(db: Database, q: str | None, page: int, page_size: int, competition: str | None) -> dict:
    pat = like(q) if q else None
    rows = db.query("""
        WITH stats AS (
            SELECT team_id, competition_id, count(*) AS n, min(start_date) AS f, max(start_date) AS l FROM (
                SELECT team1_id AS team_id, competition_id, start_date FROM matches
                UNION ALL SELECT team2_id, competition_id, start_date FROM matches) GROUP BY ALL),
        aliases AS (SELECT team_id, list(source_name ORDER BY source_name) AS former FROM team_aliases
                    WHERE is_rename GROUP BY team_id)
        SELECT t.team_id, t.name, t.team_type, coalesce(a.former, []) AS former_names,
               list({'competition_id': s.competition_id, 'matches': s.n} ORDER BY s.competition_id) AS matches,
               min(s.f) AS first_match, max(s.l) AS last_match, count(*) OVER () AS _total
        FROM teams t JOIN stats s USING (team_id) LEFT JOIN aliases a USING (team_id)
        WHERE ? IS NULL OR t.name ILIKE ? ESCAPE '\\' OR array_to_string(a.former, '|') ILIKE ? ESCAPE '\\'
        GROUP BY t.team_id, t.name, t.team_type, a.former
        HAVING ? IS NULL OR list_contains(list(s.competition_id), ?)
        ORDER BY sum(s.n) DESC, t.name LIMIT ? OFFSET ?""",
                    [pat, pat, pat, competition, competition, page_size, (page - 1) * page_size])
    return _page(rows, page, page_size)


def dataset_info(db: Database) -> dict:
    info = db.info
    comps = db.query("""
        SELECT c.competition_id, c.name, c.format, c.team_type, c.scheduled_overs, count(*) AS matches,
               sum(m.replay_eligible::INT) AS replay_available, min(m.start_date) AS first_match,
               max(m.start_date) AS last_match
        FROM competitions c JOIN matches m USING (competition_id) GROUP BY ALL ORDER BY c.competition_id""")
    return {
        "build_version": info["build_version"], "schema_version": info["schema_version"],
        "snapshot_id": info["snapshot_id"], "built_at": info["built_at"],
        "sources": [{"name": k, **{f: v[f] for f in ("url", "sha256", "bytes", "retrieved_at")}}
                    for k, v in info["sources"].items()],
        "licence": {k: info["licence"][k] for k in ("name", "url", "notice_files")},
        "attribution": info["licence"]["attribution"], "scope_note": SCOPE_NOTE, "competitions": comps,
        "counts": {k: v for k, v in info["counts"].items() if k != "match_outcomes"},
    }
