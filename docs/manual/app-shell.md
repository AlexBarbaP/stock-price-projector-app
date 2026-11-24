# App shell, Dashboard and Settings

After you log in you see the **app shell**: a menu on the left and the page on the right. It wraps every screen except [Login](log-in-and-out.md) and [Register](register-account.md). The layout is for a desktop browser (1280 to 1920 px wide). Every control shows a visible outline when you reach it with the keyboard.

## The menu

The menu lists six items: **Dashboard**, **Wallet**, **Withdrawal plan**, **Import**, **Notifications** and **Settings**. The page you are on is highlighted. Settings stays highlighted while you move between its sections.

- Wallet, Withdrawal plan and Import are not built yet. They carry a **Coming soon** badge, and opening one shows a page that says "This screen is coming soon." Each item loses its badge when its screen arrives. [Notifications](notifications.md) is built and has no badge.
- Below the menu you see the e-mail or username you are logged in with, and the **Log out** button.

## Logging out

**Log out** ends the session at once, clears everything the app had loaded and takes you to the Login screen. If your session had already expired, you still land on Login, without the "session expired" notice, because you chose to leave.

## Dashboard

The Dashboard is the page you land on after login. It is a grid of tiles, one per feature (for example the portfolio value, or the next withdrawal). A tile that is still loading shows a grey placeholder.

No tiles exist yet, so for now the Dashboard shows a first-run message, "Nothing to show yet", with links to **Import** (your transactions from DEGIRO or IBKR) and **Settings** (your yearly target). The message shows when no tile is registered, or when every tile reports that it has no data yet. Registering a tile does not hide it by itself. Each tile receives an `onHasData(hasData)` callback and calls it from an effect, with `true` once it shows real user data (for example, an unread badge reports `false` at 0 unread). A tile that has not reported yet counts as having data, so the message appears only after the tiles have reported. As soon as one tile reports data, the message goes away.

To add a tile, push `{id, order, title, component}` onto `dashboardTiles` and have the component call `onHasData` as described above.

At the foot of the Dashboard a small line shows the **system status**: whether the app's server answers.

## Settings

Settings has a list of sections on the left and the selected section on the right. The address records the choice (`/settings?section=account`), so a reload or a bookmark returns to the same section; an unknown section opens the first one. If no section exists, the page shows "No settings yet."

For now there is one section, **Account**. It holds the **Change password** form (see [Change your password](change-password.md)); other account settings are not built yet. When a setting is saved, a "Settings saved" message appears at the bottom right; close it with its x button.
