"""SQLAlchemy tables of the valuation module (schema `valuation`)."""

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, Date, Integer, String, Uuid, true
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


class ProjectionCacheRow(Base):
    """One cached model result; the primary key is the cache key (ADR: no eviction)."""

    __tablename__ = "projection_cache"

    symbol_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    model: Mapped[str] = mapped_column(String, primary_key=True)
    analysis_period: Mapped[str] = mapped_column(String, primary_key=True)
    sell_window: Mapped[str] = mapped_column(String, primary_key=True)
    parameters_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    last_price_date: Mapped[date] = mapped_column(Date, primary_key=True)
    result_version: Mapped[int] = mapped_column(Integer, primary_key=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)


class LabelBoardRow(Base):
    """One entry of the label board: a Symbol's label and score for the 1-month window."""

    __tablename__ = "label_board"

    symbol_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    label: Mapped[str] = mapped_column(String)
    score: Mapped[int] = mapped_column(Integer)
    period: Mapped[str] = mapped_column(String)
    last_price_date: Mapped[date] = mapped_column(Date)


class LabelAnnouncementRow(Base):
    """A Symbol's announced label (spec 12): the label last told to the owner and its price
    date. Kept apart from the label board, so a dropped board entry keeps it."""

    __tablename__ = "label_announcement"

    symbol_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    announced_label: Mapped[str] = mapped_column(String)
    last_price_date: Mapped[date] = mapped_column(Date)
