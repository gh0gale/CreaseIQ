"""FastAPI application: health, dataset provenance, outcome-free catalogue (M1), stateless replay (M2), the
historical analytical engine (M3), contextual match and player intelligence (M4), personalisation (M5) and grounded AI
explanations, summaries and natural-language preferences (M6).

Endpoints are sync `def`: DuckDB is a blocking in-process engine, so FastAPI runs them in its threadpool.
"""
import datetime as dt
import os
import re
import threading
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app.protection import Limits, Protection, SecurityHeaders
from app.schemas import (
    AIStatus,
    AnalysisResponse,
    CompetitionId,
    DatasetInfo,
    EventsRequest,
    Evidence,
    ExplainRequest,
    ExplanationsResponse,
    FeedRequest,
    FeedResponse,
    Health,
    HistoricalContext,
    HistoryQuery,
    IntelligenceResponse,
    InterpretRequest,
    InterpretResponse,
    MatchDetail,
    MatchSummary,
    MetricInfo,
    Page,
    Participant,
    PersonaEventsResponse,
    PlayerResult,
    PresetPersona,
    Readiness,
    Recommendations,
    ReplayMeta,
    ReplayState,
    ReplayUnit,
    SourcesPage,
    SummaryRequest,
    SummaryResponse,
    TeamResult,
)
from features.f1_tracking.tracking import (
    PRESETS,
    Preferences,
    interpret,
    participants,
    player_names,
    recommend,
    team_names,
)
from features.f2_events.events import EventLog
from features.flow import IntelligenceService, explain_cards, persona_events, personalise, summarise
from shared import catalogue
from shared.ai.provider import AIProvider
from shared.cricket.config import FORMATS
from shared.cricket.replay import UNITS, ReplayService, ReplayUnavailable, Timeline
from shared.db import Database, default_db_path
from shared.history import matching, policy
from shared.history.metrics import METRICS, InvalidParams
from shared.history.scope import COMPETITION_FORMAT, InvalidScope, Scope
from shared.history.service import EvidenceNotFound, HistoryService

MAX_PAGE_SIZE = 100
MAX_STEP_EVENTS = 12      # recorded events one playback update may advance (fast playback over a slow link)


def get_db(request: Request) -> Database:
    db: Database = request.app.state.db
    if not db.ready:
        raise HTTPException(status_code=503, detail=db.error or "dataset not ready")
    return db


DB = Annotated[Database, Depends(get_db)]
PageNo = Annotated[int, Query(ge=1, le=10_000)]
PageSize = Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)]
SearchText = Annotated[str | None, Query(min_length=1, max_length=60)]
MatchId = Annotated[str, Path(pattern=r"^[0-9A-Za-z_-]{1,32}$")]
Position = Annotated[int, Query(ge=0, le=5_000)]
NOT_REPLAYABLE = "This match is not available for replay."


def get_timeline(request: Request, match_id: MatchId, db: DB) -> Timeline:
    try:
        tl = request.app.state.replay.get(match_id)
    except ReplayUnavailable:
        raise HTTPException(status_code=409, detail=NOT_REPLAYABLE) from None
    if tl is None:
        raise HTTPException(status_code=404, detail="match not found")
    return tl


TL = Annotated[Timeline, Depends(get_timeline)]


def checked(tl: Timeline, position: int) -> int:
    if position >= len(tl.events):
        raise HTTPException(status_code=422, detail="position is beyond the end of this match")
    return position


