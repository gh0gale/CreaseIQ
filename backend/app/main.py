"""FastAPI application: health, dataset provenance and outcome-free catalogue endpoints (M1).

Endpoints are sync `def`: DuckDB is a blocking in-process engine, so FastAPI runs them in its threadpool.
"""
import datetime as dt
import os
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import catalogue
from app.db import Database, default_db_path
from app.schemas import (
    CompetitionId,
    DatasetInfo,
    Health,
    MatchDetail,
    MatchSummary,
    Page,
    PlayerResult,
    Readiness,
    TeamResult,
)

MAX_PAGE_SIZE = 100


def get_db(request: Request) -> Database:
    db: Database = request.app.state.db
    if not db.ready:
        raise HTTPException(status_code=503, detail=db.error or "dataset not ready")
    return db


DB = Annotated[Database, Depends(get_db)]
PageNo = Annotated[int, Query(ge=1, le=10_000)]
PageSize = Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)]
SearchText = Annotated[str | None, Query(min_length=1, max_length=60)]


def create_app(db: Database | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db = db or Database(default_db_path())
        app.state.db.open()
        yield
        app.state.db.close()

    app = FastAPI(title="Cricket Companion API", version="0.1.0", lifespan=lifespan)
    origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET"], allow_headers=["*"])

    @app.get("/api/health", response_model=Health)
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

    return app


app = create_app()
