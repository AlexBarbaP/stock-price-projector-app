# Symbol screen

The Symbol screen shows one tracked ETF listing: who it is, its delayed price, how fresh that price is, and its price history as a chart. Open it by clicking a Symbol's name on the [Symbols page](symbols.md), or go to `/symbols/<id>`. An unknown Symbol shows the error message from the API.

## Header

- The name of the ETF, large.
- Under it: ISIN, exchange and ticker ("IE00B4L5Y983 · XETRA · EUNL").
- The **delayed quote**, for example "€ 98,31 (delayed)". It is the Symbol's latest price, not a live feed. A Symbol with no price yet shows "No price yet".
- The **data-age badge** next to it.

**The quote refreshes when you open the screen.** Opening it asks the provider for a fresh quote once. The stored price shows at once and the figure updates when the answer arrives. A quote that is younger than the minimum quote interval is not fetched again (see [Market data settings](market-data-settings.md)).

## Data-age badge

The same badge as on the Symbols page and the Wallet: "Prices as of 21 nov 2026, 18:35 · 2 h old", in Amsterdam time ("just now", "N min old", "N h old", "N d old"). When the refresh failed and the price shown is the stored one, the badge turns amber and starts with "Stale". With no price it reads "No price yet".

## Stale data

When the provider is unavailable or returns an error, the screen keeps working on stored data. An amber warning appears under the header: "Market data unavailable — showing prices from 20 nov 2026". The price, the badge and the chart stay on what is stored. Opening the screen again later tries the provider again.

## Backfilling

A newly added Symbol has no history yet. While its history is being downloaded (state Pending or Backfilling) the screen shows "Loading full price history…" and checks every 3 seconds. When the history is complete the message goes away and the chart appears by itself; you need not reload.

If the download failed you see "The price history could not be loaded." It is retried when the app starts (see [Symbols](symbols.md): "Price history and backfill"). If the prices cannot be read you see the error message instead of the chart.

## Price chart

The chart shows the Symbol's adjusted daily closing prices over its whole history, as one line. Hover (or touch) the line to see the date and the closing price of that day.

- **Zoom.** Drag the slider under the chart (its ends or its middle), or scroll over the chart to zoom in and out and drag to move along it.
- **Presets.** **1Y**, **5Y** and **Max** buttons above the chart set the zoom to the last year, the last five years or the whole history. A preset longer than the history shows everything. The chart opens on the whole history.
- **Show as table.** The button at the right turns the chart into a table of the most recent 30 closing days (date and close) and the button reads "Show chart" to go back. Use it for a plain, screen-reader-friendly view of the numbers. The table does not follow the zoom.

Below the chart there is empty space; the valuation and projection tools of a later spec go there.

## Known limits

- The chart does not mark which preset is active, and the table shows only the last 30 closes.
- A failure of the quote refresh itself (for example no connection to the app) is not shown separately; the stored price stays.
