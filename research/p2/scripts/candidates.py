"""P2 candidate replay match search (2025-2026). DEVELOPER-ONLY: output contains match results (spoilers).

Usage:
  python research/p2/scripts/candidates.py rank            > research/p2/outputs/candidates_rank.txt
  python research/p2/scripts/candidates.py detail ID [ID]  > research/p2/outputs/candidates_detail.txt
All prior-history numbers use reference matches dated strictly before the candidate match date.
Scoring is a research heuristic for shortlisting, not a product ranking formula.
"""
import json
import sys

import numpy as np
import pandas as pd

from common import load

pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 30)
M, D = load()
NAME = pd.concat([D[["batter", "batter_name"]].set_axis(["id", "n"], axis=1),
                  D[["bowler", "bowler_name"]].set_axis(["id", "n"], axis=1)]).drop_duplicates("id").set_index("id").n.to_dict()
FULL = {"India", "Australia", "England", "South Africa", "New Zealand", "Pakistan", "Sri Lanka", "West Indies",
        "Bangladesh", "Afghanistan", "Zimbabwe", "Ireland"}
FMT = {"ipl": "t20", "t20i": "t20", "odi": "odi"}
# Prior appearances per player per format, ordered by date, for "recognisable player" counting.
APP = (M.assign(pl=M.players.apply(lambda s: [p for v in json.loads(s).values() for p in v]), fmt=M.comp.map(FMT))
       .explode("pl")[["pl", "date", "fmt", "comp"]])


def prior_apps(pids, date, fmt) -> dict:
    a = APP[(APP.fmt == fmt) & (APP.date < date) & APP.pl.isin(pids)]
    return a.pl.value_counts().to_dict()


def match_features(m) -> dict:
    d = D[D.match_id == m.match_id]
    fmt = FMT[m.comp]
    pids = [p for v in json.loads(m.players).values() for p in v]
    apps = prior_apps(pids, m.date, fmt)
    stars = sum(1 for p in pids if apps.get(p, 0) >= (100 if fmt == "t20" else 80))
    ch = d[d.inn == 1]
    balls_used = int(ch.legal.sum())
    std_balls = (20 if fmt == "t20" else 50) * 6
    close = (m.by_runs is not None and not pd.isna(m.by_runs) and m.by_runs <= 12) or \
            (m.by_wkts is not None and not pd.isna(m.by_wkts) and balls_used >= std_balls - 6)
    bat = d.groupby("batter").r_bat.sum()
    bowl = d.groupby("bowler").bowler_wkt.sum()
    # matchups that occurred in this match and their prior same-format sample size (cutoff: date < match date)
    pairs = d.groupby(["batter", "bowler"]).size().index
    prior = D[(D.date < m.date) & (D.is_t20 == (fmt == "t20"))]
    pp = prior.set_index(["batter", "bowler"]).index
    pc = pd.Series(1, index=pp).groupby(level=[0, 1]).size()
    strong = int(sum(pc.get(p, 0) >= 30 for p in pairs))
    return dict(stars=stars, close=bool(close), fifties=int((bat >= 50).sum()), three_fors=int((bowl >= 3).sum()),
                strong_matchups=strong, balls_used_chase=balls_used)


def rank() -> None:
    S = M[M.standard & (M.date >= "2025-01-01")].copy()
    t20i_full = S.comp.eq("t20i") & S.teams.apply(lambda t: all(x in FULL for x in t))
    odi_full = S.comp.eq("odi") & S.teams.apply(lambda t: all(x in FULL for x in t))
    S = S[S.comp.eq("ipl") | t20i_full | odi_full]
    rows = []
    for m in S.itertuples():
        f = match_features(m)
        score = f["stars"] + 3 * f["close"] + f["fifties"] + f["three_fors"] + 0.5 * f["strong_matchups"]
        rows.append(dict(match_id=m.match_id, comp=m.comp, date=m.date, teams=" v ".join(m.teams),
                         venue=m.venue, event=m.event, stage=m.stage, winner=m.winner, by_runs=m.by_runs,
                         by_wkts=m.by_wkts, score=score, **f))
    R = pd.DataFrame(rows).sort_values("score", ascending=False)
    R.to_pickle(__import__("common").DATA / "candidates_rank.pkl")
    for comp, n in [("ipl", 15), ("t20i", 12), ("odi", 8)]:
        print(f"\n==== {comp} top {n} (of {int((R.comp == comp).sum())} eligible standard 2025-26 matches)")
        print(R[R.comp == comp].head(n).drop(columns=["comp"]).to_string(index=False))


