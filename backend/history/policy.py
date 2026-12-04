"""Versioned I3/I4 configuration (docs/intelligence_policies.md). Every value is a provisional, configurable engineering
default, not an empirically validated statistical guarantee. POLICY_VERSION is part of every evidence id and cache key.
"""
import datetime as dt
from dataclasses import dataclass

POLICY_VERSION = "m4.1"

# ---- reliability (I4) -------------------------------------------------------------------------------------------
# (limited, standard, stronger) observation thresholds per evidence family, and the unit they count.
THRESHOLDS: dict[str, tuple[tuple[int, int, int], str]] = {
    "matchup": ((12, 48, 120), "balls"),
    "phase_batting": ((30, 120, 300), "balls faced"),
    "phase_bowling": ((36, 120, 300), "legal balls"),
    "over": ((5, 20, 40), "overs"),
    "batting_entry": ((5, 20, 50), "innings"),
    "match_outcome": ((10, 30, 100), "matches"),
    "scoring_benchmark": ((10, 30, 100), "innings"),
    "role_usage": ((5, 20, 50), "innings"),  # M4: role derivation (provisional, same scale as batting entry)
}
# Additional provisional default: minimum distinct matches behind delivery- and over-level samples, per tier.
# A sample concentrated in few matches is downgraded to the highest tier its distinct-match count supports.
MIN_DISTINCT_MATCHES = (2, 5, 10)  # limited, standard, stronger
TIERS = ("insufficient", "limited", "standard", "stronger")  # "invalid" is assigned separately, never by counts
Z95 = 1.959964

# ---- eras and periods -----------------------------------------------------------------------------------------
IPL_ERA_SPLIT = dt.date(2023, 1, 1)  # D-027: IPL pre-2023 and 2023+ (Impact Player era); not solely attributed to it

# ---- T20I opposition strength (I3) ----------------------------------------------------------------------------
# ICC Full Members and the date full membership began. Every date before 2005 predates the T20I archive.
# Source: Wikipedia "List of International Cricket Council members" (secondary; the ICC pages read give no dated list):
# Ireland and Afghanistan 22 June 2017, Bangladesh 26 June 2000, Zimbabwe 1992; the others earlier (sentinel date).
# Suspensions (Zimbabwe Jul-Oct 2019, Sri Lanka Nov 2023-Jan 2024) are not treated as loss of Full Member status.
# Afghanistan has no team of that name in this snapshot's T20I archive; listed for completeness.
_BEFORE_ARCHIVE = dt.date(1990, 1, 1)
FULL_MEMBERS: dict[str, dt.date] = {
    **{t: _BEFORE_ARCHIVE for t in ("australia", "england", "india", "new-zealand", "pakistan", "south-africa",
                                    "sri-lanka", "west-indies")},
    "zimbabwe": dt.date(1992, 7, 6),
    "bangladesh": dt.date(2000, 6, 26),
    "ireland": dt.date(2017, 6, 22),
    "afghanistan": dt.date(2017, 6, 22),
}

# ---- data-quality restrictions per metric family (historical eligibility, separate from replay eligibility) ----
# Matches whose replay_ineligibility_reasons intersect these lists are excluded for that family.
SCORING_EXCLUDE = ("scheduled_overs", "innings_count", "method", "no_result", "multi_day", "revised_target_overs",
                   "first_innings_short", "miscounted_overs")
OUTCOME_EXCLUDE = (*SCORING_EXCLUDE, "source_inconsistency")
OVER_EXCLUDE = ("miscounted_overs",)
DELIVERY_EXCLUDE: tuple[str, ...] = ()  # player delivery observations stay valid in shortened/DLS/no-result matches


# ---- matching bands (I3) --------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Bands:
    final_over_runs: int          # +/- runs required at the start of the final over
    chase_exact_runs: int         # +/- runs required when balls remaining match exactly (first chase candidates)
    chase_runs: int               # +/- runs required for broadened chase states
    chase_balls: int              # +/- balls remaining for broadened chase states
    chase_rate_pct: int           # broadened states must also have a required rate within +/- this % of the current one
    wickets: int                  # +/- wickets in hand
    checkpoint_wickets: int       # +/- wickets at a scoring checkpoint (remaining-run distributions)


BANDS = {
    "t20": Bands(final_over_runs=3, chase_exact_runs=3, chase_runs=5, chase_balls=6, chase_rate_pct=15, wickets=1,
                 checkpoint_wickets=1),
    "odi": Bands(final_over_runs=3, chase_exact_runs=6, chase_runs=10, chase_balls=12, chase_rate_pct=15, wickets=1,
                 checkpoint_wickets=1),
}

MAX_SOURCE_PAGE = 50
