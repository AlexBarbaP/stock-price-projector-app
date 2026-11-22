"""Declarative base for the taxation module: every table lives in the `taxation` schema."""

from app.platform.persistence import module_base, relationship  # noqa: F401

SCHEMA = "taxation"
Base = module_base(SCHEMA)
