# Withdrawal

The withdrawal inputs are your Yearly target for each calendar year and the multipliers that scale a month's amount by the portfolio label. There is no screen yet; use the API. Every call needs a logged-in session; without one the answer is 401.

## Yearly target for a year

- `GET /api/v1/withdrawal/years/{year}` shows the year (2000 to 2100). A year with no target set still answers 200, with `target` null and `dividends_count` true.
- `PUT /api/v1/withdrawal/years/{year}` saves the target and answers with the same body as the GET. Send the whole body:

```json
{"target": "12000.00", "dividends_count": true}
```

| Field | Meaning | Allowed | Default |
| --- | --- | --- | --- |
| `target` | The amount in EUR you want to withdraw in the year. Soft: missing it is allowed. | 0 or more, up to 2 decimals | none until saved |
| `dividends_count` | Whether dividends received count as withdrawn. | true or false | true |

The answer also has `previous_target`, last year's target, null when last year has none. It is only for prefilling a form: a new year never copies it, and `previous_target` cannot be sent.

## Multipliers by portfolio label

- `GET /api/v1/withdrawal/settings` shows them.
- `PUT /api/v1/withdrawal/settings` replaces all three and answers with the saved values:

```json
{"scaling": {"overpriced": "1.50", "on_price": "0.75", "underpriced": "0.00"}}
```

| Label | Default | Allowed |
| --- | --- | --- |
| `overpriced` | 1.50 | 0 to 3, up to 2 decimals |
| `on_price` | 0.75 | 0 to 3, up to 2 decimals |
| `underpriced` | 0.00 | 0 to 3, up to 2 decimals |

Values are always shown with two decimals, so what you save reads back the same.

## Problems

- A year outside 2000 to 2100, a negative target, a target with more than 2 decimals, or a multiplier outside 0 to 3 or with more than 2 decimals: 422 with the offending field named, nothing saved.
- No session: 401.
