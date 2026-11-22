"""Declarative base for the identity module: every table lives in the `identity` schema."""

from app.platform.persistence import module_base, relationship  # noqa: F401

SCHEMA = "identity"
Base = module_base(SCHEMA)
