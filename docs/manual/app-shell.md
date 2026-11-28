# App shell, Dashboard and Settings

After you log in you see the **app shell**: a menu on the left and the page on the right. It wraps every screen except [Login](log-in-and-out.md) and [Register](register-account.md). The layout is for a desktop browser (1280 to 1920 px wide). The menu is a 240 px sidebar; the page sits in a content column that grows with the window up to 1440 px and is centred beyond that. The browser tab shows a small navy icon with a white slanted "L" (the favicon) and the title "Stock Price Projector". Every control shows a visible outline when you reach it with the keyboard.

## The menu

The sidebar starts with the app icon and the name, "Stock Price Projector". Under it the menu lists six items: **Dashboard**, **Wallet**, **Withdrawal plan**, **Import**, **Notifications** and **Settings**. Every entry has an icon before its label.

The entry for the page you are on is highlighted (filled, bold, with a bar at its left edge) and announced as the current page. An entry stays highlighted on the pages below it: Settings while you move between its sections, **Wallet** on the [Box 3](box3.md) view, and **Search symbols** on a Symbol's page. Dashboard is highlighted only on the Dashboard itself.

- [Withdrawal plan](withdrawal.md#the-withdrawal-plan-screen), [Wallet](wallet.md) and [Import](import.md) are built and have no badge. [Notifications](notifications.md) is built and has no "Coming soon" badge. Instead it can show an **unread badge**: a small round number with the count of unread notifications. It is hidden at 0, reads "99+" above 99, refreshes when you return to the browser window and every 60 seconds, and updates at once after you mark notifications read.
- At the foot of the sidebar a group holds **Search symbols** (a link to the [Symbols page](symbols.md)), the e-mail or username you are logged in with (shown in one line, cut short when long; hover it to see the whole value) and **Log out**, which looks like a menu row with an icon.

## Logging out

**Log out**, the last row of the sidebar, ends the session at once, clears everything the app had loaded and takes you to the Login screen. If your session had already expired, you still land on Login, without the "session expired" notice, because you chose to leave.

## Dashboard

The Dashboard is the page you land on after login. It is a grid of tiles, one per feature (for example the portfolio value, or the next withdrawal). A tile that is still loading shows a grey placeholder.

Six tiles exist so far, in this order: **Portfolio value**, **Yearly progress**, **This month's plan**, **Valuation labels**, **Unread notifications** and **Symbols**. The **Symbols** tile says "Find an ETF listing and add it to track its prices." and has a **Search symbols** link to the [Symbols page](symbols.md). It always reports no data, so it never hides the first-run message below. The Symbols page is also reachable from **Search symbols** in the sidebar.

**Portfolio value**:

- It shows the total value of your holdings, the **Unrealized** gain in euros and in percent, each with a + or − sign (a dash when it cannot be worked out), a "Prices as of 21 nov, 18:35" badge for the oldest price used (it turns into a "Stale: prices from 20 nov" warning when the price of a Symbol you hold today could not be refreshed (a failed refresh for a Symbol you already sold does not count; the Performance badge and Holdings badge follow the same rule), and a failed refresh request alone does not make it stale), and an **Open Wallet** link to the [Wallet](wallet.md).
- If some Symbols have no price yet, it adds "This total does not include Symbols without a price."
- With no holdings (including a ledger that holds only fees) it says "No holdings yet." with no links, and reports that it has no data. The Import and Add links live once, on the first-run card below.
- Opening the Dashboard refreshes the quotes once (the server skips providers asked too recently) and then reloads the tile. All figures come from the server.

**Yearly progress**:

- It shows "Withdrawn € X of € Y" (the plan screen's line, which adds the year; what you have withdrawn so far and the yearly target), a progress bar ("Progress towards the yearly target") and "Projected year-end" with its amount. The bar uses the progress the plan reports and is hidden when the plan gives none. Every figure comes from the server.
- It reads the same plan as the [Withdrawal plan screen](withdrawal.md#the-withdrawal-plan-screen).

**This month's plan**:

- It shows this month's suggested amount, then "Withdrawn X, still to sell Y".
- Each suggested sale is a line with the ETF's name, "N shares, limit P (≈ € A)" (the limit price and the approximate proceeds; the same wording as on the plan screen) and a **Record sale of <ETF name>** button. The button opens the same sell sheet as the plan screen, prefilled with the ETF, the shares, the limit price and today's date (see [Record a suggested sale](withdrawal.md#record-a-suggested-sale)). After saving, a status line reads "Sale recorded. Plan updated." or "Sale recorded. The plan will update shortly.", and the plan refreshes on the Dashboard, the plan screen and the plan history.
- When no sale is suggested it shows **Nothing to sell this month** and the reason sentence (the table under [Nothing to sell this month](withdrawal.md#nothing-to-sell-this-month)).
- With no plan for the current month it says "No plan for this month."

**No yearly target**: both plan tiles show a **Set your yearly target** link to Settings, Withdrawal section, followed by "to get a plan." Without a target (or a plan) a plan tile reports that it has no data, so the first-run message below can still show. Both tiles end with the notice "Estimates based on historical prices, not investment advice."

**Valuation labels**:

- One row per Symbol that has a Valuation label: the Symbol's name, its label as a coloured badge (Overpriced, On price or Underpriced; the text always names the label) and its Valuation score. The row is a link to that Symbol's page. See [Label board](valuation.md#label-board).
- A Symbol without a score is not listed, so there may be fewer rows than added Symbols.
- It shows at most 100 rows (one request, the first page of the board).
- Under the rows it shows the notice "Estimates based on historical prices, not investment advice."
- With no rows it says "No valuation labels yet." and reports that it has no data.

**Unread notifications**:

- It shows the number of unread notifications (for example "3 unread"), the titles of the latest three unread ones, and an **All notifications** link to the [Notifications](notifications.md) screen. A title is a link to the related screen when the notification has one, plain text otherwise.
- At 0 unread it says "No unread notifications".

The first-run message, "Nothing to show yet", with links to **Import** (your transactions from DEGIRO or IBKR), **Add a transaction** (opens the Wallet) and **Settings** (your yearly target), shows when no tile is registered, or when every tile reports that it has no data yet. Registering a tile does not hide it by itself. Each tile receives an `onHasData(hasData)` callback and calls it from an effect, with `true` once it shows real user data (the unread tile reports `false` at 0 unread). A tile that has not reported yet counts as having data, so the message appears only after the tiles have reported. As soon as one tile reports data, the message goes away. So with 0 unread, you see the tile saying "No unread notifications" and the first-run message together.

If a tile fails to load, it shows "<title> could not be loaded." with a **Retry** button, and the rest of the Dashboard keeps working. Retry loads the tile again. Leaving the Dashboard and coming back also retries it. A tile that fails before it has reported counts as having data, so the first-run message does not appear because of an error.

To add a tile, push `{id, order, title, component}` onto `dashboardTiles` and have the component call `onHasData` as described above.

At the foot of the Dashboard a small line shows the **system status**: whether the app's server answers.

## Settings

Settings has a list of sections on the left and the selected section on the right. The address records the choice (`/settings?section=account`), so a reload or a bookmark returns to the same section; an unknown section opens the first one. If no section exists, the page shows "No settings yet."

The sections include **Account** and **Market data**. **Account** holds the **Change password** form (see [Change your password](change-password.md)); other account settings are not built yet. **Market data** holds the quote refresh interval and the daily job time (see [Market data settings](market-data-settings.md)). **Valuation** holds the Target source, weights, Label thresholds, suggested-period rule and model parameters (see [Valuation settings screen](valuation.md#valuation-settings-screen)); the Taxation (Box 3) section is described in [Box 3](box3.md). **Withdrawal** holds the yearly target, the dividends toggle and the multipliers by portfolio label (see [Withdrawal settings](withdrawal.md#withdrawal-settings)). When a setting is saved, a "Settings saved" message appears at the bottom right; close it with its x button.

### Number input in Settings

Every number field in Settings (Withdrawal, Taxation (Box 3) and Valuation), and in the Wallet's add/edit transaction sheet and the record-sale sheet (shares, price, fees and amount), reads numbers the Dutch way. The transaction sheets prefill values in the same form ("61,23" for 61.23):

- The comma is the decimal separator: "1,5" is 1.5.
- Dots are thousands separators when they group digits in threes: "12.000" is twelve thousand, and "1.234.567,89" is 1234567.89. When a comma is present, any dot that is not a valid thousands group is refused.
- Without a comma, one dot that is not a valid thousands group is read as a decimal point ("1.5" is 1.5, "0.25" is 0.25). "1.500" is a thousands group and reads as 1500, so type "1,500" or "1,5" for a decimal. A leading zero makes it a decimal, not a thousands group: "0.125" is 0.125. Beware when typing share quantities: "1.500" shares is 1500.
- A leading minus sign is kept; the field's own range check decides whether a negative value is allowed. Spaces around the text are ignored.
- Anything else ("abc", "1.23.4", "1,2,3", an empty field where a number is needed) is refused with a message under the field, and nothing is saved.
