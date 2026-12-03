"""P2 coverage and data-quality audit. Run after load.py.

Usage: python research/p2/scripts/coverage.py > research/p2/outputs/coverage.txt
"""
import json
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
M = pd.read_pickle(DATA / "matches.pkl")
D = pd.read_pickle(DATA / "deliveries.pkl")
STD_OVERS = {"ipl": 20, "t20i": 20, "odi": 50}


def wickets_in_innings(d):
    # Wickets that end an innings: exclude retired hurt / retired not out (batter may return).
    kinds = d.wkt_kinds.str.split(";").explode()
    return int(kinds.isin(["caught", "bowled", "lbw", "run out", "caught and bowled", "stumped", "hit wicket",
                           "retired out", "obstructing the field", "hit the ball twice", "timed out",
                           "handled the ball"]).sum())


def standard_flags():
    """Flag matches suitable for initial standard replay: full scheduled length, 2 innings,
    no DLS/method, no super over, decided result (win or tie excluded), no miscounted overs."""
    reg = D[~D.super_over]
    inn = reg.groupby(["match_id", "inn"]).agg(legal=("legal", "sum")).reset_index()
    rows = []
    for mid, g in reg.groupby("match_id"):
        per = {}
        for i, gi in g.groupby("inn"):
            per[i] = (int(gi.legal.sum()), wickets_in_innings(gi))
        rows.append((mid, per))
    per = dict(rows)
    out = []
    for m in M.itertuples():
        std = STD_OVERS[m.comp]
        p = per.get(m.match_id, {})
        reasons = []
        if m.overs != std:
            reasons.append("scheduled_overs")
        if m.n_innings - m.n_super_innings != 2:
            reasons.append("innings_count")
        if isinstance(m.method, str):
            reasons.append("method:" + m.method)
        if m.result in ("no result",):
            reasons.append("no_result")
        if m.result == "tie" or m.n_super_innings:
            reasons.append("tie_or_super_over")
        if not isinstance(m.winner, str) and m.result is None:
            reasons.append("no_winner")
        if m.n_dates > 1:
            reasons.append("multi_day")
        t_overs = getattr(m, "target_overs_1", None)
        if pd.notna(t_overs) and t_overs != std:
            reasons.append("revised_target_overs")
        if getattr(m, "miscounted", False) is True:
            reasons.append("miscounted_overs")
        # First innings complete: full legal balls or all out (10 wickets)
        if 0 in p:
            balls, w = p[0]
            if balls < std * 6 and w < 10 and "revised_target_overs" not in reasons:
                reasons.append("first_innings_short")
        out.append((m.match_id, ";".join(reasons)))
    return pd.DataFrame(out, columns=["match_id", "nonstd_reasons"])


def main():
    M["year"] = M.date.str[:4].astype(int)
    print("== Matches per competition")
    for comp, g in M.groupby("comp"):
        d = D[D.comp == comp]
        players = set()
        for s in g.players:
            for ids in json.loads(s).values():
                players.update(ids)
        venues_raw = g.venue.nunique()
        venues_norm = g.venue.str.split(",").str[0].str.strip().nunique()
        print(f"{comp}: matches={len(g)} unique_ids={g.match_id.nunique()} first={g.date.min()} last={g.date.max()} "
              f"2026={int((g.year == 2026).sum())} teams={len(set(t for ts in g.teams for t in ts))} "
              f"players={len(players)} venues_raw={venues_raw} venues_prefix_norm={venues_norm} "
              f"deliveries={len(d)} legal={int(d.legal.sum())} super_over_deliveries={int(d.super_over.sum())}")
        print("   per year:", g.groupby("year").size().to_dict())
        print("   events:", g.event.value_counts(dropna=False).head(8).to_dict() if comp != "ipl" else
              g.season.value_counts().sort_index().to_dict())
    print("\n== Duplicate checks")
    print("duplicate match_id across files:", int(M.match_id.duplicated().sum()))
    key = M.assign(tk=M.teams.apply(lambda t: tuple(sorted(t))))
    dup = key[key.duplicated(["comp", "date", "tk"], keep=False)]
    print("same comp+date+teams (possible duplicates / double-headers):", len(dup))
    print(dup[["match_id", "comp", "date", "teams", "venue"]].to_string() if len(dup) < 20 else dup.head(20))
    xdup = key[key.duplicated(["date", "tk"], keep=False) & (key.comp != key.comp.shift())]
    print("same date+teams across different comps:", len(key[key.duplicated(["date", "tk"], keep=False)]) - len(dup))
    print("\n== Outcomes")
    print(M.groupby("comp").apply(lambda g: pd.Series({
        "winner": g.winner.notna().sum(), "tie": (g.result == "tie").sum(), "no_result": (g.result == "no result").sum(),
        "draw": (g.result == "draw").sum(), "method": g.method.notna().sum(), "super_over_matches": (g.n_super_innings > 0).sum(),
        "multi_day": (g.n_dates > 1).sum(), "nonstd_overs": (g.overs != STD_OVERS[g.name]).sum(),
        "with_replacement_records": (g.n_match_replacements > 0).sum(), "missing_key": 0,
    }), include_groups=False).to_string())
    print("methods:", M.method.value_counts().to_dict())
    print("\n== Players lists: size distribution per team (participants, not confirmed XI)")
    sizes = M.players.apply(lambda s: [len(v) for v in json.loads(s).values()])
    print(M.assign(sz=sizes).explode("sz").groupby("comp").sz.value_counts().unstack(fill_value=0).to_string())
    print("\n== Impact player match replacements in IPL by season")
    ipl = M[M.comp == "ipl"]
    print(ipl.groupby("season").n_match_replacements.agg(["count", lambda s: (s > 0).sum(), "sum"]).tail(6).to_string())
    print("\n== Registry coverage: names in players lists without registry id")
    nores = sum(1 for s in M.players for ids in json.loads(s).values() for i in ids if len(i) != 8)
    print("unresolved:", nores)
    print("\n== Deliveries: players without registry id:", int((D.batter.str.len() != 8).sum() + (D.bowler.str.len() != 8).sum()))
    print("\n== Standard replay suitability")
    F = standard_flags()
    MM = M.merge(F, on="match_id")
    MM["standard"] = MM.nonstd_reasons == ""
    print(MM.groupby("comp").standard.agg(["sum", "count"]).to_string())
    print(MM[MM.year >= 2025].groupby(["comp", "year"]).standard.agg(["sum", "count"]).to_string())
    print("reason counts:", MM.nonstd_reasons.str.split(";").explode().value_counts().drop("", errors="ignore").to_dict())
    MM[["match_id", "comp", "date", "nonstd_reasons", "standard"]].to_pickle(DATA / "standard_flags.pkl")
    print("\n== Data versions / created / revision")
    print(M.groupby("comp").agg(created_max=("created", "max"), rev_max=("revision", "max")).to_string())


if __name__ == "__main__":
    main()
