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

The Dashboard is the page you land on after login. Under the title "Dashboard" and the line "What to do this month, at a glance." it shows a 12-column grid of five tiles, one per feature. The page header has a **Search symbols** button that opens the [Symbols page](symbols.md); there is no Symbols tile and no System status line.

Grid, in order: a first row of three tiles of four columns each (**Portfolio value**, **Yearly progress**, **Unread notifications**), then **This month's plan** (seven columns) beside **Valuation labels** (five columns). All figures come from the server.

When opening the Dashboard, the quotes are refreshed once for the whole page (the server skips providers asked too recently). The result decides the stale marks below. If a Symbol you hold today could not be refreshed, a warning at the top reads "Market data unavailable: Values and labels use prices from <date and time>. They update when the provider is back." It adds "this month's plan" (so it reads "Values, labels and this month's plan use prices ...") only when the plan's own prices are stale; the plan has its own stale rule. A failed refresh request alone does not make anything stale.

**Portfolio value**:

- The total value of your holdings, with a "Prices as of 21 nov, 18:35" badge (it turns into an amber "Stale: prices from 20 nov" badge when the page is stale).
- Under it the **unrealized** gain as a signed euro amount and a signed percent (a dash when it cannot be worked out), coloured by sign. If some Symbols have no price yet it adds "This total does not include Symbols without a price." in the warning colour.
- A foot with the ETF count ("3 ETFs", "1 ETF"), which is `held_count` from the holdings response (see [Holdings](holdings.md)), and a **View wallet** link to the [Wallet](wallet.md).
- With no holdings it shows a muted amount and "No holdings yet."

**Yearly progress**:

