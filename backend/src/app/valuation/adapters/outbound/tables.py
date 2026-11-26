"""SQLAlchemy tables of the valuation module (schema `valuation`)."""

from typing import Any

from sqlalchemy import Boolean, CheckConstraint, Integer, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.valuation.adapters.outbound.database import Base


class ValuationSettingsRow(Base):
    """The one settings row; `document` holds the sections as the settings repository writes."""

    __tablename__ = "valuation_settings"
    __table_args__ = (CheckConstraint("id", name="valuation_settings_single_row"),)

    id: Mapped[bool] = mapped_column(Boolean, primary_key=True, server_default=true())
    settings_version: Mapped[int] = mapped_column(Integer)
    document: Mapped[dict[str, Any]] = mapped_column(JSONB)
