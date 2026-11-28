# Design audit 04: Notifications (D03)

## Visual check

Image pairs compared (design in `scratchpad/designshots/`, app at 1440px in `scratchpad/shots/`):
- Round 1, empty app list: `notifications--Main.png` vs `desktop-notifications.png` and `state-notifications-all.png`; `notifications--Notifications-unread.png` vs `state-notifications-unread-filter.png`; `notifications--Notifications-all-read.png` vs `state-notifications-unread-filter.png` and `empty-notifications.png`.
- Round 2, nine seeded notifications covering every kind (3 unread, 6 read): `notifications--Main.png` vs `state-notifications-rows-all.png`; `notifications--Notifications-unread.png` vs `state-notifications-rows-unread.png`; `notifications--Notifications-all-read.png` vs `state-notifications-rows-all-read.png` (after "Mark all as read", still on the Unread filter). Nav badge: `notifications--Main.png` vs `state-notifications-rows-all.png` and `state-dashboard-with-notifications.png`. The seeded titles and messages are approximate, so wording was not judged, only structure, layout, icons, colours, badges, links, timestamps and the pager.
- App only, no design pair: `state-loading-notifications.png` (loading) and `phone-notifications.png` (phone; the design is desktop-only, so this is not compared. At phone width the header squeezes the description into a column about 130px wide beside the button). The dashboard's "Unread notifications" tile in `state-dashboard-with-notifications.png` belongs to the dashboard slice and is not judged here.

Counts for the 32 existing findings: **28 confirmed** (NT-01 to 05, 07 to 21, 23, 24, 27 to 32), **2 not visible** (NT-22: no seeded row has more than one occurrence; NT-25: the seeded titles were hand-written, so they are not evidence), **2 corrected** (NT-06: the selected and unselected emphasis is inverted; NT-26: the pager is hidden in the empty state), **0 removed**. NT-10 is confirmed with a sharper note: the red tint lands on the good-news "Limit price reached" row. **7 new findings** (NT-33V to NT-39V).

Design states with no matching app image, so still source-only: none of the three published artboards. The design's own empty (none yet) and loading artboards are unpublished, so the app's `empty-notifications.png` and `state-loading-notifications.png` have no design pair. They are judged only against the design-system patterns (NT-35V, NT-37V). Hover states, tooltips (NT-20 `title`) and aria labels cannot be seen in stills.

Design: https://claude.ai/artifact/WSfTEDiApoLNQTcr2cwTGe (version 1795865707-4334). Files read: `project/canvas.json`, `project/Main.dc.html` (All, mixed read/unread), `project/Notifications-unread.dc.html` (Unread filter), `project/Notifications-all-read.dc.html` (Unread filter, all read), `project/tokens.css`, `project/ds/etfplanner/components/bundle.css`.

Code: `frontend/src/features/notifications/{NotificationsPage.tsx,kinds.tsx,links.ts,UnreadBadge.tsx,unread.ts}`, `frontend/src/features/shell/{PageHeader.tsx,AppShell.tsx}`, `frontend/src/components/ui/{button.tsx,card.tsx}`, `frontend/src/index.css`. Spec: `docs/specs/D03-notifications.md`. API: `frontend/src/api/generated/types.gen.ts`, `openapi.json`, backend `app/notifications`.

Design class values below are resolved from `bundle.css` + `tokens.css`.

---

## Screen: Notifications

### All states: page header

**NT-01**: wrong copy, high
- Design: Main.dc.html `<div class="meta"><span>3 unread</span><span>·</span><span>Nothing is sent outside the app. This list is the only place notifications appear.</span></div>`. The all-read artboard shows `0 unread`.
- App: NotificationsPage.tsx:150 `description="Messages from the app. Nothing is sent outside it."`. No unread count in the header.
- Fix: description becomes "{n} unread · Nothing is sent outside the app. This list is the only place notifications appear.", with n from `useUnreadCount` (API supports it: `/api/v1/notifications/unread-count`).
- Visual: confirmed (desktop-notifications vs Main: app line reads "Messages from the app. Nothing is sent outside it.", no "N unread ·" prefix; all-read design shows "0 unread").

**NT-02**: wrong structure, medium
- Design: `.ep-pagehead .meta { display:flex; gap:8px; align-items:center; margin-top:4px; color:muted-foreground; font-size:13px }`: three spans with a `·` separator.
- App: PageHeader.tsx:17 has a single `<p className="mt-1 text-sm text-muted-foreground">` (14px), and the header takes a string only.
- Fix: PageHeader accepts a meta node (or parts) rendered as a 13px flex row with 8px gap.
- Visual: confirmed (app meta is one 14px run with no `·` separator; design is a 13px row of three spans).

