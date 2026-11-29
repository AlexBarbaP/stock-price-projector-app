# Wallet

The **Wallet** screen shows what you hold, what it cost and what it is worth. Open it from **Wallet** in the menu. The figures come from [Holdings](holdings.md).

## Opening the Wallet

Opening the screen asks for fresh prices for every Symbol, then reloads the tables. The server skips a price source it asked a moment ago (see [Market data settings](market-data-settings.md)), so opening the Wallet often does not slow you down.

The header reads "N symbols" (the number of Symbols you hold, from the server) and has three actions: **Box 3 estimate** (opens the [Box 3 view](box3.md) for the current year), **Import CSV** (opens [Import](import.md)) and **Add transaction**. There is no **Manage symbols** button; add or look at the listings you track on the [Symbols](symbols.md) page from the menu.

## Loading and empty states

While the data loads, the header shows placeholder bars and the Performance, Holdings and Transactions cards show skeleton rows. If a table fails to load, its card keeps its title and shows an error: "Could not load holdings." or "Could not load transactions."

With no holdings and no transactions at all, one card replaces everything: "No transactions yet. Import your history from DEGIRO or Interactive Brokers, or add a transaction by hand." with **Import CSV** and **Add transaction** buttons; the header reads "Nothing recorded yet" and shows no actions. If you only recorded fees without a Symbol, the Holdings card stays and says "Nothing held yet" under its title, so your transactions stay visible.

## The holdings table

Holdings sit in a card with a title bar ("Holdings") and the "Prices as of" badge. One row per Symbol you hold:

- **Symbol**: its name, a link to that Symbol's page, with the ISIN under it.
- **Shares**: how many you own, up to 6 decimals, without trailing zeros.
- **Avg cost**: average cost per share.
- **Cost basis**: what the shares you still hold cost you.
- **Value**: shares times the latest price.
- **Unrealized €** and **Unrealized %**: value minus cost basis, in euros and as a percentage.
- **Realized**: gain or loss on shares you already sold.
- **Dividends** and **Fees**: dividends received and fees paid on that Symbol.

### Sorting

Press the **Symbol**, **Value** or **Unrealized €** heading to sort by it; press it again to reverse. The table starts sorted by **Value**, highest first. Sorting only changes the display order of the rows the server sent; the **Total** row stays at the bottom.

### Gain and loss colours

Unrealized and realized figures are green for a gain and red for a loss, and neutral for a zero. A gain reads "+€ 900,00" and "+17,3%" (percentages have one decimal) and a loss reads "−€ 120,00" (a zero has no sign). Every negative amount uses a true minus sign (−), not a hyphen. The sign is always there, so you never rely on colour alone. Numbers use Dutch formatting (for example "€ 1.234,56") and share counts show no trailing zeros ("10", "2,5", up to 6 decimals).

The bold **Total** row adds up cost basis, value, unrealized gain and %, realized gain, dividends and fees. Shares and average cost have no total. The screen only displays what the server worked out.

A "—" means the figure is not available, usually because the Symbol has no price yet.

### Prices as of

In the title bar a badge reads "Prices as of 21 nov, 18:35" (the date of the oldest price used); hover it for the full date and time. If the refresh on opening could not update the price of a Symbol you hold, the badge turns amber and reads "Stale: prices from 20 nov". A Symbol you do not hold today never triggers it. If the refresh request itself fails (for example you are offline), the badge keeps showing the last age and date the server has.

### When some prices are missing

If a Symbol you hold has no price yet, a warning under the title bar says so: the value and unrealized gain cover only the Symbols with a price. Their cells show "—". This is the `incomplete` flag described in [Holdings](holdings.md).

## Transactions

Below the holdings, the **Transactions** card lists every transaction you recorded or imported, newest first.

Columns:

- **Date**: the trade date.
- **Type**: a badge: Buy, Sell, Dividend or Fee.
- **Symbol**: the Symbol's name with its ticker under it; "—" when the transaction has no Symbol.
- **Quantity**, **Price**, **Amount** and **Fees**: as the server stored them; "—" when a transaction has no quantity or price.
- **Source**: a badge: DEGIRO import, IBKR import or Manual.
- **Actions**: a pen icon (edit) and a bin icon (delete). Their accessible names say what they act on, for example "Delete buy of Example ETF on 6 nov 2026".

### Filters

Above the rows are **All symbols**, **All types** and **All sources** lists and one date-range control. Each choice applies at once. The **Symbol** list holds every Symbol you track, however many there are. The date-range control reads "All dates" or "6 nov 2026 – 30 nov 2026"; press it to open **From** and **To** date fields. **Esc** or a click outside closes it. **Clear filters** appears once a filter is set and removes all of them. The filters are kept in the address of the Wallet (`/wallet?symbol=...&type=...&from=...`), so you can bookmark a filtered view or reload it. Unknown values in the address are ignored.

