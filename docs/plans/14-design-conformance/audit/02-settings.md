# Design audit 02: Settings screen

## Visual check

Pairs compared (design `designshots/` vs app `shots/`, 1440px):
- `shell--Settings-valuation.png` vs `desktop-settings-valuation.png` (+ `state-loading-settings-valuation.png`, `phone-settings-valuation.png`)
- `shell--Settings-withdrawal.png` vs `desktop-settings-withdrawal.png` (+ `phone-settings-withdrawal.png`)
- `shell--Settings-error.png` vs `state-settings-withdrawal-error.png`
- `shell--Settings-taxation.png` vs `state-settings-taxation-with-rates.png` and `desktop-settings-taxation.png` (no rates)
- `shell--Settings-saved.png` vs `state-settings-market-data-saved.png` and `desktop-settings-market-data.png`
- App only (no design): `desktop-settings-account.png`, `phone-settings-*.png`. The `empty-settings-*.png` shots are byte-identical to the desktop ones and add nothing.

Results on the 64 existing findings: 58 confirmed, 3 not visible (ST-21, ST-31, ST-32), 3 corrected (ST-04, ST-05, ST-60), 0 removed. New findings: 5 (ST-65V to ST-69V).

Design states with no app image (source-only): Valuation save-error state (ST-31, ST-32; design pattern from `Settings-error`), Valuation with Default model selected (ST-15, ST-21), Withdrawal multiplier error and its Effect fallback (part of ST-46), saved toast for sections other than Market data. App states with no design: Account, loading, taxation empty state, phone width.

Design: artifact ThjQRL6hdgPt9vUi7Jucns, artboards `project/Settings-valuation.dc.html`, `Settings-withdrawal.dc.html`, `Settings-taxation.dc.html`, `Settings-saved.dc.html` (Market data + toast), `Settings-error.dc.html` (Withdrawal with validation error); classes from `ds/etfplanner/components/bundle.css`, tokens from `tokens.css`, layout notes from `canvas.json` ("Settings: 12-col grid, 3 (section nav) + 9 (section card)").
Code: `frontend/src/features/settings/*`, `frontend/src/components/FormField.tsx`, `frontend/src/components/ui/*`, `frontend/src/index.css`, `frontend/src/features/shell/PageHeader.tsx`.
Spec: `docs/specs/D02-shell-dashboard-settings.md` (only lines 24-29, 52-58 touch Settings; they agree with the design except where noted).
All design artboards have `renderVals()` returning `{}`: every value is static markup.

Severity: high = visibly wrong or missing; medium; low = subtle.

---

## 0. Page frame (all tabs)

### ST-01 · missing element · medium
- Design: every Settings artboard, `<header class="ep-pagehead"><h1 class="ep-h1">Settings</h1><div class="meta">One section per area. Each section saves on its own.</div>`.
- App: `SettingsPage.tsx:20` `<PageHeader title="Settings" />` with no `description`.
- Fix: pass `description="One section per area. Each section saves on its own."`.
- Visual: confirmed (all pairs: design shows the description line under "Settings"; app shows the h1 alone).

### ST-02 · wrong structure · medium
- Design: `<div class="ep-grid">` (12 columns, 16px gap) with `<ul class="ep-secnav span-3">` and `<section class="ep-card span-9">`; canvas.json "Settings: 12-col grid, 3 (section nav) + 9 (section card)".
- App: `SettingsPage.tsx:21-22` `flex gap-8` with a fixed `w-48` nav and `Card className="flex-1"`.
- Fix: use a 12-column grid, gap 16px, nav span 3, card span 9.
- Visual: confirmed (all pairs: design nav column ~272px wide with the card starting at x≈560; app nav ~192px, card starts at x≈528 with a ~32px gap).

### ST-03 · wrong style/token · medium
- Design: `.ep-secnav a` = padding 6px 12px, radius-md, `color: var(--muted-foreground)`, weight 500; active `a[aria-current="true"]` = `color: var(--foreground); background: var(--accent); font-weight: 600`; hover = accent background.
- App: `SettingsPage.tsx:30-31` inactive has the default foreground colour (not muted), `py-2` (8px), active `bg-secondary text-secondary-foreground` with no weight change, hover `bg-muted`. The `<nav>` wraps a `<ul>` (`:22-23`); design puts `aria-label="Settings sections"` on the `<ul>` itself (low).
- Fix: muted inactive links, accent background and semibold when active, 6px vertical padding.
- Visual: confirmed (inactive links render in full foreground in the app, muted grey in the design; app active item has the light background but no weight change; app items are spaced ~40px apart vs ~34px in the design). The `aria-label` placement is not visible.

### ST-04 · wrong copy · medium
- Design: section nav label `Taxation (Box 3)` (all artboards, e.g. Settings-taxation line `<a href="Settings-taxation.dc.html" aria-current="true">Taxation (Box 3)</a>`).
- App: `sections.ts:22` `title: "Taxation"`, used for the nav link and the card title (`SettingsPage.tsx:34,42`); the section's own heading already says "Taxation (Box 3)" (`TaxationSection.tsx:252-254`).
- Fix: title "Taxation (Box 3)" in `sections.ts`, and keep a single heading (see ST-05).
- Visual: corrected — the images show the nav and the card title read "Taxation" while the section's own heading already reads "Taxation (Box 3)" (`TaxationSection.tsx:252-254`), so the app is inconsistent with itself as well as with the design; fix the nav/card title (`sections.ts:22`) and keep one heading.

