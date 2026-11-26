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

## The plan

Saving a target or multipliers recalculates the plan shortly after the save (a moment later, not inside the save's answer). The plan is also computed the first time you ask for it in a new month. It also recalculates shortly after any transaction is recorded, edited, deleted or imported (for any year, since holdings count all years) and after the valuation settings change. When the plan's inputs are unchanged nothing is stored, so the history gets no duplicate entry.

- `GET /api/v1/withdrawal/plan` shows the current year's latest plan. `status` is `no-target` while the year has no target (only `year` and `status` are set), otherwise `ok`.
- With `ok` the answer has: `summary` (`target`, `withdrawn_so_far`, `projected_year_end`, `shortfall`, all EUR), `portfolio_score`, `portfolio_label` (null when no held ETF has a score and a value), `multiplier`, `plan_month`, `trigger` and `created_at` (why and when it was made), and 12 `months`.
- Each month has `kind`: `past` (only `withdrawn` matters), `current` or `future`. Current and future months have `amount`, `still_to_sell`, `planned_proceeds`, `sales` (whole `shares` at a `limit_price`, with the `amount`), `skipped` ETFs with a reason (`underpriced`, `no-valuation`, `no-limit-price`, `no-shares`) and, when no sale is suggested, `nothing_to_sell` with a reason: `no-valuation`, `target-reached`, `portfolio-underpriced`, `scaled-to-zero` or `month-covered`.
- A month whose sales net below zero after fees counts as nothing withdrawn.
- `GET /api/v1/withdrawal/plan/history` lists the current year's earlier plans, latest first, with `cursor` and `limit` (an invalid cursor or limit is 422). Each item has `snapshot_id`, `created_at`, `trigger` (`sale-recorded`, `transactions-changed`, `target-changed`, `scaling-changed`, `valuation-settings-changed`, `first-view`), `plan_month`, `target`, `withdrawn_so_far`, `projected_year_end`, `portfolio_label` and `multiplier`. A new entry appears only when something that affects the plan changed. Earlier years are not listed.

## Problems

- A year outside 2000 to 2100, a negative target, a target with more than 2 decimals, or a multiplier outside 0 to 3 or with more than 2 decimals: 422 with the offending field named, nothing saved.
- No session: 401.
