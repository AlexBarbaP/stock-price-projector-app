# Symbol screen

The Symbol screen shows one tracked ETF listing: who it is, its delayed price, how fresh that price is, and, under it, the valuation with its "Price and targets" chart. Open it by clicking a Symbol's name on the [Symbols page](symbols.md), or go to `/symbols/<id>`. An unknown Symbol shows the error message from the API. While the Symbol loads you see grey placeholder blocks instead of "Loading" text; the valuation area has its own skeletons while it calculates.

## Header

- Breadcrumb "Symbols / Symbol" and the name of the ETF, large.
- One row under it: ISIN, then "XETRA (XETR) · EUNL" (exchange name with its code, then ticker), the currency, the **delayed quote** (for example "€ 98,31 (delayed)"; the Symbol's latest price, not a live feed; "No price yet" without one) and the **data-age badge**.

**The quote refreshes when you open the screen.** Opening it asks the provider for a fresh quote once. The stored price shows at once and the figure updates when the answer arrives. If the refresh itself fails (for example no connection), a red alert under the header says "The latest price could not be refreshed." with the reason, and the stored price stays. A quote that is younger than the minimum quote interval is not fetched again (see [Market data settings](market-data-settings.md)).

## Data-age badge

The same badge as on the Symbols page and the Wallet: "Prices as of 21 nov, 18:35" with a clock icon, in Amsterdam time; hover it or tab to it for the full date and time. The age ("2 h old") is no longer shown. When the refresh failed and the price shown is the stored one, the badge turns amber and reads "Stale: prices from 20 nov". With no price it reads "No price yet".

## Stale data

When the provider is unavailable or returns an error, the screen keeps working on stored data. An amber warning appears under the header, titled "Market data unavailable", with the body "Showing prices from 20 nov. Targets, score and accuracy use the close of 20 nov 2026 and update when the provider is back." (the date is the Amsterdam date of the stored price, so a price stamped late in the evening UTC shows the next day). The price, the badge and the chart stay on what is stored. Opening the screen again later tries the provider again.

## Backfilling

A newly added Symbol has no history yet. While its history is being downloaded (state Pending or Backfilling) the screen shows a blue notice "Loading full price history..." ("Prices back to the fund's first trading day are loading in the background. The chart fills in when they are ready; you can leave this page.") and, in place of the chart, a **Price history** card: disabled Range and View controls, a grey placeholder chart with the box "Loading full price history..." and "Daily closes from <first trading date> to today" (without the date when the provider gave none yet). The valuation area below stays visible meanwhile. The screen checks every 3 seconds; when the history is complete the card is replaced by the valuation area by itself, and you need not reload.

The first trading date is a hint from the market data provider. It is kept when a download fails, but the screen shows it only while the Symbol is Pending or Backfilling.

If the download failed you see "The price history could not be loaded." It is retried when the app starts (see [Symbols](symbols.md): "Price history and backfill"). If the prices cannot be read you see the error message instead of the valuation.

## Price and targets

The screen has no separate price chart. Under the header the [valuation](valuation.md#on-the-symbol-page) follows: the inputs card, the score and limit cards, the one "Price and targets" chart and the "Model comparison" card. The chart shows the adjusted daily closes of the analysis period and the projected bands together:

- The **legend** has a Price entry and one toggle button per model (a model with no targets is disabled), and a chip for the target source.
- The **sell window** (today to its end date) is shaded, and each band has **end labels** (Low, Fair, High with their prices) at the right edge.
- The **month axis** names months; the price axis shows 2 to 4 decimals.
- The **zoom slider** under the chart (or scrolling over it) zooms along the period; the first view keeps at least the last three months.
- **Chart / Show as table** swaps the chart for tables of the targets and of the closes (newest first, **Show more** for older ones).

Hovering the chart shows the date and price. Every chart in the app shares one look (colours, fonts, grid lines and tooltip come from the design tokens).
