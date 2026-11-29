"""SQLAlchemy `ImportRepository` on the caller's session. Never commits.

Rows are stored as JSONB with every decimal as a string, so no value passes through a float.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.portfolio.adapters.outbound.tables import ImportTable
from app.portfolio.domain.imports import (
    IgnoredRow,
    Import,
    ImportFormat,
    ParsedProduct,
    ParsedRow,
    RowError,
    RowKind,
)
from app.portfolio.domain.transaction import TransactionSource
from app.shared_kernel.currency import Currency
from app.shared_kernel.isin import ISIN
from app.shared_kernel.money import Money


def _money_out(m: Money | None) -> dict[str, str] | None:
    return None if m is None else {"amount": str(m.amount), "currency": m.currency.code}


def _money_in(d: dict[str, str] | None) -> Money | None:
    return None if d is None else Money(Decimal(d["amount"]), Currency(d["currency"]))


def _money_required(d: dict[str, str]) -> Money:
    return Money(Decimal(d["amount"]), Currency(d["currency"]))


def _row_out(r: ParsedRow) -> dict[str, Any]:
    product = None
    if r.product is not None:
        p = r.product
        product = {
            "name": p.name,
            "isin": p.isin.value,
            "exchange_code": p.exchange_code,
            "currency": p.currency.code,
        }
    return {
        "kind": r.kind.value,
        "trade_date": r.trade_date.isoformat(),
        "product": product,
        "quantity": None if r.quantity is None else str(r.quantity),
        "price": _money_out(r.price),
        "amount": _money_out(r.amount),
        "fees": _money_out(r.fees),
        "fingerprint": r.fingerprint,
        "source": r.source.value,
        "line": r.line,
    }


def _row_in(d: dict[str, Any]) -> ParsedRow:
    p = d["product"]
    return ParsedRow(
        kind=RowKind(d["kind"]),
        trade_date=date.fromisoformat(d["trade_date"]),
        product=None
        if p is None
        else ParsedProduct(p["name"], ISIN(p["isin"]), p["exchange_code"], Currency(p["currency"])),
        quantity=None if d["quantity"] is None else Decimal(d["quantity"]),
        price=_money_in(d["price"]),
        amount=_money_required(d["amount"]),
        fees=_money_required(d["fees"]),
        fingerprint=d["fingerprint"],
        source=TransactionSource(d["source"]),
        line=d["line"],
    )


class SqlImportRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, imp: Import) -> None:
        self._session.add(
            ImportTable(
                id=imp.import_id,
                format=imp.format.value,
                created_at=imp.created_at,
                expires_at=imp.expires_at,
                rows=[_row_out(r) for r in imp.rows],
                ignored=[{"line": i.line, "reason": i.reason} for i in imp.ignored],
                errors=[{"line": e.line, "reason": e.reason, "raw": e.raw} for e in imp.errors],
            )
        )
        await self._session.flush()

    async def get(self, import_id: UUID) -> Import | None:
        row = (
            await self._session.execute(select(ImportTable).where(ImportTable.id == import_id))
        ).scalar_one_or_none()
        if row is None:
            return None
        return Import(
            import_id=row.id,
            format=ImportFormat(row.format),
            rows=tuple(_row_in(r) for r in row.rows),
            ignored=tuple(IgnoredRow(i["line"], i["reason"]) for i in row.ignored),
            errors=tuple(RowError(e["line"], e["reason"], e.get("raw")) for e in row.errors),
            created_at=row.created_at,
            expires_at=row.expires_at,
        )

    async def delete(self, import_id: UUID) -> None:
        await self._session.execute(delete(ImportTable).where(ImportTable.id == import_id))

    async def delete_expired(self, now: datetime) -> None:
        await self._session.execute(delete(ImportTable).where(ImportTable.expires_at <= now))
