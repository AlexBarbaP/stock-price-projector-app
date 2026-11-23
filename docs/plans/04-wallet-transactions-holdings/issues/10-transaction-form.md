# 10: Add/edit transaction sheet (`TransactionFormSheet`) and the amount preview endpoint

**Spec:** docs/specs/04-wallet-transactions-holdings.md (Grill Decisions override the body)
**Plan:** docs/plans/04-wallet-transactions-holdings/plan.md ("Shared contract for tickets 01–11" is binding)

**What to build:** Backend: `PreviewTransaction` and `POST /transactions/preview` (validates like `RecordTransaction`, writes nothing, returns the rounded amount and any `negative-holding` problem). Frontend: `TransactionFormSheet` (design D05; props `mode`, `lockedType`, `initialValues`, `onSaved`, and an optional `onSubmit` override that replaces the default `POST /transactions` / `PUT /transactions/{id}` call) whose fields follow the type (buy/sell: date, Symbol from `GET /symbols`, quantity, price, fees, read-only amount from the preview; dividend: date, Symbol, amount; fee: date, optional Symbol, amount); type and Symbol read-only when editing; problem details shown per field and the oversell message "You hold 40 shares; you can't sell 55." The Wallet's "Add transaction" button and row Edit open it.

**Blocked by:** 02, 03, 09

**Status:** open

- [ ] API tests for the preview: amount rounded to the cent; oversell reported; nothing written (row count unchanged, no outbox row).
- [ ] Vitest + Testing Library: fields switch with the type; the amount shows the preview value; create and edit call the right endpoints; `lockedType="sell"` with `initialValues` prefills and locks the type; an `onSubmit` override is called instead of the default request; field errors and the oversell message render.
- [ ] No arithmetic in the component (the amount comes from the preview).
- [ ] `make codegen` run and the diff committed.
- [ ] Doc-writer: manual entry for the add/edit form; note that 10's record-sale sheet reuses it.
