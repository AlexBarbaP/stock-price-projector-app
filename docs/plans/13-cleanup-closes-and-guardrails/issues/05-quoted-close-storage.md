# 05: Quoted closes stored, published and re-fetched at start

**Spec:** docs/specs/13-cleanup-closes-and-guardrails.md (Grill Decisions override the body)
**Plan:** docs/plans/13-cleanup-closes-and-guardrails/plan.md (Contracts are binding)

**What to build:** ADR 0055, and spec decisions 1 to 3.

- **Storage.** An additive migration in `marketdata` adds a nullable Quoted close (4 dp) to the daily price row. Nothing existing is rewritten.
- **Adapter.** The provider adapter reads both closes from the daily response.
  - The Quoted close is the unadjusted close of that day. Pence listings are divided by 100 for both closes, and both are rounded at price precision.
  - Writing a day stores both, so the upsert sets both on conflict.
- **Published interface.** `quoted_close_series` and `quoted_close_series_batch`, as in the plan Contracts. A day without a Quoted close is left out of the series.
- **Re-fetch at start.**
  - The backfill machinery finds Symbols with stored days lacking a Quoted close, and re-fetches their history to fill them.
  - It is idempotent, and is reported the way a backfill is (state, failure event).
  - It uses only the existing provider host. Adjusted closes may be refreshed by the same write; that is acceptable.
- Glossary terms Adjusted close and Quoted close are used as written.

**Blocked by:** —

**Status:** open

- [ ] Recorded-cassette test: daily history maps both closes, and the existing cassette already holds them. If a re-recording is needed, use the existing cassette tooling.
- [ ] A Symbol with only adjusted rows gets Quoted closes after the start-up re-fetch. Running it again changes nothing.
- [ ] The adjusted functions return exactly what they did before (existing tests unchanged)
- [ ] The batch read runs under `query_budget()`
- [ ] The migration is additive, in marketdata's own Alembic environment
- [ ] Doc-writer: manual note on the re-fetch after upgrade; context map unchanged unless events change
