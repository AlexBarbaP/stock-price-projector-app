# Symbol screen

The Symbol screen shows one tracked ETF listing: who it is, its delayed price, how fresh that price is, and its price history as a chart. Open it by clicking a Symbol's name on the [Symbols page](symbols.md), or go to `/symbols/<id>`. An unknown Symbol shows the error message from the API. While the Symbol and its chart load you see grey placeholder blocks (header and chart) instead of "Loading" text.

## Header

- The name of the ETF, large.
- Under it: ISIN, exchange and ticker ("IE00B4L5Y983 · XETRA · EUNL").
- The **delayed quote**, for example "€ 98,31 (delayed)". It is the Symbol's latest price, not a live feed. A Symbol with no price yet shows "No price yet".
- The **data-age badge** next to it.

**The quote refreshes when you open the screen.** Opening it asks the provider for a fresh quote once. The stored price shows at once and the figure updates when the answer arrives. If the refresh itself fails (for example no connection), a red alert under the header says "The latest price could not be refreshed." with the reason, and the stored price stays. A quote that is younger than the minimum quote interval is not fetched again (see [Market data settings](market-data-settings.md)).

## Data-age badge

The same badge as on the Symbols page and the Wallet: "Prices as of 21 nov, 18:35" with a clock icon, in Amsterdam time; hover it or tab to it for the full date and time. The age ("2 h old") is no longer shown. When the refresh failed and the price shown is the stored one, the badge turns amber and reads "Stale: prices from 20 nov". With no price it reads "No price yet".

## Stale data

When the provider is unavailable or returns an error, the screen keeps working on stored data. An amber warning appears under the header: "Market data unavailable — showing prices from 20 nov 2026" (the date is the Amsterdam date of the stored price, so a price stamped late in the evening UTC shows the next day). The price, the badge and the chart stay on what is stored. Opening the screen again later tries the provider again.

## Backfilling

A newly added Symbol has no history yet. While its history is being downloaded (state Pending or Backfilling) the screen shows "Loading full price history…" and checks every 3 seconds. When the history is complete the message goes away and the chart appears by itself; you need not reload.

If the download failed you see "The price history could not be loaded." It is retried when the app starts (see [Symbols](symbols.md): "Price history and backfill"). If the prices cannot be read you see the error message instead of the chart.

## Price chart

The chart shows the Symbol's adjusted daily closing prices over its whole history, as one line. Hover (or touch) the line to see the date and the closing price of that day. The price axis shows prices with 2 to 4 decimals and Dutch grouping ("€ 12.000,00"), so narrow price ranges stay readable. Every chart in the app shares one look (colours, fonts, grid lines and tooltip come from the design tokens).

- **Zoom.** Drag the slider under the chart (its ends or its middle), or scroll over the chart to zoom in and out and drag to move along it.
- **Presets.** **1Y**, **5Y** and **Max** buttons above the chart set the zoom to the last year, the last five years or the whole history. The selected preset is filled in (and announced as pressed). A preset longer than the history shows everything. The chart opens on **Max**.
- **Table view.** The button at the right, always labelled "Table view" (it shows as pressed while the table is on), swaps the chart for a table of date and close, newest first. It starts with the 30 most recent closing days; **Show more** adds 30 older days at a time until the whole history is listed. Use it for a plain, screen-reader-friendly view of the numbers. Switching back shows the chart at its full size, also after the window was resized meanwhile.

Below the chart there is empty space; the valuation and projection tools of a later spec go there.
