# Notifications

The **Notifications** screen (menu: Notifications) lists the messages the app raises for you. Nothing is sent outside the app: no e-mail, no push. You only see a message here when you open the screen.

## The list

Notifications are listed newest first. Each one shows:

- **A kind tile**: a small rounded square with an icon for its kind. Red tiles mark kinds that need your attention (the two below), amber tiles are warnings, blue tiles are things to act on (New plan month, Limit price reached) and grey is neutral (Valuation label changed and any other kind).
  - **Background task failed**: a background step gave up after retrying. It has no link; the title and message say what failed.
  - **Unexpected error**: the app hit a fault it did not expect. The message holds a reference ID you can quote when reporting it. The API also returns it as a separate `reference` field on the notification (null for other kinds), as does the dead-letter "Background task failed" one.
  - **Price update failed** (amber tile, a warning triangle): a price update could not finish, so the app keeps using the stored prices. The message gives the reason (provider unreachable, provider error, no price history for the Symbol, or a refusal: "The daily request budget for market data is used up." and "The market data provider keeps failing, so calls are paused."), names the affected Symbols (up to five, then "and N more") and, when known, the date of the stored data. When that date is not known (for example a Backfill failure), it names the date the update failed instead ("The update failed on 2026-11-25", Amsterdam time). A Symbol you have since removed is counted, not named: "N removed Symbol(s)". **Open market data settings** always goes to Settings, Market data section ([Market data settings](market-data-settings.md); the `market_data_settings` link screen), whichever Symbols failed, including for a failed Backfill.
  - **Provider limit reached** (amber tile; the list label reads "Provider unavailable"): market data calls are paused, either because the provider keeps failing or because the daily request budget is used up. The message says which, and until when (Europe/Amsterdam time, shown as "(Amsterdam time)") the app will wait before retrying. **Open market data settings** goes to Settings, Market data section. See [Market data settings](market-data-settings.md).
  - **Valuation label changed** (grey tile, a tag icon): a Symbol's valuation label moved. See "Label change alert" below.
  - **New plan month** (blue tile, a calendar icon): a new Plan month started. See "New plan month alert" below.
  - **Limit price reached** (blue tile, a target icon): a Symbol closed at or above this month's limit price. See "Limit price alert" below.
  - Any other kind shows a plain bell icon.
- **A frame** while the notification is unread: a green bar and tint on a Limit price reached notification, a red one on the two error kinds (Background task failed, Unexpected error), none on the others. A read notification has no frame.
- **A blue dot** in the left column and a bold title while the notification is unread. A read one has no dot and a normal-weight title.
- **A count such as "3 times"** under the time, when the same fault happened again within an hour. Repeats of one fault add to this count instead of adding new rows.
- **The message**, and in the right column **how long ago** it was raised (hover for the full date and time): "just now", "10 min ago", "2 h ago", "Yesterday", "3 days ago", "2 weeks ago", and the date (day, month and year) after four weeks.
- **A link** to the related screen, when there is one, labelled for its target: "Open symbol", "Open symbols", "Open withdrawal plan", "Open wallet", "Open import", "Open settings" or "Open market data settings". A notification with no related screen, or one whose screen is not built yet, shows no link.
- **Copy reference**, on notifications that carry a reference ID. It copies the ID to the clipboard and the button reads "Copied" for two seconds. The ID is set in a monospace font inside the message.
- **Mark as read**, under the time, on unread notifications only.

## Label change alert

After each daily price update, and after each change to the Valuation settings, the app recalculates every Symbol's valuation label (overpriced, on price, underpriced; see [valuation](valuation.md#label-board)). When a Symbol's label differs from the last one you were told about (the Announced label), a **Valuation label changed** notification appears, for example "Example ETF: on price → overpriced (score +41)." It links to that Symbol's screen.

