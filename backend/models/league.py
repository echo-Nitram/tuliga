"""Modelo multi-liga: ligas, miembros con rol, equipos, torneos, etapas, inscripciones, partidos y pagos."""
from __future__ import annotations

from sqlalchemy import (
    JSON, Column, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, func,
)
from sqlalchemy.orm import relationship

from . import Base

ROLES = ("organizer", "delegate", "referee", "player")
STAGE_TYPES = ("league", "groups", "knockout")


class Profile(Base):
    """Usuario autenticado (id = ``sub`` del JWT de Supabase)."""

    __tablename__ = "profiles"

    id = Column(String(36), primary_key=True)
    email = Column(String, nullable=True)
    name = Column(String, nullable=True)


class League(Base):
    __tablename__ = "leagues"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    slug = Column(String, nullable=False, unique=True)
    owner_id = Column(String(36), ForeignKey("profiles.id"), nullable=False)
    # Cuenta MercadoPago propia de la liga (OAuth marketplace).
    mp_user_id = Column(String, nullable=True)
    mp_access_token = Column(String, nullable=True)
    fee_percent = Column(Float, nullable=False, default=5.0)
    created_at = Column(DateTime, server_default=func.now(), nullable=False)

    members = relationship("LeagueMember", cascade="all, delete-orphan", back_populates="league")
    teams = relationship("Team", cascade="all, delete-orphan", back_populates="league")
    tournaments = relationship("Tournament", cascade="all, delete-orphan", back_populates="league")


class LeagueMember(Base):
    __tablename__ = "league_members"
    __table_args__ = (UniqueConstraint("league_id", "user_id", "role"),)

    id = Column(Integer, primary_key=True)
    league_id = Column(Integer, ForeignKey("leagues.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(String(36), ForeignKey("profiles.id"), nullable=False)
    role = Column(String, nullable=False)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="SET NULL"), nullable=True)

    league = relationship("League", back_populates="members")


class Team(Base):
    __tablename__ = "teams"
    __table_args__ = (UniqueConstraint("league_id", "name"),)

    id = Column(Integer, primary_key=True, index=True)
    league_id = Column(Integer, ForeignKey("leagues.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    delegate_id = Column(String(36), ForeignKey("profiles.id"), nullable=True)

    league = relationship("League", back_populates="teams")


class Tournament(Base):
    __tablename__ = "tournaments"

    id = Column(Integer, primary_key=True, index=True)
    league_id = Column(Integer, ForeignKey("leagues.id", ondelete="CASCADE"), nullable=False)
    name = Column(String, nullable=False)
    status = Column(String, nullable=False, default="draft")  # draft|open|running|finished
    registration_fee = Column(Float, nullable=False, default=0.0)
    currency = Column(String, nullable=False, default="UYU")
    # Reglas configurables por liga: puntos, desempates, cupos, etc.
    rules = Column(JSON, nullable=False, default=dict)

    league = relationship("League", back_populates="tournaments")
    stages = relationship("Stage", cascade="all, delete-orphan", order_by="Stage.position")


class Stage(Base):
    """Etapa de un torneo. Un torneo se compone de etapas (liga, grupos, eliminación)."""

    __tablename__ = "stages"

    id = Column(Integer, primary_key=True)
    tournament_id = Column(Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False)
    position = Column(Integer, nullable=False)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)
    # p. ej. {"legs": 2, "groups": 4, "advance": 2, "third_place": true}
    config = Column(JSON, nullable=False, default=dict)


class Registration(Base):
    __tablename__ = "registrations"
    __table_args__ = (UniqueConstraint("tournament_id", "team_id"),)

    id = Column(Integer, primary_key=True)
    tournament_id = Column(Integer, ForeignKey("tournaments.id", ondelete="CASCADE"), nullable=False)
    team_id = Column(Integer, ForeignKey("teams.id", ondelete="CASCADE"), nullable=False)
    status = Column(String, nullable=False, default="pending")  # pending|paid|rejected


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True)
    registration_id = Column(Integer, ForeignKey("registrations.id", ondelete="CASCADE"), nullable=False)
    provider = Column(String, nullable=False, default="mercadopago")
    provider_payment_id = Column(String, nullable=True, unique=True)
    preference_id = Column(String, nullable=True)
    amount = Column(Float, nullable=False)
    fee = Column(Float, nullable=False, default=0.0)
    status = Column(String, nullable=False, default="pending")


class Fixture(Base):
    """Partido programado dentro de una etapa de un torneo."""

    __tablename__ = "fixtures"

    id = Column(Integer, primary_key=True)
    stage_id = Column(Integer, ForeignKey("stages.id", ondelete="CASCADE"), nullable=False)
    round = Column(Integer, nullable=False)
    home_team_id = Column(Integer, ForeignKey("teams.id"), nullable=True)
    away_team_id = Column(Integer, ForeignKey("teams.id"), nullable=True)
    scheduled_at = Column(DateTime, nullable=True)
    referee_id = Column(String(36), ForeignKey("profiles.id"), nullable=True)
    home_goals = Column(Integer, nullable=True)
    away_goals = Column(Integer, nullable=True)
    status = Column(String, nullable=False, default="scheduled")  # scheduled|finished
    group_name = Column(String, nullable=True)
    slot = Column(Integer, nullable=True)  # posición dentro de la ronda (eliminación)
    home_pens = Column(Integer, nullable=True)
    away_pens = Column(Integer, nullable=True)
