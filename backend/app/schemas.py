"""Typed API contracts. Public match models deliberately carry no outcome fields (leakage protection)."""
import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from features.f1_tracking.tracking import Preferences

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


# ---- M5: preferences, events, personalised feed --------------------------------------------------------------------
class FeedRequest(BaseModel):
    """`since`: last position this persona was notified for (None: start notifying from now). `last_seen`: last
    position this persona viewed (None: no catch-up and no novelty history)."""
    model_config = ConfigDict(extra="forbid")
    preferences: Preferences
    position: int = Field(ge=0, le=5_000)
    since: int | None = Field(None, ge=-1, le=5_000)
    last_seen: int | None = Field(None, ge=0, le=5_000)


class EventsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preferences: Preferences
    position: int = Field(ge=0, le=5_000)
    since: int | None = Field(None, ge=-1, le=5_000)


Significance = Literal["routine", "notable", "important", "critical"]
UserRelevance = Literal["low", "general", "indirect", "direct"]


class MatchEvent(BaseModel):
    id: str
    position: int
    event_id: str
    innings: int | None
    type: str
    significance: Significance
    relevance: UserRelevance | None = None
    title: str
    text: str
    score: str | None
    reasons: list[str] | None = None
    notify: bool | None = None
    notify_reason: str | None = None
    situation_id: str | None = None
    lifecycle: Literal["new", "changed", "ended"] | None = None


class DecidedEvent(MatchEvent):
    player_ids: list[str]
    team_ids: list[str]
    tracked: bool
    feed: bool
    record: bool


class NotificationItem(BaseModel):
    id: str
    position: int
    event_id: str
    type: str
    significance: Significance
    relevance: UserRelevance
    title: str
    text: str
    score: str | None


class Notification(BaseModel):
    id: str
    consolidated: bool
    position: int
    significance: Significance
    title: str
    why: str
    items: list[NotificationItem]
    more: int


class FeedEvidenceRef(BaseModel):
    evidence_id: str
    metric_id: str
    analysis: str
    role: str
    status: Literal["selected", "insufficient"]
    tier: Tier
    selected_label: str | None
    scope: str
    observations: int
    observation_unit: str | None
    distinct_matches: int
    recovery: dict | None
    values: dict[str, float | int | None] | None = None
    uncertainty: Uncertainty | None = None


class FeedCard(BaseModel):
    id: str
    category: str
    level: Literal["critical", "highly_relevant", "supporting", "background"]
    depth: Literal["simple", "balanced", "advanced"]
    headline: str
    takeaway: str | None
    explanation: str | None
    facts: list[IntelFact]
    quality: Literal["factual", "insufficient", "limited", "standard", "stronger"]
    scope: str | None
    limitations: list[str]
    evidence: list[FeedEvidenceRef]
    subject: str
    trigger: dict
    lifecycle: dict
    dedupe_key: str
    score: dict[str, float]
    reasons: list[str]
    deterministic_text: bool
    related: list[dict[str, str]]


class BackgroundItem(BaseModel):
    id: str
    category: str
    headline: str
    level: str
    score: float
    related: int


class TrackedPlayer(BaseModel):
    player_id: str
    name: str
    source: Literal["follow", "watchlist"]
    team_id: str
    status: str
    figures: list[dict]


class CatchUp(BaseModel):
    """F6 deterministic summary. kind: catch_up (an absence), match_so_far (first visit), post_match (after the result).
    size: short | contextual | expanded | result | overview | post_match."""
    kind: Literal["catch_up", "match_so_far", "post_match"]
    size: str
    from_position: int
    to_position: int
    missed_events: int
    legal_balls: int
    events_by_innings: dict[str, list[MatchEvent]]
    score_changes: list[dict]
    players: list[dict]
    required_then: int | None
    required_now: int | None
    required_rate_then: float | None
    required_rate_now: float | None
    situation_now: dict | None
    result: str | None
    note: str


