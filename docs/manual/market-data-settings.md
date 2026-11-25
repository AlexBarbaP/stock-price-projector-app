# Market data settings

Two options control how the app fetches prices. You change them in the app (below) or through the API. Every call needs a logged-in session.

## Change them in the app

1. Open **Settings** and choose **Market data**.
2. Edit **Minimum quote refresh interval (minutes)** (1 to 1440) and **Daily job time (Europe/Amsterdam)** (`HH:MM`).
3. Select **Save**. A "Settings saved" message appears at the bottom right; close it with its x button.

If the API rejects a value, the message shows under that field and nothing is saved. Fix the value and save again. The daily job moves to the new job time as soon as the save succeeds.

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
- **The daily budget is spent.** The app counts every request it sends to the provider, retries included, per day (Europe/Amsterdam). When the count reaches the budget, no more requests go out until the next day.

What you see meanwhile:

- Quote refreshes keep working from stored data. The price on the Symbols page is the stored quote or last close, and its data-age badge turns amber and starts with "Stale" (see [Symbols](symbols.md#the-symbols-page)).
- The daily price job records the Symbols it could not update as failed for that day.
- Symbol search and adding a Symbol need the provider and answer "unavailable" (503) until it is back.
- The app records one `ProviderUnavailable` event when the pause starts (once per pause, and once per budget day). A **Market data unavailable** notification is raised for it, see [Notifications](notifications.md). After a restart the event may be recorded once more, and if the database write for it fails, it is skipped.

**Daily request budget.** The environment setting `MARKETDATA_DAILY_REQUEST_BUDGET` (default 500, must be above 0) sets the number of provider requests per day. It is read at start-up, so restart the app after changing it. It is not on the settings screen or the API. The count is stored in the database, so a restart does not reset it.
