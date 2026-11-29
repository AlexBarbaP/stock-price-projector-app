# Symbols

A **Symbol** is one ETF listing on one exchange that you track: ISIN + exchange + ticker. The same ETF on two exchanges is two symbols. Only listings priced in EUR are supported.

You manage Symbols on the **Symbols page** (next section) or through the API (the sections after it). Every call needs a logged-in session. The [Symbol screen](symbol-screen.md) shows one Symbol with its price chart.

## The Symbols page

Open it from the **Search symbols** button on the Dashboard header, the **Search symbols** entry in the sidebar, or at `/symbols`.

**Header.** The title "Symbols" and, beside it, the data-age badge "Prices as of 21 nov, 18:35": the oldest Latest price as-of over all added symbols (from `prices_as_of` of `GET /api/v1/symbols`, so it does not depend on how many pages are loaded). It turns amber ("Stale: prices from ...") when the opening refresh marked any symbol stale. With no added symbols, or none with a price, the badge is left out. There is no symbol count.

**Quotes refresh when you open the page.** Opening it refreshes every symbol's quote once (see "Refreshing quotes" below; symbols inside the minimum quote interval are not fetched again). The list shows at once; when the refresh answers, the list is read again, so the prices shown are always the list's own (the refresh only tells which symbols are stale). A failed refresh keeps the stored price and marks that row **Stale**.

### Find a listing to add

A card with a search box (name, ticker or ISIN). The help line under the label reads "Add the exact listing you hold: the same fund can trade on several exchanges and in several currencies. Only EUR listings can be added." Search starts after 2 characters and a short pause. The box has no built-in clear cross.

- **Empty search.** A dashed block "Search to add a symbol": type a fund name, a ticker or an ISIN, and matching listings appear there.
- **Searching.** The results table appears with grey placeholder rows and "Searching listings...".
- **Results.** A table headed "3 listings for "<text>". The same fund appears once per exchange." with columns Fund (name, ISIN beneath), Exchange, Ticker, Currency and an action. The exchange shows as "XETRA (XETR)": its name and the code in brackets; when the API sends only one string (a code the app does not know) that string is shown alone. The currency is a badge (red when the listing is refused). The action is:
  - **Add**: adds that exact listing. The "Symbol added" toast appears ("<name> · <exchange> · EUR. Loading full price history in the background."), the Added symbols list updates and the result then shows **Added**.
  - **Added** (green badge): you already track it.
  - **Add** disabled with the refusal reason beside it, for example "Only EUR listings can be added".
- **No results.** A dashed block "No listings found for "<text>"" with advice (check the spelling, try the ticker or part of the fund name; only listings the market data provider knows can be added) and a **Clear search** button, which empties the box and puts the cursor back in it.
- **Errors.** A red alert above the results: "This listing is already added." for 409, the refusal text for other failed adds, or the provider's error message when the search itself fails. Typing in the box clears the previous refusal.

### Added symbols

A card titled "Added symbols" with the note "Sorted by name". One row per tracked listing; one ETF on two exchanges is two rows. Columns:

- **Symbol**: the name (a link to the [Symbol screen](symbol-screen.md)) with the ISIN beneath. The header carries the ascending-sort mark; the order is fixed by the API, so it is not a button.
- **Exchange**: name and code as in the search results ("XETRA (XETR)").
- **Ticker**.
- **Last price**: euro in Dutch format ("€ 98,31"); "–" with no price.
- **As of**: the date and time of the last price (Amsterdam time, for example "21 nov, 18:35"; "–" with no price), followed by badges when they apply: **Backfilling history** (blue; the history is Pending or Backfilling), **History failed** (red) and **Stale** (amber; the last quote refresh failed and the stored price is shown). A complete history shows no badge. While any symbol is Pending or Backfilling the list reloads every 3 seconds, so the badge goes away by itself.
- **Remove** (the last column, heading "Actions" for screen readers).

The row of the symbol you just added is highlighted until the next add.

- **Remove.** Press **Remove** on a row: a confirm dialog "Remove <name>?" says "Its stored prices are deleted too." Choose **Confirm remove** or **Cancel**. A failed remove (for example a symbol with transactions) shows its message inside the dialog. Keyboard focus moves into the dialog and back to **Remove** when it closes.
- **Load more** appears under the table when there are more than 100 symbols; the list otherwise loads in one request.
- While the list first loads you see three grey placeholder rows. With no symbols you see "No symbols yet" and "Search above to add one."; a failed load shows "Could not load symbols."