def create_app(db: Database | None = None, ai: AIProvider | None = None, limits: Limits | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db = db or Database(default_db_path())
        app.state.db.open()
        app.state.replay = ReplayService(app.state.db)
        app.state.history = HistoryService(app.state.db)
        app.state.intel = IntelligenceService(app.state.history)
        app.state.events = EventLog()
        app.state.ai = ai or AIProvider()
        app.state.ai.dataset = app.state.db.info.get("build_version") or ""
        if (spec := os.environ.get("WARM_REPLAY", "").strip()) and app.state.db.ready:
            threading.Thread(target=app.state.intel.warm, args=(app.state.replay, spec), daemon=True).start()
        yield
        app.state.db.close()

    app = FastAPI(title="Cricket Companion API", version="0.1.0", lifespan=lifespan)
    origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    app.add_middleware(Protection, limits=limits)       # inner: rate, body-size and concurrency limits (KI-043)
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"], allow_headers=["Content-Type"],
                       expose_headers=["Retry-After"])  # outer, so 429/413/503 answers still carry CORS headers
    app.add_middleware(SecurityHeaders)                 # outermost: nosniff, no framing, no referrer

    # The API root sends a person who opens it to the app: the first configured CORS origin (server configuration,
    # never the request), temporarily (307) so a later domain change is not cached. 404 when no web origin is set.
    home = next((o.rstrip("/") for o in origins if re.fullmatch(r"https?://[A-Za-z0-9.-]+(:\d+)?/?", o)), None)

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    def root():
        if home is None:
            raise HTTPException(status_code=404, detail="Not Found")
        return RedirectResponse(home + "/", status_code=307)

    # HEAD as well as GET: uptime monitors (UptimeRobot) send HEAD by default. Liveness only: no data, AI or replay
    # work. Readiness (dataset open) stays /api/ready, which is also the host's health check.
    @app.api_route("/api/health", methods=["GET", "HEAD"], response_model=Health)
    def health():
        return {"status": "ok"}

    @app.get("/api/ready", response_model=Readiness, responses={503: {"model": Readiness}})
    def ready(request: Request):
        db: Database = request.app.state.db
        body = {"ready": db.ready, "build_version": db.info.get("build_version"), "detail": db.error}
        if not db.ready:
            return JSONResponse(status_code=503, content=body)
        return body

    @app.get("/api/dataset", response_model=DatasetInfo)
    def dataset(db: DB):
        return catalogue.dataset_info(db)

    @app.get("/api/matches", response_model=Page[MatchSummary])
    def matches(db: DB, page: PageNo = 1, page_size: PageSize = 25,
                competition: Annotated[list[CompetitionId] | None, Query()] = None,
                season: Annotated[str | None, Query(max_length=10)] = None,
                team_id: Annotated[str | None, Query(max_length=80)] = None,
                q: SearchText = None, date_from: dt.date | None = None, date_to: dt.date | None = None,
                replay_available: bool | None = None):
        return catalogue.list_matches(db, page, page_size, competition, season, team_id, q, date_from, date_to,
                                      replay_available)

    @app.get("/api/matches/{match_id}", response_model=MatchDetail)
    def match(db: DB, match_id: Annotated[str, Path(pattern=r"^[0-9A-Za-z_-]{1,32}$")]):
        m = catalogue.get_match(db, match_id)
        if m is None:
            raise HTTPException(status_code=404, detail="match not found")
        return m

    @app.get("/api/players", response_model=Page[PlayerResult])
    def players(db: DB, q: Annotated[str, Query(min_length=2, max_length=60)], page: PageNo = 1,
                page_size: PageSize = 20, competition: CompetitionId | None = None):
        return catalogue.search_players(db, q, page, page_size, competition)

    @app.get("/api/teams", response_model=Page[TeamResult])
    def teams(db: DB, q: SearchText = None, page: PageNo = 1, page_size: PageSize = 50,
              competition: CompetitionId | None = None):
        return catalogue.search_teams(db, q, page, page_size, competition)

    @app.get("/api/replay/{match_id}", response_model=ReplayMeta)
    def replay_meta(db: DB, tl: TL, match_id: MatchId):
        cfg = FORMATS[tl.data.match["format"]]
        return {"match": catalogue.get_match(db, match_id), "regulation_innings": len(tl.data.innings),
                "first_position": 0, "units": list(UNITS), "limitations": list(tl.data.limitations),
                "format_config": {"format": cfg.format, "overs": cfg.overs, "balls_per_over": cfg.balls_per_over,
                                  "legal_balls": cfg.legal_balls, "bowler_quota_overs": cfg.bowler_quota_overs,
                                  "bowler_quota_legal_balls": cfg.bowler_quota_balls,
                                  "phases": [vars(p) for p in cfg.phases]}}

    @app.get("/api/replay/{match_id}/state", response_model=ReplayState)
    def replay_state(request: Request, tl: TL, position: Position = 0):
        return request.app.state.replay.state(tl, checked(tl, position))

    @app.get("/api/replay/{match_id}/step", response_model=ReplayState)
    def replay_step(request: Request, tl: TL, position: Position, unit: ReplayUnit = "event",
                    direction: Literal["forward", "back"] = "forward",
                    count: Annotated[int, Query(ge=1, le=MAX_STEP_EVENTS)] = 1):
        svc: ReplayService = request.app.state.replay
        return svc.state(tl, svc.step(tl, checked(tl, position), unit, direction == "forward", count))

    @app.get("/api/replay/{match_id}/seek", response_model=ReplayState)
    def replay_seek(request: Request, tl: TL, innings: Annotated[int, Query(ge=1, le=2)],
                    over: Annotated[int, Query(ge=1, le=50)]):
        svc: ReplayService = request.app.state.replay
        pos = svc.seek_over(tl, innings, over)
        if pos is None:
            raise HTTPException(status_code=422, detail=f"over {over} of innings {innings} was not bowled in this match")
        return svc.state(tl, pos)

    # ---- M3: historical evidence ------------------------------------------------------------------------------------
    @app.get("/api/history/metrics", response_model=list[MetricInfo])
    def history_metrics():
        return [{"metric_id": m.id, "version": m.version, "label": m.label, "family": m.family, "unit": m.unit,
                 "pooling": m.pooling, "thresholds": list(policy.THRESHOLDS[m.family][0]),
                 "threshold_unit": policy.THRESHOLDS[m.family][1], "data_quality_exclusions": list(m.exclude),
                 "params": [{"name": k, "kind": p.kind, "required": p.required,
                             "min": p.lo if p.kind == "int" else None, "max": p.hi if p.kind == "int" else None}
                            for k, p in m.params.items()]} for m in METRICS.values()]

    @app.post("/api/history/query", response_model=Evidence)
    def history_query(request: Request, body: HistoryQuery, db: DB):
        metric = METRICS.get(body.metric_id)
        if metric is None:
            raise HTTPException(status_code=422, detail="unknown metric")
        tl = get_timeline(request, body.anchor_match_id, db)
        m = tl.data.match
        comps = tuple(sorted(set(body.competitions or [m["competition_id"]])))
        try:
            params = metric.validate(body.params)
            scope = Scope(COMPETITION_FORMAT[comps[0]], comps, m["start_date"], m["match_id"], metric.exclude,
                          era=body.era, venue_id=m["venue_id"] if body.at_anchor_venue else None,
                          opposition_class=body.opposition_class)
            if scope.format != m["format"]:
                raise InvalidScope("historical competitions must match the anchor match's format")
        except (InvalidParams, InvalidScope) as e:
            raise HTTPException(status_code=422, detail=str(e)) from None
        return request.app.state.history.evidence(metric, scope, params)

    EvidenceId = Annotated[str, Path(pattern=r"^ev_[0-9a-f]{24}$")]
    EXPIRED = "evidence not in cache (evicted or restarted); POST its `recovery` body to /api/history/query to recompute it"

    @app.get("/api/history/evidence/{evidence_id}", response_model=Evidence)
    def history_evidence(request: Request, evidence_id: EvidenceId):
        try:
            return request.app.state.history.cached(evidence_id)
        except EvidenceNotFound:
            raise HTTPException(status_code=404, detail=EXPIRED) from None

    @app.get("/api/history/evidence/{evidence_id}/sources", response_model=SourcesPage)
    def history_sources(request: Request, evidence_id: Annotated[str, Path(pattern=r"^ev_[0-9a-f]{24}$")],
                        page: PageNo = 1, page_size: Annotated[int, Query(ge=1, le=policy.MAX_SOURCE_PAGE)] = 20):
        try:
            return request.app.state.history.sources(evidence_id, page, page_size)
        except EvidenceNotFound:
            raise HTTPException(status_code=404, detail=EXPIRED) from None

    @app.get("/api/replay/{match_id}/context", response_model=HistoricalContext)
    def replay_context(tl: TL, position: Position = 0):
        return matching.build_context(tl, checked(tl, position)).to_dict()

    @app.get("/api/replay/{match_id}/analysis", response_model=AnalysisResponse)
    def replay_analysis(request: Request, tl: TL, position: Position = 0,
                        analysis: Annotated[list[str] | None, Query(max_length=12)] = None):
        pos = checked(tl, position)
        return {"position": pos, **request.app.state.history.analyse(tl, pos, set(analysis) if analysis else None)}

    # ---- M4: contextual match and player intelligence ------------------------------------------------------------
    def intel(request: Request, tl: Timeline, position: int) -> dict:
        return request.app.state.intel.generate(tl, checked(tl, position))

    @app.get("/api/replay/{match_id}/intelligence", response_model=IntelligenceResponse)
    def replay_intelligence(request: Request, tl: TL, position: Position = 0):
        """All active intelligence candidates at a backend-validated replay position."""
        return intel(request, tl, position)

    @app.get("/api/replay/{match_id}/intelligence/match", response_model=IntelligenceResponse)
    def replay_match_intelligence(request: Request, tl: TL, position: Position = 0):
        return IntelligenceService.select(intel(request, tl, position), "match")

    @app.get("/api/replay/{match_id}/intelligence/players", response_model=IntelligenceResponse)
    def replay_player_intelligence(request: Request, tl: TL, position: Position = 0,
                                   player_id: Annotated[str | None, Query(pattern=r"^[0-9a-f]{8}$")] = None):
        return IntelligenceService.select(intel(request, tl, position), "players", player_id)

    @app.get("/api/replay/{match_id}/intelligence/matchups", response_model=IntelligenceResponse)
    def replay_matchup_intelligence(request: Request, tl: TL, position: Position = 0):
        return IntelligenceService.select(intel(request, tl, position), "matchups")

    # ---- M5: preferences (F1), events and notifications (F2), personalised feed (F5) ------------------------------
    @app.get("/api/personas/presets", response_model=list[PresetPersona])
    def persona_presets(db: DB):
        """Preset personas: preference inputs for the same engine as custom personas, with display names."""
        return [{"preferences": p, "names": player_names(db, [*p.players, *p.watchlist]) | team_names(db, p.teams)}
                for p in PRESETS.values()]

    @app.post("/api/personas/recommendations", response_model=Recommendations)
    def persona_recommendations(db: DB, prefs: Preferences):
        return recommend(db, prefs)

    @app.post("/api/replay/{match_id}/feed", response_model=FeedResponse)
    def replay_feed(request: Request, tl: TL, body: FeedRequest):
        """One persona's ranked, grouped feed, notifications for (since, position] and catch-up for
        (last_seen, position]. Stateless: the browser keeps each persona's history."""
        s = request.app.state
        return personalise(s.intel, s.events, tl, checked(tl, body.position), body.preferences, body.since,
                           body.last_seen)

    @app.post("/api/replay/{match_id}/events", response_model=PersonaEventsResponse)
    def replay_events(request: Request, tl: TL, body: EventsRequest):
        return persona_events(request.app.state.events, tl, checked(tl, body.position), body.preferences, body.since)

    @app.get("/api/replay/{match_id}/participants", response_model=list[Participant])
    def replay_participants(request: Request, tl: TL, position: Position = 0):
        """Players revealed up to the position (temporary watchlist search); never future substitutes."""
        with request.app.state.events.at(tl, checked(tl, position)) as (st, _events):
            return participants(tl, st)

    # ---- M6: grounded AI (separate requests, so replay and the deterministic feed never wait for the provider) ----
    @app.get("/api/ai/status", response_model=AIStatus)
    def ai_status(request: Request):
        return request.app.state.ai.status()

    @app.post("/api/replay/{match_id}/explanations", response_model=ExplanationsResponse)
    def replay_explanations(request: Request, tl: TL, body: ExplainRequest):
        """F5 AI explanations for the persona's selected cards, or deterministic fallbacks."""
        s = request.app.state
        return explain_cards(s.ai, s.intel, s.events, tl, checked(tl, body.position), body.preferences, body.card_ids)

    @app.post("/api/replay/{match_id}/summary", response_model=SummaryResponse)
    def replay_summary(request: Request, tl: TL, body: SummaryRequest):
        """F6 catch-up, match-so-far or post-match summary: deterministic facts plus optional AI narration."""
        s = request.app.state
        if body.kind == "catch_up" and (body.last_seen is None or body.last_seen >= body.position):
            raise HTTPException(status_code=422, detail="a catch-up needs last_seen earlier than position")
        return summarise(s.ai, s.intel, s.events, tl, checked(tl, body.position), body.preferences, body.kind,
                         body.last_seen, body.narrate)

    @app.post("/api/personas/interpret", response_model=InterpretResponse)
    def persona_interpret(request: Request, db: DB, body: InterpretRequest):
        """F1.7: a proposal from the fan's own statement; the client applies it only after confirmation."""
        return interpret(request.app.state.ai, db, body.text, body.current)

    return app


app = create_app()
