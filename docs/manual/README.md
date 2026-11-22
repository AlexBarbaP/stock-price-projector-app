# User manual

The manual describes the app for its owner, page by page, in plain language. It is empty until the first user-facing spec lands (01). Each spec that changes what the owner sees or does updates the matching manual page; the done check (spec 00b) compares user-facing changes against [code-area-map.md](code-area-map.md).

## Pages

None yet. Each page is `docs/manual/<topic>.md`, listed here when created.

## Rules

- Write for the owner, not for developers. Describe screens, actions and what to expect.
- One page per screen or task. Link pages from this list.
- Keep the code-area map in step: a new page needs a row.

## Running the app

- `make up` builds and starts the database, API and web app. Open `http://localhost:<WEB_PORT>` (8080 by default). The first run copies `.env.example` to `.env`; check the values. The API applies database migrations itself on every start.
- `make down` stops everything. Your data stays in the database volume.
- `make dev` is for changing code: the database runs in Compose, the API and the Vite dev server run on your machine and reload on edits. Open `http://localhost:5173`. Ctrl-C stops both.

## Backups

- `make db-backup` writes a compressed dump named `<database>-<UTC timestamp>.dump` to the folder `BACKUP_DIR` in `.env`. Point `BACKUP_DIR` at a disk covered by encrypted Time Machine. Backups are manual: run it before risky changes and now and then.
- `make db-restore FILE=path/to/file.dump` loads a dump into the running database, replacing what is there. The stack must be up (`make up`). To restore into a fresh machine, run `make up` first, then restore.

## Quality gates

- `make check` is the quick check run on every change (lint, types, all tests, secret scan). It stops at the first failure and says which step failed.
- `make gate` is the full check before a milestone: it also starts a separate throwaway copy of the app, drives it in a browser, and writes `gate-report.md` (timings, coverage, browser result). It does not touch your real stack or data.
