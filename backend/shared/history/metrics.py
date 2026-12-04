"""Historical metric registry (I2 executed over history). Each metric is one observation query over the `hm` CTE plus
summed fields. Rates are computed from summed numerators and denominators, never averaged.

Observation units: delivery (rows = deliveries), over (rows = recorded overs), innings, match. Match-level outcome
metrics keep exactly one observation per match (the earliest matching state, by delivery sequence).
"""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from shared.cricket import conventions as cv
from shared.history import policy

PLAYER_ID = re.compile(r"^[0-9a-f]{8}$")


class InvalidParams(ValueError):
    pass


@dataclass(frozen=True)
class Param:
    kind: str                 # player | phase | int | choice
    required: bool = False
    lo: int = 0
    hi: int = 0
    choices: tuple[str, ...] = ()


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
    ranges: tuple[str, ...] = ()           # observation fields whose matched min/max is disclosed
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
            elif p.kind == "choice":
                if v not in p.choices:
                    raise InvalidParams(f"'{name}' must be one of {list(p.choices)}")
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


def _innings_text(p: dict) -> str:
    return {1: ", first innings", 2: ", second innings (chasing)"}.get(p.get("innings"), "")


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
    pooling="t20_individual", exclude=policy.DELIVERY_EXCLUDE,
    params={"player": PLAYER, "phase": PHASE, "innings": Param("int", lo=1, hi=2)},
    obs_sql=f"""SELECT c.match_id, hm.competition_id, hm.start_date,
                       (c.batter_id = $player AND c.is_ball_faced)::INT AS balls,
                       CASE WHEN c.batter_id = $player THEN c.runs_batter ELSE 0 END AS runs,
                       coalesce(x.outs, 0) AS outs, (c.batter_id = $player AND c.batter_dot)::INT AS dots,
                       (c.batter_id = $player)::INT * {B4} AS fours, (c.batter_id = $player)::INT * {B6} AS sixes
                FROM delivery_context c JOIN hm USING (match_id)
                LEFT JOIN (SELECT match_id, innings_number, delivery_seq, count(*) AS outs FROM dismissals
                           WHERE player_out_id = $player AND is_batter_dismissal GROUP BY ALL) x
                       USING (match_id, innings_number, delivery_seq)
                WHERE (c.batter_id = $player OR c.non_striker_id = $player) AND {PHASE_FILTER}
                  AND ($innings IS NULL OR c.innings_number = $innings)""",
    sums=("balls", "runs", "outs", "dots", "fours", "sixes"), count_field="balls",
    values=_batting_values, subject=lambda p: f"batter {p['player']}{_phase(p)}" + _innings_text(p),
    limitations=("Dismissals include run-outs as non-striker, attributed to the phase of the delivery.",
                 "Distinct matches count only matches in which the batter faced at least one ball in scope.")))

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
            "wickets": t["wickets"], "economy": _r(cv.economy(t["runs"], t["legal"])),
            "dot_pct": _pct(t["dots"], t["legal"]), "boundaries_per_over": _r(cv.rate(t["boundaries"], t["n"]))}


_add(Metric(
    id="bowling.over", version=1, label="Over-level bowling observations (one recorded over, one bowler)",
    family="over", unit="over", pooling="t20_individual", exclude=policy.OVER_EXCLUDE,
    params={"player": OPT_PLAYER, "over": Param("int", lo=1, hi=50), "phase": PHASE, "innings": Param("int", lo=1, hi=2)},
    obs_sql="""SELECT o.match_id, hm.competition_id, hm.start_date, 1 AS n, o.bowler_runs AS runs, o.legal_balls AS legal,
                      o.credited_wickets AS wickets, (o.credited_wickets > 0)::INT AS wicket_overs,
                      o.bowler_dots AS dots, o.boundaries
               FROM over_summaries o JOIN hm USING (match_id)
               WHERE o.bowlers = 1 AND ($player IS NULL OR o.bowler_id = $player)
                 AND ($over IS NULL OR o.over_index = $over - 1) AND ($phase IS NULL OR o.phase = $phase)
                 AND ($innings IS NULL OR o.innings_number = $innings)""",
    sums=("n", "runs", "legal", "wickets", "wicket_overs", "dots", "boundaries"), count_field=None, values=_over_values,
    subject=lambda p: f"{_who(p)}, " + (f"over {p['over']}" if p.get("over") else (p.get("phase") or "all") + " overs")
    + (f", innings {p['innings']}" if p.get("innings") else ""),
    limitations=("Overs shared by two bowlers (mid-over changes) are excluded.",
                 "Overs within one match are not independent observations; no interval is given.")))


