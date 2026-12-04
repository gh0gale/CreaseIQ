"""Normalise Cricsheet JSON (v1.3.0) match files into canonical table rows (see schema.sql).

Pure transformation: source dict in, row dicts out. No derived statistics beyond source-structure facts
(legal-ball counter, quality flags, replay eligibility).
"""
import datetime as dt
import json
import re

from shared.cricket.conventions import classify_dismissal

COMPETITIONS = {
    "ipl": dict(name="Indian Premier League", format="t20", team_type="club", scheduled_overs=20,
                source_archive="ipl_json.zip"),
    "t20i": dict(name="Men's T20 Internationals", format="t20", team_type="international", scheduled_overs=20,
                 source_archive="t20s_male_json.zip"),
    "odi": dict(name="Men's One-Day Internationals", format="odi", team_type="international", scheduled_overs=50,
                source_archive="odis_male_json.zip"),
}

# Franchise renames only (same franchise, new name). Distinct franchises are never merged:
# Deccan Chargers != Sunrisers Hyderabad; Gujarat Lions != Gujarat Titans; Pune Warriors != Rising Pune Supergiant.
TEAM_RENAMES = {
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
}

def team_id(source_name: str) -> str:
    canonical = TEAM_RENAMES.get(source_name, source_name)
    return re.sub(r"[^a-z0-9]+", "-", canonical.lower()).strip("-")


def canonical_team_name(source_name: str) -> str:
    return TEAM_RENAMES.get(source_name, source_name)


def _date(s: str | None) -> dt.date | None:
    return dt.date.fromisoformat(s) if s else None


def source_inconsistent(info: dict, regulation: list[dict], totals: list[tuple[int, int]], std_overs: int) -> bool:
    """Recorded target or result margin disagrees with the recorded deliveries (M2; e.g. T20I 1457218, KI-015).

    totals = [(runs incl. penalty runs, batter dismissals)] per regulation innings.
    """
    out = info.get("outcome", {})
    if len(totals) != 2 or out.get("method") or out.get("result"):
        return False
    (r1, _), (r2, w2) = totals
    tgt = regulation[1].get("target", {})
    if tgt.get("runs") is not None and tgt.get("overs") == std_overs and tgt["runs"] != r1 + 1:
        return True
    by, winner = out.get("by", {}), out.get("winner")
    if winner == regulation[0]["team"] and by.get("runs") is not None and by["runs"] != r1 - r2:
        return True
    return winner == regulation[1]["team"] and by.get("wickets") is not None and by["wickets"] != 10 - w2


def replay_ineligibility(info: dict, innings: list[dict], std_overs: int, first_innings: tuple[int, int],
                         totals: list[tuple[int, int]] | None = None) -> list[str]:
    """Standard replay filter (data_feasibility_report.md section 3.3), plus the M2 source-consistency check."""
    out = info.get("outcome", {})
    reasons = []
    if info.get("overs") != std_overs:
        reasons.append("scheduled_overs")
    regulation = [i for i in innings if not i.get("super_over")]
    if len(regulation) != 2:
        reasons.append("innings_count")
    if out.get("method"):
        reasons.append("method")
    if out.get("result") == "no result":
        reasons.append("no_result")
    if out.get("result") == "tie" or len(regulation) != len(innings):
        reasons.append("tie_or_super_over")
    if not out.get("winner") and not out.get("result"):
        reasons.append("no_winner")
    if len(info.get("dates", [])) > 1:
        reasons.append("multi_day")
    t_overs = regulation[1].get("target", {}).get("overs") if len(regulation) > 1 else None
    if t_overs is not None and t_overs != std_overs:
        reasons.append("revised_target_overs")
    if any(i.get("miscounted_overs") for i in innings):
        reasons.append("miscounted_overs")
    legal, falls = first_innings
    if regulation and legal < std_overs * 6 and falls < 10 and "revised_target_overs" not in reasons:
        reasons.append("first_innings_short")
    if totals is not None and source_inconsistent(info, regulation, totals, std_overs):
        reasons.append("source_inconsistency")
    return reasons


