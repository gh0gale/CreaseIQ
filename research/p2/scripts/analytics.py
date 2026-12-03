"""P2 exploratory historical-intelligence feasibility calculations.

Usage: python research/p2/scripts/analytics.py > research/p2/outputs/analytics.txt
All numbers are exploratory feasibility checks over the full downloaded archives (no replay cutoff)
unless a cutoff is stated. Definitions: see common.py docstring.
"""
import numpy as np
import pandas as pd

from common import PLAYERS, bat_summary, batting_entries, bowl_summary, comp_split, load

pd.set_option("display.width", 220)
pd.set_option("display.max_columns", 30)
M, D = load()
T20 = D[D.is_t20]
NAME = D.drop_duplicates("bowler").set_index("bowler").bowler_name.to_dict()
NAME.update(D.drop_duplicates("batter").set_index("batter").batter_name.to_dict())


def h(t: str) -> None:
    print(f"\n{'=' * 8} {t}")


def sanity() -> None:
    h("SANITY CHECKS")
    inn = D[D["std"] & D.is_t20].groupby(["match_id", "inn"]).agg(legal=("legal", "sum"), runs=("r_total", "sum"))
    print("standard T20 innings with >120 legal balls:", int((inn.legal > 120).sum()), "of", len(inn))
    q = D[D.is_t20].groupby(["match_id", "inn", "bowler"]).legal.sum()
    print("T20 bowler-innings with >24 legal balls (quota breach / data issue):", int((q > 24).sum()), "of", len(q))
    q = D[~D.is_t20].groupby(["match_id", "inn", "bowler"]).legal.sum()
    print("ODI bowler-innings with >60 legal balls:", int((q > 60).sum()), "of", len(q))
    first = D[(D.inn == 0)].groupby("match_id").r_total.sum()
    t = M.set_index("match_id")
    ok = t[t.method.isna() & t.target_runs_1.notna()]
    diff = (ok.target_runs_1 - first.reindex(ok.index) - 1)
    print("target == first-innings total + 1 (no DLS):", int((diff == 0).sum()), "of", int(diff.notna().sum()),
          "| mismatches:", int((diff != 0).sum()))
    w = D.groupby(["match_id", "inn"]).fall.sum()
    print("innings with >10 falls of wicket:", int((w > 10).sum()))
    print("deliveries with >1 wicket:", int((D.n_wkts > 1).sum()))
    # bowler wicket attribution check: run outs must never be credited
    print("run-out rows credited to bowler:", int(D[D.wkt_kinds.str.contains("run out", na=False) &
                                                    ~D.wkt_kinds.str.contains(";", na=False)].bowler_wkt.sum()))


def bowling() -> None:
    h("BOWLING: BUMRAH (full archive, no cutoff)")
    b = D[D.bowler == PLAYERS["Bumrah"]]
    print(comp_split(b, bowl_summary).to_string())
    print("\nBy phase (T20 only):")
    for ph in ["powerplay", "middle", "death"]:
        print(ph, comp_split(b[b.phase == ph], bowl_summary).loc[["IPL", "T20I", "T20 combined"]].to_dict("index"))
    # opening overs: first over of an innings (over 0) bowled by him
    op = b[(b.over == 0) & b.is_t20].groupby(["match_id", "inn", "comp"]).agg(
        wk=("bowler_wkt", "sum"), runs=("conceded", "sum")).reset_index()
    print("\nOpening overs (over 1 of innings):")
    for c, g in [("IPL", op[op.comp == "ipl"]), ("T20I", op[op.comp == "t20i"]), ("T20 combined", op)]:
        print(f"  {c}: overs={len(g)} overs_with_credited_wkt={int((g.wk > 0).sum())} "
              f"mean_runs={g.runs.mean():.2f}" if len(g) else f"  {c}: none")
    # Who else bowls opening overs often (other established bowlers)
    allop = T20[T20.over == 0].groupby(["bowler", "match_id", "inn"]).bowler_wkt.sum().reset_index()
    top = allop.groupby("bowler").agg(overs=("match_id", "size"), with_wkt=("bowler_wkt", lambda s: (s > 0).sum()))
    top["name"] = top.index.map(NAME)
    print("\nMost opening overs bowled (T20 combined), top 8:\n", top.sort_values("overs", ascending=False).head(8).to_string())
    final_over_defence(b, "Bumrah")