def _binary_values(t: dict, _p: dict) -> dict:
    decided = t["success"] + t["fail"]
    return {"matches": t["n"], "successes": t["success"], "ties": t["tie"], "failures": t["fail"],
            "decisive_results": decided,
            "success_pct": _pct(t["success"], decided),          # share of decisive results (Wilson denominator)
            "success_pct_of_all": _pct(t["success"], t["n"])}    # share of all eligible completed observations (ties included)


# State columns shared by outcome metrics: rr / br / wih are disclosed as the matched ranges.
_STATE_COLS = """c.match_id, hm.competition_id, hm.start_date, c.innings_number, c.over_index, c.delivery_seq,
       c.bowler_id, c.runs_required_before AS rr, c.balls_remaining_before AS br, 10 - c.team_wickets_before AS wih,
       i.batting_team_id, i.bowling_team_id
    FROM delivery_context c JOIN hm USING (match_id) JOIN innings i USING (match_id, innings_number)"""
_FIRST_PER_MATCH = "QUALIFY row_number() OVER (PARTITION BY c.match_id ORDER BY c.delivery_seq) = 1"
_OUTCOME = """SELECT s.match_id, s.competition_id, s.start_date, 1 AS n, s.rr, s.br, s.wih,
           (o.winner_team_id = s.{side}_team_id)::INT AS success, (o.result = 'tie')::INT AS tie,
           (o.result IS DISTINCT FROM 'tie' AND o.winner_team_id IS DISTINCT FROM s.{side}_team_id)::INT AS fail
    FROM {src} s JOIN match_outcomes o USING (match_id)"""
_OUTCOME_LIMITS = ("No-result and DLS-decided matches are excluded (see exclusions). success_pct is the share of "
                   "decisive results (wins + losses; ties excluded); success_pct_of_all includes ties in the denominator.",
                   "A historical frequency, not a win probability for the current match.")

_add(Metric(
    id="chase.state", version=2, label="Comparable chase states: how often the chasing side won",
    family="match_outcome", unit="match", pooling="competition", exclude=policy.OUTCOME_EXCLUDE,
    params={"runs_required": Param("int", True, 1, 600), "balls_remaining": Param("int", True, 1, 300),
            "wickets_in_hand": Param("int", True, 1, 10), "runs_band": Param("int", True, 0, 100),
            "balls_band": Param("int", True, 0, 120), "wickets_band": Param("int", True, 0, 9),
            "rate_band_pct": Param("int", lo=1, hi=100), "phase": PHASE},
    obs_sql=f"""WITH s AS (SELECT {_STATE_COLS}
        WHERE c.innings_number = 2
          AND c.runs_required_before BETWEEN $runs_required - $runs_band AND $runs_required + $runs_band
          AND c.balls_remaining_before BETWEEN greatest(1, $balls_remaining - $balls_band)
                                           AND $balls_remaining + $balls_band
          AND 10 - c.team_wickets_before BETWEEN $wickets_in_hand - $wickets_band AND $wickets_in_hand + $wickets_band
          AND ($phase IS NULL OR c.phase = $phase)
          AND ($rate_band_pct IS NULL
               OR abs(c.runs_required_before * $balls_remaining - $runs_required * c.balls_remaining_before)
                  <= $rate_band_pct / 100.0 * $runs_required * c.balls_remaining_before)
        {_FIRST_PER_MATCH})
        """ + _OUTCOME.format(side="batting", src="s"),
    sums=("n", "success", "tie", "fail"), count_field=None, values=_binary_values, ranges=("rr", "br", "wih"),
    binary=("success", "tie", "fail"), binary_label="chasing side won",
    subject=lambda p: (f"chases needing {p['runs_required']}±{p['runs_band']} from "
                       + (f"exactly {p['balls_remaining']}" if not p["balls_band"]
                          else f"{p['balls_remaining']}±{p['balls_band']}")
                       + f" balls with {p['wickets_in_hand']}±{p['wickets_band']} wickets in hand"
                       + (f", required rate within ±{p['rate_band_pct']}%" if p.get("rate_band_pct") else "")
                       + (f", {p['phase']} phase" if p.get("phase") else "")),
    limitations=("One observation per match: the earliest delivery whose state is in the band.", *_OUTCOME_LIMITS)))

