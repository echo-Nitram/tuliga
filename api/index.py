"""Entrypoint para Vercel: expone la app FastAPI como función serverless."""
from backend.app.main import app  # noqa: F401
