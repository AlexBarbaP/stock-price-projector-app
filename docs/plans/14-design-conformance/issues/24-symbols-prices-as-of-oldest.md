# 24: Symbols list prices_as_of is the oldest price time

**Spec:** docs/specs/14-design-conformance.md
**Plan:** docs/plans/14-design-conformance/plan.md
**Finding:** .backlog/14/reviews/M3.md, M3-1 (in the main checkout)

**What to build:** `GET /api/v1/symbols` `prices_as_of` means the same as the Holdings and Plan `prices_as_of` and the shared DataAgeBadge's stale text: the **oldest** last-price time across the added Symbols (null when none has a price). Today it is the newest, so one stale listing among fresh ones shows a fresh date in the Symbols header while the Dashboard shows the stale one.

- Use the oldest instead of the newest in `ListSymbols`, update its docstring, the API test, `make codegen`.
- Glossary: add the term for the list-level Prices as of (oldest last price) if missing.
- Doc-writer: docs/manual/symbols.md.

**Blocked by:** None

**Status:** open

- [ ] API test: two Symbols at 20 nov and 21 nov → `prices_as_of` is 20 nov (failing first, mutation check)
- [ ] The page test still shows the API value as sent
- [ ] Full `make check` green
