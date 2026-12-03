"""Shared exploratory definitions for P2 analyses. Exploratory only; P3 sets final definitions.

Definitions (exploratory):
- Super-over deliveries are excluded from all analyses.
- legal delivery: no wide and no no-ball.
- balls faced (batter): all deliveries except wides (no-balls count as faced).
- runs conceded (bowler): runs off bat + wides + no-ball extras (byes, leg-byes, penalties not charged).
- bowler-credited wicket: bowled, caught, caught and bowled, lbw, stumped, hit wicket.
- fall of wicket: any dismissal except 'retired hurt' and 'retired not out'.
- T20 phases by 0-based over index: powerplay 0-5, middle 6-14, death 15-19 (overs 1-6 / 7-15 / 16-20).
- ODI phases (exploratory only): 0-9, 10-39, 40-49.
- Historical cutoff: reference match date strictly before replay match date.
"""
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
BOWLER_KINDS = {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
NOT_FALL = {"retired hurt", "retired not out"}
STD_OVERS = {"ipl": 20, "t20i": 20, "odi": 50}

PLAYERS = {  # Cricsheet registry identifiers (verified against people.csv)
    "Bumrah": "462411b3", "Kohli": "ba607b88", "Jadeja": "fe93fd9d", "Hardik": "dbe50b21",
    "Suryakumar": "271f83cd", "Pollard": "a757b0d8",
}


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    M = pd.read_pickle(DATA / "matches.pkl")
    F = pd.read_pickle(DATA / "standard_flags.pkl")[["match_id", "nonstd_reasons", "standard"]]
    M = M.merge(F, on="match_id")
    D = pd.read_pickle(DATA / "deliveries.pkl")
    D = D[~D.super_over].copy()
    D["faced"] = D.wides == 0
    D["conceded"] = D.r_bat + D.wides + D.noballs
    kinds = D.wkt_kinds.fillna("")
    D["bowler_wkt"] = kinds.apply(lambda s: sum(k in BOWLER_KINDS for k in s.split(";") if k)).astype(int)
    D["fall"] = kinds.apply(lambda s: sum(k not in NOT_FALL for k in s.split(";") if k)).astype(int)
    D["is_t20"] = D.comp != "odi"
    D["phase"] = np.where(D.is_t20,
                          np.select([D.over <= 5, D.over <= 14], ["powerplay", "middle"], "death"),
                          np.select([D.over <= 9, D.over <= 39], ["p1", "p2"], "p3"))
    D = D.sort_values(["match_id", "inn", "seq"]).reset_index(drop=True)
    g = D.groupby(["match_id", "inn"], sort=False)
    D["score_before"] = g.r_total.cumsum() - D.r_total
    D["wkts_before"] = g.fall.cumsum() - D.fall
    D["legal_before"] = g.legal.cumsum() - D.legal.astype(int)
    tgt = M.set_index("match_id")
    D["target"] = D.match_id.map(tgt.get("target_runs_1"))
    D["std"] = D.match_id.map(tgt.standard)
    D["winner"] = D.match_id.map(tgt.winner)
    D["result"] = D.match_id.map(tgt.result)
    D["method"] = D.match_id.map(tgt.method)
    D["target_overs"] = D.match_id.map(tgt.get("target_overs_1"))
    D["year"] = D.date.str[:4].astype(int)
    return M, D


def comp_split(df: pd.DataFrame, fn) -> pd.DataFrame:
    """Apply fn to IPL, T20I, combined T20 (IPL+T20I) and ODI subsets."""
    parts = {"IPL": df[df.comp == "ipl"], "T20I": df[df.comp == "t20i"], "T20 combined": df[df.is_t20],
             "ODI": df[df.comp == "odi"]}
    return pd.DataFrame({k: fn(v) for k, v in parts.items()}).T


def bowl_summary(d: pd.DataFrame) -> pd.Series:
    lb = int(d.legal.sum())
    return pd.Series({"matches": d.match_id.nunique(), "legal_balls": lb, "runs_conceded": int(d.conceded.sum()),
                      "wkts": int(d.bowler_wkt.sum()), "econ": round(d.conceded.sum() / lb * 6, 2) if lb else np.nan,
                      "dot%": round(((d.r_total == 0) & d.legal).sum() / lb * 100, 1) if lb else np.nan,
                      "boundary%": round(d.r_bat.isin([4, 6]).sum() / lb * 100, 1) if lb else np.nan})


def bat_summary(d: pd.DataFrame) -> pd.Series:
    bf = int(d.faced.sum())
    return pd.Series({"innings": d.groupby(["match_id", "inn"]).ngroups, "balls": bf, "runs": int(d.r_bat.sum()),
                      "SR": round(d.r_bat.sum() / bf * 100, 1) if bf else np.nan,
                      "boundary%": round(d.r_bat.isin([4, 6]).sum() / bf * 100, 1) if bf else np.nan,
                      "dot%": round(((d.r_bat == 0) & d.faced).sum() / bf * 100, 1) if bf else np.nan})


def batting_entries(D: pd.DataFrame) -> pd.DataFrame:
    """One row per (match, innings, batter): batting position (order of first appearance) and entry state."""
    a = D[["match_id", "inn", "seq", "batter", "non_striker", "over", "score_before", "wkts_before", "legal_before",
           "comp", "date", "year", "bat_team", "bowl_team", "venue", "target", "std", "winner", "result", "method",
           "is_t20"]]
    long = pd.concat([a.rename(columns={"batter": "pid"}).drop(columns="non_striker"),
                      a.rename(columns={"non_striker": "pid"}).drop(columns="batter")])
    first = long.sort_values("seq", kind="stable").drop_duplicates(["match_id", "inn", "pid"])
    first = first.sort_values(["match_id", "inn", "seq"], kind="stable")
    first["pos"] = first.groupby(["match_id", "inn"]).cumcount() + 1
    return first
