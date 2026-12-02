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
| `points[].carried_forward` | True when the day's value uses a close carried forward from an earlier day for at least one held Symbol: a weekend or holiday, or today when a held Symbol's Latest price is dated before today (Amsterdam) or missing. False on a day with nothing held. |
| `points[].difference` | The rounded `value` minus the rounded `net_invested`, so the figures shown always agree. |
| `points[].difference_pct` | The difference as a percentage of Net invested, 2 decimals, worked out from the same rounded figures. Empty when Net invested is zero or below, because there is no meaningful base (for example after you withdrew more than you put in). |
| `latest_price_date` | Amsterdam date of the oldest Latest price among the Symbols you hold today; empty when you hold nothing. |
| `prices_as_of`, `data_age_seconds` | The time and the age in seconds of that same oldest price, for the "Prices as of" badge. Empty when you hold nothing. |
| `missing_prices` | IDs of held Symbols that have no price on at least one day. They add nothing to those days. |

## How a day is priced

- "Today" is the Amsterdam date, as for every other date in the app.
- Past days use the Symbol's last Quoted close on or before that day (the price as quoted that day, never adjusted afterwards). On a day without a close (weekend, holiday) the last earlier Quoted close is carried forward. A distributing ETF's history therefore shows what was really quoted, and its dividends are not counted twice.
- Today uses the Latest price, which is the newer of the stored Quote and the last close. If a held Symbol has no Latest price today, the carried-forward close is used.
- A held Symbol with no Quoted close on or before a past day adds nothing to that day and is listed in `missing_prices`; the adjusted close never stands in. A Symbol with no price at all is left out of the value and listed the same way.

### Caveat: the last step

Past days use Quoted closes and today uses the Latest price, so the step from yesterday to today can jump. Quoted closes are never adjusted, so a later split or distribution does not change past values. Days stored before the Quoted-close upgrade are filled at start (see [Symbols](symbols.md)); until then they show as missing prices.

## The Performance section on the Wallet

The **Performance** card sits at the top of the [Wallet](wallet.md), above the holdings table. It shows the portfolio against what you put in, one point per day.

- **Tiles**: three figures for the last day, which also work as the legend: **Portfolio value** (with the date), **Net invested** ("Buys minus sales, fees included") and **Difference** (signed, in the gain or loss colour; a zero difference has no colour, with the percentage "on net invested" when the API gives one). They stay in both the chart and the table view.
- **Period buttons**: 6M, 1Y, 3Y and Max set the zoom from the last day back that many calendar months (a month end clamps to the shorter month: 6M from 31 August starts on 28 February, not in March) (Max: from the first day). Exactly one is pressed. Pressing the pressed one again resets the zoom to that period. Dragging the slider does not move the pressed button.
- **Lines**: Portfolio value is a smooth line; Net invested is a stepped line, since it changes only on a Transaction. Between them the area is filled green where value is above Net invested and red where it is below. The fill follows the stepped Net invested line, so on a buy or sell day it ends at the step corner and does not cut across it. Which side applies comes from the API `difference`, not from a sum on screen. A legend under the chart names both fills.
- **Axes**: month labels like the [valuation chart](valuation.md#chart) (month names, with the year on January; fewer labels on a long view). The value axis shows whole euros with Dutch grouping ("€ 12.000").
- **Zoom slider**: under the chart, with a muted overview line of Portfolio value, also inside the selection.
- **End annotation**: dots on the last two values joined by a bracket labelled with the last difference and its percentage.
- **Zoom**: drag the slider under the chart, or zoom inside the chart (scroll wheel or pinch).
- **Tooltip**: hover a day to see the date, both values, and the difference in euros and as a percentage (left out when Net invested is zero or below). A dashed pointer and hollow markers show the day.
- **Table view**: "Show as table" swaps the chart for a table of the same days (Date, Portfolio value, Net invested). Weekends and holidays, and days priced from an older close, carry a "carried forward" mark beside the date. It lists 10 days per load, newest first; **Load more** adds 10 more until the whole series is listed. The Date header sorts oldest or newest first (display order only). "Show as chart" goes back.
- **Data-age badge**: shows when the prices were last updated. It turns stale only when the price refresh failed for a Symbol you hold today; a failed refresh for a Symbol you already sold does not count (the same flag as the badge on the holdings table), not simply because the price is a day old.
- **Missing prices**: if a held Symbol has no price on some days, a warning in the card says "No price for <Symbols> on some days, so it adds nothing to those days." The sentence says "it" for one Symbol and "they" for several.
- **Loading**: the card keeps its title and shows grey placeholders for the buttons, the tiles and the chart. If it fails, "Could not load performance."
- **Empty states**: with no Transactions you see "No transactions yet", with **Add a transaction** (opens the transaction panel) and a link to [Import](import.md). With holdings but no day to draw (for example only fees, or no prices), the card keeps its title and says "Nothing to chart yet. The chart starts at your first buy."

The series refreshes after you add, edit or delete a Transaction, after an import, and after the Wallet's quote refresh on opening.
