"""Declarative base for the portfolio module: all tables live in the `portfolio` schema."""

from app.platform.persistence import module_base
from app.platform.persistence import relationship as relationship

SCHEMA = "portfolio"
Base = module_base(SCHEMA)
