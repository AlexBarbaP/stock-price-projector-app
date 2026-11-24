# 14 Portfolio backend tidy-up (cleanup)

Leftovers 2, 4, 5, 6, 9, 10, 12 from `python3 scripts/backlog_report.py leftovers 04`. Reviews in `.backlog/04/reviews/`.

## Acceptance criteria

- Quantities above 6 dp and prices above 4 dp are handled consistently at the boundary (rounded half-even before the domain sees them, as stored), with a test.
- One `TransactionRow` name per concept (rename the table class or the result type); the list result's `symbol_id` is a `SymbolId`; the list API model maps fields explicitly rather than `cls(**asdict(row))`.
- Problem mapping in `portfolio/adapters/inbound/http.py` lives in one helper used by every route.
- A no-op edit (nothing changed) does not bump the version or publish `TransactionEdited`; test it.
- Holdings percentages round through `app.shared_kernel.rounding`; the extra `price` field on the holding row is recorded as a decision.
- Portfolio's outbound ports use portfolio-owned types, not marketdata DTOs (adapters translate).
- `SqlPortfolioApi`'s `on_commit` is required; the contract test's net-invested line derives its value; `GetHoldings` wiring is built in one place.
- `InvalidTransactionError` docstring says "the Transaction attribute at fault".
- `make check` passes; doc step updates the code-area map if file roles change.
