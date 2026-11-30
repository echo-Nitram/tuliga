"""Ligas, equipos, torneos e inscripciones con control de acceso por rol."""
from __future__ import annotations

import re
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..core.auth import CurrentUser, get_current_user, get_db, require_role
from ..models.league import (
    STAGE_TYPES, League, LeagueMember, Profile, Registration, Stage, Team, Tournament,
)

router = APIRouter(tags=["leagues"])


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "liga"


class LeagueCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)


class LeagueOut(BaseModel):
    id: int
    name: str
    slug: str
    model_config = ConfigDict(from_attributes=True)


@router.post("/leagues", response_model=LeagueOut)
def create_league(payload: LeagueCreate, user: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    base = _slug(payload.name)
    slug, n = base, 1
    while db.query(League).filter(League.slug == slug).first():
        n += 1
        slug = f"{base}-{n}"
    league = League(name=payload.name, slug=slug, owner_id=user.id)
    db.add(league)
    db.flush()
    db.add(LeagueMember(league_id=league.id, user_id=user.id, role="organizer"))
    db.commit()
    db.refresh(league)
    return league


@router.get("/leagues", response_model=List[LeagueOut])
def my_leagues(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(League).join(LeagueMember, LeagueMember.league_id == League.id)
        .filter(LeagueMember.user_id == user.id).distinct().all()
    )


class TeamCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    delegate_id: str | None = None
    delegate_email: str | None = None


class TeamOut(BaseModel):
    id: int
    league_id: int
    name: str
    delegate_id: str | None = None
    model_config = ConfigDict(from_attributes=True)


@router.post("/leagues/{league_id}/teams", response_model=TeamOut)
def create_team(league_id: int, payload: TeamCreate, user: CurrentUser = Depends(get_current_user),
                db: Session = Depends(get_db)):
    require_role(db, league_id, user, ["organizer"])
    if db.query(Team).filter(Team.league_id == league_id, Team.name == payload.name).first():
        raise HTTPException(status_code=409, detail="Ya existe un equipo con ese nombre")
    delegate_id = payload.delegate_id
    if not delegate_id and payload.delegate_email:
        profile = db.query(Profile).filter(func.lower(Profile.email) == payload.delegate_email.strip().lower()).first()
        if not profile:
            raise HTTPException(status_code=404, detail="Ese email todavía no se registró en TuLiga")
        delegate_id = profile.id
    team = Team(league_id=league_id, name=payload.name, delegate_id=delegate_id)
    db.add(team)
    db.flush()
    if delegate_id:
        db.add(LeagueMember(league_id=league_id, user_id=delegate_id, role="delegate", team_id=team.id))
    db.commit()
    db.refresh(team)
    return team


@router.get("/leagues/{league_id}/teams", response_model=List[TeamOut])
def list_teams(league_id: int, user: CurrentUser = Depends(get_current_user),
               db: Session = Depends(get_db)):
    require_role(db, league_id, user, ["organizer", "delegate", "referee", "player"])
    return db.query(Team).filter(Team.league_id == league_id).all()


class StageIn(BaseModel):
    name: str
    type: str
    config: dict = {}


class TournamentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    registration_fee: float = Field(default=0, ge=0)
    currency: str = "UYU"
    rules: dict = {}
    stages: List[StageIn] = []


class TournamentOut(BaseModel):
    id: int
    league_id: int
    name: str
    status: str
    registration_fee: float
    currency: str
    rules: dict
    model_config = ConfigDict(from_attributes=True)


@router.post("/leagues/{league_id}/tournaments", response_model=TournamentOut)
def create_tournament(league_id: int, payload: TournamentCreate,
                      user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    require_role(db, league_id, user, ["organizer"])
    for s in payload.stages:
        if s.type not in STAGE_TYPES:
            raise HTTPException(status_code=422, detail=f"Tipo de etapa inválido: {s.type}")
    t = Tournament(league_id=league_id, name=payload.name, registration_fee=payload.registration_fee,
                   currency=payload.currency, rules=payload.rules)
    t.stages = [Stage(position=i + 1, name=s.name, type=s.type, config=s.config)
                for i, s in enumerate(payload.stages)]
    db.add(t)
    db.commit()
    db.refresh(t)
    return t


class RegistrationOut(BaseModel):
    id: int
    tournament_id: int
    team_id: int
    status: str
    model_config = ConfigDict(from_attributes=True)


@router.post("/tournaments/{tournament_id}/registrations/{team_id}", response_model=RegistrationOut)
def register_team(tournament_id: int, team_id: int, user: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    tournament = db.get(Tournament, tournament_id)
    team = db.get(Team, team_id)
    if not tournament or not team or team.league_id != tournament.league_id:
        raise HTTPException(status_code=404, detail="Torneo o equipo no encontrado")
    if tournament.status != "open":
        raise HTTPException(status_code=409, detail="Las inscripciones no están abiertas")
    if team.delegate_id != user.id:
        require_role(db, tournament.league_id, user, ["organizer"])
    if db.query(Registration).filter_by(tournament_id=tournament_id, team_id=team_id).first():
        raise HTTPException(status_code=409, detail="El equipo ya está inscripto")
    reg = Registration(tournament_id=tournament_id, team_id=team_id,
                       status="paid" if tournament.registration_fee == 0 else "pending")
    db.add(reg)
    db.commit()
    db.refresh(reg)
    return reg
