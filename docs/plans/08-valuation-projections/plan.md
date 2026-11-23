# Plan: 08 Valuation and projections

**Spec:** [docs/specs/08-valuation-projections.md](../../specs/08-valuation-projections.md) (Grill Decisions override the body)

Approved by the owner on 2026-11-23.

The vertical path lands first with one model (M1: domain core, trend channel, consensus, `ProjectSymbol`, API, Symbol screen). The other three models plug in through their own module files, then settings and the cache (M2), then the Settings section, the label board, the Dashboard tile, the P1 timing test and E2E journey 2 (M3).

## Milestones

| Milestone | Goal | Est. lines |
| --- | --- | --- |
| M1 | Vertical path: value objects, trend channel, consensus, `ProjectSymbol`, projection API and the Symbol screen | 1800 |
| M2 | Monte Carlo, record high and technical models; valuation settings; projection cache | 1450 |
| M3 | Settings section, label board and published interface, Dashboard labels tile, P1 timing test, E2E journey 2 | 1250 |

## Task graph

| ID | Slug | Title | Blocked by | Complexity | UI | Schema | Lines | Milestone |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 01 | domain-core | Valuation value objects, window and period rules, period suggestion, seed derivation | — | complex | | | 350 | M1 |
| 02 | trend-channel | Log-linear trend channel model | 01 | complex | | | 150 | M1 |
| 03 | consensus | Consensus and target-source resolution | 01 | complex | | | 200 | M1 |
| 04 | project-symbol-api | `ProjectSymbol` and `SuggestPeriod`, projection and suggested-period endpoints | 02, 03 | standard | | | 450 | M1 |
| 05 | symbol-valuation-screen | Symbol screen: window and period controls, chart bands, comparison table, gauge, notice | 04 | standard | ✓ | | 650 | M1 |
| 06 | monte-carlo | Monte Carlo (GBM) model, GBM simulation primitive and published `simulate_gbm` | 04 | complex | | | 300 | M2 |
| 07 | record-high | Record high / drawdown model | 04 | complex | | | 200 | M2 |
| 08 | technical-indicators | Technical indicators model | 04 | complex | | | 250 | M2 |
| 09 | valuation-settings | `ValuationSettings` aggregate, settings endpoints, `ValuationSettingsChanged` | 04 | standard | | ✓ | 450 | M2 |
| 10 | projection-cache | Projection cache keyed on symbol, model, period, window, parameters, last price date | 09 | standard | | ✓ | 250 | M2 |
| 11 | valuation-settings-screen | Valuation section of the Settings screen | 05, 09 | standard | ✓ | | 350 | M3 |
| 12 | label-board | Label board, `RefreshValuationLabels`, labels endpoint, published interface | 09 | standard | | ✓ | 500 | M3 |
| 13 | dashboard-labels-tile | Dashboard valuation labels tile | 12 | standard | ✓ | | 150 | M3 |
| 14 | timing-journey | P1 projection timing test and E2E journey 2 | 06, 07, 08, 10 | complex | | | 250 | M3 |

Table rules (machine-read): `ID` two digits, not `00` (docs task) or `99` (closing task); a blocker is in the same or an earlier milestone; `Slug` matches `[a-z0-9][a-z0-9-]*` (the task stack name is `<spec-id>-<ID>-<Slug>`); `Blocked by` is `—` or comma-separated IDs; `Complexity` is `standard` or `complex`; `UI` and `Schema` are `✓` or empty; `Lines` is the estimated changed lines without tests, generated code and docs; `Milestone` names a row of the Milestones table. Tickets are `issues/<ID>-<Slug>.md`.

## Shared contract for the model tickets (01–08)

Binding for every ticket. Names are glossary terms or are added to the glossary by ticket 01. All of it lives in `app.valuation.domain` (pure: numpy allowed, no I/O, no clock, no `numpy.random.default_rng`), except where a layer is named.

