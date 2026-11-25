# Valuation

Two read-only endpoints project a Symbol's price to the end of a sell window. Every call needs a logged-in session. There is no screen yet; the Symbol screen gets one in a later ticket of spec 08.

## Projection

`GET /api/v1/valuation/symbols/{id}/projection`

It runs the four models on the Symbol's stored closes and returns, for the chosen analysis period and sell window:

- One entry per model (trend channel, Monte Carlo, record high, technical) with its Target prices (low, fair, high), its Valuation score and any warning. Only the trend channel is built so far; the other three answer "not built yet" and have no value.
- The Consensus: the weighted average of the models that have a value, and which models it used.
- The Target source: what the suggested targets and score come from, by default the Consensus. If the Default model has no value, the answer falls back and carries notices saying so.
- `history`: the closes in the analysis period.
- `bands`: low, fair and high lines from the last price date to the end of the sell window, per model and for the Target source.
- `data_age_seconds`: the Data age of the last close, counted from its Session close (17:30 Europe/Amsterdam), in whole seconds, never negative.

Parameters:

| Parameter | Meaning |
| --- | --- |
| `window`, `window_unit` | Sell window: a whole number and `weeks`, `months` or `years`. Default 1 month. From 1 week to 5 years. |
| `period` | Analysis period preset: 6M, 1Y, 3Y, 5Y, 10Y or Max. |
| `from`, `to` | A custom analysis period instead of a preset. Give both. |

With no `period`, `from` or `to`, the period suggested for the window applies; the response shows it as `suggested_period`. `period_preset` is empty for a custom period. Asking for the same inputs twice gives the same answer.

A model with too few closes for the period gives no value and a warning such as "have 4, need 250".

### Problems

- 404: the Symbol does not exist, or it has no prices yet.
- 422: the window is outside 1 week to 5 years, a preset is given together with `from` or `to`, only one of `from` and `to` is given, or the custom period ends after the last price date or holds no closes.
- 401: no session.

## Suggested period

`GET /api/v1/valuation/suggested-period?window=&window_unit=` returns `{ "period": "3Y" }`, the analysis period the Period suggestion rule gives for the window. By default up to 1 month gives 1Y, up to 6 months 3Y, up to 2 years 5Y, longer gives Max. An invalid window is a 422.

## Settings

The Valuation settings (Target source, weights, Label thresholds, Period suggestion rule, minimum points per model) are fixed defaults for now; they become editable in a later ticket.
