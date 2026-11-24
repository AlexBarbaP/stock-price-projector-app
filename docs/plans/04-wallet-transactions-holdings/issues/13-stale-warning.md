# 13 M2 fix-forward: stale price warning on Wallet and Dashboard tile

Milestone review M2 MUST-FIX (`.backlog/04/reviews/M2.md`); ticket 11's stale-state criterion and D02's stale-data badge frame. Plus two OPTIONAL D00/D05 consistency items.

## Acceptance criteria

- `useRefreshQuotesOnOpen` returns the batch refresh answer (`POST /symbols/quotes/refresh` sends `stale` per Symbol). The Wallet's DataAgeBadge and the Dashboard "Portfolio value" tile pass `stale` true when any held Symbol came back stale; no other client-side computation. (Alternative if cleaner: add `stale` to `GET /holdings` server-side and use it — choose one and record it.)
- Vitest: each screen renders the stale warning from mocked API data (refresh answer with one stale Symbol) and not when none is stale.
- Gains (unrealized € and %) show a leading `+` for positive values per D00, via a formatter in `frontend/src/lib/format.ts` (formatting only, sign from the API value).
- The form's oversell message includes the date like the delete dialog ("You hold … shares on …; you can't sell …"), built from the structured fields.
- `make check` passes.
