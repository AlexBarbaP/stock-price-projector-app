# 08: Wallet screen with the holdings table and totals

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** The `/wallet` route replacing 01's placeholder, built to design D05: page header (with an empty slot for 07's Box 3 link and 06's performance chart), `HoldingsTable` with `@tanstack/react-table` (Symbol name + ISIN linking to `/symbols/$symbolId`, Shares, Avg cost, Cost basis, Value, Unrealized € and %, Realized, Dividends, Fees, bold totals row), `DataAgeBadge` in the section header, an "incomplete" note when a price is missing, the empty-wallet state ("Import your history … or add a transaction by hand"), a link to `/symbols`, and `POST /symbols/quotes/refresh` on open. All figures come formatted from the API values; no arithmetic in the UI.

**Blocked by:** 05

**Status:** open

- [ ] Vitest + Testing Library (generated client mocked): rows and totals render the API values; links go to the Symbol screen; empty state; incomplete note; data-age badge.
- [ ] No business logic in components (no sums, no gain or % computation).
- [ ] The Wallet is usable in under 1 s with 30 holdings (one holdings request, no per-row requests).
- [ ] Doc-writer: manual Wallet page; `code-area-map.md` updated.
