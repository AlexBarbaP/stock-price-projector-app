# Wallet

The **Wallet** screen shows what you hold, what it cost and what it is worth. Open it from **Wallet** in the menu. The figures come from [Holdings](holdings.md).

## Opening the Wallet

Opening the screen asks for fresh prices for every Symbol, then reloads the table. The server skips a price source it asked a moment ago (see [Market data settings](market-data-settings.md)), so opening the Wallet often does not slow you down. While the table loads you see "Loading holdings…"; if it fails, "Could not load holdings."

At the top right, **Manage symbols** takes you to the [Symbols](symbols.md) page, where you add or look at the listings you track.

## The holdings table

One row per Symbol you hold:

- **Symbol**: its name, a link to that Symbol's page, with the ISIN under it.
- **Shares**: how many you own, up to 6 decimals, without trailing zeros.
- **Avg cost**: average cost per share.
- **Cost basis**: what the shares you still hold cost you.
- **Value**: shares times the latest price.
- **Unrealized €** and **Unrealized %**: value minus cost basis, in euros and as a percentage.
- **Realized**: gain or loss on shares you already sold.
- **Dividends** and **Fees**: dividends received and fees paid on that Symbol.

The bold **Total** row at the bottom adds up cost basis, value, unrealized gain and %, realized gain, dividends and fees. Shares and average cost have no total. Numbers use Dutch formatting (for example "€ 1.234,56" and "22,89%"). The screen only displays what the server worked out.

A "–" means the figure is not available, usually because the Symbol has no price yet.

## Prices as of

Above the table a badge reads "Prices as of …" and shows the age of the oldest price used, so you can tell how fresh the values are.

## When some prices are missing

If a Symbol you hold has no price yet, a note above the table says so: the value and unrealized gain cover only the Symbols with a price. Their cells show "–". This is the `incomplete` flag described in [Holdings](holdings.md).

## An empty Wallet

With no holdings the table is replaced by "Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand."

Not on this screen yet: the performance chart, the Box 3 link, and the forms to record transactions (the API exists: see [Wallet: transactions](wallet-transactions.md)).
