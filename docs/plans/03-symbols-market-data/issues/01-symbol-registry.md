# 01: Symbol aggregate, add/list/get/remove, provider port, published interface skeleton

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** The first tracer bullet through `marketdata`: the `Symbol` aggregate with the EUR rule and backfill state, the `MarketDataProvider` outbound port (all four methods declared; only `resolve` is used here), `SymbolRepository` with its Postgres adapter, the `symbol` table and the module's outbox (02's helper from `app.platform.events`) in one additive migration, use cases `AddSymbol` (re-resolves the listing at the provider, stores it with backfill state `pending`, publishes `SymbolAdded`), `ListSymbols`, `GetSymbol`, `RemoveSymbol` (unrestricted here, publishes `SymbolRemoved`), the endpoints `POST /symbols`, `GET /symbols` (cursor page), `GET /symbols/{id}`, `DELETE /symbols/{id}`, and `MarketdataApi.symbol_summaries`. A fake provider lives in `backend/tests/marketdata/fakes.py`; the HTTP adapter gets the provider from a dependency that tests override. No real provider adapter yet (ticket 03).

**Blocked by:** None

**Status:** open

- [ ] `Symbol` rejects a non-EUR currency with `NonEurListingError` and the reason "Only EUR listings can be added" (unit test, use-case seam with a fake provider returning a USD listing).
- [ ] Adding the same listing (ISIN + exchange + ticker) twice is a 409 problem; the unique constraint backs the use-case check.
- [ ] `AddSymbol` writes the Symbol and `SymbolAdded` in one transaction through 02's `EventPublisher` (`app/ports/events.py`); a rolled-back add leaves no outbox row (real Postgres).
- [ ] `RemoveSymbol` deletes the Symbol and publishes `SymbolRemoved`; later tickets extend it to delete stored prices and the quote.
- [ ] `GET /symbols` is cursor-paginated with the platform maximum page size and runs a constant number of queries (N+1 detector).
- [ ] `MarketdataApi.added_symbol_ids()` returns every added Symbol's ID in one query.
- [ ] `MarketdataApi.symbol_summaries` returns `SymbolSummary` for known IDs in one query; unknown IDs are absent.
- [ ] Domain imports no framework or I/O; architecture tests pass. IDs come from the ID generator port, time from the Clock.
- [ ] API tests (real Postgres, fake provider): add EUR → 201; add non-EUR → 422 problem with the reason; duplicate → 409; get, list, delete; 401 without a session (01's every-endpoint test).
- [ ] Test ISINs pass the shared-kernel check digit and are clearly fake (no real holdings).
- [ ] `make codegen` run and the diff committed.
- [ ] Doc-writer: glossary entry Symbol refined (backfill state, listing), `docs/manual/` and `code-area-map.md` updated for the `marketdata` module.
