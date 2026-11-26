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
| cleanup | Run-time tasks added during the build | 0 |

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
| 15 | today-price-anchor | Models project from today's close, not the period's last close | — | complex |  |  | 150 | M1 |
| 16 | valuation-domain-tidy | Valuation domain and model tidy | — | standard |  |  | 200 | cleanup |
| 17 | valuation-application-tidy | Valuation application tidy and Monte Carlo path cap | — | standard |  |  | 300 | cleanup |
| 18 | valuation-frontend-tidy | Valuation frontend tidy | — | standard | ✓ |  | 300 | cleanup |
| 19 | settings-error-locations | Settings form shows whole-document errors with readable labels | — | standard | ✓ |  | 80 | cleanup |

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
| `Horizon` | `last_date`, `last_close` (today's price, added by task 08-15), `end_date`, `years` (= days ÷ 365.25), `steps` (weekdays after `last_date` up to and including `end_date`), `short: bool`. Built from (`SellWindow`, last price date). |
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

`series` is the analysis period's closes, which can end before the last price date; today's price is `horizon.last_close` on `horizon.last_date`, never the series' last element (task 08-15, ADR 0044 update); `rng` is ignored by every model except Monte Carlo. Below `min_points` the result carries `TOO_FEW_DATA`; below the model's hard floor (Grill Decision 5) it has no targets and no score, with the reason.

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
| 2026-11-25 | 01 | What does AnalysisPeriod.length_days measure, given a Max preset has no fixed length? | nominal days of the preset; days of the resolved range | length_days(first_date, last_date): calendar days of the resolved DateRange | Max and clamped presets only have a length once resolved against the series; spec 09 compares actual history spans |
| 2026-11-25 | 01 | Python names for PeriodPreset members (6M, 1Y... are not identifiers)? | SIX_MONTHS..MAX with values 6M..MAX; P6M style | SIX_MONTHS, ONE_YEAR, THREE_YEARS, FIVE_YEARS, TEN_YEARS, MAX; StrEnum values 6M, 1Y, 3Y, 5Y, 10Y, MAX | Readable names; the value is the canonical text used in the seed and the API |
| 2026-11-25 | 01 | Canonical text of period and window in derive_seed? | enum values / str(); repr | Window '<amount><W\|M\|Y>' (e.g. 1M), period preset value (e.g. 1Y) or 'start..end' ISO dates for a custom range, symbol as UUID text; salt appended as '\|<salt>' | Stable, human-readable and independent of Python repr; matches the preset labels |
| 2026-11-25 | 01 | May a ModelResult carry targets and a no-value reason together; who may set touch_probability? | lenient; reason iff targets is None, touch probability Monte Carlo only within 0..1 | Reason required exactly when targets is None; touch_probability only for MONTE_CARLO, within 0..1; score within -100..100 | Enforces the shared contract at construction so a gap is never mistaken for a value |
| 2026-11-25 | 01 | Which numpy version to pin? | 2.5.5 (already locked transitively); newer | numpy==2.5.5 | Already in uv.lock through yfinance's pandas, so the pin adds no new resolution and keeps seeded streams stable |
| 2026-11-25 | 01 | Where do the value objects live, given the module template keeps domain/__init__.py empty? | re-export from domain/__init__.py; one submodule per concept | Submodules of app.valuation.domain: valuation (TargetPrices, ValuationScore, ValuationLabel, LabelThresholds), sell_window, analysis_period (PeriodPreset, AnalysisPeriod, PeriodSuggestionRule), horizon, price_series, model_result (ModelId, ModelWarning, ModelResult), seed (derive_seed); domain/__init__.py stays empty | test_module_generator requires every template file, including domain/__init__.py, to stay as generated |
| 2026-11-25 | 03 | Does a model count in models_used when its weight is 0? | count any model with a value; count only models that contributed with weight > 0 | only models with weight > 0 that gave targets or a counted score | models_used names what the consensus actually averaged; a zero weight contributes nothing |
| 2026-11-25 | 03 | Does a default model fallback emit its notice when the consensus has no value either, or when the default model is missing from the results? | notice only when the consensus supplies a value; notice whenever the default model lacks the part | notice whenever the default model lacks targets or a score (missing model counts as lacking both) | the notice explains where the part comes from; the UI still shows no value when the consensus has none |
| 2026-11-25 | 03 | How are consensus means kept inside the model values against float rounding? | test with a tolerance; clamp each weighted mean to the contributing values' range | clamp to the range (math.fsum weighted mean), score also clamped to -100..100 | the clamp is mathematically exact and keeps TargetPrices and ValuationScore invariants from failing on ulp errors |
| 2026-11-25 | 02 | Floating-point noise makes sigma about 1e-16 for an exact exponential, so z = residual/sigma is noise and could reach +/-100. How is sigma = 0 detected? | exact sigma == 0; tolerance: sigma below 1e-9 counts as 0 | tolerance: sigma below 1e-9 counts as 0 | The ticket requires score 0 and low = fair = high for a pure exponential; 1e-9 in log units is far below any real price spread. |
| 2026-11-25 | 02 | What does the trend channel give when the extrapolated trend overflows the float range (steep short series, long window)? | raise; no value with a reason, keep the score | no value with a reason, keep the score | TargetPrices rejects non-finite prices; a gap is shown with its reason (spec story 18); the score depends only on the residuals and stays valid. |
| 2026-11-25 | 02 | The residual example closes are printed at 4 dp; with those rounded inputs low at k=2 rounds to 81.8730, not 81.8731. Which input does the test use? | the printed 4 dp closes; exact 100*e^(+/-0.1) as the ticket names them | exact 100*e^(+/-0.1) as the ticket names them | The expected values derive from the exact exponentials; the 4 dp figures are display rounding. |
| 2026-11-25 | 02 | Doc-writer step for a domain-only model with no user-facing surface yet? | run doc-writer\|skip, manual comes with the screen ticket | skip, manual comes with the screen ticket | Lean checks; conventions ADR already covers the model rules; decisions are in the log |
| 2026-11-25 | 03 | Doc-writer step for consensus (domain only)? | run\|skip until screen ticket | skip until screen ticket | No user-facing surface yet; glossary terms already added by 08-01 |
| 2026-11-25 | 04 | How does the price port load one series and report data age without changing marketdata? | add first_and_last_date and data_age to marketdata; load the full history once and compute in valuation | PriceSeriesSource.full_series loads the whole history in one query; period resolved in memory; data age = clock today minus last price date in days | Spec says 08 does not change marketdata; one price query per request. |
| 2026-11-25 | 04 | Which status for a symbol with no prices, and when no period is given? | 404 / 409; default to the suggested period or 422 | 404 problem for unknown symbol and for no prices; omitted period/from/to uses the settings' suggested period | Both are a missing resource; the suggestion rule exists for exactly this default. |
| 2026-11-25 | 04 | Where is the Monte Carlo default-score rule enforced? | in the use case; in resolve_target_source | resolve_target_source ignores a Monte Carlo score (grill decision 13) with a test | Single place for the rule, holds for every caller. |
| 2026-11-25 | 04 | Review round 2 after the data-age fix? | round 2\|skip | skip | Lean checks: fix is small, follows the reviewer's prescribed fix and is pinned by a new Amsterdam-midnight test; glossary blocker goes to the doc-writer |
| 2026-11-25 | 04 | Where does valuation get the 17:30 Amsterdam close time? | import marketdata domain\|extend marketdata api\|local constant | local constant | No cross-module domain import; spec 08 does not change marketdata |
| 2026-11-25 | 05 | Accuracy columns (hit rate, median error, samples) and 'Not enough history' state from D08 | build now\|leave to spec 09 (API has no accuracy fields) | leave to spec 09 | The projection API sends no accuracy data and the ticket lists no accuracy criteria; table has Model, Low, Fair, High, Score only. |
| 2026-11-25 | 05 | Stale-data badge: the projection API has no stale flag | add stale to API\|UI threshold on data_age_seconds | UI threshold of 4 days on data_age_seconds (display only) | Keeps backend untouched; covers a long weekend; the API still supplies the age. |
| 2026-11-25 | 05 | Keep the existing price chart on the Symbol screen or replace with the projection chart | replace\|keep both | keep both | The D04 chart gives full-history zoom; the valuation chart shows the analysis period plus bands. Merge can follow if the owner wants. |
| 2026-11-25 | 05 | Component tests need user-event, which is not in package.json | add dependency\|use fireEvent | fireEvent | No new dependency needed. |
| 2026-11-25 | 05 | Where does the valuation section's stale badge come from? | UI threshold on data_age_seconds; API stale flag from SymbolPage refresh; new stale field on the projection response | API stale flag from SymbolPage refresh (refresh.data?.stale), passed to ValuationSection; the data age is shown beside it | The frontend holds no business logic; the page already gets the API's stale decision. Supersedes the earlier 4-day UI-threshold decision. Also: today marker drawn as a markLine at the last price date; fallback source reads 'Consensus of N models (fallback from X)'. |
| 2026-11-25 | 05 | Review round 2 after the stale-flag fix? | round 2\|skip | skip | Lean checks: fix took the reviewer's option (b), removed the UI rule, and is pinned by rewritten tests; make check green |
| 2026-11-25 | 15 | How do the models get today's price when a custom period ends before the last price date? | add last_close to Horizon (recommended in the ticket); pass a separate today's-price argument to every runner | add last_close to Horizon | Horizon already carries last_date; one carrier keeps the ModelRunner signature unchanged for tickets 06-08; Horizon.of now takes last_close and validates it finite and > 0 |
| 2026-11-25 | 15 | How to bound the window query parameter (S4)? | Query(ge=1, le=260) at the adapter (recommended); catch OverflowError in SellWindow | Query(ge=1, le=260) at the adapter | CLAUDE.md: validate input at the inbound adapter; 260 is the longest window in weeks, months/years over 5 years still fail SellWindow's check with 422 on window. The ticket's 999999999999 already gave 422; the overflow needs a ~400-digit integer, both now tested |
| 2026-11-25 | 15 | Re-review M1 after fix-forward 08-15? | re-review\|gate only | gate only | Lean checks: the one MUST-FIX was fixed in 08-15, which had its own Opus review (approve) and a passing gate |
| 2026-11-25 | 07 | Record high model: which closes set g, the record high and today's drawdown when a custom period ends before the last price date (today's price may lie above the period's record)? | A: g and the record high from the period slice; fair and today's drawdown from horizon.last_close; the record high is max(period high, today's price) \| B: use the period's last close everywhere | A | ADR 0044 update: models learn from the period but project and score from today's price. Taking max(period high, today) keeps high >= fair and gives drawdown 0 (score +100) when today tops the period's record; a drawdown deeper than the period's deepest caps F at 1 (score -100). |
| 2026-11-25 | 08 | How do technical indicators computed over the analysis period relate to today's close when a custom period ends before the last price date? | Append today's close to the period's closes as the newest value (period = lookback); evaluate only on the period's closes; replace the period's last close with today's | Append today's close (replace the last close when the period ends on the last price date); hard floors and the warning count the period's closes | Indicators judge today's price (Grill Decisions 1 and 11, ADR 0044 update) while the period sets what the model learns from; closes between the period end and today are not used. |
| 2026-11-25 | 08 | Where is the reason given when the technical model has Bollinger targets but too few closes for the score (ModelResult forbids a no-value reason with targets)? | TOO_FEW_DATA warning whose need is at least the score's hard floor; new result field | TOO_FEW_DATA warning, need = max(min_points, score floor) below the floor | No contract change; the reason shows even when min_points is set below 200. |
| 2026-11-25 | 08 | What if the lower Bollinger band is at or below zero (TargetPrices must be > 0)? | No targets with a reason; clamp the band | No targets with the reason 'The lower Bollinger band is not above zero.', score kept | Clamping would invent a price; the invariant stays intact. |
| 2026-11-25 | 06 | Does the touch probability count today's price or only simulated steps? | only prices after each simulated step (recommended); include today's price | only prices after each simulated step | The question is whether a limit order placed now would fill during the window; today's price is not a future fill. |
| 2026-11-25 | 06 | How to keep the zero-volatility worked example exact when log returns of an exponential carry float noise (~1e-17)? | treat a log-return std below 1e-9 as 0 (recommended, like the trend channel's SIGMA_TOLERANCE); compare with tolerance in tests | volatility below 1e-9 counts as 0 in estimate_gbm | Mirrors ADR 0044's exact-fit tolerance; otherwise touch probability on a pure exponential drops below 1. |
| 2026-11-25 | 06 | Where is simulate_gbm implemented, given ValuationApi has no concrete facade yet? | application function simulate_gbm plus the Protocol method on ValuationApi; facade delegates later (recommended); build a facade class now | application function app.valuation.application.simulate_gbm.simulate_gbm, request/result types re-exported from api, async Protocol method declared | The concrete ValuationApi facade arrives with window_valuations (ticket 12); building it here would collide with that ticket. |
| 2026-11-25 | 06 | How does the GBM primitive draw normals and bound memory for 100,000 paths x 1,200 months? | blocks of 64 steps drawn in C order, same stream as one big draw (recommended); one (steps, paths) array | blocks of 64 steps; with withdrawals each step in a block applied in turn | One big array would need ~1 GB at the published maximum; block draws keep the seeded stream identical. 10,000 x 1,260 runs in ~0.15 s. |
| 2026-11-25 | 06 | Bounds on MonteCarloParams.paths and the request seed? | paths 1..100,000 like the published request, seed >= 0 because default_rng rejects negatives (recommended); no bounds | paths 1..100,000; seed >= 0 | Same range as GbmSimulationRequest; invalid values fail at construction. |
| 2026-11-25 | 08 | Technical targets when the lower Bollinger band is at or below zero? | clip to a minimum\|no targets with a reason | no targets with a reason | TargetPrices requires all targets above 0; score is kept |
| 2026-11-26 | 06 | Implementer role check flags docs after the merge-and-squash repair | send docs back to a doc-writer\|accept | accept | Docs are the doc-writer's checked commit folded in by the owner's standing squash procedure, plus conflict resolution keeping both sides; the one extra code-area-map line corrects main's stale stub list |
| 2026-11-26 | 09 | How are the settings stored? | one JSONB document row; a column per setting | one JSONB document row with settings_version | single row, additive migration, parameter sets evolve with tickets 06 to 08 |
| 2026-11-26 | 09 | Does a PUT that changes nothing bump the version and publish the event? | no, nothing changed so no version and no event; yes, always | no version bump and no event | avoids a pointless precompute and plan recalculation in consumers |
| 2026-11-26 | 09 | Cap for a model weight (consensus NaN leftover)? | 1000; 100; no cap | 1000 (MAX_WEIGHT in consensus.py), enforced by ModelWeights and the PUT body | huge finite weights overflowed the weighted sums to NaN |
| 2026-11-26 | 09 | Where are stored parameters bound to the model runners? | ProjectSymbol builds runners from settings; edit REGISTRY in models/__init__ | ProjectSymbol builds the runners; REGISTRY untouched | tickets 06 and 07 are in flight on the model files |
| 2026-11-26 | 07 | Implementer role check flags docs after the merge-and-squash repair | send docs back to a doc-writer\|accept | accept | Docs are the doc-writer's checked commit folded in by the standing squash procedure plus both-sides conflict resolution |
| 2026-11-26 | 09 | Implementer role check flags docs after the merge-and-squash repair | send back\|accept | accept | Docs are the doc-writer's checked commit folded in by the standing squash procedure, plus ADR renumber to 0046 and both-sides conflict resolution |
| 2026-11-26 | 10 | How does ValuationSettingsChanged invalidate the projection cache? | content-addressed key (parameters hash) vs event-driven purge | content-addressed key; no invalidation | Key holds the per-model parameters and minimum points hash, so a settings change misses by construction; weights and thresholds are per request; no cross-module event handler or eviction needed |
| 2026-11-26 | 10 | What goes in the parameters hash? | params only vs params plus min_points | params plus that model's min_points | min_points changes a model's warnings and no-value result, so it must miss |
| 2026-11-26 | 14 | Must the P1 timing test also hold the 1 s budget at the settings maximum of 100,000 Monte Carlo paths (measured ~1.55 s, F36)? | a) time only the default 10,000 paths as the ticket and Grill Decision 21 say; b) also time 100,000 paths and vectorise further | a | Ticket 14 fixes the timing case at 10,000 paths; optimising the 100,000-path case is outside its acceptance criteria, so it is recorded as a leftover |
| 2026-11-26 | 14 | How does the P1 timing test stay robust when several worktrees run checks at once? | a) best of 3 wall-clock runs only; b) best of 3, extended by up to 4 more runs while the best is still over budget; c) CPU time instead of wall time | b | Keeps the wall-clock meaning of P1 and the ticket's best-of-3, while a busy moment gets extra chances before failing; a genuinely slow projection still fails after 7 runs (~1 s extra) |
| 2026-11-26 | 14 | Where does journey 2's seeded fake symbol with history come from, given the gate stack never runs make db-seed and the existing fake listing is flat at 100? | a) a marketdata seed hook inserting a symbol and prices; b) a second listing in the offline fake provider (Fake Growth Fund, ZZTEST000012) with a seeded walk since 2012-01-02 that the journey adds and removes itself; c) make the existing Fake World Fund move | b | The gate stack only migrates, so a seed hook would never reach Playwright; changing the flat listing would break the Wallet and Box 3 journeys' fixed values; a day's close depends only on the day, so reruns on later dates see the same past and the journey owns its data |
| 2026-11-26 | 12 | Should window_valuations and the board refresh use the projection cache? | use it per symbol (N+1 queries) \| skip it for batches | skip it for batches | A per-symbol cache read repeats a query shape per symbol and breaks the one-price-query/no-N+1 criteria; SqlProjectionCache.get_many now raises on keys of mixed Symbols instead. |
| 2026-11-26 | 12 | A Symbol with no score or no prices on refresh: keep a stale label or drop it? | keep stale \| drop the entry | drop the entry | A stale label is wrong; the board shows only what is currently valued, Dashboard lists added symbols with an entry. |
| 2026-11-26 | 14 | 100,000 Monte Carlo paths take ~1.55 s, over F36's 1 s: cap paths, accept, or optimise? | cap the settings maximum at 50,000 paths\|accept slower max\|optimise GBM | cap the settings maximum at 50,000 paths | Owner asked for the recommended option on every question; a cap keeps every setting within F36 (~0.8 s at 50k) with a one-line settings change; optimising is open-ended. Do it in the spec 08 cleanup milestone |
| 2026-11-26 | 12 | Should the label board's PricesUpdated subscription catch up? | no catch-up\|catch_up=True | catch_up=True | Grill Decision 15: labels cover every added symbol; handler is replay-safe (reads current prices/settings, unchanged board writes nothing, no alerts) |
| 2026-11-26 | 12 | Review round 2 after B1/B2 fixes? | round 2\|skip | skip | Lean checks: both fixes follow the reviewer's prescription, each pinned by a new test; make check green |
| 2026-11-26 | 14 | Review round 2 after the budget-assert fix? | round 2\|skip | skip | Lean checks: one-line fix exactly as prescribed, make check green |
| 2026-11-26 | 12 | Implementer role check flags docs after the merge-and-squash repair | send back\|accept | accept | Docs are the doc-writer's checked commit folded in by the standing squash procedure, plus a both-sides code-area-map resolution |
| 2026-11-26 | 17 | Run cleanup tasks 16, 17, 18 all in parallel? | all three\|16 and 18 first, then 17 | 16 and 18 first, then 17 | 17 overlaps 16 (valuation_settings) and 18 (projection response, generated client); sequencing avoids merge-and-squash rounds |
| 2026-11-26 | 16 | Trend channel with sigma 0: what score when today's close is off the exact trend? | keep 0\|score +-100 beyond a 1e-9 log tolerance | score +-100 beyond 1e-9 log tolerance, 0 within it | Spec: z in sigmas capped at +-100; zero width makes any real distance infinite sigmas. Expected values changed only for that case; the pure-exponential test stays 0. |
| 2026-11-26 | 16 | Where do the shared MAX_PATHS and per-model default tables live? | settings module\|gbm.py and models/__init__ | MAX_PATHS in domain/gbm.py; DEFAULT_MIN_POINTS/HARD_FLOORS built in models/__init__ from per-model constants | Single source, no application-to-settings import; REGISTRY removed |
| 2026-11-26 | 16 | Touch probability rounding helper location | shared kernel round_probability\|local _probability in project_symbol | local _probability (4 dp half-even) | Shared kernel only by ADR; kept to one small application edit, task 17 may move it |
| 2026-11-26 | 18 | Where do the thresholds go in the projection response, and which type? | top-level thresholds reusing ThresholdsBody\|inside target_source | top-level thresholds reusing ThresholdsBody | One OpenAPI schema shared with settings; Projection result carries LabelThresholds. |
| 2026-11-26 | 18 | How is the Monte Carlo weight shown as 0 (D02)? | disabled field showing 0, sends 0\|editable | disabled field showing 0, sends 0 | Weight is always 0 in the score; a stored non-zero value is not shown. |
| 2026-11-26 | 16 | Doc-writer for 08-16? | run now\|fold into 08-17's doc step | fold into 08-17's doc step | Only doc impact is the σ=0 scoring note in ADR 0044, which 08-17's doc step already edits (n12/n29) |
| 2026-11-26 | 18 | Review round 2 after B1 fix? | round 2\|skip | skip | Lean checks: fix as prescribed with two new tests; make check green |
| 2026-11-26 | 17 | Does the 50,000 path cap also lower the published simulate_gbm limit (ADR 0045 says 1..100,000)? | a) one shared cap of 50,000\|b) cap only the Monte Carlo model and settings; simulate_gbm keeps 100,000 | b | ADR 0045 and spec 11 fix simulate_gbm at 1..100,000 and the P1 budget concerns the live projection only; monte_carlo.MAX_PATHS is now the model's own limit |
| 2026-11-26 | 17 | Is settings_version required on the settings PUT for the optimistic check? | a) required\|b) optional: checked when sent; the store also writes only on top of the previous version | b | Keeps the existing frontend PUT (task 18 in flight) working; the store's conditional write still stops two concurrent saves of one version |
| 2026-11-26 | 17 | How do history closes stay Decimal, and where does the currency come from? | a) extend the PriceSeriesSource port: full_series returns SymbolSeries (float series, currency, Decimal closes)\|b) a second port call | a | One price query already returns both; the batch source already used SymbolSeries |
| 2026-11-26 | 17 | What is the result type of GetValuationSettings and the 'one section mapping'? | a) ValuationSettingsView in results.py and a Sections TypedDict in the domain as the single section list\|b) leave as is | a | Queries return result types; SECTIONS, update() and the use case kwargs now share one definition |
| 2026-11-26 | 17 | Implementer role check flags docs after the merge-and-squash repair | send back\|accept | accept | Docs are the doc-writer's checked commit folded in by the standing squash procedure, plus both-sides conflict resolution |
| 2026-11-26 | 19 | Where do whole-document settings errors show? | inside each section\|form-level alert with a readable label | form-level alert with a readable label | Ticket allows it where no single field fits; min_points errors already land on their field |
| 2026-11-26 | 19 | Full review for the small fix-forward 08-19? | review\|skip | skip | Lean checks: tiny, test-pinned fix exactly as the milestone review prescribed; the cleanup gate rerun follows |

