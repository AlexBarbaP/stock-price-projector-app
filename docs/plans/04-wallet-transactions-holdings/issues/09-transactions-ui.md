# 09: Transactions list with filters, pagination and delete confirmation

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** The Transactions section of the Wallet (design D05): `TransactionsTable` (Date, Type badge, Symbol, Quantity, Price, Amount, Fees, Source), filters for Symbol, type, source and date range bound to the URL search params, cursor pagination (next/previous), the "filtered with no matches" state, row actions Edit (opens ticket 10's sheet; a disabled stub until then) and Delete with a confirmation dialog, showing a `negative-holding` problem as a readable error. Holdings refetch after a delete.

**Blocked by:** 04, 03, 08

**Status:** open

- [ ] Vitest + Testing Library: filters send the right query; paging uses `next_cursor`; delete asks for confirmation, calls the API and refreshes holdings and the list; a 422 `negative-holding` shows "You hold X shares…" from the problem details.
- [ ] Doc-writer: manual entry for filtering and deleting transactions.