## Adding a symbol

`POST /api/v1/symbols` with the ISIN, exchange and ticker. The app asks the market-data provider about that listing again, so the name and currency always come from the provider, not from what you typed. On success you get the new symbol back (name, currency, backfill state) and its address in the `Location` header.

A new symbol has the backfill state `pending`: its price history has not been fetched yet. The states are `pending`, `backfilling`, `complete` and `failed` (see "Price history and backfill" below).

The backfill starts by itself right after the add is saved; you do nothing. Expect `pending`, then `backfilling`, then `complete` (or `failed`). When the app starts, it also resumes any backfill that is `pending`, `backfilling` or `failed`.

Refused additions:

- **Not EUR (422):** "Only EUR listings can be added". Pick the EUR listing of the same ETF instead.
- **Already added (409):** "This listing is already added." The same ISIN on the same exchange and ticker cannot be added twice.
- **Invalid ISIN or empty fields (422):** the request says which field is wrong.
- **Provider could not resolve the listing, or returned a different one (502):** check the ISIN, exchange and ticker.
- **Provider unavailable (503):** try again later.

## Searching

`GET /api/v1/symbols/search?q=...` asks the market-data provider for listings. It matches name, ticker or ISIN. `q` needs at least 2 characters (shorter gives 422). You get at most 20 results.

Each result shows the ISIN, exchange (with `exchange_name`), ticker, name and currency, plus the provider's first trading date when it reports one, plus whether it can be added:

- `can_add: true`: an EUR listing you have not added yet.
- `can_add: false` with reason "Only EUR listings can be added": the listing is priced in another currency.
- `can_add: false` with reason "Already added": you track this listing; the result carries the existing symbol's ID (`symbol_id`).

One ISIN on two exchanges shows as two results, each with its own status. An ISIN search also shows the fund's other listings, EUR ones included (for example Xetra or Amsterdam next to the London one): after the ISIN hit the app searches once by the fund's name and keeps the listings with the same provider name, giving them the ISIN you searched. A different share class (another name) is not included. These extra listings are matched by name, not confirmed by the provider as having that ISIN. If the name search fails, you still get the ISIN hit. Name and ticker searches do not add the fund's other listings. They do apply the same name rule to each result whose ISIN the provider's ISIN search does not list: when its provider name equals the name of the listing that ISIN search does find, the ISIN is accepted (a few more provider calls for each such result). See [ADR 0042](../adr/0042-isin-search-follows-up-with-a-name-search.md). Search has no stored fallback: if the provider fails or is unavailable, search answers 503 "Symbol search is unavailable right now." (Adding a symbol differs: 502 for a provider error, 503 when the provider is unavailable.)

## Looking at symbols

- `GET /api/v1/symbols` lists the added symbols sorted by name (then ID), in pages (`limit`, `cursor`; a cursor from before this change is refused as invalid). Each symbol carries `exchange_name` beside `exchange`. The answer also has `prices_as_of` beside the cursor page: the oldest `latest_price.as_of` (Latest price as-of) over all added symbols (not just the page), or `null` when none has a price. The Symbols page header shows it.
- `GET /api/v1/symbols/{id}` shows one; an unknown ID gives 404 "Symbol not found."

Both show the symbol's **latest price** (see "Latest price and quotes" below).

## Removing a symbol

`DELETE /api/v1/symbols/{id}` removes it (204). An unknown ID gives 404. Removing a symbol also deletes its stored prices and its stored quote.

A symbol that has transactions cannot be removed: the app refuses with 409 "This symbol has transactions and can't be removed". Delete its transactions first, then remove the symbol.

## Price history and backfill

A symbol's price history is its daily adjusted closing prices, from its first trading day. Loading all of it is the **backfill**. The backfill state on a symbol tells you where it stands:

- `pending`: just added, nothing fetched. The symbol may already show a first trading date: the provider's hint (Yahoo `firstTradeDate`), kept from the add. The backfill overwrites it with the real first stored day.
- `backfilling`: the app is downloading the history from the provider right now; the provider's first-trading-date hint, if any, is still shown meanwhile.
- `complete`: the whole history is stored. The symbol then shows its first trading date and when the backfill finished.
- `failed`: the provider was unavailable, returned an error, or had no history. Running the backfill again retries it; it never stores a day twice.

The backfill only stores completed trading days: it stops at the newest day whose daily job time has passed. Today's price, while the day is not yet due, is not stored; the daily job fetches it later. If the provider has nothing up to that day, the backfill fails.

