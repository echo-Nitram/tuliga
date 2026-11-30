"""Generación de fixtures, carga de resultados, tabla de posiciones y asignación de árbitros."""
from __future__ import annotations

import datetime as dt
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from ..core.auth import CurrentUser, get_current_user, get_db, require_role
from ..models.league import Fixture, LeagueMember, Registration, Stage, Tournament
from ..services.scheduling import knockout_bracket, league_rounds, split_groups
from ..services.standings import build_standings

router = APIRouter(tags=["competition"])

ALL_ROLES = ["organizer", "delegate", "referee", "player"]


def _ctx(db: Session, stage_id: int) -> tuple[Stage, Tournament]:
    stage = db.get(Stage, stage_id)
    if not stage:
        raise HTTPException(status_code=404, detail="Etapa no encontrada")
    return stage, db.get(Tournament, stage.tournament_id)


def _fixture_ctx(db: Session, fixture_id: int) -> tuple[Fixture, Stage, Tournament]:
    fx = db.get(Fixture, fixture_id)
    if not fx:
        raise HTTPException(status_code=404, detail="Partido no encontrado")
    stage, tournament = _ctx(db, fx.stage_id)
    return fx, stage, tournament


class FixtureOut(BaseModel):
    id: int
    stage_id: int
    round: int
    home_team_id: Optional[int] = None
    away_team_id: Optional[int] = None
    scheduled_at: Optional[dt.datetime] = None
    referee_id: Optional[str] = None
    home_goals: Optional[int] = None
    away_goals: Optional[int] = None
    home_pens: Optional[int] = None
    away_pens: Optional[int] = None
    status: str
    group_name: Optional[str] = None
    slot: Optional[int] = None
    model_config = ConfigDict(from_attributes=True)


class GenerateIn(BaseModel):
    team_ids: Optional[List[int]] = None


def _paid_team_ids(db: Session, tournament_id: int) -> List[int]:
    regs = (
        db.query(Registration)
        .filter(Registration.tournament_id == tournament_id, Registration.status == "paid")
        .order_by(Registration.id)
        .all()
    )
    return [r.team_id for r in regs]


def _results(fixtures: List[Fixture]) -> List[dict]:
    return [
        {"home": f.home_team_id, "away": f.away_team_id, "home_goals": f.home_goals, "away_goals": f.away_goals}
        for f in fixtures if f.status == "finished" and f.home_goals is not None
    ]


def _standings_for_stage(db: Session, stage: Stage, tournament: Tournament):
    fixtures = db.query(Fixture).filter(Fixture.stage_id == stage.id).all()
    groups: Dict[str, List[Fixture]] = {}
    for f in fixtures:
        groups.setdefault(f.group_name or "-", []).append(f)
    out = {}
    for name, fxs in sorted(groups.items()):
        teams = {t for f in fxs for t in (f.home_team_id, f.away_team_id) if t}
        out[name] = build_standings(teams, _results(fxs), tournament.rules)
    return out


def _qualified(db: Session, stage: Stage, tournament: Tournament) -> List[int]:
    prev = (
        db.query(Stage)
        .filter(Stage.tournament_id == tournament.id, Stage.position == stage.position - 1)
        .first()
    )
    if not prev or prev.type == "knockout":
        raise HTTPException(status_code=422, detail="Indicá team_ids: no hay etapa previa de la que clasificar")
    tables = _standings_for_stage(db, prev, tournament)
    advance = int(prev.config.get("advance", 0)) or None
    picked = []
    for table in tables.values():
        for row in (table[:advance] if advance else table):
            picked.append(row)
    picked.sort(key=lambda r: (r["position"], -r["points"], -r["goal_difference"], -r["goals_for"]))
    return [r["team_id"] for r in picked]


@router.post("/stages/{stage_id}/generate", response_model=List[FixtureOut])
def generate(stage_id: int, payload: GenerateIn | None = None,
             user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    stage, tournament = _ctx(db, stage_id)
    require_role(db, tournament.league_id, user, ["organizer"])
    if db.query(Fixture).filter(Fixture.stage_id == stage.id).first():
        raise HTTPException(status_code=409, detail="La etapa ya tiene partidos generados")

    team_ids = (payload.team_ids if payload and payload.team_ids else None)
    if team_ids is None:
        team_ids = _paid_team_ids(db, tournament.id) if stage.position == 1 else _qualified(db, stage, tournament)
    if len(team_ids) < 2:
        raise HTTPException(status_code=422, detail="Se necesitan al menos 2 equipos")

    created: List[Fixture] = []
    cfg = stage.config or {}
    if stage.type == "league":
        for r, matches in enumerate(league_rounds(team_ids, int(cfg.get("legs", 1))), 1):
            for h, a in matches:
                created.append(Fixture(stage_id=stage.id, round=r, home_team_id=h, away_team_id=a))
    elif stage.type == "groups":
        try:
            buckets = split_groups(team_ids, int(cfg.get("groups", 2)))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc))
        for gi, members in enumerate(buckets):
            label = chr(ord("A") + gi)
            for r, matches in enumerate(league_rounds(members, int(cfg.get("legs", 1))), 1):
                for h, a in matches:
                    created.append(Fixture(stage_id=stage.id, round=r, home_team_id=h, away_team_id=a,
                                           group_name=label))
    else:  # knockout
        for r, matches in enumerate(knockout_bracket(team_ids), 1):
            for slot, (h, a) in enumerate(matches):
                created.append(Fixture(stage_id=stage.id, round=r, home_team_id=h, away_team_id=a, slot=slot))
        db.add_all(created)
        db.flush()
        for fx in [f for f in created if f.round == 1]:
            if (fx.home_team_id is None) != (fx.away_team_id is None):
                fx.status = "bye"
                _advance(db, fx, fx.home_team_id or fx.away_team_id)
    if stage.type != "knockout":
        db.add_all(created)
    if tournament.status in ("draft", "open"):
        tournament.status = "running"
    db.commit()
    return db.query(Fixture).filter(Fixture.stage_id == stage.id).order_by(Fixture.round, Fixture.id).all()


