# Performance series

How the portfolio did over time: one **Portfolio value** and one **Net invested** figure for each day, worked out from your Transactions and the stored prices each time you ask. Nothing is stored. The [Wallet](wallet.md) shows it as a chart (see below); the API serves the same data. Every call needs a logged-in session. Amounts are EUR.

## Endpoint

`GET /api/v1/performance` returns the whole series in one response (not paginated).

| Field | Meaning |
| --- | --- |
| `points` | One per day, from the date of your first Transaction to today. Empty when you have no Transactions. When the first Transaction is dated after today (Amsterdam), it is one point on that date, priced at the Latest price. |
| `points[].date` | The day. |
| `points[].value` | Portfolio value that day. |
| `points[].net_invested` | Net invested that day: buys (price times quantity plus fees) minus sale proceeds after fees. Dividends do not count, and neither does any fee Transaction (a fee on its own, whether or not it belongs to an account); only the fees recorded on a buy or sale count. |
| `points[].difference` | The rounded `value` minus the rounded `net_invested`, so the figures shown always agree. |
| `points[].difference_pct` | The difference as a percentage of Net invested, 2 decimals, worked out from the same rounded figures. Empty when Net invested is zero or below, because there is no meaningful base (for example after you withdrew more than you put in). |
| `latest_price_date` | Amsterdam date of the oldest Latest price among the Symbols you hold today; empty when you hold nothing. |
| `prices_as_of`, `data_age_seconds` | The time and the age in seconds of that same oldest price, for the "Prices as of" badge. Empty when you hold nothing. |
| `missing_prices` | IDs of held Symbols that have no price on at least one day. They add nothing to those days. |

## How a day is priced

- "Today" is the Amsterdam date, as for every other date in the app.
- Past days use the Symbol's adjusted close. On a day without a close (weekend, holiday) the last earlier close is carried forward.
- Today uses the Latest price, which is the newer of the stored Quote and the last close. If a held Symbol has no Latest price today, the carried-forward close is used.
- A Symbol with no price at all is left out of the value and listed in `missing_prices`.

### Caveat: adjusted closes

Past values use adjusted closes, so they are not exact in every case.

- **Splits**: values before a split are inexact. This is accepted for now because ETF splits are rare.
- **Distributing ETFs**: each later distribution lowers the adjusted close of earlier days, so past values can change slightly after a distribution.
- **The last step**: today's point uses the Latest price, not an adjusted close, so the step from yesterday to today can jump.

## The Performance section on the Wallet

The **Performance** section sits at the top of the [Wallet](wallet.md), above the holdings table. It shows two lines, **Portfolio value** and **Net invested**, one point per day.

- **Look**: the value axis shows whole euros with Dutch grouping ("€ 12.000"). The chart uses the shared chart look; Portfolio value and Net invested take the design's first and axis chart colours.
- **Zoom**: drag the slider under the chart, or zoom inside the chart (scroll wheel or pinch).
- **Tooltip**: hover a day to see the date, both values, and the difference between them in euros and as a percentage. The percentage is left out when Net invested is zero or below.
- **Table view**: the "Table view" toggle swaps the chart for a table of the same days, newest first. "Show more" adds older days until the whole series is listed. Toggle back for the chart.
- **Data-age badge**: shows when the prices were last updated. It turns stale only when the price refresh failed for a Symbol you hold today; a failed refresh for a Symbol you already sold does not count (the same flag as the badge on the holdings table), not simply because the price is a day old.
- **Missing prices**: if a held Symbol has no price on some days, a line says "No price for <Symbols> on some days, so it adds nothing to those days." The sentence says "it" for one Symbol and "they" for several.
- **Empty state**: with no Transactions you see "No transactions yet", with **Add a transaction** (opens the transaction panel) and a link to [Import](import.md).
- While loading it says "Loading performance…"; if it fails, "Could not load performance."

The series refreshes after you add, edit or delete a Transaction, after an import, and after the Wallet's quote refresh on opening.
