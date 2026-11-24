# 17 Wallet e2e journey (cleanup)

Leftover 17 (no Playwright Wallet journey in `frontend/e2e/`).

## Acceptance criteria

- A Playwright journey in `frontend/e2e/` against the gate's Compose stack: register/log in, add a tracked Symbol with fake data (no real ISINs; the market data provider is not available — seed or use a test-only path the app already supports, never the network), record a buy and a sell, see the holdings row and totals, edit a transaction, try an oversell and see the refusal, delete a transaction, and see the Dashboard value tile.
- Runs green under `make gate` (the queue's check does not run e2e; run `make gate` locally only if the orchestrator asks — otherwise make sure `pnpm --dir frontend exec playwright test --list` lists it and the spec type-checks).
- No new dependency.
