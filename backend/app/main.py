"""Main FastAPI application including external API integrations."""
from __future__ import annotations

import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.models import engine
from backend.routes import (
    competition, fields, leagues, messages, payments_mp, ranking, referees, stats, tournaments, views,
)
from backend.services.api_football import fetch_leagues


def run_migrations() -> None:
    """Apply database migrations at application startup."""
    cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    with engine.begin() as connection:
        cfg.attributes["connection"] = connection
        command.upgrade(cfg, "head")


run_migrations()

app = FastAPI()

# Orígenes permitidos (frontend), separados por coma. Sin comodines en producción.
_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)

# Include existing routers
app.include_router(fields.router)
app.include_router(leagues.router)
app.include_router(competition.router)
app.include_router(payments_mp.router)
app.include_router(views.router)
app.include_router(messages.router)
app.include_router(referees.router)
app.include_router(ranking.router)
app.include_router(stats.router)
app.include_router(tournaments.router)


@app.get("/external-leagues")
def external_leagues(country: str | None = None):
    """Return league data from API-Football."""
    return fetch_leagues(country)
