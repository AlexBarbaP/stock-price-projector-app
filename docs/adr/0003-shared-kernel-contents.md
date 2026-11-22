# 0003. Shared kernel contents

- **Status:** accepted
- **Date:** 2026-11-22

## Context

Modules must not import each other (ADR 0001), yet every module handles money, currencies, ISINs, symbols, date ranges and time. Duplicating these invites drift; a large shared package becomes a hidden coupling point. Architecture PRD A9 limits the kernel to a short list and A10 requires exact money. Spec 00a, Grill Decisions 1 and 2.

## Decision

The shared kernel (`backend/src/app/shared_kernel/`) is pure Python, stdlib only: no FastAPI, SQLAlchemy, Pydantic, I/O, system clock or randomness. It holds exactly: **Money**, **Currency**, **ISIN**, **SymbolId**, **DateRange** and the **Clock** port, plus the domain errors they raise and the rounding policy functions (ADR 0004), which are policy for Money. Adding anything else needs an ADR.

All types are frozen, slotted dataclasses that validate in `__post_init__` and raise `InvalidValueError` (or `CurrencyMismatchError`), both subclasses of `DomainError`. Money takes Decimal, int or str and rejects float and bool with `TypeError`; it only adds, subtracts and compares within one currency, and multiplies by a Decimal or int scalar. Currency is validated against an embedded list of active ISO 4217 codes. ISIN checks shape and the Luhn check digit over the letter-expanded digits.

**SymbolId** wraps a UUID. A Symbol is an exchange listing (ISIN + exchange + ticker, see glossary), and those attributes can change or be corrected (ticker renames, exchange changes), so the identity other aggregates reference must not be derived from them (aggregates reference each other by ID only). The attributes live in the marketdata module; the kernel only carries the opaque, validated identifier.

The **ID generator** is an application-level port (`app.ports.ids.IdGenerator`, in the cross-cutting application ports package `app/ports/`, outside infrastructure and not part of the kernel; adapters live in `app.platform.ids`); its production adapter produces UUIDv7 via the stdlib `uuid.uuid7()`, with a deterministic sequential fake for tests. The Clock port lives in the kernel; its system and fixed adapters are in `app.platform.clock`.

## Consequences

- Domain code stays free of framework, clock and randomness; tests inject `FixedClock` and `SequentialIdGenerator`.
- Modules share one definition of money and identifiers, at the price of a small, deliberately frozen coupling surface.
- A SymbolId says nothing by itself; resolving it to ISIN, exchange and ticker is a marketdata query.
- Persistence adapters map these types to columns (NUMERIC, CHAR(3), UUID); that mapping is not the kernel's concern.