### Value objects (ticket 01)

| Type | Shape and invariants |
| --- | --- |
| `ModelId` | Enum: `TREND_CHANNEL`, `MONTE_CARLO`, `RECORD_HIGH`, `TECHNICAL`. Display names: "Log-linear trend channel", "Monte Carlo (GBM)", "Record high / drawdown", "Technical indicators". |
| `PriceSeries` | `dates: tuple[date, ...]`, `closes: numpy.ndarray` (float64, read-only view). Non-empty, dates strictly increasing, closes finite and > 0. `last_date`, `last_close`, `slice(DateRange)`. Built at the use-case boundary from marketdata's Decimal rows (the one Decimal→float point on the way in). |
| `SellWindow` | `amount: int`, `unit: WindowUnit` (`WEEKS`, `MONTHS`, `YEARS`). 1 week ≤ window ≤ 5 years. `end_date(from_date)` (calendar: weeks ×7 days, months with day clamped to month end, years likewise), `nominal_days` (7 / 30.4375 / 365.25 per unit), `is_short()` (nominal days ≤ 3 × 30.4375). `PRESETS = (1M, 3M, 6M, 1Y, 2Y, 5Y)`, `LONGEST = 5 years`. |
| `PeriodPreset` | Enum `6M, 1Y, 3Y, 5Y, 10Y, MAX`. |
| `AnalysisPeriod` | Either a preset or a custom `DateRange` (shared kernel). `resolve(first_date, last_date) -> DateRange`: a preset is the range ending on the last price date (1Y = last date − 1 year + 1 day … last date), clamped at the first date; `MAX` = first … last; a custom range ending after the last price date is rejected. `length_days` (used by spec 09). |
| `PeriodSuggestionRule` | Ordered `(max_nominal_days, PeriodPreset)` steps plus a final "longer" preset. Default: ≤ 1 month → 1Y, ≤ 6 months → 3Y, ≤ 2 years → 5Y, longer → Max. `suggest(window) -> PeriodPreset`. Steps strictly increasing. |
| `Horizon` | `last_date`, `end_date`, `years` (= days ÷ 365.25), `steps` (weekdays after `last_date` up to and including `end_date`), `short: bool`. Built from (`SellWindow`, last price date). |
| `TargetPrices` | `low ≤ fair ≤ high`, all finite floats > 0 inside the domain; enforced at construction. |
| `ValuationScore` | float in [−100, 100], enforced; `clamp(x)` helper. |
| `ValuationLabel` | Enum `OVERPRICED`, `ON_PRICE`, `UNDERPRICED`. |
| `LabelThresholds` | `lower < 0 < upper`, both within (−100, 100); default −33 / +33. `classify(score: int)`: > upper overpriced, < lower underpriced, else on price. |
| `ModelWarning` | `TOO_FEW_DATA(model, have, need)` with a text. |
| `ModelResult` | `model: ModelId`, `targets: TargetPrices \| None`, `score: float \| None`, `no_value_reason: str \| None` (required when targets are None), `warnings: tuple[ModelWarning, ...]`, `touch_probability: float \| None` (Monte Carlo only). |
| `derive_seed(symbol_id, period, window, last_date) -> int` | SHA-256 of `"{symbol}|{period}|{window}|{last_date.isoformat()}"`, first 8 bytes big-endian unsigned. Spec 09 appends `"|backtest"` through an optional `salt`. |

### Model functions (tickets 02, 06, 07, 08)

Each model is one module `app/valuation/domain/models/<name>.py` (`trend_channel.py`, `monte_carlo.py`, `record_high.py`, `technical.py`) exporting a frozen parameters dataclass with the defaults and one function:

```python
def run(series: PriceSeries, horizon: Horizon, params: <Model>Params,
        min_points: int, rng: numpy.random.Generator) -> ModelResult
```

