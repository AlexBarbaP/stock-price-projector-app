# Screenshot script

Captures every route and the main states of the running app at 1440px, to compare with the designs in `docs/designs/images/`. A review aid: it is not part of `make check`.

```
pnpm --dir frontend run screenshots            # all screens, into frontend/screenshots/ (git-ignored)
pnpm --dir frontend run screenshots -- --out /some/dir
```

What it does:

1. Starts a throwaway Compose project (`projector-shots`, own volume, ports 19480 web, 19400 api, 19832 db; override with `SHOTS_WEB_PORT`, `SHOTS_API_PORT`, `SHOTS_DB_PORT`, `SHOTS_PROJECT`) with the offline fake market data provider, and a random database password.
2. Registers the fake owner (`owner@example.com`), takes the empty states, then seeds three fake funds, trades, a yearly target and Box 3 rates through the API and screens. Notifications have no API, so seven fake ones (one per kind, three unread, one repeated) are inserted with `psql` in the stack's database just before the notification shots.
3. Captures: `route-*` (every route with data, and the first-run `empty-*` set), `state-*` (loading, search results, valuation windows, table view and overridden period, wallet sheet, errors, delete dialog, filters, tables, Box 3, Settings, Import, the plan's past months and a snapshot, Record sale, notifications, what-if target).
4. Tears the stack down, whatever happened. Exit code 1 if any route or state step could not be captured; Ctrl-C or SIGTERM also tears the stack down (the handlers are in before `compose up`; exit codes 130 and 143). The login is held back for three seconds so `auth-login-submitting` catches the busy form.

Fake data only (`fixtures/degiro-sample.csv` holds clearly fake rows; `fixtures/unrecognised-sample.csv` is a fake file no format claims, for the Import upload error). Each screen task re-runs this and looks at its screens next to `docs/designs/images/<design>--<Artboard>.png`; when a screen's flow changes, update the matching step here in the same change.
