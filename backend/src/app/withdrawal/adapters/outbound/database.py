"""Declarative base for the withdrawal module: all tables live in the `withdrawal` schema."""

from app.platform.persistence import module_base
from app.platform.persistence import relationship as relationship

SCHEMA = "withdrawal"
Base = module_base(SCHEMA)