## Leftovers

| What | Where | Why | Lines | Schema | Dependency |
| --- | --- | --- | --- | --- | --- |
| Plan contract lines (plan.md:52,70) still say today's price is the last element of series; now horizon.last_close (08-15). Fix in 08-99-close | docs/plans/08-valuation-projections/plan.md | Plan files change only in the close task; briefs for 06-08 point at horizon.last_close meanwhile | 4 |  |  |
| Projection cache: changed past closes with the same last date are not detected; consider the resolved range start in the key or bump RESULT_VERSION on history rewrites | backend/src/app/valuation/domain/projection_cache.py | 10-r1 N1; accepted by Grill Decision 1 | 15 |  |  |
| window_valuations repeats ProjectSymbol's model pipeline and skips the cache; settings change runs every model for every Symbol on the event loop in one transaction | backend/src/app/valuation/application/window_valuations.py | 12-r1 non-blocking; cost for specs 10 and 12 | 60 |  |  |
| Spec 10 needs a rounding rule before LabelThresholds.classify(int) for its fractional weighted score | backend/src/app/valuation/domain/valuation.py | M3 L6; input for spec 10 | 5 |  |  |
| Monte Carlo timing test limit 1.0 s equals the whole P1 budget; tighten to its share; randomness rule misses aliased 'import numpy.random as npr'; redundant type: ignore; rename common.py | backend/tests/valuation/test_monte_carlo.py:151; tests/architecture/rules.py:163; domain/models/common.py | 16-r1 non-blocking | 15 |  |  |
| Settings form sends settings_version and shows the 409 (lost edit across tabs); gbm.py comment on shared limit; field docstrings missing from openapi; InvalidSettingsError knows wire field names; ValuationSettingsView copies field by field; concurrent-session store test | frontend/src/features/settings/ValuationSection.tsx; backend/src/app/valuation/ | 17-r1 N1,N2,N5-N8 | 50 |  |  |
| Valuation screen formats every price in euro; use the projection's currency | frontend/src/lib/format.ts:16; features/valuation/ | Mcleanup F3 | 20 |  |  |
