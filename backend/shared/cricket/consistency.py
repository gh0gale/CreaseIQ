"""Dataset-wide reconstruction check (M2 milestone validation).

Replays every match to its final event with the Python engine and compares the result with
  (a) the independently computed SQL derived tables (f0_data/derive.sql): innings totals, batting and bowling lines;
  (b) source facts the engine does not use for scoring: the recorded chase target and the recorded result margin.
Usage (from backend/):  uv run python -m shared.cricket.consistency [--eligible-only] [--limit N]
"""
import argparse
import sys
import time
from collections import Counter, defaultdict

from shared.cricket.replay import ReplayService
from shared.cricket.state import replay
from shared.db import Database, default_db_path


def _index(rows: list[dict], *keys: str) -> dict:
    out = defaultdict(dict)
    for r in rows:
        out[r["match_id"]][tuple(r[k] for k in keys)] = r
    return out


def check_match(svc: ReplayService, mid: str, sql: dict) -> list[str]:
    tl = svc._load(mid, require_eligible=False)
    st = replay(tl.data, list(tl.events), len(tl.events) - 1)
    problems = []
    inns = {i.number: i for i in st.innings}
    for (n,), o in sql["innings"].get(mid, {}).items():
        i = inns.get(n)
        if i is None:
            problems.append(f"innings {n} missing")
            continue
        post = next(x for x in tl.data.innings if x["innings_number"] == n)["penalty_runs_post"] or 0
        if (i.runs - post, i.wickets, i.legal_balls) != (o["runs"], o["wickets"], o["legal_balls"]):
            problems.append(f"innings {n} total {i.runs - post}/{i.wickets} ({i.legal_balls}) "
                            f"!= sql {o['runs']}/{o['wickets']} ({o['legal_balls']})")
        for b in i.batters.values():
            r = sql["batting"].get(mid, {}).get((n, b.player_id))
            got = (b.position, b.runs, b.balls, b.fours, b.sixes, b.dots, b.status == "out")
            want = r and (r["batting_position"], r["runs"], r["balls_faced"], r["fours"], r["sixes"], r["dots"], r["is_out"])
            if got != want:
                problems.append(f"batting {n} {b.player_id} {got} != {want}")
        for w in i.bowlers.values():
            r = sql["bowling"].get(mid, {}).get((n, w.player_id))
            got = (w.legal_balls, w.runs, w.wickets, w.dots, len(w.overs))
            want = r and (r["legal_balls"], r["runs_conceded"], r["wickets"], r["dots"], r["overs_involved"])
            if got != want:
                problems.append(f"bowling {n} {w.player_id} {got} != {want}")
    problems += source_checks(tl, st)
    return problems


def source_checks(tl, st) -> list[str]:
    """Checks against recorded source facts (target, margin). Only meaningful for two-innings regulation matches."""
    out, m, o = [], tl.data.match, tl.data.outcome
    if len(st.innings) != 2:
        return out
    a, b = st.innings
    rec_target = tl.data.innings[1]["target_runs"]
    if rec_target is not None and tl.data.innings[1]["target_overs"] == m["scheduled_overs"] and rec_target != a.runs + 1:
        out.append(f"target: recorded {rec_target} != first innings {a.runs} + 1")
    if o.get("method") or o.get("result"):
        return out
    if o.get("winner_team_id") == a.batting_team_id and o.get("by_runs") is not None and a.runs - b.runs != o["by_runs"]:
        out.append(f"margin: by {o['by_runs']} runs recorded, reconstructed {a.runs - b.runs}")
    if o.get("winner_team_id") == b.batting_team_id:
        if b.end_reason != "target_reached":
            out.append(f"chase won but innings ended {b.end_reason}")
        if o.get("by_wickets") is not None and 10 - b.wickets != o["by_wickets"]:
            out.append(f"margin: by {o['by_wickets']} wickets recorded, reconstructed {10 - b.wickets} wickets in hand")
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--eligible-only", action="store_true")
    p.add_argument("--limit", type=int)
    args = p.parse_args(argv)
    db = Database(default_db_path())
    db.open()
    if not db.ready:
        raise SystemExit(db.error)
    svc = ReplayService(db)
    sql = {
        "innings": _index(db.query("""SELECT match_id, innings_number, arg_max(team_runs_end, over_index) AS runs,
                                      arg_max(team_wickets_end, over_index) AS wickets, sum(legal_balls) AS legal_balls
                                      FROM over_summaries GROUP BY ALL"""), "innings_number"),
        "batting": _index(db.query("SELECT * FROM batting_innings"), "innings_number", "player_id"),
        "bowling": _index(db.query("SELECT * FROM bowling_innings"), "innings_number", "player_id"),
    }
    matches = db.query("SELECT match_id, competition_id, replay_eligible, replay_ineligibility_reasons FROM matches "
                       + ("WHERE replay_eligible " if args.eligible_only else "") + "ORDER BY match_id")[: args.limit]
    t0, failures, kinds = time.perf_counter(), {}, Counter()
    for r in matches:
        try:
            probs = check_match(svc, r["match_id"], sql)
        except Exception as e:  # report and continue: a crash is a reconstruction failure for that match
            probs = [f"engine error: {type(e).__name__}: {e}"]
        if probs:
            failures[r["match_id"]] = (r, probs)
            for x in probs:
                kinds[(r["replay_eligible"], x.split(":")[0].split(" ")[0])] += 1
    secs = time.perf_counter() - t0
    by = Counter((r["competition_id"], r["replay_eligible"]) for r in matches)
    print(f"checked {len(matches)} matches in {secs:.1f}s ({1000 * secs / max(1, len(matches)):.1f} ms/match): {dict(by)}")
    print(f"matches with discrepancies: {len(failures)} "
          f"(replay-eligible: {sum(1 for r, _ in failures.values() if r['replay_eligible'])})")
    for (elig, kind), n in sorted(kinds.items(), key=lambda x: -x[1]):
        print(f"  eligible={elig} {kind}: {n}")
    for mid, (r, probs) in list(failures.items())[:40]:
        print(f"  {mid} {r['competition_id']} eligible={r['replay_eligible']} {r['replay_ineligibility_reasons']}: {probs[:3]}")
    return 1 if any(r["replay_eligible"] for r, _ in failures.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
