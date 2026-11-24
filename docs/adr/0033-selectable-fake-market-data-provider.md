# 0033. Selectable fake market data provider for e2e

- **Status:** accepted
- **Date:** 2026-11-24

## Context

The gate stack (`make gate`) runs offline and must not call Yahoo Finance. A Wallet journey needs a tracked Symbol with a price, and `create_production_app` always wired the Yahoo adapter ([ADR 0031](0031-yahoo-finance-adapter-and-recorded-responses.md)). Mocking API routes or seeding the database would skip the real add-Symbol path. `scripts/gate.sh` is off-limits to task agents, but Compose interpolates the caller's shell environment.

## Decision

A setting `MARKET_DATA_PROVIDER` (`yahoo` or `fake`, default `yahoo`) picks the `MarketDataProvider` in `create_production_app`. `fake` is `FakeMarketDataProvider` (`marketdata/adapters/outbound/fake_provider.py`): one fake EUR listing (`ZZTEST000004`, `FAKE.DE`, "Fake World Fund") with a flat price of 100.0000, built on the Clock port, no network. It holds fake identifiers only. `compose.yaml` passes the variable to the api service. Tests still build `create_app` directly and pass their own provider.

## Consequences

- The e2e journey exercises the real add-Symbol, quote and holdings path offline.
- `scripts/gate.sh` does not set the variable yet, so the Wallet journey skips under a plain `make gate`. Run `MARKET_DATA_PROVIDER=fake make gate`, or the owner adds it to the script.
- A production `.env` must never set `fake`; the default is `yahoo`.
