"""Endpoints de lectura y estado que necesita el frontend."""
from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from ..core.auth import CurrentUser, get_current_user, get_db, require_role
from ..models.league import League, LeagueMember, Registration, Team, Tournament

router = APIRouter(tags=["views"])
ALL_ROLES = ["organizer", "delegate", "referee", "player"]
STATUSES = ("draft", "open", "running", "finished")


@router.get("/me")
def me(user: CurrentUser = Depends(get_current_user)):
    return {"id": user.id, "email": user.email}


@router.get("/leagues/{league_id}")
def league_detail(league_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    require_role(db, league_id, user, ALL_ROLES)
    league = db.get(League, league_id)
    roles = [m.role for m in db.query(LeagueMember).filter_by(league_id=league_id, user_id=user.id)]
    return {
        "id": league.id, "name": league.name, "slug": league.slug, "roles": roles,
        "mp_connected": bool(league.mp_access_token), "fee_percent": league.fee_percent,
    }


class StageOut(BaseModel):
    id: int
    position: int
    name: str
    type: str
    config: dict
    model_config = ConfigDict(from_attributes=True)


class TournamentSummary(BaseModel):
    id: int
    league_id: int
    name: str
    status: str
    registration_fee: float
    currency: str
    model_config = ConfigDict(from_attributes=True)


class RegistrationView(BaseModel):
    id: int
    team_id: int
    team_name: str
    delegate_id: Optional[str] = None
    status: str


class TournamentDetail(TournamentSummary):
    rules: dict
    stages: List[StageOut]
    registrations: List[RegistrationView]


@router.get("/leagues/{league_id}/tournaments", response_model=List[TournamentSummary])
def list_tournaments(league_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    require_role(db, league_id, user, ALL_ROLES)
    return db.query(Tournament).filter_by(league_id=league_id).order_by(Tournament.id.desc()).all()


@router.get("/tournaments/{tournament_id}", response_model=TournamentDetail)
def tournament_detail(tournament_id: int, user: CurrentUser = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    t = db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Torneo no encontrado")
    require_role(db, t.league_id, user, ALL_ROLES)
    rows = (
        db.query(Registration, Team).join(Team, Team.id == Registration.team_id)
        .filter(Registration.tournament_id == t.id).order_by(Registration.id).all()
    )
    return TournamentDetail(
        id=t.id, league_id=t.league_id, name=t.name, status=t.status, registration_fee=t.registration_fee,
        currency=t.currency, rules=t.rules or {},
        stages=[StageOut.model_validate(s) for s in t.stages],
        registrations=[RegistrationView(id=r.id, team_id=tm.id, team_name=tm.name, delegate_id=tm.delegate_id,
                                        status=r.status) for r, tm in rows],
    )


class StatusIn(BaseModel):
    status: str


@router.patch("/tournaments/{tournament_id}/status", response_model=TournamentSummary)
def set_status(tournament_id: int, payload: StatusIn, user: CurrentUser = Depends(get_current_user),
               db: Session = Depends(get_db)):
    t = db.get(Tournament, tournament_id)
    if not t:
        raise HTTPException(status_code=404, detail="Torneo no encontrado")
    require_role(db, t.league_id, user, ["organizer"])
    if payload.status not in STATUSES:
        raise HTTPException(status_code=422, detail="Estado inválido")
    t.status = payload.status
    db.commit()
    db.refresh(t)
    return t