`series` is the analysis period's closes (the last element is today's price); `rng` is ignored by every model except Monte Carlo. Below `min_points` the result carries `TOO_FEW_DATA`; below the model's hard floor (Grill Decision 5) it has no targets and no score, with the reason.

| Params dataclass | Fields and defaults | Hard floor |
| --- | --- | --- |
| `TrendChannelParams` | `k = 1.0` | 3 |
| `MonteCarloParams` | `paths = 10_000` | 3 |
| `RecordHighParams` | (none) | 2 |
| `TechnicalParams` | `bollinger_length = 20`, `bollinger_width = 2.0`, `rsi_length = 14`, `moving_average_length = 200` | Bollinger length for targets; 200-day average for the score |

Default minimum points: `{TREND_CHANNEL: 250, MONTE_CARLO: 60, RECORD_HIGH: 250, TECHNICAL: 200}`.

**Model registry (ticket 04):** `app/valuation/domain/models/__init__.py` maps every `ModelId` to its `run` and default params. Ticket 04 creates `monte_carlo.py`, `record_high.py` and `technical.py` as stubs (`run` returns no value, reason "not built yet") so tickets 06–08 each replace only their own file and its tests, and never edit the registry.

### Consensus (ticket 03)

```python
ModelWeights  # mapping ModelId -> float >= 0; default 1.0 each
def consensus(results: Sequence[ModelResult], weights: ModelWeights) -> ConsensusResult
def resolve_target_source(results, consensus: ConsensusResult, source: TargetSource,
                          thresholds: LabelThresholds) -> TargetSourceResult
```

`TargetSource` is `Consensus()` or `DefaultModel(model_id)`. `ConsensusResult`: `targets | None`, `score | None`, `models_used: tuple[ModelId, ...]`. `TargetSourceResult`: `source`, `targets | None`, `score: int | None` (rounded half-even), `label | None`, `notices: tuple[TargetSourceNotice, ...]` (`TARGETS_FROM_CONSENSUS`, `SCORE_FROM_CONSENSUS`, each with the default model named). Rules: Grill Decision 13.

### Application ports and result types (ticket 04)

- Outbound ports (`app.valuation.application.ports.outbound`): `PriceSeriesSource` (`async closes(symbol_id, range: DateRange | None) -> PriceSeries | None`, `async first_and_last_date(symbol_id)`, `async data_age(symbol_id)`; adapter over marketdata's published interface), `ValuationSettingsRepository` (`async get() -> ValuationSettings`; until ticket 09 an in-code default), `ProjectionCache` (`async get(key) / put(key, payload)`; until ticket 10 a no-op).
- Inbound use cases: `ProjectSymbol.execute(symbol_id, period, window) -> Projection`, `SuggestPeriod.execute(window) -> PeriodPreset`.
- `Projection` (application result type, Decimal only): `symbol_id`, `last_price_date`, `data_age`, `period: DateRange`, `period_preset | None`, `window`, `window_end`, `suggested_period`, `models: tuple[ModelProjection, ...]`, `consensus`, `target_source: TargetSourceProjection`, `history: tuple[(date, Decimal), ...]`, `bands: tuple[Band, ...]` (per model and the target source: `low`/`fair`/`high` as two points, last date → window end). Prices 4 dp, scores int, probabilities 4 dp.

## Contracts with other specs

### Consumed

| From | What | Assumption |
| --- | --- | --- |
| 01 | Session dependency for every endpoint; Settings screen shell with one section per module; Dashboard tile grid | 01's shell exposes a place to register a Settings section and a Dashboard tile. |
| 02 | `EventPublisher` port (`app.ports`) writing to the module's own outbox in the unit of work; outbox/inbox table template added per module by migration; in-process handler registration for another module's event | Ticket 09 adds `valuation`'s outbox (and inbox, for ticket 12's handler) from 02's template. |
| 03 | `marketdata` published interface: adjusted close series for a Symbol and a DateRange (one query); latest price and data age for Symbol IDs (batch); the list of added symbols; event `PricesUpdated(symbol_id, last_price_date)` (also after a backfill completes) | 03 provides `MarketdataApi.adjusted_close_series_batch(symbol_ids, period)`, `MarketdataApi.added_symbol_ids()` and `symbol_summaries(symbol_ids)`; 08 does not change `marketdata`. The basic Symbol screen route, header, data-age badge and an ECharts wrapper come from 03; `echarts` is already a frontend dependency. |

