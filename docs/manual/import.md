# Import screen

**Import** brings in a broker CSV export (DEGIRO or Interactive Brokers) as transactions in your [Wallet](wallet.md). Open it from the **Import** item in the menu. Nothing is saved until the last step, so you can leave at any point without changing your Wallet. The same flow is available through the API; see [Import session](import-session.md) for the rules behind it.

The page title is **Import transactions**, with a meta line under it: "Step 2 of 5", the file name and the detected format, joined by dots (on the first step: "Nothing is saved until you confirm in step 5"). **Cancel import** sits at the top right on every step once a file is uploaded.

A card with the five steps shows where you are: **Upload**, **Preview**, **Match**, **Duplicates**, **Confirm**. A finished step is marked done and can be pressed to go back to it. The current step is highlighted. When something stops you from leaving the current step, it is shown as blocked with a count: "3 unreadable" on Preview, "2 to resolve" on Match, "Not recognised" on Upload after a refused file, "Session expired" when the import is gone. The counts come from the API (`blockers`, `match_counts`).

The "Next, ..." hint under Upload-detected has no info icon. Each step card ends with a footer: **Back** on the left, and on the right **Continue to preview**, **Continue to match** and so on. When Continue is disabled, the reason is shown beside it, in red when something must be fixed (for example "Continue is disabled: 2 rows are unreadable." or "Continue is disabled: choose a listing for 1 product and add a symbol for 1."), and in muted text when nothing is wrong yet.

## 1. Upload

Two cards. **Upload a file** has the drop zone: drop a CSV file on it or press **Choose file**. While the file is read the button says "Reading the file…". The **Supported exports** card lists DEGIRO Transactions, DEGIRO Account statement and Interactive Brokers Flex Query, each with the header columns the app needs. The limit is 5 MB. A body far larger than that is refused at once, without being read.

After the upload the drop zone shows the **detected file**: its name, its size (for example "54 KB") and how many data lines it has, plus a green "Detected: DEGIRO Transactions" badge. The matching format is highlighted in the Supported exports card. Press **Choose another file** to pick a different one (the first import is dropped when the new file is sent), or **Continue to preview**. The reason beside Continue says "Next, every row is read and shown to you. Nothing is saved yet."

If the file is not accepted, a red message says so and ends with "Nothing was imported.":

- "The file is too large. Nothing was imported." The file is over 5 MB.
- "Unrecognised file format. Nothing was imported." The app could not tell which broker export it is. The message names the file, the closest format and the header columns of that format that the file lacks, for example "the columns ISIN and Quantity of a DEGIRO Transactions export were not found in the header row." Export the transactions list from your broker and upload that file.
- "The file could not be uploaded. Nothing was imported." Any other failure, with the reason.

The button then reads **Choose another file**; you can pick or drop another file right away.

## 2. Preview

While the preview is read, a skeleton card shows "Reading your file." with Continue off.

The header of the Preview card has count chips for the rows that are **new**, **duplicates**, **ignored** and **unreadable**. A green message says "All N rows were read" when nothing is unreadable. The **Parsed rows** table lists every row the app read: line number, type, date, product with its ISIN under the name, quantity, price, amount, fees and status. The amount is shown in its currency and the fees in theirs, which can differ. Compare it with your broker's statement. A toolbar above the table filters it: **All**, **New** or **Duplicate**, each with its count. A filter with no rows says "No row in this file has this status."

- **Ignored rows** are rows the app skips on purpose (for example lines that are not transactions, and a dividend in a currency other than EUR, shown as "Dividend in <CUR>; the app handles EUR only"). An ignored row never blocks the import. Each one is listed in the **Ignored rows** table with its line and reason.
- **Unreadable rows** are rows the app could not understand. They are listed in an **Unreadable rows** table with a red title bar: the line, the reason and the row as found in the file. A NUL character in a cell, a number of 10^12 or more, or a number that is not finite is also unreadable (a NUL shows in the reason as U+FFFD). While any row is unreadable, nothing can be imported and **Continue** stays off: fix the file, or fetch a fresh export, and press **Upload fixed file** (or **Cancel import**) to start again.

## 3. Match

The **Match products to symbols** card has a count chip row ("2 of 3 matched", or matched, choose listing, missing symbol and non-EUR counts) and one row per product, in two columns. On the left, the product: name, ISIN, the broker's exchange and its currency. On the right, what to do or what was chosen:

