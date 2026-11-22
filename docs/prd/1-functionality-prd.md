# Functionality — PRD

A personal web app that plans when, how much and at what price to sell ETFs to fund withdrawals, based on price projections

Nov 22, 2026 · @Alex

## Summary

For four years the owner saved regularly and bought European UCITS ETFs, most of which track the S&P 500 or a sector of it. Saving has now stopped and withdrawals begin. From here on the question is no longer "what do I buy" but "when do I sell, how much, and at what price".

The owner's view of these ETFs is simple. Since each fund began, its price has risen over time, with dips that recover after weeks, months or years. A price near its record high is expensive and a good moment to sell. A price well below the record is cheap and a bad moment to sell. Fair prices rise along with the long-term trend.

The app turns that view into numbers:

- It keeps the full transaction history of the wallet: holdings, cost, gains and performance.
- For each ETF, it projects a **low / fair / high** price for a **sell window** chosen by the owner, from four models compared side by side over an **analysis period** the owner also chooses.
- It labels each ETF as **overpriced, on price or underpriced** for that period.
- It keeps a **rolling monthly withdrawal plan** toward a soft yearly target. The plan sells the most overpriced ETFs first, sells more when prices are high, and skips ETFs that are underpriced.

There is one user, the owner. The app never places orders. It suggests prices and amounts, the owner places the orders at the broker, and then records the sale in the app.

## Problem

- **Selling by feel.** Today the owner judges "overpriced" or "underpriced" by looking at charts. This takes time, the result depends on which period the chart shows, and nothing is written down.
- **No target price.** There's no number for a limit sell order, and no link between the target and how soon the money is needed.
- **No plan.** Withdrawals across several ETFs during a year aren't planned. The easy default, selling a fixed amount every month, ignores whether prices are high or low.
- **Scattered data.** The transaction history is split between DEGIRO and Interactive Brokers, so totals, cost, gains and the Box 3 base have to be worked out by hand.

## Goals and non-goals

### Goals

1. For any ETF, sell window and analysis period, show low / fair / high target prices and an overpriced / on price / underpriced label, with the reasoning visible per model.
2. Keep a monthly withdrawal plan for the year that tells the owner which ETF to sell, how many shares and at what limit price.
3. Hold the full wallet history from broker imports, and show holdings, gains, performance and a yearly Box 3 estimate.
4. Show whether the approach works: the owner's actual sale prices compared with selling a fixed amount monthly, the past accuracy of each model, and how long the portfolio is projected to last.

### Non-goals

- **Trading.** The app never places, changes or cancels orders, and never connects to a broker account.
- **Broker API sync.** History comes from CSV import and manual entry only.
- **Real-time prices.** End-of-day closes plus a delayed latest quote are enough.
- **Several users.** No public sign-up, no shared wallets, no roles.
- **Tax per sale and lot selection.** Under Dutch Box 3, sales aren't taxed on their own. Cost is the average cost.
- **Currency conversion.** All holdings trade in EUR.
- **Email, push or messaging alerts.** Notifications appear only inside the app.
- **Phone use.** The app is used in a desktop browser only. Phone layouts and phone access are revisited when the app is deployed.
- **Advice.** All outputs are estimates from historical prices, not investment advice. The app says so where targets are shown.

## Who it is for

| Who | Role |
| --- | --- |
| The owner | The only user. Sets up the account, imports history, chooses periods, windows and settings, follows the plan, and records sales. |

## Key concepts

| Term | Meaning |
| --- | --- |
| Symbol | One exchange listing of an ETF: ISIN + exchange + ticker. The same ETF on two exchanges counts as two symbols. |
| Analysis period | The stretch of past prices the models learn from: a preset (6M, 1Y, 3Y, 5Y, 10Y, Max) or custom dates. A shorter period follows recent moves more closely. |
| Sell window | How soon the owner wants to sell, in weeks, months or years, counted from today. Targets are projected to the end of the window. |
| Target prices | Low / fair / high price at the end of the sell window. **High** is the suggested limit sell price. |
| Valuation score | −100 (very cheap) to +100 (very expensive) for the selected period. It maps to the three labels through editable thresholds. |
| Target source | Where the suggested targets and score come from: a **consensus** (weighted average of the models) or one **default model**. Chosen in settings. |
| Yearly target | The amount the owner wants to withdraw in a calendar year. It's soft: missing it is allowed. |

## Requirements

### Account and access

| # | Requirement |
| --- | --- |
| F1 | A registration screen creates the single account (e-mail or username, plus password). Once an account exists, registration is closed and the screen is no longer offered. |
| F2 | Passwords are stored hashed, never in plain text. The architecture PRD chooses the algorithm. |
| F3 | Login, logout and change password. Sessions expire after 30 minutes of inactivity. A second factor, lockout after repeated failed logins and an absolute session limit are added before the app is deployed (architecture PRD, "Before deployment"). |
| F4 | Every page and every data endpoint except login and first-time registration requires an authenticated session. |