### Published (`app.valuation.application.api`)

All async; Decimal at the boundary; no numpy types cross it.

| Method | Inputs | Result | Ticket | For |
| --- | --- | --- | --- | --- |
| `window_valuations` | `symbol_ids: Sequence[SymbolId]`, `window: SellWindow` (10 passes `SellWindow.months(1)`) | `WindowValuations`: `items: Mapping[SymbolId, WindowValuation]` and `thresholds: LabelThresholds` (current settings; 10 maps its weighted portfolio score to a label with `thresholds.classify`). `WindowValuation`: `symbol_id`, `period` (the period suggested for the window), `last_price_date`, `window_end`, `score: int \| None`, `label: ValuationLabel \| None`, `high_target: Money \| None`, plus `low_target`, `fair_target: Money \| None` and `notices` (target-source fallback). One batch call, one price query. | 12 | 10 (1-month window), 12 |
| `current_labels` | — | `Sequence[SymbolLabelView]` (`symbol_id`, `label`, `score`, `period`, `last_price_date`) read from the label board | 12 | 12, Dashboard |
| `simulate_gbm` | `GbmSimulationRequest` | `GbmSimulationResult` | 06 | 11 (longevity) |
| `SELL_WINDOW_PRESETS` | constant | `(1M, 3M, 6M, 1Y, 2Y, 5Y)` | 01 | 12 (precompute) |

`SellWindow.months(n)`, `.weeks(n)`, `.years(n)` are constructors on the value object, re-exported from `app.valuation.application.api` together with `LabelThresholds` and `ValuationLabel`.

`GbmSimulationRequest(daily_values, start_value, monthly_withdrawal, paths, horizon_months, seed)`: `daily_values: Sequence[Decimal]` (an arbitrary daily value series, oldest first, ≥ 3 values, all > 0; 11 passes the holdings-weighted portfolio series); `start_value: Decimal` (> 0); `monthly_withdrawal: Decimal` (≥ 0); `paths: int` (1…100,000); `horizon_months: int` (1…1,200); `seed: int`.
`GbmSimulationResult(drift_annual, volatility_annual, months_paid)`: `drift_annual` = mean daily log return × 252 and `volatility_annual` = population std of daily log returns × √252 (Decimal, 6 dp); `months_paid: tuple[int, ...]`, one per path: the number of months, up to `horizon_months`, whose withdrawal was paid in full. Each month the value grows by one log-normal step with drift `drift_annual ÷ 12` and volatility `volatility_annual ÷ √12`, then the withdrawal is taken; a month whose value before withdrawal is below the withdrawal ends the path (that month is not counted). The same domain GBM primitive (`simulate_gbm_paths`) serves the Monte Carlo model with daily steps and no withdrawals.

### Events

| Event | Payload | Published by | Consumers |
| --- | --- | --- | --- |
| `ValuationSettingsChanged` | `settings_version: int`, `changed: tuple[str, ...]` (section names: `target_source`, `weights`, `thresholds`, `parameters`, `period_rule`, `min_points`) | 08 ticket 09, through the outbox on every settings update | 10 (recalculate the plan), 12 (rerun the precompute), 08 ticket 12 (refresh the label board) |
| `ValuationLabelChanged` | `symbol_id`, `old_label: ValuationLabel \| None`, `new_label`, `score: int`, `last_price_date` | **Type defined by 08 ticket 12; published only by spec 12** from its daily recalculation (with its "announced label" field). 08 never publishes it; `ProjectSymbol` never touches the board. | notifications (12) |

