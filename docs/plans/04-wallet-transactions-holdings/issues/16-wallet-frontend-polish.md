# 16 Wallet frontend polish (cleanup)

Leftovers 11, 13, 15, 16, 17 (except the e2e journey), 18.

## Acceptance criteria

- The holdings response carries the data age for `prices_as_of` (backend view + codegen); the frontend's duplicated `oldestPriceAge` helper is removed and both Wallet and tile use the API value.
- Delete confirmation and the transaction sheet trap focus and return focus to the opener; the dialog has a test.
- Filter changes use a functional search updater; the previous-page stack survives reload (kept in the URL or rebuilt); the Symbol filter and form picker are not capped at 100 (page through or search).
- The preview amount clears while inputs change and a new preview is pending; the preview of an edit repeats the changed type/Symbol refusal.
- `onSaved` is called when `onSubmit` overrides the save.
- Negative money uses the true minus sign (−) per D00 in `formatMoney` and the signed formatters, with zero and negative tests; realized gain is signed like unrealized.
- First-run Dashboard shows the Import/Add links once; a fees-only wallet tile says "No holdings yet."; the stale badge falls back sensibly when the refresh request fails (documented choice).
- Vitest for each change; `make check` passes; doc step updates the manual.
