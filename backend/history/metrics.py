"""Historical metric registry (I2 executed over history). Each metric is one observation query over the `hm` CTE plus
summed fields. Rates are computed from summed numerators and denominators, never averaged.

Observation units: delivery (rows = deliveries), over (rows = recorded overs), innings, match. Match-level outcome
metrics keep exactly one observation per match (the earliest matching state, by delivery sequence).
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from engine import conventions as cv
from history import policy

PLAYER_ID = re.compile(r"^[0-9a-f]{8}$")


class InvalidParams(ValueError):
    pass


@dataclass(frozen=True)
class Param:
    kind: str                 # player | phase | int
    required: bool = False
    lo: int = 0
    hi: int = 0


@dataclass(frozen=True)
class Metric:
    id: str
    version: int
    label: str
    family: str                           # policy.THRESHOLDS key
    unit: str                             # delivery | over | innings | match
    pooling: str                          # "t20_individual" (IPL+T20I may pool) | "competition" (never pooled)
    exclude: tuple[str, ...]              # data-quality restriction (policy.*_EXCLUDE)
    params: dict[str, Param]
    obs_sql: str                          # uses hm and $params; yields match_id, competition_id, start_date
    sums: tuple[str, ...]
    count_field: str | None               # summed field compared with thresholds; None = observation rows
    values: Callable[[dict, dict], dict]  # (totals, params) -> derived values
    subject: Callable[[dict], str]
    dist_field: str | None = None         # value for median / percentiles (innings or match level)
    hist_field: str | None = None         # categorical distribution
    binary: tuple[str, str, str] | None = None  # (success, tie, failure) fields for Wilson intervals
    binary_label: str = ""
    limitations: tuple[str, ...] = field(default_factory=tuple)

    def validate(self, raw: dict) -> dict:
        unknown = set(raw) - set(self.params)
        if unknown:
            raise InvalidParams(f"unknown parameters for {self.id}: {sorted(unknown)}")
        out = {}
        for name, p in self.params.items():
            v = raw.get(name)
            if v is None:
                if p.required:
                    raise InvalidParams(f"{self.id} requires '{name}'")
                out[name] = None
                continue
            if p.kind == "player":
                if not isinstance(v, str) or not PLAYER_ID.match(v):
                    raise InvalidParams(f"'{name}' must be a Cricsheet player identifier")
            elif p.kind == "phase":
                if v not in ("early", "middle", "death"):
                    raise InvalidParams(f"'{name}' must be early, middle or death")
            elif p.kind == "int":
                if not isinstance(v, int) or isinstance(v, bool) or not p.lo <= v <= p.hi:
                    raise InvalidParams(f"'{name}' must be an integer in [{p.lo}, {p.hi}]")
            out[name] = v
        return out


def _r(v: float | None, d: int = 2) -> float | None:
    return None if v is None else round(v, d)


def _pct(n: int, d: int) -> float | None:
    return _r(cv.rate(n, d, 100), 1)


PLAYER = Param("player", required=True)
OPT_PLAYER = Param("player")
PHASE = Param("phase")
B4 = "coalesce(c.boundary = 4, false)::INT"
B6 = "coalesce(c.boundary = 6, false)::INT"


def _batting_values(t: dict, _p: dict) -> dict:
    return {"runs": t["runs"], "balls_faced": t["balls"], "dismissals": t["outs"],
            "strike_rate": _r(cv.strike_rate(t["runs"], t["balls"])),
            "average": _r(cv.batting_average(t["runs"], t["outs"])),
            "balls_per_dismissal": _r(cv.rate(t["balls"], t["outs"]), 1),
            "boundary_pct": _pct(t["fours"] + t["sixes"], t["balls"]), "dot_pct": _pct(t["dots"], t["balls"]),
            "fours": t["fours"], "sixes": t["sixes"]}


def _bowling_values(t: dict, _p: dict) -> dict:
    return {"legal_balls": t["legal"], "runs_conceded": t["runs"], "wickets": t["wickets"],
            "economy": _r(cv.economy(t["runs"], t["legal"])), "average": _r(cv.bowling_average(t["runs"], t["wickets"])),
            "strike_rate": _r(cv.bowling_strike_rate(t["legal"], t["wickets"]), 1),
            "dot_pct": _pct(t["dots"], t["legal"]), "boundary_pct": _pct(t["fours"] + t["sixes"], t["legal"])}


def _phase(p: dict) -> str:
    return f", {p['phase']} phase" if p.get("phase") else ", all phases"


def _who(p: dict, key: str = "player") -> str:
    return f"player {p[key]}" if p.get(key) else "all bowlers"


PHASE_FILTER = "($phase IS NULL OR c.phase = $phase)"

METRICS: dict[str, Metric] = {}


def _add(m: Metric) -> None:
    METRICS[m.id] = m


_add(Metric(
    id="matchup", version=1, label="Batter v bowler (direct matchup)", family="matchup", unit="delivery",
    pooling="t20_individual", exclude=policy.DELIVERY_EXCLUDE,
    params={"batter": PLAYER, "bowler": PLAYER, "phase": PHASE},
    obs_sql=f"""SELECT c.match_id, hm.competition_id, hm.start_date, c.is_ball_faced::INT AS balls,
                       c.runs_batter AS runs, c.credited_wickets AS outs, c.batter_dot::INT AS dots,
                       {B4} AS fours, {B6} AS sixes
                FROM delivery_context c JOIN hm USING (match_id)
                WHERE c.batter_id = $batter AND c.bowler_id = $bowler AND {PHASE_FILTER}""",
    sums=("balls", "runs", "outs", "dots", "fours", "sixes"), count_field="balls",
    values=_batting_values, subject=lambda p: f"batter {p['batter']} facing bowler {p['bowler']}{_phase(p)}",
    limitations=("Dismissals are bowler-credited dismissals of this batter by this bowler; run-outs are not matchup "
                 "dismissals.",)))

_add(Metric(
    id="batting.phase", version=1, label="Batter performance by phase", family="phase_batting", unit="delivery",
    pooling="t20_individual", exclude=policy.DELIVERY_EXCLUDE, params={"player": PLAYER, "phase": PHASE},
    obs_sql=f"""SELECT c.match_id, hm.competition_id, hm.start_date,
                       (c.batter_id = $player AND c.is_ball_faced)::INT AS balls,
                       CASE WHEN c.batter_id = $player THEN c.runs_batter ELSE 0 END AS runs,
                       coalesce(x.outs, 0) AS outs, (c.batter_id = $player AND c.batter_dot)::INT AS dots,
                       (c.batter_id = $player)::INT * {B4} AS fours, (c.batter_id = $player)::INT * {B6} AS sixes
                FROM delivery_context c JOIN hm USING (match_id)
                LEFT JOIN (SELECT match_id, innings_number, delivery_seq, count(*) AS outs FROM dismissals
                           WHERE player_out_id = $player AND is_batter_dismissal GROUP BY ALL) x
                       USING (match_id, innings_number, delivery_seq)
                WHERE (c.batter_id = $player OR c.non_striker_id = $player) AND {PHASE_FILTER}""",
    sums=("balls", "runs", "outs", "dots", "fours", "sixes"), count_field="balls",
    values=_batting_values, subject=lambda p: f"batter {p['player']}{_phase(p)}",
    limitations=("Dismissals include run-outs as non-striker, attributed to the phase of the delivery.",)))

_add(Metric(
    id="bowling.phase", version=1, label="Bowler performance by phase", family="phase_bowling", unit="delivery",
    pooling="t20_individual", exclude=policy.DELIVERY_EXCLUDE, params={"player": PLAYER, "phase": PHASE},
    obs_sql=f"""SELECT c.match_id, hm.competition_id, hm.start_date, c.is_legal::INT AS legal, c.bowler_runs AS runs,
                       c.credited_wickets AS wickets, c.bowler_dot::INT AS dots, {B4} AS fours, {B6} AS sixes
                FROM delivery_context c JOIN hm USING (match_id)
                WHERE c.bowler_id = $player AND {PHASE_FILTER}""",
    sums=("legal", "runs", "wickets", "dots", "fours", "sixes"), count_field="legal",
    values=_bowling_values, subject=lambda p: f"bowler {p['player']}{_phase(p)}"))


def _over_values(t: dict, _p: dict) -> dict:
    return {"overs": t["n"], "runs_conceded": t["runs"], "runs_per_over": _r(cv.rate(t["runs"], t["n"])),
            "wicket_overs": t["wicket_overs"], "wicket_over_pct": _pct(t["wicket_overs"], t["n"]),
            "wickets": t["wickets"], "economy": _r(cv.economy(t["runs"], t["legal"]))}


_add(Metric(
    id="bowling.over", version=1, label="Over-level bowling observations (one recorded over, one bowler)",
    family="over", unit="over", pooling="t20_individual", exclude=policy.OVER_EXCLUDE,
    params={"player": OPT_PLAYER, "over": Param("int", lo=1, hi=50), "phase": PHASE, "innings": Param("int", lo=1, hi=2)},
    obs_sql="""SELECT o.match_id, hm.competition_id, hm.start_date, 1 AS n, o.bowler_runs AS runs, o.legal_balls AS legal,
                      o.credited_wickets AS wickets, (o.credited_wickets > 0)::INT AS wicket_overs
               FROM over_summaries o JOIN hm USING (match_id)
               WHERE o.bowlers = 1 AND ($player IS NULL OR o.bowler_id = $player)
                 AND ($over IS NULL OR o.over_index = $over - 1) AND ($phase IS NULL OR o.phase = $phase)
                 AND ($innings IS NULL OR o.innings_number = $innings)""",
    sums=("n", "runs", "legal", "wickets", "wicket_overs"), count_field=None, values=_over_values,
    subject=lambda p: f"{_who(p)}, " + (f"over {p['over']}" if p.get("over") else (p.get("phase") or "all") + " overs")
    + (f", innings {p['innings']}" if p.get("innings") else ""),
    limitations=("Overs shared by two bowlers (mid-over changes) are excluded.",
                 "Overs within one match are not independent observations; no interval is given.")))


def _binary_values(t: dict, _p: dict) -> dict:
    decided = t["success"] + t["fail"]
    return {"matches": t["n"], "successes": t["success"], "ties": t["tie"], "failures": t["fail"],
            "success_pct": _pct(t["success"], decided)}


_CHASE_STATES = """
    WITH s AS (
        SELECT c.match_id, hm.competition_id, hm.start_date, c.delivery_seq, c.bowler_id,
               i.batting_team_id, i.bowling_team_id
        FROM delivery_context c JOIN hm USING (match_id) JOIN innings i USING (match_id, innings_number)
        WHERE c.innings_number = 2 AND {cond}
        QUALIFY row_number() OVER (PARTITION BY c.match_id ORDER BY c.delivery_seq) = 1)
    SELECT s.match_id, s.competition_id, s.start_date, 1 AS n,
           (o.winner_team_id = s.{side}_team_id)::INT AS success, (o.result = 'tie')::INT AS tie,
           (o.result IS DISTINCT FROM 'tie' AND o.winner_team_id IS DISTINCT FROM s.{side}_team_id)::INT AS fail
    FROM s JOIN match_outcomes o USING (match_id)"""

_add(Metric(
    id="chase.state", version=1, label="Comparable chase states: how often the chasing side won",
    family="match_outcome", unit="match", pooling="competition", exclude=policy.OUTCOME_EXCLUDE,
    params={"runs_required": Param("int", True, 1, 600), "balls_remaining": Param("int", True, 1, 300),
            "wickets_in_hand": Param("int", True, 1, 10), "runs_band": Param("int", True, 0, 100),
            "balls_band": Param("int", True, 0, 120), "wickets_band": Param("int", True, 0, 9)},
    obs_sql="SELECT * FROM (" + _CHASE_STATES.format(side="batting", cond="""
            c.runs_required_before BETWEEN $runs_required - $runs_band AND $runs_required + $runs_band
        AND c.balls_remaining_before BETWEEN greatest(1, $balls_remaining - $balls_band) AND $balls_remaining + $balls_band
        AND 10 - c.team_wickets_before BETWEEN $wickets_in_hand - $wickets_band AND $wickets_in_hand + $wickets_band""") + ")",
    sums=("n", "success", "tie", "fail"), count_field=None, values=_binary_values,
    binary=("success", "tie", "fail"), binary_label="chasing side won (ties excluded from the denominator)",
    subject=lambda p: (f"chases needing {p['runs_required']}±{p['runs_band']} from {p['balls_remaining']}±{p['balls_band']} "
                       f"balls with {p['wickets_in_hand']}±{p['wickets_band']} wickets in hand"),
    limitations=("One observation per match: the earliest delivery whose state is in the band.",
                 "A historical frequency, not a win probability for the current match.")))

_add(Metric(
    id="final_over.defence", version=1, label="Final over: defending side outcomes from comparable requirements",
    family="match_outcome", unit="match", pooling="competition", exclude=policy.OUTCOME_EXCLUDE,
    params={"runs_required": Param("int", True, 1, 60), "balls_remaining": Param("int", True, 1, 6),
            "runs_band": Param("int", True, 0, 20), "player": OPT_PLAYER, "last_over": Param("int", True, 20, 50)},
    obs_sql="SELECT * FROM (" + _CHASE_STATES.format(side="bowling", cond="""
            c.over_index = $last_over - 1 AND c.balls_remaining_before = $balls_remaining
        AND c.runs_required_before BETWEEN $runs_required - $runs_band AND $runs_required + $runs_band
        AND ($player IS NULL OR c.bowler_id = $player)""") + ")",
    sums=("n", "success", "tie", "fail"), count_field=None, values=_binary_values,
    binary=("success", "tie", "fail"), binary_label="defending side won (ties excluded from the denominator)",
    subject=lambda p: (f"{_who(p)} in the final over, defending {p['runs_required']}±{p['runs_band']} with "
                       f"{p['balls_remaining']} balls left"),
    limitations=("One observation per match: the earliest delivery of the final over with exactly this many balls left.",
                 "With a player filter, the player bowled that delivery; they may not have bowled the whole over.",
                 "A historical frequency, not a win probability for the current match.")))


def _dist_values(t: dict, _p: dict) -> dict:
    return {"innings": t["n"]}


_INNINGS_TOTALS = """tot AS (SELECT match_id, innings_number, arg_max(team_runs_end, over_index) AS total
                             FROM over_summaries GROUP BY ALL)"""

_add(Metric(
    id="team.checkpoint", version=1, label="Team score at the end of a given over", family="scoring_benchmark",
    unit="innings", pooling="competition", exclude=policy.SCORING_EXCLUDE,
    params={"innings": Param("int", True, 1, 2), "over": Param("int", True, 1, 50), "score": Param("int", lo=0, hi=600)},
    obs_sql="""SELECT o.match_id, hm.competition_id, hm.start_date, 1 AS n, o.team_runs_end AS value,
                      o.team_wickets_end AS wickets, (o.team_runs_end <= $score)::INT AS at_or_below
               FROM over_summaries o JOIN hm USING (match_id)
               WHERE o.innings_number = $innings AND o.over_index = $over - 1 AND o.legal_balls_end = $over * 6""",
    sums=("n", "at_or_below"), count_field=None, dist_field="value",
    values=lambda t, p: {"innings": t["n"], "current_score": p.get("score"),
                         "share_at_or_below_current_pct": _pct(t["at_or_below"], t["n"]) if p.get("score") is not None else None},
    subject=lambda p: f"team score after over {p['over']} of innings {p['innings']} (all teams)",
    limitations=("Only innings that completed this over are included (innings that ended earlier are not).",)))

_add(Metric(
    id="team.remaining_runs", version=1, label="First-innings runs added after a checkpoint", family="scoring_benchmark",
    unit="innings", pooling="competition", exclude=policy.SCORING_EXCLUDE,
    params={"over": Param("int", True, 1, 49), "wickets": Param("int", True, 0, 10), "wickets_band": Param("int", True, 0, 9)},
    obs_sql=f"""WITH {_INNINGS_TOTALS}
                SELECT o.match_id, hm.competition_id, hm.start_date, 1 AS n, tot.total - o.team_runs_end AS value
                FROM over_summaries o JOIN hm USING (match_id) JOIN tot USING (match_id, innings_number)
                WHERE o.innings_number = 1 AND o.over_index = $over - 1 AND o.legal_balls_end = $over * 6
                  AND o.team_wickets_end BETWEEN $wickets - $wickets_band AND $wickets + $wickets_band""",
    sums=("n",), count_field=None, dist_field="value", values=_dist_values,
    subject=lambda p: f"first-innings runs added after over {p['over']} at {p['wickets']}±{p['wickets_band']} wickets down",
    limitations=("A distribution of past outcomes, not a projection of the current innings.",)))

_add(Metric(
    id="team.innings_total", version=1, label="Completed innings totals", family="scoring_benchmark", unit="innings",
    pooling="competition", exclude=policy.SCORING_EXCLUDE, params={"innings": Param("int", True, 1, 2)},
    obs_sql=f"""WITH {_INNINGS_TOTALS}
                SELECT tot.match_id, hm.competition_id, hm.start_date, 1 AS n, tot.total AS value
                FROM tot JOIN hm USING (match_id) WHERE tot.innings_number = $innings""",
    sums=("n",), count_field=None, dist_field="value", values=_dist_values,
    subject=lambda p: f"innings {p['innings']} totals (all teams)",
    limitations=("Second-innings totals stop when the target is reached, so they are not comparable with "
                 "first-innings totals.",)))


def _entry_values(t: dict, _p: dict) -> dict:
    return {"innings": t["n"], "runs": t["runs"], "balls_faced": t["balls"], "dismissals": t["outs"],
            "average": _r(cv.batting_average(t["runs"], t["outs"])), "strike_rate": _r(cv.strike_rate(t["runs"], t["balls"]))}


def _entry_subject(p: dict) -> str:
    out = f"batter {p['player']}"
    if p.get("position"):
        out += f", batting position {p['position']}" + (f"±{p['position_band']}" if p.get("position_band") else "")
    if p.get("entry_phase"):
        out += f", entering in the {p['entry_phase']} phase"
    return out


_add(Metric(
    id="batting.entry", version=1, label="Batter innings by batting position", family="batting_entry", unit="innings",
    pooling="t20_individual", exclude=policy.DELIVERY_EXCLUDE,
    params={"player": PLAYER, "position": Param("int", lo=1, hi=11), "position_band": Param("int", lo=0, hi=5),
            "entry_phase": PHASE},
    obs_sql="""SELECT b.match_id, hm.competition_id, hm.start_date, 1 AS n, b.runs, b.balls_faced AS balls,
                      b.is_out::INT AS outs, b.runs AS value
               FROM batting_innings b JOIN hm USING (match_id)
               WHERE b.player_id = $player
                 AND ($position IS NULL OR b.batting_position BETWEEN $position - coalesce($position_band, 0)
                                                                  AND $position + coalesce($position_band, 0))
                 AND ($entry_phase IS NULL OR b.entry_phase = $entry_phase)""",
    sums=("n", "runs", "balls", "outs"), count_field=None, dist_field="value", values=_entry_values,
    subject=_entry_subject))

_add(Metric(
    id="player.batting_positions", version=1, label="Batting position distribution", family="batting_entry",
    unit="innings", pooling="t20_individual", exclude=policy.DELIVERY_EXCLUDE, params={"player": PLAYER},
    obs_sql="""SELECT b.match_id, hm.competition_id, hm.start_date, 1 AS n, b.batting_position AS category
               FROM batting_innings b JOIN hm USING (match_id) WHERE b.player_id = $player""",
    sums=("n",), count_field=None, hist_field="category", values=lambda t, p: {"innings": t["n"]},
    subject=lambda p: f"batter {p['player']}, batting positions"))

_add(Metric(
    id="player.bowling_phases", version=1, label="Bowling phase distribution (legal balls)", family="phase_bowling",
    unit="delivery", pooling="t20_individual", exclude=policy.DELIVERY_EXCLUDE, params={"player": PLAYER},
    obs_sql="""SELECT c.match_id, hm.competition_id, hm.start_date, c.is_legal::INT AS legal, c.phase AS category
               FROM delivery_context c JOIN hm USING (match_id) WHERE c.bowler_id = $player AND c.phase IS NOT NULL""",
    sums=("legal",), count_field="legal", hist_field="category", values=lambda t, p: {"legal_balls": t["legal"]},
    subject=lambda p: f"bowler {p['player']}, share of legal balls by phase"))