def detail(mid: str) -> None:
    m = M[M.match_id == mid].iloc[0]
    d = D[D.match_id == mid]
    fmt = FMT[m.comp]
    print(f"\n######## {mid} | {m.comp} | {m.date} | {' v '.join(m.teams)} | {m.venue} | {m.event} {m.stage or ''}")
    print(f"toss: {m.toss_winner} {m.toss_decision} | result: {m.winner} by {m.by_runs or ''} runs {m.by_wkts or ''} wkts")
    pl = json.loads(m.players)
    for t, ids in pl.items():
        print(f"  {t} ({len(ids)} listed): {', '.join(NAME.get(i, i) for i in ids)}")
    for inn, g in d.groupby("inn"):
        ov = g.groupby("over").agg(runs=("r_total", "sum"), w=("fall", "sum"), bowler=("bowler_name", "first"))
        ov["score"] = ov.runs.cumsum()
        ov["wk"] = ov.w.cumsum()
        print(f"  inn {inn + 1} {g.bat_team.iloc[0]}: " +
              " | ".join(f"{o + 1}:{r.score}/{r.wk}{'*' if r.w else ''}({r.bowler.split()[-1]})" for o, r in ov.iterrows()))
    bat = d.groupby(["inn", "batter_name"]).agg(r=("r_bat", "sum"), b=("faced", "sum")).query("r >= 30")
    bowl = d.groupby(["inn", "bowler_name"]).agg(w=("bowler_wkt", "sum"), r=("conceded", "sum")).query("w >= 2")
    print("  bat 30+:", bat.reset_index().values.tolist())
    print("  bowl 2+ wkts:", bowl.reset_index().values.tolist())
    if m.comp == "ipl" or True:
        last = d[(d.inn == 1)].sort_values("seq")
        lo = last[last.over == last.over.max()]
        if len(lo):
            s = lo.iloc[0]
            print(f"  final over of chase: over {s.over + 1}, bowler {s.bowler_name}, need {s.target - s.score_before} "
                  f"with {10 - s.wkts_before} wkts left, {int(120 if fmt == 't20' else 300) - s.legal_before} balls left")
    # Strongest prior matchups that occurred in this match (cutoff strictly before match date)
    prior = D[(D.date < m.date) & (D.is_t20 == (fmt == "t20"))]
    pairs = d.groupby(["batter", "bowler"]).agg(balls_in_match=("faced", "sum")).reset_index()
    rows = []
    for p in pairs.itertuples():
        x = prior[(prior.batter == p.batter) & (prior.bowler == p.bowler)]
        if len(x) >= 24:
            dis = int(x[x.players_out.fillna("").str.contains(p.batter)].bowler_wkt.sum())
            comps = x.comp.value_counts().to_dict()
            rows.append((NAME[p.batter], NAME[p.bowler], int(x.faced.sum()), int(x.r_bat.sum()), dis, comps, p.balls_in_match))
    rows.sort(key=lambda r: -r[2])
    print("  prior matchups >=24 deliveries (balls, runs, bowler-credited dismissals, comp split, balls in this match):")
    for r in rows[:8]:
        print("    ", r)
    # Prior career volume for key players in this match
    pids = [p for v in pl.values() for p in v]
    apps = prior_apps(pids, m.date, fmt)
    top = sorted(apps.items(), key=lambda x: -x[1])[:8]
    print("  prior same-format appearances (top):", [(NAME.get(p, p), n) for p, n in top])
    for pid, n in top[:4]:
        pb = prior[prior.bowler == pid]
        pt = prior[prior.batter == pid]
        print(f"    {NAME.get(pid, pid)}: prior balls faced={int(pt.faced.sum())} (death {int(pt[pt.phase.isin(['death', 'p3'])].faced.sum())}), "
              f"prior legal balls bowled={int(pb.legal.sum())} (death {int(pb[pb.phase.isin(['death', 'p3'])].legal.sum())})")


if __name__ == "__main__":
    if sys.argv[1] == "rank":
        rank()
    else:
        for mid in sys.argv[2:]:
            detail(mid)