def normalise_match(match_id: str, comp: str, d: dict, source_file: str) -> dict[str, list[dict]]:
    """Return {table_name: [row, ...]} for one match."""
    info, meta = d["info"], d["meta"]
    people = info.get("registry", {}).get("people", {})
    venues = info.get("registry", {}).get("venues", {})
    teams = info.get("teams", [])
    unresolved, referenced = set(), set()  # registry also lists officials; only referenced players are kept

    def pid(name: str) -> str:
        if name in people:
            referenced.add(name)
            return people[name]
        unresolved.add(name)
        return f"unresolved:{name}"

    rows: dict[str, list[dict]] = {k: [] for k in (
        "matches", "match_outcomes", "match_players", "innings", "powerplays", "deliveries", "dismissals",
        "replacements", "player_names", "team_sources", "venue_sources")}

    for t in teams:
        rows["team_sources"].append(dict(source_name=t, team_type=info.get("team_type", "")))
    venue_id = venues.get(info.get("venue")) if info.get("venue") else None
    if venue_id:
        rows["venue_sources"].append(dict(venue_id=venue_id, source_name=info["venue"], city=info.get("city")))

    for t, plist in info.get("players", {}).items():
        seen = set()
        for pos, name in enumerate(plist, start=1):
            p = pid(name)
            if p in seen:
                continue
            seen.add(p)
            rows["match_players"].append(dict(match_id=match_id, team_id=team_id(t), player_id=p,
                                              list_position=pos, source_name=name))

    innings = d.get("innings", [])
    first_innings = (0, 0)
    totals: list[tuple[int, int]] = []  # regulation innings (runs incl. penalties, batter dismissals)
    for n, inn in enumerate(innings, start=1):
        bat = inn["team"]
        bowl = next((t for t in teams if t != bat), bat)
        tgt, pen = inn.get("target", {}), inn.get("penalty_runs", {})
        rows["innings"].append(dict(
            match_id=match_id, innings_number=n, batting_team_id=team_id(bat), bowling_team_id=team_id(bowl),
            is_super_over=bool(inn.get("super_over")), declared=bool(inn.get("declared")),
            forfeited=bool(inn.get("forfeited")), target_runs=tgt.get("runs"),
            target_overs=float(tgt["overs"]) if tgt.get("overs") is not None else None,
            penalty_runs_pre=pen.get("pre"), penalty_runs_post=pen.get("post"),
            miscounted_overs_json=json.dumps(inn["miscounted_overs"]) if inn.get("miscounted_overs") else None,
            absent_hurt_ids=[pid(x) for x in inn.get("absent_hurt", [])]))
        for s, pp in enumerate(inn.get("powerplays", []), start=1):
            rows["powerplays"].append(dict(match_id=match_id, innings_number=n, seq=s, from_over=float(pp["from"]),
                                           to_over=float(pp["to"]), type=pp.get("type", "")))
        seq = legal_count = falls = runs_total = 0
        for ov in inn.get("overs", []):
            for b, dl in enumerate(ov["deliveries"], start=1):
                seq += 1
                ex, runs = dl.get("extras", {}), dl["runs"]
                is_legal = not ex.get("wides") and not ex.get("noballs")
                legal_count += is_legal
                runs_total += runs["total"]
                wk = dl.get("wickets", [])
                repl = dl.get("replacements", {})
                rows["deliveries"].append(dict(
                    match_id=match_id, innings_number=n, delivery_seq=seq, over_index=ov["over"], ball_in_over=b,
                    legal_ball_in_innings=legal_count, is_legal=is_legal, batter_id=pid(dl["batter"]),
                    non_striker_id=pid(dl["non_striker"]), bowler_id=pid(dl["bowler"]),
                    runs_batter=runs["batter"], runs_extras=runs["extras"], runs_total=runs["total"],
                    non_boundary=bool(runs.get("non_boundary")), wides=ex.get("wides", 0),
                    noballs=ex.get("noballs", 0), byes=ex.get("byes", 0), legbyes=ex.get("legbyes", 0),
                    penalty=ex.get("penalty", 0), wicket_count=len(wk), has_review="review" in dl,
                    has_replacement=bool(repl)))
                for wi, w in enumerate(wk, start=1):
                    fielders = w.get("fielders", [])
                    credited, batter_dismissal = classify_dismissal(w["kind"])
                    rows["dismissals"].append(dict(
                        match_id=match_id, innings_number=n, delivery_seq=seq, wicket_index=wi,
                        player_out_id=pid(w["player_out"]), kind=w["kind"],
                        bowler_credited=credited, is_batter_dismissal=batter_dismissal,
                        fielder_ids=[pid(f["name"]) for f in fielders if f.get("name") in people],
                        fielders_json=json.dumps(fielders) if fielders else None))
                    falls += batter_dismissal
                rs = 0
                for rtype in ("match", "role"):
                    for r in repl.get(rtype, []):
                        rs += 1
                        rows["replacements"].append(dict(
                            match_id=match_id, innings_number=n, delivery_seq=seq, seq=rs, replacement_type=rtype,
                            team_id=team_id(r["team"]) if r.get("team") else None,
                            player_in_id=pid(r["in"]) if r.get("in") else None,
                            player_out_id=pid(r["out"]) if r.get("out") else None,
                            role=r.get("role"), reason=r.get("reason")))
        if n == 1:
            first_innings = (legal_count, falls)
        if not inn.get("super_over"):
            totals.append((runs_total + (pen.get("pre") or 0) + (pen.get("post") or 0), falls))

    std = COMPETITIONS[comp]["scheduled_overs"]
    reasons = replay_ineligibility(info, innings, std, first_innings, totals)
    ev, out, toss, dates = info.get("event", {}), info.get("outcome", {}), info.get("toss", {}), info["dates"]
    by = out.get("by", {})
    rows["matches"].append(dict(
        match_id=match_id, competition_id=comp, format=COMPETITIONS[comp]["format"],
        match_type=info.get("match_type", ""), match_type_number=info.get("match_type_number"),
        gender=info.get("gender", ""), team_type=info.get("team_type", ""), season=str(info.get("season", "")),
        event_name=ev.get("name"), event_match_number=ev.get("match_number"),
        event_group=str(ev["group"]) if ev.get("group") is not None else None, event_stage=ev.get("stage"),
        start_date=_date(dates[0]), end_date=_date(dates[-1]), n_dates=len(dates),
        venue_id=venue_id, venue_source_name=info.get("venue"), city=info.get("city"),
        team1_id=team_id(teams[0]), team2_id=team_id(teams[1]), team1_source_name=teams[0],
        team2_source_name=teams[1], scheduled_overs=info.get("overs"), balls_per_over=info.get("balls_per_over", 6),
        toss_winner_team_id=team_id(toss["winner"]) if toss.get("winner") else None,
        toss_decision=toss.get("decision"),
        missing_fields=sorted(json.dumps(m) if not isinstance(m, str) else m for m in info.get("missing", [])),
        has_super_over=any(i.get("super_over") for i in innings),
        has_miscounted_overs=any(i.get("miscounted_overs") for i in innings),
        has_absent_hurt=any(i.get("absent_hurt") for i in innings),
        has_penalty_runs=any(i.get("penalty_runs") for i in innings), has_supersubs="supersubs" in info,
        unresolved_people=len(unresolved), replay_eligible=not reasons, replay_ineligibility_reasons=reasons,
        source_archive=COMPETITIONS[comp]["source_archive"], source_file=source_file,
        data_version=meta.get("data_version", ""), source_created=_date(meta.get("created")),
        source_revision=meta.get("revision")))
    rows["match_outcomes"].append(dict(
        match_id=match_id, winner_team_id=team_id(out["winner"]) if out.get("winner") else None,
        result=out.get("result"), method=out.get("method"), by_runs=by.get("runs"), by_wickets=by.get("wickets"),
        by_innings=by.get("innings"),
        eliminator_team_id=team_id(out["eliminator"]) if out.get("eliminator") else None,
        bowl_out_json=json.dumps(info["bowl_out"]) if info.get("bowl_out") else None,
        player_of_match_ids=[pid(x) for x in info.get("player_of_match", [])]))
    rows["player_names"] = [dict(player_id=people[n], source_name=n) for n in sorted(referenced)]
    return rows
