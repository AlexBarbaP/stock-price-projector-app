"""Declarative base for the taxation module: all tables live in the `taxation` schema."""

from app.platform.persistence import module_base
from app.platform.persistence import relationship as relationship

SCHEMA = "taxation"
Base = module_base(SCHEMA)