def _advance(db: Session, fx: Fixture, winner: int) -> None:
    nxt = (
        db.query(Fixture)
        .filter(Fixture.stage_id == fx.stage_id, Fixture.round == fx.round + 1, Fixture.slot == fx.slot // 2)
        .first()
    )
    if nxt:
        if fx.slot % 2 == 0:
            nxt.home_team_id = winner
        else:
            nxt.away_team_id = winner


@router.get("/stages/{stage_id}/fixtures", response_model=List[FixtureOut])
def list_fixtures(stage_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    _, tournament = _ctx(db, stage_id)
    require_role(db, tournament.league_id, user, ALL_ROLES)
    return db.query(Fixture).filter(Fixture.stage_id == stage_id).order_by(Fixture.round, Fixture.id).all()


class ResultIn(BaseModel):
    home_goals: int = Field(ge=0, le=99)
    away_goals: int = Field(ge=0, le=99)
    home_pens: Optional[int] = Field(default=None, ge=0, le=99)
    away_pens: Optional[int] = Field(default=None, ge=0, le=99)


@router.put("/fixtures/{fixture_id}/result", response_model=FixtureOut)
def set_result(fixture_id: int, payload: ResultIn, user: CurrentUser = Depends(get_current_user),
               db: Session = Depends(get_db)):
    fx, stage, tournament = _fixture_ctx(db, fixture_id)
    if fx.referee_id != user.id:
        require_role(db, tournament.league_id, user, ["organizer"])
    if fx.home_team_id is None or fx.away_team_id is None:
        raise HTTPException(status_code=409, detail="El partido todavía no tiene los dos equipos definidos")
    if fx.status == "bye":
        raise HTTPException(status_code=409, detail="Partido libre (bye)")
    winner = None
    if stage.type == "knockout":
        if payload.home_goals != payload.away_goals:
            winner = fx.home_team_id if payload.home_goals > payload.away_goals else fx.away_team_id
        elif payload.home_pens is not None and payload.away_pens is not None \
                and payload.home_pens != payload.away_pens:
            winner = fx.home_team_id if payload.home_pens > payload.away_pens else fx.away_team_id
        else:
            raise HTTPException(status_code=422, detail="En eliminación no puede haber empate: cargá los penales")
    fx.home_goals, fx.away_goals = payload.home_goals, payload.away_goals
    fx.home_pens, fx.away_pens = payload.home_pens, payload.away_pens
    fx.status = "finished"
    if winner is not None:
        _advance(db, fx, winner)
    db.commit()
    db.refresh(fx)
    return fx


class RefereeIn(BaseModel):
    referee_id: str


@router.put("/fixtures/{fixture_id}/referee", response_model=FixtureOut)
def assign_referee(fixture_id: int, payload: RefereeIn, user: CurrentUser = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    fx, _, tournament = _fixture_ctx(db, fixture_id)
    require_role(db, tournament.league_id, user, ["organizer"])
    is_ref = db.query(LeagueMember).filter_by(
        league_id=tournament.league_id, user_id=payload.referee_id, role="referee").first()
    if not is_ref:
        raise HTTPException(status_code=422, detail="Ese usuario no es árbitro de la liga")
    fx.referee_id = payload.referee_id
    db.commit()
    db.refresh(fx)
    return fx


class ScheduleIn(BaseModel):
    scheduled_at: dt.datetime


@router.put("/fixtures/{fixture_id}/schedule", response_model=FixtureOut)
def schedule(fixture_id: int, payload: ScheduleIn, user: CurrentUser = Depends(get_current_user),
             db: Session = Depends(get_db)):
    fx, _, tournament = _fixture_ctx(db, fixture_id)
    require_role(db, tournament.league_id, user, ["organizer"])
    fx.scheduled_at = payload.scheduled_at
    db.commit()
    db.refresh(fx)
    return fx


@router.get("/stages/{stage_id}/standings")
def standings(stage_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    stage, tournament = _ctx(db, stage_id)
    require_role(db, tournament.league_id, user, ALL_ROLES)
    if stage.type == "knockout":
        raise HTTPException(status_code=422, detail="Las etapas de eliminación no tienen tabla")
    return _standings_for_stage(db, stage, tournament)


@router.patch("/registrations/{registration_id}/mark-paid")
def mark_paid(registration_id: int, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)):
    """Pago en efectivo o transferencia: el organizador confirma manualmente."""
    reg = db.get(Registration, registration_id)
    if not reg:
        raise HTTPException(status_code=404, detail="Inscripción no encontrada")
    tournament = db.get(Tournament, reg.tournament_id)
    require_role(db, tournament.league_id, user, ["organizer"])
    reg.status = "paid"
    db.commit()
    return {"id": reg.id, "status": reg.status}
