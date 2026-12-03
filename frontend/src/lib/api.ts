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

export async function api<T>(path: string, params: Params = {}, signal?: AbortSignal): Promise<T> {
  const url = new URL(path, API_URL);
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === "") continue;
    for (const item of Array.isArray(v) ? v : [v]) url.searchParams.append(k, String(item));
  }
  let res: Response;
  try {
    res = await fetch(url, { signal });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new ApiError(0, `Backend unreachable at ${API_URL}`);
  }
  const body = await res.json().catch(() => null);
  if (!res.ok && !(path === "/api/ready" && res.status === 503)) {
    const detail = typeof body?.detail === "string" ? body.detail : `HTTP ${res.status}`;
    throw new ApiError(res.status, detail);
  }
  return body as T;
}