- **Matched.** One Symbol fits. A green "Matched" badge shows the exchange and ticker, for example "XETRA EXS5". Nothing to do. When the product has several listings, "N listings exist for this ISIN" is shown and you can change the choice.
- **Ambiguous.** Several of your Symbols fit. Each listing is a radio card with its venue, ticker and currency. Choose the right one; the match is saved when you pick it. A warning badge says "Several listings found". When the one tracked listing is on another exchange than your file names, a warning badge says **Exchange differs** over a single radio card; choose it to use it.
- **Missing.** No tracked Symbol has this ISIN. When the app can tell which listing it is, the product shows "Found: <name>, <exchange>, <ticker>, EUR" and an **Add and match** button. One click adds that listing as a Symbol and reads the preview again, so the product becomes Matched. When two or more products are missing, **Add all** does the same for every product with a suggestion; if one fails, the error shows under that product and the others still go through.
  - The app suggests a listing only when the provider has exactly one EUR listing of the ISIN on the exchange your broker used. Nothing is added until you press the button.
  - With no suggestion, the product says why: "No EUR listing found on <exchange>", "Several EUR listings found on <exchange>", "The broker exchange <code> is not known", or "Market data is unavailable right now". It then falls back to **Search and add symbol**: the [Symbols page](symbols.md) opens in a new tab, so your import stays where it is. The search opens with the product's ISIN already typed in. Add the listing there, return to the Import tab and press **Check again**. The product is matched again.
  - If the suggestions cannot be read at all, the product just shows **Search and add symbol**, without a reason.
- **Non-EUR.** The product trades in another currency ("This product trades in USD. Only EUR products can be imported."). The app only handles EUR, so this product blocks the import. Remove its rows from the file and upload it again with **Upload another file**.

When everything is matched, a green message says "Every product is matched". While something blocks the step, a red message "N products need attention" (or "N rows need attention" when only rows with money outside EUR are left) lists each reason once and says what to do. If the suggestions request answers 404 or 410 (the import session has expired or is gone), the screen shows the expired-import screen.

Each new step moves keyboard focus to its heading. Adding a symbol on this step announces nothing extra; the "Import complete" message on the confirm step is the one announced to screen readers.

**Continue** turns on only when the preview can be confirmed: every product is matched, no row has an error, and no row is non-EUR (a row whose price, amount or fees are not in EUR gets its own line; a row of a non-EUR product only gets the product's reason). Until then the reasons are listed in the message above the products, and the reason beside Continue names what is left ("Continue is disabled: choose a listing for 1 product and add a symbol for 1."). Choosing a listing works for exchange codes that contain a "/".

## 4. Duplicates

A row you imported before is a duplicate and is skipped, so uploading the same export twice, or an export that overlaps an earlier one, does not double anything. The **Skipped rows** table ("Already in your Wallet") lists the rows that will be skipped, each with the date it was first imported. If none were imported before, it says "No row in this file was imported before."

If every row is a duplicate, the step shows "Nothing new to import": all N rows are already in your Wallet, so nothing will be added or changed. The import stops here: Continue is off ("Continue is disabled: there is nothing new to add."), and the step offers **Go to Wallet** and **Upload another file**. The API refuses to confirm such an import too (409, reason "Nothing new to import.").

## 5. Confirm

The summary says how many new transactions will be added and how many duplicates skipped, with a table of new and skipped rows per product (product, listing, New, Skipped, and a Total). Rows that belong to no product, such as an account fee, are not in any product row, so when the file has any the table adds an **Account costs (no product)** row with their New and Skipped counts; the product rows and this row add up to the Total. The count comes from the API (`counts.without_product_new` and `counts.without_product_duplicate`), not from a subtraction on screen. It repeats that the import is all or nothing. Press **Confirm import**.

- **Success.** An "Import complete" card with "N transactions were added to your Wallet. M duplicates were skipped." and a green icon. Press **Go to Wallet**, or **Import another file**. The Wallet and Dashboard show the new transactions. The stepper shows every step done and the meta line says "Finished".
- **Refused.** Occasionally the server still refuses at this point, for example when a sell in the file would take a holding below zero because the export starts mid-history. The message says "Nothing was written. The import is kept.", lists each reason (each starts with the rows it covers, such as "Line 4 (...) and 2 more row(s)"; all refusals come together in one answer) and shows a **Rows refused** table with their file lines. Your Wallet is unchanged. Fix the cause (for instance, import the earlier history first) and try again.
- **Another failure, or a race.** If something else changed your Wallet at the same moment, or the call failed, a red "Nothing was written." message shows the reason with a **Try again** button. Press it to confirm again.

## Cancel and expiry

**Cancel import** throws the import away and returns you to the Upload step. Nothing was written.

An import is kept for 24 hours. If you come back later, or it was cancelled elsewhere, the screen says "This import was left open too long, so the uploaded file was discarded. Nothing was imported and your Wallet is unchanged." The card says "Import session expired", the stepper marks the step "Session expired", and nothing was imported. Press **Start a new import** and upload the file again, or **Go to Wallet**.
