"""Uvicorn entrypoint: `uvicorn app.main:app`."""

from app.platform.app_factory import create_app

app = create_app()
