---
id: "14"
title: Design conformance — every screen built to its design
depends_on: ["05", "13", "D00", "D01", "D02", "D03", "D04", "D05", "D06", "D07", "D08", "D09"]
prd_refs: [F33, F34, F35, A11, A12, W15]
modules: [identity, marketdata, portfolio, taxation, valuation, withdrawal, notifications, platform]
---
# 14 — Design conformance: every screen built to its design

> Grilled on 2026-11-28; see Grill Decisions.

## Problem Statement

The owner approved a design for every screen (D00–D09), and specs 01–12 were meant to build to them. They did not. An audit on 28 November 2026 compared each design with the built screen, first source against source and then rendered image against rendered image, and found about 625 differences, roughly 225 of them visibly wrong or missing.

The cause is the foundation, and every screen inherits it:

- The app uses its own colour palette, not the design system's tokens, and many tokens do not exist, so screens fall back to raw Tailwind colours.
- The design's fonts (IBM Plex Sans and Mono) are not loaded; the app names Inter, never loads it, and renders in the system font.
- Only five shared components exist (badge, button, card, input, skeleton). Tables, selects, alerts, toasts, dialogs, sheets, the stepper, empty states and the rest are hand-rolled per screen, usually as bare markup with no card.
- Charts have no theme and use library defaults.
- The shell has no app icon, no menu icons, no active-item bar, no "Search symbols" entry, and a narrower content column than the design.

