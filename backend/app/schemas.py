"""Typed API contracts. Public match models deliberately carry no outcome fields (leakage protection)."""
import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field

CompetitionId = Literal["ipl", "t20i", "odi"]
Format = Literal["t20", "odi"]


class Health(BaseModel):
    status: Literal["ok"]


class Readiness(BaseModel):
    ready: bool
    build_version: str | None
    detail: str | None


class TeamRef(BaseModel):
    team_id: str
    name: str


class MatchSummary(BaseModel):
    match_id: str
    competition_id: CompetitionId
    format: Format
    season: str
    start_date: dt.date
    event_name: str | None
    event_stage: str | None
    event_match_number: int | None
    team1: TeamRef
    team2: TeamRef
    venue_id: str | None
    venue_name: str | None
    city: str | None
    replay_available: bool


class Toss(BaseModel):
    team: TeamRef | None  # toss winner (pre-match fact)
    decision: str | None


class Provenance(BaseModel):
    source: str
    source_file: str
    data_version: str
    source_created: dt.date | None
    source_revision: int | None


class MatchDetail(MatchSummary):
    match_type: str
    match_type_number: int | None
    gender: str
    team_type: str
    end_date: dt.date
    scheduled_overs: int | None
    balls_per_over: int
    toss: Toss
    outcome_hidden: Literal[True] = True
    provenance: Provenance


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class CompetitionCount(BaseModel):
    competition_id: CompetitionId
    matches: int


class PlayerResult(BaseModel):
    player_id: str
    name: str
    unique_name: str | None
    matches: list[CompetitionCount]
    first_match: dt.date | None
    last_match: dt.date | None


class TeamResult(BaseModel):
    team_id: str
    name: str
    team_type: str
    former_names: list[str]
    matches: list[CompetitionCount]
    first_match: dt.date | None
    last_match: dt.date | None


class CompetitionInfo(BaseModel):
    competition_id: CompetitionId
    name: str
    format: Format
    team_type: str
    scheduled_overs: int
    matches: int
    replay_available: int
    first_match: dt.date
    last_match: dt.date


class SourceFile(BaseModel):
    name: str
    url: str
    sha256: str
    bytes: int
    retrieved_at: str


class DatasetInfo(BaseModel):
    build_version: str
    schema_version: int
    snapshot_id: str
    built_at: str
    sources: list[SourceFile]
    licence: dict[str, str]
    attribution: str
    scope_note: str
    competitions: list[CompetitionInfo]
    counts: dict[str, int]


# ---- Replay (M2) -----------------------------------------------------------------------------------------------
# A replay is a (match_id, position) pair held by the browser; the server keeps no session.

ReplayUnit = Literal["event", "delivery", "over", "innings"]


class PlayerRef(BaseModel):
    player_id: str
    name: str


class PhaseRef(BaseModel):
    key: Literal["early", "middle", "death"]
    label: str


class PhaseDef(PhaseRef):
    first_over: int
    last_over: int


class FormatInfo(BaseModel):
    format: Format
    overs: int
    balls_per_over: int
    legal_balls: int
    bowler_quota_overs: int
    bowler_quota_legal_balls: int
    phases: list[PhaseDef]


class ReplayMeta(BaseModel):
    match: MatchDetail
    format_config: FormatInfo
    regulation_innings: int
    first_position: int
    units: list[ReplayUnit]
    limitations: list[str]


class EventRef(BaseModel):
    id: str
    kind: Literal["start", "innings_start", "stage", "delivery", "innings_end", "end"]
    innings: int | None
    over: int | None


class Note(BaseModel):
    type: str
    text: str
    player_id: str | None = None


class Score(BaseModel):
    runs: int
    wickets: int
    legal_balls: int


class WicketInfo(BaseModel):
    player_id: str
    kind: str
    bowler_id: str | None
    fielder_ids: list[str]
    bowler_credited: bool
    is_batter_dismissal: bool


class DeliveryView(BaseModel):
    over: int
    ball_in_over: int
    legal: bool
    runs_batter: int
    runs_extras: int
    runs_total: int
    extras: dict[str, int]
    boundary: int | None
    non_boundary: bool
    batter_id: str
    non_striker_id: str
    bowler_id: str
    wickets: list[WicketInfo]
    label: str
    before: Score
    after: Score


class LastDelivery(DeliveryView):
    batter: PlayerRef
    bowler: PlayerRef


class Dismissal(BaseModel):
    kind: str
    text: str
    bowler: PlayerRef | None


class Entry(BaseModel):
    team_runs: int
    team_wickets: int
    legal_balls: int
    over_index: int | None
    overs: str


