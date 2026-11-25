# Performance series

How the portfolio did over time: one **Portfolio value** and one **Net invested** figure for each day, worked out from your Transactions and the stored prices each time you ask. Nothing is stored. The API only for now; the chart arrives with ticket 06-02. Every call needs a logged-in session. Amounts are EUR.

## Endpoint

`GET /api/v1/performance` returns the whole series in one response (not paginated).

| Field | Meaning |
| --- | --- |
| `points` | One per day, from the date of your first Transaction to today. Empty when you have no Transactions. |
| `points[].date` | The day. |
| `points[].value` | Portfolio value that day. |
| `points[].net_invested` | Net invested that day: buys (price times quantity plus fees) minus sale proceeds after fees. Dividends and account fees do not count. |
| `points[].difference` | `value` minus `net_invested`. |
| `points[].difference_pct` | The difference as a percentage of Net invested, 2 decimals. Empty when Net invested is zero or below, because there is no meaningful base (for example after you withdrew more than you put in). |
| `latest_price_date` | Amsterdam date of the oldest Latest price among the Symbols you hold today; empty when you hold nothing. |
| `prices_as_of`, `data_age_seconds` | The time and the age in seconds of that same oldest price, for the "Prices as of" badge. Empty when you hold nothing. |
| `missing_prices` | IDs of held Symbols that have no price on at least one day. They add nothing to those days. |

## How a day is priced

- "Today" is the Amsterdam date, as for every other date in the app.
- Past days use the Symbol's adjusted close. On a day without a close (weekend, holiday) the last earlier close is carried forward.
- Today uses the Latest price, which is the newer of the stored Quote and the last close. If a held Symbol has no Latest price today, the carried-forward close is used.
- A Symbol with no price at all is left out of the value and listed in `missing_prices`.

## Not yet

The chart on the Wallet and the Dashboard arrives with ticket 06-02.