### ST-05 · wrong structure · high
- Design: card holds one heading block per section: `<h2 class="ep-h2">Valuation</h2><p class="ep-help" style="font-size:13px;line-height:18px">…description…</p>`; nothing else above the form.
- App: `SettingsPage.tsx:41-43` renders `CardTitle` with the section title, and each section renders its own heading again: `ValuationSection.tsx:360` `<h3>Valuation</h3>`, `WithdrawalSection.tsx:230`, `TaxationSection.tsx:252`, `MarketDataSection.tsx:83`, `AccountSection.tsx:44` ("Change password"). Result: two stacked headings of about the same size (card title `leading-none font-semibold`, `card.tsx:29`; section h3 `text-base font-medium`): identical on Valuation, Withdrawal and Market data ("Valuation" / "Valuation"), different on Taxation ("Taxation" / "Taxation (Box 3)") and Account ("Account" / "Change password"). None of the four designed sections has the design's description line (Account has its own, undesigned).
- Fix: one h2 (18/28 semibold) plus the section description; drop the duplicate h3.
- Visual: corrected — duplicate heading confirmed on Valuation, Withdrawal and Market data ("Valuation" / "Valuation"); on Taxation the two differ ("Taxation" / "Taxation (Box 3)") and on Account ("Account" / "Change password"). Account does have a description line ("Changing it signs you out in every other browser."), so "no section has a description" holds only for the four designed sections. Both headings render at roughly 16px (card title semibold, section h3 medium), neither at the design's 18/28 semibold; the loading state (`state-loading-settings-valuation.png`) also shows both.

