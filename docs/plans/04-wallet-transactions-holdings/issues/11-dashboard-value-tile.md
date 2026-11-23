# 11: Dashboard portfolio-value tile

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** `PortfolioValueTile` in 01's Dashboard tile grid (design D02): total value, unrealized gain € and %, `DataAgeBadge` with `prices_as_of`, loading skeleton, the first-run empty state (no transactions: "Import from DEGIRO or IBKR" / "Add a transaction"), linking to `/wallet`. Data from `GET /holdings` totals; the Dashboard calls `POST /symbols/quotes/refresh` on open (shared with ticket 08's call, not duplicated).

**Blocked by:** 05, 08

**Status:** open

- [ ] Vitest + Testing Library: filled, empty, loading and stale states render from mocked API data; incomplete totals are flagged.
- [ ] No arithmetic in the tile.
- [ ] Doc-writer: manual Dashboard page lists the tile.
