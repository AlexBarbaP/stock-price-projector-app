# Market data settings

Two options control how the app fetches prices. They are kept in the API only for now; a settings screen comes later (spec 03). Every call needs a logged-in session.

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

The interval applies at once to quote refreshes. The job time is stored but has no effect yet: the daily price job is built (see [Symbols](symbols.md#the-daily-price-job)) but nothing runs it yet (task 13), so changing the time will take effect once the scheduler exists.

See [Symbols](symbols.md) for refreshing quotes.
