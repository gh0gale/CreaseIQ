"""M4 intelligence configuration (I5/I6). Every value is a provisional, uncalibrated engineering default chosen to
describe situations, not a validated statistical threshold. Values are per format: T20 thresholds are never applied
to ODI. INTEL_POLICY_VERSION is part of every candidate id.
"""
from dataclasses import dataclass

INTEL_POLICY_VERSION = "m4.1"


@dataclass(frozen=True)
class FormatPolicy:
    window_overs: int                 # recent window for progression comparisons
    rapid_delta_rpo: float            # window run rate at least this much above the preceding rate = rapid scoring
    restrict_delta_rpo: float         # window run rate at least this much below the preceding rate = restriction
    wicket_cluster: int               # wickets inside the window that make a cluster
    partnership_first: int            # first partnership milestone (runs)
    partnership_step: int             # later partnership milestones
    rrr_delta: float                  # change in required rate across the window reported as material
    entry_window_balls: int           # a batter's entry intelligence stays active until this many balls faced
    current_min_balls: int            # no current-performance comparison before this many balls faced
    current_step_balls: int           # refresh current-performance comparison every this many balls
    first_ball_windows: tuple[int, ...]  # first-N-ball windows (the first is used at entry)
    pressure_balls: int               # chase pressure: balls remaining at or below this
    pressure_rrr: float               # chase pressure: required rate at or above this


FORMAT_POLICY = {
    "t20": FormatPolicy(window_overs=3, rapid_delta_rpo=3.0, restrict_delta_rpo=3.0, wicket_cluster=3,
                        partnership_first=50, partnership_step=25, rrr_delta=1.5, entry_window_balls=6,
                        current_min_balls=10, current_step_balls=10, first_ball_windows=(10, 20),
                        pressure_balls=24, pressure_rrr=10.0),
    "odi": FormatPolicy(window_overs=5, rapid_delta_rpo=2.0, restrict_delta_rpo=2.0, wicket_cluster=3,
                        partnership_first=50, partnership_step=50, rrr_delta=1.0, entry_window_balls=10,
                        current_min_balls=20, current_step_balls=20, first_ball_windows=(20, 40),
                        pressure_balls=60, pressure_rrr=7.5),
}

# ---- chase classification (descriptive, uncalibrated) ----------------------------------------------------------
# Applied to the selected comparable-chase evidence only when it is Standard or Stronger and its Wilson interval is
# no wider than CLASSIFY_MAX_INTERVAL_WIDTH points; otherwise the requirement is described as "uncertain".
# The bands read the historical success share of decisive results; they are not a win probability.
CHASE_CLASSES = ((75.0, "relatively comfortable"), (50.0, "competitive"), (25.0, "demanding"),
                 (0.0, "extremely demanding"))
CLASSIFY_MIN_TIERS = ("standard", "stronger")
CLASSIFY_MAX_INTERVAL_WIDTH = 30.0

# ---- role derivation (descriptive usage rules) -----------------------------------------------------------------
# A role is assigned when the share of eligible innings meets the threshold and the usage evidence is at least
# Limited. Several roles may apply; none is forced.
BATTING_ROLES = (            # (role, usage value, minimum %)
    ("opener", "opened_pct", 50.0),
    ("top order (1-3)", "top3_pct", 50.0),
    ("middle order (4-6)", "middle_order_pct", 50.0),
    ("lower order (7-11)", "lower_order_pct", 50.0),
    ("frequent death-overs entry", "entry_death_pct", 30.0),
)
BOWLING_ROLES = (
    ("new-ball (bowls over 1)", "opened_pct", 30.0),
    ("early-phase bowler", "early_pct", 50.0),
    ("middle-overs bowler", "middle_pct", 50.0),
    ("death-overs bowler", "death_pct", 50.0),
    ("multi-phase bowler", "multi_phase_pct", 50.0),
)

USABLE_TIERS = ("limited", "standard", "stronger")
ORDINARY_TIERS = ("standard", "stronger")

# ---- significance signals -------------------------------------------------------------------------------------
HIGH_SIGNALS = frozenset({"final_over", "wicket_cluster", "chase_pressure", "century", "innings_complete",
                          "match_complete"})

LIFECYCLE_HISTORY_LIMIT = 40   # superseded / historical / completed entries returned with the active set
CACHE_RESPONSES = 256          # (match, position) responses kept in process
