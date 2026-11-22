"""Declarative base for the notifications module: all tables live in the `notifications` schema."""

from app.platform.persistence import module_base
from app.platform.persistence import relationship as relationship

SCHEMA = "notifications"
Base = module_base(SCHEMA)
