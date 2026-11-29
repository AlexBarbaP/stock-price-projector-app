# Wallet

The **Wallet** screen shows what you hold, what it cost and what it is worth. Open it from **Wallet** in the menu. The figures come from [Holdings](holdings.md).

## Opening the Wallet

Opening the screen asks for fresh prices for every Symbol, then reloads the table. The server skips a price source it asked a moment ago (see [Market data settings](market-data-settings.md)), so opening the Wallet often does not slow you down. While the table loads you see "Loading holdings…"; if it fails, "Could not load holdings."

At the top right, **Box 3 estimate** opens the [Box 3 view](box3.md) for the current year. **Manage symbols** takes you to the [Symbols](symbols.md) page, where you add or look at the listings you track.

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

The bold **Total** row at the bottom adds up cost basis, value, unrealized gain and %, realized gain, dividends and fees. Shares and average cost have no total. Share counts show no trailing zeros ("10", "2,5", up to 6 decimals). Numbers use Dutch formatting (for example "€ 1.234,56"). Unrealized and realized gains carry a sign before the currency, so a gain reads "+€ 900,00" and "+17,3%" (percentages have one decimal) and a loss reads "−€ 120,00" (a zero has no sign). Every negative amount uses a true minus sign (−), not a hyphen. The sign is there so you never rely on colour alone. The screen only displays what the server worked out.

A "–" means the figure is not available, usually because the Symbol has no price yet.

## Prices as of

Above the table a badge reads "Prices as of 21 nov, 18:35" (the date of the oldest price used), so you can tell how fresh the values are; hover it for the full date and time. The server works out the date and the stale flag; the screen only displays them.

If the refresh on opening could not update the price of a Symbol you hold, the badge turns amber and reads "Stale: prices from 20 nov". A Symbol you do not hold today never triggers it, so a failed refresh for a Symbol you already sold does not count. The flag comes from the server. If the refresh request itself fails (for example you are offline), the badge does not turn stale: the holdings and their age are still the last ones the server has, and the badge keeps showing that age and date.

## When some prices are missing

If a Symbol you hold has no price yet, a note above the table says so: the value and unrealized gain cover only the Symbols with a price. Their cells show "–". This is the `incomplete` flag described in [Holdings](holdings.md).

## An empty Wallet

With no holdings (a ledger with only fees counts as none) the table is replaced by "Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand."

## Transactions

Below the holdings, the **Transactions** section lists every transaction you recorded or imported, newest first. While it loads you see "Loading transactions…"; if it fails, "Could not load transactions."

Columns:

- **Date**: the trade date.
- **Type**: a badge: Buy, Sell, Dividend or Fee.
- **Symbol**: the Symbol's name with its ticker under it; "–" when the transaction has no Symbol.
- **Quantity**, **Price**, **Amount** and **Fees**: as the server stored them; "–" when a transaction has no quantity or price.
- **Source**: DEGIRO import, IBKR import or Manual.
- **Actions**: **Edit** and **Delete**.

### Filters

Above the table you can filter by **Symbol**, **Type**, **Source** and a date range (**From** and **To**). Each choice applies at once. The **Symbol** list holds every Symbol you track, however many there are. The filters and the page are kept in the address of the Wallet (`/wallet?symbol=...&type=...`), so you can bookmark a filtered view or reload it. Unknown values in the address are ignored. **Clear filters** appears once a filter is set and removes all of them.

### Paging

The list shows 25 transactions per page. **Next** and **Previous** below the table move between pages; each is disabled when there is no page that way. Changing a filter returns you to the first page. The pages you have moved through are kept in the address (a `prev` entry), so **Previous** still works after you reload the page or open it from a bookmark.

### Empty list

With no transactions at all you see "No transactions yet." When filters hide everything you see "No transactions match these filters."

### Deleting a transaction

**Delete** opens a confirmation naming the transaction (type, Symbol, date and amount) and saying your holdings are recalculated. Tab and Shift+Tab stay inside the dialog, and **Cancel** or Esc closes it without changes and puts the focus back on the **Delete** button you used. **Delete** in the dialog removes the transaction; the list and the holdings above then reload.

The server can refuse and the dialog stays open. If removing a buy would leave you holding fewer shares than a later sell needs, it says, for example, "You hold 5 shares on 3 feb 2025; you can't sell 8." (see [Wallet: transactions](wallet-transactions.md)). For any other refusal, such as someone else changing the same ledger at the same moment, the dialog shows the message the server sent; close it and try again. Only when the server sent no message does it read "Could not delete the transaction. Try again."

### Adding and editing transactions

**Add transaction** (top of the Transactions section) opens a form in a side panel. **Edit** on a row opens the same form filled with that transaction. **Save** stores it; the list and the holdings above then reload and the panel closes. **Esc** closes the panel without saving. Tab stays inside the panel, and closing it puts the focus back on the button that opened it. The **Symbol** list has every Symbol you track.

The fields depend on the **Type**:

- **Buy** and **Sell**: **Date**, **Symbol**, **Quantity**, **Price** and **Fees**.
- **Dividend**: **Date**, **Symbol** and **Amount**.
- **Fee**: **Date**, **Amount** and **Symbol (optional)**; a fee with no Symbol stays in your account ledger.

You can type decimals with a comma ("12,5") or a point. For a buy or sell the panel shows a read-only **Amount**, the total the server works out from your quantity, price and fees, rounded to the cent. It clears while you change a field and shows the new amount once the server answers; it is never calculated on the screen. When you edit, the server applies the same refusal to the preview as to the save (see below), so the amount does not appear for a changed type or Symbol.

When you edit, **Type** and **Symbol** are locked. To change either, delete the transaction and add a new one.

The server can refuse a save:

- A bad value (a zero quantity, a missing date, an unknown Symbol) is shown next to its field.
- A sell larger than your holding, or an edit that makes a later sell too big, says, for example, "You hold 40 shares on 1 mrt 2026; you can't sell 55." (the date is the day the holding falls short) The panel stays open.
- An edit that changes the type or the Symbol is refused, in the preview as well as on save, with "An edit cannot change the type or the Symbol; delete the transaction and add a new one instead."
- If someone else changed the same ledger at the same moment, the panel says so; close it or save again.

See [Wallet: transactions](wallet-transactions.md) for the API behind the form.

The **Portfolio value** tile on the [Dashboard](app-shell.md#dashboard) summarises the same totals as the holdings table, with the count of ETFs held and a **View wallet** link.

The [Performance section](performance.md#the-performance-section-on-the-wallet) at the top of the screen charts Portfolio value against Net invested.

Not on this screen yet: the Box 3 link.
