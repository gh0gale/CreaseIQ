"""P2 exploratory loader: flatten Cricsheet JSON archives into two pickled DataFrames.

Usage: python research/p2/scripts/load.py
Input:  research/p2/data/ext/{ipl,t20s_male,odis_male}/*.json  (extracted official archives)
Output: research/p2/data/matches.pkl, deliveries.pkl, inventory.json

Exploration only - not a production ingestion pipeline.
"""
import json
from collections import Counter
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1] / "data"
SOURCES = {"ipl": "ipl", "t20i": "t20s_male", "odi": "odis_male"}
EXTRA_TYPES = ("wides", "noballs", "byes", "legbyes", "penalty")


def load():
    matches, deliveries = [], []
    inv = {k: Counter() for k in ("info_keys", "innings_keys", "delivery_keys", "extras", "wicket_kinds",
                                  "replacement_roles", "powerplay_types", "match_types", "meta_versions", "errors")}
    for comp, folder in SOURCES.items():
        for path in sorted((ROOT / "ext" / folder).glob("*.json")):
            mid = path.stem
            try:
                d = json.loads(path.read_text(encoding="utf-8"))
            except Exception as e:  # report, do not hide
                inv["errors"][f"{comp}:{mid}:{type(e).__name__}"] += 1
                continue
            info = d["info"]
            reg = info.get("registry", {}).get("people", {})
            inv["info_keys"].update(info.keys())
            inv["match_types"][f"{comp}:{info.get('match_type')}"] += 1
            inv["meta_versions"][d["meta"].get("data_version")] += 1
            out = info.get("outcome", {})
            inns = d.get("innings", [])
            m = dict(
                match_id=mid, comp=comp, date=info["dates"][0], n_dates=len(info["dates"]),
                season=str(info.get("season")), event=info.get("event", {}).get("name"),
                match_number=info.get("event", {}).get("match_number"), stage=info.get("event", {}).get("stage"),
                venue=info.get("venue"), city=info.get("city"), teams=tuple(info.get("teams", [])),
                overs=info.get("overs"), balls_per_over=info.get("balls_per_over"),
                toss_winner=info.get("toss", {}).get("winner"), toss_decision=info.get("toss", {}).get("decision"),
                winner=out.get("winner"), result=out.get("result"), method=out.get("method"),
                eliminator=out.get("eliminator"), by_runs=out.get("by", {}).get("runs"),
                by_wkts=out.get("by", {}).get("wickets"),
                n_innings=len(inns), n_super_innings=sum(1 for i in inns if i.get("super_over")),
                has_supersubs="supersubs" in info, revision=d["meta"].get("revision"),
                created=d["meta"].get("created"), data_version=d["meta"].get("data_version"),
                players=json.dumps({t: [reg.get(p, p) for p in ps] for t, ps in info.get("players", {}).items()}),
                n_players=sum(len(v) for v in info.get("players", {}).values()),
                n_registry=len(reg),
            )
            n_repl = 0
            for ii, inn in enumerate(inns):
                inv["innings_keys"].update(inn.keys())
                for pp in inn.get("powerplays", []):
                    inv["powerplay_types"][f"{comp}:{pp.get('type')}"] += 1
                tgt = inn.get("target", {})
                if tgt:
                    m[f"target_runs_{ii}"] = tgt.get("runs")
                    m[f"target_overs_{ii}"] = tgt.get("overs")
                if inn.get("miscounted_overs"):
                    m["miscounted"] = True
                if inn.get("absent_hurt"):
                    m["absent_hurt"] = True
                if inn.get("penalty_runs"):
                    m["penalty_runs"] = True
                team = inn["team"]
                bowl_team = next((t for t in m["teams"] if t != team), None)
                seq = 0
                for ov in inn.get("overs", []):
                    for bi, dl in enumerate(ov["deliveries"]):
                        inv["delivery_keys"].update(dl.keys())
                        ex = dl.get("extras", {})
                        inv["extras"].update(ex.keys())
                        for r in dl.get("replacements", {}).get("role", []):
                            inv["replacement_roles"][f"{comp}:{r.get('reason')}"] += 1
                        for r in dl.get("replacements", {}).get("match", []):
                            inv["replacement_roles"][f"{comp}:match:{r.get('reason')}"] += 1
                            n_repl += 1
                        wk = dl.get("wickets", [])
                        for w in wk:
                            inv["wicket_kinds"][w["kind"]] += 1
                        seq += 1
                        deliveries.append((
                            mid, comp, ii, bool(inn.get("super_over")), team, bowl_team, ov["over"], bi, seq,
                            reg.get(dl["batter"], dl["batter"]), reg.get(dl["non_striker"], dl["non_striker"]),
                            reg.get(dl["bowler"], dl["bowler"]), dl["batter"], dl["bowler"],
                            dl["runs"]["batter"], dl["runs"]["extras"], dl["runs"]["total"],
                            *(ex.get(t, 0) for t in EXTRA_TYPES),
                            len(wk),
                            ";".join(w["kind"] for w in wk),
                            ";".join(reg.get(w["player_out"], w["player_out"]) for w in wk),
                            ";".join(",".join(f.get("name", "") for f in w.get("fielders", [])) for w in wk),
                            dl.get("actual_delivery"),
                        ))
            m["n_match_replacements"] = n_repl
            matches.append(m)
    cols = ["match_id", "comp", "inn", "super_over", "bat_team", "bowl_team", "over", "ball_in_over", "seq",
            "batter", "non_striker", "bowler", "batter_name", "bowler_name", "r_bat", "r_extras", "r_total",
            *EXTRA_TYPES, "n_wkts", "wkt_kinds", "players_out", "fielders", "actual_delivery"]
    M = pd.DataFrame(matches)
    D = pd.DataFrame(deliveries, columns=cols)
    D["legal"] = (D.wides == 0) & (D.noballs == 0)
    D = D.merge(M[["match_id", "date", "venue", "event"]], on="match_id")
    return M, D, {k: dict(v) for k, v in inv.items()}


if __name__ == "__main__":
    M, D, inv = load()
    M.to_pickle(ROOT / "matches.pkl")
    D.to_pickle(ROOT / "deliveries.pkl")
    (ROOT / "inventory.json").write_text(json.dumps(inv, indent=1, default=str))
    print(len(M), "matches,", len(D), "deliveries")
