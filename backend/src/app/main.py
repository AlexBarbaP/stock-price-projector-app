"""Uvicorn entrypoint: `uvicorn app.main:app`."""

from app.platform.app_factory import create_production_app

app = create_production_app()