### Symbols and prices

| # | Requirement |
| --- | --- |
| F5 | Search for symbols by name, ticker or ISIN using a free market-data API. Results show name, ISIN, exchange, ticker and currency. The owner picks the exact listing to add. |
| F6 | Only EUR listings can be added. A non-EUR result is shown but can't be added, and the reason is given. |
| F7 | For each added symbol, the app stores the daily price history (close, adjusted for splits and distributions) from the fund's first trading day and keeps it up to date daily. |
| F8 | The current price is a delayed quote, refreshed when the owner opens the app or a symbol, and no more often than a configurable minimum interval. |
| F9 | When the data API fails or reaches its limit, the app uses the stored data, shows how old the data is, and creates a notification. |

### Wallet and history

| # | Requirement |
| --- | --- |
| F10 | Transactions are of the types buy, sell, fee and dividend, each with date, symbol, quantity, price, amount and fees as the type requires, and a source (DEGIRO import, IBKR import, manual). |
| F11 | CSV import from DEGIRO and Interactive Brokers exports. Import steps: upload, preview, match products to symbols by ISIN + exchange (asking the owner when ambiguous or missing), skip duplicates from earlier imports, then confirm. Rows that can't be read are listed with the reason and nothing is half-imported. |
| F12 | Add, edit and delete transactions by hand. Recording a sale is a quick action reachable from the Dashboard and the Withdrawal plan. |
| F13 | Holdings view per symbol: shares held, average cost, cost basis, current value, unrealized gain (€ and %), realized gain, dividends received, fees paid. Portfolio totals across all symbols. |
| F14 | Performance over time: a chart of portfolio value against net amount invested, daily from the first transaction. |
| F15 | Box 3 yearly estimate: portfolio value on 1 January of a chosen year, with the deemed return, tax-free allowance and rate for that year as editable settings, giving the estimated tax. Marked as an estimate. |

### Projections and valuation

| # | Requirement |
| --- | --- |
| F16 | Four models run for a symbol, an analysis period and a sell window. Each gives low / fair / high targets at the end of the window, and a valuation score where the model has one (see Models below). |
| F17 | The symbol screen shows a price chart over the analysis period with the projection to the end of the window: each model's low / fair / high (models can be switched on and off) and the target source's result highlighted. |
| F18 | A comparison table lists each model's low / fair / high, score and accuracy (F22) side by side, with the target source's values in a final row. |
| F19 | The valuation score from the target source is shown as a gauge, with the label overpriced / on price / underpriced. Defaults: above +33 overpriced, below −33 underpriced, editable. |
| F20 | Settings for the target source: consensus (per-model weights, equal by default) or one default model. The setting applies everywhere, including the withdrawal plan. |
| F21 | Changing the analysis period or the sell window recalculates the chart, targets, score and label without a full page reload. Choosing a window suggests a period (defaults: up to 1 month → 1Y, up to 6 months → 3Y, up to 2 years → 5Y, longer → Max, editable). The owner can override the suggestion. |
| F22 | Accuracy check per model and symbol: for past dates in the period, would the model's high target have been reached within the same window length, and how far off was its fair target? Shown as hit rate and median error. |

### Withdrawal plan

| # | Requirement |
| --- | --- |
| F23 | The owner sets a yearly withdrawal target in €, and whether dividends count toward it (default: yes). |
| F24 | The app keeps a rolling month-by-month plan for the rest of the calendar year. Each month shows a suggested amount in €, the ETF(s) to sell, whole shares, and a limit price (the high target for a 1-month window). |
| F25 | Monthly amount = target still to withdraw ÷ months left, scaled by the portfolio's valuation: more when overpriced, less when on price, nothing from ETFs labelled underpriced. The scaling is a setting. |
| F26 | Within a month, sales come from the most overpriced ETF first, by score, then the next one, until the amount is covered. Holdings are never sold below zero. |
| F27 | The target is soft: a shortfall is spread over the months left in the year and is never forced. It doesn't carry into the next year. The plan shows what has been withdrawn so far, the target, and the projected year-end total. |
| F28 | The plan recalculates after every recorded sale, after the daily price update, and when settings change. |
| F29 | Baseline comparison: for each year, the owner's actual average sale price and proceeds compared with selling the same total in equal monthly amounts at each month's first trading-day close. |
| F30 | Longevity projection: at the yearly target, how many years the portfolio is projected to last (median and pessimistic case), using Monte Carlo over the Max period. |

### Notifications