FINAL_OVER_ROLES = {
    "first_qualifying": "bowled the first delivery of the final over with this requirement",
    "started": "started the final over",
    "completed": "bowled the last recorded delivery of the final over",
    "entire": "bowled every delivery of the final over",
}

_add(Metric(
    id="final_over.defence", version=2, label="Final over: defending side outcomes from comparable requirements",
    family="match_outcome", unit="match", pooling="competition", exclude=policy.OUTCOME_EXCLUDE,
    params={"runs_required": Param("int", True, 1, 60), "balls_remaining": Param("int", True, 1, 6),
            "runs_band": Param("int", True, 0, 20), "player": OPT_PLAYER, "last_over": Param("int", True, 20, 50),
            "bowler_role": Param("choice", choices=tuple(FINAL_OVER_ROLES))},
    obs_sql=f"""WITH ov AS (SELECT match_id, arg_min(bowler_id, delivery_seq) AS started_by,
                                   arg_max(bowler_id, delivery_seq) AS last_by, count(DISTINCT bowler_id) AS n_bowlers
                            FROM delivery_context WHERE innings_number = 2 AND over_index = $last_over - 1 GROUP BY ALL),
        s AS (SELECT {_STATE_COLS}
              WHERE c.innings_number = 2 AND c.over_index = $last_over - 1 AND c.balls_remaining_before = $balls_remaining
                AND c.runs_required_before BETWEEN $runs_required - $runs_band AND $runs_required + $runs_band
              {_FIRST_PER_MATCH}),
        s2 AS (SELECT s.* FROM s JOIN ov USING (match_id)
               WHERE $player IS NULL
                  OR (coalesce($bowler_role, 'first_qualifying') = 'first_qualifying' AND s.bowler_id = $player)
                  OR ($bowler_role = 'started' AND ov.started_by = $player)
                  OR ($bowler_role = 'completed' AND ov.last_by = $player)
                  OR ($bowler_role = 'entire' AND ov.n_bowlers = 1 AND ov.started_by = $player))
        """ + _OUTCOME.format(side="bowling", src="s2"),
    sums=("n", "success", "tie", "fail"), count_field=None, values=_binary_values, ranges=("rr", "br"),
    binary=("success", "tie", "fail"), binary_label="defending side won",
    subject=lambda p: ((f"matches where player {p['player']} "
                        + FINAL_OVER_ROLES[p.get("bowler_role") or "first_qualifying"] + ", ") if p.get("player") else "")
    + f"defending {p['runs_required']}±{p['runs_band']} with {p['balls_remaining']} balls left in the final over",
    limitations=("One observation per match: the earliest delivery of the final over with exactly this many balls left.",
                 "This is a team outcome (did the defending side win), not a bowler's personal success rate. A bowler "
                 "filter selects matches by the stated bowling role; shared overs and overs ended early by the chase "
                 "are possible.", *_OUTCOME_LIMITS)))


