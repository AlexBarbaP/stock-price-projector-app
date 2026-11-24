# Code area to manual page map

When code in an area changes in a user-visible way, update the listed page. "TBD by spec NN" means the owning spec creates the page and fills in the path.

| Code area | Manual page |
| --- | --- |
| `identity` module (`app/identity`), Register screen (`src/features/auth`) | [register-account](register-account.md) |
| Login screen (`src/features/auth`) | TBD by spec 01 (ticket 02) |
| `src/features/shell` (`AppShell`, `PageHeader`, `PlaceholderPage`, `nav.ts`, `paths.ts`), log-out button | [app-shell](app-shell.md): "The menu", "Logging out". To add a nav item or flip one to `ready`: add the path to `AppPath` in `paths.ts`, edit `navItems` in `nav.ts` and add the route in `src/router.tsx`; coming-soon items share `PlaceholderPage` |
| `src/features/dashboard` (`DashboardPage`, `tiles.ts`), system status at its foot | [app-shell](app-shell.md): "Dashboard". To add a tile: push `{id, order, title, component}` onto `dashboardTiles` (the component may suspend); spec 06 and 12 extend the page. Each tile component gets `onHasData(hasData)` (stable callback, call it from an effect; `true` only for real user data). The first-run state shows when no tile is registered or every tile reported `false`; a tile that has not reported counts as having data (ADR 0021 update). Each tile renders inside a per-tile error boundary (`QueryErrorResetBoundary`, "<title> could not be loaded." with Retry, retry on remount) so one failing tile leaves the rest working |
| `src/features/settings` (`SettingsPage`, `sections.ts`, `SettingsSaved`), `src/components/FormField.tsx` (shared form field, moved from `features/auth`) | [app-shell](app-shell.md): "Settings". To add a section: push `{id, title, order, component}` onto `settingsSections`; it opens at `?section=<id>`. Use `FormField` and `SettingsSaved` for forms. See [ADR 0021](../adr/0021-registries-extend-shell-dashboard-settings.md) |
| `notifications` queries (`ListNotifications`, `UnreadCount`, `NotificationReader`), commands (`MarkRead`, `MarkAllRead`), HTTP router (`GET /notifications`, `GET /notifications/unread-count`, `POST /notifications/{id}/read`, `POST /notifications/read-all`) in `app/notifications` | [notifications](notifications.md): "The list", "Filter, counts and paging". `MarkAllRead` is a set-based exception, see [ADR 0026](../adr/0026-mark-all-notifications-read-in-one-update.md) |
| `src/features/notifications` (`NotificationsPage`, `kinds.tsx`, `links.ts`, `unread.ts`, `UnreadBadge.tsx`, `UnreadNotificationsTile.tsx`) | [notifications](notifications.md), [app-shell](app-shell.md). `unread.ts` holds the one shared unread-count query (`unreadCountOptions`: refetch on focus and every 60 s; mark-read invalidates it) used by the badge, the tile and the screen. `UnreadBadge` sits on the Notifications menu item (hidden at 0, "99+" cap). `UnreadNotificationsTile` is the first real dashboard tile (registered in `dashboard/tiles.ts`) and the example of the `onHasData` contract (reports `count > 0`). To add a kind: add it to `kinds` in `kinds.tsx` (icon, tone, actionable); to add a link target: add the screen to `screenRoutes` in `links.ts` |
| `marketdata` symbol registry (`app/marketdata`): domain `Symbol`, `BackfillState`, `Listing`; commands `AddSymbol`, `RemoveSymbol`; queries `ListSymbols`, `GetSymbol`, `SearchSymbols`; ports `MarketDataProvider`, `SymbolRepository`, `SymbolReader` (also `symbol_ids_of_listings`); adapters `SqlSymbolRepository`, `SqlSymbolReader`, HTTP router (`POST/GET /symbols`, `GET /symbols/search`, `GET/DELETE /symbols/{id}`); migration `0002_create_symbol`; price history: command `BackfillPriceHistory` (stepwise via `BackfillUnits`), query `GetPriceSeries`, ports `PriceStore`, `BackfillUnits`, adapters `SqlPriceStore`, `SqlBackfillUnits`, `GET /symbols/{id}/prices`, migration `0003_create_price_daily`; events `SymbolAdded`, `SymbolRemoved`, `PricesUpdated`, `PriceUpdateFailed`; published `MarketdataApi` | [symbols](symbols.md) (backfill is not scheduled yet: task 13). UI is ticket 10 |
| `marketdata` quotes | TBD by spec 03 (later tickets) |
| `portfolio` module, Wallet screen, transactions | TBD by spec 04 |
| `portfolio` module, Import screen | TBD by spec 05 |
| `identity` sessions (`LogIn`, `LogOut`, `AuthenticateSession`), `/auth/login`, `/auth/logout`, `/auth/session`, Login screen | [log-in-and-out](log-in-and-out.md) |
| `require_session`, `api_v1_router`, `PUBLIC_OPERATIONS`, frontend route guard and 401 handler (`src/features/auth/session.ts`, `src/router.tsx`) | [log-in-and-out](log-in-and-out.md): "Every page needs a session" section |
| `identity` `ChangePassword`, `Account.change_password`, `SessionRepository.delete_all_except`, `PUT /auth/password`, `AccountSection` (`src/features/settings`), `src/lib/problem.ts` | [change-password](change-password.md); [app-shell](app-shell.md): "Settings" |
| `frontend/e2e/` (Playwright journeys, `support/auth.ts` `ensureLoggedIn`) | [e2e-journeys](e2e-journeys.md): journey 1 and how expiry is simulated. Each journey file calls `ensureLoggedIn` first |
| `portfolio` module, performance chart | TBD by spec 06 |
| `taxation` module, Box 3 estimate | TBD by spec 07 |
| `valuation` module, Symbol screen, models, valuation settings | TBD by spec 08 |
| `platform/errors.py` (`ErrorReporter`, held on `app.state.error_reporter`; jobs get it passed to `reporting_unhandled_errors`), 500 problems with `reference_id`, "Unexpected error" notifications | [unexpected-errors](unexpected-errors.md) |
| Accuracy check | TBD by spec 09 |
| `withdrawal` module, Withdrawal plan screen | TBD by spec 10 |
| Baseline comparison, longevity projection | TBD by spec 11 |
| Daily job and alerts | TBD by spec 12 |
| Deployment and hardening | TBD by spec 99 |
| `make` targets, backups, running the stack | [README](README.md): "Running the app" and "Backups" sections |
| `scripts/task_stack.py`, `make task-up` / `task-down` / `task-list` / `task-clean` | [README](README.md): "Task worktrees" section |
| `scripts/merge_queue.py`, `make queue` / `queue-status`, `.backlog/landing.log`, `.backlog/parked/` | [README](README.md): "Merge queue" section |
| `.claude/hooks/`, `.claude/settings.json` (agent guardrails) | [README](README.md): "Agent guardrails" section |
| `.claude/skills/` (`/spec`, `/plan`, `/build`, `/milestone`, `/status`) | [build-workflow](build-workflow.md) |
| `.claude/agents/` (implementer, reviewer, doc-writer, explorer, milestone-reviewer) | [build-workflow](build-workflow.md): "Who does what" section |
| `scripts/backlog.py`, `scripts/backlog_check.py`, `scripts/backlog_report.py`, `.backlog/<spec-id>/` | [build-workflow](build-workflow.md): "Hard stops", "Reading status" sections |
