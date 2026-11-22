"""Declarative base for the withdrawal module: every table lives in the `withdrawal` schema."""

from app.platform.persistence import module_base, relationship  # noqa: F401

SCHEMA = "withdrawal"
Base = module_base(SCHEMA)
