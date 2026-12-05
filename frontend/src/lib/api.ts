// Typed client for the backend API. Types mirror backend/app/schemas.py (generate from OpenAPI later if they grow).

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type CompetitionId = "ipl" | "t20i" | "odi";
export type TeamRef = { team_id: string; name: string };
export type Page<T> = { items: T[]; total: number; page: number; page_size: number };
export type CompetitionCount = { competition_id: CompetitionId; matches: number };

export type MatchSummary = {
  match_id: string;
  competition_id: CompetitionId;
  format: "t20" | "odi";
  season: string;
  start_date: string;
  event_name: string | null;
  event_stage: string | null;
  event_match_number: number | null;
  team1: TeamRef;
  team2: TeamRef;
  venue_id: string | null;
  venue_name: string | null;
  city: string | null;
  replay_available: boolean;
};

export type MatchDetail = MatchSummary & {
  match_type: string;
  match_type_number: number | null;
  gender: string;
  team_type: string;
  end_date: string;
  scheduled_overs: number | null;
  balls_per_over: number;
  toss: { team: TeamRef | null; decision: string | null };
  outcome_hidden: true;
  provenance: { source: string; source_file: string; data_version: string; source_created: string | null; source_revision: number | null };
};

export type PlayerResult = {
  player_id: string;
  name: string;
  unique_name: string | null;
  matches: CompetitionCount[];
  first_match: string | null;
  last_match: string | null;
};

export type TeamResult = {
  team_id: string;
  name: string;
  team_type: string;
  former_names: string[];
  matches: CompetitionCount[];
  first_match: string | null;
  last_match: string | null;
};

export type CompetitionInfo = {
  competition_id: CompetitionId;
  name: string;
  format: "t20" | "odi";
  team_type: string;
  scheduled_overs: number;
  matches: number;
  replay_available: number;
  first_match: string;
  last_match: string;
};

export type DatasetInfo = {
  build_version: string;
  schema_version: number;
  snapshot_id: string;
  built_at: string;
  sources: { name: string; url: string; sha256: string; bytes: number; retrieved_at: string }[];
  licence: Record<string, string>;
  attribution: string;
  scope_note: string;
  competitions: CompetitionInfo[];
  counts: Record<string, number>;
};

export type Readiness = { ready: boolean; build_version: string | null; detail: string | null };

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type Params = Record<string, string | number | boolean | string[] | undefined | null>;

// Availability (M9.1). A sleeping or restarting host answers with a network error or 502/503/504: every request then
// waits on one shared readiness poll (bounded, WAKE_LIMIT_MS) and retries once. 429 is never retried automatically.
const WAKE_LIMIT_MS = 90_000;
const WAKE_POLL_MS = 3_000;
const STARTING = new Set([0, 502, 503, 504]);
let waking: Promise<boolean> | null = null;

/** What the page should say about the server: idle, waking (free hosting sleeps when idle) or failed to wake. */
export type WakeState = "idle" | "waking" | "failed";
let wake: WakeState = "idle";
const wakeListeners = new Set<() => void>();
const setWake = (s: WakeState) => { wake = s; wakeListeners.forEach((f) => f()); };
export const wakeState = () => wake;
export function onWakeChange(f: () => void) { wakeListeners.add(f); return () => { wakeListeners.delete(f); }; }

function waitForBackend(): Promise<boolean> {
  waking ??= (async () => {
    setWake("waking");
    const until = Date.now() + WAKE_LIMIT_MS;
    while (Date.now() < until) {
      try {
        const r = await fetch(new URL("/api/ready", API_URL));
        if (r.ok) { setWake("idle"); return true; }
      } catch { /* still starting */ }
      await new Promise((ok) => setTimeout(ok, WAKE_POLL_MS));
    }
    setWake("failed");
    return false;
  })().finally(() => { waking = null; });
  return waking;
}

