# 07 Import (D06): design-conformance audit

## Visual check

Pairs compared (design image in `designshots/`, app image in `shots/`, both 1440px wide):

| Design state | App image |
| --- | --- |
| `import--Main.png` | `desktop-import.png`, `empty-import.png`, `state-import-first-1-upload.png` (upload idle; first-1 actually shows the detected state) |
| `import--Upload-detected.png` | `state-import-1-after-file.png`, `state-import-first-1-upload.png`, `state-import-second-1-upload.png` |
| `import--Preview-ready.png` | `state-import-first-2-after-continue.png`, `state-import-second-2-after-continue.png` |
| `import--Preview-blocked.png` | `state-import-2-after-continue.png` (only for the table and the USD row: the app file has no unreadable rows) |
| `import--Match-blocked.png` | `state-import-3-after-continue.png` (ambiguous, missing, non-EUR), `state-import-first-3-after-continue.png` (ambiguous only) |
| `import--Match-resolved.png` | `state-import-first-3b-match-resolved.png`, `state-import-second-3-after-continue.png` |
| `import--Duplicates.png` | `state-import-first-4-after-continue.png` (0 duplicates, no design artboard), `state-import-second-4-after-continue.png` |
| `import--Duplicates-all.png` | `state-import-second-4-after-continue.png` |
| `import--Confirm.png` | `state-import-first-5-after-continue.png`, `state-import-second-5-after-continue.png` |
| `import--Complete.png` | `state-import-first-6-after-confirm-import.png`, `state-import-second-6-after-finish.png` |

`phone-import.png` was viewed but not compared: the design is desktop only.

Results for the 67 existing findings: **53 confirmed, 11 not visible, 3 corrected, 0 removed**. **4 new findings** (IM-68V to IM-71V).

- Corrected: IM-37 (Amount is not "correct": it shows "US$", see IM-69V), IM-47 (the app shows an exchange code such as "XETR"; the ticker was added in 2f23396), IM-55 (since 2f23396 a matched product with more than one candidate keeps its radios, so the "cannot be changed" bug is fixed in code; the badges are still missing).
- Not visible: IM-04, IM-21, IM-24, IM-25, IM-26, IM-27, IM-28, IM-40, IM-41, IM-42, IM-67.
- Design states with no app image (source-only): Upload-error (IM-24 to IM-27), Expired (IM-67, the expiry half of IM-10), Preview-loading (IM-28), Preview-blocked with unreadable rows (IM-40 to IM-42), drag-over (IM-21), Duplicates with some new rows (IM-56 is judged only from the all-duplicates run), and the "Add all" / suggestion parts of IM-49.
- IM-60 (Continue with nothing new): confirmed by the "second" run. `state-import-second-4` shows Continue enabled with 0 new rows; `second-5` shows the Confirm step with "0 new transactions will be added. 4 duplicates will be skipped." and a primary **Finish** button; `second-6` shows h2 "Nothing new to import", "Import complete.", "0 transactions added, 4 skipped." and "Go to Wallet". The design disables Continue on Duplicates instead ("Confirm is disabled: there is nothing new to add.").
- Build note: the app screenshots predate commit 2f23396 ("focus each step, ticker, change choice, expired suggestions"). They show "Matched: XETR" without a ticker and no "Upload" h2 in the detected state, both of which the code at HEAD has. The report's line numbers were also taken before that commit; IM-22, IM-47 and IM-55 now cite current lines, and in `ImportPage.tsx` the other cited lines are about 13 lower than at HEAD (for example the title is now at `:137`, the Stepper call at `:140`, the nav row at `:142-158`).

Design: https://claude.ai/artifact/8fdpoWJNT3f4N8Ye8UyaQy (13 artboards in `project/canvas.json`: Main, Upload-detected, Upload-error, Expired, Preview-blocked, Preview-ready, Preview-loading, Match-blocked, Match-resolved, Duplicates, Duplicates-all, Confirm, Complete), classes from `project/ds/etfplanner/components/bundle.css`, tokens from `project/tokens.css`.
Code: `frontend/src/features/import/*`, `frontend/src/features/shell/PageHeader.tsx`, `frontend/src/components/ui/*`, `frontend/src/index.css`, `frontend/src/lib/format.ts`. API: `openapi.json` (import endpoints are owned by the backend module `portfolio`, `backend/src/app/portfolio/adapters/inbound/imports_http.py`).

Short version: the app renders every step as bare headings, paragraphs and `<ul>` lists with no cards, no styled stepper, no step footer, no alerts, no badges, no table toolbar, filter or pager. The flow logic is close to the design. The layout and visual layer mostly does not exist.

Severity counts: high 41, medium 23, low 7 (71 findings: IM-01 to IM-67, plus IM-68V to IM-71V from the visual check).

---

## A. Every step (page frame)

### A.1 Page header

**IM-01** · wrong copy · high
- Design: all artboards, `<h1 class="ep-h1">Import transactions</h1>`.
- App: `ImportPage.tsx:124` `title="Import"`.
- Fix: set the title to "Import transactions".
- Visual: confirmed (design Main vs desktop-import: "Import transactions" vs "Import").

**IM-02** · wrong structure · high
- Design: all artboards, a `.meta` line under the h1, built from `<span>` parts with `·` separators. Main: "Step 1 of 5 · Nothing is saved until you confirm in step 5". Preview/Match/Duplicates/Confirm: "Step N of 5 · degiro-transactions-2026.csv · DEGIRO Transactions". Preview-loading: "Step 2 of 5 · <filename>". Complete: "Finished · <filename>". Expired: "Session ended". Style: `.ep-pagehead .meta` 13px, muted, gap 8px, margin-top 4px.
- App: `ImportPage.tsx:125` shows one static description, "Bring in a broker CSV export. Nothing is saved until you confirm.", on every step.
- Fix: replace it with the step-aware meta line (step counter, filename, detected format label). Keep the filename in state from the upload, because `ImportPreviewResponse` has no `filename` field.
- Visual: confirmed (every pair: the app keeps the static description on every step, including Complete).

**IM-03** · wrong structure · high
- Design: Upload-detected and every later artboard up to Confirm, header actions `<button class="ep-btn ep-btn-ghost">Cancel import</button>` on the right of `.ep-pagehead` (flex, `align-items:flex-end`, min-height 64px). Main, Upload-error, Complete and Expired have no Cancel button.
- App: `ImportPage.tsx:131-133` puts "Cancel import" as an `outline` button in the nav row below the body. `button.tsx:10-14` has no `ghost` variant.
- Fix: pass Cancel import as `PageHeader actions` with a ghost button (add a `ghost` variant to `button.tsx`).
- Visual: confirmed (Upload-detected vs state-import-1-after-file: design ghost "Cancel import" top right of the header; app outline button left of Continue below the body).

**IM-04** · wrong style/token · medium
- Design: `.ep-pagehead` uses `align-items:flex-end; min-height:var(--header-height)` (64px). `.ep-h1` is 24px/32px, weight 600, `letter-spacing:-.01em`.
- App: `PageHeader.tsx:14` uses `items-start ... pb-6` with no min-height. The h1 is `text-2xl font-semibold tracking-tight` (tracking -0.025em).
- Fix: align the header to the end, set min-height 64px and letter-spacing -0.01em. This is a shared component, so check other slices too.
- Visual: not visible (no Cancel button in the app header to show the end alignment; letter-spacing difference too small to judge at this scale).

