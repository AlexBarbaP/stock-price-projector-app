"""Declarative base for the identity module: all tables live in the `identity` schema."""

from app.platform.persistence import module_base
from app.platform.persistence import relationship as relationship

SCHEMA = "identity"
Base = module_base(SCHEMA)