function failure(status: number, data: unknown, retryAfter: string | null): ApiError {
  const detail = typeof (data as { detail?: unknown } | null)?.detail === "string" ? (data as { detail: string }).detail : null;
  if (status === 0) return new ApiError(0, "The demo server is unreachable or still starting. Retry in a minute.");
  if (status === 429) return new ApiError(429, `Too many requests right now; retry in ${retryAfter ?? "a few"} s.`);
  if (status === 502 || status === 504) return new ApiError(status, "The demo server is starting or busy. Retry shortly.");
  return new ApiError(status, detail ?? `HTTP ${status}`);
}

async function send(url: URL, init: RequestInit, okStatus?: number, retried = false): Promise<unknown> {
  let res: Response | null = null;
  try {
    res = await fetch(url, init);
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
  }
  const status = res?.status ?? 0;
  if (res && (res.ok || status === okStatus)) return res.json().catch(() => null);
  if (!retried && STARTING.has(status) && !init.signal?.aborted && await waitForBackend()) {
    return send(url, init, okStatus, true);
  }
  throw failure(status, res ? await res.json().catch(() => null) : null, res?.headers.get("Retry-After") ?? null);
}

export async function api<T>(path: string, params: Params = {}, signal?: AbortSignal): Promise<T> {
  const url = new URL(path, API_URL);
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    for (const item of Array.isArray(v) ? v : [v]) url.searchParams.append(k, String(item));
  }
  return (await send(url, { signal }, path === "/api/ready" ? 503 : undefined)) as T;
}

/** POST a JSON body (evidence recovery queries, personalised feed and event requests). */
export async function apiPost<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  return (await send(new URL(path, API_URL), {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal,
  })) as T;
}

// ---- Replay (M2). Mirrors ReplayMeta / ReplayState in backend/app/schemas.py. ----------------------------------
export type ReplayUnit = "event" | "delivery" | "over" | "innings";
export type PlayerRef = { player_id: string; name: string };
export type PhaseRef = { key: "early" | "middle" | "death"; label: string };
export type Score = { runs: number; wickets: number; legal_balls: number };

export type ReplayMeta = {
  match: MatchDetail;
  format_config: {
    format: "t20" | "odi"; overs: number; balls_per_over: number; legal_balls: number;
    bowler_quota_overs: number; bowler_quota_legal_balls: number;
    phases: (PhaseRef & { first_over: number; last_over: number })[];
  };
  regulation_innings: number;
  first_position: number;
  units: ReplayUnit[];
  limitations: string[];
};

export type DeliveryView = {
  over: number; ball_in_over: number; legal: boolean;
  runs_batter: number; runs_extras: number; runs_total: number; extras: Record<string, number>;
  boundary: number | null; non_boundary: boolean; batter_id: string; non_striker_id: string; bowler_id: string;
  wickets: { player_id: string; kind: string; bowler_credited: boolean; is_batter_dismissal: boolean }[];
  label: string; before: Score; after: Score;
};

export type BattingLine = {
  player: PlayerRef; position: number; status: "batting" | "out" | "retired_not_out";
  runs: number; balls: number; fours: number; sixes: number; dots: number; strike_rate: number | null;
  dismissal: { kind: string; text: string; bowler: PlayerRef | null } | null;
  entry: { team_runs: number; team_wickets: number; legal_balls: number; over_index: number | null; overs: string };
};

export type BowlingLine = {
  player: PlayerRef; legal_balls: number; overs: string; overs_involved: number; runs: number; wickets: number;
  dots: number; fours: number; sixes: number; wides: number; noballs: number;
  economy: number | null; average: number | null; strike_rate: number | null;
  quota_legal_balls: number; quota_remaining_legal_balls: number;
};

