"""P2 follow-up: Bumrah overs 19-20 while defending (2nd innings), grouped by runs required at start of over.
Usage: python research/p2/scripts/bumrah_death_defence.py
"""
import pandas as pd

from common import PLAYERS, load

M, D = load()
b = D[(D.bowler == PLAYERS["Bumrah"]) & D.is_t20 & (D.inn == 1) & (D.over >= 18) & D.method.isna()
      & (D.target_overs.fillna(20) == 20)]
s = b.sort_values("seq").groupby(["match_id", "over"]).first().reset_index()
s["req"] = s.target - s.score_before
s["balls_left"] = 120 - s.legal_before
s["band"] = pd.cut(s.req, [-100, 11, 18, 30, 400], labels=["<=11", "12-18", "19-30", "31+"])
print("Bumrah overs 19-20 while defending, by over and runs required at start of over:")
print(s.groupby(["comp", s.over + 1, "band"], observed=False).size().unstack(fill_value=0).to_string())
x = s[s.band == "12-18"]
print("\n12-18 required at start of over 19 or 20:", len(x))
print(x.assign(wl=10 - x.wkts_before)[["match_id", "date", "comp", "over", "req", "balls_left", "wl"]].to_string(index=False))