**NT-03**: wrong style/token, low
- Design: `.ep-pagehead { align-items:flex-end; justify-content:space-between; gap:16px; min-height:64px }`.
- App: PageHeader.tsx:14 `flex items-start justify-between gap-4 pb-6` (no min-height, actions aligned to the top).
- Fix: use `items-end min-h-16`. Spacing comes from the content gap of 24px (`.ep-content` gap), not `pb-6`.
- Visual: confirmed (app "Mark all as read" sits at y≈32–68, top-aligned with the title; design button sits at y≈52–88, bottom-aligned with the meta line).

**NT-04**: missing element, medium
- Design: the "Mark all as read" button has a leading icon: `<button class="ep-btn ep-btn-outline"><svg class="ep-i" ...><path d="M18 6L7 17l-5-5M22 10l-7.5 7.5L13 16"></path></svg>Mark all as read</button>` (lucide CheckCheck, 16px).
- App: NotificationsPage.tsx:152-158 has no icon.
- Fix: add `<CheckCheck className="size-4" />` before the label.
- Visual: confirmed (no check-check icon before the label in any app shot).

**NT-05**: wrong style/token, low
- Design: `.ep-btn-outline { background:card; border-color:var(--input) /* #8b96a3 */; box-shadow:shadow-xs }`, `:hover { background: var(--accent) /* #e5ebf2 */ }`, and `.ep-btn` uses 36px height and weight 500.
- App: button.tsx:13 `outline: "border bg-card hover:bg-muted"`. The border is the generic border colour, not `--input`. There is no shadow, and hover uses muted instead of accent. index.css:22 `--input` is oklch(0.87…), much lighter than #8b96a3.
- Fix: outline variant becomes `border-input bg-card shadow-xs hover:bg-accent`, with the D00 token values (see NT-30).
- Visual: confirmed for the border (app outline border is a pale grey; design border is a visibly darker slate #8b96a3); shadow-xs and hover cannot be judged from stills.

### All states: filter row

**NT-06**: wrong structure, high
- Design: segmented control `<div class="ep-seg" role="group" aria-label="Filter notifications"><button aria-pressed="true">All</button><button aria-pressed="false">Unread <span class="num">(3)</span></button></div>`. `.ep-seg` has a muted background, a 1px border, padding 3px, gap 2px and radius 6px. Each button is 28px high, 13px, weight 500, transparent, in muted-foreground. The pressed button has a card background, shadow-xs, a 1px border outline and the foreground colour.
- App: NotificationsPage.tsx:161-174 has `role="tablist" aria-label="Filter"` with two separate full `Button`s (`variant` secondary/outline, 36px, `gap-2`) using `role="tab"` / `aria-selected`.
- Fix: build a SegmentedControl (role group, aria-pressed, `aria-label="Filter notifications"`) styled like `.ep-seg`. Update the tests that query `role="tab"`.
- Visual: corrected — the emphasis is inverted, not just restyled. In the app the selected filter is the filled grey `secondary` button and the unselected one is a white bordered `outline` button (desktop-notifications: "All" grey, "Unread (0)" white; state-notifications-unread-filter: the reverse). In the design the selected segment is the white raised one on a grey track, and the unselected one is plain muted text with no border (Main: "All" white; Notifications-unread: "Unread (3)" white). A user reading the app by the design's convention sees the wrong filter as active. The two app buttons are also separated by an 8px gap with no shared track. Severity stays high. Code: NotificationsPage.tsx:167.

**NT-07**: missing element, medium
- Design: in the same row, right-aligned (`.ep-row` with `justify-content: space-between`): `<span class="ep-small ep-muted">Newest first</span>` (13px, muted).
- App: not present (NotificationsPage.tsx:161).
- Fix: wrap the filter in a `flex justify-between` row with the "Newest first" caption.
- Visual: confirmed (no "Newest first" caption right of the filter in any app shot).

**NT-08**: wrong style/token, low
- Design: the unread count sits in `<span class="num">(3)</span>`, with tabular numerals.
- App: NotificationsPage.tsx:171 has a plain text node ` (n)`. Also, the count is hidden until the count query resolves.
- Fix: render the count in a `tabular-nums` span.
- Visual: confirmed (state-loading-notifications shows "Unread" with no count while the count loads; design always shows "(n)"). Tabular numerals not judgeable.

### State: All, mixed read and unread (Main.dc.html): list container

**NT-09**: wrong structure, high
- Design: the whole list is one card, `<section class="ep-card" aria-label="Notifications list"><ul class="ep-notes">…</ul><div class="ep-pager">…</div></section>`. Rows are separated by `border-bottom:1px solid var(--border)` (the last row has none). There is no gap between rows and no per-row border or background. `.ep-card` has radius 8px, a 1px border and shadow-sm.
- App: NotificationsPage.tsx:189 `<ul className="flex flex-col gap-3">` holds a stack of individually bordered rounded boxes (NotificationsPage.tsx:73 `flex items-start gap-3 rounded-md border p-4`). There is no enclosing card and no section label.
- Fix: one card section labelled "Notifications list" (the Unread filter uses "Unread notifications"), a divided list, and the pager inside the card.
- Visual: confirmed (state-notifications-rows-all vs Main: the app shows nine separately bordered, rounded boxes with a 12px gap and no enclosing card. The design is one card with hairline dividers and the pager inside).

**NT-10**: extra element, high
- Design: no row gets a highlight tint. Actionable kinds stand out only through the `kind act` icon tile (`--target-source-subtle` background, `--primary` icon).
- App: NotificationsPage.tsx:74 gives unread actionable rows `border-destructive/40 bg-destructive/5`, a red-tinted row (kinds.tsx `actionable: true` for dead-letter, unexpected error and limit reached).
- Fix: remove the row tint and `actionable`. Use the design kind tones (NT-14).
- Note: D03 checklist line 45 says "Actionable notifications (limit reached, new month) stand out from technical ones". The design meets this with the `act` tone. The spec does not ask for a red row, and it groups *new month* (not dead-letter or unexpected error) as actionable. No conflict.
- Visual: confirmed, and worse than described (state-notifications-rows-all, state-notifications-rows-unread): the unread "Limit price reached" row has a red border and pink fill. The design colours it with the calm primary `act` tile only. The red marks good news (the price target was hit) with the error colour. The read dead-letter and unexpected-error rows are untinted because the tint applies only while unread. Severity stays high.

### Notification row (all kinds)

**NT-11**: wrong structure, high
- Design: `.ep-note { display:grid; grid-template-columns:12px 32px 1fr auto; gap:12px; align-items:start; padding:16px 20px }`. The columns are: (1) unread dot, (2) kind tile, (3) title / message / link, (4) a right-aligned column with the time and, for unread rows only, a "Mark as read" button under it (`margin-top:4px`). Read rows put an empty `<span></span>` in column 1.
- App: NotificationsPage.tsx:72-120 is a flex row: kind icon, then a content column (dot inline before the title; message; a bottom line with time + "Open" link), then the "Mark as read" button on the right. The time sits under the message, bottom-left, not top-right.
- Fix: rebuild as a 4-column grid matching `.ep-note`. Move the time to column 4 above the button.
- Visual: confirmed (state-notifications-rows-all vs Main: in the app the time and "Open" sit on a line under the message at the left, and "Mark as read" is a top-right button beside the content. In the design the time is top-right with "Mark as read" under it, and the dot has its own column).

**NT-12**: wrong style/token, medium
- Design: unread dot `<span class="ep-dot" style="margin-top:12px" role="img" aria-label="Unread">` in its own 12px column. `.ep-dot`: 8×8, `background: var(--unread)` (#1e63a6).
- App: NotificationsPage.tsx:88 `size-2 rounded-full bg-primary`, inline beside the title. `--unread` does not exist in index.css, and `--primary` is a different, darker blue (design primary #1f3d63).
- Fix: add an `--unread` token and place the dot in column 1 with a 12px top margin.
- Visual: confirmed (the dot sits inline before the title in dark navy `--primary`. The design dot is a brighter #1e63a6 in its own left column).

**NT-13**: wrong style/token, medium
- Design: `.ep-note .kind { width:32px; height:32px; border-radius: var(--radius-md) /* 6px */; background: var(--muted); color: var(--muted-foreground) }`. The kind tile is a rounded square.
- App: NotificationsPage.tsx:81 `size-8 … rounded-full` (a circle).
- Fix: use `rounded-md`.
- Visual: confirmed (all app kind tiles are circles; the design tiles are 6px-rounded squares).

**NT-14**: wrong style/token, high (kind tones)
- Design (Main.dc.html class on `.kind`, values from bundle.css):
  - Limit price reached: `kind act` (bg `--target-source-subtle` #e9eef5, icon `--primary` #1f3d63)
  - New plan month: `kind act`
  - Valuation label changed: `kind` (neutral: bg `--muted`, icon `--muted-foreground`)
  - Price update failed: `kind warn` (bg `--status-warning-subtle` #fcf2df, icon `--status-warning-text` #8a5100)
  - Provider limit reached: `kind warn`
  - Background task failed after retries: `kind err` (bg `--status-error-subtle` #fdecea, icon `--status-error-text` #a11d14)
  - Unexpected error: `kind err`
- App: kinds.tsx:29-80 uses raw Tailwind palette tones. Limit reached is `bg-emerald-500/10 text-emerald-600` (should be act/primary). New plan month and valuation are `bg-sky-500/10 text-sky-600` (should be act and neutral). Warnings are `bg-amber-500/10 text-amber-600`. Errors are `bg-destructive/10 text-destructive`.
- Fix: three tones plus neutral, driven by D00 tokens (`--target-source-subtle`, `--status-warning-*`, `--status-error-*`, `--muted`). No palette colours.
- Visual: confirmed (state-notifications-rows-all: limit reached is green, label and plan month are sky blue, price failed and provider are amber, errors are red. The design has navy `act` tiles for limit and plan month, a neutral grey tile for label, warm amber for warnings and red for errors).

**NT-15**: wrong style/token, medium (kind icons)
- Design SVG paths (lucide equivalents):
  - Limit price reached: three concentric circles, `Target`
  - Valuation label changed: tag path `M20.59 13.41l-7.17 7.17…` + `M7 7h.01`, `Tag`
  - Price update failed and Provider limit reached: triangle `M10.29 3.86L1.82 18…` + `M12 9v4M12 17h.01`, `TriangleAlert`/`AlertTriangle`
  - Background task failed: circle + `M12 8v4M12 16h.01`, `CircleAlert`/`AlertCircle`
  - Unexpected error: octagon `M7.86 2h8.28L22 7.86…` + `!`, `OctagonAlert`
  - New plan month: calendar + check `M9 16l2 2 4-4`, `CalendarCheck`
- App kinds.tsx: dead-letter `OctagonAlert` (:28), unexpected error `AlertTriangle` (:35) (these two are swapped against the design), price update failed `RefreshCwOff` (:42), provider `CloudOff` (:49), valuation `Scale` (:56), plan month `CalendarDays` (:63). Only limit reached (`Target`, :70) matches.
- Fix: map icons as listed above.
- Visual: confirmed (zoomed state-notifications-rows-all: dead-letter renders an octagon-alert and unexpected error a triangle, swapped against the design. Price failed uses refresh-off, provider uses cloud-off, label uses scales and plan month uses a plain calendar grid. Only the target icon matches).

**NT-16**: wrong structure / wrong style, medium (title)
- Design: `<b>` title, `display:block`, body size 14px/20px, weight 500 when read and 600 when unread (`.ep-note[data-unread="true"] b`).
- App: NotificationsPage.tsx:90 `<h2 className="text-sm …">` gives 14px with the right weights, but it is an `h2` per row inside a flex line with the dot and occurrence count.
- Fix: plain block title element in column 3 (keep the weight switch). Do not use a heading per row.
- Visual: confirmed (unread titles semibold, read titles medium, as designed; the title shares a flex line with the dot). The heading semantics are not visible.

**NT-17**: wrong style/token, low (message)
- Design: `.ep-note p { margin:2px 0 6px; color:muted-foreground; font-size:13px; line-height:18px }`.
- App: NotificationsPage.tsx:97 `mt-1 text-sm text-muted-foreground` (14px/20px, 4px top, no bottom margin).
- Fix: use `mt-0.5 mb-1.5 text-[13px] leading-[18px]`.
- Visual: confirmed (app messages render at 14px in the same size as titles, so the title/message hierarchy is flatter than in the design, where messages are a smaller 13px).

**NT-18**: wrong copy, high (link label)
- Design: per-target labels `<a class="ep-small">Open withdrawal plan</a>`, `Open symbol`, `Open market data settings`.
- App: NotificationsPage.tsx:105 always says `Open`.
- Fix: label from the link screen: withdrawal_plan becomes "Open withdrawal plan", symbol becomes "Open symbol", wallet becomes "Open wallet", settings becomes "Open settings", and so on (add the label to `links.ts`).
- Visual: confirmed (every linked app row says "Open"; the design says "Open withdrawal plan", "Open symbol", "Open market data settings").

**NT-19**: wrong style/token, medium (link style)
- Design: anchor in its own line under the message, 13px/18px (`.ep-small`), colour `#1f3d63` (primary), browser-default underline, hover colour `#17212b` (helmet `a{color:#1f3d63}a:hover{color:#17212b}`).
- App: NotificationsPage.tsx:103 `font-medium text-primary underline-offset-4 hover:underline`, 12px (parent `text-xs`), with no underline at rest. It sits in the same line as the time.
- Fix: a 13px link, underlined at rest, with a foreground colour on hover, on its own line in column 3.
- Visual: confirmed (the app link is 12px semibold navy with no underline, inline after the time; the design link is 13px and underlined on its own line).

**NT-20**: wrong copy / wrong style, medium (timestamp)
- Design: `<div class="when" title="22 nov 2026, 11:04">2 h ago</div>`. Formats seen: `2 h ago`, `5 h ago`, `Yesterday`, `3 days ago`, `1 week ago`, `3 weeks ago`. `.when`: 12px, muted, `nowrap`. Each has a `title` tooltip with the absolute date-time ("d mmm yyyy, HH:MM").
- App: NotificationsPage.tsx:25-39 uses `Intl.RelativeTimeFormat("en",{numeric:"auto"})` with units day/hour/minute only. It produces "2 hours ago" (not "2 h ago"), "yesterday" in lowercase, and "7 days ago" or "21 days ago" (no week unit). NotificationsPage.tsx:99 `<time>` has no `title` tooltip.
- Fix: a formatter with abbreviated hours ("N h ago"), capitalised "Yesterday", "N days ago" under 7 days and weeks after that. Add the absolute `title` (and keep `dateTime`).
- Visual: confirmed (state-notifications-rows-all: "2 hours ago", "5 hours ago", lowercase "yesterday", "8 days ago" where the design would say "1 week ago"). The missing `title` tooltip cannot be seen in a still.

**NT-21**: wrong style/token, medium (Mark as read)
- Design: `<button class="ep-btn ep-btn-ghost ep-btn-sm" style="margin-top:4px">Mark as read</button>`: ghost (transparent, hover `--accent`), 32px high, 12px horizontal padding, 13px. It sits under the time in the right column.
- App: NotificationsPage.tsx:111-118 `Button variant="outline" className="h-8 px-3"` (bordered, 14px), vertically top-aligned beside the content. button.tsx:10-19 has no `ghost` variant and no `sm` size.
- Fix: add `ghost` and `sm` variants to button.tsx (D00 values) and use them here.
- Visual: confirmed (the app "Mark as read" is a bordered white 32px button, vertically top-aligned at the far right; the design uses a borderless ghost button under the time).

**NT-22**: extra element, low
- Design: no occurrence count anywhere in the row.
- App: NotificationsPage.tsx:93-95 shows `{occurrences} times` next to the title when there is more than one occurrence.
- Fix: owner decision. The design has no slot for it. Remove it, or fold it into the message or time if wanted. The D03 spec does not mention it.
- Visual: not visible (every seeded row has a single occurrence, so no "N times" label rendered).

### Row variants per kind

**NT-23**: missing element, high (error kinds: reference + copy)
- Design: Background task failed and Unexpected error put the reference in mono inside the message, `<span class="ep-mono">ref 01J9Z8K2QF</span>` (12px IBM Plex Mono), and instead of a link show `<button class="ep-btn ep-btn-link ep-btn-sm" style="padding:0;height:auto">Copy reference</button>`.
- App: no reference styling and no Copy button. The reference is plain text inside `message` (backend `adapters/inbound/events.py:84` "…Reference {short_reference}." and `application/commands/report_unhandled_error.py:45` "Reference {reference_id}."). button.tsx has no `link` variant.
- Fix: render the reference in mono with a "Copy reference" link-button (clipboard). Add a `link` button variant.
- **needs backend**: `NotificationView` has no reference field (`types.gen.ts:1322-1350`). Add `reference: string | null` to `NotificationView` (module `notifications`) so the frontend does not have to parse the message.
- Visual: confirmed (state-notifications-rows-all: "Background task failed" and "Unexpected error" show the reference as plain sans text inside the message, with no mono span and no "Copy reference" button; these rows have no action line at all).

**NT-24**: needs backend, high (warning kinds: link)
- Design: Price update failed and Provider limit reached both link `<a href="#market-data">Open market data settings</a>`.
- App/API: `LinkScreen = 'symbol' | 'symbols' | 'withdrawal_plan' | 'wallet' | 'import' | 'settings'` (types.gen.ts:985), with no market-data target. The backend gives provider_unavailable **no link** (`events.py:233-240`) and price_update_failed a symbol/symbols link (`events.py:114-115,220`).
- Fix: **needs backend** (module `notifications`). Both warning kinds should link to market data settings: add a `market_data_settings` link screen (or settings + section) and set it on both kinds. The frontend then maps it in `links.ts` to the settings route/section.
- Visual: confirmed (state-notifications-rows-all: the provider row ("Market data unavailable") has no link; the price-update-failed row has "Open" pointing at a symbol, not market data settings).

**NT-25**: wrong copy, medium (server-supplied titles)
- Design titles: "Price update failed", "Provider limit reached".
- App/API: backend `events.py:49` `PRICE_UPDATE_FAILED_TITLE = "Price update failed — using stored data"`, `events.py:50` `PROVIDER_UNAVAILABLE_TITLE = "Market data unavailable"`. The frontend renders `notification.title` verbatim (NotificationsPage.tsx:91).
- Fix: **needs backend** (module `notifications`). Change the two titles to the design copy. The other five titles already match (events.py:48,51-53, report_unhandled_error TITLE not re-checked; see the unverified list).
- Spec conflict: D03 line 21 lists "Price update failed, using stored data (03)" as a kind name. The design title is "Price update failed", with "(using stored data)" moved into the message ("Showing prices from 20 nov (using stored data).").
- Visual: not visible (the seeded titles were inserted by hand, so their wording is not evidence; they happen to equal the backend constants cited).

### Pagination

**NT-26**: wrong structure, high
- Design: inside the card, `<div class="ep-pager" style="border-top:1px solid var(--border); padding:12px 20px"><span>Showing 1–9 of 21</span><div class="ep-row"><button class="ep-btn ep-btn-outline ep-btn-sm" disabled>Newer</button><button class="ep-btn ep-btn-outline ep-btn-sm">Older</button></div></div>`. `.ep-pager` is a flex row, space-between, 13px, muted. In the Unread artboard: "Showing 1–3 of 3" with both buttons disabled.
- App: NotificationsPage.tsx:200-210 has a centred "Load more" outline button below the list (infinite append). There is no range text and no Newer/Older.
- Fix: page-based Newer/Older (keep a stack of cursors client-side for "Newer") with the pager row inside the card. Show it whenever the list has rows, with disabled states (Unread artboard: both disabled at 1–3 of 3). Hide it in the empty "You're all caught up" state.
- Visual: corrected — "Always show it" was too strong: the Notifications-all-read artboard shows the empty block in the card with no pager row, so the pager appears only when there are rows. The pager itself (Main, Notifications-unread) is confirmed in the design; the app side is now confirmed too (state-notifications-rows-all and -rows-unread: no range text, no Newer/Older, nothing under the rows; with 9 rows the 25-item page does not show "Load more" either).

**NT-27**: needs backend, medium
- Design: "Showing 1–9 of **21**" needs the total for the current filter.
- API: `CursorPage_NotificationView` has only `items` and `next_cursor` (types.gen.ts:478-487). The All total is not available. The Unread total is available through `/unread-count`.
- Fix: **needs backend** (module `notifications`). Add `total` to the list response (or a count endpoint per filter), or drop "of N" with owner approval.
- Visual: confirmed for the missing "Showing x–y of N" range (state-notifications-rows-all has no pager row; 9 rows fit the 25-item page, so even "Load more" is absent). The backend cause is not visible.

### State: Unread filter (Notifications-unread.dc.html)

Same row and pager findings as above. Specific to this state:

**NT-28**: wrong copy, low
- Design: `<section class="ep-card" aria-label="Unread notifications">`, pager "Showing 1–3 of 3" with Newer and Older both disabled.
- App: no section or label (NotificationsPage.tsx:189), and no pager (see NT-26).
- Fix: set the section aria-label per filter.
- Visual: confirmed for the missing pager (state-notifications-rows-unread vs Notifications-unread: the design shows "Showing 1–3 of 3" with both buttons disabled; the app shows nothing under the rows). The section aria-label is not visible.

### State: Unread filter, all read (Notifications-all-read.dc.html)

**NT-29**: missing state, high
- Design: inside the card, `<div class="ep-empty">` (centred column, gap 12px, padding 48px 24px) holds:
  - an icon tile `.ic` (40×40, radius 8px, muted background, muted-foreground check icon `M20 6L9 17l-5-5`)
  - `<h2 class="ep-h2">You're all caught up</h2>` (18px/28px, 600)
  - `<p>No unread notifications. Read ones are still under All.</p>` (muted, max-width 420px)
  - `<button class="ep-btn ep-btn-outline">Show all notifications</button>`, which switches to All

  The header shows "0 unread" and the "Mark all as read" button is disabled. The Unread segment shows "(0)".
- App: NotificationsPage.tsx:181-187 shows the same generic `Card` with `<p className="text-sm text-muted-foreground">No notifications</p>` for both filters. It has no icon, heading, explanation or "Show all notifications" action. The Mark-all disable is present and correct (NotificationsPage.tsx:154).
- Fix: when the Unread filter is empty, render the "You're all caught up" empty block with a button that sets the filter to All.
- Visual: confirmed (state-notifications-unread-filter vs Notifications-all-read: app shows a left-aligned "No notifications" line in a plain card; design shows the centred check tile, "You're all caught up", explanation and "Show all notifications" button). Reconfirmed by state-notifications-rows-all-read: after "Mark all as read" on the Unread filter, the app still shows only the "No notifications" line.

### State: empty, loading, error

- Empty (none yet) and Loading: canvas.json lists `Notifications-empty.dc.html` ("Notifications: empty (none yet)") and `Notifications-loading.dc.html` ("Notifications: loading"), but **neither file is published** in the artifact (the file listing has only Main, Notifications-unread and Notifications-all-read). I could not compare them. The current app: empty is NotificationsPage.tsx:181-187 "No notifications" in a Card (D03 line 28: `empty ("No notifications")`). Loading is NotificationsPage.tsx:48-56, three `h-16 rounded-md bg-muted animate-pulse` bars outside any card. The design system's skeleton is `.ep-skel` (bg `--skeleton` #e6eaef, radius 4px, 1.6s pulse to `--muted`, no animation under reduced motion). The app uses `bg-muted`, has no `--skeleton` token and does not respect reduced motion (low-confidence; no artboard).
- Error: no error artboard exists in the design. App: NotificationsPage.tsx:176-180 `<p role="alert" className="text-sm text-destructive">Could not load notifications.</p>`. Not comparable.

### Navigation unread badge (AppShell)

**NT-31**: wrong style/token, medium
- Design: `<span class="ep-count" aria-label="3 unread">3</span>`. `.ep-count`: inline-flex centred, `min-width:20px; height:20px; padding:0 6px; border-radius:9999px; background: var(--unread) /* #1e63a6 */; color:#fff; font-size:12px; font-weight:600; tabular-nums`, pushed right with `margin-left:auto`. The all-read artboard hides it.
- App: UnreadBadge.tsx:9 `rounded-full bg-primary px-2 py-0.5 text-xs font-semibold text-primary-foreground` (primary, not `--unread`; padding 8px, not 6px; no fixed 20px height or min-width; no tabular-nums). The sr text is "N unread notifications" (UnreadBadge.tsx:12) versus the design's `aria-label="3 unread"`. Hidden at 0, which matches.
- Fix: use `--unread` as the background, `h-5 min-w-5 px-1.5 tabular-nums`, inline-flex centred. The label wording is a minor difference.
- Note: the design nav item also has a bell icon (`ep-i` 16px) before "Notifications". The app nav (AppShell.tsx:26-35) has no icons. Shell-level, presumably covered by the shell audit.
- Visual: confirmed (rows-all and state-dashboard-with-notifications: the badge is a dark navy `--primary` pill with "3". The design badge is a brighter #1e63a6 circle. The exact 20px height and padding cannot be measured reliably). The nav bell icon is missing, as noted.

### Tokens used by this screen

**NT-30**: wrong style/token, high
- Design tokens.css: `--font-sans: "IBM Plex Sans"`, `--font-mono: "IBM Plex Mono"`, `--primary:#1f3d63`, `--input:#8b96a3`, `--accent:#e5ebf2`, `--unread:#1e63a6`, `--target-source-subtle:#e9eef5`, `--status-warning-subtle/-text`, `--status-error-subtle/-text`, `--skeleton:#e6eaef`, and body font-size 14px/20px.
- App index.css:11-57: font `"Inter"` (:54-56), oklch values that do not equal the D00 hex values (for example `--primary: oklch(0.42 0.09 240)` :26, `--input: oklch(0.87 …)` :22). `--unread`, `--accent`, `--target-source-subtle`, `--status-*-subtle/-text` and `--skeleton` are missing (only `--warning` and `--destructive` exist).
- Fix: replace with the D00 token set (hex as in tokens.css) and expose `--color-unread`, `--color-accent`, `--color-target-source-subtle`, `--color-status-*` and `--color-skeleton` in `@theme`. Load IBM Plex Sans/Mono. (Global; also affects the other slices.)
- Visual: confirmed (app renders in Inter, design in IBM Plex Sans: compare letterforms of "Notifications" and the nav; outline border colour differs as in NT-05). Missing tokens for row tones/unread not visible (no rows).

**NT-32**: wrong style/token, low
- Design: `.ep-card` radius `--radius-lg` (8px), no inner padding of its own (rows carry 16/20 padding).
- App: card.tsx:9 `rounded-xl … py-6 gap-4` (12px radius, 24px vertical padding).
- Fix: the notifications card uses 8px radius and no padding, or Card gets the D00 radius.
- Visual: confirmed (empty card in desktop-notifications has visibly rounder 12px corners and 24px inner padding; design card corners are 8px).

### Dark theme and phone width

- Dark theme: the design defines none (tokens.css has only `:root`; bundle.css has no dark rules). Nothing to compare. The app also has no dark values (index.css:4 only declares the variant).
- Phone width: no phone artboard. D03 says "desktop-only" (line 32). Nothing to compare.

### Found in the visual check

**NT-33V**: wrong spacing, low
- Design: the filter row and the list card are siblings in `.ep-content`, which has a 24px gap (Main and Notifications-unread: the filter bottom is at y≈148 and the card top at y≈173).
- App: NotificationsPage.tsx:161 `mb-4` gives 16px (desktop-notifications: the filter bottom is at y≈148 and the card top at y≈165).
- Fix: 24px between the filter row and the card. This falls out of NT-07's row wrapper if the page uses a `gap-6` content stack.
- Images: notifications--Main.png vs desktop-notifications.png.

**NT-34V**: wrong layout, low (shell-level)
- Design: the sidebar is 240px wide. Content starts 32px after it (x=272) and runs full width to a 32px right gutter (x=1408), so the list card is about 1136px wide at 1440.
- App: AppShell.tsx:17 `w-64` (256px sidebar) and AppShell.tsx:50 `mx-auto w-full max-w-6xl p-8`. Content starts at x=304 and ends at x=1392 (1088px), centred, with a 48px left offset.
- Fix: 240px sidebar, `p-8` with no `max-w-6xl` centring (or the D00 content max width, if one exists). This is shell-level and probably also in the shell audit, but it shifts every edge of this screen.
- Images: notifications--Main.png vs desktop-notifications.png.

**NT-35V**: missing state, low (empty, none yet)
- Design: the "none yet" artboard is unpublished. The screen's own empty pattern (Notifications-all-read) is `.ep-empty`: a centred icon tile, an h2, muted explanation text and an action, all inside the list card.
- App: NotificationsPage.tsx:181-187 shows a bare left-aligned 14px "No notifications" line in a generic Card, with no icon, heading or explanation (empty-notifications.png, desktop-notifications.png).
- Fix: render the All-filter empty state with the same `.ep-empty` block (bell or inbox tile, a heading, one explanatory line, no action needed). Copy needs owner input, because D03 line 28 fixes only "No notifications". Low confidence: the dedicated design artboard is missing.
- Images: notifications--Notifications-all-read.png (pattern) vs empty-notifications.png.

**NT-36V**: wrong state, low (Mark all while loading)
- Design: "Mark all as read" is disabled when there is nothing unread (all-read artboard: the button is shown at reduced opacity, icon included).
- App: NotificationsPage.tsx:154 disables only when `unreadCount.data?.count === 0`. While the count is loading (`data` undefined) the button is enabled at full strength (state-loading-notifications.png), and the Unread segment has no count (NT-08).
- Fix: disable while the count is unknown (`unreadCount.data?.count ?? 0) === 0`, or `!unreadCount.isSuccess`).
- Images: notifications--Notifications-all-read.png vs state-loading-notifications.png.

**NT-37V**: wrong structure, low (loading skeleton)
- Design: no loading artboard is published. The design-system skeleton is `.ep-skel` (bg `--skeleton` #e6eaef, radius 4px). Every list state puts content inside one `.ep-card`, so a skeleton would sit as row placeholders inside the card.
- App: NotificationsPage.tsx:48-56 renders three free-standing 64px `rounded-md bg-muted` bars with 12px gaps, outside any card, pulsing as a whole (state-loading-notifications.png). This confirms the earlier unnumbered low-confidence note.
- Fix: render the skeleton inside the list card as row-shaped placeholders (tile, two text lines, time) divided like rows, using `--skeleton` and respecting reduced motion.
- Images: notifications--Main.png (card and row structure) vs state-loading-notifications.png.

**NT-38V**: wrong style, low (nav item for this screen; shell-level)
- Design: the active "Notifications" nav item has a bell icon, a left primary indicator bar, primary-coloured semibold text and an accent background. Every nav item has a 16px icon. The sidebar foot holds "Search symbols" and "Log out" as icon rows.
- App: AppShell.tsx:29-30 renders text-only items. The active item gets only `bg-secondary text-secondary-foreground` (a pale fill, weight 500), with no indicator bar, no icon and no primary colour (desktop-notifications.png). The foot shows the account e-mail and a bordered "Log out" button.
- Fix: in the shell audit. Listed here because NT-31's note covered only the bell icon, and the screenshots show the active-state treatment differs too.
- Images: notifications--Main.png vs desktop-notifications.png.

**NT-39V**: wrong alignment, medium (title left edge jumps between unread and read rows)
- Design: the unread dot has its own 12px grid column, and read rows put an empty span there. So titles, messages and links start at the same x in every row (Main: all text at x≈361, whether read or unread).
- App: NotificationsPage.tsx:86-89 puts the dot inline in the title's flex line with `gap-2`. Unread titles start about 16px further right than their own message and time lines, and further right than read-row titles (state-notifications-rows-all: unread titles at x≈381, read titles and every message at x≈365). The left text edge looks ragged down the list.
- Fix: falls out of NT-11/NT-12. Give the dot a fixed column (empty for read rows) so the title, message and link share one left edge.
- Images: notifications--Main.png vs state-notifications-rows-all.png.

---

## Not verified

1. The `Notifications-empty.dc.html` and `Notifications-loading.dc.html` artboards: listed in canvas.json but not published in the artifact, so the empty and loading states could not be compared.
2. The error state: no design artboard.
3. The backend `TITLE` constant for unexpected error in `report_unhandled_error.py` was not read (the dead-letter, label, plan month and limit titles were checked in events.py:48-53 and match). The exact message copy for each kind was not compared, because design messages are sample data.
4. Whether design page size 9 is a requirement or only sample data (the API default `limit` is 25).
5. Rendered pixel output: originally source-only. Now partly checked against screenshots (see "Visual check"). Row-level findings were confirmed in round 2 with seeded rows; only NT-22 and NT-25 remain unverifiable from images.
