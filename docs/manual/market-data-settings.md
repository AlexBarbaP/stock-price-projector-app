# Market data settings

Two options control how the app fetches prices. You change them in the app (below) or through the API. Every call needs a logged-in session.

## Change them in the app

1. Open **Settings** and choose **Market data**. One card shows the two options, each with a help line ("How often prices are fetched from the data provider.", "Time the daily closing prices are fetched."). While they load the card shows grey rows; if they cannot be loaded it shows "Could not load the market data settings."
2. Edit **Minimum quote refresh interval** (minutes, 1 to 1440) and **Daily job time** (`HH:MM`, Europe/Amsterdam).
3. Select **Save market data settings**. A "Settings saved" toast appears at the bottom right with "Market data settings are in effect." and a **Close** button.

Leaving the interval empty shows "Enter the minutes." under it and nothing is sent. A value that is not a whole number (for example "1.5" or "15abc") shows "Enter a whole number of minutes, like 15." and nothing is sent. A job time that is not a time shows "Enter a time, like 22:00." If the API rejects a value, the message shows under that field, replacing its help line, and nothing is saved. Fix the value and save again. The daily job moves to the new job time as soon as the save succeeds.

## API

- `GET /api/v1/settings/market-data` shows them.
- `PUT /api/v1/settings/market-data` replaces both. Send the whole body:

```json
{"min_quote_interval_minutes": 15, "job_time": "18:30"}
```

| Option | Meaning | Allowed | Default |
| --- | --- | --- | --- |
| `min_quote_interval_minutes` | Minutes that must pass before a symbol's quote is fetched again. A refresh inside the interval returns the stored quote. | 1 to 1440 | 15 |
| `job_time` | Time of day (`HH:MM`, Europe/Amsterdam) when the daily price job runs. | `00:00` to `23:59` | `18:30` |

An interval outside 1 to 1440, or a `job_time` that is not `HH:MM`, gives 422 and changes nothing.

The interval applies at once to quote refreshes. Changing the job time reschedules the daily price job at once, with no restart (see [Symbols](symbols.md#the-daily-price-job)). A rejected change does not move it.

The scheduler can be turned off with the environment setting `MARKETDATA_SCHEDULER_ENABLED=false` (default on; the tests turn it off). Then no daily job, startup catch-up or automatic backfill runs.

See [Symbols](symbols.md) for refreshing quotes.

## When the provider is unavailable

The app asks Yahoo Finance for prices and limits how hard it does so. Two things can make it stop asking for a while:

- **Repeated failures.** A failed call is retried up to three times. After five calls in a row that fail, the app stops calling the provider for 15 minutes, then tries one call; if it works, normal service resumes.
- **The daily budget is spent.** The app counts every attempt of a provider operation per day (Europe/Amsterdam), and each retry is another attempt that spends one call. One attempt is one call to the provider library, which can be several web requests (an ISIN lookup can make up to 3). A name search costs up to 41 calls, or up to 123 if every attempt is retried. When the count reaches the budget, no more calls go out until the next day.

What you see meanwhile:

- Quote refreshes keep working from stored data. The price on the Symbols page is the stored quote or last close, and its data-age badge turns amber and starts with "Stale" (see [Symbols](symbols.md#the-symbols-page)).
- The daily price job records the Symbols it could not update as failed for that day.
- What you see: when the budget is spent or the breaker is open, a background price update or Backfill that is refused raises a **Price update failed** notification whose reason reads "The daily request budget for market data is used up." or "The market data provider keeps failing, so calls are paused." (not "could not be reached"), next to the **Provider limit reached** notification. The Symbols page and the Symbol screen show the stored price with the amber "Stale" badge.
- Symbol search and adding a Symbol need the provider and answer "unavailable" (503) until it is back.
- The app records one `ProviderUnavailable` event when an outage starts (once per outage, not again when a trial call fails and the pause restarts; and once per budget day). A **Provider limit reached** notification is raised for it, see [Notifications](notifications.md). After a restart the event may be recorded once more, and if the database write for it fails, it is skipped.

**Daily request budget.** The environment setting `MARKETDATA_DAILY_REQUEST_BUDGET` (default 500, must be above 0) sets the number of provider calls per day. A name search with the cap of 20 results can spend up to 41 of them (up to 123 if every attempt is retried, since each retry spends a call), so about 12 such searches use the default 500 on a good day. It is read at start-up, so restart the app after changing it. It is not on the settings screen or the API. The count is stored in the database, so a restart does not reset it.

## Prices quoted in pence

Some listings are quoted in pence (GBp, ZAc). The app shows them in pounds or rand: the currency is mapped and the prices are divided by 100. When you add a Symbol with an ISIN, the app checks it against the provider. If the provider cannot confirm it, the ISIN you gave is trusted; if the provider says the listing has another ISIN, adding is refused.
