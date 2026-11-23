# 10: Symbols list and search-and-add page, data-age badge

**Spec:** docs/specs/03-symbols-market-data.md (Grill Decisions override the body)
**Plan:** docs/plans/03-symbols-market-data/plan.md ("Shared contract for tickets 01–12" is binding)

**What to build:** The `/symbols` page built to design D04 in `frontend/src/features/marketdata/`: the tracked-Symbols table (name, ISIN, exchange, ticker, last price, data age, backfill state; rows link to `/symbols/$symbolId`), a debounced search box "Search by name, ticker or ISIN", results with an Add button per listing (disabled with "Only EUR listings can be added" for non-EUR; "Added" for tracked), the just-added confirmation, empty and no-results states, and a remove action with confirmation. The reusable `DataAgeBadge` component in `frontend/src/components/DataAgeBadge.tsx` (props `asOf`, `dataAge`, `stale`). A "Search symbols" entry point on the Dashboard (01's tile grid). Opening the page calls `POST /symbols/quotes/refresh`. All data through the generated client.

**Blocked by:** 02, 06

**Status:** open

- [ ] Vitest + Testing Library (generated client mocked): list renders the listing fields and data age; a search shows two results for one ETF on two exchanges; the non-EUR Add is disabled with the reason; Add calls the API and shows the confirmation; a 409 shows "already added"; no results and empty states render.
- [ ] `DataAgeBadge` tests: fresh, stale (warning style) and missing price.
- [ ] No business logic in components (the EUR rule and data age come from the API).
- [ ] The page is usable in under 1 s with 50 tracked Symbols (one list request, no per-row requests).
- [ ] Doc-writer: manual page for the Symbols page; `code-area-map.md` updated.