- The year, "€ X of € Y" (withdrawn so far of the yearly target) and a progress bar ("Withdrawn this year"). The bar has a hatched segment after the filled part for the projected progress up to the year-end; it is left out when the plan reports none.
- Under the bar "Withdrawn N%" and "Projected year-end" with its amount.
- A foot: "€ Z below target by year-end. The target is soft; no catch-up.", or "No shortfall: the projection reaches the target by year-end." when the shortfall is zero.
- Without a yearly target it says "No yearly target set" with a **Set your yearly target** link to Settings, Withdrawal section.
- It reads the same plan as the [Withdrawal plan screen](withdrawal.md#the-withdrawal-plan-screen).

**This month's plan**:

- The title carries the plan month ("This month's plan · nov 2026") and an **Open withdrawal plan** link. The **Suggested amount** is what is still to sell this month, shown as "≈ € X"; it goes down as you record sales. When the prices are stale, a stale mark with the price date sits beside it.
- Each suggested sale is a line "Sell N shares of <ETF name>" ("1 share" for one), then "at limit P · ≈ € A", and a **Record sale** button (its accessible name is "Record sale of <ETF name>"). The first sale has a filled (primary) button with a check icon; the others are outline buttons. The button opens the same sell sheet as the plan screen, prefilled with the ETF, the shares, the limit price and today's date (see [Record a suggested sale](withdrawal.md#record-a-suggested-sale)). The tile shows no status line. After saving, the same "Sale recorded. Plan updated." toast as on the plan screen appears (or "Sale recorded. The plan will update shortly."), with a **View in wallet** link, and the plan refreshes on the Dashboard, the plan screen and the plan history, and Portfolio value and the ETF count refresh too.
- When no sale is suggested it shows **Nothing to sell this month** and the reason sentence (the table under [Nothing to sell this month](withdrawal.md#nothing-to-sell-this-month)); the amount shows a dash.
- With no plan for the current month it says "No plan for this month."; with no yearly target or no holdings it says "A plan appears once you hold ETFs and have set a yearly target."
- The notice "Estimates based on historical prices, not investment advice." appears here and only here, at the foot of the tile.

**Valuation labels**:

- Titled with "Score −100 to +100". One row per added Symbol that has a Valuation label: the Symbol's name (a link to its page) and its label as a coloured badge with its score (Overpriced, On price or Underpriced; the text always names the label). See [Label board](valuation.md#label-board).
- A Symbol without a score is not listed, so there may be fewer rows than added Symbols. At most 100 rows (one request).
- Footnote: "For a 1-month sell window (1Y analysis period). Open an ETF for its targets and models." The period is quoted only when all labels of the whole board share it, and the oldest label's last price date also covers the whole board; both come from the API (`shared_period`, `oldest_last_price_date`), not from the rows on screen. When the page is stale the footnote starts "Based on closes up to <date>." (the oldest label's last price date) and drops the "Open an ETF" sentence.
- With no rows it says "Each ETF you hold gets a label: overpriced, on price or underpriced."

**Unread notifications**:

- A count pill on the title row (the API total, "99+" above 99) and the latest three unread notifications, each with a dot, a bold title, the message and its age. The rows are plain text; the [Notifications](notifications.md) screen has the links. An **All notifications** link opens it.
- At 0 unread it says "No notifications" and "Limit prices reached, label changes and failed updates show up here."

**First run**: when the holdings have no rows, a card "No transactions yet" shows above the tiles with **Import from DEGIRO or IBKR** and **Add a transaction** (opens the Wallet). The tiles still render below with their own empty states.

**Loading**: each tile shows a skeleton of its own shape ("Loading <title>") and the grid is marked busy until all have loaded.

**Errors**: if a tile fails to load, its card keeps the title and shows "<title> could not be loaded." with a small **Retry** button; the rest of the Dashboard keeps working. Leaving the Dashboard and coming back also retries it.

To add a tile, push `{id, order, span, title, component, skeleton}` onto `dashboardTiles`. The component draws its own card with `DashboardCard`.

## Settings

Settings has a list of sections on the left and the selected section on the right. The address records the choice (`/settings?section=account`), so a reload or a bookmark returns to the same section; an unknown section opens the first one. If no section exists, the page shows "No settings yet."

The sections include **Account** and **Market data**. **Account** holds the **Change password** form (see [Change your password](change-password.md)); other account settings are not built yet. **Market data** holds the quote refresh interval and the daily job time (see [Market data settings](market-data-settings.md)). **Valuation** holds the Target source, weights, Label thresholds, suggested-period rule and model parameters (see [Valuation settings screen](valuation.md#valuation-settings-screen)); the Taxation (Box 3) section is described in [Box 3](box3.md). **Withdrawal** holds the yearly target, the dividends toggle and the multipliers by portfolio label (see [Withdrawal settings](withdrawal.md#withdrawal-settings)). Every section is one card with a title and a description, grey rows while it loads and an alert inside the card if it cannot be loaded. When a setting is saved or reset, a "Settings saved" toast appears at the bottom right ("Valuation settings are in effect.", and likewise for Withdrawal, Market data and Box 3) with a **Close** button; the Account section shows "Password changed" instead.

### Number input in Settings

Every number field in Settings (Withdrawal, Taxation (Box 3) and Valuation), and in the Wallet's add/edit transaction sheet and the record-sale sheet (shares, price, fees and amount), reads numbers the Dutch way. The transaction sheets prefill values in the same form ("61,23" for 61.23):

- The comma is the decimal separator: "1,5" is 1.5.
- Dots are thousands separators when they group digits in threes: "12.000" is twelve thousand, and "1.234.567,89" is 1234567.89. When a comma is present, any dot that is not a valid thousands group is refused.
- Without a comma, one dot that is not a valid thousands group is read as a decimal point ("1.5" is 1.5, "0.25" is 0.25). "1.500" is a thousands group and reads as 1500, so type "1,500" or "1,5" for a decimal. A leading zero makes it a decimal, not a thousands group: "0.125" is 0.125. Beware when typing share quantities: "1.500" shares is 1500.
- A leading minus sign is kept; the field's own range check decides whether a negative value is allowed. Spaces around the text are ignored.
- Anything else ("abc", "1.23.4", "1,2,3", an empty field where a number is needed) is refused with a message under the field, and nothing is saved.
