# 11 Box 3 e2e journey (cleanup)

Leftover n18 in `.backlog/07/leftovers.jsonl`.

## Acceptance criteria

- A Playwright journey in `frontend/e2e/`, written on the Wallet journey's pattern (fake provider, fake data only):
  1. log in;
  2. add the fake Symbol and record a buy dated last year;
  3. enter synthetic Box 3 rates for this year in Settings;
  4. open Box 3 from the Wallet and see the value on 1 January and the estimated tax;
  5. edit the transaction and see the figures update.
- It passes with `MARKET_DATA_PROVIDER=fake make gate` in the worktree, and `make check` is green.