def final_over_defence(b: pd.DataFrame, who: str) -> None:
    """Final over (over index 19) of a standard-length second innings, bowled while defending."""
    fo = b[(b.inn == 1) & (b.over == 19) & b.is_t20 & b.method.isna() & (b.target_overs.fillna(20) == 20)]
    start = fo.sort_values("seq").groupby(["match_id"]).first().reset_index()
    start["req"] = start.target - start.score_before
    start["wkts_left"] = 10 - start.wkts_before
    start["defended"] = np.select([start.winner == start.bowl_team, start.result == "tie"], ["defended", "tie"], "lost")
    start["band"] = pd.cut(start.req, [-100, 6, 11, 18, 400], labels=["<=6", "7-11", "12-18", "19+"])
    h(f"FINAL OVER WHILE DEFENDING: {who}")
    print("all final overs bowled while defending:", len(start), "by comp:", start.comp.value_counts().to_dict())
    print(start.groupby(["comp", "band"], observed=False).defended.value_counts().unstack(fill_value=0).to_string())
    s = start[start.band == "12-18"]
    print("\n12-18 required: n =", len(s), "| wickets remaining dist:", s.wkts_left.value_counts().sort_index().to_dict())
    print("12-18 required detail:")
    print(s[["match_id", "date", "comp", "venue", "bat_team", "req", "wkts_left", "defended"]].to_string(index=False))
    if len(s):
        v, o = s.venue.mode()[0], s.bat_team.mode()[0]
        print(f"+ venue filter ({v}): {int((s.venue == v).sum())} | + opposition filter ({o}): {int((s.bat_team == o).sum())}")


def league_final_over() -> None:
    h("LEAGUE-WIDE FINAL-OVER DEFENCES (all bowlers, standard-length 2nd innings, req 12-18 at start of over 20)")
    fo = T20[(T20.inn == 1) & (T20.over == 19) & T20.method.isna() & (T20.target_overs.fillna(20) == 20)]
    st = fo.sort_values("seq").groupby("match_id").first().reset_index()
    st["req"] = st.target - st.score_before
    st["wkts_left"] = 10 - st.wkts_before
    s = st[st.req.between(12, 18)]
    s = s.assign(defended=np.select([s.winner == s.bowl_team, s.result == "tie"], ["defended", "tie"], "lost"))
    print(s.groupby("comp").defended.value_counts().unstack(fill_value=0).to_string())
    print("wickets remaining (IPL):", s[s.comp == "ipl"].wkts_left.value_counts().sort_index().to_dict())
    print("IPL by era:", s[s.comp == "ipl"].groupby(s.year >= 2023).defended.value_counts().unstack(fill_value=0).to_dict("index"))
    top = s.groupby("bowler").size().sort_values(ascending=False).head(6)
    print("bowlers with most such overs:", {NAME.get(k, k): int(v) for k, v in top.items()})


