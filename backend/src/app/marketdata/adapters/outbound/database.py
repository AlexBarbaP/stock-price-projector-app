"""Declarative base for the marketdata module: every table lives in the `marketdata` schema."""

from app.platform.persistence import module_base, relationship  # noqa: F401

SCHEMA = "marketdata"
Base = module_base(SCHEMA)
