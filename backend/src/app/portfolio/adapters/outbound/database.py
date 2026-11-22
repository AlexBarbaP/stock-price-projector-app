"""Declarative base for the portfolio module: every table lives in the `portfolio` schema."""

from app.platform.persistence import module_base, relationship  # noqa: F401

SCHEMA = "portfolio"
Base = module_base(SCHEMA)
