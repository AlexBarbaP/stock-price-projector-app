"""Declarative base for the valuation module: all tables live in the `valuation` schema."""

from app.platform.persistence import module_base
from app.platform.persistence import relationship as relationship

SCHEMA = "valuation"
Base = module_base(SCHEMA)
