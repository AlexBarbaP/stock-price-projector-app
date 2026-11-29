# Holdings

What you hold now, what it cost and what it is worth. Holdings are worked out from your Transactions each time you ask; nothing is stored. Every call needs a logged-in session. The API only for now; the Wallet screen comes later. Amounts are EUR.

## Endpoints

- `GET /api/v1/holdings` returns `rows` (one per Symbol that has Transactions), `totals`, `prices_as_of`, `incomplete` and `held_count`. Rows are sorted by name.
- `GET /api/v1/holdings/{symbol_id}` returns one row. Two optional query parameters answer a what-if question:
  - `on` (a trade date) counts only Transactions up to and including that date.
  - `leaving_out` (a Transaction ID) leaves that Transaction out, as an edit replaces it.
  - Without `on` or `leaving_out`, both endpoints are strict: a stored ledger that is inconsistent (a sell beyond the shares held) fails loudly with `500` instead of being floored.
  - A read with `on` or `leaving_out` is a what-if and never errors: a sell the remaining Transactions cannot cover sells what is held, so `shares` floors at 0. Only `shares` is meaningful for such a filtered row; do not read the cost or gain fields from it. `404` still applies when no Transaction is left.

## A row

| Field | Meaning |
| --- | --- |
| `symbol_id`, `name`, `isin` | The Symbol. Name and ISIN are `null` if the app no longer knows the Symbol. |
| `shares` | Shares held (6 decimals). |
| `average_cost` | Cost basis divided by shares (4 decimals); 0 with no shares. |
| `cost_basis` | What the shares still held cost. Fees are not in it. |
| `current_value` | Shares x price. |
| `unrealized_gain`, `unrealized_gain_pct` | Current value minus cost basis, and that as a percentage of the cost basis (2 decimals; `null` when the basis is zero). Before fees. |
| `realized_gain` | Gain on shares already sold, before fees. |
| `dividends` | Dividends received. |
| `fees_paid` | Trade fees and fee Transactions of this Symbol. |
| `price`, `price_as_of`, `data_age_seconds` | The latest price used, when it is as of, and how old it is in whole seconds. |

Money is shown to the cent.

- **Closed positions** (all shares sold) stay in the list and are worth zero. Their realized gain, dividends and fees still count.
- **No price yet.** If a Symbol you hold has no price, its `current_value`, `unrealized_gain`, `unrealized_gain_pct`, `price`, `price_as_of` and `data_age_seconds` are `null`.

## Totals

`totals` sums every row once and rounds once: `cost_basis`, `current_value`, `unrealized_gain`, `unrealized_gain_pct`, `realized_gain`, `dividends` and `fees_paid`. Fees paid also include fees that belong to no Symbol (account fees).

- **`incomplete`** is `true` when a held Symbol has no price. The totals' current value, unrealized gain and its percentage then cover only the priced Symbols, and the percentage uses only their cost basis. The other totals cover everything.
- **`held_count`** is the number of rows with shares still held (closed positions are not counted; 0 with none). The Dashboard shows it as the ETF count of the Portfolio value tile, so the screen does no counting.
- **`prices_as_of`** is the oldest price time among the Symbols you hold; `null` when you hold none or none has a price.

## Not paginated

`GET /api/v1/holdings` returns every row in one answer, with no `limit` or cursor. The totals need every row, and a personal wallet holds few Symbols.

## When it is refused

`GET /api/v1/holdings/{symbol_id}` answers `404` ("No transactions for this Symbol.") when no Transaction references the Symbol, and `422` when the ID is malformed.
