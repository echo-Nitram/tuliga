"""Test utilities.

By default tests run against an in-memory SQLite database. This is achieved by
setting the ``DATABASE_URL`` environment variable before importing the models
module.
"""

import os
from pathlib import Path

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from backend.models import DATABASE_URL, engine  # noqa: E402


def run_migrations() -> None:
    """Apply Alembic migrations from a clean state for tests."""
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", DATABASE_URL)
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
        command.upgrade(config, "head")


__all__ = ["run_migrations"]