class BattingLine(BaseModel):
    player: PlayerRef
    position: int
    status: Literal["batting", "out", "retired_not_out"]
    runs: int
    balls: int
    fours: int
    sixes: int
    dots: int
    strike_rate: float | None
    dismissal: Dismissal | None
    entry: Entry


class BowlingLine(BaseModel):
    player: PlayerRef
    legal_balls: int
    overs: str
    overs_involved: int
    runs: int
    wickets: int
    dots: int
    fours: int
    sixes: int
    wides: int
    noballs: int
    economy: float | None
    average: float | None
    strike_rate: float | None
    quota_legal_balls: int
    quota_remaining_legal_balls: int


class Contribution(BaseModel):
    player: PlayerRef
    runs: int


class Partnership(BaseModel):
    batters: list[PlayerRef]
    runs: int
    legal_balls: int
    for_wicket: int
    contributions: list[Contribution]


class FallOfWicket(BaseModel):
    wicket: int
    player: PlayerRef
    runs: int
    legal_balls: int
    overs: str


class OverSummary(BaseModel):
    over: int
    bowler: PlayerRef
    runs: int
    legal_balls: int
    deliveries: int
    wickets: int


class PhaseTotal(BaseModel):
    phase: Literal["early", "middle", "death"]
    label: str
    runs: int
    legal_balls: int
    wickets: int
    run_rate: float | None


class Extras(BaseModel):
    wides: int
    noballs: int
    byes: int
    legbyes: int
    penalty: int
    total: int


class InningsView(BaseModel):
    number: int
    batting_team: TeamRef
    bowling_team: TeamRef
    runs: int
    wickets: int
    legal_balls: int
    overs: str
    extras: Extras
    max_legal_balls: int
    balls_remaining: int
    wickets_remaining: int
    target_runs: int | None
    runs_required: int | None
    current_run_rate: float | None
    required_run_rate: float | None
    phase: PhaseRef | None
    closed: bool
    end_reason: str | None
    striker: PlayerRef | None
    non_striker: PlayerRef | None
    crease: list[PlayerRef]
    bowler: PlayerRef | None
    previous_over_bowler: PlayerRef | None
    partnership: Partnership | None
    batting: list[BattingLine]
    bowling: list[BowlingLine]
    fall_of_wickets: list[FallOfWicket]
    overs_summary: list[OverSummary]
    phases: list[PhaseTotal]
    recent: list[DeliveryView]


class SquadPlayer(BaseModel):
    player: PlayerRef
    inferred_starter: bool
    substitute: bool
    replaced: bool


class Squad(BaseModel):
    team: TeamRef
    players: list[SquadPlayer]


class Substitution(BaseModel):
    reason: str | None
    team: TeamRef | None
    player_in: PlayerRef | None
    player_out: PlayerRef | None
    text: str


class Result(BaseModel):
    winner_team_id: str | None
    winner: str | None
    result: str | None
    method: str | None
    by_runs: int | None
    by_wickets: int | None
    player_of_match: list[PlayerRef]
    text: str


class ReplayState(BaseModel):
    match_id: str
    position: int
    first_position: int
    event: EventRef
    status: Literal["pre_match", "in_progress", "innings_break", "awaiting_result", "complete"]
    is_final: bool
    format: Format
    competition_id: CompetitionId
    teams: list[TeamRef]
    toss: Toss
    notes: list[Note]
    last_delivery: LastDelivery | None
    innings: list[InningsView]
    squads: list[Squad]
    substitutions: list[Substitution]
    result: Result | None  # only at the final event
    limitations: list[str]


# ---- M3: historical evidence ---------------------------------------------------------------------------------------
Tier = Literal["invalid", "insufficient", "limited", "standard", "stronger"]


class HistoryQuery(BaseModel):
    """A historical query anchored to a replay match: the cutoff and exclusion come from the anchor, never the client."""
    model_config = {"extra": "forbid"}
    metric_id: str = Field(max_length=40)
    params: dict[str, str | int | None] = Field(default_factory=dict, max_length=10)
    anchor_match_id: str = Field(pattern=r"^[0-9A-Za-z_-]{1,32}$")
    competitions: list[CompetitionId] | None = Field(default=None, max_length=2)  # default: the anchor's competition
    era: Literal["pre2023", "2023+"] | None = None
    opposition_class: Literal["fm_v_fm", "other"] | None = None
    at_anchor_venue: bool = False


class MetricParam(BaseModel):
    name: str
    kind: str
    required: bool
    min: int | None
    max: int | None


class MetricInfo(BaseModel):
    metric_id: str
    version: int
    label: str
    family: str
    unit: str
    pooling: str
    thresholds: list[int]
    threshold_unit: str
    data_quality_exclusions: list[str]
    params: list[MetricParam]


