"""Typed API contracts. Public match models deliberately carry no outcome fields (leakage protection)."""
import datetime as dt
from typing import Literal

from pydantic import BaseModel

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
