"""Declarative base for the notifications module: every table lives in the `notifications` schema."""

from app.platform.persistence import module_base, relationship  # noqa: F401

SCHEMA = "notifications"
Base = module_base(SCHEMA)
