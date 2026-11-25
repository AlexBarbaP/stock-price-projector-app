# 15 M2 fix-forward: search state after remove, reusable badge and formatters

Milestone review M2 (`.backlog/03/reviews/M2.md`): MUST-FIX P1, plus OPTIONAL S1, S2, P4 taken now because spec 04 reuses these parts.

## Acceptance criteria

- **P1:** after removing a Symbol, its search result offers Add again without leaving the page. `SymbolSearch` drops its local `added` state and relies on `listing.symbol_id`; `invalidateSymbols` also invalidates the `searchSymbols` queries and is called after add and remove. Vitest: add, remove, then Add is enabled again.
- **S1:** `DataAgeBadge` takes a `live` prop (default off); only a live badge has `role="status"`. The Symbols table rows don't use live badges.
- **S2:** `frontend/src/lib/format.ts` gains `formatMoney` (nl-NL, 2 dp, EUR) and `formatDate` (nl-NL, date only, Europe/Amsterdam), with tests.
- **P4:** the Market data settings section heading reads "Market data" (D02).
- Doc step: `docs/manual/code-area-map.md` no longer says "UI is ticket 10"; the shared formatters row lists the new functions.
- `make check` passes.