export type InningsView = {
  number: number; batting_team: TeamRef; bowling_team: TeamRef;
  runs: number; wickets: number; legal_balls: number; overs: string;
  extras: { wides: number; noballs: number; byes: number; legbyes: number; penalty: number; total: number };
  max_legal_balls: number; balls_remaining: number; wickets_remaining: number;
  target_runs: number | null; runs_required: number | null;
  current_run_rate: number | null; required_run_rate: number | null;
  phase: PhaseRef | null; closed: boolean; end_reason: string | null;
  striker: PlayerRef | null; non_striker: PlayerRef | null; crease: PlayerRef[];
  bowler: PlayerRef | null; previous_over_bowler: PlayerRef | null;
  partnership: { batters: PlayerRef[]; runs: number; legal_balls: number; for_wicket: number;
    contributions: { player: PlayerRef; runs: number }[] } | null;
  batting: BattingLine[]; bowling: BowlingLine[];
  fall_of_wickets: { wicket: number; player: PlayerRef; runs: number; legal_balls: number; overs: string }[];
  overs_summary: { over: number; bowler: PlayerRef; runs: number; legal_balls: number; deliveries: number; wickets: number }[];
  phases: { phase: string; label: string; runs: number; legal_balls: number; wickets: number; run_rate: number | null }[];
  recent: DeliveryView[];
};

export type ReplayState = {
  match_id: string; position: number; first_position: number;
  event: { id: string; kind: "start" | "innings_start" | "stage" | "delivery" | "innings_end" | "end"; innings: number | null; over: number | null };
  status: "pre_match" | "in_progress" | "innings_break" | "awaiting_result" | "complete";
  is_final: boolean; format: "t20" | "odi"; competition_id: CompetitionId;
  teams: TeamRef[]; toss: { team: TeamRef | null; decision: string | null };
  notes: { type: string; text: string; player_id: string | null }[];
  last_delivery: (DeliveryView & { batter: PlayerRef; bowler: PlayerRef }) | null;
  innings: InningsView[];
  squads: { team: TeamRef; players: { player: PlayerRef; inferred_starter: boolean; substitute: boolean; replaced: boolean }[] }[];
  substitutions: { reason: string | null; team: TeamRef | null; player_in: PlayerRef | null; player_out: PlayerRef | null; text: string }[];
  result: { winner: string | null; result: string | null; method: string | null; by_runs: number | null;
    by_wickets: number | null; player_of_match: PlayerRef[]; text: string } | null;
  limitations: string[];
};

// ---- Historical evidence (M3). Mirrors Evidence / AnalysisResponse in backend/app/schemas.py. --------------------
export type Tier = "invalid" | "insufficient" | "limited" | "standard" | "stronger";

export type EvidenceBlock = {
  observations: number; observation_unit: string; rows: number; distinct_matches: number;
  date_range: [string, string] | null; totals: Record<string, number>; tier: Tier;
  values: Record<string, number | null> | null;
  distribution: { percentiles: Record<string, number>; min: number; max: number; mean: number | null; note: string } | null;
  uncertainty: Uncertainty | null;
  numerator?: number | null; denominator?: number | null;
  matched_ranges?: Record<string, [number | null, number | null]> | null;
};

export type Uncertainty = {
  method: string; note: string; lower_pct?: number | null; upper_pct?: number | null; excluded_ties?: number | null;
  outcome?: string | null; denominator?: string | null;
};
export type RecoveryQuery = Record<string, unknown>;

export type Evidence = {
  id: string; metric_id: string; metric_version: number; metric_label: string; policy_version: string;
  dataset_version: string; subject: string; players: Record<string, string>; params: Record<string, string | number | null>;
  unit: string; cutoff: string | null; competitions: CompetitionId[]; filters: Record<string, unknown>; scope_text: string;
  relaxed: string[]; tier: Tier; combined: EvidenceBlock | null; by_competition: Record<string, EvidenceBlock>;
  histogram: { category: string | number; count: number; pct: number | null }[] | null; binary_label: string | null;
  exclusions: { replay_match?: string; rule?: string; data_quality_reasons?: string[]; matches_excluded_for_data_quality?: number };
  limitations: string[]; invalid_reason?: string | null; recovery?: RecoveryQuery | null;
};

