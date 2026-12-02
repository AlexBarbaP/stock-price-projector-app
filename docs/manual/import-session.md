# Import session

An **Import** is the first step of bringing a broker CSV export (DEGIRO or Interactive Brokers) into your [wallet](wallet.md). You upload the file, look at the preview, and either carry on or cancel. The Import screen (see [Import](import.md)) drives this API. Upload and preview write nothing to your wallet; confirming (below) does. Every call needs a logged-in session (401 without one).

## Upload

`POST /api/v1/imports` with `{"filename": "...", "content": "..."}`, where `content` is the file as text. Unknown fields are refused.

- **Size limit.** Up to 5 MB of content; larger answers `413`. A request whose declared `Content-Length` is above 31 MB (6 x 5 MB plus 1 MB: the most a 5 MB file can take once JSON-escaped) is refused with `413` before the body is read or parsed; the exact 5 MB check on the file still runs on what is read, so a file of exactly 5 MB is accepted.
- **Format detection.** The app asks each supported parser whether it recognises the file. Exactly one must claim it. If none or several do, the answer is `422` with type `unrecognised-format`, and nothing is stored. The problem also carries `closest_format` (`degiro-transactions`, `degiro-account` or `ibkr-flex`: the format whose header columns the file has the largest share of; the first registered on a tie) and `missing_columns` (that format's header columns the file lacks, as its export writes them). Both are also empty (`null` and `[]`) when several formats claim the file, since a column list only makes sense against one format. When the file has none of any format's header columns (an empty or unrelated file), `closest_format` is `null` and `missing_columns` is `[]`.
- **The file is not kept.** It is parsed and dropped when the request ends. What is stored with the Import is the parsed rows, the ignored lines, and the Row errors, each with the text of its line (`raw`, below). For an IBKR file, every account value in that text (from any `ClientAccountID` column and the BOF, BOA and EOA lines, plus anything shaped like an IBKR account number) is replaced by `****`. An unreadable row also keeps its own line of the file, and its error reason, with IBKR account values masked as `****` (any value from a `ClientAccountID` column or a BOF, BOA or EOA line that is at least 5 characters long with a letter, masked as a whole value, and anything shaped like an IBKR account number: U, DU, F or I followed by 7 to 8 digits); other text in the line stays readable, until you confirm, cancel or the Import expires after 24 hours. It is deleted with the Import on confirm, cancel or expiry (24 hours), and the content is never logged.
- Answers `201` with the preview.

## Preview

`GET /api/v1/imports/{id}` returns the same preview, also after a page reload:

- `rows`: every line turned into a transaction (`line`, kind, trade date, product, quantity, price, amount, fees, `currency`, `fees_currency`) with a `status`, `new` or `duplicate` (see below), and `imported_on` (see [Duplicates](#duplicates));
- `ignored`: lines that are not wallet transactions (deposits, interest, and so on), each with its reason; they do not block;
- `errors`: lines that could not be read, each with line number, reason and `raw`, the line as found in the file (at most 1,000 characters, a NUL shown as U+FFFD; `null` when the line is past the end of the file; for a record spanning several physical lines, only the first line). It is stored with the Import until confirm, cancel or expiry, so GET returns what POST did. `line` is the 1-based line of the file, counting the header as line 1, and is the same on each row. The `reason` does not repeat the line; read it from `line`. A row that breaks the sign rules (buy and sell need a positive quantity and price and fees of zero or more; a fee or dividend needs an amount above zero and no fees; a dividend needs a product), or whose value rounds to zero (money to 2 decimals, prices to 4, quantities to 6), is a row error. So is a row with a NUL character in any cell (the error names its line; where a reason quotes the cell, the NUL shows as U+FFFD), a quantity, price, amount or fee at or above 10^12, a number that is not finite (NaN, Infinity), a field of the wrong type, or a price and amount in different currencies. Parsing never fails with a server error on such input; it is a Row error;
- Currencies: `currency` is that of price and amount; `fees_currency` is that of the fees. They can differ, since DEGIRO charges EUR fees on a trade in another currency, and the preview shows each in its own currency.
- `counts` of `lines` (every data line the parser read: parsed, ignored and unreadable), `rows` (all readable rows), `new`, `duplicate`, `without_product_new` and `without_product_duplicate` (the new and duplicate rows that belong to no product, such as an account fee; the rows of `products` plus these add up to `new` and `duplicate`), `ignored` and `errors`, `created_at` and `expires_at`;
- `products`: the securities in the file, each with its match and its counts (see below);
- `match_counts`: the products counted by state, `total`, `matched`, `ambiguous`, `missing`, `non_eur` and `unresolved` (every product not matched). The screen reads its stepper and Match step counts from it;
- `blockers`: the same reasons as `reasons`, in the same order, each as `{step, reason, product_key}`. `step` is `preview` (row errors), `match` (a product not matched, or a row with money outside EUR) or `duplicates` (nothing new to import): the step that resolves it. `product_key` is the product's `key` when the reason is about one product, else `null`. The screen uses it to tell which step Continue stops at;
- `can_confirm` and `reasons`: false, with the reasons, while any row error exists, while a product is unmatched (`ambiguous` or `missing`) or while a product is non-EUR, or while any row has money outside EUR, or when there is nothing new to import (no row is `new`, including an empty file): the reason is "Nothing new to import.", listed last. The latter gives one reason per row, "Line N: amounts in USD; only EUR amounts can be imported."; a row of a non-EUR product gets only its product's reason.

## Products and matching

The preview lists each security in the file once, as a **product**: name, ISIN, the broker's exchange code and trade currency. Each product has a `key` (`<isin>:<broker exchange code>`), a `state`, the chosen `symbol_id` (when matched), `candidates` (your tracked [Symbols](symbols.md) with that ISIN) and a `reason` when it blocks. Matches are worked out again on every read, so adding a Symbol and reloading the preview updates them.

| State | Meaning |
| --- | --- |
| `matched` | A remembered choice applies, or exactly one tracked Symbol has the ISIN and sits on the exchange the broker code maps to. |
| `ambiguous` | You must choose: several tracked Symbols have the ISIN, or there is one but on another exchange, or the broker's exchange code is not known to the app. |
| `missing` | No tracked Symbol has the ISIN. Ask for a [listing suggestion](#listing-suggestions), or add one on the Symbols page, then read the preview again. |
| `non-eur` | The product trades in another currency. It cannot be imported. |

Each product also has `transaction_count` (its rows in this import), `new_count` and `duplicate_count`, and `listing`: the chosen listing (the same shape as a candidate: `symbol_id`, `ticker`, `name`, `exchange`, `exchange_name`, `currency`), `null` until matched. Each candidate carries its `currency` and the venue name (`exchange_name`).

An unmatched (`ambiguous` or `missing`) or `non-eur` product keeps `can_confirm` false, with one reason per product.

### Choosing a Symbol

`PUT /api/v1/imports/{id}/products/{product_key}` (the key may hold a `/`, for example in an exchange code, sent as is or as `%2F`) with `{"symbol_id": "..."}` sets the product's Symbol and answers `200` with the updated preview. Unknown fields are refused. The choice is saved at once as a **remembered mapping** for this broker format, ISIN and exchange code, so later imports of the same product match without asking. Cancelling the import keeps it.

A remembered mapping applies only while its Symbol is still tracked with that ISIN. If you remove the Symbol, the mapping stops applying and the automatic rule runs again; choose a Symbol again if needed.

### Listing suggestions

`GET /api/v1/imports/{id}/suggestions` answers `200` with `{"products": [...]}`: one entry per `missing` product, in preview order, each with the product `key`, a `suggestion` and a `reason`. A `suggestion` is a listing (ISIN, exchange, ticker, name, currency) you can add with `POST /api/v1/symbols`; then read the preview again and the product matches. `reason` explains why there is no `suggestion` and is empty when there is one.

The rule: the provider's listings of the product's ISIN are filtered to those on the Market Data exchange the broker's exchange code maps to and quoted in EUR. Exactly one is suggested. Otherwise there is no suggestion and the reason is one of "No EUR listing found on <exchange>", "Several EUR listings found on <exchange>", "The broker exchange <code> is not known" (no mapping, so the provider is not asked) or "Market data is unavailable right now". An unavailable provider is a reason, not an error: the answer is still `200`.

Suggestions are separate from the preview on purpose. Reading the preview never calls the provider; this endpoint does, on demand, with one provider search per ISIN however many products share it, and only for `missing` products. Nothing is added or saved by the call. Expired and unknown imports answer `410` and `404`. See [ADR 0043](../adr/0043-missing-product-gets-a-listing-suggestion.md).

### Refusals

| Status | Type | Meaning |
| --- | --- | --- |
| 404 | | No such product in this import. |
| 422 | `symbol-not-tracked` | That Symbol is not tracked. |
| 422 | `product-match-refused` | The product is non-EUR, the Symbol has a different ISIN, or the Symbol is not listed in EUR. The detail says which. |

Expired and unknown imports answer `410` and `404` as before.

## Duplicates

Each row has a fingerprint. A row whose fingerprint is already stored on a transaction of the same broker format is a **duplicate**: it was imported before, so confirm skips it. The preview shows it as `duplicate`, all others as `new`. A row repeated inside one file counts as a duplicate of its first occurrence. Duplicates never block confirming, unless every row is one (see [Confirm](#confirm)). Statuses are worked out again on every read.

A duplicate row carries `imported_on`: the date (Europe/Amsterdam) the Transaction it matches was first imported. It is `null` for a new row, for a repeat of an earlier row of the same file, and for a Transaction written before the app kept this date. Editing a Transaction keeps its date.

## DEGIRO Transactions

The DEGIRO Transactions export (one line per buy or sell) is read by its own parser. It was built on synthetic data written from DEGIRO's documented format, not on a real export. Ticket 05-09 checks it against real anonymised samples, and the columns below may need adjusting then.

- **Format.** Comma-separated, dates as `dd-mm-yyyy`, numbers with a dot for thousands and a comma for decimals (`1.035,40`). A byte-order mark and CRLF line endings are fine.
- **Headers.** English or Dutch, matched by name, in any order. English: Date, Time, Product, ISIN, Reference exchange, Venue, Quantity, Price, Local value, Value EUR, Exchange rate, Transaction and/or third party fees EUR, Total EUR, Order ID, and optionally AutoFX Fee (also read as `AutoFX costs`). Dutch: Datum, Tijd, Product, ISIN, Referentiebeurs (or Beurs), Uitvoeringsplaats, Aantal, Koers, Lokale waarde, Waarde EUR, Wisselkoers, Transactiekosten en/of kosten van derden EUR, Totaal EUR, Order-ID, and optionally AutoFX-kosten. DEGIRO leaves the header of each currency column empty; that column belongs to the named column before it. Required: date, product, ISIN, reference exchange, quantity, price, local value and fees. Any other column is an error ("Unknown column"), as is a missing required one. Only English and Dutch headers are read, so if your DEGIRO account is set to Spanish, switch DEGIRO to English before exporting the Transactions file (the Account statement's descriptions, unlike its headers, are also read in Spanish).
- **Wrapped lines.** DEGIRO wraps a long product name onto the next line, with only that text filled and every other cell empty. The app joins it (with a space) to the line before, and the row keeps the first line's number. A wrapped line right after the header, or one with any other cell filled, stays a row error.
- **Local value.** Its currency comes from its own currency column and must equal the price currency, else the row is a Row error. Its sign must be opposite to the quantity: a buy pays (negative), a sell receives (positive); zero is refused.
- **Numbers.** Only ASCII digits are accepted, in numbers and dates.
- **Buy or sell.** The sign of the quantity decides: negative is a sell, otherwise a buy. The quantity, price and amount are stored as positive numbers.
- **Fees.** DEGIRO writes fees as negative numbers; the parser stores them as positive fees. An empty fee is zero.
- **AutoFX fee.** The optional AutoFX Fee column (DEGIRO's currency-conversion charge, always in EUR) is added to the transaction fee, so a row's fees are transaction fee + AutoFX. Empty means zero, and a file without the column works as before. A positive AutoFX fee is a Row error (a refund, as below). A non-zero AutoFX fee next to a fee in a currency other than EUR is also a Row error, because the two cannot be added.
- **Exchange code to MIC.** The reference exchange code (for example `EAM`) is mapped to a market identifier (MIC, for example `XAMS`) so the product can be matched to a tracked Symbol. An empty or unknown code maps to nothing, so the preview asks you to choose the Symbol ([Products and matching](#products-and-matching)).
- **Refunds are Row errors.** A positive fee is a refund. A Parsed row holds only fees of zero or more, and dropping the refund silently would misstate your cost. The row is a Row error, which blocks confirm until you look at the file.
- **Duplicates.** Each row's fingerprint is `degiro_import|date|ISIN|kind|quantity|amount|n`. Identical rows on the same day get 1, 2, ... as `n`, so two real identical fills are kept and re-uploading the same file is skipped as duplicates. The order ID is not part of it. The amount and quantity are taken as stored (2 dp and 6 dp), so a re-export with more or fewer decimals of the same row is still a duplicate. A row that is a Row error takes no `n`. Note: a database that already holds an import of a file with more than 2 dp amounts (for example an old scaled test sample) may not recognise a re-import as duplicates.

## DEGIRO Account statement

The DEGIRO Account statement (all cash movements) is read by its own parser, to pick up the fees and dividends that the Transactions export does not carry. It was built on synthetic data and then checked against a real anonymised export (ticket 05-09), which was in Spanish; the Spanish descriptions below come from that sample.

- **Headers.** English or Dutch, matched by name, in any order. English: Date, Time, Value date, Product, ISIN, Description, FX, Change, Balance, Order Id. Dutch: Datum, Tijd, Valutadatum, Product, ISIN, Omschrijving, FX, Mutatie, Saldo, Order-ID. DEGIRO leaves the header of the currency column empty; it follows Change (the amount and currency may come in either order). Required: date, description, change, ISIN, product and **Order Id**. A file without an Order Id column is refused with a header error, because the parser could not tell which fees the Transactions export already counts.
- **Wrapped lines.** DEGIRO wraps a long description (or product name) onto the next line, with only that text filled and every other cell empty. The app joins it (with a space) to the line before, and the row keeps the first line's number. A wrapped line right after the header, or one with any other cell filled, stays a row error.
- **Rows kept.** Fees (descriptions with the whole words fee, fees, costs, stamp duty, or their Dutch forms zegelrecht and kosten, so "Coffee refund" is no fee; `kosten` also ends a compound such as Valutakosten), including currency-conversion fees in both languages (for example "Currency Conversion Fee" and "Valutakosten"). Dividends are kept at the gross amount, in EUR only; a non-EUR dividend is ignored only after it passes the ISIN and sign checks. A fee is stored as a positive amount; a fee without an ISIN is an account-level fee.
- **Descriptions.** Read in English, Dutch and Spanish; each Spanish description gets the row kind of its English equivalent:
  - `Comisión de conectividad con el mercado`: a fee (market connectivity fee).
  - `Dividendo`: a dividend.
  - `Retención del dividendo`: an ignored row (withholding tax).
  - `Ingreso Cambio de Divisa` and `Retirada Cambio de Divisa`: ignored rows (currency conversion).
  - `Transferir desde/a su Cuenta de Efectivo en flatexDEGIRO Bank`: an ignored row (cash sweep).
  - `Ingreso`: an ignored row (deposit).
- **Rows ignored, each with its reason.**
  - Any row with an Order Id: the trade and its fees come from the Transactions export, so keeping them here would count a fee twice.
  - Withholding tax (Dividend Tax / Dividendbelasting): it is not modelled, so dividends are gross.
  - A dividend in a currency other than EUR (for example USD): the reason is "Dividend in <CUR>; the app handles EUR only". It does not block confirm; the dividend is simply not imported.
  - Deposits, withdrawals, cash sweeps, currency conversions (debit and credit lines) and interest: none is a transaction.
- **Row errors.** A description the parser does not know; a positive fee (a refund, as in the Transactions export); a zero fee; a missing or invalid date, amount, currency or ISIN; a dividend without a product; a fee that names a product but has no ISIN; a row with the wrong number of fields or a NUL character; an unknown column. A Row error blocks confirm.
- **No exchange.** The statement has no exchange column, so each product has an empty exchange code and the preview asks you to choose its Symbol ([Products and matching](#products-and-matching)). You match each product once; the mapping is remembered under the empty code. A product's currency is taken from the cash movement, since the statement shows no trade currency; a product takes the currency of its first row, and a later row in another currency keeps its own, so confirm names it. Only ASCII digits are accepted in numbers and dates.
- **Importing both files.** Import the Transactions file and the Account file one after the other, in either order, as two import sessions. The Transactions file carries each trade with its fee; the Account file adds only rows without an Order Id, so no fee is counted twice. The two files use different row kinds, so one never marks the other's rows as duplicates.
- **Duplicates.** Each row's fingerprint is `degiro_import|date|ISIN|kind||amount|n` (empty ISIN for an account-level fee, empty quantity). Identical rows on the same day get 1, 2, ... as `n`, so re-uploading the same file is skipped as duplicates. The amount is taken as stored (2 dp) and a Row error takes no `n`. Note: a database that already holds an import of a file with more than 2 dp amounts (for example an old scaled test sample) may not recognise a re-import as duplicates.

## IBKR Flex Query

The Interactive Brokers Flex Query CSV is read by its own parser (`ibkr-flex`). It was built on IBKR's documented layout. Two real anonymised Flex exports (ticket 05-09) confirmed that layout, so the columns below stand. The anonymiser keeps CurrencyPrimary and IBCommissionCurrency as they are (see [Preparing broker samples](preparing-broker-samples.md)).

- **Set up the query.** In IBKR's Flex Queries, create an Activity Flex Query with the **Trades** and **Cash Transactions** sections, format CSV, with section headers on (the file then has `BOF`, `BOA`, `BOS`, `EOS`, `EOA` and `EOF` boundary lines, which are skipped, as are blank lines). Dates as `yyyyMMdd` or `yyyy-MM-dd`. A header row can repeat; each one starts a new section.
- **Trades columns.** Required: CurrencyPrimary, Description, ISIN, ListingExchange, TransactionID, TradeDate, Buy/Sell, Quantity, TradePrice, IBCommission. Accepted optional: ClientAccountID, AssetClass, Symbol, Conid, Proceeds, NetCash, IBCommissionCurrency. Only stocks and ETFs (AssetClass STK) are read; the commission must be in the trade currency.
- **Cash Transactions columns.** Required: CurrencyPrimary, Description, TransactionID, Date/Time, Amount, Type. Accepted optional: ClientAccountID, AssetClass, Symbol, Conid, ISIN, ListingExchange. A dividend also needs ISIN and ListingExchange.
- **Numbers.** Only ASCII digits (0-9) are accepted in numeric cells; other digit characters are a Row error.
- **Unknown columns.** Any other column is a Row error on its header line ("Unknown column: ..."), as is a missing required one. The rows under it are still read.
- **Buy or sell.** `Buy/Sell` decides. A sell has a negative Quantity; a wrong sign is a Row error. IBCommission is negative or zero in IBKR files and is stored as a positive fee. A positive IBCommission is a Row error ("IBCommission is positive; IBKR writes a commission as zero or negative.").
- **Cash rows.** `Dividends` become dividends (gross, amount only) and `Other Fees` become fees. An Other Fees amount must be a charge (negative) that is at least one cent: a positive amount ("Other Fees Amount is positive; only a charge (negative) is read.") or one that rounds to zero cents ("Other Fees Amount rounds to zero cents.") is a Row error with that reason. Deposits/Withdrawals, Broker Interest Received or Paid and Withholding Tax are ignored rows, each with its reason. Any other type is a Row error.
- **Dividend product.** A dividend's Description is event text, so its product is named by its Symbol.
- **Exchange code to MIC.** ListingExchange (for example `AEB`) is mapped to a market identifier (MIC, for example `XAMS`) for the common European exchanges. An empty code, an unknown code and the US codes map to nothing, so the preview asks you to choose the Symbol ([Products and matching](#products-and-matching)).
- **Non-EUR trades.** They are parsed; they are blocked later, at matching.
- **Duplicates.** Each row's fingerprint is the source plus its TransactionID. A TransactionID that repeats within the file is a Row error, not a duplicate; one already stored is a duplicate as usual.

## Confirm

`POST /api/v1/imports/{id}/confirm` (no body) writes every `new` row as a transaction (an import with no `new` row cannot be confirmed; see Refusals), with source `DEGIRO import` or `IBKR import` and its fingerprint, and then deletes the import. It is all or nothing: if any row is refused, nothing is written and the import stays. The same rules as adding a transaction by hand apply (for example a sale cannot take a holding below zero). Fees without a product are written with no Symbol. Writing is one insert however many rows there are (no row limit from the database's parameter limit). Answers `200` with `{"written": n, "skipped": m}` (`skipped` is the duplicates). If every row was a duplicate, `written` is 0 and the import is still deleted.

### Refusals

| Status | Type | Meaning |
| --- | --- | --- |
| 409 | `import-not-confirmable` | Nothing was written and the import is kept. `reasons` lists why: the preview's reasons while `can_confirm` is false, or there is nothing new to import (reason "Nothing new to import."; before, this answered 200 with `written: 0`), or a transaction or holding rule refused rows (for example a sale below zero, or a matched Symbol no longer tracked). `reasons` name file lines ("Line N (...)"), while `rows` gives the positions, from 1, of those rows in the preview's `rows`, so the two numberings differ. Match them with the `line` field of each preview row. `rows` is empty for preview-level reasons. Every refusal reason starts with its rows: "Line N (what on date) and K more row(s): ..." names the first row and counts the rest. Confirm collects all refusals (rows a transaction rule refuses, untracked Symbols, and holding rules) before answering, so one answer lists them all. |
| 409 | | "The wallet changed meanwhile; nothing was written. Try again." Another change touched the same Symbol or wallet at the same time. Confirm again; rows written by the other change are then skipped as duplicates. |
| 410 / 404 | | Expired or unknown import, as above. |

Rows a transaction rule refuses, untracked Symbols and the holding rules are all collected and answered together, each reason prefixed by its rows, so one refusal never hides another. Confirming also publishes one `TransactionsImported` event (none when nothing was written).

## Cancel

`DELETE /api/v1/imports/{id}` removes the import and changes nothing else. Fix the file and upload again.

## Expiry

An unconfirmed import lives 24 hours from creation. Expired imports are deleted the next time you start an import. Reading or cancelling an expired one answers `410`; one already deleted answers `404`.

## Problems you can get

| Status | Type | Meaning |
| --- | --- | --- |
| 422 | `unrecognised-format` | The file is not in a supported format, or matched more than one. Nothing was stored. |
| 413 | | The content is over 5 MB. |
| 410 | `import-expired` | The import is older than 24 hours. Start a new one. |
| 404 | | No such import (never existed, cancelled or purged). |