def batting() -> None:
    E = batting_entries(D)
    for who in ["Kohli", "Jadeja", "Hardik", "Suryakumar", "Pollard"]:
        pid = PLAYERS[who]
        h(f"BATTING: {who}")
        b = D[D.batter == pid]
        outs = D[D.players_out.fillna("").str.contains(pid)]
        s = comp_split(b, bat_summary)
        s["dismissals"] = pd.Series({"IPL": (outs.comp == "ipl").sum(), "T20I": (outs.comp == "t20i").sum(),
                                     "T20 combined": outs.is_t20.sum(), "ODI": (outs.comp == "odi").sum()})
        print(s.to_string())
        print("years:", f"{b.year.min()}-{b.year.max()}" if len(b) else "none")
        t = b[b.is_t20]
        print("T20 phase balls/SR:", {ph: (int(g.faced.sum()), round(g.r_bat.sum() / max(g.faced.sum(), 1) * 100, 1))
                                     for ph, g in t.groupby("phase")})
        e = E[(E.pid == pid) & E.is_t20]
        print("T20 entries: innings =", len(e), "| 1st inns:", int((e.inn == 0).sum()), "chase:", int((e.inn == 1).sum()))
        print("  position dist:", e.pos.value_counts().sort_index().to_dict())
        print("  entry over (1-based) dist:", (e.over + 1).value_counts().sort_index().to_dict())
        late = e[e.over >= 14]
        print("  late entries (over 15+):", len(late), "| IPL:", int((late.comp == "ipl").sum()), "T20I:",
              int((late.comp == "t20i").sum()))
        ch = e[(e.inn == 1) & e.target.notna()]
        rrr = (ch.target - ch.score_before) / ((120 - ch.legal_before).clip(lower=1) / 6)
        print("  chase entries with required RR >= 10 at entry:", int((rrr >= 10).sum()), "of", len(ch))
        # Observations of comparable high-requirement chase state while at crease (distinct innings)
        c = t[(t.inn == 1) & t.target.notna()]
        bl = 120 - c.legal_before
        req = c.target - c.score_before
        st = c[bl.between(25, 36) & req.between(40, 60) & ((10 - c.wkts_before) >= 5)]
        print("  innings at crease when 25-36 balls left, 40-60 needed, >=5 wkts in hand:",
              st.groupby(["match_id"]).ngroups, "(IPL", st[st.comp == "ipl"].match_id.nunique(), ")")
    h("ODI: Kohli phase samples (separate from T20)")
    o = D[(D.batter == PLAYERS["Kohli"]) & ~D.is_t20]
    print({ph: (int(g.faced.sum()), round(g.r_bat.sum() / max(g.faced.sum(), 1) * 100, 1)) for ph, g in o.groupby("phase")})


def matchup(bat: str, bowl: str, d: pd.DataFrame = D) -> pd.DataFrame:
    m = d[(d.batter == bat) & (d.bowler == bowl)]

    def f(x):
        bf = int(x.faced.sum())
        dis = int(x[x.players_out.fillna("").str.contains(bat)].bowler_wkt.sum())
        return pd.Series({"matches": x.match_id.nunique(), "balls": bf, "runs": int(x.r_bat.sum()), "dismissals": dis,
                          "SR": round(x.r_bat.sum() / bf * 100, 1) if bf else np.nan,
                          "dots": int(((x.r_bat == 0) & x.faced).sum()), "4s": int((x.r_bat == 4).sum()),
                          "6s": int((x.r_bat == 6).sum())})
    return comp_split(m, f)


def matchups() -> None:
    for bt, bw in [("Kohli", "Bumrah"), ("Jadeja", "Bumrah"), ("Suryakumar", "Bumrah")]:
        h(f"MATCHUP: {bt} v {bw}")
        print(matchup(PLAYERS[bt], PLAYERS[bw]).to_string())
    h("Most-faced T20 matchups (balls), with competition split")
    g = T20.groupby(["batter", "bowler"]).agg(balls=("faced", "sum"), ipl=("comp", lambda s: (s == "ipl").sum()),
                                              t20i=("comp", lambda s: (s == "t20i").sum())).sort_values("balls", ascending=False).head(10)
    g.index = [f"{NAME.get(a, a)} v {NAME.get(b, b)}" for a, b in g.index]
    print(g.to_string())
    pairs = T20.groupby(["batter", "bowler"]).faced.sum()
    print("\nDistribution of T20 batter-bowler pair sample sizes (balls):",
          pd.cut(pairs, [0, 5, 11, 23, 47, 1000]).value_counts().sort_index().to_dict())