export type Analysis = {
  key: string; title: string; metric_id: string; status: "selected" | "insufficient"; selected: number | null;
  candidates: { label: string; relaxed: string[]; evidence: Evidence }[];
};

export type AnalysisResponse = {
  position: number; selection_rule: string; analyses: Analysis[];
  context: Record<string, string | number | boolean | null>;
};

export type SourcesPage = {
  evidence_id: string; page: number; page_size: number; total: number;
  items: { match_id: string; competition_id: CompetitionId; start_date: string; venue: string | null; team1: string; team2: string; observations: number }[];
};

// ---- Intelligence (M4). Mirrors IntelligenceResponse in backend/app/schemas.py. -----------------------------------
export type IntelEvidenceRef = {
  evidence_id: string; metric_id: string; analysis: string; role: string; status: "selected" | "insufficient";
  selected_label: string | null; candidates_considered: number; tier: Tier; subject: string; scope: string;
  competitions: CompetitionId[]; relaxed: string[]; observations: number; observation_unit: string | null;
  distinct_matches: number; date_range: [string, string] | null; by_competition: Record<string, { tier: Tier; observations: number; distinct_matches: number }>;
  values: Record<string, number | null> | null; distribution: Record<string, number | null> | null;
  uncertainty: Uncertainty | null; matched_ranges: Record<string, [number | null, number | null]> | null;
  binary_label: string | null; limitations: string[]; recovery: RecoveryQuery | null;
};

export type IntelCandidate = {
  id: string; match_id: string; position: number; cutoff: string; category: string;
  subject: { kind: string; label: string; player_ids: string[]; team_ids: string[]; roles?: { role: string; basis: string }[] };
  trigger: { type: string; position: number; event_id: string; first_position: number };
  facts: { label: string; value: string | number | null; kind: string }[];
  headline: string; explanation: string; evidence: IntelEvidenceRef[];
  quality: "factual" | "insufficient" | "limited" | "standard" | "stronger"; scope: string | null; limitations: string[];
  related: { player_ids: string[]; team_ids: string[] }; relevance: Record<string, unknown>;
  significance: { signals: string[]; level: "low" | "medium" | "high" };
  lifecycle: { status: "active" | "updated"; group_key: string; revision: number; context_key: unknown[] };
  dedupe_key: string; validity: { innings: number | null; conditions: string[] }; deterministic_text: boolean;
};

export type IntelligenceResponse = {
  match_id: string; position: number; event_id: string; cutoff: string; intel_policy_version: string;
  dataset_version: string; context: Record<string, string | number | boolean | null>;
  candidates: IntelCandidate[];
  lifecycle: { group_key: string; category: string; status: "superseded" | "historical" | "completed"; revision: number; from_position: number; to_position: number }[];
  stats: { candidates: number; evidence_queries: number; generation_ms: number }; cached: boolean;
};

// ---- Personalisation (M5). Mirrors FeedResponse, PersonaEventsResponse and Preferences in backend/app/schemas.py. ----
export const INTERESTS = ["batting", "bowling", "matchups", "pressure", "team_performance", "historical_records", "player_performance"] as const;
export const EVENT_TYPES = ["match_start", "innings_start", "innings_end", "result", "phase_change", "final_over", "batter_arrival",
  "opening_over", "bowler_introduction", "bowler_return", "wicket", "batting_milestone", "approaching_milestone",
  "bowling_milestone", "partnership", "big_over", "wicket_over", "quota_complete", "substitution", "situation"] as const;
export type Interest = (typeof INTERESTS)[number];
export type EventType = (typeof EVENT_TYPES)[number];
export type Depth = "simple" | "balanced" | "advanced";
export type AlertMode = "minimal" | "balanced" | "detailed" | "silent";

