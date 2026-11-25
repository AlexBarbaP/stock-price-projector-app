# 07 Box 3 estimate carries Symbol names and the first year (M1 fix-forward)

Source: milestone review `.backlog/07/reviews/M1.md`, item B2. The Box 3 view (07-05) needs both and no endpoint gives them.

## Acceptance criteria

- Each line of `GET /api/v1/box3/estimates/{year}` carries the Symbol's name and ticker. They come from one `MarketdataApi.symbol_summaries` call per request, read through a taxation port, never per line. The N+1 test stays at one call.
- The response, or a small dedicated endpoint (choose one and record the decision), exposes `first_year`: the year of the earliest holding movement, or null when there is none. It comes from one `min()` query.
- `is_estimate` is required in the schema, so the TypeScript type is `is_estimate: true` (closes leftover 03-r1 #3).
- `make codegen` output is committed. `make check` is green.
