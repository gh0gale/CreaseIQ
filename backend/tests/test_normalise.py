"""Focused tests for high-risk normalisation rules (legal balls, extras, dismissals, replacements, eligibility)."""
from pipeline.normalise import normalise_match, team_id


def dl(batter="A", bowler="X", bat=0, extras=None, wickets=None, **kw):
    ex = extras or {}
    d = {"batter": batter, "non_striker": "B", "bowler": bowler,
         "runs": {"batter": bat, "extras": sum(ex.values()), "total": bat + sum(ex.values()), **kw}}
    if ex:
        d["extras"] = ex
    if wickets:
        d["wickets"] = wickets
    return d


def match(innings, outcome=None, overs=20, **info):
    people = {n: f"id{n}" for n in ("A", "B", "C", "X", "Y", "Umpire")}
    return {"meta": {"data_version": "1.3.0", "created": "2025-01-02", "revision": 1},
            "info": {"dates": ["2025-01-01"], "teams": ["Kings XI Punjab", "Mumbai Indians"], "overs": overs,
                     "balls_per_over": 6, "venue": "Ground", "team_type": "club", "gender": "male", "season": "2025",
                     "match_type": "T20", "players": {"Kings XI Punjab": ["A", "B", "C"], "Mumbai Indians": ["X", "Y"]},
                     "registry": {"people": people, "venues": {"Ground": "v1"}},
                     "outcome": outcome or {"winner": "Mumbai Indians", "by": {"runs": 5}}, **info},
            "innings": innings}


def test_legal_ball_counter_extras_and_non_boundary():
    inn = [{"team": "Kings XI Punjab", "overs": [{"over": 0, "deliveries": [
        dl(extras={"wides": 1}), dl(bat=4, extras={"noballs": 1}), dl(bat=4, non_boundary=True), dl(extras={"legbyes": 1})]}]}]
    rows = normalise_match("m1", "ipl", match(inn), "f")
    d = rows["deliveries"]
    assert [r["is_legal"] for r in d] == [False, False, True, True]
    assert [r["legal_ball_in_innings"] for r in d] == [0, 0, 1, 2]
    assert [r["delivery_seq"] for r in d] == [1, 2, 3, 4] and [r["ball_in_over"] for r in d] == [1, 2, 3, 4]
    assert d[2]["non_boundary"] and not d[1]["non_boundary"]
    assert d[3]["legbyes"] == 1 and d[3]["runs_batter"] == 0


def test_dismissal_crediting_and_retirements():
    inn = [{"team": "Kings XI Punjab", "overs": [{"over": 0, "deliveries": [
        dl(wickets=[{"player_out": "A", "kind": "run out", "fielders": [{"name": "Y"}]}]),
        dl(batter="C", wickets=[{"player_out": "C", "kind": "caught", "fielders": [{"name": "Y"}]}]),
        dl(batter="B", wickets=[{"player_out": "B", "kind": "retired hurt"}])]}]}]
    rows = normalise_match("m1", "ipl", match(inn), "f")
    k = {r["kind"]: r for r in rows["dismissals"]}
    assert not k["run out"]["bowler_credited"] and k["run out"]["is_batter_dismissal"]
    assert k["caught"]["bowler_credited"] and k["caught"]["fielder_ids"] == ["idY"]
    assert not k["retired hurt"]["is_batter_dismissal"]


def test_team_renames_map_to_one_identity_but_distinct_franchises_do_not():
    assert team_id("Kings XI Punjab") == team_id("Punjab Kings") == "punjab-kings"
    assert team_id("Deccan Chargers") != team_id("Sunrisers Hyderabad")
    assert team_id("Gujarat Lions") != team_id("Gujarat Titans")


def test_officials_are_not_players_and_replacement_recorded_at_its_delivery():
    inn = [{"team": "Kings XI Punjab", "overs": [{"over": 0, "deliveries": [
        dl(), dl(replacements={"match": [{"in": "C", "out": "B", "team": "Kings XI Punjab", "reason": "impact_player"}]})]}]}]
    inn[0]["overs"][0]["deliveries"][1]["replacements"] = inn[0]["overs"][0]["deliveries"][1]["runs"].pop("replacements")
    rows = normalise_match("m1", "ipl", match(inn), "f")
    assert "idUmpire" not in {r["player_id"] for r in rows["player_names"]}
    (r,) = rows["replacements"]
    assert r["delivery_seq"] == 2 and r["player_in_id"] == "idC" and r["team_id"] == "punjab-kings"


def test_replay_eligibility_reasons():
    short = [{"team": "Kings XI Punjab", "overs": [{"over": 0, "deliveries": [dl()]}]},
             {"team": "Mumbai Indians", "overs": [{"over": 0, "deliveries": [dl()]}]}]
    m = normalise_match("m1", "ipl", match(short), "f")["matches"][0]
    assert not m["replay_eligible"] and m["replay_ineligibility_reasons"] == ["first_innings_short"]
    m = normalise_match("m2", "ipl", match(short, outcome={"result": "no result"}), "f")["matches"][0]
    assert {"no_result", "first_innings_short"} <= set(m["replay_ineligibility_reasons"])
    full = [{"team": "Kings XI Punjab", "overs": [{"over": o, "deliveries": [dl()] * 6} for o in range(20)]},
            {"team": "Mumbai Indians", "target": {"runs": 1, "overs": 20}, "overs": [{"over": 0, "deliveries": [dl(bat=1)]}]}]
    m = normalise_match("m3", "ipl", match(full), "f")["matches"][0]
    assert m["replay_eligible"], m["replay_ineligibility_reasons"]


def test_source_inconsistency_flags_target_or_margin_disagreeing_with_deliveries():
    full = [{"team": "Kings XI Punjab", "overs": [{"over": o, "deliveries": [dl()] * 6} for o in range(20)]},
            {"team": "Mumbai Indians", "target": {"runs": 3, "overs": 20}, "overs": [{"over": 0, "deliveries": [dl(bat=1)]}]}]
    m = normalise_match("m4", "ipl", match(full), "f")["matches"][0]
    assert m["replay_ineligibility_reasons"] == ["source_inconsistency"]  # target 3 != 0 + 1