_INNINGS_TOTALS = """tot AS (SELECT match_id, innings_number, arg_max(team_runs_end, over_index) AS total,
                                    arg_max(team_wickets_end, over_index) AS final_wickets
                             FROM over_summaries GROUP BY ALL)"""
_WK = "$wickets - coalesce($wickets_band, 0) AND $wickets + coalesce($wickets_band, 0)"


def _checkpoint_values(t: dict, p: dict) -> dict:
    return {"innings_in_scope": t["n"], "reached_checkpoint": t["reached_any"],
            "ended_before_checkpoint": t["n"] - t["reached_any"], "comparable_innings": t["reached"],
            "current_score": p.get("score"),
            "share_at_or_below_current_pct": _pct(t["at_or_below"], t["reached"]) if p.get("score") is not None else None}


_add(Metric(
    id="team.checkpoint", version=2, label="Team score at the end of a given over (innings that reached it)",
    family="scoring_benchmark", unit="innings", pooling="competition", exclude=policy.SCORING_EXCLUDE,
    params={"innings": Param("int", True, 1, 2), "over": Param("int", True, 1, 50), "score": Param("int", lo=0, hi=600),
            "wickets": Param("int", lo=0, hi=10), "wickets_band": Param("int", lo=0, hi=9)},
    obs_sql=f"""SELECT *, CASE WHEN reached = 1 THEN runs_end END AS value,
                       (reached = 1 AND runs_end <= $score)::INT AS at_or_below
                FROM (SELECT i.match_id, hm.competition_id, hm.start_date, 1 AS n, o.team_runs_end AS runs_end,
                             (o.match_id IS NOT NULL)::INT AS reached_any,
                             (o.match_id IS NOT NULL AND ($wickets IS NULL OR o.team_wickets_end BETWEEN {_WK}))::INT
                                 AS reached
                      FROM innings i JOIN hm USING (match_id)
                      LEFT JOIN over_summaries o ON o.match_id = i.match_id AND o.innings_number = i.innings_number
                           AND o.over_index = $over - 1 AND o.legal_balls_end = $over * 6
                      WHERE i.innings_number = $innings AND NOT i.is_super_over)""",
    sums=("n", "reached_any", "reached", "at_or_below"), count_field="reached", dist_field="value",
    values=_checkpoint_values,
    subject=lambda p: f"team score after over {p['over']} of innings {p['innings']}"
    + (f" with {p['wickets']}±{p['wickets_band'] or 0} wickets down" if p.get("wickets") is not None else "")
    + " (all teams, innings that reached this over)",
    limitations=("Survivorship: the distribution covers only innings that reached this over. Innings that ended "
                 "earlier (all out, or the target reached) are counted in ended_before_checkpoint and excluded from "
                 "the percentiles, so they do not describe every innings.",)))

_add(Metric(
    id="team.remaining_runs", version=2, label="First-innings runs added after a checkpoint", family="scoring_benchmark",
    unit="innings", pooling="competition", exclude=policy.SCORING_EXCLUDE,
    params={"over": Param("int", True, 1, 49), "wickets": Param("int", True, 0, 10), "wickets_band": Param("int", True, 0, 9)},
    obs_sql=f"""WITH {_INNINGS_TOTALS}
                SELECT o.match_id, hm.competition_id, hm.start_date, 1 AS n, tot.total - o.team_runs_end AS value,
                       (tot.final_wickets >= 10)::INT AS all_out
                FROM over_summaries o JOIN hm USING (match_id) JOIN tot USING (match_id, innings_number)
                WHERE o.innings_number = 1 AND o.over_index = $over - 1 AND o.legal_balls_end = $over * 6
                  AND o.team_wickets_end BETWEEN {_WK}""",
    sums=("n", "all_out"), count_field=None, dist_field="value",
    values=lambda t, p: {"innings": t["n"], "all_out": t["all_out"], "all_out_pct": _pct(t["all_out"], t["n"])},
    subject=lambda p: f"first-innings runs added after over {p['over']} at {p['wickets']}±{p['wickets_band']} wickets down",
    limitations=("A distribution of past outcomes from innings that reached this state, not a projection or a "
                 "calibrated prediction interval for the current innings.",
                 "Innings bowled out later are included with their final total (all_out counts them).")))