| # | Requirement |
| --- | --- |
| F31 | A daily job after the European market close updates prices and recalculates plans and scores. It creates in-app notifications when a symbol's price reaches the current month's limit price, a symbol's valuation label changes, a new plan month begins, or a data update fails. |
| F32 | A notification list with unread count. Notifications can be marked read. Nothing is sent outside the app. |

### Screens

| # | Requirement |
| --- | --- |
| F33 | Screens: Register (first time only), Login, Dashboard (portfolio value, yearly progress, this month's plan, labels per ETF, unread notifications), Wallet (holdings + transactions), Symbol (chart, models, valuation, accuracy), Withdrawal plan, Import, Notifications, Settings. |
| F34 | Desktop browser only. Phone layouts are out of scope for now (see Non-goals). |
| F35 | Every screen showing targets or plans carries a short notice: estimates based on historical prices, not investment advice. |
| F36 | Every page is usable in under 1 second, including the Symbol screen after changing the period or window. This is the product latency target; the build budgets in the other PRDs serve it. |

## Models

The parameters below are defaults, all editable in settings. Daily closes adjusted for distributions are used throughout. *t* is the length of the sell window.

| Model | Low / fair / high at end of window | Valuation score |
| --- | --- | --- |
| **Log-linear trend channel** | Fit a straight line to log(price) against time over the period, and let σ be the spread of prices around it. Fair = the trend line extended to the end of the window. Low / high = fair × e^(∓kσ), k = 1. | How far today's price sits from the trend, measured in σ (z), scaled so z = ±2 gives ±100 and capped there. |
| **Monte Carlo (GBM)** | Daily drift and volatility from the period's log returns. 10,000 simulated paths to the end of the window. Low / fair / high = 10th / 50th / 90th percentile. Also shows the chance of touching the high at any point in the window. | None. It adds targets only, and its weight in the score consensus is 0. |
| **Record high / drawdown** | Fair = today's price grown at the period's annual growth rate over *t*. High = the period's record high grown at the same rate. Low = fair × (1 − median drawdown in the period). | Today's drawdown from the period's high, ranked against the period's drawdowns: at the high = +100, at the deepest drawdown = −100. |
| **Technical indicators** | Only for windows up to 3 months: low / fair / high = lower / middle / upper Bollinger band (20 days, 2σ) on the last day. For longer windows it gives no targets. | Average of three scores: distance of price from the 200-day average, Bollinger %B, RSI(14). Each is scaled to ±100. |

The consensus averages only the models that give a value, re-weighting the rest. If the target source is a single model that gives no value for the current window, the app falls back to the consensus and says so.

## Success measures

| Measure | Target |
| --- | --- |
| Average sale price compared with the equal-monthly-sales baseline (F29) | Higher, per year |
| Withdrawn compared with the yearly target | Roughly on target in normal years; a shortfall in weak years is accepted |
| Time to decide a month's sale | A few minutes: open the plan, check it, place the order, record the sale |
| Page load (F36) | Every page usable in under 1 second |
| Projected portfolio lifetime (F30) | Shown and tracked year over year |
| Data errors after a CSV import (wrong holdings compared with the broker) | None |

## Risks, dependencies and open questions

### Risks

| Risk | Fallback |
| --- | --- |
| Free APIs cover European listings poorly, or limit requests heavily. | Store history locally and update only daily. Keep the data source behind one interface so it can be replaced. The stack PRD chooses the source after testing it on the owner's actual ISINs. |
| The models give false confidence: past growth doesn't guarantee future growth. | Accuracy check (F22), several models side by side, the advice notice (F35), and the owner always places orders personally. |
| Broker CSV formats change. | One parser per format with sample-file tests. An unrecognised format fails the whole import cleanly. |
| Box 3 rules change (a reform toward taxing actual returns is planned). | Box 3 is an estimate with editable rates per year. If the rules change, the formula is updated as a separate change. |
| Short analysis periods give unstable projections. | Smart default periods (F21), and a warning when the period holds too few data points for a model. |

### Dependencies

- A free market-data API with EUR UCITS listings, ISIN search, full daily history and a delayed quote.
- Sample DEGIRO and Interactive Brokers CSV exports from the owner, for the import parsers and their tests.

### Open questions

- [x] Which free API covers all of the owner's ISINs and exchanges? Settled in the stack PRD: Yahoo Finance via `yfinance`, to be tested on the owner's ISINs early in the first build.
- [ ] Which exact export formats will be imported: DEGIRO Transactions and Account statement; IBKR Activity statement or Flex Query CSV?
- [ ] Defaults for the valuation scaling in the withdrawal plan (F25): how much more to sell when overpriced?
- [ ] Is a year-end check of the plan wanted, for example a yearly summary screen beyond F29?