class FeedResponse(BaseModel):
    match_id: str
    position: int
    event_id: str
    cutoff: dt.date
    persona_id: str
    feed_policy_version: str
    intel_policy_version: str
    depth: str
    alerts: str
    overview: dict
    tracked: list[TrackedPlayer]
    teams: list[str]
    team_labels: dict[str, str]
    unmatched: dict[str, list[str]]
    participation: dict[str, Literal["awaiting_xi", "unconfirmed", "did_not_play", "not_in_match"]]
    watchlist_expired: bool
    primary: FeedCard | None
    supporting: list[FeedCard]
    background: list[BackgroundItem]
    hidden: int
    events: list[MatchEvent]
    notifications: list[Notification] | None
    catch_up: CatchUp | None
    weights: dict[str, float]
    stats: dict


class PersonaEventsResponse(BaseModel):
    match_id: str
    position: int
    persona_id: str
    since: int
    events: list[DecidedEvent]
    notifications: list[Notification]


class PresetPersona(BaseModel):
    preferences: Preferences
    names: dict[str, str]


class Recommendation(MatchSummary):
    reason: str


class Recommendations(BaseModel):
    items: list[Recommendation]
    unmatched: dict[str, list[str]]
    note: str


# ---- M6: AI explanations, summaries, natural-language preferences ---------------------------------------------------
GenerationSource = Literal["ai", "ai_cached", "mock", "mock_cached", "fallback", "none"]


class ExplainRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preferences: Preferences
    position: int = Field(ge=0, le=5_000)
    card_ids: list[Annotated[str, Field(pattern=r"^ic_[0-9a-f]{20}$")]] = Field(min_length=1, max_length=4)


class Explanation(BaseModel):
    id: str
    dedupe_key: str | None
    source: GenerationSource
    status: str
    headline: str | None
    explanation: str | None
    observations: list[dict]
    evidence_ids: list[str]
    focus: str | None
    limitations: list[str]
    as_of: dict | None
    reason: str | None
    meta: dict
    errors: list[str]


class ExplanationsResponse(BaseModel):
    match_id: str
    position: int
    persona_id: str
    depth: str
    prompt_version: str
    items: list[Explanation]


class SummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preferences: Preferences
    position: int = Field(ge=0, le=5_000)
    kind: Literal["catch_up", "match_so_far", "post_match"]
    last_seen: int | None = Field(None, ge=0, le=5_000)
    narrate: bool = True


class Narration(BaseModel):
    kind: str
    from_position: int
    to_position: int
    source: GenerationSource
    status: str
    narrative: dict[str, str] | None
    evidence_ids: list[str]
    reason: str | None
    errors: list[str]
    meta: dict


class SummaryResponse(BaseModel):
    match_id: str
    position: int
    persona_id: str
    kind: str
    depth: str
    summary: CatchUp | None
    narration: Narration | None
    reason: str | None


class InterpretRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=3, max_length=500)
    current: Preferences


class InterpretResponse(BaseModel):
    status: str
    source: GenerationSource
    proposal: Preferences | None
    changes: list[str]
    ambiguous: list[dict]
    unresolved: list[str]
    notes: list[str]
    names: dict[str, str] = Field(default_factory=dict)
    reason: str | None
    meta: dict


class Participant(BaseModel):
    player_id: str
    name: str | None
    team_id: str
    team: str | None
    status: str


class AIStatus(BaseModel):
    enabled: bool
    provider: str
    model: str
    configured: bool
    mock: bool
    timeout_seconds: float
    max_concurrency: int
    cache_size: int
    cached: int
    calls: int
    cache_hits: int
    failures: int
    input_tokens: int
    output_tokens: int
    regenerations: int = 0
    failure_kinds: dict[str, int] = {}
    max_output_tokens: int | None = None
    max_input_chars: int | None = None
    # enabled | disabled | unconfigured | ephemeral_storage | budget_exhausted | budget_unavailable
    generation: str = "enabled"
    budget: dict = {}                # today's attempts and tokens (measured and estimated) against the limits; no secrets
    store: dict = {}                 # runtime and prepared cache record counts
