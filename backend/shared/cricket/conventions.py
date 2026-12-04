"""Verified scoring conventions (metric_catalogue.md, M2.1). One definition per concept; used by the replay engine.

The build's derived SQL (f0_data/derive.sql) implements the same definitions for bulk observations; the batch
consistency check (shared/cricket/consistency.py) verifies that both agree on every replay-eligible match.

Source fields are Cricsheet `runs` and `extras` as normalised in the `deliveries` table.
"""
from collections.abc import Mapping

# Explicit allowlists (M3 follow-up). An unknown kind fails the build rather than being guessed.
# MCC Laws 32-39 and Cricsheet kinds. Laws 34, 37, 38 and 40 state "The bowler does not get credit for the wicket."
BOWLER_CREDITED = frozenset({"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"})
# Batting dismissals not credited to the bowler. "handled the ball" is the pre-2017 kind (now obstructing the field).
# Law 25.4.3: "Retired - out" is a dismissal.
BATTER_DISMISSAL_NOT_CREDITED = frozenset({"run out", "obstructing the field", "handled the ball", "hit the ball twice",
                                           "timed out", "retired out"})
BATTER_DISMISSAL = BOWLER_CREDITED | BATTER_DISMISSAL_NOT_CREDITED
# Law 25.4.2: retired for illness, injury or other unavoidable cause = "Retired - not out" (not a dismissal).
NOT_BATTER_DISMISSAL = frozenset({"retired hurt", "retired not out"})


def classify_dismissal(kind: str) -> tuple[bool, bool]:
    """(bowler_credited, is_batter_dismissal). Raises on a kind not in either allowlist."""
    if kind in BATTER_DISMISSAL:
        return kind in BOWLER_CREDITED, True
    if kind in NOT_BATTER_DISMISSAL:
        return False, False
    raise ValueError(f"unknown dismissal kind {kind!r}: add it to engine/conventions.py explicitly")


def is_legal(d: Mapping) -> bool:
    """Law 17.3, 21.16, 22.8: wides and no-balls do not count as one of the over."""
    return not d["wides"] and not d["noballs"]


def is_ball_faced(d: Mapping) -> bool:
    """Statistical convention: every delivery except a wide is a ball faced (a no-ball is faced)."""
    return not d["wides"]


def bowler_runs(d: Mapping) -> int:
    """Law 18.10.3 / 22.7: bowler debited with runs off the bat, no-ball extras and wides; not byes, leg byes, penalties."""
    return d["runs_batter"] + d["wides"] + d["noballs"]


def boundary_runs(d: Mapping) -> int | None:
    """4 or 6 off the bat reaching the boundary (Law 19.7); excludes all-run / overthrow 4s and 6s (`non_boundary`)."""
    return d["runs_batter"] if d["runs_batter"] in (4, 6) and not d["non_boundary"] else None


def is_batter_dot(d: Mapping) -> bool:
    return is_ball_faced(d) and d["runs_batter"] == 0


def is_bowler_dot(d: Mapping) -> bool:
    """Legal delivery with no runs debited to the bowler (byes and leg byes do not spoil a bowler's dot)."""
    return is_legal(d) and bowler_runs(d) == 0


def is_team_dot(d: Mapping) -> bool:
    """Legal delivery from which the batting side scored nothing (no runs of any kind)."""
    return is_legal(d) and d["runs_total"] == 0


def rate(numerator: float, denominator: float, scale: float = 1.0) -> float | None:
    """Undefined (None) when the denominator is zero; never 0 or infinity."""
    return None if not denominator else scale * numerator / denominator


def strike_rate(runs: int, balls: int) -> float | None:
    return rate(runs, balls, 100)


def economy(runs: int, legal_balls: int, balls_per_over: int = 6) -> float | None:
    return rate(runs, legal_balls, balls_per_over)


def batting_average(runs: int, dismissals: int) -> float | None:
    return rate(runs, dismissals)


def bowling_average(runs: int, wickets: int) -> float | None:
    return rate(runs, wickets)


def bowling_strike_rate(legal_balls: int, wickets: int) -> float | None:
    return rate(legal_balls, wickets)


def run_rate(runs: int, legal_balls: int, balls_per_over: int = 6) -> float | None:
    return rate(runs, legal_balls, balls_per_over)