### A.2 Stepper

**IM-05** · wrong structure · high
- Design: all artboards, the stepper sits in its own card: `<section class="ep-card" aria-label="Import progress"><div class="ep-card-body" style="padding-top:16px;padding-bottom:16px"><ol class="ep-steps">`.
- App: `ImportPage.tsx:18-31`: a bare `<ol className="mb-6 flex gap-4 text-sm">` with no card.
- Fix: wrap the stepper in a card with 16px vertical padding.
- Visual: confirmed (every pair: design stepper is a bordered card; app is a bare text row).

**IM-06** · wrong style/token · high
- Design: `.ep-steps li` is flex:1, 13px, weight 500, muted. Each step has a numbered circle `.n` (24px, round, 1px `--input` border, card background, 12px tabular). Steps are joined by a 1px `--border` connector line (`li:not(:last-child)::after`, flex:1, margin 0 12px). Labels are the bare names: "Upload", "Preview", "Match", "Duplicates", "Confirm".
- App: `ImportPage.tsx:27` renders text only, `"1. Upload"` (number and period in the label), with no circle and no connector.
- Fix: render a circle with the number and the label beside it, plus the connector line, following the `.ep-steps` CSS.
- Visual: confirmed ("1. Upload  2. Preview ..." text only, 14px, no circles or connectors).

**IM-07** · missing state · high
- Design: a done step is `li[data-state="done"]`: foreground text, the circle filled `--primary` with a white check SVG (14px) instead of the number, and a primary connector after it (Preview-* onwards; every step in Complete).
- App: `ImportPage.tsx:25` shows every non-current step as `text-muted-foreground`, past or future alike.
- Fix: add a done state with the check icon and primary fill.
- Visual: confirmed (Preview-ready vs state-import-first-2: design shows check-filled Upload; app shows "1. Upload" in muted text, same as future steps).

**IM-08** · wrong style/token · medium
- Design: the current step is `li[data-state="current"]`: weight 600, foreground, circle border `2px solid var(--primary)`, number in primary colour.
- App: `ImportPage.tsx:25` uses only `font-semibold`.
- Fix: style the current circle with a 2px primary border and primary text.
- Visual: confirmed (app current step is only bold).

**IM-09** · missing state · high
- Design: a blocked step is `li[data-state="blocked"]`: the circle shows an X icon with `--status-error` border, `--status-error-subtle` background and `--status-error-text`, and the label is followed by `<span class="ep-badge ep-badge-error">`. Badge text per artboard: "Not recognised" (Upload-error, step 1), "2 unreadable" (Preview-blocked, step 2), "3 to resolve" (Match-blocked, step 3), "Session expired" (Expired, on the step that was current).
- App: no blocked state exists.
- Fix: add a blocked state, driven by an upload 422, `counts.errors > 0`, products not matched, or gone.
- Visual: confirmed (Match-blocked vs state-import-3-after-continue: the app stepper shows "3. Match" as plain current while Match is blocked; no X circle, no "3 to resolve" badge). Upload-error and Expired blocked variants not visible.

**IM-10** · missing element · high
- Design: Complete.dc.html shows the stepper with all 5 steps done. Expired.dc.html shows the stepper with the current step blocked ("Session expired").
- App: `ImportPage.tsx:127` `{!done && <Stepper .../>}` hides the stepper after confirm. On expiry the stepper stays, but in its plain current state.
- Fix: keep the stepper on success (all done) and on expiry (blocked current step).
- Visual: confirmed for Complete (Complete vs state-import-first-6 and second-6: the app drops the stepper). Expiry part not visible (no app image).

### A.3 Step footer and navigation

**IM-11** · wrong structure · high
- Design: every step card ends in `.stepfoot`: flex, `justify-content:space-between`, padding 16px 20px, `border-top:1px solid var(--border)`, inside the card. "Back" (`ep-btn-outline`) is on the left. On the right is the primary "Continue …" button, with an optional `.why` reason text before it (13px, muted, with an info icon). Steps 2 to 4 have Back; step 1 has none.
- App: `ImportPage.tsx:129-145` renders one row below the body (`mt-6 flex gap-2`), left-aligned, holding [Cancel import][Back][Continue], outside any card.
- Fix: move Back and Continue into a footer inside each step card (Back left; reason and Continue right) and move Cancel to the header (IM-03).
- Visual: confirmed (every step: one left-aligned row [Cancel import][Back][Continue] under the body, no card, no top border).

**IM-12** · wrong copy · high
- Design: the Continue label names the next step: Upload-detected "Continue to preview", Preview "Continue to match", Match "Continue to duplicates", Duplicates "Continue to confirm", Confirm "Confirm import". In Main and Upload-error it is just "Continue" (disabled).
- App: `ImportPage.tsx:141` always says "Continue".
- Fix: use "Continue to <next step name>".
- Visual: confirmed (app always "Continue"; Confirm step shows "Confirm import"/"Finish" in the body).

**IM-13** · missing element · high
- Design: a `.why` reason text sits next to Continue. Main: "Choose a file to continue." (info icon, disabled Continue). Upload-detected: "Next, every row is read and shown to you. Nothing is saved yet." Upload-error: "Upload a supported file to continue." Preview-loading: "Reading your file. Continue is available when every row has been checked." Preview-blocked: "Continue is disabled: 2 rows are unreadable." (error colour `.why{color:var(--status-error-text)}` with an alert icon). Match-blocked: "Continue is disabled: choose a listing for 1 product, add a symbol for 1, and remove 1 non-EUR product." (error colour, max-width 640px). Duplicates-all: "Confirm is disabled: there is nothing new to add."
- App: no reason text next to the disabled Continue (`ImportPage.tsx:140`). Match shows `preview.reasons` paragraphs mid-body (`MatchStep.tsx:199-204`).
- Fix: render the reason beside the disabled Continue, in error colour for blocking reasons. The counts for the Match reason can come from the product states.
- Visual: confirmed (Match-blocked vs state-import-3: disabled Continue with no reason; app reasons appear as plain paragraphs above "Check again"). See also IM-68V.

**IM-14** · missing state · high
- Design: Main.dc.html (step 1, idle, no file yet) shows the footer with a disabled "Continue" and "Choose a file to continue.".
- App: `ImportPage.tsx:120` shows no nav at all before a file is uploaded (`showNav` requires `preview`).
- Fix: show the footer with the disabled Continue on the idle upload step.
- Visual: confirmed (Main vs desktop-import/empty-import: no footer and no disabled Continue before a file is chosen).

### A.4 Global tokens and type