export type Preferences = {
  persona_id: string; label: string; players: string[]; teams: string[]; watchlist: string[];
  interests: Interest[]; depth: Depth; alerts: AlertMode; event_alerts: Partial<Record<EventType, boolean>>;
};
export type PresetPersona = { preferences: Preferences; names: Record<string, string> };

export type Significance = "routine" | "notable" | "important" | "critical";
export type MatchEvent = {
  id: string; position: number; event_id: string; innings: number | null; type: string; significance: Significance;
  relevance: "low" | "general" | "indirect" | "direct" | null; text: string; title: string | null; score: string | null;
  reasons: string[] | null; notify: boolean | null; notify_reason?: string | null;
  situation_id?: string | null; lifecycle?: "new" | "changed" | "ended" | null;
};
export type Notification = {
  id: string; consolidated: boolean; position: number; significance: Significance; title: string; why: string;
  items: (Omit<MatchEvent, "innings" | "reasons" | "notify">)[]; more: number;
};
export type FeedEvidenceRef = {
  evidence_id: string; metric_id: string; analysis: string; role: string; status: "selected" | "insufficient"; tier: Tier;
  selected_label: string | null; scope: string; observations: number; observation_unit: string | null;
  distinct_matches: number; recovery: RecoveryQuery | null; values?: Record<string, number | null> | null;
  uncertainty?: Uncertainty | null;
};
export type FeedCard = {
  id: string; category: string; level: "critical" | "highly_relevant" | "supporting" | "background"; depth: Depth;
  headline: string; takeaway: string | null; explanation: string | null;
  facts: { label: string; value: string | number | null; kind: string }[];
  quality: IntelCandidate["quality"]; scope: string | null; limitations: string[]; evidence: FeedEvidenceRef[];
  subject: string; trigger: { type: string; position: number; event_id: string };
  lifecycle: { status: string; revision: number }; dedupe_key: string;
  score: Record<"U" | "M" | "C" | "E" | "N" | "S", number>; reasons: string[]; deterministic_text: boolean;
  related: { id: string; category: string; headline: string }[];
};
export type SummaryKind = "catch_up" | "match_so_far" | "post_match";
export type CatchUp = {
  kind: SummaryKind; size: string;
  from_position: number; to_position: number; missed_events: number; legal_balls: number;
  events_by_innings: Record<string, MatchEvent[]>;
  score_changes: { innings: number; batting_team: string; from: string | null; to: string; closed: boolean;
    interval_runs: number; interval_wickets: number; interval_legal_balls: number; interval_run_rate: number | null; target: number | null }[];
  players: { player_id: string; name: string; innings: number; kind: "batting" | "bowling"; interval: Record<string, number>; total: Record<string, number | boolean> }[];
  required_then: number | null; required_now: number | null; required_rate_then: number | null; required_rate_now: number | null;
  situation_now: Record<string, unknown> | null; result: string | null; note: string;
};
export type FeedResponse = {
  match_id: string; position: number; event_id: string; cutoff: string; persona_id: string; feed_policy_version: string;
  intel_policy_version: string; depth: Depth; alerts: AlertMode;
  overview: {
    status: string; result: string | null;
    innings: { number: number; batting_team: string; runs: number; wickets: number; overs: string; target: number | null; closed: boolean }[];
    live: { phase: string | null; run_rate: number | null; runs_required: number | null; balls_remaining: number | null; required_rate: number | null; batters: string[]; bowler: string | null } | null;
  };
  tracked: { player_id: string; name: string; source: "follow" | "watchlist"; team_id: string; status: string; figures: Record<string, number | boolean | string>[] }[];
  teams: string[]; team_labels: Record<string, string>; unmatched: { players: string[]; teams: string[] };
  participation: Record<string, Participation>; watchlist_expired: boolean;
  primary: FeedCard | null; supporting: FeedCard[];
  background: { id: string; category: string; headline: string; level: string; score: number; related: number }[];
  hidden: number; events: MatchEvent[]; notifications: Notification[] | null; catch_up: CatchUp | null;
  weights: Record<string, number>; stats: { candidates: number; groups: number; events: number; generation_ms: number; shared_candidates_cached: boolean };
};
export type Participation = "awaiting_xi" | "unconfirmed" | "did_not_play" | "not_in_match";