Backfills start automatically after you add a symbol and at app start. One symbol is never backfilled twice at once.

**Quoted closes after the upgrade.** Besides the adjusted close, the app now stores each day's Quoted close (the price as quoted that day, never adjusted afterwards). Days stored before this upgrade have none. When the app starts, it fills them by itself, before the daily catch-up: every symbol with a stored day that lacks a Quoted close is backfilled again, with one history download per symbol. It is reported like a backfill: the symbol goes from Complete to Backfilling history and back to Complete, or to Failed (with a Price update failed notification) if the download fails; the daily job then retries a Failed one. You do nothing. Until a day is filled, Box 3, the baseline and past Portfolio value show missing prices for it; the adjusted close never stands in. Once every stored day has its Quoted close, the fill downloads nothing. The app also remembers, per symbol, the newest day a fill covered (the newest day the provider returned). A day still without a Quoted close up to that day is one the provider cannot give, so a later start does not download that symbol again; only a day stored after it is tried. A symbol whose history the provider can no longer return at all (for example a delisted one) stays Complete with its stored days, with no Failed state and no notification, and is asked once. If that one download itself fails with a provider error, the symbol becomes Failed like any backfill.

## Reading prices

`GET /api/v1/symbols/{id}/prices?from=2024-01-01&to=2024-12-31` returns two parallel arrays, sorted by date:

```json
{"dates": ["2024-01-02", "2024-01-03"], "closes": ["101.2500", "101.8000"]}
```

- `closes` are adjusted closes, decimal strings with 4 decimal places.
- `from` and `to` are optional. The range is clamped to the symbol's first trading date and today, so you never get days outside the stored history. A symbol with no history yet gives empty arrays.
- `from` after `to` gives 422.
- An unknown symbol ID gives 404 "Symbol not found."

## Latest price and quotes

The list and the detail show `latest_price`, the newer of the symbol's stored quote and its last stored close:

```json
{"price": "101.8000", "as_of": "2024-01-03T16:30:00Z", "source": "close", "data_age_seconds": 86400}
```

- `price` is in euro, 4 decimal places.
- `source` is `quote` or `close`. A close counts as of 17:30 Amsterdam time (the session close) on its day, so a quote taken earlier that day is older than the close; if a quote is exactly as new, the quote wins.
- `data_age_seconds` is how old the price is now.
- `latest_price` is `null` when the symbol has neither a quote nor any stored close (for example a new symbol that is still `pending`).

Reading never calls the provider, so a quote only appears after you refresh.

### Refreshing quotes

- `POST /api/v1/symbols/{id}/quote/refresh` refreshes one symbol (404 for an unknown ID).
- `POST /api/v1/symbols/quotes/refresh` refreshes every added symbol.

Each answer has the symbol ID, its `latest_price` and `stale`. A symbol whose stored quote is younger than the **minimum quote interval** (see [Market data settings](market-data-settings.md)) is not fetched again; its stored quote comes back. If the provider fails or is unavailable, the call still succeeds: you get the stored price (the quote, otherwise the last close) with `stale: true`. A quote in a currency other than EUR is refused: it is not stored, and the symbol is flagged stale with its stored price. When the provider is unavailable, the remaining symbols are marked stale without more calls.

Quotes are not refreshed on a schedule, and the real provider adapter is not wired yet (task 03), so refreshing works only against the provider the app is configured with.

## The daily price job

The daily price job keeps stored prices current. It runs by itself inside the app: every day at the job time (see [Market data settings](market-data-settings.md); Europe/Amsterdam), and once when the app starts. It has no screen or endpoint. A run missed while the laptop slept is still run if it is less than a day late. While the app is off nothing runs; the startup run catches up the missed days. If a run fails it is reported and the app carries on.

A run works like this:

- A trading day is any weekday (Europe/Amsterdam); public holidays are not known, so a weekday with no price from the provider is skipped without error.
- A day is due once the job time (see [Market data settings](market-data-settings.md)) has passed. If the app was off for days, the run catches up: it handles every missed weekday, oldest first.
- The first run of a catch-up asks the provider once per symbol for everything after its last stored day. Prices for days that are not due yet are not stored. Later days need no provider call.
- Each trading day is recorded once. A day that succeeded is never redone, even if two runs overlap.
- A run fails only if every symbol failed. If only some failed, the run still succeeds and those symbols catch up next time. A failed day stops the catch-up and is retried at the next run.
- Each day announces the symbols updated, and the symbols that failed (which can raise a notification). Logs show duration and counts, never prices.
