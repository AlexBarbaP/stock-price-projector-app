# 04: Filtered, cursor-paginated transactions list

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** `TransactionReadModel.list` (projection straight into `TransactionRow` result types, no repository on the query side), `ListTransactions` and `GET /transactions?symbol=&type=&source=&from=&to=&cursor=&limit=`, newest first, keyset cursor on (trade date, ID), with the platform maximum page size. Rows include the Symbol name and ticker through one `SymbolCatalog` call per page.

**Blocked by:** 02

**Status:** open

- [ ] API tests: each filter alone and combined; date range inclusive; `limit` above the maximum → 422; walking all pages returns every row exactly once in order.
- [ ] A page runs a constant number of queries whatever its size (N+1 detector), including the Symbol names.
- [ ] Architecture test: the query side imports no repository.
- [ ] `make codegen` run and the diff committed.