def match_intel() -> None:
    S = D[D["std"]]
    h("FIRST-INNINGS TOTALS (standard matches)")
    fi = S[S.inn == 0].groupby(["match_id", "comp", "year", "venue"]).r_total.sum().reset_index()
    fi["era"] = np.where(fi.comp != "ipl", "-", np.where(fi.year >= 2023, "IPL 2023+", "IPL <=2022"))
    print(fi.groupby(["comp", "era"]).r_total.describe(percentiles=[.25, .5, .75]).round(1).to_string())
    print("\nIPL 200+ first-innings share by era:", fi[fi.comp == "ipl"].groupby("era").r_total.apply(lambda s: round((s >= 200).mean() * 100, 1)).to_dict())
    h("PHASE RUN RATES (runs per over, standard matches)")
    ph = S.groupby(["comp", "phase"]).apply(lambda g: round(g.r_total.sum() / g.legal.sum() * 6, 2), include_groups=False).unstack()
    print(ph.to_string())
    ipl = S[S.comp == "ipl"]
    print("IPL by era:\n", ipl.groupby([ipl.year >= 2023, "phase"]).apply(lambda g: round(g.r_total.sum() / g.legal.sum() * 6, 2), include_groups=False).unstack().to_string())
    h("VENUE SAMPLE SIZES (IPL standard first innings)")
    vn = fi[fi.comp == "ipl"].assign(v=lambda x: x.venue.str.split(",").str[0])
    vc = vn.groupby("v").agg(n=("r_total", "size"), n_2023plus=("year", lambda y: (y >= 2023).sum()), median=("r_total", "median"))
    print(vc.sort_values("n", ascending=False).head(10).to_string())
    h("CHASE OUTCOMES AT COMPARABLE STATES: after 15 overs (90 legal balls) of chase, standard T20")
    c = S[(S.inn == 1) & S.is_t20 & (S.legal_before == 90)].drop_duplicates("match_id")
    c = c.assign(req=c.target - c.score_before, wl=10 - c.wkts_before, won=(c.winner == c.bat_team))
    for comp in ["ipl", "t20i"]:
        x = c[c.comp == comp]
        f0 = x[x.req.between(40, 55)]
        f1 = f0[f0.wl.between(5, 7)]
        f2 = f1[f1.year >= 2023] if comp == "ipl" else f1
        print(f"{comp}: chases reaching 15 overs={len(x)} | need 40-55: n={len(f0)} won={f0.won.mean():.0%} "
              f"| +5-7 wkts left: n={len(f1)} won={f1.won.mean():.0%} | +era 2023+: n={len(f2)}")
        v = f1.venue.str.split(",").str[0].mode()
        if len(v):
            print(f"   + most common venue ({v[0]}): n={int((f1.venue.str.split(',').str[0] == v[0]).sum())}; "
                  f"+ specific opposition (most common bowling team {f1.bowl_team.mode()[0]}): n={int((f1.bowl_team == f1.bowl_team.mode()[0]).sum())}")
    h("OPPOSITION SAMPLE SIZES: IPL head-to-head match counts (standard), top/bottom")
    mm = M[(M.comp == "ipl") & M.standard].teams.apply(lambda t: " v ".join(sorted(t))).value_counts()
    print("pairs:", len(mm), "| median matches per pair:", mm.median(), "| max:", mm.max(), "| pairs with <10:", int((mm < 10).sum()))
    h("ODI: first-innings totals and chase state after 40 overs (separate)")
    o = S[~S.is_t20]
    print(o[o.inn == 0].groupby("match_id").r_total.sum().describe(percentiles=[.25, .5, .75]).round(1).to_dict())
    oc = o[(o.inn == 1) & (o.legal_before == 240)].drop_duplicates("match_id")
    oc = oc.assign(req=oc.target - oc.score_before, wl=10 - oc.wkts_before, won=oc.winner == oc.bat_team)
    f = oc[oc.req.between(60, 80)]
    print(f"chases at 40 overs: {len(oc)} | need 60-80: n={len(f)} won={f.won.mean():.0%} | +5-7 wkts left: n={len(f[f.wl.between(5, 7)])}")