### Load more

The list shows 10 transactions at a time. **Load more** under the rows adds the next 10; it disappears when there are no more. Changing a filter starts again from the first 10. There are no page numbers and no Previous button.

### Empty list

With no transactions at all you see the empty Wallet card described above. When filters hide everything you see "No transactions match these filters."

### Deleting a transaction

The bin opens a dialog "Delete this transaction?" naming the transaction, for example "Buy · 6 nov 2026 · 5 × Example S&P 500 UCITS ETF (Acc) · € 486,00 · Manual." Parts a transaction lacks are left out ("Fee · 31 okt 2026 · € 4,50 · DEGIRO import."). It adds "Holdings and the plan are recalculated. This can't be undone." Tab and Shift+Tab stay inside the dialog, and **Cancel** or Esc closes it without changes and puts the focus back on the bin you used. The red **Delete transaction** button removes it; the list and the holdings then reload.

The server can refuse and the dialog stays open with a red message. If removing a buy would leave you holding fewer shares than a later sell needs, it says, for example, "You hold 5 shares on 3 feb 2025; you can't sell 8." (see [Wallet: transactions](wallet-transactions.md)). For any other refusal, such as someone else changing the same ledger at the same moment, the dialog shows the message the server sent; close it and try again. Only when the server sent no message does it read "Could not delete the transaction. Try again."

## Adding and editing transactions

**Add transaction** (in the header) opens a form in a side panel titled "Add transaction". The pen on a row opens the same panel titled "Edit transaction", filled with that transaction, with the line "The type and symbol stay as recorded; change the rest." and a **Save changes** button. **Esc** or the close button closes the panel without saving. Tab stays inside the panel, and closing it puts the focus back on the button that opened it. After a save the list and the holdings reload and the panel closes. (The [Withdrawal plan](withdrawal.md#record-a-suggested-sale) and the Dashboard tile open this panel as **Record sale**, with the type fixed to Sell and its own layout: a suggestion box, **Shares** and **Price per share**, Date and Fees. After saving, the plan screen shows a "Sale recorded. Plan updated." toast with a **View in wallet** link here.)

The fields:

- **Type**: a toggle of Buy, Sell, Dividend and Fee. The other fields change with it.
- **Date**: a date field with a calendar; it starts as today.
- **Symbol**: a list showing "name · ISIN" for every Symbol you track. For a Fee it is **Symbol (optional)** with a "None" choice; a fee with no Symbol stays in your account ledger. Once you pick a Symbol you hold, a line says "You hold 640 shares." (nothing when you hold none). The number is the holding on the trade date (`GET /holdings/{symbol_id}?on=...`); when you edit a sell, the edited sell is left out (`leaving_out`), because the edit replaces it. For a new sell the number is exact. For an edit it is an approximation: a sell on the same date recorded after the edited one, or a later sell on another date, can still make the server refuse with the oversell message.
- **Buy** and **Sell**: **Quantity**, **Price** and **Fees** (optional), and a read-only **Amount**.
- **Dividend** and **Fee**: **Amount**, with the help "The dividend amount received, in euro." or "The fee charged, in euro."

Price, Fees and Amount carry a € prefix and a help line under the field. You can type decimals with a comma ("12,5") or a point. The read-only **Amount** of a buy or sell is "Calculated by the server from quantity and price", rounded to the cent. It clears while you change a field and shows the new amount once the server answers; it is never calculated on the screen.

When you edit, **Type** and **Symbol** are locked. To change either, delete the transaction and add a new one.

### Errors

A field's error appears in plain words under it once you leave the field or try to save, for example "Choose a date.", "Enter fees of 0 or more." or "Enter an amount greater than 0." The save button stays disabled while any error shows, so an empty form cannot be sent. Any other field problem from the server reads "The transaction could not be saved. Check the fields and try again."

A sell larger than your holding is refused under **Quantity** as you type, before you save, using the server's preview, for example "You hold 40 shares on 1 mrt 2026; you can't sell 55." (the date is the day the holding falls short). The save button is disabled until you fix it. An edit that makes a later sell too big is refused the same way. An edit that changes the type or the Symbol is refused with "An edit cannot change the type or the Symbol; delete the transaction and add a new one instead." If someone else changed the same ledger at the same moment, the panel says so; close it or save again.

See [Wallet: transactions](wallet-transactions.md) for the API behind the form.

The **Portfolio value** tile on the [Dashboard](app-shell.md#dashboard) summarises the same totals as the holdings table, with the count of ETFs held and a **View wallet** link.

The [Performance section](performance.md#the-performance-section-on-the-wallet) at the top of the screen charts Portfolio value against Net invested.