### ST-06 · wrong style/token · medium
- Design: `.ep-card` radius `--radius-lg` (8px), `padding: 24px; display:flex; flex-direction:column; gap: 24px` (Taxation and Market data: gap 20px), `box-shadow: var(--shadow-sm)`.
- App: `components/ui/card.tsx:9` `rounded-xl` (12px with `--radius: 0.5rem` + 4px), `py-6` + `px-6` on header/content, `gap-4`.
- Fix: 8px radius, 24px padding, 24px (20px) section gap.
- Visual: confirmed (app card corners visibly rounder than the design's; spacing between blocks tighter).

### ST-07 · wrong structure · high
- Design: each section's form spans the whole 9-column card (Valuation tables at 7/5 split, 4-column parameter grids).
- App: `ValuationSection.tsx:210` and `WithdrawalSection.tsx:69,165` `max-w-xl` (576px); `MarketDataSection.tsx:82` `max-w-md`.
- Fix: remove the max-width caps; lay out with the design's internal 12-column grids.
- Visual: confirmed (Valuation and Withdrawal fields stop at x≈1130 of a card reaching x≈1366; Market data and Account inputs stop at x≈1000).

### ST-08 · wrong structure · medium
- Design: fieldsets separated by `<hr style="border-top:1px solid var(--border)">`; each fieldset `legend.ep-h3` (14/20, weight 600) followed by a help line `p.ep-help` (12/16 muted) at `margin-top:-8px`.
- App: no dividers; legends `text-sm font-medium` (500) (`ValuationSection.tsx:212,266,272,328,338`); no help lines.
- Fix: add dividers, semibold legends and the help line under each legend.
- Visual: confirmed (no dividers between fieldsets; legends render at label weight and sit directly above the first field label; no help lines).

### ST-09 · wrong structure · high
- Design: action row at the card bottom: `<div class="ep-row" style="border-top:1px solid var(--border); padding-top:16px">` with a primary button named after the section ("Save valuation settings", "Save withdrawal settings", "Save Box 3 rates", "Save market data settings") and, on Valuation/Withdrawal, a ghost reset button.
- App: bare `Button` labelled "Save" (`ValuationSection.tsx:348`, `MarketDataSection.tsx:71`), "Save target"/"Save multipliers" (`WithdrawalSection.tsx:100,191`), per-row "Save" (`TaxationSection.tsx:224`); no top border row.
- Fix: one bordered action row per section with the design labels (details per tab below).
- Visual: confirmed (Valuation "Save", Withdrawal "Save target" / "Save multipliers", Taxation per-row "Save", Market data "Save"; none has a bordered action row).

### ST-10 · missing element · high
- Design: shadcn-equivalent controls used throughout: `.ep-select` with chevron, `.ep-switch` (role=switch), `.ep-radio` card radios, `.ep-table` tables, `.ep-alert`, `.ep-adorn` (prefix/suffix inside input), `.ep-toast`, ghost and link buttons.
- App: `components/ui/` holds only badge, button, card, input, skeleton. Button variants are only default/secondary/outline (`button.tsx:10-13`): no `ghost`, `link` or icon size. Selects are raw `<select className="h-9 rounded-md border bg-transparent">` (`ValuationSection.tsx:249,282,314`); checkbox for the switch (`WithdrawalSection.tsx:87`).
- Fix: add Select, Switch, RadioGroup (card style), Table, Alert, input adornment, Toast and ghost/link/icon button variants.
- Visual: confirmed (native selects with the browser chevron on Valuation, native radios and checkboxes in browser-blue on Valuation/Withdrawal/Taxation, no tables, alerts, adornments or ghost buttons anywhere).

### ST-11 · wrong style/token · high (global; overlaps the shell audit)
- Design: `tokens.css` uses IBM Plex Sans / IBM Plex Mono and fixed hex tokens, e.g. `--primary:#1f3d63`, `--input:#8b96a3`, `--muted-foreground:#57636f`, model colours `--model-trend-channel:#1f6fb2`, `--model-monte-carlo:#d08a00`, `--model-record-high:#b5395f`, `--model-technical:#2e9e6a`, valuation `--valuation-overpriced:#1d7a45`, `--valuation-on-price:#6b7682`, `--valuation-underpriced:#3b6694` (each with -subtle/-text), `--status-{info,warning,error,success}-{subtle,text,border}`, `--target-source-subtle:#e9eef5`.
- App: `index.css:11-56` Inter font, different oklch values; Monte Carlo purple (`--series-monte-carlo: oklch(0.58 0.14 300)`), drawdown orange (`oklch(0.62 0.13 45)`), technical teal (`hue 190`), underpriced amber (`--label-underpriced: oklch(0.65 0.13 70)`); no status subtle/text/border tokens, no target-source-subtle. Settings needs model swatches, valuation badges and alerts in these colours.
- Fix: replace the token set with the design's tokens.css (names and values) and load IBM Plex.
- Visual: confirmed (Inter rather than IBM Plex in every app image; primary button is a teal blue rather than the design's navy #1f3d63; input borders are visibly lighter than the design's #8b96a3). Model and valuation colours are not visible in the app images (the app shows no swatches or badges here).

### ST-12 · wrong style/token · medium
- Design: inline field error `p.ep-error` = icon (circle-alert, 14px) + text, `color: var(--status-error-text)` (#a11d14), 12/16; invalid input border `var(--destructive)`; label `.ep-field > label` 13/18 weight 500; help `.ep-help` 12/16 muted; field gap 6px.
- App: `FormField.tsx:17-36` gap 1.5 (6px) OK, label `text-sm` (14px), error `text-xs text-destructive` with no icon; input adds a destructive ring (`input.tsx:11`).
- Fix: error line with the alert icon and status-error-text colour; 13px labels.
- Visual: confirmed (`state-settings-withdrawal-error.png`: plain red text, no icon; labels render at 14px vs 13px in the design).

---

## 1. Valuation tab (`Settings-valuation.dc.html` vs `ValuationSection.tsx`)

### Section header

### ST-13 · missing element · medium
- Design: `<p class="ep-help">How target prices, valuation scores and labels are computed. Changes apply everywhere, including the withdrawal plan.</p>`.
- App: `ValuationSection.tsx:359-362` only an h3 "Valuation".
- Fix: add the description under the h2.
- Visual: confirmed.

### Target source

### ST-14 · wrong structure · high
- Design: legend "Target source", help "Which result drives target prices, the score and the plan's limit price.", then two `label.ep-radio` cards side by side (`grid-template-columns: repeat(2, …)`), each with a dot, a bold title and a description: **Consensus** "Weighted average of the models that give a value. A model with no value is left out and the rest re-weighted."; **Default model** "One model drives targets and score. Falls back to the consensus, with a notice, when it gives no value." Selected card: `border-color: var(--primary); background: var(--target-source-subtle)`.
- App: `ValuationSection.tsx:211-232` two plain native radios stacked (`flex items-center gap-2 text-sm`), titles only, no help, no descriptions, no card styling.
- Fix: two-column radio cards with the design copy.
- Visual: confirmed (two stacked native radios, titles only).

### ST-15 · wrong structure · high
- Design: below the radios, a 12-col grid: span 7 = table "Consensus weights" (always visible); span 5 = "Default model" select (always visible, `disabled` with muted background while Consensus is selected) with help "Used only when Default model is selected." and an info alert.
- App: `ValuationSection.tsx:233-262` swaps content: weights only when Consensus, a select labelled "Model" only when Default model.
- Fix: always show both; disable the select under Consensus (and, by the design's logic, keep weights visible under Default model).
- Visual: confirmed (`desktop-settings-valuation.png` with Consensus selected shows the weights and no Default model select).

### ST-16 · wrong structure · high
- Design: weights as `table.ep-table` with `<caption>Consensus weights</caption>`, columns "Model" (10px colour swatch + model name), "Weight" (right-aligned 80px input + " %"), "In the score" (e.g. "33,3%", Monte Carlo "0% (no score)" muted), and `<tfoot>` "Total | 100% | 100%".
- App: `ValuationSection.tsx:234-243` a 2-column grid of FormFields labelled "Weight Trend channel" etc.; no table, swatches, % unit, score column or total.
- Fix: build the weights table as designed.
- Visual: confirmed (2-column FormField grid, "Weight Trend channel" etc., relative values "1", no %, score column or total).

### ST-17 · wrong structure (behaviour bug) · high
- Design: Monte Carlo weight is an editable input (`value="25"`, not disabled); only its "In the score" share is 0 ("0% (no score)"). Info alert: "Monte Carlo gives targets but no score, so its share of the score is always 0 and the others are re-weighted." Glossary (Consensus): "Monte Carlo has weight 0 in the score and contributes to targets only."
- App: `ValuationSection.tsx:46` `numbers["weights.monte_carlo"] = "0"` regardless of the stored value, `:239-240` input disabled with hint "Targets only, weight 0 in the score"; `toBody` (`:85`) then sends `monte_carlo: 0`, so any save silently drops Monte Carlo from the consensus targets.
- Fix: load and save the stored Monte Carlo weight, keep it editable, and show the 0 only in the "In the score" column.
- Visual: confirmed for the display (Monte Carlo weight renders disabled at "0" with "Targets only, weight 0 in the score"); the silent save-time overwrite is code-only and not visible.

### ST-18 · needs backend · medium
- Design: weights shown as percentages summing to "Total 100%", plus a derived "In the score" column (re-weighted shares without Monte Carlo).
- App/API: `WeightsBody` weights are relative numbers 0-1000 (openapi `Weight` max 1000; backend default `DEFAULT_WEIGHT = 1.0` in `valuation/domain/consensus.py:13`); no field gives each model's share of targets or of the score.
- Fix: valuation module exposes normalised target and score shares (or the owner accepts the frontend dividing for display); decide whether weights are entered as % or relative units.
- Visual: confirmed for what shows (app weights "1" relative units vs design "25 %" and a derived score column); the backend gap itself is not visible.

### ST-19 · wrong copy · high
- Design model names: "Log-linear trend channel", "Monte Carlo GBM", "Record high / drawdown", "Technical indicators" (weights table, default model options, parameter cards, minimum points labels).
- App: `ValuationSection.tsx:23-28` "Trend channel", "Monte Carlo", "Record high", "Technical".
- Fix: use the design names everywhere.
- Visual: confirmed ("Trend channel", "Monte Carlo", "Record high", "Technical" throughout).

### ST-20 · missing element · medium
- Design: `div.ep-alert.ep-alert-info` with info icon: "Weights set the share of each model in the consensus target prices. Monte Carlo gives targets but no score, so its share of the score is always 0 and the others are re-weighted."
- App: none (only the hint on the disabled field, `ValuationSection.tsx:239`).
- Fix: add the info alert in the right column.
- Visual: confirmed.

### ST-21 · wrong copy · low
- Design: select label "Default model" (`<label for="dm">Default model</label>`).
- App: `ValuationSection.tsx:246-248` "Model".
- Fix: label "Default model".
- Visual: not visible (the app's "Model" select is hidden while Consensus is selected in the only app image).

### Label thresholds

### ST-22 · wrong copy · high
- Design: legend "Label thresholds", help "The valuation score runs from −100 to +100. Scores between the two thresholds are On price."; fields in order "Overpriced above" (`value="+33"`) then "Underpriced below" (`value="−33"`), signed values.
- App: `ValuationSection.tsx:265-269` "Lower threshold" then "Upper threshold", no help, values unsigned via `String(value)` ("33", "-33" with ASCII hyphen).
- Fix: rename, reorder (upper first), show signed values with the design's minus, add the help.
- Visual: confirmed ("Lower threshold" -33 first, "Upper threshold" 33 second, ASCII hyphen, no plus sign, no help).

### ST-23 · missing element · high
- Design: `div.ep-gauge` (span 6) beside the two fields: three-band track (underpriced / on price / overpriced subtle fills with coloured borders), scale "−100 / −33 / +33 / +100", and badges `ep-val-under` "Underpriced", `ep-val-on` "On price", `ep-val-over` "Overpriced"; fields span 3 each.
- App: no gauge; `grid grid-cols-2` fields only.
- Fix: add the gauge reflecting the entered thresholds; 3+3+6 columns.
- Visual: confirmed.

### Suggested analysis period

### ST-24 · wrong structure · high
- Design: legend "Suggested analysis period", help "When you choose a sell window, this period is suggested. You can still override it on the Symbol screen."; a fixed table (max-width 560px) "Sell window | Suggested period" with four rows "Up to 1 month", "Up to 6 months", "Up to 2 years", "Longer than 2 years", each with one period select.
- App: `ValuationSection.tsx:271-325` legend "Suggested period"; editable day bounds per step ("Window up to (days) 1"), a period select, a "Remove" button per step, an "Add period step" button and a separate "Longer windows" select.
- Fix: render the rule as the fixed four-row table with selects only; remove day inputs and add/remove buttons. The API (`PeriodRuleBody.steps[].max_days`) already holds the bounds (defaults 1 month, 6 months, 2 years in `valuation/domain/analysis_period.py:81-85`), so the row labels map from those.
- Visual: confirmed (three rows of day input + period select + "Remove", "Add period step", separate "Longer windows" select). See also ST-65V for how the day bounds render.

### ST-25 · wrong copy · low
- Design: period option "Max".
- App: `ValuationSection.tsx:29,289` shows the enum value "MAX".
- Fix: display "Max" (glossary also writes Max).
- Visual: confirmed ("MAX").

### Model parameters

### ST-26 · wrong structure · high
- Design: legend "Model parameters", help "Defaults suit most ETFs. Change them only if you know what they do."; a 2-col grid of bordered sub-cards (1px border, 8px radius, 16px padding), each titled with swatch + model name: Log-linear trend channel → "Band width k" (help "Low / high = fair × e^(∓kσ)."); Monte Carlo GBM → "Paths" (help "More paths: steadier results, slower."); Technical indicators (full width, 4 columns) → "Bollinger length (days)", "Bollinger width (σ)", "RSI length (days)", "Moving average (days)"; footnote "Record high / drawdown has no parameters." Inputs max 200px wide in the first two cards.
- App: `ValuationSection.tsx:327-335` flat 2-col grid: "Trend channel k", "Monte Carlo paths", "Bollinger length", "Bollinger width", "RSI length", "Moving average length"; no grouping, swatches, units, help or footnote.
- Fix: per-model sub-cards with the design labels, units and help.
- Visual: confirmed.

### Minimum data points

### ST-27 · wrong structure · medium
- Design: legend "Minimum data points", help "Daily closes a model needs in the analysis period. With fewer, the Symbol screen shows a too-few-data warning."; 4 columns; labels are the model names only.
- App: `ValuationSection.tsx:337-340` 2 columns; labels "Minimum data points Trend channel" etc.; no help.
- Fix: 4 columns, model-name labels, help line.
- Visual: confirmed (2 columns, labels "Minimum data points Trend channel" etc.).

### Number display

### ST-28 · wrong copy · low
- Design: Dutch formatting with grouping and fixed decimals: "10.000" paths, "1,0" k, "2,0" σ.
- App: `ValuationSection.tsx:40` `String(value).replace(".", ",")` gives "10000", "1", "2".
- Fix: format with thousands separators and the design's decimals.
- Visual: confirmed ("10000", "1", "2" vs "10.000", "1,0", "2,0").

### Actions

### ST-29 · wrong copy · medium
- Design: primary "Save valuation settings".
- App: `ValuationSection.tsx:348` "Save".
- Fix: rename.
- Visual: confirmed.

### ST-30 · needs backend · medium
- Design: ghost button "Reset to defaults" next to Save.
- App: none. API: `GET/PUT /api/v1/valuation/settings` only; no defaults endpoint or reset command (defaults live in `valuation/domain/valuation_settings.py`). The frontend may not hard-code them (no business logic in the frontend).
- Fix: valuation module adds a reset command or `GET /valuation/settings/defaults`; then add the ghost button.
- Visual: confirmed (no reset button).

### Errors

### ST-31 · wrong structure · medium
- Design (error pattern, Settings-error): failed save shows `div.ep-alert.ep-alert-error role="alert"` at the top of the card, title "Nothing was saved", body "Fix the N fields below and save again."; inline field errors with icon.
- App: `ValuationSection.tsx:342-346` a red paragraph just above Save with joined API messages; local refusals show only inline.
- Fix: top-of-card error alert with the design copy and the count of invalid fields.
- Visual: not visible (no Valuation error image for the app; the pattern is confirmed on Withdrawal, see ST-45).

### ST-32 · wrong copy · low
- Design: number error "Enter a number, like 1,5." (Settings-error).
- App: `ValuationSection.tsx:22` "Enter a number such as 2,5".
- Fix: use the design phrasing.
- Visual: not visible (no Valuation error image).

---

## 2. Withdrawal tab (`Settings-withdrawal.dc.html`, `Settings-error.dc.html` vs `WithdrawalSection.tsx`)

### Section header

### ST-33 · missing element · medium
- Design: description "What you want to withdraw this year and how the plan reacts to valuation. The plan recalculates when you save."
- App: `WithdrawalSection.tsx:229-232` only an h3 "Withdrawal".
- Fix: add the description.
- Visual: confirmed.

### ST-34 · wrong structure · high
- Design: one form, two fieldsets ("Yearly target", "Valuation scaling"), one action row "Save withdrawal settings" + ghost "Reset scaling to defaults".
- App: two separate forms (`TargetForm` `:68-104`, `MultipliersForm` `:164-195`) each with its own button ("Save target", "Save multipliers") and its own toast; an h4 between them (`:206`).
- Fix: one form and one Save that issues `putWithdrawalYear` and `putWithdrawalSettings`; reset button beside it.
- Visual: confirmed (two buttons "Save target" and "Save multipliers" with the "Multipliers by portfolio label" heading between them).

### Yearly target

### ST-35 · missing element · high
- Design: fieldset legend "Yearly target"; "Year" select (span 3, options 2026/2027) before the target.
- App: no legend, no year control; year is taken from the plan (`WithdrawalSection.tsx:225-227`), with fallback text "Could not load the plan; showing {year}." (`:233-237`).
- Fix: add the Year select (span 3). API: `GET/PUT /api/v1/withdrawal/years/{year}` takes any year, so the select works today; which years to offer (design shows this year and next) is not given by any endpoint, so the list would be plan year and plan year + 1 unless the withdrawal module adds a list of selectable years.
- Visual: confirmed (no legend, no Year select).

### ST-36 · wrong structure · medium
- Design: label "Yearly target", € prefix inside the input (`div.ep-adorn><span>€</span>`), right-aligned number, span 4 of 12; help "A soft target: a shortfall is allowed and not carried over."
- App: `WithdrawalSection.tsx:70-85` label "Yearly target (€)", no prefix, left-aligned, full form width; hint "The amount you want to withdraw in {year}. A soft target." or, when prefilled, "Prefilled from last year's target; save to set the target for {year}."
- Fix: label "Yearly target", € adornment, right-aligned, span 4, design help text. (The prefilled hint has no design counterpart; keep or drop is the owner's call.)
- Visual: confirmed (label "Yearly target (€)", left-aligned, no € prefix, field ~576px wide; hint "The amount you want to withdraw in 2026. A soft target.").

### ST-37 · wrong copy · low
- Design: amount shown "24.000,00".
- App: `WithdrawalSection.tsx:31` `show()` gives "24000,00".
- Fix: format with thousands separators.
- Visual: confirmed ("24000,00").

### ST-38 · wrong structure · high
- Design: "Dividends count toward the target" as a label above an `ep-switch` (role=switch) with a state text "On", help "Dividends received this year count as withdrawn, so the plan sells less."
- App: `WithdrawalSection.tsx:86-93` a native checkbox with inline label, no help, no On/Off text.
- Fix: Switch with state text and help.
- Visual: confirmed (native checkbox with inline label, no help, no On text).

### Valuation scaling

### ST-39 · wrong copy · high
- Design: fieldset legend "Valuation scaling", help "The monthly amount is what is still to withdraw divided by the months left, multiplied by the factor for the portfolio's label. Sell more when prices are high, less when they are not."
- App: `WithdrawalSection.tsx:206` h4 "Multipliers by portfolio label" (outside the form) and `:166-168` "Each month's amount is multiplied by the factor for the portfolio label."
- Fix: legend and help as designed.
- Visual: confirmed.

### ST-40 · wrong structure · high
- Design: table (max-width 640px) "Label | Multiplier | Effect": label column is the valuation badge (`ep-val-over` Overpriced, `ep-val-on` On price, `ep-val-under` Underpriced); multiplier is a 100px right-aligned input with "×" prefix; effect column muted text "Sell 50% more than the base amount", "Sell 25% less than the base amount", "Never sell underpriced ETFs (fixed)".
- App: `WithdrawalSection.tsx:169-184` a 3-column grid of FormFields "Overpriced multiplier", "On price multiplier", "Underpriced multiplier"; no badges, × prefix or effect text.
- Fix: build the table. The effect sentence is derived from the multiplier (×1,5 → 50% more); computing it in the frontend is presentation-only, flag to the owner if that counts as business logic.
- Visual: confirmed.

### ST-41 · wrong structure · medium
- Design: underpriced multiplier input `disabled`, value 0, effect "Never sell underpriced ETFs (fixed)".
- App: `WithdrawalSection.tsx:170-183` underpriced is editable like the others. Backend accepts 0-3 for underpriced (`withdrawal/domain/portfolio_label.py:59-68`, openapi `Multiplier-Input` max 3).
- Fix: render it disabled at 0. Optional backend follow-up (withdrawal): enforce underpriced = 0 if it is really fixed.
- Visual: confirmed (underpriced field editable, "0,00").

### ST-42 · wrong copy · low
- Design: multipliers shown "1,5", "0,75", "0".
- App: shows the API strings with comma, e.g. "1,50", "0,75", "0,00" (`WithdrawalSection.tsx:110`; glossary "Withdrawal settings … shown with two decimals").
- Fix: owner decides; the design wins over the glossary's two-decimal rule unless the owner says otherwise.
- Visual: confirmed ("1,50", "0,75", "0,00").

### Actions

### ST-43 · wrong copy · medium
- Design: "Save withdrawal settings".
- App: "Save target" (`:100`), "Save multipliers" (`:191`).
- Fix: one button "Save withdrawal settings".
- Visual: confirmed.

### ST-44 · needs backend · medium
- Design: ghost "Reset scaling to defaults".
- App: none. API: `GET/PUT /api/v1/withdrawal/settings` only; defaults (1.5, 0.75, 0) live in the domain (`portfolio_label.py:59-61`), no defaults endpoint.
- Fix: withdrawal module exposes defaults or a reset command; then add the ghost button.
- Visual: confirmed.

### Validation error state (`Settings-error.dc.html`)

### ST-45 · missing state · high
- Design: on failed save, `div.ep-alert.ep-alert-error role="alert"` directly under the section header: title "Nothing was saved", body "Fix the 2 fields below and save again."
- App: `WithdrawalSection.tsx:94-98,185-189` a red paragraph above each form's button, only for API problems; local refusals give no summary.
- Fix: top-of-card error alert with field count.
- Visual: confirmed (`state-settings-withdrawal-error.png` vs `shell--Settings-error.png`: no alert at the top of the card; only the inline field error).

### ST-46 · wrong copy · medium
- Design: target error "Enter € 0,00 or more." (with icon, value "−2.400,00", `aria-invalid`); multiplier error "Enter a number, like 1,5." shown right-aligned under the input inside the table cell, and the Effect cell falls back to "Sell more than the base amount".
- App: `WithdrawalSection.tsx:20-21` "Enter an amount such as 12000,00", "Enter a number such as 1,50"; a negative target passes the local parse and relies on the server's message (could not verify the server's wording); errors show below FormField without icon.
- Fix: design messages, including a local "Enter € 0,00 or more." for negatives; error inside the table cell; generic effect text while invalid.
- Visual: confirmed for the target ("Enter an amount such as 12000,00", no icon); the multiplier error and the Effect fallback are not visible in the app image.

### ST-47 · wrong structure · low
- Design (error artboard): the invalid target's help text is replaced by the error; the error state shows no Reset button and no scaling help line.
- App: `FormField.tsx:27-36` shows hint and error together.
- Fix: show the error instead of the hint when invalid. (Whether Reset is hidden on error is ambiguous; see "could not verify".)
- Visual: confirmed (hint "The amount you want to withdraw in 2026. A soft target." and the error show together).

---

## 3. Taxation (Box 3) tab (`Settings-taxation.dc.html` vs `TaxationSection.tsx`)

### ST-48 · wrong structure · medium
- Design: header row `justify-content: space-between`: left h2 "Taxation (Box 3)" + description "The rules for each year's Box 3 estimate. Rules change often, so enter each year's values yourself. A year without rates gets no estimate." (max 560px); right `ep-btn-outline` "Add year" with a plus icon.
- App: `TaxationSection.tsx:252-254` h3 only, no description; "Add year" outline button without icon below the table (`:295-299`).
- Fix: header row with description and the Add year button (plus icon) top right.
- Visual: confirmed (`state-settings-taxation-with-rates.png`, `desktop-settings-taxation.png`: no description, "Add year" without icon below the table/empty text).

### ST-49 · wrong style/token · medium
- Design: `div.ep-table-wrap` (bordered, 8px radius) + `table.ep-table`: header cells muted background, 36px high, 12px muted; rows 40px; numeric columns right-aligned; visually hidden caption "Box 3 rates per year".
- App: `TaxationSection.tsx:269-293` plain `<table className="w-full text-sm">`, no wrapper border, left-aligned headers without background, `p-2` cells.
- Fix: use the Table component with design styling and caption.
- Visual: confirmed (no wrapper border, header row without muted background, left-aligned headers).

### ST-50 · wrong copy · medium
- Design: column headers "Year", "Deemed return", "Tax-free allowance", "Rate" (units live in the inputs), plus a visually hidden "Actions" column.
- App: `TaxationSection.tsx:272-278` "Deemed return %", "Allowance per person €", "Rate %", "Fiscal partner", "Your allocation %", and an unlabelled column.
- Fix: design headers; units as adornments.
- Visual: confirmed ("Deemed return %", "Allowance per person €", "Rate %", "Fiscal partner", "Your allocation %" with the last two wrapping to two lines).

### ST-51 · extra element · medium
- Design: no fiscal partner or allocation columns; D02 spec line 29 also lists only "deemed return, tax-free allowance, rate".
- App: `TaxationSection.tsx:201-220,276-277` "Fiscal partner" checkbox and "Your allocation %" input per row. API requires `fiscal_partner` (`Box3RatesBody` required list) and spec 07 modelled it ("Fiscal partner (Q3): modelled", `docs/specs/07-box3-tax-estimate.md:94`).
- Fix: remove from the table per the design; owner decides where fiscal partner/allocation live (spec 07 conflict, not D02).
- Spec conflict (spec 07, not D02): "Each year's settings hold the deemed return, the tax-free allowance **per person**, the rate, **fiscal partner** (yes/no) and the **owner's allocation** of the Box 3 base."
- Visual: confirmed (checkbox and "–" allocation cells per row).

### ST-52 · wrong structure · medium
- Design: inputs with adornments: deemed return 120px with "%" suffix, allowance 150px with "€" prefix, rate 100px with "%" suffix; 30px tall; right-aligned; values "6,00", "51.396,00", "36,00".
- App: `TaxationSection.tsx:149-157` plain full-width Inputs, no adornments, left-aligned; allowance shown without grouping (`comma()` `:45`).
- Fix: adorned, right-aligned, fixed-width inputs; grouped amounts; percentages with two decimals.
- Visual: confirmed (full-width left-aligned inputs, "57684,00" ungrouped; the rate also shows "36" with no decimals while the design shows "36,00").

### ST-53 · wrong structure · low
- Design: rows newest first (2027, 2026, 2025, 2024, 2023).
- App: renders API order; the backend lists ascending (`taxation/adapters/outbound/box3_rates.py:53` `order_by(Row.year)`).
- Fix: sort descending in the view (or change the query order).
- Visual: confirmed (2025 above 2026).

### ST-54 · missing state · medium
- Design: a year without rates appears as a row: year "2027", cells merged (`colspan="3"`) with `ep-badge-warning` + warning icon "No rates set: no estimate for 2027", and a ghost icon button "Edit 2027" (pencil).
- App: years without rates are not shown; a new year is a blank editable row after "Add year" (`TaxationSection.tsx:291`).
- Fix: show the missing-rates row with the warning badge and an edit button. Which years to list as missing is not in the API (`listBox3Rates` returns only stored years); glossary says years run "from 2000 to next year", so the frontend can show next year when absent, or the taxation module returns years lacking rates. Needs backend if the rule is more than "next year".
- Visual: confirmed (no missing-rates row).

### ST-55 · needs backend · high
- Design: each saved row ends with a ghost icon button "Delete {year}" (trash icon).
- App: no delete. API: only `GET /api/v1/box3/rates` and `PUT /api/v1/box3/rates/{year}`; no DELETE.
- Fix: taxation module adds `DELETE /api/v1/box3/rates/{year}`; then the delete button.
- Visual: confirmed (no delete button).

### ST-56 · wrong structure · high
- Design: no per-row save; one bottom action row "Save Box 3 rates" (primary) + link button "Open the Box 3 estimate" (`ep-btn-link`, 8px left margin).
- App: a "Save" button per row (`TaxationSection.tsx:221-232`), no link to the estimate.
- Fix: one "Save Box 3 rates" for edited rows (one PUT per changed year; no bulk endpoint exists, optional taxation follow-up) and a link to the existing `/box3` route (`router.tsx:67`).
- Visual: confirmed (filled primary "Save" per row, no estimate link).

### ST-57 · missing element · medium
- Design: help under the table "Estimate = (value on 1 January − tax-free allowance, at least € 0) × deemed return × rate. Rates are entered as percentages between 0 and 100."
- App: none.
- Fix: add the help line.
- Visual: confirmed.

### ST-58 · wrong copy · low
- Design: no empty-state artboard for Taxation; app shows "No rates yet. Enter rates per year from the Belastingdienst's published figures." (`TaxationSection.tsx:263-267`). Not a difference, noted only because the design gives no copy to check against.
- Visual: confirmed the app copy (`desktop-settings-taxation.png`); no design to compare.

---

## 4. Market data tab (`Settings-saved.dc.html` vs `MarketDataSection.tsx`)

### ST-59 · missing element · medium
- Design: description "How often prices are fetched from the data provider."
- App: `MarketDataSection.tsx:82-85` h3 only.
- Fix: add the description.
- Visual: confirmed.

### ST-60 · wrong structure · medium
- Design: two fields side by side (span 4 + span 4 of 12): "Minimum quote refresh interval" with a "minutes" suffix inside the input (right-aligned value "15"); "Daily price update" (value "22:00").
- App: `MarketDataSection.tsx:47-64` stacked in a `max-w-md` column; label "Minimum quote refresh interval (minutes)" with `type="number"` (spinner); label "Daily job time (Europe/Amsterdam)" with `type="time"`, which renders the browser's time control (clock icon, left-aligned "18:30") rather than the design's plain right-aligned "22:00" field.
- Fix: two columns, "minutes" adornment, right-aligned values, design labels; style the time field like the other inputs.
- Visual: corrected — images also show the time field as a native time input with a clock icon and left-aligned "18:30" (design: plain right-aligned "22:00"), and both fields ~448px wide stacked; the number field shows a plain "15" with no unit inside.

### ST-61 · wrong copy · medium
- Design help: interval "A delayed quote is refreshed when you open a symbol, at most this often. Keeps within the provider's limits."; time "Time the daily closing prices are fetched."
- App: `MarketDataSection.tsx:52` "A quote is not fetched again before this many minutes have passed."; `:60` "When the daily price job runs."
- Fix: design help text.
- Visual: confirmed.

### ST-62 · wrong copy · medium
- Design: "Save market data settings" in a bordered action row.
- App: `MarketDataSection.tsx:71` "Save".
- Fix: rename and place in the action row.
- Visual: confirmed.

---

## 5. Account tab

### ST-63 · (not comparable)
- Design: "Account" appears only as a nav link (`<a href="#account">Account</a>`); there is no Account artboard. App: `AccountSection.tsx` (change password). Both sides have the tab; only the shared frame findings (ST-05, ST-06, ST-09, ST-12) apply. Its button "Change password" and heading "Change password" cannot be checked against a design.
- Visual: confirmed (`desktop-settings-account.png`: duplicate-style heading "Account" / "Change password", a description line, inputs capped at ~448px, bare "Change password" button); no design to compare.

Tabs in app but not in design: none (Account and Market data are both in the design's section nav). Tabs in design but not in app: none.

---

## 6. Saved confirmation (`Settings-saved.dc.html` vs `SettingsSaved.tsx`)

### ST-64 · wrong structure · medium
- Design: `div.ep-toast role="status"` bottom-right 24px, width 356px, padding 16px, `align-items:flex-start`, success icon (circle-check in `var(--status-success)`), bold title "Settings saved" (14/20 600) and a muted second line "Market data settings are in effect.", close button `aria-label="Close"` (ghost icon button).
- App: `SettingsSaved.tsx:7-20` one line "Settings saved", no icon, no second line, `aria-label="Dismiss"`, auto width, `px-4 py-3`.
- Fix: add icon, per-section description ("{Section} settings are in effect."), width 356px, label "Close". Consider a single shared toaster (sonner, per bundle.css comment "Toast (sonner)") rather than one toast per form.
- Visual: confirmed (`state-settings-market-data-saved.png`: single line "Settings saved" + X, no icon, no second line, auto width; position bottom-right ~24px matches).

---

## 7. Found in the visual check

### ST-65V · wrong copy · medium
- Images: `shell--Settings-valuation.png` vs `desktop-settings-valuation.png` (Suggested analysis period).
- Design: rows labelled "Up to 1 month", "Up to 6 months", "Up to 2 years", "Longer than 2 years".
- App: the day-bound inputs show the raw API values with a comma: "30,4375", "182,625", "730,5" (labelled "Window up to (days) 1/2/3"). Fractional days are meaningless to the owner. Code: `ValuationSection.tsx:40` (`text()` = `String(value).replace(".", ",")`), `:60` (`maxDays: text(step.max_days)`), `:276` (label).
- Fix: covered by ST-24 (fixed four-row table with month/year labels mapped from `max_days`); until then, never show the raw fractional day count.

### ST-66V · wrong style/token · medium
- Images: every pair with number fields (Valuation thresholds, weights, parameters, minimum points; Withdrawal target and multipliers; Taxation rates; Market data interval).
- Design: `.ep-input.num { text-align: right }` and `input { font-variant-numeric: tabular-nums }` (`bundle.css:9,97`); every numeric value sits right-aligned in its field ("+33", "−33", "1,0", "10.000", "250").
- App: all numeric inputs left-aligned, proportional figures. Code: `components/ui/input.tsx:10` (no numeric variant), `FormField.tsx` and the section forms pass no alignment (no `text-right`/`tabular-nums` anywhere in `features/settings/`).
- Fix: a numeric input variant (right-aligned, tabular nums) used for every number and amount field. ST-36, ST-52 and ST-60 already ask this for their fields; this extends it to Valuation.

### ST-67V · wrong style/token · low
- Images: `shell--Settings-valuation.png` (disabled Default model select) and `shell--Settings-withdrawal.png` (disabled underpriced multiplier) vs `desktop-settings-valuation.png` (disabled Monte Carlo weight).
- Design: disabled input = `background: var(--muted); color: var(--muted-foreground)` at full opacity (`bundle.css:96`).
- App: disabled input fades the whole control to 50% opacity (border and text washed out, white background). Code: `components/ui/input.tsx:10` `disabled:opacity-50`.
- Fix: muted background and muted text for disabled inputs and selects, no opacity.

### ST-68V · wrong structure · low
- Images: `shell--Settings-valuation.png` vs `desktop-settings-valuation.png` (Label thresholds, Suggested period, Model parameters, Minimum data points).
- Design: legend, then help line, then a clear gap before the fields.
- App: each legend sits flush on the first field label with no space ("Label thresholds" directly above "Lower threshold", "Minimum data points" above "Minimum data points Trend channel"), so legend and label read as one two-line label. Code: `ValuationSection.tsx:265-266,271-272,327-328,337-338` (legend inside a `grid`/`flex` fieldset, which gets no gap after a `<legend>`).
- Fix: part of ST-08 (legend + help block with spacing before the fields).

### ST-69V · wrong structure · low (outside the design: desktop only)
- Images: `phone-settings-*.png` (390px viewport; captures are 672-801px wide).
- Design: no phone artboard.
- App: the page scrolls horizontally at phone width. The settings nav stays a fixed 192px column beside the card, so the card is squeezed to ~260px and clipped at the right edge; labels wrap to four lines ("Window / up to / (days) / 1") and day inputs truncate ("30,4"). Code: `SettingsPage.tsx:21-22` (`flex gap-8`, `w-48 shrink-0`, no breakpoint). The always-visible shell sidebar adds to it (shell audit).
- Fix: when ST-02's grid lands, stack nav above the card below a breakpoint (owner to confirm, since the design gives no phone layout).

---

## Summary of "needs backend"
- ST-18 (valuation): normalised weight shares for targets and score, or agreement that weights are percentages.
- ST-30 (valuation): reset/defaults endpoint for valuation settings.
- ST-44 (withdrawal): reset/defaults endpoint for scaling multipliers.
- ST-55 (taxation): `DELETE /api/v1/box3/rates/{year}`.
- Partial: ST-35 (withdrawal: list of selectable years), ST-54 (taxation: years lacking rates), ST-41 (withdrawal: enforce underpriced = 0), ST-56 (taxation: optional bulk save).

## Spec conflicts
- None with D02: the D02 Settings lines (24-29, 52-58) agree with the design.
- ST-51: spec 07 (`docs/specs/07-box3-tax-estimate.md:94`) puts fiscal partner and owner's allocation in each year's rates; the design and D02 omit them.
- ST-42: glossary "Withdrawal settings … shown with two decimals" vs design "1,5" / "0".

## Could not verify
- Server-side wording of validation errors (e.g. negative target, threshold rules); compared only local messages.
- Whether the error artboard's missing "Reset scaling to defaults" button, dividends help and scaling help are a deliberate error-state rule or a simplification of the artboard.
- Loading and load-failure states: no design artboard; app shows "Loading…" / "Could not load …" text.
- Account section and Taxation empty state: no artboards.
- Rendered pixel comparison: done afterwards, see "Visual check" (states without an app image remain source-only).
- Which years the Withdrawal "Year" select and the Taxation "No rates set" row should cover (design shows 2026/2027 and 2027 only).