def funnel() -> None:
    h("SAMPLE FUNNEL 1: Bumrah bowling, final over defending 12-18 (cumulative filters)")
    b = D[D.bowler == PLAYERS["Bumrah"]]
    steps = [("all deliveries (all formats)", b), ("T20 (IPL+T20I)", b[b.is_t20]), ("IPL only", b[b.comp == "ipl"]),
             ("death overs", b[(b.comp == "ipl") & (b.phase == "death")]),
             ("final over (20)", b[(b.comp == "ipl") & (b.over == 19)]),
             ("defending (2nd inns)", b[(b.comp == "ipl") & (b.over == 19) & (b.inn == 1)])]
    for name, x in steps:
        print(f"  {name}: deliveries={len(x)} overs/innings={x.groupby(['match_id', 'inn']).ngroups}")
    x = steps[-1][1].sort_values("seq").groupby("match_id").first()
    req = x.target - x.score_before
    for name, y in [("req 12-18", x[req.between(12, 18)]), ("+ >=5 wkts left", x[req.between(12, 18) & (x.wkts_before <= 5)]),
                    ("+ venue Wankhede", x[req.between(12, 18) & x.venue.str.contains("Wankhede")]),
                    ("+ since 2023", x[req.between(12, 18) & (x.year >= 2023)])]:
        print(f"  {name}: overs={len(y)}")
    h("SAMPLE FUNNEL 2: IPL chase states, death overs (cumulative)")
    c = D[(D.comp == "ipl") & (D.inn == 1) & D["std"]]
    steps = [("IPL chase deliveries", c), ("death phase", c[c.phase == "death"]),
             ("balls left 13-24", c[(c.phase == "death") & (120 - c.legal_before).between(13, 24)])]
    x = steps[-1][1]
    x = x.assign(req=x.target - x.score_before, wl=10 - x.wkts_before)
    steps += [("+ need 25-40", x[x.req.between(25, 40)]), ("+ 4-6 wkts left", x[x.req.between(25, 40) & x.wl.between(4, 6)])]
    y = steps[-1][1]
    steps += [("+ venue Wankhede", y[y.venue.str.contains("Wankhede")]), ("+ chasing team MI", y[y.bat_team == "Mumbai Indians"]),
              ("+ 2023+ era", y[y.year >= 2023])]
    for name, z in steps:
        print(f"  {name}: deliveries={len(z)} distinct matches={z.match_id.nunique()}")
    h("SAMPLE FUNNEL 3: Kohli batting (cumulative)")
    k = D[D.batter == PLAYERS["Kohli"]]
    for name, z in [("all", k), ("T20", k[k.is_t20]), ("IPL", k[k.comp == "ipl"]), ("IPL chase", k[(k.comp == "ipl") & (k.inn == 1)]),
                    ("IPL chase death", k[(k.comp == "ipl") & (k.inn == 1) & (k.phase == "death")]),
                    ("+ v MI", k[(k.comp == "ipl") & (k.inn == 1) & (k.phase == "death") & (k.bowl_team == "Mumbai Indians")]),
                    ("+ at Chinnaswamy", k[(k.comp == "ipl") & (k.inn == 1) & (k.phase == "death") & k.venue.str.contains("Chinnaswamy")])]:
        print(f"  {name}: balls={int(z.faced.sum())} innings={z.groupby(['match_id', 'inn']).ngroups}")


def formats() -> None:
    h("FORMAT COMPARISON")
    for comp in ["ipl", "t20i", "odi"]:
        x = D[D.comp == comp]
        q = x.groupby(["match_id", "inn", "bowler"]).legal.sum()
        print(f"{comp}: max bowler legal balls per innings p99={q.quantile(.99):.0f} max={q.max()} | "
              f"wides/legal={x.wides.gt(0).sum() / x.legal.sum():.3f} noballs/legal={x.noballs.gt(0).sum() / x.legal.sum():.3f}")
    # T20I: associate-heavy
    full = {"India", "Australia", "England", "South Africa", "New Zealand", "Pakistan", "Sri Lanka", "West Indies",
            "Bangladesh", "Afghanistan", "Zimbabwe", "Ireland"}
    t = M[M.comp == "t20i"]
    both = t.teams.apply(lambda ts: all(x in full for x in ts))
    print(f"T20I matches between two ICC full members: {int(both.sum())} of {len(t)}")
    S = D[D["std"] & (D.comp == "t20i") & (D.inn == 0)]
    tot = S.groupby("match_id").r_total.sum()
    fm = t[both].match_id
    print("T20I first-innings median: full-member v full-member", tot[tot.index.isin(fm)].median(), "| other", tot[~tot.index.isin(fm)].median())


if __name__ == "__main__":
    sanity()
    bowling()
    league_final_over()
    batting()
    matchups()
    match_intel()
    funnel()
    formats()
