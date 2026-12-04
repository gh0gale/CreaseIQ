"""Targeted tests for scoring conventions and the state reducer (synthetic match; no build needed)."""
from shared.cricket import conventions as cv
from shared.cricket.config import ODI, T20, overs_to_balls
from shared.cricket.state import MatchData, build_events, replay


def dl(seq, over, bat="A", ns="B", bowler="X", rb=0, wides=0, noballs=0, byes=0, legbyes=0, penalty=0, nb=False):
    extras = wides + noballs + byes + legbyes + penalty
    return dict(delivery_seq=seq, over_index=over, ball_in_over=seq, batter_id=bat, non_striker_id=ns, bowler_id=bowler,
                runs_batter=rb, runs_extras=extras, runs_total=rb + extras, non_boundary=nb, wides=wides,
                noballs=noballs, byes=byes, legbyes=legbyes, penalty=penalty)


def wk(out, kind, credited, batter_dismissal=True):
    return dict(player_out_id=out, kind=kind, bowler_credited=credited, is_batter_dismissal=batter_dismissal,
                fielder_ids=[])


def match(deliveries, dismissals=None, replacements=None, pre=None, post=None, outcome=None):
    inn = lambda n, bat, bowl, **kw: dict(innings_number=n, batting_team_id=bat, bowling_team_id=bowl,  # noqa: E731
                                          target_runs=kw.get("target"), target_overs=kw.get("tovers"),
                                          penalty_runs_pre=kw.get("pre"), penalty_runs_post=kw.get("post"),
                                          absent_hurt_ids=[])
    m = dict(match_id="m", format="t20", competition_id="ipl", scheduled_overs=20, balls_per_over=6,
             team1_id="t1", team2_id="t2", team_names={"t1": "One", "t2": "Two"}, toss_winner_team_id=None,
             toss_decision=None, has_miscounted_overs=False)
    players = [dict(player_id=p, team_id="t1", inferred_starter=p != "S") for p in ("A", "B", "C", "S")]
    players += [dict(player_id=p, team_id="t2", inferred_starter=True) for p in ("X", "Y")]
    data = MatchData(m, [inn(1, "t1", "t2", pre=pre, post=post)], {1: deliveries}, dismissals or {}, replacements or {},
                     players, {p: p for p in "ABCSXY"}, outcome or {"winner_team_id": "t1", "by_runs": 1})
    return data, build_events(data)


def final(data, events):
    return replay(data, events, len(events) - 1)


def test_delivery_conventions():
    wide = dl(1, 0, wides=2)
    noball_byes = dl(2, 0, noballs=1, byes=4)
    noball_hit = dl(3, 0, rb=4, noballs=1)
    leg_bye = dl(4, 0, legbyes=1)
    assert not cv.is_legal(wide) and not cv.is_legal(noball_hit) and cv.is_legal(leg_bye)
    assert not cv.is_ball_faced(wide) and cv.is_ball_faced(noball_byes)
    assert cv.bowler_runs(wide) == 2 and cv.bowler_runs(noball_byes) == 1 and cv.bowler_runs(noball_hit) == 5
    assert cv.bowler_runs(leg_bye) == 0 and cv.is_bowler_dot(leg_bye) and not cv.is_bowler_dot(noball_byes)
    assert cv.boundary_runs(noball_hit) == 4 and cv.boundary_runs(dl(5, 0, rb=4, nb=True)) is None
    assert cv.strike_rate(0, 0) is None and cv.economy(10, 0) is None and cv.bowling_average(30, 0) is None
    assert cv.strike_rate(50, 25) == 200 and cv.economy(30, 24) == 7.5


def test_overs_and_phases_use_integers():
    assert overs_to_balls(35.1) == 211 and overs_to_balls(20.0) == 120
    assert T20.phase_for_over(5).key == "early" and T20.phase_for_over(6).key == "middle"
    assert T20.phase_for_over(15).key == "death" and T20.phase_for_over(20) is None
    assert ODI.phase_for_over(9).key == "early" and ODI.phase_for_over(40).key == "death"
    assert T20.bowler_quota_balls == 24 and ODI.bowler_quota_balls == 60