_add(Metric(
    id="team.innings_total", version=2, label="Completed innings totals", family="scoring_benchmark", unit="innings",
    pooling="competition", exclude=policy.SCORING_EXCLUDE,
    params={"innings": Param("int", True, 1, 2), "score": Param("int", lo=0, hi=600)},
    obs_sql=f"""WITH {_INNINGS_TOTALS}
                SELECT tot.match_id, hm.competition_id, hm.start_date, 1 AS n, tot.total AS value,
                       (tot.total <= $score)::INT AS at_or_below
                FROM tot JOIN hm USING (match_id) WHERE tot.innings_number = $innings""",
    sums=("n", "at_or_below"), count_field=None, dist_field="value",
    values=lambda t, p: {"innings": t["n"], "score": p.get("score"),
                         "share_at_or_below_score_pct": _pct(t["at_or_below"], t["n"]) if p.get("score") is not None
                         else None},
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


# ---- M4 additions: role usage, early-innings windows, population benchmarks ------------------------------------
def _usage_pct(t: dict, fields: tuple[str, ...]) -> dict:
    return {f"{f}_pct": _pct(t[f], t["n"]) for f in fields}


_BAT_USAGE = ("opened", "top3", "middle_order", "lower_order", "entry_early", "entry_middle", "entry_death")
_add(Metric(
    id="player.batting_usage", version=1, label="Batting role evidence: positions and entry phases",
    family="role_usage", unit="innings", pooling="t20_individual", exclude=policy.DELIVERY_EXCLUDE,
    params={"player": PLAYER},
    obs_sql="""SELECT b.match_id, hm.competition_id, hm.start_date, 1 AS n, (b.batting_position <= 2)::INT AS opened,
                      (b.batting_position <= 3)::INT AS top3, (b.batting_position BETWEEN 4 AND 6)::INT AS middle_order,
                      (b.batting_position >= 7)::INT AS lower_order,
                      coalesce(b.entry_phase = 'early', false)::INT AS entry_early,
                      coalesce(b.entry_phase = 'middle', false)::INT AS entry_middle,
                      coalesce(b.entry_phase = 'death', false)::INT AS entry_death
               FROM batting_innings b JOIN hm USING (match_id) WHERE b.player_id = $player""",
    sums=("n", *_BAT_USAGE), count_field=None,
    values=lambda t, p: {"innings": t["n"], **_usage_pct(t, _BAT_USAGE)},
    subject=lambda p: f"batter {p['player']}, batting positions and entry phases",
    limitations=("Positions are the order of arrival at the crease in the ball-by-ball data.",
                 "Usage describes past selection, not current team plans.")))

_BOWL_USAGE = ("opened", "early", "middle", "death", "multi_phase")
_add(Metric(
    id="player.bowling_usage", version=1, label="Bowling role evidence: opening over and phase usage",
    family="role_usage", unit="innings", pooling="t20_individual", exclude=policy.DELIVERY_EXCLUDE,
    params={"player": PLAYER},
    obs_sql="""WITH bi AS (SELECT c.match_id, c.innings_number, hm.competition_id, hm.start_date,
                                  bool_or(c.over_index = 0) AS o, bool_or(c.phase = 'early') AS e,
                                  bool_or(c.phase = 'middle') AS m, bool_or(c.phase = 'death') AS d,
                                  count(DISTINCT c.over_index) AS overs
                           FROM delivery_context c JOIN hm USING (match_id) WHERE c.bowler_id = $player GROUP BY ALL)
               SELECT match_id, competition_id, start_date, 1 AS n, o::INT AS opened, e::INT AS early, m::INT AS middle,
                      d::INT AS death, (e::INT + m::INT + d::INT >= 2)::INT AS multi_phase, overs FROM bi""",
    sums=("n", "overs", *_BOWL_USAGE), count_field=None,
    values=lambda t, p: {"bowling_innings": t["n"], "overs_per_innings": _r(cv.rate(t["overs"], t["n"]), 1),
                         **_usage_pct(t, _BOWL_USAGE)},
    subject=lambda p: f"bowler {p['player']}, opening-over and phase usage per bowling innings",
    limitations=("A phase counts as used when the bowler delivered at least one ball in it in that innings.",
                 "Usage describes past selection, not a captain's current plan.")))

_add(Metric(
    id="batting.first_balls", version=1, label="Batter's first N balls of an innings", family="phase_batting",
    unit="delivery", pooling="t20_individual", exclude=policy.DELIVERY_EXCLUDE,
    params={"player": PLAYER, "balls": Param("int", True, 1, 60)},
    obs_sql=f"""SELECT c.match_id, hm.competition_id, hm.start_date, c.is_ball_faced::INT AS balls,
                       c.runs_batter AS runs, coalesce(x.outs, 0) AS outs, c.batter_dot::INT AS dots,
                       {B4} AS fours, {B6} AS sixes, (c.batter_balls_before = 0 AND c.is_ball_faced)::INT AS innings
                FROM delivery_context c JOIN hm USING (match_id)
                LEFT JOIN (SELECT match_id, innings_number, delivery_seq, count(*) AS outs FROM dismissals
                           WHERE player_out_id = $player AND is_batter_dismissal GROUP BY ALL) x
                       USING (match_id, innings_number, delivery_seq)
                WHERE c.batter_id = $player AND c.batter_balls_before < $balls""",
    sums=("balls", "runs", "outs", "dots", "fours", "sixes", "innings"), count_field="balls",
    values=lambda t, p: {**_batting_values(t, p), "innings": t["innings"],
                         "dismissed_within_window_pct": _pct(t["outs"], t["innings"])},
    subject=lambda p: f"batter {p['player']}, first {p['balls']} balls faced of each innings",
    limitations=("Dismissals are counted only on deliveries the batter faced (a run-out as non-striker inside the "
                 "window is not counted).",)))

_add(Metric(
    id="phase.benchmark", version=1, label="All players in a phase: batting strike rate, economy and team run rate",
    family="phase_bowling", unit="delivery", pooling="competition", exclude=policy.DELIVERY_EXCLUDE,
    params={"phase": PHASE, "innings": Param("int", lo=1, hi=2)},
    obs_sql=f"""SELECT c.match_id, hm.competition_id, hm.start_date, c.is_legal::INT AS legal,
                       c.is_ball_faced::INT AS balls, c.runs_batter AS bat_runs, c.bowler_runs AS bowl_runs,
                       c.runs_total AS team_runs
                FROM delivery_context c JOIN hm USING (match_id)
                WHERE {PHASE_FILTER} AND ($innings IS NULL OR c.innings_number = $innings)""",
    sums=("legal", "balls", "bat_runs", "bowl_runs", "team_runs"), count_field="legal",
    values=lambda t, p: {"legal_balls": t["legal"], "batting_strike_rate": _r(cv.strike_rate(t["bat_runs"], t["balls"])),
                         "economy": _r(cv.economy(t["bowl_runs"], t["legal"])),
                         "team_run_rate": _r(cv.economy(t["team_runs"], t["legal"]))},
    subject=lambda p: "all batters and bowlers" + _phase(p) + _innings_text(p),
    limitations=("A population benchmark for equivalent exposure, not a target or an expected value for any player.",)))