- It fires for every added Symbol, held or not.
- It compares with the last announced label, not with yesterday: a label that goes A to B to A between two updates raises nothing, and A to B to C raises one A to C change.
- A score moving inside the same label raises nothing.
- The first label a Symbol ever gets is stored silently. After that, a Symbol with a gap of no score keeps its announced label, so a label that comes back is compared with it.
- Only the latest trading day announces; a late or repeated update for an older day changes nothing.
- Every announced change notifies, even several on one price date (for example while you try different Label thresholds). Delivering the same update twice never adds a duplicate.
- A settings change that moves a label raises its notification at once, not at the next daily update.

## New plan month alert

When the first daily price update of a new calendar month has recalculated your Withdrawal plan, a **New plan month** notification appears (blue, a calendar icon, no attention colour), for example "December 2026 plan is ready: sell ≈ €1,250.00." It links to the Withdrawal plan. The month is always written as its English name, whatever the language of the machine the app runs on.

- It fires only when you have a Yearly target for the year; without one there is no plan and no notification. After you set the target, the next daily update announces the current month.
- If the month has nothing to sell (for example the target is reached or no ETF is eligible) the text reads "December 2026 plan is ready: nothing to sell this month."
- It is not repeated: later days in the same month, a Valuation settings change and a repeated update add nothing. After a gap of several days, you get one notification for the latest month.

## Limit price alert

When a Symbol that the current month's Withdrawal plan suggests selling closes at or above its limit price, a **Limit price reached** notification appears, for example "Example ETF closed at €98.60, above this month's limit €98.50." It links to the Withdrawal plan. The limit price is the one shown on the suggested sale (see [withdrawal](withdrawal.md#suggested-sales)).

- It compares the latest trading day's closing price with the limit. A close equal to the limit counts.
- It checks the latest day only, after the daily price update. When the app catches up after missing days, an earlier day that closed above the limit raises nothing; only the latest day counts.
- It is raised once per Symbol per plan month. Later days that close above the limit add nothing. If the limit changes within the month (for example after you record a sale or change the target), you are not alerted again for that Symbol, even if it later closes above the new limit.
- A price that touches the limit during the day but closes below it is missed: the app looks at closes, not intraday prices.
- A Symbol with no suggested sale this month, or no close for the latest day, raises nothing.

## Filter, counts and paging

- **All / Unread** is a segmented control above the list; it switches the list, and "Newest first" sits beside it. The header also shows "N unread" once the count is known. The Unread tab shows how many unread notifications exist, such as "Unread (4)". That number counts every unread notification, not only the ones loaded.
- The list loads in pages. When more exist, **Load more** appears at the bottom of the card, under a divider (it reads "Loading…" while it works); it fetches the next, older page.
- **Mark as read** marks one notification read. The list and the Unread count update at once. Marking one already read changes nothing. Under Unread, the notification leaves the list.
- **Mark all as read** (top right) marks every unread notification read, including ones on pages you have not loaded. It is disabled while the unread count is loading and when there is nothing unread. If the count cannot be loaded, it is usable again.

## Unread badge and Dashboard tile

- The **Notifications** menu item shows a badge with the unread count. It is hidden at 0 and reads "99+" above 99. Screen readers hear it as, for example, "1 unread notification". It refreshes when you return to the window and every 60 seconds, and updates at once after Mark as read or Mark all as read.
- The Dashboard has an **Unread notifications** tile: the count as a pill, the latest three unread (title, message and age, plain text; the Notifications screen has the links) and an **All notifications** link. See [App shell](app-shell.md).

## Empty and loading states

- While the list loads you see three grey placeholder rows inside the card.
- With no notifications, the card shows **No notifications** and "Messages from the app appear here."
- Under Unread with everything read, the card shows **You're all caught up** and "No unread notifications. Read ones are still under All."; the Unread count reads (0) and Mark all as read is disabled.
- If the list cannot be loaded, a red alert says "Could not load notifications."

Marking a notification read never deletes it: switch back to All to see it.
