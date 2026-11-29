# Import screen

**Import** brings in a broker CSV export (DEGIRO or Interactive Brokers) as transactions in your [Wallet](wallet.md). Open it from the **Import** item in the menu. Nothing is saved until the last step, so you can leave at any point without changing your Wallet. The same flow is available through the API; see [Import session](import-session.md) for the rules behind it.

A row of five steps at the top shows where you are: **1. Upload**, **2. Preview**, **3. Match**, **4. Duplicates**, **5. Confirm**. Use **Continue** and **Back** to move between steps. **Cancel import** is on every step after the upload.

## 1. Upload

Drop a CSV file on the dashed area, or press **Choose a file**. The supported exports are DEGIRO Transactions, DEGIRO Account statement and Interactive Brokers Flex Query CSV files. The limit is 5 MB. A body far larger than that is refused at once, without being read.

After the upload the screen says which format it detected (for example "Detected: DEGIRO Transactions"). Press **Continue**.

If the file is not accepted, a red message says so and ends with "Nothing was imported.":

- "The file is too large (the limit is 5 MB)." The file is over 5 MB.
- "Unrecognised file format." The app could not tell which broker export it is.

You can pick or drop another file right away.

## 2. Preview

The Preview lists every row the app read from the file, with its line number, type, date, product, ISIN, quantity, price, amount, fees and status. The amount is shown in its currency and the fees in theirs, which can differ. Compare it with your broker's statement. Above the table, four counts show how many rows are **new**, **duplicates**, **ignored** and **unreadable**.

- **Ignored rows** are rows the app skips on purpose (for example lines that are not transactions, and a dividend in a currency other than EUR, shown as "Dividend in <CUR>; the app handles EUR only"). An ignored row never blocks the import. Each one is listed as "Line N: reason".
- **Unreadable rows** are rows the app could not understand. Each is listed as "Line N: reason". A NUL character in a cell, a number of 10^12 or more, or a number that is not finite is also unreadable (a NUL shows in the reason as U+FFFD). While any row is unreadable, nothing can be imported and **Continue** stays off: fix the file, or fetch a fresh export, and upload it again (**Cancel import** first).

## 3. Match

Each product in the file is matched to a [Symbol](symbols.md) you track. Each product shows its name, ISIN, the broker's exchange and its currency, plus one of these states:

- **Matched.** One Symbol fits. The exchange and ticker are shown, for example "Matched: XETRA (EXS5)". Nothing to do. When the product has several listings, you can change the choice of a matched product with the radio buttons, as for an ambiguous one.
- **Ambiguous.** Several of your Symbols fit. Choose the right listing with the radio buttons. The match is saved when you pick it.
- **Missing.** No tracked Symbol has this ISIN. When the app can tell which listing it is, the product shows "Found: <name>, <exchange>, <ticker>, EUR" and an **Add and match** button. One click adds that listing as a Symbol and reads the preview again, so the product becomes Matched. When two or more products are missing, **Add all** does the same for every product with a suggestion; if one fails, the error shows under that product and the others still go through.
  - The app suggests a listing only when the provider has exactly one EUR listing of the ISIN on the exchange your broker used. Nothing is added until you press the button.
  - With no suggestion, the product says why: "No EUR listing found on <exchange>", "Several EUR listings found on <exchange>", "The broker exchange <code> is not known", or "Market data is unavailable right now". It then falls back to **Search and add symbol**: the [Symbols page](symbols.md) opens in a new tab, so your import stays where it is. Add the listing there, return to the Import tab and press **Check again**. The product is matched again.
  - If the suggestions cannot be read at all, the product just shows **Search and add symbol**, without a reason.
- **Non-EUR.** The product trades in another currency. The app only handles EUR, so this product blocks the import. The reason is shown under it. Remove its rows from the file and upload it again.

If the suggestions request answers 404 or 410 (the import session has expired or is gone), the screen shows the expired-import screen.

Each new step moves keyboard focus to its heading. Adding a symbol on this step announces nothing extra; the "Import complete" message on the confirm step is the one announced to screen readers.

**Continue** turns on only when the preview can be confirmed: every product is matched, no row has an error, and no row is non-EUR (a row whose price, amount or fees are not in EUR gets its own line; a row of a non-EUR product only gets the product's reason). Until then, the reasons are listed under the products and rows. Choosing a listing works for exchange codes that contain a "/".

## 4. Duplicates

A row you imported before is a duplicate and is skipped, so uploading the same export twice, or an export that overlaps an earlier one, does not double anything. This step lists the rows that will be skipped. If none were imported before, it says "No row was imported before." If every row is a duplicate it says "Nothing new to import". The API now also refuses to confirm such an import (409, reason "Nothing new to import."); the screen is brought in line by a later ticket.

## 5. Confirm

The summary says how many new transactions will be added and how many duplicates skipped. Press **Confirm import**.

- **Success.** "Import complete" with "N transactions added, M skipped." Press **Go to Wallet**. The Wallet and Dashboard show the new transactions.
- **Every row is a duplicate.** The button reads **Finish** instead. It adds nothing and shows "Nothing new to import".
- **Refused.** Occasionally the server still refuses at this point, for example when a sell in the file would take a holding below zero because the export starts mid-history. The message says "Nothing was written. The import is kept.", lists each reason (each starts with the rows it covers, such as "Line 4 (...) and 2 more row(s)"; all refusals come together in one answer) and shows a table of the refused rows with their file lines. Your Wallet is unchanged. Fix the cause (for instance, import the earlier history first) and try again.
- **A race.** If something else changed your Wallet at the same moment, the app shows the error with a **Try again** button. Press it to confirm again.

## Cancel and expiry

**Cancel import** throws the import away and returns you to the Upload step. Nothing was written.

An import is kept for 24 hours. If you come back later, or it was cancelled elsewhere, the screen says "This import expired or no longer exists. Nothing was imported." Press **Start again** and upload the file again.