// ---- Grounded AI (M6). Mirrors Explanation, SummaryResponse, InterpretResponse, Participant, AIStatus. ------------
/** ai: generated now; ai_cached: reused; fallback: verified deterministic text; mock: test transport, never genuine. */
export type GenerationSource = "ai" | "ai_cached" | "fallback" | "mock" | "mock_cached" | "none";
export type Explanation = {
  id: string; dedupe_key: string | null; source: GenerationSource; status: string;
  headline: string | null; explanation: string | null; observations: { text: string; evidence_ids: string[] }[];
  evidence_ids: string[]; focus: string | null; limitations: string[];
  as_of: ({ position: number } & Record<string, unknown>) | null; reason: string | null;
  meta: Record<string, unknown>; errors: string[];
};
export type ExplanationsResponse = { match_id: string; position: number; persona_id: string; depth: Depth; prompt_version: string; items: Explanation[] };
export type Narration = {
  kind: string; from_position: number; to_position: number; source: GenerationSource; status: string;
  narrative: Record<string, string> | null; evidence_ids: string[]; reason: string | null; errors: string[]; meta: Record<string, unknown>;
};
export type SummaryResponse = {
  match_id: string; position: number; persona_id: string; kind: SummaryKind; depth: Depth;
  summary: CatchUp | null; narration: Narration | null; reason: string | null;
};
export type InterpretResponse = {
  status: string; source: GenerationSource; proposal: Preferences | null; changes: string[];
  ambiguous: { mention: string; kind: "player" | "team"; action: "add" | "remove"; options: { id: string; name: string }[] }[];
  unresolved: string[]; notes: string[]; names: Record<string, string>; reason: string | null; meta: Record<string, unknown>;
};
export type Participant = { player_id: string; name: string | null; team_id: string; team: string | null; status: string };
export type AIStatus = {
  enabled: boolean; provider: string; model: string; configured: boolean; mock: boolean; timeout_seconds: number;
  max_concurrency: number; cache_size: number; cached: number; calls: number; cache_hits: number; failures: number;
  input_tokens: number; output_tokens: number; regenerations: number; failure_kinds: Record<string, number>;
  /** Whether new AI text can be written now (M9.1); saved AI text is served in every state. */
  generation?: "enabled" | "disabled" | "unconfigured" | "ephemeral_storage" | "budget_exhausted" | "budget_unavailable";
  budget?: { attempts_used: number; attempts_limit: number; exhausted: boolean; resets: string };
  store?: { runtime: number; prepared: number; persistent: boolean };
};

/** One plain line on what the AI can do right now; verified facts are always shown. */
export function aiStatusText(ai: AIStatus | null): string {
  if (!ai) return "status unknown, verified facts shown";
  if (ai.mock) return "mock (tests only)";
  const state = ai.generation ?? (ai.enabled && ai.configured ? "enabled" : ai.enabled ? "unconfigured" : "disabled");
  switch (state) {
    case "enabled": return `${ai.provider} ${ai.model}, grounded in verified facts`;
    case "budget_exhausted": return `today's AI allowance is used up (resets ${ai.budget?.resets ?? "00:00 UTC"}); saved AI text and verified facts shown`;
    case "disabled": return "switched off; saved AI text and verified facts shown";
    case "ephemeral_storage": return "new AI text paused on this host; saved AI text and verified facts shown";
    case "budget_unavailable": return "paused (usage ledger unavailable); saved AI text and verified facts shown";
    default: return "not configured; saved AI text and verified facts shown";
  }
}

export type Recommendations ={ items: (MatchSummary & { reason: string })[]; unmatched: { players: string[]; teams: string[] }; note: string };
