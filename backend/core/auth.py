"""Verificación de JWT de Supabase y control de roles por liga.

Soporta secreto HS256 (``SUPABASE_JWT_SECRET``) o claves asimétricas vía JWKS
(``SUPABASE_URL``). Los roles NO viajan en el token: se leen de ``league_members``.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Iterable

import jwt
from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from ..models import SessionLocal
from ..models.league import LeagueMember, Profile


@dataclass
class CurrentUser:
    id: str
    email: str | None = None


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _decode(token: str) -> dict:
    secret = os.getenv("SUPABASE_JWT_SECRET")
    try:
        if secret:
            return jwt.decode(token, secret, algorithms=["HS256"], audience="authenticated")
        base = os.getenv("SUPABASE_URL")
        if not base:
            raise HTTPException(status_code=500, detail="Auth no configurada")
        jwks = jwt.PyJWKClient(f"{base.rstrip('/')}/auth/v1/.well-known/jwks.json")
        key = jwks.get_signing_key_from_jwt(token).key
        return jwt.decode(token, key, algorithms=["RS256", "ES256"], audience="authenticated")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Token inválido")


def get_current_user(
    authorization: str | None = Header(default=None), db: Session = Depends(get_db)
) -> CurrentUser:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Falta el token")
    claims = _decode(authorization.split(" ", 1)[1])
    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Token inválido")
    if not db.get(Profile, user_id):
        db.add(Profile(id=user_id, email=claims.get("email")))
        db.commit()
    return CurrentUser(id=user_id, email=claims.get("email"))


def require_role(db: Session, league_id: int, user: CurrentUser, roles: Iterable[str]) -> LeagueMember:
    member = (
        db.query(LeagueMember)
        .filter(
            LeagueMember.league_id == league_id,
            LeagueMember.user_id == user.id,
            LeagueMember.role.in_(list(roles)),
        )
        .first()
    )
    if not member:
        raise HTTPException(status_code=403, detail="Sin permisos en esta liga")
    return member
