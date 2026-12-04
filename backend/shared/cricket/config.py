"""Format configurations for standard matches (D-031, metric_catalogue.md).

These are analytical baselines, not universal rules: shortened or non-standard matches carry their own
recorded overs and are flagged as limitations. Analytical phases are not fielding restrictions; recorded
powerplays are kept separately.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Phase:
    key: str            # early | middle | death
    label: str
    first_over: int     # 1-based, inclusive
    last_over: int      # 1-based, inclusive


@dataclass(frozen=True)
class FormatConfig:
    format: str
    overs: int
    balls_per_over: int
    bowler_quota_overs: int   # ICC playing conditions 13.9.1 (T20I: 4 overs; ODI: 10 overs)
    phases: tuple[Phase, ...]

    @property
    def legal_balls(self) -> int:
        return self.overs * self.balls_per_over

    @property
    def bowler_quota_balls(self) -> int:
        return self.bowler_quota_overs * self.balls_per_over

    def phase_for_over(self, over_index: int) -> Phase | None:
        """over_index is 0-based (as recorded). Returns None beyond the configured overs."""
        n = over_index + 1
        return next((p for p in self.phases if p.first_over <= n <= p.last_over), None)


T20 = FormatConfig("t20", 20, 6, 4, (
    Phase("early", "Overs 1-6", 1, 6), Phase("middle", "Overs 7-15", 7, 15), Phase("death", "Overs 16-20", 16, 20)))
ODI = FormatConfig("odi", 50, 6, 10, (
    Phase("early", "Overs 1-10", 1, 10), Phase("middle", "Overs 11-40", 11, 40), Phase("death", "Overs 41-50", 41, 50)))
FORMATS = {"t20": T20, "odi": ODI}


def overs_to_balls(overs: float, balls_per_over: int = 6) -> int:
    """Convert a recorded overs value such as 35.1 (35 overs + 1 ball) to balls without decimal arithmetic."""
    whole, part = f"{overs:.1f}".split(".")
    return int(whole) * balls_per_over + int(part)


def balls_to_overs_display(balls: int, balls_per_over: int = 6) -> str:
    """Display only (never used for arithmetic): 40 legal balls -> '6.4'."""
    return f"{balls // balls_per_over}.{balls % balls_per_over}"