`ValuationsRecalculated` is spec 12's.

### Settings section and Dashboard tile

- Settings → **Valuation** (ticket 11): target source (consensus with weights for the four models, Monte Carlo weight noted as targets-only; or one default model), thresholds (−33 / +33), suggested period per window range, model parameters (k, paths, Bollinger length and width, RSI length, moving-average length), minimum data points per model. `GET`/`PUT /api/v1/valuation/settings`.
- Dashboard → **Valuation labels** (ticket 13): one row per added symbol with label badge and score for the 1-month window's suggested period, linking to the Symbol screen; from `GET /api/v1/valuation/labels`.

## Acceptance coverage

| Spec acceptance criterion | Tickets |
| --- | --- |
| Four models give low / fair / high or "no value" with the reason, and a score where they have one | 02, 06, 07, 08, 04 |
| Hand-worked examples per model match after rounding | 02, 06, 07, 08 |
| Monte Carlo shows the chance of touching the high and repeats exactly | 06 |
| Technical indicators give targets only for windows up to 3 months | 08 |
| Consensus re-weights; default-model fallback shows a notice | 03, 04, 05 |
| Gauge shows the target source's score and label with editable thresholds | 03, 05, 09, 11 |
| Window suggests a period by the editable rule; override possible | 01, 04, 05, 09, 11 |
| Period or window change updates chart, table, gauge, label without reload | 05, 14 |
| Chart bands with toggles, target source highlighted, table alternative | 05 |
| Too-few-data warning | 01, 02, 06, 07, 08, 05 |
| All valuation settings editable and applied everywhere | 09, 11, 12 |
| Advice notice on the Symbol screen | 05 |
| Property tests: low ≤ fair ≤ high, score range, determinism | 01, 02, 03, 06, 07, 08 |
| Projection timing under 1 s on a 30-year series | 14 |
| A label change writes `ValuationLabelChanged` to the outbox | moved to spec 12 (Grill Decision 15); 12 defines the event type and the board |
| Dashboard shows each ETF's current label | 12, 13 |
| E2E journey 2 passes | 14 |
| Every endpoint requires a session | 04, 09, 12 |

## Decisions recorded at planning

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
| 2026-11-23 | plan | How do three model tickets run in parallel without conflicting on a registry? | Each edits the registry; stubs created by 04 | Ticket 04 creates stub modules; 06–08 replace only their own file | The queue's rebase runs with rerere off; adjacent registry lines would conflict. |
| 2026-11-23 | plan | When is the projection cache introduced? | With `ProjectSymbol`; after settings | After settings (ticket 10) | The key needs the parameters hash from `ValuationSettings`; until then the cache port is a no-op, so the vertical path is not blocked on schema. |
| 2026-11-23 | plan | Where does the GBM primitive live and who may call it? | A `valuation.domain` function imported by 11; published interface method | Published `simulate_gbm` taking an arbitrary daily value series, start value, monthly withdrawal, paths, horizon in months and seed (shape fixed with 10's and 11's planners) | A6: no module imports another's domain; 11 simulates a portfolio series, not a symbol. |
| 2026-11-23 | plan | What does spec 10 read from valuation? | Per-symbol calls; one batch call | `window_valuations(symbol_ids, SellWindow.months(1))` with the thresholds (shape fixed with 10's planner) | No N+1; 10 maps its weighted portfolio score with the same thresholds. |
| 2026-11-23 | plan | Who publishes `ValuationLabelChanged`? | 08 on label refresh; 12 | 12 (orchestrator note from 12's planner) | 12 needs net-of-gap announcements; 08 stores labels silently. |

## Decision log

| Date | Task | Question | Options | Choice | Reason |
| --- | --- | --- | --- | --- | --- |