On top of that, whole widgets are missing or built differently (the Dashboard grid, the Settings Valuation and Withdrawal sections, the two Symbols boxes, the Import stepper and cards, the Withdrawal plan's month table and "Why" card), raw values leak into the interface ("30,4375" days, "200,000000" shares, "Input should be a valid UUID"), and a handful of behaviour bugs sit in the same code.

The owner cannot use the designs as a guide to the app, and the screens are harder to read than the designs.

## Solution

Bring every screen in line with its design, foundation first.

1. Build the design system in code: the tokens, the fonts, the shared components the designs use, one set of number formats, one chart theme, and the shell.
2. Rebuild each screen on that foundation, finding by finding, including the states the designs draw (empty, loading, error, stale).
3. Add the backend fields the designs need, so the frontend keeps showing only what the backend computed.
4. Fix the behaviour bugs the audit found, each verified first.
5. Commit the design source and rendered design images to the repository, so every implementer and reviewer builds and checks against the same reference.

The design wins wherever it differs from the app, except for the owner's recorded exceptions (see Grill Decisions) and the app name, which stays "Stock Price Projector".

## Inputs

The audit is the work list. It is run state today and is committed by this spec's tasks:

- **Audit reports**, one per screen group, each finding with an ID, the design value, the code location, a one-line fix and a "Visual:" line from the image check. They go into the plan folder at `/plan`.
- **Owner decisions** (25, plus the grill's): recorded below and in ADR 0056.
- **Design source** (the artboard files, tokens and component stylesheet of each design, and the design system's README, tokens and component notes) and **rendered design images** (69 artboards): committed under `docs/designs/` by the first task.
- **Screenshot script**: captures every screen and state of the app from a throwaway stack with fake data; committed as a review aid by the first task.

A finding the owner's decisions drop is marked dropped in the plan, not silently skipped.

## User Stories

Foundation

1. As the owner, I want the app to use the design system's colours, so that it looks like the designs I approved.
2. As the owner, I want the app's text in IBM Plex Sans and its figures in tabular numerals, so that numbers line up and the app reads like the designs.
3. As the owner, I want gains shown in green and losses in red with a sign, so that I never rely on colour alone and never miss the direction.
4. As the owner, I want money written the same way everywhere ("+€ 412,00", "−€ 412,00"), so that I read amounts without re-learning each screen.
5. As the owner, I want share counts shown as whole numbers, with decimals only when a holding is fractional, so that I never see "200,000000".
6. As the owner, I want every chart to use the design's colours, fonts, euro axes and Dutch number formats, so that charts agree with the tables beside them.
7. As the owner, I want tables, forms, alerts, toasts, dialogs and empty states to look and behave the same on every screen, so that I learn each pattern once.
8. As the owner, I want loading states shown as skeletons in the shape of the content, so that the page does not jump when data arrives.
9. As a build agent, I want one shared component per design-system component, so that I do not hand-roll markup per screen.
10. As a build agent, I want the design source and images in the repository, so that I can check my work without access to the design artifacts.

Shell

11. As the owner, I want the app icon in the menu and as the browser favicon, so that I recognise the app's tab.
12. As the owner, I want an icon on every menu entry and a clear bar and fill on the active one, so that I see where I am at a glance.
13. As the owner, I want "Search symbols" at the bottom of the menu, so that I can reach symbol search from any screen.
14. As the owner, I want Log out as a quiet menu row, so that it does not compete with the screen's main action.
15. As the owner, I want the signed-in identifier kept in the menu, so that I see which account is open.
16. As the owner, I want the menu to stay highlighted on the parent screen when I open a sub-screen (Box 3 under Wallet, a Symbol under Search symbols), so that I keep my bearings.
17. As the owner, I want the content column as wide as the design's, so that tables and charts have the room they were designed for.

Dashboard

18. As the owner, I want five tiles in the designed arrangement (Portfolio value, Yearly progress and Unread notifications in one row; This month's plan and Valuation labels below), so that the most important things are where I expect them.
19. As the owner, I want the "Prices as of" badge in the Portfolio value tile's title row with a clock icon, so that I see how fresh the value is before I read it.
20. As the owner, I want unrealized gain in green or red with one-decimal percent, the count of ETFs and a "View wallet" link, so that the tile matches the design.
21. As the owner, I want Yearly progress to show the year, "€X of €Y", a bar with a hatched projected segment, "Withdrawn N%", the projected year-end and the shortfall sentence, so that I see how the year is going.
22. As the owner, I want This month's plan to show the month, the suggested amount, each sale as "Sell N shares of X at limit … · ≈ …", one primary Record sale and outline ones after it, and the advice notice in its box, so that I can act from the Dashboard.
23. As the owner, I want Valuation labels as rows with a filled label badge, its marker and the score, with the "Score −100 to +100" caption and the sell-window footnote, so that I can read each ETF's label quickly.
24. As the owner, I want Valuation labels to keep covering every added symbol, so that I also see ETFs I do not hold yet.
25. As the owner, I want the Unread notifications tile to show a count pill and the latest three with an unread dot, message and relative time, so that I can triage without opening the list.
26. As the owner, I want no "System status" line and no Symbols tile on the Dashboard, so that it holds only what the design shows.
27. As the owner, I want the plan amount marked stale when its prices are stale, so that I do not act on old prices.
28. As the owner, I want the designed first-run and loading Dashboards, so that an empty app tells me what to do next.

Settings

29. As the owner, I want each Settings section in one card with one title and its description, filling the designed width, so that I am not reading two headings for the same thing.
30. As the owner, I want the Valuation target source as two radio cards with descriptions, so that I understand the choice before I make it.
31. As the owner, I want the consensus weights as a table with a colour swatch per model, a percent input, an "In the score" column and a total, so that I see what each weight does.
32. As the owner, I want the Monte Carlo weight to stay editable and to be saved as I entered it, so that saving the form never silently changes my targets.
33. As the owner, I want thresholds labelled "Overpriced above" and "Underpriced below" beside a three-band gauge, so that I see the bands I am setting.
34. As the owner, I want the suggested period as a fixed table of sell-window ranges with one select per row, so that I never see or edit raw day counts.
35. As the owner, I want model parameters in one card per model, with units and help text and the designs' model names, so that I know what each number means.
36. As the owner, I want "Reset to defaults" on Valuation and on the withdrawal scaling, so that I can undo my experiments.
37. As the owner, I want Withdrawal as one form with one save button, a year select, a € prefix on the target, a switch for "dividends count", and a scaling table with the label badge, a "×" input and an effect sentence, so that I see the consequence of each multiplier.
38. As the owner, I want multipliers shown with two decimals, so that they match the glossary.
39. As the owner, I want Taxation with "Add year", units inside the inputs, newest year first, a "No rates set" warning row, a delete per row, one save button and a link to the Box 3 estimate, so that I maintain rates in one place.
40. As the owner, I want fiscal partner and my allocation kept in Taxation and on Box 3, fitted into the designed layout, so that the estimate stays correct for a household.
41. As the owner, I want every section to confirm a save with the designed toast and to show validation errors beside the field, so that I know what happened.
42. As the owner, I want number fields right-aligned and disabled fields on a muted background, so that forms read like the design.

Login and Register

43. As the owner, I want the app icon beside the name on Login and Register, so that the first screen looks like the app.
44. As the owner, I want a wrong password shown as an alert under the heading with a title and a line of help, so that I notice it.
45. As the owner, I want the single-account notice in its panel with a padlock, and the "Single-user app running on this computer." line under the card, so that I understand why there is no sign-up for others.
46. As the owner, I want Register to tell me about a too-short password and a mismatch at once, before anything is sent, so that I fix both in one go.
47. As the owner, I want an empty Register form to show an error on every empty field in the design's wording, so that I am not told about only one of them.
48. As the owner, I want inputs disabled and the button busy while a form is being sent, so that I do not submit twice.

Notifications

49. As the owner, I want the list in one card with divided rows (unread dot, kind tile, text, then time with "Mark as read" under it), so that I can scan it.
50. As the owner, I want each kind's icon and tone as designed, with errors never swapped and good news never painted as an error, so that colour tells me the truth.
51. As the owner, I want each row's link to say where it goes ("Open withdrawal plan", "Open symbol", "Open market data settings"), so that I know before I click.
52. As the owner, I want the provider and price-failure warnings to link to the market data settings, so that I can act on them.
53. As the owner, I want a reference shown in mono with a "Copy reference" button, so that I can quote an error without retyping it.
54. As the owner, I want the filter as a segmented control and the header line to show the unread count, so that the state of the list is obvious.
55. As the owner, I want "You're all caught up" with a "Show all notifications" button when the Unread filter is empty, so that an empty list does not look like a failure.

Symbols and Symbol

56. As the owner, I want a "Find a listing to add" card with a search icon, help text and a results table, so that searching looks like searching.
57. As the owner, I want an "Added symbols" card with Symbol (ISIN under the name), Exchange, Ticker, Last price and "As of", sorted by name, so that I find a fund quickly.
58. As the owner, I want the exchange shown by name and code, and the ticker, so that I recognise the venue without decoding it.
59. As the owner, I want to keep the Remove action on an added symbol, styled like the rest, so that I can stop tracking one.
60. As the owner, I want the designed empty-search block, no-results block with "Clear search", and "Symbol added" toast, so that each search state is clear.
61. As the owner, I want the Symbol header as one row of name, ISIN, exchange, ticker and currency, so that I know exactly which listing I am looking at.
62. As the owner, I want the stale warning as a title and a body line, so that I see both that data is old and from when.
63. As the owner, I want a backfilling Symbol to show the designed loading card and keep the valuation area visible, so that the page does not look broken while history loads.

Symbol valuation

64. As the owner, I want one "Price and targets" chart instead of two charts, so that price and projection are read together.
65. As the owner, I want the valuation area as cards: controls, then "Valuation score" beside "Suggested limit sell price", then "Price and targets", then "Model comparison", so that the page has the designed order.
66. As the owner, I want label badges filled, with their marker, and Underpriced in the design's blue, everywhere a label appears, so that labels mean the same on every screen.
67. As the owner, I want each model in the design's colour on the chart and in the table, a legend of toggle buttons including Price and the target-source chip, so that I can tell the models apart.
68. As the owner, I want the projection to have room on the right for its end labels, so that I can read the targets.
69. As the owner, I want too-few-data and fallback shown as the designed alerts with their actions ("Use 1Y", "Valuation settings"), so that I know what to do.
70. As the owner, I want a model with no targets to show "—" in its price cells with the reason under its name, so that the columns stay aligned and I still see why.
71. As the owner, I want each model's own label badge and score in the comparison table, so that I see how the models disagree.
72. As the owner, I want "not enough history" to say how many samples there are and how many are needed, so that I know how far off it is.
73. As the owner, I want the limit-price sentence to say how far the target is above the last close, so that I can judge the limit.

Wallet, Performance and Box 3

74. As the owner, I want Holdings and Transactions each in a card with a title bar, a muted header row, compact rows and a highlighted totals row, so that the Wallet reads as two clear tables.
75. As the owner, I want an "Import CSV" action in the Wallet header and no "Manage symbols" link, so that the header matches the design.
76. As the owner, I want filters labelled "All symbols / All types / All sources" with one date-range control, so that the filter row is compact.
77. As the owner, I want type and source as the designed badges and row actions as pen and bin icon buttons, so that rows are easy to scan.
78. As the owner, I want the add and edit sheet as designed: a type toggle, a two-by-two grid, € prefixes, help lines, a read-only Amount, a subtitle, a close button and a footer, with "Add transaction" on the button, so that recording a trade is quick.
79. As the owner, I want "You hold N shares." under Symbol and an oversell refused under Quantity before I save, in the design's words, so that I cannot record a sale I cannot make.
80. As the owner, I want form errors in plain words beside each field, so that I never read a technical validation message.
81. As the owner, I want the delete dialog to name the transaction and use a red "Delete transaction" button, so that a destructive action looks like one.
82. As the owner, I want one empty Wallet card with "No transactions yet" and Import and Add actions, so that a new Wallet tells me how to start.
83. As the owner, I want Performance in a card with Portfolio value, Net invested and Difference tiles, period buttons, a stepped net-invested line and a green or red fill between the lines, so that I see gain at a glance.
84. As the owner, I want the Performance table to mark carried-forward values, so that I know which days had no fresh price.
85. As the owner, I want Box 3 with a "Wallet / Box 3 estimate" trail, an Estimate badge beside the title, the "This is an estimate" notice, a holdings table with ISIN, a "Rates for {year}" card and a numbered calculation ending in "Estimated tax {year}", so that I can follow the sum.
86. As the owner, I want the Box 3 year picker to include next year and to say "No value for 1 jan {year} yet" when that date has not come, so that I can prepare rates early.
87. As the owner, I want missing rates shown as a warning with an "Add rates" action while the page keeps its layout, so that I know what is missing and where to add it.
88. As the owner, I want Box 3 rates shown with two decimals and the price column to keep its label "Last close on or before 1 Jan", so that the figures are exact and correctly named.

Import

89. As the owner, I want a stepper card with numbered steps, connectors and done, current and blocked states with a count, so that I see where I am and what blocks me.
90. As the owner, I want "Import transactions" with "Step N of 5 · file · format" under it and "Cancel import" in the header, so that each step is framed the same way.
91. As the owner, I want Back on the left and "Continue to {next step}" on the right inside each step's card, with the reason beside a disabled Continue, so that I know why I cannot go on.
92. As the owner, I want the upload step to show the detected file, its size, a "Detected" badge and "Choose another file", so that I can confirm I picked the right file.
93. As the owner, I want the upload copy to list every format the app accepts, so that it does not tell me a supported file is unsupported.
94. As the owner, I want an unrecognised file to name the columns it could not find, so that I can tell which export I need.
95. As the owner, I want the preview table with a toolbar and an All / New / Duplicate filter, ISIN under the product name, and unreadable rows shown as found in the file, so that I can check what will be imported.
96. As the owner, I want each product on the Match step as a two-column row with radio cards showing currency and venue, its transaction count, and each blocking reason shown once, so that matching is clear.
97. As the owner, I want to keep ignored rows, the suggestion buttons and the single-listing-on-another-exchange choice, styled like the rest, so that I lose no function.
98. As the owner, I want duplicates to say when they were imported before, so that I trust the skip.
99. As the owner, I want Confirm to summarise new and skipped rows per product with the chosen listing, so that I know what I am about to add.
100. As the owner, I want an import with nothing new to stop with "Nothing new to import" instead of letting me confirm an empty import, so that the flow does not pretend to do something.
101. As the owner, I want the designed "Import complete" and "Import session expired" states, so that the end of the flow is clear.

Withdrawal plan

102. As the owner, I want "Plan history" and "Withdrawal settings" in the page header and a "Prices as of" chip, so that the plan's context is one click away.
103. As the owner, I want the page on the designed grid with cards side by side, so that I see progress and the reason for this month's amount together.
104. As the owner, I want the progress card with a navy bar, a hatched still-planned segment, dividends included and the projected share of the target, so that I see the year in one bar.
105. As the owner, I want a "Why {month}'s amount" card showing what is left to withdraw, the months left, the base amount, the label's multiplier and anything carried in, so that I can check the suggestion.
106. As the owner, I want "Month by month" as a card with Sale, Shares, Limit price, ≈ Value, Status and Action columns, one row per sale, recorded sales shown, past months collapsed, per-ETF label badges and Planned or Recorded badges, so that I can follow the whole year.
107. As the owner, I want each month to show its own label and multiplier, so that past months are not relabelled with today's label.
108. As the owner, I want eligible ETFs that were not needed and amounts not covered by whole shares shown, so that I understand why a month's sales stop where they do.
109. As the owner, I want plan history entries to say what changed (the sale, the old and new target or multiplier, the limit prices), with "View snapshot", so that I can trace how the plan moved.
110. As the owner, I want a "Plan outcomes" heading over the baseline and longevity cards, so that outcomes are separated from the plan.
111. As the owner, I want the baseline as one difference bar per year with the current year hatched, with the per-ETF blocks kept, so that I see whether my timing helped.
112. As the owner, I want a year with sales but no comparison shown as such, not as "€ 0,00", so that the table does not misstate my proceeds.
113. As the owner, I want longevity as a fan chart of portfolio value over time with the assumptions line and "until about {year}", so that I see the range of outcomes, not one number.
114. As the owner, I want the what-if target formatted as money with the line "Doesn't change your plan or settings.", so that I can try a target safely.
115. As the owner, I want a "Record sale" sheet with its own title, help line, suggestion box, field help and two-column layout, prefilled with a clean share count, so that recording the suggested sale takes one click.
116. As the owner, I want an oversell in that sheet refused under the Shares field in the design's words, so that both sheets behave alike.
117. As the owner, I want "Sale recorded" as a toast, and a changed share count marked "was N", so that I see what the sale did to the plan.
118. As the owner, I want the designed no-plan, nothing-to-sell and no-sales-yet states, so that an empty plan explains itself.

Cross-cutting

119. As the owner, I want the "estimates, not investment advice" notice in its designed box, on the plan and on the plan tile, so that it is present where advice could be read into the numbers.
120. As the owner, I want states the designs do not draw (errors, edit forms, the Account section, table views, the unpublished artboards) built from the design system's patterns, so that no screen falls back to bare markup.
121. As the owner, I want each milestone report to show the design and the app side by side, so that I can judge the result without running anything.
122. As a reviewer, I want screenshots of every screen and state from fake data, so that I can compare a task's screens with the design images.
123. As the owner, I want the older specs corrected where my decisions changed them, so that the documents stop contradicting the app.
124. As the owner, I want the manual's screenshots and wording updated, so that the manual describes the app I see.

## Implementation Decisions

### Rule and reference

- **The design wins**, except the exceptions in Grill Decisions and the app name. ADR 0056 records the rule and the exceptions.
- **Reference files.** The first task commits, under `docs/designs/`, each design's source (artboard files, tokens, component stylesheet; the design system's README, tokens and component notes) and the rendered image of every artboard. The canvas runtime is not committed; the images are the rendered form. Later design changes update these files in the same change that updates the screen.
- **Audit reports** are committed into the plan folder by `/plan`. Each ticket lists the finding IDs it closes and the ones the owner's decisions dropped.
- **States with no design** are built from design-system patterns in the style of the nearest drawn state, and each is listed in the plan's decision log (W15). This covers the four unpublished artboards (Login session expired, Notifications empty and loading, Symbol stale) and undrawn states (most errors, edit transaction, the Fee form, the Account section, table views, the Longevity table).

### Foundation (frontend)

- **Tokens.** The theme takes the design system's tokens as its only colour, type, spacing, radius and shadow source, including the sidebar, unread, skeleton, status (subtle, text, border), valuation, gain and loss, model and chart tokens. No raw palette classes remain in feature code; a lint rule or test keeps it so.
- **Fonts.** IBM Plex Sans and IBM Plex Mono are self-hosted through the two approved `@fontsource` packages. Base size 14px. Tabular numerals in every table and figure.
- **Shared components.** One component per design-system component, built on shadcn/Radix where one exists: Button (primary, outline, ghost, destructive, link; default, sm, icon), Badge (neutral, info, success, warning, error), Card, Input with prefix and suffix, Select, Switch, RadioGroup and radio cards, SegmentedControl, Table (title bar, header row, rows, totals row), Alert, Toast (sonner), Dialog, Sheet, Tooltip, Progress with a projected segment, Stepper, EmptyState, Skeleton, KpiTile, AdviceNotice, DataAgeBadge, ValuationLabelBadge (filled, with marker and score slot), the three-zone gauge, PageHeader (title, meta line, breadcrumb, actions), Pager-less "Load more". Feature code uses these and no hand-rolled equivalents.
- **Formats.** One formatting module is the only place numbers become text: signed money "+€ 412,00" and "−€ 412,00"; prices up to 4 decimals (ADR 0004); share quantities with no trailing zeros, so whole when whole; percentages with the decimals each design shows; multipliers with two decimals; Box 3 rates with two decimals; non-euro amounts with the currency code; dates and relative times as the designs write them.
- **Charts.** One ECharts theme from the chart tokens: fonts, muted axis text, euro axes with Dutch grouping, model colours, band fills, the SVG renderer. Every chart uses it; each keeps its table alternative.
- **Icons.** `lucide-react`, already a dependency; the designs' icons are lucide icons.
- **Shell.** 240px sidebar on the sidebar token; app icon and name; menu entries with icons, the active bar, fill and weight; the unread badge on the unread token; a footer group with "Search symbols", the signed-in identifier and Log out as a row. The active entry matches by route prefix (Box 3 under Wallet, a Symbol under Search symbols). Content column fluid to 1440px with the designed padding. Favicon from the app icon.
- **Layout at narrow widths** follows whatever the shared components give; no narrow or phone work is done (out of scope).

### Screens (frontend)

Each screen is rebuilt on the foundation against its audit report. The user stories above name the designed structure; the reports hold the exact values. The frontend adds no business logic: any derived value it shows comes from the API (A11).

### Backend changes

All are additive to the existing published interfaces and HTTP API, go into `openapi.json` and the generated client, and require a session.

- **identity:** none. The 12-character minimum is published in the registration response or schema so the Register form can check it without hard-coding (story 46).
- **notifications:** a reference field on a notification; a link target for the market data settings, used by the provider-unavailable and price-update-failed kinds; the provider-unavailable title becomes "Provider limit reached". "Price update failed, using stored data" keeps its D03 wording.
- **marketdata:** the venue name beside the exchange code on listings and symbols; the symbols list sorted by name; `first_trading_date` (or an equivalent hint) available while a backfill runs.
- **portfolio:** a carried-forward flag on performance points; on imports: the missing columns of an unrecognised file, the raw line of an unreadable row, per-product transaction counts and new and skipped counts with the chosen listing, the currency and venue of listing choices, and the earlier import date of a duplicate; the recorded sales of a month through the published interface for the withdrawal plan.
- **taxation:** ISIN on Box 3 estimate lines; the deemed-return amount; a state for "1 January not reached yet"; deleting a year's rates; the year range extended to next year; the years without rates for the "No rates set" row.
- **valuation:** each model's share of the score for the weights table; the defaults and a reset; a per-model label; the ratio of the high target to the last close; an explanation of the target source; the required sample count for "not enough history". The Monte Carlo weight is stored as entered; the form no longer overwrites it.
- **withdrawal:** on the plan: prices-as-of and a stale flag; still-planned and projected shares of the target; dividends in the withdrawn figure. On a month: its own label, multiplier and base amount; the amount left at the start, months left and carried-in amount; past withdrawals split into sales and dividends; recorded sales; the amount not covered by whole shares; eligible ETFs not needed. On a suggested or skipped sale: the valuation label and score from the plan snapshot, and the previous share count. Plan history: an event detail per entry and one snapshot by id. Longevity: percentile value series over time, the assumptions (holdings value, monthly withdrawal, seeded, inflation) and the end year. Scaling defaults and a reset. The underpriced multiplier stays editable in the API; the form shows it fixed as designed only if the stored value is 0.
- **Not built:** list totals and backward cursors. Lists keep cursor pagination and "Load more" as today (owner decision), so counts such as "63 transactions" and pagers such as "1–10 of 63" are not shown.
- **No destructive migration is expected.** New columns are nullable or defaulted. If a task finds it needs a destructive migration, that is a hard stop.

### Behaviour fixes

Each is reproduced with a failing test first, then fixed in the task for its screen:

- Saving Valuation settings sends the Monte Carlo weight as 0 regardless of the stored value.
- An import with nothing new lets the owner continue and confirm an empty import.
- Blocking reasons on the Import Match step are shown twice.
- An empty or invalid transaction form shows raw validation messages and leaves Save enabled; the Symbol select shows no error state.
- An oversell is refused only after saving, at the top of the form, although the preview endpoint already reports it.
- Register validates only the password match on the client; an empty form reports one field.
- "Mark all as read" is enabled while the unread count is loading.
- The baseline year table shows "€ 0,00" for a year that has sales but no comparison.
- "Consensus of N models" keeps counting every model the backend reports (owner decision); no change.

### Tasks

Seven tasks, each one worktree, run one after another (one UI task in flight). Each carries its backend changes, frontend, tests, manual and `openapi.json`:

1. Foundation: tokens, fonts, shared components, formats, chart theme, shell, the design reference files and the screenshot script.
2. Dashboard and Settings.
3. Login and Notifications.
4. Symbols and Symbol valuation.
5. Wallet, Performance and Box 3.
6. Import.
7. Withdrawal plan.

Task 1 leaves every screen working on the new foundation (old markup, new tokens and shell); tasks 2–7 each finish their screens. `/plan` may split a task only if it cannot fit one implementer's context, and records why.

### Documents

- ADR 0056: designs are the source of truth for the UI, with the recorded exceptions.
- Amended in this spec's docs task: 00a (shell readiness line), 07 (year picker), 10 (advice notice placement), D00 (signed money, share counts), D04 ("As of" column, stale warning), D06 (ISIN placement, supported formats), D08 ("no value" rows).
- The manual and its code-area map are updated by each task for its screens.

## Testing Decisions

A good test here asserts what the owner sees or what the API returns: structure, copy, states, formats and values. It does not assert class names, pixel positions or internal component structure.

Seams, all existing; none added:

- **HTTP API** with the existing test client, for every backend change (new fields, sort order, reset and delete endpoints, the session requirement). The N+1 detector stays on.
- **Page-level component tests** (Vitest and Testing Library against a mocked generated client), for each shared component and each page: the designed structure and copy, each state (filled, empty, loading, error, stale), and formats. Prior art: the existing page tests per feature.
- **Formatting module** unit tests for every format rule above.
- **End-to-end journeys** (Playwright), updated to the new labels and roles; no new journey.
- **Architecture tests** stay as they are; the new token rule (no raw palette classes in feature code) joins the frontend lint.

Review aid, not a test:

- The **screenshot script** captures every screen and state from a throwaway stack with fake data. The reviewer compares its images with the design images for the task's screens, finding by finding. Each milestone report shows design and app side by side. No pixel diff and no stored baselines.

## Out of Scope

- Pagers, list totals and backward navigation (lists keep "Load more").
- Narrow windows and phone layouts (F34: desktop only).
- A dark theme (the designs are light only).
- New designs or design changes. A state with no design is built from patterns, not designed.
- Automated visual regression (pixel diff or baselines).
- Findings the owner's decisions drop: a held-only labels filter, removing Remove on Symbols, 2-decimal prices, removing fiscal partner, the Box 3 "Price used" label, shortening the price-failed title, year-level baseline average prices, removing the Import extras, changing how consensus models are counted.
- New features beyond what a design shows.

## Further Notes

- Specs 05 and 13 touch the same screens and are in flight; this spec builds after both are done, and its audit line numbers predate four commits that landed during the audit. Each task re-reads the code before applying a finding.
- The audit could not compare a few states because fake data cannot produce them (stale prices, a backfilling symbol, nothing to sell, upload error, expired import session, login submitting). Their findings rest on source only; the implementer checks them against the design source.
- The notifications screen was checked with rows inserted directly into a throwaway database, so the wording of server-generated titles was not checked visually.
- The design artifacts carry the name "ETF Sell Planner"; the committed design files keep it. The app keeps "Stock Price Projector".

## Grill Decisions

Owner decisions of 2026-11-28. "Design" means the design wins and the audit finding stands; "app" or "spec" means the finding is dropped.

| # | Topic | Decision |
| --- | --- | --- |
| — | Dependencies | Approved: the two IBM Plex `@fontsource` packages, the Radix packages behind the missing components, `sonner`. |
| — | Backend gaps | Build what the designs need. |
| 1 | Signed-in identifier in the menu | App: keep it, styled to the design's footer. |
| 2 | "System status" line on the Dashboard | Design: remove it. |
| 3 | "Coming soon" menu item | App: keep the current treatment. |
| 4 | Advice notice on the Dashboard | Design: only on the plan tile. |
| 5 | Dashboard valuation labels | Spec 08: every added symbol. |
| 6 | Remove on Symbols | Spec 03: keep it. |
| 7 | Symbols "As of" column | Design (chosen by the agent at the owner's request). |
| 8 | Stale-prices warning | Design: title and body. |
| 9 | Price decimals | App: up to 4 (ADR 0004). |
| 10 | Share quantities | Design: whole numbers; decimals only for fractional holdings, no trailing zeros. |
| 11 | Multipliers | Two decimals (glossary). |
| 12 | Fiscal partner | Spec 07: keep it, fitted into the design. |
| 13 | Box 3 year picker | Design: includes next year. |
| 14 | Box 3 price column label | Spec 07: "Last close on or before 1 Jan". |
| 15 | "Price update failed" title | D03: "Price update failed, using stored data". |
| 16 | Import ISIN | Design: under the product name. |
| 17 | Import formats | Backend: keep all supported formats; the copy lists them. |
| 18 | Import extras (ignored rows, suggestion buttons) | App: keep them. |
| 19 | Model comparison "no value" | Design (chosen by the agent at the owner's request). |
| 20 | Monte Carlo name | "Monte Carlo (GBM)" (no change). |
| 21 | Baseline comparison | Spec 11: per-ETF figures stay, no year-level average price. |
| 22 | Sign position on money | Design: "+€ 412,00". |
| 23 | "Consensus of N models" | App: N counts every model reported. |
| 24 | Import, single listing on another exchange | Keep as is. |
| 25 | Exchange display | Show both name and code. |
| G1 | Scope | All findings: high, medium and low. |
| G2 | Design reference | Commit design source and rendered images. |
| G3 | Verification | Screenshots plus review; component tests; no pixel diff. |
| G4 | Behaviour bugs | Fixed in this spec, each verified first. |
| G5 | States with no design | Design-system patterns, listed in the decision log. |
| G6 | Older specs | Amended where the decisions contradict them; one ADR. |
| G7 | Narrow windows | Out of scope. |
| G8 | Pagers and totals | Not built; "Load more" stays. |
| G9 | Test seams | HTTP API, page-level component tests, e2e journeys; the screenshot script is a review aid. |
| G10 | Review | Unattended; milestone reports carry side-by-side images. |
| G11 | Task grouping | Seven tasks by screen group, to keep rebases and gates few. |

Assumed by the agent and confirmed by the owner: derived values come from the backend, not the frontend; the spec builds after 05 and 13; it is numbered 14 in the app backlog.