class Uncertainty(BaseModel):
    method: str
    note: str
    lower_pct: float | None = None
    upper_pct: float | None = None
    excluded_ties: int | None = None
    outcome: str | None = None          # the exact binary outcome counted (Wilson)
    denominator: str | None = None      # the exact denominator definition and counts


class EvidenceBlock(BaseModel):
    observations: int
    observation_unit: str
    rows: int
    distinct_matches: int
    date_range: list[dt.date] | None
    totals: dict[str, int]
    tier: Tier
    values: dict[str, float | int | None] | None
    distribution: dict | None
    uncertainty: Uncertainty | None
    numerator: int | None = None
    denominator: int | None = None
    matched_ranges: dict[str, list[int | None]] | None = None


class Evidence(BaseModel):
    id: str
    metric_id: str
    metric_version: int
    metric_label: str
    policy_version: str
    dataset_version: str
    subject: str
    players: dict[str, str]
    params: dict
    unit: str
    cutoff: dt.date | None
    competitions: list[CompetitionId]
    filters: dict
    scope_text: str
    relaxed: list[str]
    tier: Tier
    combined: EvidenceBlock | None
    by_competition: dict[str, EvidenceBlock]
    histogram: list[dict] | None
    binary_label: str | None
    exclusions: dict
    limitations: list[str]
    invalid_reason: str | None = None
    recovery: dict | None = None        # typed POST /api/history/query body that recomputes this evidence (same id)


class Candidate(BaseModel):
    label: str
    relaxed: list[str]
    evidence: Evidence


class Analysis(BaseModel):
    key: str
    title: str
    metric_id: str
    status: Literal["selected", "insufficient"]
    selected: int | None
    candidates: list[Candidate]


class HistoricalContext(BaseModel):
    match_id: str
    format: Format
    competition: CompetitionId
    cutoff: dt.date
    venue_id: str | None
    era: str | None
    opposition_class: str | None
    last_over: int
    innings: int | None
    batting_team_id: str | None
    runs: int | None
    wickets: int | None
    legal_balls: int | None
    balls_remaining: int | None
    runs_required: int | None
    over: int | None
    checkpoint_over: int | None
    checkpoint_runs: int | None
    checkpoint_wickets: int | None
    phase: str | None
    striker_id: str | None
    striker_position: int | None
    bowler_id: str | None
    closed: bool


class AnalysisResponse(BaseModel):
    position: int
    context: HistoricalContext
    selection_rule: str
    analyses: list[Analysis]


class SourceMatch(BaseModel):
    match_id: str
    competition_id: CompetitionId
    start_date: dt.date
    venue: str | None
    team1: str
    team2: str
    observations: int


class SourcesPage(BaseModel):
    evidence_id: str
    page: int
    page_size: int
    total: int
    items: list[SourceMatch]


# ---- M4: contextual match and player intelligence ------------------------------------------------------------------
class IntelEvidenceRef(BaseModel):
    evidence_id: str
    metric_id: str
    analysis: str
    role: str                            # primary | supporting | benchmark | broader | context
    status: Literal["selected", "insufficient"]
    selected_label: str | None
    candidates_considered: int
    tier: Tier
    subject: str
    scope: str
    competitions: list[CompetitionId]
    relaxed: list[str]
    observations: int
    observation_unit: str | None
    distinct_matches: int
    date_range: list[dt.date] | None
    by_competition: dict[str, dict]
    values: dict[str, float | int | None] | None
    distribution: dict[str, float | int | None] | None
    uncertainty: Uncertainty | None
    matched_ranges: dict[str, list[int | None]] | None
    binary_label: str | None
    limitations: list[str]
    recovery: dict | None


class IntelFact(BaseModel):
    label: str
    value: str | int | float | None
    kind: Literal["live", "historical", "derived"]


class IntelCandidate(BaseModel):
    id: str
    match_id: str
    position: int
    cutoff: dt.date
    category: str
    subject: dict
    trigger: dict
    facts: list[IntelFact]
    headline: str
    explanation: str
    evidence: list[IntelEvidenceRef]
    quality: Literal["factual", "insufficient", "limited", "standard", "stronger"]
    scope: str | None
    limitations: list[str]
    related: dict[str, list[str]]
    relevance: dict
    significance: dict
    lifecycle: dict
    dedupe_key: str
    validity: dict
    deterministic_text: bool


class LifecycleEntry(BaseModel):
    group_key: str
    category: str
    status: Literal["superseded", "historical", "completed"]
    revision: int
    from_position: int
    to_position: int


class IntelligenceResponse(BaseModel):
    match_id: str
    position: int
    event_id: str
    cutoff: dt.date
    intel_policy_version: str
    dataset_version: str
    context: HistoricalContext
    candidates: list[IntelCandidate]
    lifecycle: list[LifecycleEntry]
    stats: dict
    cached: bool
