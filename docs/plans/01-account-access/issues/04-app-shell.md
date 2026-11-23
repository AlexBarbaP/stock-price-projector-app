# 04: Authenticated shell: navigation, Dashboard tile grid, Settings sections

**Spec:** docs/specs/01-account-access.md (Grill Decisions override the body)
**Plan:** docs/plans/01-account-access/plan.md ("Shared contract for tickets 01–06" and "Contracts with other specs" are binding)

**What to build:** After login the owner lands on the Dashboard inside the authenticated shell (D02). The shell has navigation to Dashboard, Wallet, Withdrawal plan, Import, Notifications and Settings, a log-out action and the page-header pattern. Wallet, Withdrawal plan, Import and Notifications are marked "coming soon" and open a placeholder page. The Dashboard is a tile grid fed by a registry; the registry is empty for now, so the Dashboard shows D02's first-run empty state. Settings has section navigation fed by a registry; its first section, Account, stays a placeholder until ticket 05. The system-status card moves to a small item on the Dashboard or in Settings so it still renders.

**Blocked by:** 03

**Status:** open

- [ ] `src/features/shell/`: `AppShell` layout with navigation built from `navItems` (`{id, label, to, status}`), a "coming soon" badge on placeholders, active-item styling, log-out (calls `logOut`, clears the query cache, goes to `/login`) and the signed-in identifier from `getSession`
- [ ] Routes `/`, `/wallet`, `/withdrawal-plan`, `/import`, `/notifications` and `/settings` under the authenticated parent from ticket 03; one placeholder page component shared by the four coming-soon screens
- [ ] `src/features/dashboard/`: `DashboardPage` renders `dashboardTiles` (`{id, order, title, component}`) in a desktop grid with loading skeletons, and the first-run empty state (pointing to Import and Settings, per D02) when the registry is empty or no tile has data
- [ ] `src/features/settings/`: `SettingsPage` with section navigation from `settingsSections` (`{id, title, order, component}`), selected by `?section=<id>` (default: the first); the `account` section registered first; a reusable saved toast and form-field components styled to D00
- [ ] Desktop layout only (1280–1920 px); visible keyboard focus; no business logic
- [ ] Tests, seam 3 (Vitest): the navigation shows all six items with four marked coming soon; a tile and a section registered in the test appear; the empty Dashboard state; log-out calls the API and redirects; the Dashboard is the landing page after login
- [ ] Doc-writer: manual page for the shell, Dashboard and Settings; `code-area-map.md` rows for `src/features/shell`, `dashboard` and `settings`, saying how a later spec adds a tile, a section or a nav item
