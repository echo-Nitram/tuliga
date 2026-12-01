"""Database setup for SQLAlchemy models."""

from __future__ import annotations

import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import StaticPool

# SQLite database stored in the backend directory so that Alembic can manage
# migrations. The URL can be overridden via the ``DATABASE_URL`` environment
# variable. Tests are expected to provide an in-memory database
# (``sqlite:///:memory:``) through this variable.
BASE_DIR = Path(__file__).resolve().parent
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'app.db'}")
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql://" + DATABASE_URL[len("postgres://"):]

_engine_kwargs: dict = {}
if DATABASE_URL.startswith("sqlite"):
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
    if ":memory:" in DATABASE_URL:
        # Una sola conexión compartida: sin esto cada conexión ve otra DB vacía.
        _engine_kwargs["poolclass"] = StaticPool
else:
    # Serverless + pooler de Supabase: pocas conexiones y validar antes de usar.
    _engine_kwargs.update(pool_pre_ping=True, pool_size=1, max_overflow=2, pool_recycle=300)

engine = create_engine(DATABASE_URL, **_engine_kwargs)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)

Base = declarative_base()

__all__ = ["Base", "engine", "SessionLocal", "DATABASE_URL"]
