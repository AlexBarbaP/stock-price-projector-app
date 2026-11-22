"""Declarative base for the marketdata module: all tables live in the `marketdata` schema."""

from app.platform.persistence import module_base
from app.platform.persistence import relationship as relationship

SCHEMA = "marketdata"
Base = module_base(SCHEMA)