**IM-15** · wrong style/token · high
- Design: `tokens.css` uses hex D00 tokens, for example `--background:#f6f7f9`, `--primary:#1f3d63`, `--input:#8b96a3`, `--border:#dde2e8`, `--muted-foreground:#57636f`, plus the full `--status-{info,warning,error,success}-{subtle,text,border}` set, `--skeleton:#e6eaef` and `--target-source-subtle:#e9eef5`. Font `--font-sans:"IBM Plex Sans"`, `--font-mono:"IBM Plex Mono"`.
- App: `index.css:15-51` has different oklch values (for example `--input: oklch(0.87 0.008 250)`, much lighter than #8b96a3, which visibly weakens outline buttons and the drop-zone dashes), no `--status-*-subtle/-text/-border`, no `--skeleton`, no `--target-source-subtle`, and `--font-ui: "Inter"` (`index.css:54-56`). No mono font is defined.
- Fix: transcribe `tokens.css` into `index.css` and expose the status and mono tokens to Tailwind. This affects every slice; it is listed here because every import alert, chip and badge depends on it.
- Visual: confirmed and visible everywhere: the app renders in Inter (design IBM Plex Sans; ISINs and column lists in Plex Mono are absent), the primary is a lighter blue-teal (`index.css:26` `oklch(0.42 0.09 240)`) instead of the design's navy #1f3d63 on every primary button, and the drop-zone dashes and outline-button borders are much paler than the design's #8b96a3.

**IM-16** · wrong style/token · medium
- Design: badges per `.ep-badge-*`: 22px high, radius 4px, 12px/16px, weight 500, with variants `outline`, `secondary`, `info`, `warning`, `error`, `success` built on the status tokens.
- App: `components/ui/badge.tsx:9-16` has only `default|secondary|destructive|outline`, no info, warning or success variants, and `destructive` is solid red with white text instead of the subtle error style.
- Fix: add the info, warning, success and error (subtle) badge variants.
- Visual: confirmed (Preview pairs: app chips are small rectangular outline badges only).

**IM-17** · missing element · high
- Design: alerts (`.ep-alert` + `-info|-success|-error`): flex, 12px 16px padding, radius 8px, status subtle background, border and text, a leading 16px icon, a bold title (`.ep-alert-title` 14px/20px, weight 600) and body text 13px, with an optional right-aligned action (`.ep-alert-action`).
- App: no alert component. Errors are `<div role="alert" className="rounded-md border border-destructive p-3 text-sm">` (`UploadStep.tsx:74`, `PreviewStep.tsx:41`, `ConfirmStep.tsx:24,97`), with no subtle fill, no icon and no title.
- Fix: add an Alert component following `.ep-alert` and use it everywhere listed below.
- Visual: confirmed (no alert appears in any app image where the design has one: Preview-ready success, Match-blocked error, Match-resolved success, Duplicates info). The red-bordered error box itself is not in any app image.

---

## B. Step 1: Upload

### B.1 Idle (Main.dc.html)

**IM-18** · wrong structure · high
- Design: a 12-column grid (`.ep-grid`, gap 16px). Left, `section.ep-card` spanning 8 columns, with card head `<h2 class="ep-h2">Upload a file</h2>`, the drop zone in the card body and the step footer. Right, `section.ep-card` spanning 4 columns, titled "Supported exports".
- App: `UploadStep.tsx:40-43` is a bare `<section>` with `<h2>Upload</h2>`: no card, no grid, no side card.
- Fix: build the 8/4 grid with two cards and title the left one "Upload a file".
- Visual: confirmed (Main vs desktop-import: app drop zone spans the full content width under a bare "Upload" h2; no 8/4 grid, no second card).

**IM-19** · missing element · high
- Design: Main, the "Supported exports" card. Two `.fmt` boxes (1px border, radius 6px, padding 12px): `<b>DEGIRO: Transactions</b><code>Date, Time, Product, ISIN, Exchange, Quantity, Price, Currency, Value, Fees</code>` and `<b>Interactive Brokers: Trades</b><code>Date/Time, Symbol, ISIN, Exchange, Quantity, T. Price, Currency, Proceeds, Comm/Fee</code>` (code in mono 11px/16px, muted), then "Only EUR products can be imported. Rows you have imported before are skipped." (small, muted).
- App: missing. A one-line list of supported exports appears only in the error box (`UploadStep.tsx:76-79`).
- Fix: add the Supported exports card. The backend parsers also accept "DEGIRO Account statement" and "Interactive Brokers Flex" (`labels.ts:4-8`). The owner should decide whether the card lists the design's two boxes or the formats the backend actually accepts (see "Could not verify").
- Visual: confirmed (no Supported exports card).

**IM-20** · wrong structure · high
- Design: drop zone `.ep-drop` (2px dashed `--input`, radius 8px, card background, padding 48px 32px, gap 8px, centred). It holds an upload icon (32px, muted), `<b style="font-size:16px">Drop a DEGIRO or Interactive Brokers CSV export</b>`, "or" (small, muted), `<button class="ep-btn ep-btn-outline">Choose file</button>` and the hint ".csv only. The format is detected automatically." (small, muted, margin-top 4px).
- App: `UploadStep.tsx:51-71` has `p-10 gap-3`, no icon, the title as a plain `text-sm` `<p>`, no "or", no hint line, and the button labelled "Choose a file".
- Fix: add the icon, the 16px bold title, "or", the hint line and padding 48/32, and relabel the button "Choose file".
- Visual: confirmed (no icon, 14px regular title, no "or", no hint line, button "Choose a file").

**IM-21** · wrong style/token · low
- Design: the drag-over / file-chosen look is `.ep-drop[data-over="true"]`: `border-color:var(--primary); background:var(--target-source-subtle)`.
- App: `UploadStep.tsx:51` dragging uses `bg-muted` and keeps the default border.
- Fix: while dragging, use a primary border and the target-source-subtle background.
- Visual: not visible (no drag-over image).

### B.2 Format detected (Upload-detected.dc.html)

**IM-22** · wrong structure · high
- Design: step 1 stays inside the "Upload a file" card. The drop zone switches to `data-over="true"` (padding 40px 32px) and shows a file icon (32px, primary), `<b>degiro-transactions-2026.csv</b>`, "54 KB · 55 data lines" (small, muted, num), `<span class="ep-badge ep-badge-success">✓ Detected: DEGIRO Transactions</span>` and `<button class="ep-btn ep-btn-outline ep-btn-sm">Choose another file</button>`.
- App: `ImportPage.tsx:94-99` replaces the whole upload UI with `<p className="text-sm font-medium">Detected: …</p>`. No filename, size, line count, badge or "Choose another file".
- Fix: render the detected-file drop-zone state. Filename and size come from the `File`, the line count from `counts.rows`, and "Choose another file" cancels the import and re-uploads.
- Visual: confirmed (Upload-detected vs state-import-1-after-file: the app replaces the drop zone with the single line "Detected: DEGIRO Transactions"). Note: the code at HEAD (`ImportPage.tsx:95-101`, commit 2f23396) also renders an "Upload" h2 above that line; the screenshot predates it.

**IM-23** · missing element · medium
- Design: Upload-detected, the matching format box in "Supported exports" is highlighted: `style="border-color:var(--status-success-border);background:var(--status-success-subtle)"`.
- App: not present (no card, see IM-19).
- Fix: highlight the `.fmt` box that matches `preview.format`.
- Visual: confirmed (no card, so no highlighted format box).

### B.3 Unrecognised format (Upload-error.dc.html)

**IM-24** · wrong structure · high
- Design: inside the card body (flex column, gap 16px), an `ep-alert ep-alert-error` comes first, above the drop zone: title "Unrecognised file format. Nothing was imported.", body "portfolio-overview.csv does not match a DEGIRO Transactions or Interactive Brokers Trades export: the columns Product, ISIN and Quantity were not found in the header row. Export the transactions list from your broker and upload that file."
- App: `UploadStep.tsx:73-81`: a red-bordered box below the drop zone. The title text matches (`:12`), but the body is the generic "Supported exports: DEGIRO Transactions, DEGIRO Account statement and Interactive Brokers Flex Query CSV files." There is no filename and no missing-column reason.
- Fix: put an error Alert above the drop zone, naming the filename and the reason. The missing-column part needs backend (IM-25).
- Visual: not visible (no app image of the upload error; design side matches the description).

**IM-25** · needs backend · medium
- Design: Upload-error, the alert names the columns that were not found ("the columns Product, ISIN and Quantity were not found in the header row").
- App/API: the 422 problem from `imports_http.py:387-392` has only the fixed detail "The file is not in a supported broker export format." (`type="unrecognised-format"`), with no missing-column list.
- Fix: needs backend (portfolio). Add a reason or `missing_columns` extension to the `unrecognised-format` problem details.
- Visual: not visible (backend; no app image).

**IM-26** · wrong style/token · medium
- Design: Upload-error, the drop zone has `style="padding:32px;border-color:var(--status-error)"`, a 28px muted upload icon, the same 16px title and "or", and the button "Choose another file".
- App: `UploadStep.tsx:51,70`: the drop zone does not change on error and the button still says "Choose a file".
- Fix: on error, give the drop zone an error border and relabel the button "Choose another file".
- Visual: not visible (no app image; design side confirmed: red dashed border, no hint line, "Choose another file").

**IM-27** · wrong copy · low
- Design: Upload-error, the Supported exports footnote changes to "Account statements, portfolio overviews and dividend lists are not supported yet."
- App: no such card.
- Fix: show this footnote in the error state. It contradicts the backend, which does accept DEGIRO Account statements, so it needs an owner decision (see "Could not verify").
- Visual: not visible (no app image; design footnote confirmed).

**IM-28** · missing state · medium
- Design: Preview-loading.dc.html. While the file is read, the stepper already shows step 2 current (step 1 done) and the meta reads "Step 2 of 5 · <filename>". The Preview card has `aria-busy="true"`, three pill skeletons (72/104/104 × 28px) where the chips go, and a table-wrap with a 52px toolbar skeleton (120×18) and eight 16px line skeletons. The footer holds Back, the `.why` text and a disabled "Continue to match".
- App: during upload, `UploadStep.tsx:70` changes only the button text to "Reading the file…". `ImportPage.tsx:93` shows the plain text "Loading the preview…".
- Fix: render the skeleton Preview card (using the `skeleton.tsx` component) while the upload or preview request is pending.
- Visual: not visible (no app image of preview loading; design skeleton layout confirmed).

---

## C. Step 2: Preview

### C.1 Shared (Preview-ready / Preview-blocked)

**IM-29** · wrong structure · high
- Design: one `section.ep-card`. The card head holds `<h2 class="ep-h2">Preview</h2>` on the left and the count chips on the right. The card body (flex column, gap 16px) holds the alert, the tables and then the step footer.
- App: `PreviewStep.tsx:27-48`: a bare section with stacked h2, chips, table, lists and alert. No card.
- Fix: wrap the step in a card with the head row (title left, chips right).
- Visual: confirmed (Preview-ready vs state-import-first-2: bare h2, chips row, table; no card).

**IM-30** · wrong style/token · high
- Design: chips (`.chip`): pills 28px high, padding 0 12px, 13px, weight 500, with the number in `<b class="num">` (weight 600). "41 new" uses `chip-info`. "12 duplicates" is neutral. "unreadable" is neutral when 0 (Preview-ready) and `chip-error` with an alert icon when above 0 (Preview-blocked).
- App: `PreviewStep.tsx:5-7,31-36`: all chips are `Badge variant="outline"` (rectangular, 12px), with no colour by type, no bold number and no icon.
- Fix: build the pill chip with info and error variants and a bold number.
- Visual: confirmed (rectangular 12px outline badges, no info colour on "new", number not bold).

**IM-31** · extra element · medium
- Design: only three chips (new, duplicates, unreadable) and no "Ignored rows" section in any Preview artboard.
- App: `PreviewStep.tsx:34` `"<n> ignored"` chip and `:38` `<LineList title="Ignored rows" .../>`.
- Fix: remove these, or get the owner to decide whether ignored rows stay. The API returns `counts.ignored` and `ignored[]` for DEGIRO Account non-trade lines, which the design does not cover.
- Visual: confirmed ("0 ignored" chip visible in every app Preview image; the Ignored rows list is not shown because the fixtures have none).

**IM-32** · wrong structure · high
- Design: the parsed-rows table sits in `.ep-table-wrap` (1px border, radius 8px). It has a toolbar (52px, bottom border) with `<h3 class="ep-h3" style="font-size:15px">Parsed rows</h3>` on the left and a segmented filter on the right: `<div class="ep-seg">` with buttons "All 53" (pressed), "New 41" and "Duplicate 12".
- App: `RowsTable.tsx:15-16`: a bordered `overflow-x-auto` div with no toolbar, no visible title (`aria-label` only) and no filter.
- Fix: add the toolbar with the title and the All/New/Duplicate segmented filter, with counts from `counts`.
- Visual: confirmed (no toolbar, no "Parsed rows" title, no All/New/Duplicate filter).

**IM-33** · missing element · high
- Design: a pager under the table: `.ep-pager` (top border) with "1–10 of 53" and outline-sm "Previous" (disabled on page 1) and "Next". That is 10 rows per page.
- App: `RowsTable.tsx:31-51` renders every row and has no pager.
- Fix: paginate client-side, 10 per page, with the range text and Previous/Next. The API returns all rows at once, so no backend change is needed.
- Visual: confirmed (no pager; the app fixtures have fewer than 10 rows, so the absence is only shown, not the overflow).

**IM-34** · wrong structure · medium
- Design: 9 columns: Line (56px), Type, Date, Product, Quantity (r), Price (r), Amount (r), Fees (r), Status. The Product cell is `.ep-sym`: name in `<b>` (weight 500) with the ISIN below in mono 11px muted. There is no separate ISIN column.
- App: `RowsTable.tsx:22-23,37-38` has a separate `ISIN` column (10 columns), and Product is plain text.
- Fix: merge the ISIN into the Product cell as name over mono ISIN.
- Spec conflict: D06 line 33: "a table of parsed rows (Type, Date, Product, ISIN, Quantity, Price, Amount, Fees, Status new/duplicate)".
- Visual: confirmed (separate ISIN column; Product plain text, not name over mono ISIN).

**IM-35** · wrong style/token · high
- Design: Type is `<span class="ep-badge ep-badge-outline">Buy</span>` / "Sell" (capitalised, outline badge). Status is `<span class="ep-badge ep-badge-info">New</span>` or `<span class="ep-badge ep-badge-secondary">Duplicate</span>`.
- App: `RowsTable.tsx:35` `{r.kind}` and `:49` `{r.status}` print the raw enums "buy", "new", "duplicate".
- Fix: map kind and status to capitalised labels (add them to `labels.ts`) and render them as badges (outline for type; info for New, secondary for Duplicate). Also map `fee` and `dividend` kinds.
- Visual: confirmed ("buy"/"sell" and "new"/"duplicate" as plain lowercase text).

**IM-36** · wrong style/token · medium
- Design: dense table. `.ep-table th` is 36px high, `background:var(--muted)`, 12px/16px, weight 500, muted, with a bottom border. `td` uses row height `--table-row-height` (40px), 13px/18px, nowrap, and `.dense` padding 0 10px. Rows get the accent background on hover. Line cells are `num ep-muted`.
- App: `RowsTable.tsx:18-19,34`: header row without the muted background, cells `p-2`, no fixed heights, no hover, and the Line value not muted.
- Fix: apply the `.ep-table` header and cell styles.
- Visual: confirmed (header row has no muted background, cells 14px with `p-2` (rows about 37px), Line numbers in foreground colour, product name not weight 500).

**IM-37** · wrong style/token · low
- Design: the Price column uses the row currency: "USD 58,90" / "USD 1.767,00" for the non-EUR row and "€ 96,40" for EUR (Preview-blocked line 10).
- App: `RowsTable.tsx:43` `formatPrice(r.price)` always formats as EUR (`format.ts:5-17`, the `euro` formatter), so a USD price shows with a € sign. Amount uses `r.currency` (`:45`), so its currency is right, but it renders as the symbol "US$", not the code "USD" (IM-69V).
- Fix: format the price with the row's `currency`, using the same code display as IM-69V.
- Visual: corrected: the Price half is confirmed (state-import-2-after-continue: "SAMPLE US ETF" price shows "€ 150,00" while its Amount is in USD). The claim that Amount is correct is wrong visually: Amount shows "US$ 300,00" (currency symbol), where the design writes "USD 1.767,00" (ISO code). See IM-69V.

**IM-38** · wrong style/token · low
- Design: dates like "14 jan 2026", "02 mar 2026", "05 may 2026" (two-digit day, English month abbreviation).
- App: `RowsTable.tsx:36` `formatDate` uses `Intl.DateTimeFormat("nl-NL", {day:"numeric", month:"short"})` (`format.ts:100-104` and the formatter above it), giving "2 mrt 2026" (no leading zero, Dutch month).
- Fix: use a two-digit day and match the design's month names. This is a shared formatter, so confirm with the D00 decision before changing it.
- Visual: confirmed for the leading zero (app "2 jan 2023" vs design "02 mar 2026"/"03 feb 2026"). The Dutch month names ("mrt", "mei") are not visible: the app fixtures only have January and February dates, which are spelled the same in both.

### C.2 All rows readable (Preview-ready.dc.html)

**IM-39** · missing element · medium
- Design: `ep-alert ep-alert-success` above the table, with a check-circle icon, title "All 53 rows were read" and body "Compare these rows with your broker's own list before you continue. Nothing is saved yet."
- App: no success alert in `PreviewStep.tsx`.
- Fix: when `counts.errors === 0`, show the success alert with `counts.rows`.
- Visual: confirmed (no success alert in state-import-first-2 / second-2).

### C.3 Unreadable rows (Preview-blocked.dc.html)

**IM-40** · wrong structure · high
- Design: an `ep-alert ep-alert-error` at the top of the card body, before both tables: title "2 rows could not be read", body "Fix the file and upload it again. Nothing is imported while any row is unreadable.", and a right-aligned action `<button class="ep-btn ep-btn-outline ep-btn-sm ep-alert-action" style="background:var(--card)">Upload fixed file</button>`.
- App: `PreviewStep.tsx:40-47`: a red-bordered box at the bottom, after all tables, holding `preview.reasons` and then the body sentence. No title, no icon and no "Upload fixed file" button.
- Fix: move the alert to the top, title it "<n> rows could not be read", and add an "Upload fixed file" action that cancels and returns to upload.
- Visual: not visible (no app image with unreadable rows; design side confirmed).

**IM-41** · wrong structure · high
- Design: an "Unreadable rows" table: `.ep-table-wrap` with `border-color:var(--status-error-border)`; a toolbar with `--status-error-subtle` background, h3 "Unreadable rows" in error text and right text "2 rows · line numbers refer to your file". Columns: Line (90px, value bold "Line 17"), Reason (300px, e.g. 'Price is not a number: "n/a"'), "Row as found in the file" (`.raw`, mono 12px, muted, max-width 620px, ellipsis). It is placed above the Parsed rows table.
- App: `PreviewStep.tsx:9-21,39`: an h3 plus a `<ul>` of `Line 17: reason` strings, placed below the parsed table.
- Fix: render it as an error-styled table above Parsed rows.
- Visual: not visible (no app image with unreadable rows; design side confirmed).

**IM-42** · needs backend · medium
- Design: Preview-blocked, the "Row as found in the file" column shows the raw CSV line text.
- App/API: `RowErrorResponse` has only `line` and `reason` (openapi.json `components.schemas.RowErrorResponse`).
- Fix: needs backend (portfolio). Add a `raw` (original line text) field to `RowErrorResponse`.
- Visual: not visible (backend; no app image with unreadable rows).

---

## D. Step 3: Match

### D.1 Shared (Match-blocked / Match-resolved)

**IM-43** · wrong structure · high
- Design: one `section.ep-card`. The card head has `<h2>Match products to symbols</h2>` with the subtitle "Each product is matched by ISIN and exchange, so the right listing is used for prices and targets." (small, muted) on the left and summary chips on the right.
- App: `MatchStep.tsx:167-170`: a bare section, `<h2>Match</h2>`, no subtitle, no chips, no card.
- Fix: card, title "Match products to symbols", the subtitle and chips.
- Visual: confirmed (Match-blocked vs state-import-3: bare "Match" h2, no subtitle, no chips, no card).

**IM-44** · missing element · high
- Design: summary chips. Match-blocked: `chip-ok` "3 matched", `chip-warn` "1 choose listing", `chip-error` "1 missing symbol", `chip-error` "1 non-EUR". Match-resolved: one `chip-ok` "5 of 5 matched".
- App: none.
- Fix: count products by `state` and render the chips.
- Visual: confirmed (no chips).

**IM-45** · wrong structure · high
- Design: the products sit in one `.ep-table-wrap` with `role="list"`. Each product is a `.prod` row: a 2-column grid (`minmax(0,340px) minmax(0,1fr)`, gap 24px, padding 16px 20px, bottom border). The left column is `.ep-sym` (name over mono ISIN) with "N transactions" under it (12px, muted). The right column is the state body. Rows that need action are tinted: ambiguous `.prod-warn` (`--status-warning-subtle`), missing and non-EUR `.prod-bad` (`--status-error-subtle`).
- App: `MatchStep.tsx:57-61,171`: separate bordered `<li>` cards (`space-y-2 rounded-md border p-3`) in one column. The second line is "{isin} · broker exchange {exchange_code} · {currency}". There is no tint and no transaction count.
- Fix: rebuild as a single list with the two-column grid rows and state tints, and drop the "broker exchange" line.
- Visual: confirmed (separate rounded cards with gaps, single column, second line "ZZTEST000004 · broker exchange XAM · EUR", no tints, no transaction count).

**IM-46** · needs backend · medium
- Design: each product shows "9 transactions" / "1 transaction" under the ISIN.
- App/API: `ProductMatchResponse` has no row count. It could be derived from `rows[].product` (isin + exchange_code), but CLAUDE.md keeps business logic out of the frontend.
- Fix: needs backend (portfolio). Add `transaction_count` (and the line numbers, see IM-52) to `ProductMatchResponse`, or confirm that counting rows client-side counts as display only.
- Visual: confirmed (no "N transactions" line).

**IM-47** · wrong structure · high
- Design: matched rows show `<span class="ep-badge ep-badge-success">✓ Matched</span>` followed by `<b>Euronext Amsterdam</b> <span class="ep-mono">EXTC</span> · EUR`.
- App: `MatchStep.tsx:62-64` prints plain text `Matched: <exchange> (<ticker>)` (the ticker was added in 2f23396; the screenshots show the older `Matched: XETR`). `exchange` is an exchange code such as "XETR", not a venue name, and there is no currency and no badge.
- Fix: success badge, then the venue name in bold, the mono ticker and the currency (from the chosen candidate and `product.currency`). The venue name needs backend (IM-51).
- Visual: corrected: the images show "Matched: XETR": the candidate's `exchange` value is an exchange code (MIC), not the display name the design uses ("XETRA", "Euronext Amsterdam"). The code at HEAD (`MatchStep.tsx:62-64`, commit 2f23396) now prints "Matched: XETR (FAKE.DE)" with the ticker, which the screenshots predate. Still missing: success badge, bold venue name, mono ticker, currency. The display name needs backend (IM-51).

**IM-48** · missing element · medium
- Design: an alert at the top of the card body. Match-blocked has `ep-alert-error` with title "3 products need attention" and body "Choose a listing, add the missing symbol, and remove the non-EUR product from your file. Nothing is imported until every product is matched." Match-resolved has `ep-alert-success` with title "Every product is matched" and body "Check the exchange of each product. You can change a listing until you confirm."
- App: only `preview.reasons` paragraphs at the bottom when blocked (`MatchStep.tsx:199-204`). No success alert.
- Fix: add both alerts above the product list.
- Visual: confirmed (no alerts; blocked reasons as plain 14px paragraphs at the bottom).

**IM-49** · extra element · medium
- Design: no "Check again" button, no "Add all" button, and no "Found: …, Add and match" suggestion line in either Match artboard.
- App: `MatchStep.tsx:205-207` "Check again", `:189-193` "Add all", and `:20-37,80` `Suggestion` ("Found: name, exchange, ticker, currency" + "Add and match").
- Fix: remove them, or get an owner decision. The suggestion flow uses `GET /imports/{id}/suggestions`, which the design replaces with "Search and add symbol" (IM-53).
- Visual: confirmed for "Check again" (state-import-3, first-3, first-3b, second-3). "Add all" and the "Found: … Add and match" suggestion are not visible (no fixture produced a suggestion).

### D.2 Ambiguous, missing, non-EUR (Match-blocked.dc.html)

**IM-50** · wrong structure · high
- Design: ambiguous product. A `.line` holds `<span class="ep-badge ep-badge-warning">⚠ Several listings found</span>` and "The file does not say which exchange you traded on. Choose the listing you hold." (small, warning text). Below it is a `.listing` radiogroup: a 2-column grid of `.ep-radio` cards (border, radius 6px, padding 12px, custom 16px dot). Each card shows `<span class="t">XETRA</span>` (weight 600) with `<span class="ep-mono">EXSP</span>`, and under it `<span class="m">Deutsche Börse · EUR · Example S&P 500 UCITS ETF (Acc)</span>` (12px, muted). A checked card gets `border-color:var(--primary); background:var(--target-source-subtle)`.
- App: `MatchStep.tsx:63-79`: a fieldset with legend "Choose the listing for {name}", native radios stacked vertically, label text "{name} on {exchange} ({ticker})". No badge, no hint and no card styling.
- Fix: badge, hint and two-column radio cards showing exchange, ticker, venue, currency and name.
- Visual: confirmed (fieldset legend "Choose the listing for SAMPLE WORLD ETF", native radio, label "Fake World Fund on XETR (FAKE.DE)"; no badge, hint or cards). See IM-71V for the single-listing case the images show.

**IM-51** · needs backend · medium
- Design: Match-blocked and Match-resolved, each listing card shows the venue operator ("Deutsche Börse", "Euronext") and the currency ("EUR").
- App/API: `CandidateResponse` has only `symbol_id`, `ticker`, `name`, `exchange`. There is no currency and no venue or operator name.
- Fix: needs backend (portfolio, sourcing from marketdata's published interface). Add `currency` and a venue/operator label to `CandidateResponse`.
- Visual: confirmed (the app label holds name, exchange code and ticker only; no operator, no currency).

**IM-52** · wrong structure · high
- Design: non-EUR product. `<span class="ep-badge ep-badge-error">✕ Non-EUR (blocking)</span>` + "This product trades in USD. Only EUR products can be imported." (small, error text), then "Remove its rows (line 10) from the file and upload it again." (small, muted), then `<button class="ep-btn ep-btn-outline ep-btn-sm">Upload a different file</button>`.
- App: `MatchStep.tsx:94-99` shows "This product blocks the import." (bold) and `product.reason` muted. No badge, no line numbers and no upload button.
- Fix: badge with the currency sentence, a line-number hint and an "Upload a different file" button. The line numbers can come from `rows` filtered by product, or from the backend (IM-46).
- Visual: confirmed (state-import-3, SAMPLE US ETF: bold "This product blocks the import." + muted API reason; no badge, line number or upload button).

**IM-53** · wrong structure · high
- Design: missing product. `<span class="ep-badge ep-badge-error">ⓘ No symbol found</span>` + "No symbol with this ISIN is in your app yet. Search for it and add it." (error text), then `<button class="ep-btn ep-btn-outline">🔍 Search and add symbol</button>` + "Searches by ISIN <mono>XS0000FAKE06</mono>" (small, muted).
- App: `MatchStep.tsx:81-88`: an underlined `<Link to="/symbols" target="_blank">Search and add symbol</Link>` (opens a new tab), shown only when no suggestion exists, and a muted `suggestion.reason`. No badge, no explanation and no ISIN hint.
- Fix: badge with the explanation, an outline button with a search icon, and the "Searches by ISIN" hint. Opening symbol search pre-filled with the ISIN is not verified (see "Could not verify").
- Visual: confirmed (state-import-3, SAMPLE EMERGING ETF: underlined text link "Search and add symbol", then two muted lines from the API).

**IM-54** · wrong copy · low
- Design: Match-blocked shows the failure reasons as product-specific copy (listed above). The App's `product.reason` text from the API is not in the design.
- App: `MatchStep.tsx:97-99` renders `product.reason` under every non-matched product.
- Fix: replace it with the design's per-state copy, or keep the API reason only where it adds information.
- Visual: confirmed, and worse than described: the missing product shows two API sentences in a row ("No EUR listing found on XETRA" and "No tracked Symbol for … add the listing."), and every reason is repeated again below the list (IM-68V).

### D.3 All resolved (Match-resolved.dc.html)

**IM-55** · missing state · medium
- Design: an ambiguous product the owner has resolved keeps its radiogroup visible (chosen card checked). Its badge is `ep-badge-success` "Listing chosen" + "Two listings exist for this ISIN." (muted), so the choice can still be changed. A missing product resolved during this session shows "Matched … · EUR" plus `<span class="ep-badge ep-badge-info">Symbol added just now</span>`.
- App: since 2f23396, `MatchStep.tsx:65-82` keeps the plain radio fieldset for a matched product with more than one candidate, so the choice can be changed, but under the same "Choose the listing for …" legend, with the plain "Matched: …" line above it (`:62-64`) and no "Listing chosen" badge or hint. There is no "Symbol added just now" badge.
- Fix: show the "Listing chosen" success badge and the hint over the radio cards (IM-50) for products with more than one candidate. Track symbols added in this session locally and show the info badge.
- Visual: corrected: the code at HEAD (`MatchStep.tsx:65-66`, commit 2f23396) keeps the radios for a matched product with more than one candidate, so a chosen listing can now be changed; the screenshots predate that commit and every fixture product has a single candidate, so the images cannot show it either way. Still missing: the "Listing chosen" success badge with "Two listings exist for this ISIN.", the card styling, and the "Symbol added just now" badge.

---

## E. Step 4: Duplicates

### E.1 Skipped rows (Duplicates.dc.html)

**IM-56** · wrong structure · high
- Design: one card. Its head is `<h2>Duplicates</h2>` + the subtitle "Rows that match a transaction you imported earlier are skipped, so nothing is counted twice." and chips "12 skipped" (neutral) and "41 still new" (`chip-info`). The body has an `ep-alert ep-alert-info` titled "12 rows will be skipped", with body "A row counts as a duplicate when its date, product, quantity, price and fees equal an imported transaction. Your Wallet is not changed by these rows." Then a table-wrap whose toolbar holds h3 "Skipped rows" with "Already in your Wallet" (small, muted) on the right, the table, and a pager "1–10 of 12".
- App: `DuplicatesStep.tsx:8-23`: no card, no subtitle, no chips, no alert. The paragraph "These rows were imported earlier and will be skipped." then a `RowsTable` with no toolbar and no pager.
- Fix: rebuild with the card, subtitle, chips, info alert, toolbar and pager.
- Visual: confirmed (state-import-second-4: bare h2, the paragraph "These rows were imported earlier and will be skipped." and a plain table; no subtitle, chips, info alert, toolbar or pager). The first run has no duplicates, so the partial-duplicates layout is only seen through the all-duplicates image.

**IM-57** · wrong structure · medium
- Design: the skipped table's last column is "Imported earlier", holding `<span class="ep-badge ep-badge-secondary">Skipped</span> <span class="ep-small num">on 20 sep 2026</span>`. Rows are `.skip` (all cell text muted, product name muted too).
- App: `DuplicatesStep.tsx:20` `withStatus={false}` drops the last column. Rows are not muted.
- Fix: add the "Imported earlier" column with a Skipped badge and the date, and mute the rows.
- Visual: confirmed (state-import-second-4: last column is Fees, no "Imported earlier" column, rows in full foreground colour).

**IM-58** · needs backend · medium
- Design: Duplicates, "on 20 sep 2026", the date the matching transaction was imported earlier.
- App/API: `ParsedRowResponse` has no field for the earlier import date of a duplicate row.
- Fix: needs backend (portfolio). Add `imported_on` (date, null for new rows) to `ParsedRowResponse`.
- Visual: confirmed (no earlier-import date anywhere).

### E.2 Nothing new to import (Duplicates-all.dc.html)

**IM-59** · wrong structure · high
- Design: card head "Duplicates" + chips "53 skipped" and "0 new". The body is an `.ep-empty` state: a 40px rounded muted icon tile with a check-circle, h3 "Nothing new to import" (`ep-h2` size), the paragraph "All 53 rows in this file are already in your Wallet, so they will be skipped. Nothing will be added or changed." (muted, max-width 420px), and buttons "Go to Wallet" (primary) and "Upload another file" (outline), centred. No table.
- App: `DuplicatesStep.tsx:12-21`: `<p className="font-medium">Nothing new to import</p>` above the regular skipped-rows table, with no icon, explanation or buttons.
- Fix: when `counts.new === 0`, render the empty state with both buttons instead of the table.
- Visual: confirmed (Duplicates-all vs state-import-second-4: "Nothing new to import" as a 16px medium line above the full skipped table; no icon tile, explanation or buttons).

**IM-60** · wrong structure · high
- Design: Duplicates-all, `Continue to confirm` is disabled, with "Confirm is disabled: there is nothing new to add."
- App: `ImportPage.tsx:35-39` `canContinue` returns `true` for step 3, so Continue stays enabled. `ConfirmStep.tsx:105` then offers "Finish" (confirm with 0 new), and `:65-67` shows "Nothing new to import" / "Import complete." after success.
- Fix: disable Continue on Duplicates when `counts.new === 0` (with the reason) and remove the "Finish" path.
- Visual: confirmed (state-import-second-4: Continue enabled with 0 new; second-5: Confirm step reads "0 new transactions will be added. 4 duplicates will be skipped." with a primary "Finish" button; second-6: after Finish the page shows h2 "Nothing new to import", "Import complete.", "0 transactions added, 4 skipped." and "Go to Wallet", with the stepper gone).

---

## F. Step 5: Confirm

### F.1 Confirm (Confirm.dc.html)

**IM-61** · wrong structure · high
- Design: a card titled `<h2>Confirm import</h2>`. The body starts with a summary block: `<p style="font-size:18px;line-height:28px;font-weight:600">41 new transactions will be added.</p>` and `<p style="font-size:16px;line-height:24px;color:muted">12 duplicates will be skipped.</p>`.
- App: `ConfirmStep.tsx:80-86`: no card, `<h2>Confirm</h2>`, and one `text-sm` paragraph holding both sentences.
- Fix: card titled "Confirm import", with two summary lines at 18px semibold and 16px muted.
- Visual: confirmed (state-import-first-5: h2 "Confirm", one 14px line with both sentences).

**IM-62** · missing element · high
- Design: a per-product summary table (`ep-table dense`). Columns: Product (`.ep-sym` name + ISIN), Listing ("XETRA · <mono>EXSP</mono>"), New (r), Skipped (r). A `tfoot` row "Total | | 41 | 12" (muted background, weight 600, 2px `--input` top border).
- App: missing.
- Fix: add the table. Data: see IM-63.
- Visual: confirmed (no per-product table).

**IM-63** · needs backend · medium
- Design: Confirm, per-product New and Skipped counts and the chosen listing (exchange + ticker).
- App/API: `ImportPreviewResponse.products` has no per-product new/duplicate counts. They could be derived by grouping `rows` by product and joining the chosen candidate, but that is aggregation logic in the frontend.
- Fix: needs backend (portfolio). Add `new_count`/`duplicate_count` (and optionally the chosen `listing`) per product to `ProductMatchResponse`, or confirm client-side grouping as display only.
- Visual: confirmed (absent; backend part not judgeable from images).

**IM-64** · missing element · medium
- Design: the note `<p class="ep-small ep-muted">ⓘ The import is all or nothing: if saving fails, no transaction is added.</p>` below the table.
- App: missing.
- Fix: add the note with an info icon.
- Visual: confirmed (no all-or-nothing note).

**IM-65** · wrong structure · high
- Design: the step footer inside the card has "Back" (outline) on the left and "Confirm import" (primary) on the right.
- App: `ConfirmStep.tsx:104-106` puts "Confirm import" in the body, and `ImportPage.tsx:134-138` renders Back in a separate row below (next to Cancel). There is no Continue on the last step.
- Fix: put Back and Confirm import in the card footer.
- Visual: confirmed, and the order is inverted too: in state-import-first-5 the primary "Confirm import" sits above and to the left of the [Cancel import][Back] row, so the final action comes before the way back.

### F.2 Import complete (Complete.dc.html)

**IM-66** · wrong structure · high
- Design: a card containing an `.ep-empty` state: a 40px icon tile with `background:var(--status-success-subtle);color:var(--status-success-text)` and a check-circle, `<h2>Import complete</h2>`, the text "41 transactions were added to your Wallet. 12 duplicates were skipped." (muted), and centred buttons "Go to Wallet" (primary) and "Import another file" (outline). The header meta reads "Finished · <filename>", with no Cancel button.
- App: `ConfirmStep.tsx:60-75`: a bare section with h2, the plain text "41 transactions added, 12 skipped." and only "Go to Wallet".
- Fix: render the success empty state with the design's copy and add "Import another file" (resets the flow).
- Visual: confirmed (state-import-first-6: left-aligned h2, 14px foreground text "4 transactions added, 0 skipped.", only "Go to Wallet"; no card, no success tile, nothing centred).

---

## G. Import session expired (Expired.dc.html)

**IM-67** · wrong structure · high
- Design: meta "Session ended". The stepper shows the current step blocked with the badge "Session expired". A card contains an `.ep-empty` state: a muted icon tile with a clock icon, `<h2>Import session expired</h2>`, the text "This import was left open too long, so the uploaded file was discarded. Nothing was imported and your Wallet is unchanged.", and buttons "Start a new import" (primary) and "Go to Wallet" (outline).
- App: `ImportPage.tsx:83-91`: `<div role="alert">` with the bold text "This import expired or no longer exists. Nothing was imported." and one button, "Start again". No card, icon or Wallet link, and the stepper is not blocked.
- Fix: render the expired empty state with the design copy and both buttons, and show the stepper blocked.
- Visual: not visible (no app image of an expired session; design side confirmed).

---

## V. Found in the visual check

**IM-68V** · wrong structure · medium
- Images: `import--Match-blocked.png` vs `state-import-3-after-continue.png` (also `state-import-first-3-after-continue.png`).
- Design: each blocking reason appears once, inside its product row in the design's own words (IM-50, IM-52, IM-53), plus one summary in the error alert and one `.why` line beside the disabled Continue.
- App: every reason appears twice. Each non-matched product ends with its API `product.reason` in muted text (`MatchStep.tsx:100-102`), and the same strings are listed again as plain 14px paragraphs under the list (`MatchStep.tsx:206-211`, `preview.reasons`). The missing product also shows the suggestion's reason (`:89-91`), so it carries two different API sentences before the repeat ("No EUR listing found on XETRA", "No tracked Symbol for SAMPLE EMERGING ETF (ZZTEST000038); add the listing.").
- Fix: drop the repeated `preview.reasons` list from the body. Its job goes to the alert (IM-48) and the `.why` text (IM-13), and the per-product copy follows IM-54.

**IM-69V** · wrong style/token · low
- Images: `import--Preview-blocked.png` (line 10: "USD 58,90", "USD 1.767,00") vs `state-import-2-after-continue.png` (SAMPLE US ETF: Amount "US$ 300,00").
- Design: an amount in a currency other than euro is written with the ISO code before the number, "USD 1.767,00". Euro stays "€".
- App: `format.ts:23-35` builds the money formatter with the default `currencyDisplay` ("symbol"), so nl-NL renders USD as "US$". It is used by `RowsTable.tsx:45`, and the Fees column (`:47`) would do the same for a non-euro fee.
- Fix: use `currencyDisplay: "code"` for currencies other than EUR (keep "€" for EUR), or confirm the D00 decision first, because `formatMoney` is shared.

**IM-70V** · wrong style/token · low
- Images: every pair, for example `import--Main.png` vs `desktop-import.png`.
- Design: the page content fills the main area with a 32px gutter. At 1440px the h1, stepper card and step cards start at x≈272 and end at x≈1408, about 1136px wide.
- App: `AppShell.tsx:50` `<main className="mx-auto w-full max-w-6xl p-8">` caps the content at 1152px including padding and centres it. At 1440px the content runs from x≈304 to x≈1392, about 1088px wide, so it starts about 32px further right and every step is about 48px narrower. The sidebar is 256px against the design's 240px, which accounts for the rest.
- Fix: this is the D02 shell, so it belongs to the shell slice. Remove the `max-w-6xl` cap (or match the design's content width) and check the sidebar width there. It is listed here because it changes the width of every Import card and table.

**IM-71V** · missing state · medium
- Images: `import--Match-blocked.png` vs `state-import-first-3-after-continue.png` and `state-import-3-after-continue.png` (SAMPLE WORLD ETF, SAMPLE DEVELOPED ETF).
- Design: the only "choose" state is "Several listings found" with two or more listing cards (IM-50). No artboard shows a product with a single candidate listing on a different exchange from the broker's.
- App: a product whose broker exchange (XAM, EAM) differs from its only tracked listing (XETR) is `ambiguous` with one candidate. It renders the legend "Choose the listing for SAMPLE WORLD ETF", one native radio, and the reason "Choose the Symbol for SAMPLE WORLD ETF." (`MatchStep.tsx:65-82`, `:100-102`). The owner must tick the only option before Continue enables. Applying the design's "Several listings found" badge here would be wrong copy.
- Fix: owner decision. Either confirm-one-listing copy (for example a warning badge "Exchange differs" with "Your file says XAM; the listing you track is on XETRA. Use it?" and a single radio card), or auto-match a single EUR candidate. Add an artboard for it either way.

---

## H. Theme and width

Not applicable. The design defines no dark theme: `tokens.css` and `ds/etfplanner/components/bundle.css` have no `prefers-color-scheme` or `data-theme` rules, and `tokens.json` has no dark set. It defines no phone-width artboard; the only `@media` rule is `prefers-reduced-motion`, and D06 says "desktop-only". No findings were raised for either.

---

## Could not verify

1. **Supported formats copy.** The design names only "DEGIRO: Transactions" and "Interactive Brokers: Trades" (with column lists) and says "Account statements … are not supported yet". The backend accepts `degiro-account` and `ibkr-flex` (`labels.ts:4-8`, `ImportFormat` enum). The design copy is factually wrong for the built backend, so the owner must decide (IM-19, IM-27). The IBKR column list in the design ("Date/Time, Symbol, … Comm/Fee") was not checked against the Flex parser.
2. **Confirm failure / refusal state.** No artboard covers a failed confirm, so the App's `Refusal` box ("Nothing was written. The import is kept." + refused rows) and the "Try again" box (`ConfirmStep.tsx:14-34,93-103`) have no design to compare against. The same goes for the 413 "file too large" message (`UploadStep.tsx:11`) and the zero-duplicates text "No row was imported before." (`DuplicatesStep.tsx:14`).
3. **"Search and add symbol" behaviour.** The design shows a button and "Searches by ISIN …" but does not say whether it opens a dialog, a sheet or the search page, or whether the import flow returns automatically. The App opens `/symbols` in a new tab. I did not check whether the symbol search page accepts a pre-filled ISIN.
4. **Upload-detected "55 data lines".** I assumed this maps to `counts.rows`. Whether "data lines" means parsed + ignored + errors (lines minus header) was not checked against the backend.
5. **Sidebar/shell** (nav items, wordmark, "Search symbols", notification count) appears in every artboard but belongs to the D02 shell slice, so it was not audited here.
6. **Rendered pixels.** The first pass compared source only. The "Visual check" section above records the comparison of rendered images; the states listed there as having no app image are still source-only.