def test_batting_bowling_and_team_totals():
    data, ev = match([dl(1, 0, wides=1), dl(2, 0, rb=4, noballs=1), dl(3, 0, byes=2), dl(4, 0, rb=6),
                      dl(5, 0, rb=4, nb=True)], pre=5, post=5)
    st = final(data, ev)
    i = st.innings[0]
    assert (i.runs, i.legal_balls) == (1 + 5 + 2 + 6 + 4 + 5 + 5, 3)
    a, x = i.batters["A"], i.bowlers["X"]
    assert (a.runs, a.balls, a.fours, a.sixes) == (14, 4, 1, 1)  # all-run four is not a boundary
    assert (x.legal_balls, x.runs, x.wides, x.noballs) == (3, 16, 1, 1)
    assert i.extras == dict(wides=1, noballs=1, byes=2, legbyes=0, penalty=10)


def test_wickets_run_out_of_non_striker_and_retirement():
    # ball 1: non-striker B run out; ball 3: C retires hurt; ball 4: C resumes, A caught
    dels = [dl(1, 0), dl(2, 0, ns="C"), dl(3, 0, bat="C", ns="A"), dl(4, 0, bat="A", ns="C")]
    dis = {(1, 1): [wk("B", "run out", False)], (1, 3): [wk("C", "retired hurt", False, False)],
           (1, 4): [wk("A", "caught", True)]}
    data, ev = match(dels, dis)
    st = final(data, ev)
    i = st.innings[0]
    assert i.wickets == 2 and i.bowlers["X"].wickets == 1  # run-out not credited, retirement not a wicket
    assert i.batters["B"].status == "out" and i.batters["C"].status == "batting"
    assert [f["player_id"] for f in i.fall_of_wickets] == ["B", "A"]


def test_striker_confirmed_only_by_stage_and_no_future_involvement():
    data, ev = match([dl(1, 0), dl(2, 0, bat="B", ns="A"), dl(3, 1, bat="C", ns="A", bowler="Y")],
                     {(1, 2): [wk("B", "bowled", True)]})
    ids = [e.id for e in ev]
    after_wicket = replay(data, ev, ids.index("i1-b2"))
    assert after_wicket.cur.striker is None and "C" not in after_wicket.cur.batters  # next batter not revealed
    assert "Y" not in after_wicket.cur.bowlers
    staged = replay(data, ev, ids.index("i1-b3-stage"))
    assert staged.cur.striker == "C" and staged.cur.bowler == "Y" and staged.cur.previous_over_bowler == "X"
    assert staged.cur.legal_balls == 2  # stage reveals participants, not the result


def test_substitute_revealed_only_at_recorded_delivery():
    rep = {(1, 2): [dict(replacement_type="match", player_in_id="S", player_out_id="B", team_id="t1",
                         reason="impact_player", role=None)]}
    data, ev = match([dl(1, 0), dl(2, 0, bat="S")], replacements=rep)
    ids = [e.id for e in ev]
    assert "S" not in replay(data, ev, ids.index("i1-b1")).roster
    st = replay(data, ev, ids.index("i1-b2-stage"))
    assert st.roster["S"]["substitute"] and st.roster["B"]["replaced"] and st.substitutions


def test_result_only_at_final_event_and_positions_are_deterministic():
    data, ev = match([dl(1, 0, rb=1), dl(2, 0)])
    assert all(replay(data, ev, p).result is None for p in range(len(ev) - 1))
    assert replay(data, ev, len(ev) - 1).result["winner"] == "One"
    a = replay(data, ev, 3)
    b = replay(data, ev, 3)
    assert (a.cur.runs, a.cur.legal_balls, list(a.cur.batters)) == (b.cur.runs, b.cur.legal_balls, list(b.cur.batters))


def test_dot_definitions_and_dismissal_allowlists():
    import pytest
    leg_bye, wide = dl(1, 0, legbyes=1), dl(2, 0, wides=1)
    assert cv.is_bowler_dot(leg_bye) and not cv.is_team_dot(leg_bye) and cv.is_batter_dot(leg_bye)
    assert not cv.is_batter_dot(wide) and not cv.is_bowler_dot(wide) and not cv.is_team_dot(wide)
    assert cv.classify_dismissal("retired out") == (False, True)
    assert cv.classify_dismissal("retired hurt") == (False, False)
    assert cv.classify_dismissal("stumped") == (True, True) and cv.classify_dismissal("run out") == (False, True)
    with pytest.raises(ValueError):
        cv.classify_dismissal("mystery")
