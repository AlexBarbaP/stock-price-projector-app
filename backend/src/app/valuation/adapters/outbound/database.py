"""Declarative base for the valuation module: every table lives in the `valuation` schema."""

from app.platform.persistence import module_base, relationship  # noqa: F401

SCHEMA = "valuation"
Base = module_base(SCHEMA)
