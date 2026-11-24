# Symbols

A **Symbol** is one ETF listing on one exchange that you track: ISIN + exchange + ticker. The same ETF on two exchanges is two symbols. Only listings priced in EUR are supported.

For now Symbols are managed through the API only; the Symbols screen comes later (spec 03). Every call needs a logged-in session.

## Adding a symbol

`POST /api/v1/symbols` with the ISIN, exchange and ticker. The app asks the market-data provider about that listing again, so the name and currency always come from the provider, not from what you typed. On success you get the new symbol back (name, currency, backfill state) and its address in the `Location` header.

A new symbol has the backfill state `pending`: its price history has not been fetched yet. The states are `pending`, `backfilling`, `complete` and `failed`.

Refused additions:

- **Not EUR (422):** "Only EUR listings can be added". Pick the EUR listing of the same ETF instead.
- **Already added (409):** "This listing is already added." The same ISIN on the same exchange and ticker cannot be added twice.
- **Invalid ISIN or empty fields (422):** the request says which field is wrong.
- **Provider could not resolve the listing, or returned a different one (502):** check the ISIN, exchange and ticker.
- **Provider unavailable (503):** try again later.

## Looking at symbols

- `GET /api/v1/symbols` lists the added symbols in the order you added them, in pages (`limit`, `cursor`).
- `GET /api/v1/symbols/{id}` shows one; an unknown ID gives 404 "Symbol not found."

## Removing a symbol

`DELETE /api/v1/symbols/{id}` removes it (204). An unknown ID gives 404. Removing a symbol does not touch anything else yet; price history and holdings arrive in later tickets.
